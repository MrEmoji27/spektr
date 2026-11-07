"""Tunnel at idle: the rings must keep drifting, slowly, in silence.

2026-11-07 the user: rings froze at idle. ``_tunnel`` advanced its ring
phase only from the beat-driven ``ribs_per_beat`` — which was zero in
silence, as was its surge — so a silent tunnel drew the same picture every
frame. Silence now drifts at a slow resting speed; music keeps the
beat-driven speed, and louder music still moves faster.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import spektr_audio.modes as M  # noqa: E402
from spektr_audio.analysis import N_BANDS  # noqa: E402
from spektr_audio.modes import Ctx  # noqa: E402
from spektr_audio.palette import BUILTIN, Palette  # noqa: E402

PAL = Palette(BUILTIN["hackerman"])
DT = 1 / 60
MODES = ["Tunnel", "Tunnel In"]


def _ctx(state, t, energy, w=120, h=40):
    bands = np.full(N_BANDS, energy)
    return Ctx(w=w, h=h, bands=bands, peaks=bands, bands_l=bands, bands_r=bands,
               wave=np.zeros(512), stereo=np.zeros((512, 2)), frame=int(round(t / DT)), t=t,
               dt=DT, energy=energy, silent=energy < 0.01, palette=PAL, state=state)


def _phase(state):
    return next(v for k, v in state.items() if k[0].endswith("phase"))


def _run(name, energy, secs):
    """Render at a flat level; return the ring speed over the last two seconds
    and the code grids of that two-second window."""
    fn = M.get(name).fn
    state: dict = {}
    frames = int(secs / DT)
    mark = frames - int(2.0 / DT)
    v0 = v1 = None
    window = []
    for f in range(frames):
        window.append(fn(_ctx(state, f * DT, energy))[0].copy())
        if f == mark:
            v0 = _phase(state)["v"]
        if f == frames - 1:
            v1 = _phase(state)["v"]
    return (v1 - v0) / 2.0, window[mark:]


@pytest.mark.parametrize("name", MODES)
def test_at_silence_the_rings_keep_drifting_slowly(name):
    speed, window = _run(name, 0.0, secs=3.0)
    assert 0.04 < speed < 0.20, f"{name} drifts at {speed:.3f} rings/s in silence"
    first_last = int((window[0] != window[-1]).sum())
    assert first_last > 50, f"{name} barely moved in two seconds of silence ({first_last} cells)"
    diffs = [int((a != b).sum()) for a, b in zip(window[:-1], window[1:])]
    changed = sum(1 for d in diffs if d > 0)
    assert changed > len(diffs) // 2, f"{name} froze for {len(diffs) - changed} of {len(diffs)} frames"


@pytest.mark.parametrize("name", MODES)
def test_louder_music_moves_faster(name):
    quiet, _ = _run(name, 0.05, secs=5.0)
    loud, _ = _run(name, 0.9, secs=5.0)
    assert loud > quiet, f"{name}: loud {loud:.3f} rings/s is not faster than quiet {quiet:.3f}"
    assert loud > 1.5 * quiet, f"{name}: loud {loud:.3f} is not much faster than quiet {quiet:.3f}"
