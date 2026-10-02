"""Tetris Wide: the Tetris board stretched across the whole window."""
from __future__ import annotations

import time

import numpy as np
from test_jp_music import DT, ctx

import spektr_audio.modes as M
from spektr_audio.modes import tetris as T

KEY = {"Tetris": "tetris", "Tetris Wide": "tetris_wide"}


def _run(name, seconds, w=96, h=30, bpm=120.0, on_frame=None):
    st: dict = {}
    phase = 0.0
    for i in range(int(seconds / DT)):
        phase = (phase + DT * bpm / 60.0) % 1.0
        c = ctx(st, t=i * DT, level=0.5, tempo_bpm=bpm, beat_phase=phase, w=w, h=h)
        codes, cidx = M.get(name).fn(c)
        if on_frame:
            on_frame(i * DT, st[(KEY[name], w, h)], codes, cidx)
    return st[(KEY[name], w, h)]


def test_it_is_a_wild_desktop_mode():
    m = M.get("Tetris Wide")
    assert m is not None and m.group == "wild" and not m.hidden
    assert "Tetris Wide" in M.DESKTOP_ONLY


def test_the_same_ten_by_twenty_board_fills_the_window():
    for w, h in ((188, 50), (120, 30), (96, 30), (400, 100), (80, 24)):
        geo = T._geometry(w, h, wide=True)
        assert geo is not None, (w, h)
        assert geo["rows"] == min(20, (h - 1) // geo["ch"])
        assert geo["cw"] * 10 >= 0.85 * w, (w, h, geo)
        assert geo["cw"] * 10 + 4 <= w


def test_the_cells_are_four_or_five_times_wider_than_the_classic_ones():
    classic, wide = T._geometry(188, 50), T._geometry(188, 50, wide=True)
    assert classic["cw"] == 4 and wide["cw"] == 18
    assert wide["ch"] == classic["ch"] == 2                 # the height is the same
    assert 4.0 <= wide["cw"] / classic["cw"] <= 5.0


def test_the_classic_geometry_is_untouched():
    geo = T._geometry(188, 50)
    assert geo["wide"] is False and (geo["ch"], geo["cw"], geo["rows"]) == (2, 4, 20)


def test_a_small_terminal_draws_nothing():
    codes, _ = M.get("Tetris Wide").fn(ctx({}, w=20, h=8))
    assert (codes == T.SPACE).all()
    assert T._geometry(23, 30, wide=True) is None


def test_it_plays_the_same_game_as_tetris():
    wide = _run("Tetris Wide", 30.0)
    classic = _run("Tetris", 30.0)
    assert np.array_equal(wide["board"], classic["board"])
    assert wide["rows"] == classic["rows"]


def test_pieces_slide_sideways_a_character_at_a_time():
    lefts = []

    def watch(t, s, codes, cidx):
        p = s["piece"]
        if p is not None:
            lefts.append(T._pose(p, True)[2])

    _run("Tetris Wide", 10.0, w=188, h=50, on_frame=watch)
    assert any(abs(x - round(x)) > 0.05 for x in lefts), "the slide should not be in whole cells"
    assert all(0.0 <= x <= 10.0 for x in lefts)


def test_a_piece_comes_to_rest_exactly_on_its_column():
    final = T._ROTS["T"][2]
    d = 17 + (int(final[:, 0].max()) + 1) / 2.0 - T._Y0
    p = {"kind": "T", "turn": 2, "col": 4, "row": 17, "u": 1.0, "u_end": 0.5, "d": d}
    cells, top, left = T._pose(p, True)
    assert left == 4.0 and top == 17.0


def test_the_classic_slide_is_still_in_whole_columns():
    p = {"kind": "T", "turn": 2, "col": 4, "row": 17, "u": 0.2, "u_end": 0.5, "d": 1.0}
    assert isinstance(T._pose(p)[2], int)


def test_pieces_lock_on_the_beat():
    hits = []
    last = [0.0]

    def watch(t, s, codes, cidx):
        if s["impact"] > last[0] + 0.5:
            hits.append(t)
        last[0] = s["impact"]

    _run("Tetris Wide", 8.0, on_frame=watch)
    assert len(hits) >= 12
    off = [abs(t * 2.0 - round(t * 2.0)) / 2.0 for t in hits]
    assert np.median(off) < 0.06


def test_sparks_and_effects_stay_inside_the_window():
    def watch(t, s, codes, cidx):
        assert codes.shape == (50, 188) == cidx.shape
        live = s["sy"] >= 0
        assert (s["sy"][live] < 50).all()

    _run("Tetris Wide", 90.0, w=188, h=50, on_frame=watch)


def test_a_full_board_drains_and_restarts():
    st: dict = {}
    phase = 0.0
    for i in range(int(2.0 / DT)):
        phase = (phase + DT * 2.0) % 1.0
        M.get("Tetris Wide").fn(ctx(st, t=i * DT, level=0.5, tempo_bpm=120.0, beat_phase=phase, w=120, h=30))
    s = st[("tetris_wide", 120, 30)]
    s["board"][:T._TOP_FREE + 1, :] = 1
    s["piece"] = None
    overs = []
    for i in range(int(4.0 / DT)):
        phase = (phase + DT * 2.0) % 1.0
        M.get("Tetris Wide").fn(ctx(st, t=3.0 + i * DT, level=0.5, tempo_bpm=120.0, beat_phase=phase, w=120, h=30))
        overs.append(s["over"] is not None)
    assert any(overs) and not overs[-1]
    assert s["piece"] is not None or s["board"].any()


def test_the_frame_is_cheap_on_a_big_terminal():
    cost = []
    st: dict = {}
    phase = 0.0
    for i in range(int(8.0 / DT)):
        phase = (phase + DT * 2.0) % 1.0
        c = ctx(st, t=i * DT, level=0.5, tempo_bpm=120.0, beat_phase=phase, w=400, h=100)
        t0 = time.perf_counter()
        M.get("Tetris Wide").fn(c)
        cost.append(time.perf_counter() - t0)
    assert np.mean(cost) < 0.012, np.mean(cost)
