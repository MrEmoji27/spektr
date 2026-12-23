"""Falling Bricks: a wall that builds itself, a brick laid on every beat."""
from __future__ import annotations

import numpy as np
from test_jp_music import DT, H, W, ctx

import spektr_audio.modes as M
from spektr_audio.modes import falling_bricks as F


def _run(seconds, bpm=120.0, level=0.5, silent_after=None, drums=None):
    st: dict = {}
    phase, t = 0.0, 0.0
    log = []
    for i in range(int(seconds / DT)):
        phase = (phase + DT * bpm / 60.0) % 1.0
        quiet = silent_after is not None and t >= silent_after
        c = ctx(st, t=t, level=0.0 if quiet else level, tempo_bpm=bpm, beat_phase=phase,
                **({"drums": drums} if drums else {}))
        codes, _ = M.get("Falling Bricks").fn(c)
        s = st[("falling_bricks", W, H)]
        log.append((t, phase, s["impact"], int((s["board"] > 0).sum()), codes))
        t += DT
    return st, log


def test_it_is_a_wild_desktop_mode():
    m = M.get("Falling Bricks")
    assert m is not None and m.group == "wild" and not m.hidden
    assert "Falling Bricks" in M.DESKTOP_ONLY


def test_a_small_terminal_draws_nothing():
    st: dict = {}
    codes, _ = M.get("Falling Bricks").fn(ctx(st, w=20, h=8))
    assert (codes == F.SPACE).all()


def test_pieces_lock_on_the_beat():
    _, log = _run(8.0)
    hits = [t for (t, _, imp, _, _), (_, _, prev, _, _) in zip(log[1:], log) if imp > prev + 0.5]
    assert len(hits) >= 12
    off = [min(abs((t * 2.0) - round(t * 2.0)), 1.0) / 2.0 for t in hits]
    assert np.median(off) < 0.06, off          # within 0.06 s of a beat at 120 bpm


def test_lines_clear_and_the_stack_stays_low():
    st, _ = _run(60.0)
    s = st[("falling_bricks", W, H)]
    assert (s["board"] > 0).any(axis=1).sum() <= s["rows"] - F._limits(s["rows"])[2]


def test_silence_stops_the_game():
    _, log = _run(6.0, silent_after=3.0)
    after = [n for (t, _, _, n, _) in log if t > 3.2]
    assert len(set(after)) == 1


def _board(rows=12, cols=16):
    return np.zeros((rows, cols), dtype=np.int8)


def test_no_brick_has_four_cells_and_every_brick_is_one_solid_block():
    for kind, (high, wide) in F._SIZES.items():
        assert high * wide != 4, kind
        for cells in F._ROTS[kind]:
            h, w = cells.max(axis=0) + 1
            assert len(cells) == h * w and {h, w} == {high, wide}


def test_the_wall_is_always_wider_than_it_is_high():
    for w, h in ((188, 50), (120, 30), (80, 24), (60, 60), (40, 100), (24, 12), (400, 100)):
        geo = F._geometry(w, h)
        assert geo["cols"] * geo["cw"] > 2 * geo["rows"] * geo["ch"], (w, h, geo)      # a cell is twice as high as wide


def test_a_standing_brick_fills_the_open_column_and_takes_its_rows():
    for kind, deep in (("L", 5), ("B", 3)):
        board = _board()
        board[12 - deep:, :15] = 1
        turn, col, row = F._plan(board, kind)
        cells = F._ROTS[kind][turn]
        assert {(int(r) + row, int(c) + col) for r, c in cells} == {(12 - k, 15) for k in range(1, deep + 1)}


def test_the_small_bricks_leave_the_open_column_alone():
    board = _board()
    board[9:, :15] = 1
    for kind in "QH":
        turn, col, row = F._plan(board, kind)
        cells = F._ROTS[kind][turn]
        assert col + int(cells[:, 1].max()) < 15, kind


def _fresh(rows=12):
    return F._state(rows)


GEO = F._geometry(W, H)


def test_the_player_builds_without_holes_and_clears_several_rows_at_once():
    rng = np.random.default_rng(3)
    board = _board()
    holes, goes, bag = [], [], []
    for _ in range(600):
        if not bag:
            bag = list(rng.permutation(list(F._KINDS)))
        kind = bag.pop()
        if board[:F._limits(12)[2]].any():
            board[:] = 0
        turn, col, row = F._plan(board, kind)
        cells = F._ROTS[kind][turn]
        assert not board[cells[:, 0] + row, cells[:, 1] + col].any()
        board[cells[:, 0] + row, cells[:, 1] + col] = 1
        full = board.all(axis=1)
        if full.any():
            goes.append(int(full.sum()))
            keep = board[~full]
            board[:] = 0
            board[12 - len(keep):] = keep
        filled = board > 0
        holes.append(int(((~filled) & (np.cumsum(filled, axis=0) > 0)).sum()))
    assert np.mean(holes) < 0.5 and np.mean(goes) > 2.0, (np.mean(holes), goes)


def test_a_piece_falls_into_view_and_lands_on_the_beat():
    st: dict = {}
    phase, ys = 0.0, []
    for i in range(int(3.0 / DT)):
        phase = (phase + DT * 2.0) % 1.0
        c = ctx(st, t=i * DT, level=0.5, tempo_bpm=120.0, beat_phase=phase)
        M.get("Falling Bricks").fn(c)
        p = st[("falling_bricks", W, H)]["piece"]
        if i > int(1.0 / DT) and p is not None:
            cells, top, _ = F._pose(p)
            ys.append((p["u"], top + (int(cells[:, 0].max()) + 1) / 2.0))     # its centre: turning moves the top
    ups = [(u, y) for u, y in ys if u > 0.0]
    assert any(y < 2.0 for _, y in ups), "the piece should be seen near the top"
    assert any(y > 7.0 for _, y in ups), "and seen falling a long way"
    runs = [b[1] >= a[1] - 1e-6 for a, b in zip(ups, ups[1:]) if b[0] > a[0]]
    assert all(runs), "a piece never rises while it falls"


def test_a_five_row_clear_sweeps_then_collapses_and_throws_sparks():
    st = _fresh()
    st["board"][7:, :15] = 1
    st["piece"] = {"kind": "L", "turn": 1, "col": 15, "row": 7, "u": 1.0, "d": 1.0, "u_end": 0.5}
    F._lock(st, st, GEO, 0.5)
    assert st["clear"] is not None and len(st["clear"]["full"]) == 5
    assert not st["board"].any() and not st["ids"].any()
    assert (st["sy"] >= 0).sum() > 20
    assert st["impact"] > 2.0
    silent = ctx({}, level=0.5, tempo_bpm=120.0, beat_phase=0.3)
    for _ in range(int(1.0 / DT)):
        F._step(silent, st, GEO)
    assert st["clear"] is None                       # the animation ends by itself


def test_the_rows_above_a_clear_come_down_with_their_bricks():
    st = _fresh()
    st["board"][11, :15], st["board"][10, 2:5] = 1, 3
    st["ids"][11, :15], st["ids"][10, 2:5] = 7, 8
    st["laid"] = 8
    st["piece"] = {"kind": "Q", "turn": 0, "col": 15, "row": 11, "u": 1.0, "d": 1.0, "u_end": 0.5}
    F._lock(st, st, GEO, 0.5)
    assert (st["ids"][11, 2:5] == 8).all() and int((st["ids"] > 0).sum()) == 3


def test_sparks_burn_out_and_free_their_slots():
    st: dict = {}
    phase = 0.0
    for i in range(int(40.0 / DT)):
        phase = (phase + DT * 2.0) % 1.0
        M.get("Falling Bricks").fn(ctx(st, t=i * DT, level=0.5, tempo_bpm=120.0, beat_phase=phase))
    s = st[("falling_bricks", W, H)]
    assert ((s["sy"] < 0) | (s["sl"] > 0)).all()
    s["svy"][:] = 0.0
    s["sl"][s["sy"] >= 0] = 0.01
    M.get("Falling Bricks").fn(ctx(st, t=41.0, level=0.5, tempo_bpm=120.0, beat_phase=0.3))
    assert (s["sy"] < 0).all()


def test_a_full_board_drains_then_waits_then_plays_again():
    st = _fresh()
    st["board"][1, 3] = 1
    st["board"][7:, :] = 2
    c = ctx({}, level=0.5, tempo_bpm=120.0, beat_phase=0.1)
    F._spawn(c, st, st)
    assert st["over"] is not None and not st["board"].any() and st["piece"] is None
    codes, _ = M.get("Falling Bricks").fn(ctx({("falling_bricks", W, H): st}, level=0.5, tempo_bpm=120.0, beat_phase=0.2))
    assert (codes != F.SPACE).any()
    st["over"]["t"] = F._OVER_S + F._HOLD_S
    F._step(ctx({}, level=0.5, tempo_bpm=120.0, beat_phase=0.2), st, GEO)
    assert st["over"] is None


def test_no_new_piece_while_the_board_drains():
    st: dict = {}
    phase = 0.0
    for i in range(int(2.0 / DT)):
        phase = (phase + DT * 2.0) % 1.0
        M.get("Falling Bricks").fn(ctx(st, t=i * DT, level=0.5, tempo_bpm=120.0, beat_phase=phase))
    s = st[("falling_bricks", W, H)]
    s["board"][:] = 1
    s["piece"] = None
    for i in range(int(0.9 / DT)):
        phase = (phase + DT * 2.0) % 1.0
        M.get("Falling Bricks").fn(ctx(st, t=3.0 + i * DT, level=0.5, tempo_bpm=120.0, beat_phase=phase))
        if s["over"] is not None:
            assert s["piece"] is None


def test_big_terminals_draw_the_fall_in_half_rows():
    st: dict = {}
    phase, seen = 0.0, False
    for i in range(int(3.0 / DT)):
        phase = (phase + DT * 2.0) % 1.0
        codes, _ = M.get("Falling Bricks").fn(ctx(st, t=i * DT, level=0.5, tempo_bpm=120.0,
                                          beat_phase=phase, w=188, h=50))
        seen = seen or bool(((codes == ord("▀")) | (codes == ord("▄"))).any())
    assert seen


def test_bricks_are_solid_with_mortar_between_them():
    kind, ids = np.zeros((2, 6), int), np.zeros((2, 6), int)
    kind[1, :5], ids[1, :5] = 3, (1, 1, 1, 2, 2)          # a three and a two, side by side on the floor
    for ch, cw in ((2, 4), (4, 8)):
        glyph, light = F._wall(kind, ids, ch, cw)
        row = glyph[ch]                                    # the top text row of the lower course
        assert (row[:3 * cw - 1] == F._BLOCK).all() and row[3 * cw - 1] == F._HALF     # no seam inside a brick
        assert row[5 * cw - 1] == F._HALF and (row[5 * cw:] == F.SPACE).all()
        assert (glyph[2 * ch - 1, :3 * cw - 1] == F._UPPER).all()                      # half a row of mortar under it
        assert light[ch, 1] > light[ch + 1, 1] or ch == 1
        assert (glyph[:ch] == F.SPACE).all()


def test_a_brick_hangs_on_a_rope_until_it_is_laid():
    st: dict = {}
    phase, roped = 0.0, 0
    for i in range(int(4.0 / DT)):
        phase = (phase + DT * 2.0) % 1.0
        codes, _ = M.get("Falling Bricks").fn(ctx(st, t=i * DT, level=0.5, tempo_bpm=120.0, beat_phase=phase))
        inside = codes[GEO["top"]:GEO["top"] + GEO["rows"] * GEO["ch"], GEO["left"]:GEO["left"] + GEO["cols"] * GEO["cw"]]
        cols = np.flatnonzero((inside == F._ROPE).any(axis=0))
        assert len(cols) <= 1
        roped += len(cols)
    assert roped > 60


def test_a_kick_brings_the_big_bricks():
    pl = {"rng": np.random.default_rng(1), "bag": []}
    hit = dict(level=0.5, onsets=1, onset_strength=0.9)
    big = [F._pick(ctx({}, drums={"kick": 0.9, "snare": 0.0, "hat": 0.0}, **hit), pl) for _ in range(20)]
    small = [F._pick(ctx({}, drums={"kick": 0.0, "snare": 0.0, "hat": 0.9}, **hit), pl) for _ in range(20)]
    assert set(big) == {"L", "S"} and set(small) == {"Q", "H"}
