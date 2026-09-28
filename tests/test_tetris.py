"""Tetris: a self-playing board that locks a piece on every beat."""
from __future__ import annotations

import numpy as np
from test_jp_music import DT, H, W, ctx

import spektr_audio.modes as M
from spektr_audio.modes import tetris as T


def _run(seconds, bpm=120.0, level=0.5, silent_after=None, drums=None):
    st: dict = {}
    phase, t = 0.0, 0.0
    log = []
    for i in range(int(seconds / DT)):
        phase = (phase + DT * bpm / 60.0) % 1.0
        quiet = silent_after is not None and t >= silent_after
        c = ctx(st, t=t, level=0.0 if quiet else level, tempo_bpm=bpm, beat_phase=phase,
                **({"drums": drums} if drums else {}))
        codes, _ = M.get("Tetris").fn(c)
        s = st[("tetris", W, H)]
        log.append((t, phase, s["impact"], int((s["board"] > 0).sum()), codes))
        t += DT
    return st, log


def test_it_is_a_wild_desktop_mode():
    m = M.get("Tetris")
    assert m is not None and m.group == "wild" and not m.hidden
    assert "Tetris" in M.DESKTOP_ONLY


def test_a_small_terminal_draws_nothing():
    st: dict = {}
    codes, _ = M.get("Tetris").fn(ctx(st, w=20, h=8))
    assert (codes == T.SPACE).all()


def test_pieces_lock_on_the_beat():
    _, log = _run(8.0)
    hits = [t for (t, _, imp, _, _), (_, _, prev, _, _) in zip(log[1:], log) if imp > prev + 0.5]
    assert len(hits) >= 12
    off = [min(abs((t * 2.0) - round(t * 2.0)), 1.0) / 2.0 for t in hits]
    assert np.median(off) < 0.06, off          # within 0.06 s of a beat at 120 bpm


def test_lines_clear_and_the_stack_stays_low():
    st, _ = _run(60.0)
    s = st[("tetris", W, H)]
    assert (s["board"] > 0).any(axis=1).sum() <= s["rows"] - T._TOP_FREE


def test_silence_stops_the_game():
    _, log = _run(6.0, silent_after=3.0)
    after = [n for (t, _, _, n, _) in log if t > 3.2]
    assert len(set(after)) == 1


def test_the_ai_fills_the_only_gap():
    board = np.zeros((20, T._COLS), dtype=np.int8)
    board[19, :9] = 1
    turn, col, row = T._plan(board, "I")
    cells = T._ROTS["I"][turn]
    landed = {(int(r) + row, int(c) + col) for r, c in cells}
    assert (19, 9) in landed          # the upright I drops into the well


def test_every_piece_has_distinct_turns():
    for kind, turns in T._ROTS.items():
        assert len(turns) == {"I": 2, "O": 1, "T": 4, "S": 2, "Z": 2, "J": 4, "L": 4}[kind]
