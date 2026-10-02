"""Tetris Wide: four Tetris boards side by side, each its own game."""
from __future__ import annotations

import time

import numpy as np
from test_jp_music import DT, ctx

import spektr_audio.modes as M
from spektr_audio.modes import tetris as T


def _run(seconds, w=188, h=50, bpm=120.0, level=0.5, silent_from=None, on_frame=None, **kw):
    """Play the mode; ``on_frame(t, boards, codes)`` sees the four board states each frame."""
    st: dict = {}
    phase = 0.0
    boards = []
    for i in range(int(seconds / DT)):
        phase = (phase + DT * bpm / 60.0) % 1.0
        quiet = silent_from is not None and i * DT >= silent_from
        c = ctx(st, t=i * DT, level=0.0 if quiet else level, tempo_bpm=bpm, beat_phase=phase,
                w=w, h=h, **kw)
        codes, _ = M.get("Tetris Wide").fn(c)
        boards = [st[(f"tetris_wide{k}", w, h)] for k in range(T._bank_geometry(w, h)["n"])]
        if on_frame:
            on_frame(i * DT, boards, codes)
    return boards


def test_it_is_a_wild_desktop_mode():
    m = M.get("Tetris Wide")
    assert m is not None and m.group == "wild" and not m.hidden
    assert "Tetris Wide" in M.DESKTOP_ONLY


def test_four_boards_fit_a_wide_window_and_fewer_a_narrow_one():
    for w, h, n in ((188, 50, 4), (120, 30, 4), (85, 24, 4), (84, 24, 3), (64, 24, 3),
                    (63, 24, 2), (43, 24, 2), (42, 24, 1), (22, 24, 1)):
        geo = T._bank_geometry(w, h)
        assert geo is not None and geo["n"] == n, (w, h, geo and geo["n"])
        assert geo["x0"] >= 0 and geo["x0"] + geo["n"] * geo["wb"] + geo["n"] + 1 <= w
    assert T._bank_geometry(21, 24) is None and T._bank_geometry(120, 10) is None


def test_each_board_is_as_big_as_the_classic_one_and_they_fill_the_width():
    classic = T._geometry(188, 50)
    bank = T._bank_geometry(188, 50)
    assert (bank["ch"], bank["cw"], bank["rows"]) == (classic["ch"], classic["cw"], classic["rows"])
    assert bank["n"] * bank["wb"] + bank["n"] + 1 >= 0.85 * 188
    for w, h in ((150, 40), (400, 100)):
        geo = T._bank_geometry(w, h)
        assert geo["n"] * geo["wb"] + geo["n"] + 1 >= 0.8 * w, (w, h)
        assert geo["cw"] <= 3 * geo["ch"]                    # a cell is never much wider than square


def test_the_classic_geometry_is_untouched():
    geo = T._geometry(188, 50)
    assert (geo["ch"], geo["cw"], geo["rows"]) == (2, 4, 20)


def test_a_tiny_terminal_draws_nothing():
    codes, _ = M.get("Tetris Wide").fn(ctx({}, w=20, h=8))
    assert (codes == T.SPACE).all()


def test_the_four_boards_are_four_different_games():
    boards = _run(40.0)
    assert len(boards) == 4
    for a in range(4):
        for b in range(a + 1, 4):
            assert not np.array_equal(boards[a]["board"], boards[b]["board"]), (a, b)
    assert len({int(b["rng"].integers(1 << 30)) for b in boards}) == 4


def test_every_board_is_playing():
    locks = [0, 0, 0, 0]
    last = [0.0] * 4

    def watch(t, boards, codes):
        for i, b in enumerate(boards):
            if b["impact"] > last[i] + 0.5:
                locks[i] += 1
            last[i] = b["impact"]

    _run(10.0, on_frame=watch)
    assert all(n >= 12 for n in locks), locks


def test_the_boards_lock_on_different_parts_of_the_beat():
    times = [[], [], [], []]
    last = [0.0] * 4

    def watch(t, boards, codes):
        for i, b in enumerate(boards):
            if b["impact"] > last[i] + 0.5:
                times[i].append(t)
            last[i] = b["impact"]

    _run(12.0, on_frame=watch)
    beat = 0.5                                              # seconds at 120 bpm
    want = (0.0, 0.5, 0.75, 0.25)                            # the share of a beat each lands on
    for i, ts in enumerate(times):
        frac = [(t % beat) / beat for t in ts[2:]]
        err = [min(abs(f - want[i]), 1.0 - abs(f - want[i])) for f in frac]
        assert np.median(err) < 0.06, (i, np.median(err))


def test_the_walls_are_a_spectrum_from_bass_to_treble():
    bands = np.linspace(1.0, 0.0, 32) ** 2                  # all the energy in the bass
    seen = {}

    def watch(t, boards, codes):
        if t > 1.0:
            geo = T._bank_geometry(188, 50)
            walls = [geo["x0"] + j * (geo["wb"] + 1) for j in range(geo["n"] + 1)]
            seen["lit"] = [int((codes[:, x] == T._WALL_ON).sum()) for x in walls]

    _run(2.0, on_frame=watch, bands=bands, bands_l=bands, bands_r=bands, peaks=bands)
    lit = seen["lit"]
    assert len(lit) == 5 and lit[0] > lit[-1], lit


def test_one_floor_runs_under_all_four_boards():
    out = {}

    def watch(t, boards, codes):
        geo = T._bank_geometry(188, 50)
        out["row"] = codes[geo["top"] + geo["rows"] * geo["ch"], geo["x0"]:geo["x0"] + geo["n"] * geo["wb"] + geo["n"] + 1].copy()

    _run(1.0, on_frame=watch)
    row = out["row"]
    assert row[0] == T._CORNER_L and row[-1] == T._CORNER_R
    assert (row == T._FOOT).sum() == 3
    assert ((row == T._FLOOR) | (row == T._FOOT) | (row == T._CORNER_L) | (row == T._CORNER_R)).all()


def test_one_board_filling_up_does_not_stop_the_others():
    states = {}

    def watch(t, boards, codes):
        states["b"] = boards
        if abs(t - 3.0) < DT / 2:
            boards[1]["board"][:T._TOP_FREE + 1, :] = 1
            boards[1]["piece"] = None
        states.setdefault("over", []).append([b["over"] is not None for b in boards])

    _run(8.0, on_frame=watch)
    over = np.array(states["over"])
    assert over[:, 1].any() and not over[:, 0].any() and not over[:, 2].any() and not over[:, 3].any()
    assert not over[-1, 1], "it restarts"


def test_silence_stops_every_board():
    log = []

    def watch(t, boards, codes):
        log.append((t, tuple((int((b["board"] > 0).sum()), b["u"]) for b in boards)))

    _run(10.0, silent_from=5.0, on_frame=watch)
    assert len({entry for t, entry in log if t > 5.4}) == 1


def test_sparks_stay_inside_the_window():
    def watch(t, boards, codes):
        assert codes.shape == (50, 188)
        for b in boards:
            live = b["sy"] >= 0
            assert (b["sy"][live] < 50).all()

    _run(90.0, on_frame=watch)


def test_the_frame_is_cheap_with_four_boards():
    cost = []
    st: dict = {}
    phase = 0.0
    for i in range(int(8.0 / DT)):
        phase = (phase + DT * 2.0) % 1.0
        c = ctx(st, t=i * DT, level=0.5, tempo_bpm=120.0, beat_phase=phase, w=188, h=50)
        t0 = time.perf_counter()
        M.get("Tetris Wide").fn(c)
        cost.append(time.perf_counter() - t0)
    assert np.mean(cost) < 0.012, np.mean(cost)


def test_without_a_tempo_the_boards_still_play_offset_from_each_other():
    st: dict = {}
    for i in range(int(6.0 / DT)):
        M.get("Tetris Wide").fn(ctx(st, t=i * DT, level=0.5, tempo_bpm=0.0, beat_phase=0.0, w=188, h=50))
    boards = [st[(f"tetris_wide{k}", 188, 50)] for k in range(4)]
    assert all((b["board"] > 0).any() or b["piece"] is not None for b in boards)
    assert len({round(b["clock"], 2) for b in boards}) == 4
