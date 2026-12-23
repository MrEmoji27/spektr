"""Falling Bricks Wide: four cranes building one wide wall."""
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


def test_one_wall_and_fewer_cranes_when_narrow():
    for w, h, n in ((188, 50, 4), (120, 30, 4), (82, 24, 4), (81, 24, 3), (62, 24, 3), (61, 24, 2), (42, 24, 2)):
        geo = F._well_geometry(w, h)
        assert geo is not None and geo["n"] == n and geo["cols"] == n * F._LANE, (w, h, geo)
        assert geo["left"] >= 1 and geo["left"] + geo["cols"] * geo["cw"] < w
        assert geo["cols"] * geo["cw"] > 2 * geo["rows"] * geo["ch"], "the wall is wider than it is high"
    assert F._well_geometry(41, 24) is None and F._well_geometry(120, 8) is None


def test_too_narrow_for_two_cranes_is_one_wall_with_one():
    codes, _ = M.get("Falling Bricks Wide").fn(ctx({}, w=41, h=24))
    assert (codes == F._FLOOR).any()


def test_the_wall_fills_a_wide_window():
    for w, h in ((188, 50), (160, 45), (120, 30)):
        geo = F._well_geometry(w, h)
        assert geo["cols"] * geo["cw"] >= 0.6 * w and geo["rows"] * geo["ch"] >= 0.6 * h, (w, h, geo)
        assert 2 * geo["ch"] >= geo["cw"] / 1.5, "a cell is never stretched far from square"


def test_a_tiny_terminal_draws_nothing():
    codes, _ = M.get("Falling Bricks Wide").fn(ctx({}, w=20, h=8))
    assert (codes == F.SPACE).all()


def test_it_is_one_board_with_no_walls_inside():
    seen = {}

    def watch(t, well, codes):
        geo = F._well_geometry(188, 50)
        inside = codes[geo["top"]:geo["top"] + geo["rows"] * geo["ch"],
                       geo["left"]:geo["left"] + geo["cols"] * geo["cw"]]
        seen["walls"] = int((inside == F._WALL_ON).sum())
        assert int((inside == F._ROPE).any(axis=0).sum()) <= 4, "a rope a crane, and no other line"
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
                assert lo <= p["col"] < hi, (i, p["col"], pl["lane"])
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


def test_rows_clear_across_the_whole_width_and_bricks_never_overlap(monkeypatch):
    seen = {"clears": 0, "clear": None}
    lock = F._lock

    def checked(st, pl, geo, period):
        p = pl["piece"]
        cells = F._ROTS[p["kind"]][p["turn"]]
        assert not st["board"][cells[:, 0] + p["row"], cells[:, 1] + p["col"]].any(), "laid on another brick"
        return lock(st, pl, geo, period)

    monkeypatch.setattr(F, "_lock", checked)

    def watch(t, well, codes):
        clear = well["clear"]
        if clear is not None and clear is not seen["clear"]:
            seen["clears"] += 1
            assert clear["old"][clear["full"]].all()
        seen["clear"] = clear

    _run(60.0, w=100, h=24, on_frame=watch)
    assert seen["clears"] >= 5, seen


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
            well["board"][:F._limits(20)[2] + 1, 1:] = 1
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


def test_with_no_tempo_the_cranes_work_on_their_own_timers():
    for name in ("Falling Bricks", "Falling Bricks Wide"):
        st: dict = {}
        frames = {M.get(name).fn(ctx(st, t=i / 60, dt=1 / 60, level=0.5, w=188, h=50))[0].tobytes() for i in range(120)}
        assert len(frames) > 20, name
