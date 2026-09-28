"""Tetris: a board that plays itself, one piece a beat."""
from __future__ import annotations

import numpy as np

from ..audio.drums import named
from ..render import SPACE
from . import Ctx, empty, mode
from .jp import recede_index

_BLOCK = ord("█")
_GHOST = ord("▒")
_WALL_ON = ord("┃")
_WALL_OFF = ord("│")

_COLS = 10
_ROWS_MAX = 20
_TOP_FREE = 4

_SHAPES = {
    "I": ((0, 0), (0, 1), (0, 2), (0, 3)),
    "O": ((0, 0), (0, 1), (1, 0), (1, 1)),
    "T": ((0, 1), (1, 0), (1, 1), (1, 2)),
    "S": ((0, 1), (0, 2), (1, 0), (1, 1)),
    "Z": ((0, 0), (0, 1), (1, 1), (1, 2)),
    "J": ((0, 0), (1, 0), (1, 1), (1, 2)),
    "L": ((0, 2), (1, 0), (1, 1), (1, 2)),
}
_KINDS = tuple(_SHAPES)
_BY_DRUM = {"kick": "IO", "snare": "TSZ", "hat": "LJ"}
_TINT = np.linspace(0.18, 0.95, len(_KINDS)).astype(np.float32)

_PERIOD = (0.3, 1.2)
_PERIOD_FREE_S = 0.6
_DROP_S = 0.07
_GLIDE = 0.5
_ROTATE_S = 0.07
_FLASH_S = 0.3
_HIT_S = 0.18
_IMPACT_S = 0.14
_OVER_S = 0.7
_SEED = 7

_W_HEIGHT, _W_LINES, _W_HOLES, _W_BUMP = -0.51, 0.76, -0.36, -0.18


def _rotations(cells) -> list[np.ndarray]:
    """The distinct turns of a piece, each as an ``(4, 2)`` array with its top-left at 0."""
    seen, out = set(), []
    cur = np.array(cells)
    for _ in range(4):
        cur = cur - cur.min(axis=0)
        key = frozenset(map(tuple, cur.tolist()))
        if key not in seen:
            seen.add(key)
            out.append(cur.copy())
        cur = np.stack([cur[:, 1], -cur[:, 0]], axis=1)
    return out


_ROTS = {k: _rotations(v) for k, v in _SHAPES.items()}


def _fits(board: np.ndarray, cells: np.ndarray, r: int, c: int) -> bool:
    rr, cc = cells[:, 0] + r, cells[:, 1] + c
    return bool(rr.max() < board.shape[0] and cc.max() < _COLS and (board[rr, cc] == 0).all())


def _landing(board: np.ndarray, cells: np.ndarray, c: int) -> int | None:
    """The row a piece dropped down column ``c`` rests on, or None if it does not fit."""
    if not _fits(board, cells, 0, c):
        return None
    r = 0
    while _fits(board, cells, r + 1, c):
        r += 1
    return r


def _score(board: np.ndarray, cells: np.ndarray, r: int, c: int) -> float:
    b = board.copy()
    b[cells[:, 0] + r, cells[:, 1] + c] = 1
    full = b.all(axis=1)
    lines = int(full.sum())
    rows = board.shape[0]
    b = np.vstack([np.zeros((lines, _COLS), dtype=b.dtype), b[~full]])
    filled = b > 0
    top = np.where(filled.any(axis=0), filled.argmax(axis=0), rows)
    heights = rows - top
    holes = int(sum((~filled[t:, x]).sum() for x, t in enumerate(top) if t < rows))
    bump = int(np.abs(np.diff(heights)).sum())
    return _W_HEIGHT * float(heights.sum()) + _W_LINES * lines + _W_HOLES * holes + _W_BUMP * bump


def _plan(board: np.ndarray, kind: str) -> tuple[int, int, int] | None:
    """The best ``(turn, column, row)`` to put a piece, or None if there is nowhere."""
    best, pick = -1e9, None
    for i, cells in enumerate(_ROTS[kind]):
        for c in range(_COLS - int(cells[:, 1].max())):
            r = _landing(board, cells, c)
            if r is None:
                continue
            s = _score(board, cells, r, c)
            if s > best:
                best, pick = s, (i, c, r)
    return pick


def _state(rows: int) -> dict:
    return {"board": np.zeros((rows, _COLS), dtype=np.int8), "hit": np.zeros((rows, _COLS), np.float32),
            "rng": np.random.default_rng(_SEED), "bag": [], "piece": None, "clock": 0.0,
            "prev": 0.0, "flash": [], "over": [], "impact": 0.0, "rows": rows}


def _pick(ctx: Ctx, st: dict) -> str:
    """The next piece: a drum choosing its own family, else the bag."""
    drum = named(ctx.drums or {}) if ctx.onsets else []
    if drum and drum[0] in _BY_DRUM:
        return str(st["rng"].choice(list(_BY_DRUM[drum[0]])))
    if not st["bag"]:
        st["bag"] = list(st["rng"].permutation(list(_KINDS)))
    return str(st["bag"].pop())


def _spawn(ctx: Ctx, st: dict, period: float) -> None:
    board = st["board"]
    if board[:_TOP_FREE].any():
        st["over"] = [(r, c, int(board[r, c])) for r, c in zip(*np.nonzero(board))]
        st["over_t"] = 0.0
        board[:] = 0
        st["hit"][:] = 0.0
    kind = _pick(ctx, st)
    plan = _plan(board, kind)
    if plan is None:
        st["piece"] = None
        return
    turn, col, row = plan
    start = (_COLS - int(_ROTS[kind][0][:, 1].max()) - 1) // 2
    st["piece"] = {"kind": kind, "turn": turn, "col": col, "row": row, "start": start,
                   "age": 0.0, "y": 0.0, "vy": 0.0, "dropping": False, "period": period}


def _lock(st: dict) -> None:
    p = st["piece"]
    board = st["board"]
    cells = _ROTS[p["kind"]][p["turn"]]
    rr, cc = cells[:, 0] + p["row"], cells[:, 1] + p["col"]
    board[rr, cc] = _KINDS.index(p["kind"]) + 1
    st["hit"][rr, cc] = 1.0
    st["impact"] = 1.0
    st["piece"] = None
    full = np.flatnonzero(board.all(axis=1))
    if full.size:
        st["flash"] = [(int(r), board[r].copy(), 0.0) for r in full]
        keep = np.flatnonzero(~board.all(axis=1))
        shifted = np.zeros_like(board)
        hit = np.zeros_like(st["hit"])
        if keep.size:
            shifted[-keep.size:] = board[keep]
            hit[-keep.size:] = st["hit"][keep]
        board[:] = shifted
        st["hit"][:] = hit


def _step(ctx: Ctx, st: dict) -> None:
    dt = 0.0 if ctx.silent else max(ctx.dt, 0.0)
    tempo = ctx.tempo_bpm > 0.0
    period = min(_PERIOD[1], max(_PERIOD[0], 60.0 / ctx.tempo_bpm)) if tempo else _PERIOD_FREE_S
    beat = False
    if tempo:
        beat = ctx.beat_phase < st["prev"] - 0.5
        st["prev"] = ctx.beat_phase
    else:
        st["clock"] += dt
        if st["clock"] >= period:
            st["clock"] = 0.0
            beat = True
    st["impact"] *= float(np.exp(-dt / _IMPACT_S))
    st["hit"] = np.maximum(st["hit"] - dt / _HIT_S, 0.0)
    st["flash"] = [(r, row, t + dt) for r, row, t in st["flash"] if t + dt < _FLASH_S]
    if st["over"]:
        st["over_t"] += dt
        if st["over_t"] >= _OVER_S:
            st["over"] = []

    p = st["piece"]
    if p is not None:
        p["age"] += dt
        if not p["dropping"]:
            nearly = (ctx.beat_phase >= 1.0 - _DROP_S / period) if tempo else (period - st["clock"]) <= _DROP_S
            if nearly and p["age"] > _DROP_S:
                p["dropping"] = True
                p["vy"] = max(p["row"] - p["y"], 0.0) / _DROP_S
        else:
            p["y"] = min(float(p["row"]), p["y"] + p["vy"] * dt)
            if p["y"] >= p["row"]:
                _lock(st)
                p = None
        if p is not None and not p["dropping"]:
            p["y"] = min(2.0, p["age"] * 3.0, float(p["row"]))
    if beat and not ctx.silent:
        if st["piece"] is not None:
            st["piece"]["dropping"] = True
            st["piece"]["y"] = float(st["piece"]["row"])
            _lock(st)
        _spawn(ctx, st, period)


def _piece_cells(st: dict) -> tuple[np.ndarray, np.ndarray, int]:
    """Where the falling piece is drawn now: its cells, where it will land, and its kind."""
    p = st["piece"]
    kind = p["kind"]
    turns = _ROTS[kind]
    steps = min(p["turn"], int(p["age"] / _ROTATE_S)) if p["turn"] else 0
    cells = turns[steps]
    glide = min(1.0, p["age"] / max(_GLIDE * p["period"], 1e-3))
    ease = glide * glide * (3.0 - 2.0 * glide)
    col = int(round(p["start"] + (p["col"] - p["start"]) * ease))
    col = int(np.clip(col, 0, _COLS - 1 - int(cells[:, 1].max())))
    row = int(np.floor(p["y"]))
    final = turns[p["turn"]]
    return (cells + np.array([row, col]),
            final + np.array([p["row"], p["col"]]), _KINDS.index(kind) + 1)


@mode("Tetris", group="wild", after="Shatter",
      blurb="a Tetris board that plays itself: a piece lands on every beat, kicks and snares choosing the shape")
def tetris(ctx: Ctx):
    """A self-playing Tetris board, one piece locked in on every beat."""
    w, h = ctx.w, ctx.h
    ch = max(1, min(h // _ROWS_MAX, (w - 4) // (2 * _COLS)))
    cw = 2 * ch
    rows = min(_ROWS_MAX, h // ch)
    if rows < 12 or w < _COLS * cw + 4:
        return empty(w, h)
    st = ctx.scratch("tetris", lambda: _state(rows))
    if st["rows"] != rows:
        st.update(_state(rows))
    _step(ctx, st)

    kind = st["board"].astype(np.int32)
    light = 0.62 + 0.38 * st["hit"] + 0.25 * st["impact"]
    ghost = np.zeros(kind.shape, bool)
    if st["piece"] is not None:
        cells, land, k = _piece_cells(st)
        ghost[land[:, 0], land[:, 1]] = True
        ok = (cells[:, 0] >= 0) & (cells[:, 0] < rows)
        kind[cells[ok, 0], cells[ok, 1]] = k
        light[cells[ok, 0], cells[ok, 1]] = 1.0
    for r, row, t in st["flash"]:
        fade = 1.0 - t / _FLASH_S
        kind[r] = np.where(row > 0, row, 1)
        light[r] = 1.0 + fade
    if st["over"]:
        fade = 1.0 - st["over_t"] / _OVER_S
        for r, c, k in st["over"]:
            if (r * 7 + c * 3) % 10 < int(10 * fade) and not kind[r, c]:
                kind[r, c] = k
                light[r, c] = 0.4 * fade + 0.2

    tint = np.where(kind > 0, _TINT[np.maximum(kind - 1, 0)], 0.0)
    pos = np.clip(tint * 0.7 + 0.3 * np.minimum(light, 1.4), 0.0, 1.0).astype(np.float32)
    colour = np.asarray(ctx.ramp(pos), dtype=np.int32)
    recede = recede_index(ctx.palette)

    cell_codes = np.where(kind > 0, _BLOCK, np.where(ghost, _GHOST, SPACE)).astype(np.int32)
    cell_cidx = np.where(kind > 0, colour, recede).astype(np.int32)
    body_c = np.repeat(np.repeat(cell_codes, ch, axis=0), cw, axis=1)
    body_x = np.repeat(np.repeat(cell_cidx, ch, axis=0), cw, axis=1)

    codes = np.full((h, w), SPACE, dtype=np.int32)
    cidx = np.full((h, w), recede, dtype=np.int32)
    top = (h - rows * ch) // 2
    left = (w - _COLS * cw) // 2
    codes[top:top + rows * ch, left:left + _COLS * cw] = body_c
    cidx[top:top + rows * ch, left:left + _COLS * cw] = body_x

    bass, treble = ctx.range(0.0, 0.15), ctx.range(0.5, 1.0)
    for x, level in ((left - 2, bass), (left + _COLS * cw + 1, treble)):
        lit = int(round(float(np.clip(level * 1.6, 0.0, 1.0)) * rows * ch))
        ys = np.arange(top, top + rows * ch)
        up = (top + rows * ch - 1 - ys) < lit
        codes[ys, x] = np.where(up, _WALL_ON, _WALL_OFF)
        hot = np.asarray(ctx.ramp(np.float32(0.35 + 0.6 * min(1.0, level * 1.6))))
        cidx[ys, x] = np.where(up, hot, recede)
    return codes, cidx
