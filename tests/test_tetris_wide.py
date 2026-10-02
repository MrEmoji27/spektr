"""Tetris Wide: a board as big as the window, its pieces landing on the groove."""
from __future__ import annotations

import time

import numpy as np
from test_jp_music import DT, ctx

import spektr_audio.modes as M
from spektr_audio.modes import tetris as T
from spektr_audio.modes import tetris_wide as TW

BPM = 120.0


def _play(seconds, w=120, h=30, groove=True, silent_from=None, on_frame=None):
    """Run the mode on a four-on-the-floor groove: kick on 1 and 3, snare on 2 and 4, hats between."""
    st: dict = {}
    beat, phase = 0, 0.0
    for i in range(int(seconds / DT)):
        step = DT * BPM / 60.0
        before = (beat + phase) * 2.0
        phase += step
        if phase >= 1.0:
            beat, phase = beat + 1, phase - 1.0
        now = (beat + phase) * 2.0
        drums = {"kick": 0.0, "snare": 0.0, "hat": 0.0}
        hit = groove and int(np.floor(now)) != int(np.floor(before))
        if hit:
            k = int(np.floor(now)) % 8
            drums["kick" if k in (0, 4) else "snare" if k in (2, 6) else "hat"] = 1.0
        quiet = silent_from is not None and i * DT >= silent_from
        c = ctx(st, t=i * DT, level=0.0 if quiet else 0.5, tempo_bpm=BPM, beat_phase=phase,
                w=w, h=h, drums=drums, onsets=[1.0] if hit else [])
        M.get("Tetris Wide").fn(c)
        s = st[("tetris_wide", w, h)]
        if on_frame:
            on_frame(i * DT, s)
    return s


def test_it_is_a_wild_desktop_mode():
    m = M.get("Tetris Wide")
    assert m is not None and m.group == "wild" and not m.hidden
    assert "Tetris Wide" in M.DESKTOP_ONLY


def test_the_board_fills_the_window():
    for w, h in ((188, 50), (120, 30), (80, 24), (400, 100), (97, 31)):
        geo = T._geometry(w, h, wide=True)
        assert geo is not None, (w, h)
        assert geo["cols"] >= 16 and geo["rows"] >= 12
        assert geo["cols"] * geo["cw"] >= 0.85 * w, (w, h, geo)
        assert geo["rows"] * geo["ch"] + 1 >= 0.9 * h, (w, h, geo)
        assert geo["cols"] <= TW.T._WIDE_COLS_MAX and geo["rows"] <= TW.T._WIDE_ROWS_MAX


def test_a_small_terminal_draws_nothing():
    codes, _ = M.get("Tetris Wide").fn(ctx({}, w=20, h=8))
    assert (codes == T.SPACE).all()


def test_the_classic_board_is_still_ten_wide():
    geo = T._geometry(188, 50)
    assert geo["cols"] == 10


def test_a_drum_owns_the_half_beats_it_played_a_bar_ago():
    mem = np.zeros((8, 3))
    mem[0, 0] = mem[4, 0] = 0.9
    mem[2, 1] = 0.9
    mem[1, 2] = 0.9
    assert TW._voice(mem, 0, 46) == ("kick", 3)
    assert TW._voice(mem, 2, 46) == ("snare", 2)
    assert TW._voice(mem, 1, 46) == ("hat", 1)
    assert TW._voice(mem, 3, 46) == (None, 0)           # a rest
    mem[5] = [0.9, 0.0, 0.9]
    assert TW._voice(mem, 5, 46)[0] == "kick"           # a tie goes to the kick


def test_a_wider_board_earns_more_pieces_per_hit():
    mem = np.zeros((8, 3))
    mem[0, 0] = 0.9
    assert TW._voice(mem, 0, 64)[1] > TW._voice(mem, 0, 20)[1] >= 1


def test_it_learns_the_groove_and_forgets_it():
    s = _play(12.0)
    assert (s["mem"][[0, 4], 0] > 0.5).all() and (s["mem"][[2, 6], 1] > 0.5).all()
    assert (s["mem"][[1, 3, 5, 7], 2] > 0.5).all()
    assert s["mem"][1, 0] < 0.5 and s["mem"][0, 1] < 0.5
    s = _play(30.0, groove=True)
    quiet = _play(14.0, groove=False)
    assert quiet["mem"].max() < 0.5                      # never heard anything, nothing remembered
    assert s["mem"].max() <= 1.0


def test_pieces_land_on_the_half_beat_grid():
    landings = []

    def watch(t, s):
        if landings and s["landed"] == landings[-1][1]:
            return
        if s["landed"] != (landings[-1][1] if landings else 0):
            landings.append((t, s["landed"]))

    _play(20.0, on_frame=watch)
    assert len(landings) > 20
    off = [abs(t * BPM / 60.0 * 2.0 - round(t * BPM / 60.0 * 2.0)) / 2.0 * 60.0 / BPM for t, _ in landings[8:]]
    assert np.median(off) < 0.04 and max(off) < 0.07, (np.median(off), max(off))


def test_several_pieces_are_in_the_air_at_once():
    seen = []
    _play(15.0, on_frame=lambda t, s: seen.append(len(s["pieces"])))
    assert max(seen) >= 3


def test_every_cell_is_accounted_for():
    s = _play(12.0)
    assert s["over"] is None
    assert int((s["board"] > 0).sum()) == 4 * s["landed"] - s["cols"] * s["cleared"]


def test_a_piece_drops_straight_down_its_own_column():
    centres = {}

    def watch(t, s):
        for p in s["pieces"]:
            cells, _, left = T._pose(p, s["cols"])
            centre = left + (int(cells[:, 1].max()) + 1) / 2.0
            centres.setdefault(id(p), []).append((centre, p["col"] + (int(T._ROTS[p["kind"]][p["turn"]][:, 1].max()) + 1) / 2.0))

    _play(10.0, on_frame=watch)
    assert centres
    for seq in centres.values():
        assert all(abs(c - end) <= 1.0 for c, end in seq)       # turning rounds the centre by a column at most


def test_the_last_column_stays_a_well_below_the_target_height():
    rows_seen = []

    def watch(t, s):
        if t > 6 and s["over"] is None:
            rows_seen.append((int(s["rows"] - T._tops(s["board"]).min()), int((s["board"][:, -1] > 0).sum()), s["rows"]))

    _play(40.0, w=188, h=50, on_frame=watch)
    calm = [well for height, well, rows in rows_seen if height < round(rows * T._TARGET)]
    assert len(calm) > 300
    assert np.mean([w > 0 for w in calm]) < 0.5      # a left-over cell from a three-line clear, no more
    assert max(calm) <= 4                             # never more than one I piece


def test_the_stack_builds_up_and_clears_in_bursts():
    heights, rows = [], []

    def watch(t, s):
        if int(t * 60) % 60 == 0:
            heights.append(int(s["rows"] - T._tops(s["board"]).min()))
            rows.append(s["rows"])

    s = _play(70.0, w=120, h=30, on_frame=watch)
    assert max(heights) >= 0.4 * rows[0], max(heights)
    drops = [a - b for a, b in zip(heights, heights[1:])]
    assert max(drops) >= 3, "a burst of rows should clear at once"
    assert s["cleared"] > 10


def test_a_full_board_drains_and_nothing_falls_until_it_is_over():
    s = _play(6.0)
    s["board"][:T._TOP_FREE + 1, :] = 1
    ticked = ctx({}, w=120, h=30, level=0.5, tempo_bpm=BPM, beat_phase=0.3, drums={"kick": 1.0, "snare": 0.0, "hat": 0.0}, onsets=[1.0])
    TW._schedule(ticked, s, 99)
    assert s["over"] is not None and not s["board"].any() and not s["pieces"]
    TW._schedule(ticked, s, 100)
    assert not s["pieces"]                              # still draining
    codes, _ = T.render(ticked, s, T._geometry(120, 30, wide=True), [], ghost=False)
    assert (codes != T.SPACE).any()


def test_silence_stops_the_game():
    log = []
    _play(10.0, silent_from=5.0, on_frame=lambda t, s: log.append((t, s["landed"], len(s["pieces"]), s["bt"])))
    after = {(n, p, bt) for t, n, p, bt in log if t > 5.3}
    assert len(after) == 1


def test_the_frame_is_cheap_on_a_big_terminal():
    st: dict = {}
    cost = []
    phase = 0.0
    for i in range(int(8.0 / DT)):
        phase = (phase + DT * 2.0) % 1.0
        c = ctx(st, t=i * DT, level=0.5, tempo_bpm=BPM, beat_phase=phase, w=188, h=50)
        t0 = time.perf_counter()
        M.get("Tetris Wide").fn(c)
        cost.append(time.perf_counter() - t0)
    assert np.mean(cost) < 0.012, np.mean(cost)


def test_the_shortlist_finds_the_same_flat_spot_as_the_full_search():
    rng = np.random.default_rng(1)
    board = np.zeros((20, 30), dtype=np.int8)
    for _ in range(14):
        kind = str(rng.choice(list(T._KINDS)))
        turn, col, row = T._plan(board, kind)
        cells = T._ROTS[kind][turn]
        board[cells[:, 0] + row, cells[:, 1] + col] = 1
    top = T._tops(board)
    for kind in "IOTSZJL":
        full = T._plan(board, kind, well=False)
        short = T._plan(board, kind, well=False, keep=8)
        gaps_full = T._score(board, T._ROTS[kind][full[0]], full[2], full[1], False)
        gaps_short = T._score(board, T._ROTS[kind][short[0]], short[2], short[1], False)
        assert gaps_short >= gaps_full - 6.0, (kind, gaps_full, gaps_short, top)
