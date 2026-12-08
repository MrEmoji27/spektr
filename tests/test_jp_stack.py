"""JP Stack: a floor meter whose bars are built by bulbs falling in from the top."""
from __future__ import annotations

import numpy as np
from test_jp_music import DT, H, ctx

import spektr_audio.modes as M
from spektr_audio.modes.jp import _LED, bulb_row_index


def _run(state, level, frames, t0=0.0):
    out = None
    for i in range(frames):
        out = M.get("JP Stack").fn(ctx(state, t=t0 + i * DT, level=level))[0]
    return out, t0 + frames * DT


def _lit(codes):
    return (codes == _LED)[bulb_row_index(H)]


def test_it_is_in_the_family_and_desktop_only():
    m = M.get("JP Stack")
    assert m is not None and m.group == "jp" and not m.hidden
    assert "JP Stack" in M.DESKTOP_ONLY


def test_silence_lights_nothing():
    codes, _ = _run({}, 0.0, 60)
    assert not _lit(codes).any()


def test_a_bulb_is_seen_falling_before_the_bar_reaches_it():
    codes, _ = _run({}, 0.8, 12)
    lit = _lit(codes)
    top = lit[-1]                       # the top bulb row
    assert top.any(), "nothing dropped in from the top"
    assert not lit[:, top].all(), "the whole column was already lit"


def test_the_bar_grows_to_the_level_and_stays_built():
    st: dict = {}
    codes, t = _run(st, 0.8, 180)
    lit = _lit(codes)
    heights = lit.sum(axis=0)
    band = heights[heights > 0]
    assert band.size and band.min() >= 0.6 * lit.shape[0] * 0.8
    assert lit[0, heights > 0].all(), "a bar has no bulb on the floor"
    again, _ = _run(st, 0.8, 60, t0=t)
    assert np.array_equal(_lit(again).sum(axis=0), heights)


def test_the_bar_sheds_from_the_top_when_the_music_stops():
    st: dict = {}
    _, t = _run(st, 0.8, 180)
    codes, _ = _run(st, 0.0, 120, t0=t)
    assert not _lit(codes).any()


def test_a_taller_bar_needs_more_falls_than_a_short_one():
    short, _ = _run({}, 0.2, 180)
    tall, _ = _run({}, 0.8, 180)
    assert _lit(tall).sum() > _lit(short).sum()


def test_no_peak_lamp_marks_a_bar_that_is_not_built_yet():
    """The bug of 2026-12-09 (the user: "showing the bars even before they fell"): the peak lamps
    followed the live level, so the moment the music came in they stood at each bar's full height
    over an empty floor, an outline of bars no brick had built. The lamp follows the stack."""
    from spektr_audio.modes.jp import _PEAK
    state: dict = {}
    for i in range(18):                 # 0.3 s: the first bricks are still in the air
        codes = M.get("JP Stack").fn(ctx(state, t=i * DT, level=0.8))[0]
        assert not (codes == _PEAK).any(), f"a lamp over an unbuilt bar at frame {i}"
    _, t = _run(state, 0.8, 240, 0.3)   # built
    codes, _ = _run(state, 0.1, 20, t)  # the music drops: the bar sheds, the lamp holds above it
    assert (codes == _PEAK).any(), "no lamp held over a bar that fell"
