"""Score the hit detectors on synthetic acid, where every hit is known.

    python tools/acid_bench.py                 # make the tracks, score classic and hits
    python tools/acid_bench.py --wav DIR       # also write the tracks as .wav to listen to

The user's report (2026-11-07): on acid, with so much going on, the onset detector missed things
and the modes did not react. The song library has no acid in it, so this makes some, with the
answer key written down as it is made:

- a 303-style line: a saw through a resonant low-pass, sixteenth notes, accents, rests and
  slides (a slide changes the pitch without a new attack), the cutoff swept slowly;
- a four-on-the-floor kick, claps on two and four, closed hats on sixteenths, open hats on the
  off-beat;
- sections: the line alone, then everything, a breakdown with no kick and the filter wide open,
  then everything again. Each boundary is a "change".

Every detector is fed the hops the real ``Analyser`` makes, offline (the replay in
tools/analyser_equivalence.py). A hit counts if it lands within ``WINDOW`` of a true one, after
the detector's median delay is taken off. Recall is per kind of hit, so it says what is missed.

Needs scipy (the tool only; spektr does not).
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy.signal import lfilter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

RATE = 48000
WINDOW = 0.035      # a found hit this close to a true one counts (after the delay is taken off)
MERGE = 0.020       # true hits closer than this are one hit


@dataclass
class Track:
    name: str
    audio: np.ndarray                       # (n, 2) float32
    hits: dict[str, list[float]] = field(default_factory=dict)
    changes: list[float] = field(default_factory=list)


def _noise(n, rng):
    return rng.standard_normal(n).astype(np.float64)


def _kick(rate, rng):
    n = int(0.28 * rate)
    t = np.arange(n) / rate
    f = 48 + 110 * np.exp(-t / 0.035)
    ph = 2 * np.pi * np.cumsum(f) / rate
    body = np.sin(ph) * np.exp(-t / 0.16)
    click = _noise(n, rng) * np.exp(-t / 0.003) * 0.3
    return body + click


def _clap(rate, rng):
    n = int(0.18 * rate)
    t = np.arange(n) / rate
    env = np.exp(-t / 0.05) + 0.6 * np.exp(-np.maximum(0, t - 0.011) / 0.004) * (t > 0.011)
    b, a = _bandpass(1300, 2.0, rate)
    return lfilter(b, a, _noise(n, rng) * env)


def _hat(rate, rng, open_: bool):
    n = int((0.22 if open_ else 0.04) * rate)
    t = np.arange(n) / rate
    env = np.exp(-t / (0.08 if open_ else 0.012))
    b, a = _highpass(7500, rate)
    return lfilter(b, a, _noise(n, rng) * env)


def _bandpass(fc, q, rate):
    w = 2 * np.pi * fc / rate
    alpha = np.sin(w) / (2 * q)
    b = np.array([alpha, 0, -alpha])
    a = np.array([1 + alpha, -2 * np.cos(w), 1 - alpha])
    return b / a[0], a / a[0]


def _highpass(fc, rate):
    w = 2 * np.pi * fc / rate
    alpha = np.sin(w) / (2 * 0.7)
    c = np.cos(w)
    b = np.array([(1 + c) / 2, -(1 + c), (1 + c) / 2])
    a = np.array([1 + alpha, -2 * c, 1 - alpha])
    return b / a[0], a / a[0]


def _acid(rate, steps, step_s, cutoff_at, rng):
    """The 303 line. ``steps``: (note or None, accent, slide). Returns audio and the note times."""
    n = int(len(steps) * step_s * rate) + rate
    freq = np.zeros(n)
    gate = np.zeros(n)
    accent = np.zeros(n)
    attacks = []
    prev = None
    glide = int(0.06 * rate)
    for i, (note, acc, slide) in enumerate(steps):
        a, b = int(i * step_s * rate), int((i + 1) * step_s * rate)
        if note is None:
            prev = None
            continue
        f = 55.0 * 2 ** (note / 12)
        if slide and prev is not None:
            g = min(glide, b - a)
            freq[a:a + g] = np.geomspace(prev, f, g)
            freq[a + g:b] = f
            gate[a:b] = gate[a - 1] if a else 1.0
        else:
            freq[a:b] = f
            attacks.append((i * step_s, acc))
        accent[a:b] = 1.0 if acc else 0.0
        gate[a:int(a + 0.75 * (b - a))] = 1.0 if not slide else 1.0
        if slide:
            gate[a:b] = 1.0
        prev = f
        # a slide is a new note too (a pitch change), but with no attack
        if slide:
            attacks.append((i * step_s, None))
    phase = np.cumsum(freq) / rate
    saw = 2 * (phase % 1.0) - 1.0
    # filter envelope: restarts on each attack
    env = np.zeros(n)
    for t0, acc in attacks:
        if acc is None:
            continue
        a = int(t0 * rate)
        m = min(n - a, int(0.4 * rate))
        tt = np.arange(m) / rate
        env[a:a + m] = np.maximum(env[a:a + m], (1.0 if acc else 0.6) * np.exp(-tt / (0.12 if acc else 0.18)))
    amp_env = np.convolve(gate, np.ones(96) / 96, mode="same") * (0.7 + 0.5 * accent)
    out = np.zeros(n)
    zi, zi2 = np.zeros(2), np.zeros(2)
    block = 64
    for s in range(0, n, block):
        e = s + block
        t = s / rate
        fc = cutoff_at(t) * (1 + 6 * env[s])
        fc = min(fc, 0.45 * rate)
        b, a = _bandpass(fc, 6.0 + 4 * accent[s], rate)       # resonance
        lp_b, lp_a = _lowpass(fc, rate)
        x = saw[s:e]
        y, zi = lfilter(lp_b, lp_a, x, zi=zi)
        y, zi2 = lfilter(lp_b, lp_a, y, zi=zi2)             # 24 dB an octave, as a 303 is near
        out[s:e] = y + 0.35 * lfilter(b, a, x)
    out = np.tanh(1.6 * out) * amp_env
    return out, attacks


def _lowpass(fc, rate):
    w = 2 * np.pi * fc / rate
    alpha = np.sin(w) / (2 * 2.5)
    c = np.cos(w)
    b = np.array([(1 - c) / 2, 1 - c, (1 - c) / 2])
    a = np.array([1 + alpha, -2 * c, 1 - alpha])
    return b / a[0], a / a[0]


def acid_track(seed: int = 7, bpm: float = 128.0, bars: int = 16) -> Track:
    rng = np.random.default_rng(seed)
    beat = 60.0 / bpm
    step = beat / 4
    n_steps = bars * 16
    scale = [0, 3, 5, 7, 10, 12, 15]
    pattern = []
    for i in range(16):
        if rng.random() < 0.2:
            pattern.append((None, False, False))
        else:
            pattern.append((int(rng.choice(scale)), bool(rng.random() < 0.3), bool(rng.random() < 0.2 and i)))
    steps = [pattern[i % 16] for i in range(n_steps)]
    bar_s = 16 * step
    # sections, in bars: line alone, full, breakdown (no kick, wide open), full
    alone_end, break_at, break_end = 4 * bar_s, 11 * bar_s, 13 * bar_s

    def cutoff(t):
        if break_at <= t < break_end:
            return 300 + 2200 * (t - break_at) / (break_end - break_at)
        return 260 + 500 * (0.5 - 0.5 * np.cos(2 * np.pi * t / (8 * bar_s)))

    line, attacks = _acid(RATE, steps, step, cutoff, rng)
    total = int(n_steps * step * RATE) + RATE // 2
    mix = np.zeros(total)
    mix[: min(total, line.size)] += 0.55 * line[:total]
    hits: dict[str, list[float]] = {"kick": [], "clap": [], "hat": [], "acid": [], "slide": []}
    for t0, acc in attacks:
        hits["slide" if acc is None else "acid"].append(t0)

    kick, clap = _kick(RATE, rng), _clap(RATE, rng)
    hat_c, hat_o = _hat(RATE, rng, False), _hat(RATE, rng, True)

    def put(sample, t, gain):
        a = int(t * RATE)
        b = min(total, a + sample.size)
        mix[a:b] += gain * sample[: b - a]

    for i in range(n_steps):
        t = i * step
        if t < alone_end:
            continue
        in_break = break_at <= t < break_end
        if i % 4 == 0 and not in_break:
            put(kick, t, 0.9)
            hits["kick"].append(t)
        if i % 16 in (4, 12):
            put(clap, t, 0.5)
            hits["clap"].append(t)
        if i % 4 == 2:
            put(hat_o, t, 0.18)
            hits["hat"].append(t)
        elif not in_break:
            put(hat_c, t, 0.10 * (0.6 + 0.4 * rng.random()))
            hits["hat"].append(t)
    mix /= max(1.0, np.abs(mix).max() / 0.95)
    audio = np.stack((mix, mix), axis=1).astype(np.float32)
    return Track(f"acid-{seed}", audio, hits, [alone_end, break_at, break_end])


def tracks() -> list[Track]:
    return [acid_track(7, 128.0), acid_track(11, 138.0), acid_track(23, 122.0)]


# -- running the detectors -----------------------------------------------------------------------

def replay(audio: np.ndarray, rate: int = RATE) -> dict[str, list]:
    """Feed the track through a real Analyser, offline; collect what each detector finds."""
    from spektr_audio.audio.analysis import Analyser
    from spektr_audio.audio.capture import RingBuffer

    ring = RingBuffer(rate * 8)
    an = Analyser(ring, lambda: rate, clock=lambda: 0.0)
    found = {"classic": [], "hits": [], "change": []}
    seen = {"onset": 0, "hit": 0, "change": 0}

    def publish(frame):
        if frame.onset_seq != seen["onset"]:
            seen["onset"] = frame.onset_seq
            found["classic"].append((frame.sample / rate, frame.onset_strength))
        hits = getattr(frame, "hits", None)
        if hits is not None:
            if hits.seq != seen["hit"]:
                seen["hit"] = hits.seq
                found["hits"].append((frame.sample / rate, hits.strength, hits.last_groups))
            if hits.change_seq != seen["change"]:
                seen["change"] = hits.change_seq
                found["change"].append((frame.sample / rate, hits.change))

    an._publish = publish
    at, block = 0, 512
    while at < audio.shape[0]:
        ring.push(audio[at:at + block])
        at += block
        an._analyse_hops()
    return found


def _merge(times: list[float]) -> np.ndarray:
    out: list[float] = []
    for t in sorted(times):
        if not out or t - out[-1] > MERGE:
            out.append(t)
    return np.asarray(out)


def _match(truth: np.ndarray, found: np.ndarray, delay: float) -> np.ndarray:
    """For each true hit, whether a found one lands within WINDOW of it (after the delay)."""
    if found.size == 0:
        return np.zeros(truth.size, bool)
    f = np.sort(found - delay)
    i = np.clip(np.searchsorted(f, truth), 1, f.size - 1) if f.size > 1 else np.zeros(truth.size, int)
    near = np.minimum(np.abs(f[i] - truth), np.abs(f[np.maximum(i - 1, 0)] - truth))
    return near <= WINDOW


def _delay(truth: np.ndarray, found: np.ndarray) -> float:
    if found.size == 0 or truth.size == 0:
        return 0.0
    d = []
    for t in found:
        j = np.argmin(np.abs(truth - (t - 0.03)))
        if abs(truth[j] - t) < 0.12:
            d.append(t - truth[j])
    return float(np.median(d)) if d else 0.0


def score(track: Track, found: list) -> dict:
    times = np.asarray([f[0] for f in found])
    every = _merge([t for v in track.hits.values() for t in v])
    delay = _delay(every, times)
    out = {"delay_ms": round(delay * 1000, 1), "found": int(times.size), "true": int(every.size)}
    for kind, ts in track.hits.items():
        tr = np.asarray(ts)
        if tr.size:
            out[kind] = round(float(_match(tr, times, delay).mean()), 3)
    recall = float(_match(every, times, delay).mean()) if every.size else 0.0
    # precision: found hits within WINDOW of any true hit
    hit = _match(times - delay, every, 0.0) if times.size else np.zeros(0, bool)
    precision = float(hit.mean()) if hit.size else 0.0
    out["recall"], out["precision"] = round(recall, 3), round(precision, 3)
    out["f"] = round(2 * recall * precision / max(1e-9, recall + precision), 3)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wav", metavar="DIR")
    a = ap.parse_args(argv)
    for tr in tracks():
        if a.wav:
            from scipy.io import wavfile
            Path(a.wav).mkdir(parents=True, exist_ok=True)
            wavfile.write(Path(a.wav) / f"{tr.name}.wav", RATE, tr.audio)
        found = replay(tr.audio)
        print(f"{tr.name}: {tr.audio.shape[0] / RATE:.1f} s, changes at "
              + ", ".join(f"{c:.1f}" for c in tr.changes))
        for name in ("classic", "hits"):
            if found[name] or name == "classic":
                print(f"  {name:8s}", score(tr, found[name]))
        if found["change"]:
            print("  change  ", ", ".join(f"{t:.2f}" for t, _ in found["change"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
