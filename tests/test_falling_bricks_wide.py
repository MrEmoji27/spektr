"""Falling Bricks Wide: four boards merged into one well, four times as wide."""
from __future__ import annotations

import time

import numpy as np
from test_jp_music import DT, ctx

import spektr_audio.modes as M
from spektr_audio.modes import falling_bricks as F


def _run(seconds, w=188, h=50, bpm=120.0, level=0.5, silent_from=None, on_frame=None, **kw):
    """Play the mode; ``on_frame(t, well, codes)`` sees the shared state each frame."""
    st: dict = {}
    phase = 0.0
    well = None
    for i in range(int(seconds / DT)):
        phase = (phase + DT * bpm / 60.0) % 1.0
        quiet = silent_from is not None and i * DT >= silent_from
        c = ctx(st, t=i * DT, level=0.0 if quiet else level, tempo_bpm=bpm, beat_phase=phase,
                w=w, h=h, **kw)
        codes, _ = M.get("Falling Bricks Wide").fn(c)
        well = st[("falling_bricks_wide", w, h)]
        if on_frame:
            on_frame(i * DT, well, codes)
    return well


def test_it_is_a_wild_desktop_mode():
    m = M.get("Falling Bricks Wide")
    assert m is not None and m.group == "wild" and not m.hidden
    assert "Falling Bricks Wide" in M.DESKTOP_ONLY


def test_one_well_four_boards_wide_and_fewer_lanes_when_narrow():
    for w, h, n in ((188, 50, 4), (120, 30, 4), (82, 24, 4), (81, 24, 3), (62, 24, 3),
                    (61, 24, 2), (42, 24, 2), (41, 24, 1), (22, 24, 1)):
        geo = F._well_geometry(w, h)
        assert geo is not None and geo["n"] == n and geo["cols"] == n * F._COLS, (w, h, geo)
        assert geo["left"] >= 1 and geo["left"] + geo["cols"] * geo["cw"] < w
    assert F._well_geometry(21, 24) is None and F._well_geometry(120, 10) is None


def test_the_cells_are_the_classic_size_never_stretched():
    for w, h in ((188, 50), (400, 100), (100, 24), (150, 40)):
        geo, classic = F._well_geometry(w, h), F._geometry(w, h)
        assert geo["cw"] == 2 * geo["ch"]
        assert geo["ch"] <= classic["ch"] and geo["rows"] == min(F._ROWS_MAX, (h - 1) // geo["ch"])
    assert (F._well_geometry(188, 50)["ch"], F._geometry(188, 50)["ch"]) == (2, 2)


def test_the_classic_geometry_is_untouched():
    geo = F._geometry(188, 50)
    assert (geo["ch"], geo["cw"], geo["rows"]) == (2, 4, 20)


def test_a_tiny_terminal_draws_nothing():
    codes, _ = M.get("Falling Bricks Wide").fn(ctx({}, w=20, h=8))
    assert (codes == F.SPACE).all()


def test_it_is_one_board_with_no_walls_inside():
    seen = {}

    def watch(t, well, codes):
        geo = F._well_geometry(188, 50)
        inside = codes[geo["top"]:geo["top"] + geo["rows"] * geo["ch"],
                       geo["left"]:geo["left"] + geo["cols"] * geo["cw"]]
        seen["walls"] = int(np.isin(inside, (F._WALL_ON, F._WALL_OFF)).sum())
        seen["shape"] = well["board"].shape

    _run(3.0, on_frame=watch)
    assert seen["shape"] == (20, 40) and seen["walls"] == 0


def test_four_players_each_with_their_own_pieces():
    well = _run(20.0)
    players = well["players"]
    assert len(players) == 4
    assert len({int(p["rng"].integers(1 << 30)) for p in players}) == 4
    assert len({p["mid"] for p in players}) == 4


def test_every_player_plays_in_its_own_lane():
    spawns = [0, 0, 0, 0]
    last = [None] * 4
    where = [[], [], [], []]

    def watch(t, well, codes):
        for i, pl in enumerate(well["players"]):
            p = pl["piece"]
            if p is not None and p is not last[i]:
                spawns[i] += 1
                where[i].append(p["col"])
                lo, hi = pl["lane"]
                assert lo <= p["col"] and p["col"] + 4 <= hi + 3, (i, p["col"], pl["lane"])
            last[i] = p

    _run(10.0, on_frame=watch)
    assert all(n >= 12 for n in spawns), spawns
    centres = [np.median(w) for w in where]
    assert centres == sorted(centres)                        # left to right, lane by lane


def test_the_players_land_on_different_parts_of_the_beat():
    times = [[], [], [], []]
    last = [None] * 4

    def watch(t, well, codes):
        for i, pl in enumerate(well["players"]):
            p = pl["piece"]
            if p is not None and p is not last[i]:
                times[i].append(t)
            last[i] = p

    _run(12.0, on_frame=watch)
    beat = 0.5
    want = (0.0, 0.5, 0.75, 0.25)
    for i, ts in enumerate(times):
        frac = [(t % beat) / beat for t in ts[2:]]
        err = [min(abs(f - want[i]), 1.0 - abs(f - want[i])) for f in frac]
        assert np.median(err) < 0.06, (i, np.median(err))


def test_lines_clear_across_the_whole_width_and_pieces_never_overlap():
    seen = {"clears": 0, "bad": 0}
    prev = {"n": 0, "clear": None, "over": None}

    def watch(t, well, codes):
        n = int((well["board"] > 0).sum())
        clear, over = well["clear"], well["over"]
        if clear is not None and clear is not prev["clear"]:
            seen["clears"] += 1
            assert clear["old"][clear["full"]].all()
        elif over is None and prev["over"] is None and (n - prev["n"]) % 4:
            seen["bad"] += 1
        prev.update(n=n, clear=clear, over=over)

    _run(60.0, w=100, h=24, on_frame=watch)
    assert seen["clears"] >= 5 and seen["bad"] == 0, seen


def test_the_merged_well_keeps_going():
    seen = {"over": 0, "last": None}

    def watch(t, well, codes):
        if well["over"] is not None and well["over"] is not seen["last"]:
            seen["over"] += 1
        seen["last"] = well["over"]

    _run(120.0, w=100, h=24, on_frame=watch)
    assert seen["over"] <= 2, seen


def test_a_full_well_drains_for_everyone_then_plays_again():
    states = {}

    def watch(t, well, codes):
        if abs(t - 3.0) < DT / 2:
            well["board"][:F._TOP_FREE + 1, 1:] = 1
        if well["over"] is not None:
            states["pieces"] = [p["piece"] for p in well["players"]]
        states.setdefault("over", []).append(well["over"] is not None)

    _run(8.0, on_frame=watch)
    assert any(states["over"]) and not states["over"][-1]
    assert states["pieces"] == [None] * 4


def test_the_walls_are_bass_on_the_left_treble_on_the_right():
    bands = np.linspace(1.0, 0.0, 32) ** 2
    seen = {}

    def watch(t, well, codes):
        if t > 1.0:
            geo = F._well_geometry(188, 50)
            walls = (geo["left"] - 1, geo["left"] + geo["cols"] * geo["cw"])
            seen["lit"] = [int((codes[:, x] == F._WALL_ON).sum()) for x in walls]

    _run(2.0, on_frame=watch, bands=bands, bands_l=bands, bands_r=bands, peaks=bands)
    assert seen["lit"][0] > seen["lit"][1], seen


def test_one_floor_with_no_feet():
    out = {}

    def watch(t, well, codes):
        geo = F._well_geometry(188, 50)
        x0, x1 = geo["left"] - 1, geo["left"] + geo["cols"] * geo["cw"]
        out["row"] = codes[geo["top"] + geo["rows"] * geo["ch"], x0:x1 + 1].copy()

    _run(1.0, on_frame=watch)
    row = out["row"]
    assert row[0] == F._CORNER_L and row[-1] == F._CORNER_R
    assert (row[1:-1] == F._FLOOR).all()


def test_silence_stops_every_player():
    log = []

    def watch(t, well, codes):
        log.append((t, int((well["board"] > 0).sum()), tuple(p["u"] for p in well["players"])))

    _run(10.0, silent_from=5.0, on_frame=watch)
    assert len({entry[1:] for entry in log if entry[0] > 5.4}) == 1


def test_sparks_stay_inside_the_window():
    def watch(t, well, codes):
        assert codes.shape == (50, 188)
        live = well["sy"] >= 0
        assert (well["sy"][live] < 50).all()

    _run(90.0, on_frame=watch)


def test_the_frame_is_cheap():
    cost = []
    st: dict = {}
    phase = 0.0
    for i in range(int(8.0 / DT)):
        phase = (phase + DT * 2.0) % 1.0
        c = ctx(st, t=i * DT, level=0.5, tempo_bpm=120.0, beat_phase=phase, w=188, h=50)
        t0 = time.perf_counter()
        M.get("Falling Bricks Wide").fn(c)
        cost.append(time.perf_counter() - t0)
    assert np.mean(cost) < 0.012, np.mean(cost)


def test_without_a_tempo_the_players_still_play_offset_from_each_other():
    st: dict = {}
    for i in range(int(6.0 / DT)):
        M.get("Falling Bricks Wide").fn(ctx(st, t=i * DT, level=0.5, tempo_bpm=0.0, beat_phase=0.0, w=188, h=50))
    well = st[("falling_bricks_wide", 188, 50)]
    assert (well["board"] > 0).any()
    assert len({round(p["clock"], 2) for p in well["players"]}) == 4
