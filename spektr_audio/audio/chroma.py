"""The twelve pitch classes, folded out of a spectrum spektr already has."""
from __future__ import annotations

from functools import lru_cache

import numpy as np

NOTES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")

A4_HZ = 440.0

LOW_HZ = 65.0
HIGH_HZ = 2100.0


def midi_of(hz: float) -> float:
    """The MIDI note number of a frequency, fractional."""
    return 69.0 + 12.0 * np.log2(max(hz, 1e-9) / A4_HZ)


@lru_cache(maxsize=8)
def weights(bins: int, rate: float) -> np.ndarray:
    """A ``(12, bins)`` matrix folding an FFT magnitude spectrum into classes."""
    freqs = np.fft.rfftfreq((bins - 1) * 2, d=1.0 / rate)
    out = np.zeros((12, bins), dtype=np.float32)
    usable = (freqs >= LOW_HZ) & (freqs <= HIGH_HZ)
    if not usable.any():
        return out

    midi = 69.0 + 12.0 * np.log2(np.where(usable, freqs, A4_HZ) / A4_HZ)
    lower = np.floor(midi)
    frac = (midi - lower).astype(np.float32)
    lo = (lower.astype(np.int64) % 12)
    hi = ((lower.astype(np.int64) + 1) % 12)

    idx = np.flatnonzero(usable)
    np.add.at(out, (lo[idx], idx), 1.0 - frac[idx])
    np.add.at(out, (hi[idx], idx), frac[idx])

    per_class = out.sum(axis=1, keepdims=True)
    np.divide(out, np.maximum(per_class, 1e-9), out=out)
    return out


def fold(spectrum: np.ndarray, rate: float) -> np.ndarray:
    """Twelve numbers from one magnitude spectrum, each 0..1."""
    spec = np.asarray(spectrum, dtype=np.float32)
    w = weights(spec.size, float(rate))
    out = w @ spec
    peak = float(out.max())
    if peak <= 1e-9:
        return np.zeros(12, dtype=np.float32)
    return (out / peak).astype(np.float32)


def strongest(chroma: np.ndarray) -> tuple[str, float]:
    """The loudest pitch class and how far it stands above the rest."""
    c = np.asarray(chroma, dtype=np.float32)
    if c.size != 12 or not c.any():
        return "", 0.0
    top = int(np.argmax(c))
    rest = float((c.sum() - c[top]) / 11.0)
    return NOTES[top], float(c[top] - rest)
