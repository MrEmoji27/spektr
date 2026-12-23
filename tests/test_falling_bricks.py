"""Falling Bricks: a self-playing board that locks a piece on every beat."""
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
    assert (s["board"] > 0).any(axis=1).sum() <= s["rows"] - F._TOP_FREE


def test_silence_stops_the_game():
    _, log = _run(6.0, silent_after=3.0)
    after = [n for (t, _, _, n, _) in log if t > 3.2]
    assert len(set(after)) == 1


def test_the_ai_fills_a_four_deep_well_with_the_i():
    board = np.zeros((20, F._COLS), dtype=np.int8)
    board[16:, :9] = 1
    turn, col, row = F._plan(board, "I")
    cells = F._ROTS["I"][turn]
    landed = {(int(r) + row, int(c) + col) for r, c in cells}
    assert landed == {(16, 9), (17, 9), (18, 9), (19, 9)}      # four lines at once


def test_the_ai_keeps_the_well_open_for_other_pieces():
    board = np.zeros((20, F._COLS), dtype=np.int8)
    board[16:, :9] = 1
    for kind in "OTSZJL":
        turn, col, row = F._plan(board, kind)
        cells = F._ROTS[kind][turn]
        assert col + int(cells[:, 1].max()) < F._COLS - 1, kind


def _fresh(rows=20):
    return F._state(rows)


GEO = F._geometry(W, H)


def test_the_player_keeps_the_board_clean_and_finds_four_line_clears():
    rng = np.random.default_rng(3)
    board = np.zeros((20, F._COLS), dtype=np.int8)
    holes, fours, bag = [], 0, []
    for _ in range(600):
        if not bag:
            bag = list(rng.permutation(list(F._KINDS)))
        kind = bag.pop()
        if board[:F._TOP_FREE].any():
            board[:] = 0
        turn, col, row = F._plan(board, kind)
        cells = F._ROTS[kind][turn]
        board[cells[:, 0] + row, cells[:, 1] + col] = 1
        full = board.all(axis=1)
        fours += int(full.sum() == 4)
        if full.any():
            keep = board[~full]
            board[:] = 0
            board[20 - len(keep):] = keep
        filled = board > 0
        holes.append(int(((~filled) & (np.cumsum(filled, axis=0) > 0)).sum()))
    assert np.mean(holes) < 1.5 and fours >= 5, (np.mean(holes), fours)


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
    assert any(y > 10.0 for _, y in ups), "and seen falling a long way"
    runs = [b[1] >= a[1] - 1e-6 for a, b in zip(ups, ups[1:]) if b[0] > a[0]]
    assert all(runs), "a piece never rises while it falls"


def test_a_four_line_clear_sweeps_then_collapses_and_throws_sparks():
    st = _fresh()
    st["board"][16:, :9] = 1
    st["piece"] = {"kind": "I", "turn": 1, "col": 9, "row": 16, "u": 1.0, "d": 1.0, "u_end": 0.5}
    F._lock(st, st, GEO, 0.5)
    assert st["clear"] is not None and len(st["clear"]["full"]) == 4
    assert not st["board"].any()
    assert (st["sy"] >= 0).sum() > 20
    assert st["impact"] > 2.0
    silent = ctx({}, level=0.5, tempo_bpm=120.0, beat_phase=0.3)
    for _ in range(int(1.0 / DT)):
        F._step(silent, st, GEO)
    assert st["clear"] is None                       # the animation ends by itself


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
    st["board"][2, 3] = 1
    st["board"][10:, :] = 2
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


def test_cells_have_a_lit_and_a_shaded_edge():
    for ch, cw in ((1, 2), (2, 4), (3, 6)):
        b = F._bevel(ch, cw)
        assert b.shape == (ch, cw)
        assert b[0, 0] > b[-1, -1]


def test_every_piece_has_distinct_turns():
    for kind, turns in F._ROTS.items():
        assert len(turns) == {"I": 2, "O": 1, "T": 4, "S": 2, "Z": 2, "J": 4, "L": 4}[kind]
