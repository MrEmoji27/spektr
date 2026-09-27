"""Metric functions. Pure: sorted times in seconds in, numbers out.

A capability with no reference returns None, which the report shows as
"no labels" rather than as a zero.
"""
from __future__ import annotations

import numpy as np

BEAT_WINDOW = 0.07
SECTION_STRICT = 0.5
SECTION_LOOSE = 3.0
DRUM_WINDOW = 0.05


def match(ref, est, window: float) -> list[tuple[int, int]]:
    ref, est = np.asarray(ref, float), np.asarray(est, float)
    pairs = [(abs(e - r), i, j) for i, r in enumerate(ref) for j, e in enumerate(est)
             if abs(e - r) <= window]
    used_r, used_e, out = set(), set(), []
    for _, i, j in sorted(pairs):
        if i not in used_r and j not in used_e:
            used_r.add(i)
            used_e.add(j)
            out.append((i, j))
    return sorted(out)


def f_measure(ref, est, window: float) -> dict | None:
    if len(ref) == 0:
        return None
    hits = len(match(ref, est, window))
    p = hits / len(est) if len(est) else 0.0
    r = hits / len(ref)
    f = 2 * p * r / (p + r) if p + r else 0.0
    return {"f": f, "precision": p, "recall": r, "hits": hits, "ref": len(ref), "est": len(est)}


def offsets(ref, est, window: float) -> dict:
    pairs = match(ref, est, window)
    d = np.array([est[j] - ref[i] for i, j in pairs], float)
    if d.size == 0:
        return {"median_signed": None, "p90_abs": None, "n": 0}
    return {"median_signed": float(np.median(d)),
            "p90_abs": float(np.percentile(np.abs(d), 90)), "n": int(d.size)}


def boundaries(ref, est, window: float, duration: float, edge: float = 1.0) -> dict | None:
    keep = lambda xs: [x for x in xs if edge < x < duration - edge]  # noqa: E731
    ref, est = keep(ref), keep(est)
    return f_measure(ref, est, window)


def average_precision(pos, neg) -> float | None:
    if len(pos) == 0:
        return None
    scores = [(s, 1) for s in pos] + [(s, 0) for s in neg]
    scores.sort(key=lambda x: -x[0])
    tp, total, ap = 0, len(pos), 0.0
    for k, (_, y) in enumerate(scores, start=1):
        if y:
            tp += 1
            ap += tp / k
    return ap / total


def drum_scores(ref: dict, hits: list, window: float = DRUM_WINDOW) -> dict:
    from spektr_audio.audio.drums import named

    times = [t for t, _ in hits]
    out: dict = {}
    for drum, ref_times in ref.items():
        if not ref_times:
            out[drum] = None
            continue
        pairs = dict((j, i) for i, j in match(ref_times, times, window))
        pos = [hits[j][1].get(drum, 0.0) for j in pairs]
        neg = [h[1].get(drum, 0.0) for j, h in enumerate(hits) if j not in pairs]
        said = [j for j, (_, lk) in enumerate(hits) if drum in named(lk)]
        right = sum(1 for j in said if j in pairs)
        out[drum] = {
            "ap": average_precision(pos, neg),
            "precision": right / len(said) if said else 0.0,
            "recall": right / len(ref_times),
        }
    return out


def key_exact(ref_key: str, final_key: str | None) -> dict:
    return {"exact": final_key == ref_key, "abstained": final_key is None}
