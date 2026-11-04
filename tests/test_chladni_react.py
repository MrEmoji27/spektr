"""The Chladni family follows the music every frame, as in 0.6.0.

The user (2026-11-04): the 0.7 reworks (Extreme snapping on every beat, Chladni and Flow holding
a figure for the bar) lost the reactive look. The plates went back to the 0.6.0 code. These pin
that: the figure moves with the spectrum without waiting for a beat, and Extreme answers hits.
"""

from __future__ import annotations

import numpy as np
import pytest

import spektr_audio.modes as M
from spektr_audio.analysis import N_BANDS
from spektr_audio.modes import Ctx
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN[next(iter(BUILTIN))])
FPS = 60


def bands_at(t: float) -> np.ndarray:
    """A spectrum whose weight sweeps from low to high and back every 3 seconds."""
    centre = 0.5 + 0.45 * np.sin(2 * np.pi * t / 3.0)
    x = np.linspace(0, 1, N_BANDS)
    return np.clip(0.15 + 0.8 * np.exp(-((x - centre) ** 2) / 0.02), 0, 1)


def play(name, seconds=2.0, bpm=0.0, w=80, h=24, onsets_every=None):
    """Run a mode at 60 fps with no beat unless asked; return the colour index of every frame."""
    state: dict = {}
    pics = []
    mode = M.get(name)
    seq = 0
    for k in range(int(seconds * FPS)):
        t = k / FPS
        b = bands_at(t)
        hit = bool(onsets_every) and k % int(onsets_every * FPS) == 0 and k > 0
        seq += int(hit)
        ctx = Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(64),
                  stereo=np.zeros((64, 2)), frame=k, t=t, dt=1 / FPS, energy=float(b.mean()),
                  silent=False, palette=PAL, state=state, tempo_bpm=bpm,
                  beat_phase=(t * bpm / 60.0) % 1.0 if bpm else 0.0,
                  beat_in_bar=int(t * bpm / 60.0) % 4 if bpm else 0,
                  bar_confidence=1.0 if bpm else 0.0, onsets=int(hit), onset_seq=seq,
                  onset_strength=1.0 if hit else 0.0)
        out = mode.fn(ctx)
        pics.append(np.concatenate([np.asarray(o).ravel() for o in out if o is not None]))
    return pics


# Mean share of cells that change a frame, no tempo and no hits, spectrum sweeping. 0.6.0 code
# measured 0.0076 / 0.0985 / 0.2208; the hold-for-the-bar rework 0.0016 / 0.0338 / 0.0599.
@pytest.mark.parametrize("name, floor", [("Chladni", 0.005), ("Chladni Flow", 0.06),
                                         ("Chladni Extreme", 0.12)])
def test_figure_moves_with_the_spectrum_without_a_beat(name, floor):
    pics = play(name, seconds=4.0)
    change = float(np.mean([(a != b).mean() for a, b in zip(pics, pics[1:])]))
    assert change > floor, f"{name} changes {change:.4f} of its cells a frame, wants > {floor}"


def test_extreme_answers_hits():
    calm = play("Chladni Extreme", seconds=2.0)
    hit = play("Chladni Extreme", seconds=2.0, onsets_every=0.5)
    differ = sum(not np.array_equal(a, b) for a, b in zip(calm, hit))
    assert differ > 20
