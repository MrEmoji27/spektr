"""The home screen's idle drift: a few modes breathe a little before capture starts.

Before capture there is no sound, and on silence some modes stand dead still or go dark: the
meters lie flat, the plates and fields blank out. Those modes (``IDLE_MODES``) get this instead of
silence while the home screen is up: a faint, slow swell across the bands and a small, slowly
turning wave. No beats, no onsets, no tempo: nothing to react to, only something to drift on. The
rest keep their own quiet, which is already alive (the scenes drift, the storms turn).
"""
from __future__ import annotations

import math

import numpy as np

#: Loudness of the drift: the bands sit between these, well under any song.
LOW, HIGH = 0.04, 0.11

#: The wave's height, and the stereo trace's (the scopes need a little more to show a figure).
WAVE = 0.05
STEREO = 0.22

#: Seconds the drift takes to come up, out of a stop's glide or a mode change.
FADE = 1.5


def bands(n: int, t: float) -> np.ndarray:
    """``n`` band levels at time ``t``: a slow swell travelling across them."""
    i = np.arange(n, dtype=np.float64)
    s = np.sin(t * 0.55 + i * 0.5 + 0.9 * np.sin(t * 0.21 + i * 0.27))
    return (LOW + (HIGH - LOW) * (0.5 + 0.5 * s)).astype(np.float32)


def wave(n: int, t: float) -> np.ndarray:
    """``n`` samples of a soft, slowly turning wave."""
    x = np.linspace(0.0, 1.0, n, endpoint=False)
    amp = WAVE * (0.6 + 0.4 * math.sin(t * 0.45))
    return (amp * np.sin(2 * np.pi * 3 * x + t * 1.1)).astype(np.float32)


def stereo(n: int, t: float) -> np.ndarray:
    """``n`` stereo samples drawing a slow Lissajous figure."""
    x = np.linspace(0.0, 1.0, n, endpoint=False)
    amp = STEREO * (0.7 + 0.3 * math.sin(t * 0.37))
    left = amp * np.sin(2 * np.pi * 2 * x + t * 0.9)
    right = amp * np.sin(2 * np.pi * 3 * x + t * 1.2 + 1.0)
    return np.stack([left, right], axis=1).astype(np.float32)
