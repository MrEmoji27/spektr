"""Score the learned beat detector on the held-out songs against today's detector.

usage: python tools/learnbeat/eval.py MODEL.npz [--all] [--feed beat|both] [--json OUT]
Each song: activations from spektr_audio.audio.learned (numpy, as live), fed to the real
BeatTracker; today's detector replays the strength/low it was fed (features.py). Scored against
Beat This! labels (every song) and the hand taps (the tapped songs). Metrics as replay_tracker:
lit (share of reference beats within 15% of a beat of a clock beat), f (70 ms), f_any.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, REPO)
from songs import LEARN, SONGS, is_holdout, songs  # noqa: E402

from spektr_audio.audio import analysis, learned, tempo  # noqa: E402


def f_measure(ref, est, win=0.07):
    if len(ref) == 0 or len(est) == 0:
        return 0.0
    est = np.sort(est); used = np.zeros(len(est), bool); hits = 0
    for r in ref:
        j = int(np.searchsorted(est, r)); best = None
        for c in (j - 1, j):
            if 0 <= c < len(est) and not used[c] and abs(est[c] - r) <= win:
                if best is None or abs(est[c] - r) < abs(est[best] - r):
                    best = c
        if best is not None:
            used[best] = True; hits += 1
    p, rc = hits / len(est), hits / len(ref)
    return 2 * p * rc / (p + rc) if p + rc else 0.0


def mids(x):
    x = np.sort(x)
    return np.sort(np.concatenate([x, (x[1:] + x[:-1]) / 2])) if len(x) > 1 else x


def score(ref, est):
    ref = np.asarray(ref, float)
    if len(ref) < 3:
        return None
    ibi = float(np.median(np.diff(ref)))
    lit = float(np.mean(np.min(np.abs(ref[:, None] - est[None, :]), axis=1) <= 0.15 * ibi)) if len(est) else 0.0
    f = f_measure(ref, est)
    off = 0.0
    if len(est):
        d = est[None, :] - ref[:, None]
        o = d[np.arange(len(ref)), np.argmin(np.abs(d), axis=1)]
        o = o[np.abs(o) <= 0.15 * ibi]
        off = float(np.median(o)) * 1000 if len(o) else 0.0
    return {"lit": lit, "f": f, "f_any": max(f, f_measure(mids(ref), est), f_measure(ref, mids(est))),
            "off_ms": off}


def clock(t, strength, low, lead=None):
    tr = tempo.BeatTracker(1.0 / float(np.median(np.diff(t))), analysis.TEMPO_MIN_S, analysis.TEMPO_MAX_S)
    if lead is not None:
        tr.lead_s = lead
    beats, last = [], None
    for ti, si, li in zip(t, strength, low):
        bpm, ph = tr.feed(float(si), float(ti), float(li))
        if bpm > 0:
            if last is not None and ph < last - 0.5:
                beats.append(ti - ph * 60.0 / bpm)
            last = ph
        else:
            last = None
    return np.array(beats)


def taps(sid):
    p = os.path.join(SONGS, sid, "taps.reviewed.json")
    if not os.path.exists(p):
        return None
    d = json.load(open(p))
    amb = d.get("ambiguous", [])
    return np.array(sorted(x["t"] for x in d["taps"] if x["kind"] == "beat" and not any(a <= x["t"] <= b for a, b in amb)))


def one(sid, model, feed):
    f = np.load(os.path.join(LEARN, "feat", sid + ".npz"))
    lab = json.load(open(os.path.join(LEARN, "labels", sid + ".json")))
    t = f["t"]
    act = model.run(learned.features(f["logmel"].astype(np.float32)))
    if MIX < 1.0:
        # Both detectors at once: the learned activation and today's strength, each scaled to its
        # own song-long 99th percentile so neither drowns the other.
        if "--raw" in sys.argv:
            # As live: today's strength is already its own running peak's share; the activation
            # is already 0..1. No song-long numbers.
            o, n = f["strength"], act[:, 0]
        else:
            o = f["strength"] / max(float(np.percentile(f["strength"], 99)), 1e-6)
            n = act[:, 0] / max(float(np.percentile(act[:, 0], 99)), 1e-6)
        mixed = MIX * n + (1.0 - MIX) * o
        new = clock(t, mixed, mixed, LEAD_MIX)
    else:
        new = clock(t, act[:, 0], act[:, 0] if feed == "both" else f["low"], analysis.LEARNED_LAG_S)
    old = clock(t, f["strength"], f["low"])
    out = {"teacher": {"old": score(lab["beats"], old), "new": score(lab["beats"], new)}}
    tp = taps(sid)
    if tp is not None and len(tp) > 3:
        out["taps"] = {"old": score(tp, old), "new": score(tp, new)}
    return out


MIX = float(sys.argv[sys.argv.index("--mix") + 1]) if "--mix" in sys.argv else 1.0
LEAD_MIX = MIX * analysis.LEARNED_LAG_S + (1.0 - MIX) * tempo.LEAD_S

if __name__ == "__main__":
    model = learned.Model(sys.argv[1])
    feed = sys.argv[sys.argv.index("--feed") + 1] if "--feed" in sys.argv else "both"
    pick = [sid for sid, _, _ in songs() if ("--all" in sys.argv or is_holdout(sid))
            and os.path.exists(os.path.join(LEARN, "feat", sid + ".npz"))]
    res = {}
    for sid in pick:
        res[sid] = one(sid, model, feed)
        r = res[sid]["teacher"]
        line = f"{sid:18s} teacher lit {r['old']['lit']:.2f} -> {r['new']['lit']:.2f}  f {r['old']['f']:.2f} -> {r['new']['f']:.2f}"
        if "taps" in res[sid]:
            q = res[sid]["taps"]
            line += f"   taps lit {q['old']['lit']:.2f} -> {q['new']['lit']:.2f}"
        print(line, flush=True)
    for ref in ("teacher", "taps"):
        rows = [v[ref] for v in res.values() if ref in v and v[ref]["old"] and v[ref]["new"]]
        if not rows:
            continue
        for k in ("lit", "f", "f_any", "off_ms"):
            o = np.array([r["old"][k] for r in rows]); n = np.array([r["new"][k] for r in rows])
            print(f"{ref:7s} {k:5s} median {np.median(o):.3f} -> {np.median(n):.3f}  mean {o.mean():.3f} -> {n.mean():.3f}"
                  f"  better {int((n > o + 0.05).sum())} worse {int((n < o - 0.05).sum())} of {len(rows)}")
    if "--json" in sys.argv:
        json.dump(res, open(sys.argv[sys.argv.index("--json") + 1], "w"), indent=1)
