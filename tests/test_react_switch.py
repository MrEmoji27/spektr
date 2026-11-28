"""Switching "react to" between hits and beat, live, on every mode: nothing breaks, nothing replays.

The user (2026-11-07): "make sure the switch is proper and dynamic and we don't lose anything or
run into bugs or errors". The real widget over the real analyser, one tick at a time on the
signal's own clock, the setting flipped every quarter second.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from onset_eval import SCENARIOS  # noqa: E402
from reactivity import _Analyser, _widget, published_frames  # noqa: E402

from spektr_audio import modes as M  # noqa: E402
from spektr_audio.audio.hits import HitReading  # noqa: E402
from spektr_audio.modes import Ctx  # noqa: E402
from spektr_audio.palette import BUILTIN, Palette  # noqa: E402

FPS = 60


@pytest.fixture(scope="module")
def frames():
    samples, rate, _truth = SCENARIOS["four_on_floor"]()
    got = published_frames(samples[: int(rate * 2.5)], rate)
    assert any(f.hits.seq for _, f in got), "the corpus made no hits"
    return got


@pytest.fixture
def clock(monkeypatch):
    now = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: now[0])
    return now


NAMES = [m.name for m in M.listed() if m.name != "None"]


@pytest.mark.parametrize("name", NAMES)
def test_flipping_react_mid_song_never_breaks_a_mode(name, frames, clock):
    viz = _widget(clock)
    viz.analyser = _Analyser()
    viz._fps = FPS
    # The pacer reads the wall clock: under a loaded machine it retimes, and a retime needs a live
    # event loop this test has none of (it failed once in a full run). Pace is not under test.
    viz._pace = lambda: None
    viz.mode_name = name
    seqs = []
    t, i, tick = 0.0, 0, 0
    while i < len(frames) and tick < 120:
        while i < len(frames) and frames[i][0] <= t:
            i += 1
        if i:
            frame = frames[i - 1][1]
            viz.analyser.frame = frame
            viz.settings.react = "hits" if (tick // 15) % 2 == 0 else "beat"
            clock[0] = t
            viz._tick()
            viz._picture()
            seqs.append(viz._reaction.onset_seq(frame))
            tick += 1
        t += 1.0 / FPS
    assert tick >= 100
    assert all(b >= a for a, b in zip(seqs, seqs[1:])), "the onset count went backwards"


def test_beat_hands_the_modes_no_hits_and_hits_does(frames, clock):
    viz = _widget(clock)
    viz.analyser = _Analyser()
    viz._fps = FPS
    # The pacer reads the wall clock: under a loaded machine it retimes, and a retime needs a live
    # event loop this test has none of (it failed once in a full run). Pace is not under test.
    viz._pace = lambda: None
    seen = {}
    orig = M.get("Bars")
    real = orig.fn

    def spy(ctx):
        seen[viz.settings.react] = ctx.hits
        return real(ctx)

    import dataclasses
    spied = dataclasses.replace(M.get("Bars"), fn=spy)
    idx = M.MODES.index(M.get("Bars"))
    M.MODES[idx] = spied
    by_name = getattr(M, "_BY_NAME", None)
    if by_name is not None:
        by_name["Bars"] = spied
    try:
        viz.mode_name = "Bars"
        frame = frames[-1][1]
        viz.analyser.frame = frame
        for react in ("hits", "beat"):
            viz.settings.react = react
            viz._tick()
            viz._picture()
    finally:
        M.MODES[idx] = orig
        if by_name is not None:
            by_name["Bars"] = orig
    assert seen["hits"] is not None and seen["beat"] is None


def _ctx(hits, state):
    b = np.full(16, 0.4)
    return Ctx(w=40, h=12, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(64),
               stereo=np.zeros((64, 2)), frame=0, t=0.0, dt=1 / 60, energy=0.4, silent=False,
               palette=Palette(BUILTIN["gruvbox"]), state=state, hits=hits)


def test_back_to_hits_starts_clean_instead_of_replaying_what_was_missed():
    state = {}
    first = HitReading(band_seq=np.array([1, 1, 0, 0, 0]))
    later = HitReading(band_seq=np.array([9, 7, 5, 3, 1]), change_seq=4)
    assert _ctx(first, state).fresh_hits() == []          # the first look only learns
    _ctx(first, state).changed()
    assert _ctx(None, state).fresh_hits() == []            # react "beat": nothing
    assert not _ctx(None, state).changed()
    assert _ctx(later, state).fresh_hits() == []           # back on hits: no burst of 25
    assert not _ctx(later, state).changed()
