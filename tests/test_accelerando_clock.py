"""Accelerando's clock: its pace by the tempo, and one clock for every copy of the mode's state."""
from __future__ import annotations

import pytest
from test_accelerando_gpu import _ctx

from spektr_audio.modes import accelerando as A


@pytest.fixture(autouse=True)
def fresh_clock(monkeypatch):
    monkeypatch.setattr(A, "_CLOCKS", {})


OWNER = {"_owner": 7}


def test_ordinary_music_turns_a_day_a_minute_and_fast_music_races():
    assert A.pace(0.0) == A.PACE_CALM
    assert A.pace(90.0) == A.pace(120.0) == A.PACE_CALM
    assert A.pace(145.0) < A.pace(160.0) < A.pace(180.0)
    assert A.pace(200.0) == pytest.approx(A.PACE_CALM * A.PACE_WILD)
    assert 1.0 / A.pace(120.0) > 40.0                       # an instrumental at 120: under a day in 40 s, no more


def _run(st, frames, tempo, start=0):
    for k in range(start, start + frames):
        A.accelerando(_ctx(st, k, tempo=tempo))
    return st["accelerando"]["day"]


def test_a_fast_song_moves_the_sky_far_further_than_a_calm_one():
    calm = _run({}, 600, 100.0)
    fast = _run({}, 600, 175.0)
    start = A.DAWN + 0.12
    assert (fast - start) > 4.0 * (calm - start)


def test_another_copy_of_the_state_takes_the_running_clock_not_a_fresh_dawn():
    """A note during a pause drew the picture from another copy (another detail) and the sky jumped
    back to dawn."""
    main = dict(OWNER)
    day = _run(main, 300, 124.0)
    other = dict(OWNER)
    A.accelerando(_ctx(other, 300, tempo=124.0))
    assert other["accelerando"]["day"] >= day                 # carried on, not restarted
    after = _run(main, 1, 124.0, start=301)
    assert after >= other["accelerando"]["day"]


def test_two_copies_in_one_frame_move_the_clock_once():
    a, b = dict(OWNER), dict(OWNER)
    _run(a, 120, 124.0)
    before = A._CLOCKS[7]["day_to"]
    A.accelerando(_ctx(a, 120, tempo=124.0))
    A.accelerando(_ctx(b, 120, tempo=124.0))                  # the banner's small picture, same frame
    moved_twice = A._CLOCKS[7]["day_to"] - before
    assert moved_twice < 2.0 * A.pace(124.0) * 1.4 / 60.0      # one frame's move, not two


def test_copies_with_no_owner_keep_their_own_clock():
    """The audit draws a quiet and a loud copy side by side: they must not share a clock."""
    quiet, loud = {}, {}
    for k in range(200):
        A.accelerando(_ctx(quiet, k, tempo=100.0))
        A.accelerando(_ctx(loud, k, tempo=175.0))
    assert loud["accelerando"]["day"] > quiet["accelerando"]["day"]
