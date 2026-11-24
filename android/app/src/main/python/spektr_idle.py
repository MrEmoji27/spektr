"""The home screen's music: a soft groove the engine plays to itself before capture starts.

Before the person grants capture there is no sound, and on silence most modes stand still or go
dark: the meters fall flat, the plates and fields blank out. So on the home screen the engine
hears this instead. It goes through the same analyser as a song, so every mode gets bands, beats,
a tempo, drums, chords and stereo, and moves the way it moves to music. Quietly: it is a preview.

Made once, in numpy, from nothing: eight bars of lo-fi at 92 bpm (slow enough that Twin Storms
keeps its two storms), looping. A soft kick on one and three, a light snare on two and four, hats
on the eighths, a sine bass, a pad over Dm7 G7 Cmaj7 Am7 that opens and closes, a plucked
arpeggio on top. Panned a little, so the stereo modes have something to show.
"""
from __future__ import annotations

import numpy as np

BPM = 92.0
BARS = 8

#: Peak level of the loop. Quiet, but well clear of the analyser's silence gate.
LEVEL = 0.32

# The chords, two bars each: (root, the pad's notes) in MIDI.
_CHORDS = (
    (38, (50, 53, 57, 60)),   # Dm7
    (43, (50, 53, 55, 59)),   # G7
    (36, (48, 52, 55, 59)),   # Cmaj7
    (45, (48, 52, 55, 57)),   # Am7
)

_cache: dict[int, np.ndarray] = {}


def _hz(midi: float) -> float:
    return 440.0 * 2.0 ** ((midi - 69.0) / 12.0)


def groove(sr: int = 48000) -> np.ndarray:
    """The loop at ``sr``: (samples, 2) float32, made once a rate."""
    got = _cache.get(sr)
    if got is None:
        got = _cache[sr] = _make(sr)
    return got


def _place(out: np.ndarray, at: int, sound: np.ndarray) -> None:
    """Add ``sound`` (n, 2) at sample ``at``, wrapping round the loop's end."""
    n = len(out)
    end = at + len(sound)
    if end <= n:
        out[at:end] += sound
    else:
        k = n - at
        out[at:] += sound[:k]
        out[:end - n] += sound[k:]


def _pan(mono: np.ndarray, pan: float) -> np.ndarray:
    """Equal power: -1 left, 1 right."""
    a = (pan + 1.0) * np.pi / 4.0
    return np.stack([mono * np.cos(a), mono * np.sin(a)], axis=1)


def _make(sr: int) -> np.ndarray:
    rng = np.random.default_rng(92)
    beat = 60.0 / BPM
    n = int(round(BARS * 4 * beat * sr))
    out = np.zeros((n, 2), dtype=np.float64)
    at = lambda beats: int(round(beats * beat * sr)) % n  # noqa: E731

    # Drums.
    t = np.arange(int(0.35 * sr)) / sr
    kick = np.sin(2 * np.pi * (48.0 * t + 70.0 * (1 - np.exp(-t * 28.0)) / 28.0)) * np.exp(-t * 7.0)
    kick += 0.3 * np.sin(2 * np.pi * 96.0 * t) * np.exp(-t * 30.0)
    ts = np.arange(int(0.22 * sr)) / sr
    noise = rng.standard_normal(len(ts))
    snare = (np.diff(noise, prepend=0.0) * 0.5 + noise * 0.2) * np.exp(-ts * 18.0) * 0.45
    snare += 0.25 * np.sin(2 * np.pi * 190.0 * ts) * np.exp(-ts * 25.0)
    th = np.arange(int(0.06 * sr)) / sr
    hat = np.diff(rng.standard_normal(len(th) + 1)) * np.exp(-th * 70.0) * 0.12
    for bar in range(BARS):
        b0 = bar * 4
        for k in (0.0, 2.0) + ((3.5,) if bar % 4 == 3 else ()):
            _place(out, at(b0 + k), _pan(kick * (0.6 if k == 3.5 else 1.0), 0.0))
        for k in (1.0, 3.0):
            _place(out, at(b0 + k), _pan(snare, 0.05))
        for e in range(8):
            swing = 0.06 if e % 2 else 0.0
            _place(out, at(b0 + e * 0.5 + swing), _pan(hat * (0.7 if e % 2 else 1.0), 0.35))

    # Bass, pad and the pluck, chord by chord.
    for c, (root, notes) in enumerate(_CHORDS):
        start = c * 8
        for e in range(16):
            if e % 4 == 3:
                continue
            tb = np.arange(int(0.45 * beat * sr)) / sr
            f = _hz(root + (12 if e % 8 == 6 else 0))
            env = np.minimum(1.0, tb * 200.0) * np.exp(-tb * 4.0)
            _place(out, at(start + e * 0.5), _pan(0.35 * np.sin(2 * np.pi * f * tb) * env, -0.05))
        tp = np.arange(int(8 * beat * sr)) / sr
        swell = np.minimum(1.0, tp / 0.8) * np.minimum(1.0, (tp[-1] - tp) / 0.6)
        bright = 0.5 + 0.5 * np.sin(2 * np.pi * tp / (8 * beat) - np.pi / 2)   # the filter opening
        left = np.zeros(len(tp))
        right = np.zeros(len(tp))
        for i, m in enumerate(notes):
            for h in range(1, 6):
                w = (0.5 / h) * (bright ** (h - 1))
                left += w * np.sin(2 * np.pi * _hz(m) * h * tp * 0.998 + i)
                right += w * np.sin(2 * np.pi * _hz(m) * h * tp * 1.002 + 2 * i)
        pad = np.stack([left, right], axis=1) * (swell * 0.05)[:, None]
        _place(out, at(start), pad)
        arp = notes + (notes[0] + 12, notes[1] + 12)
        for e in range(16):
            tq = np.arange(int(0.6 * sr)) / sr
            f = _hz(arp[(e * 3) % len(arp)] + 12)
            pluck = np.sin(2 * np.pi * f * tq) * np.exp(-tq * 9.0) * 0.09
            pluck += 0.4 * np.sin(4 * np.pi * f * tq) * np.exp(-tq * 16.0) * 0.09
            _place(out, at(start + e * 0.5 + 0.25), _pan(pluck, -0.4 if e % 2 else 0.4))

    out *= LEVEL / max(1e-9, float(np.abs(out).max()))
    return out.astype(np.float32)
