"""Tetris: a board that plays itself, one piece a beat."""
from __future__ import annotations

import numpy as np

from ..audio.drums import named
from ..render import SPACE
from . import Ctx, empty, mode
from .jp import recede_index

_BLOCK = ord("█")
_UPPER = ord("▀")
_LOWER = ord("▄")
_GHOST = ord("░")
_WALL_ON = ord("┃")
_WALL_OFF = ord("│")
_FLOOR, _CORNER_L, _CORNER_R = ord("━"), ord("┗"), ord("┛")
_SPARK_GLYPH = (ord("*"), ord("·"))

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
_FALL_POW = 1.7
_Y0 = -2.5
_FREE_BAND = 4.5
_SWEEP, _COLLAPSE = 0.45, 0.30
_HIT_S = 0.18
_IMPACT_S = 0.14
_OVER_S, _HOLD_S = 1.1, 0.4
_LIT, _SHADE = 0.10, -0.14
_SPARKS = 96
_SPARK_G = 34.0
_SEED = 7

_W_HOLE, _W_BUMP, _W_OVER, _W_WELL = -16.0, -1.0, -2.0, -2.0
_CLEAR = (0.0, 1.0, 3.0, 6.0, 24.0)
_TARGET, _DANGER = 0.45, 0.65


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


def _tops(board: np.ndarray) -> np.ndarray:
    """The row of the highest filled cell in each column, or the row count if it is empty."""
    filled = board > 0
    return np.where(filled.any(axis=0), filled.argmax(axis=0), board.shape[0])


def _landing(top: np.ndarray, cells: np.ndarray, c: int) -> int | None:
    """The row a piece dropped down column ``c`` rests on, or None if it does not fit."""
    r = int((top[cells[:, 1] + c] - cells[:, 0]).min()) - 1
    return r if r >= 0 else None


def _score(board: np.ndarray, cells: np.ndarray, r: int, c: int, well: bool = True) -> float:
    """How good the board is after a piece lands: no holes, a smooth top, the last column a well."""
    rows, cols = board.shape
    b = board.copy()
    b[cells[:, 0] + r, cells[:, 1] + c] = 1
    full = b.all(axis=1)
    lines = int(full.sum())
    if lines:
        b = np.vstack([np.zeros((lines, cols), dtype=b.dtype), b[~full]])
    filled = b > 0
    heights = rows - _tops(b)
    holes = int(((~filled) & (np.cumsum(filled, axis=0) > 0)).sum())
    bump = int(np.abs(np.diff(heights[:-1] if well else heights)).sum())
    over = max(0, int(heights.max()) - round(rows * _TARGET))
    gap = int(heights[-1]) if well and heights.max() < round(rows * _DANGER) else 0
    return (_W_HOLE * holes + _W_BUMP * bump + _W_OVER * over + _W_WELL * cols / _COLS * gap
            + _CLEAR[min(lines, 4)])


def _shortlist(top: np.ndarray, kind: str, keep: int,
               spare_last: bool = False) -> list[tuple[int, int, int]]:
    """The ``keep`` most promising ``(turn, column, row)``, judged by gaps left under the piece.

    With ``spare_last`` set, a piece in the last column ranks last.
    """
    cols = top.shape[0]
    found: list[tuple[float, int, int, int]] = []
    for i, cells in enumerate(_ROTS[kind]):
        cs = np.arange(cols - int(cells[:, 1].max()))
        r = (top[cs[:, None] + cells[:, 1][None, :]] - cells[:, 0][None, :]).min(axis=1) - 1
        dcs = np.unique(cells[:, 1])
        low = np.array([cells[cells[:, 1] == dc, 0].max() for dc in dcs])
        gaps = (top[cs[:, None] + dcs[None, :]] - 1 - (r[:, None] + low[None, :])).sum(axis=1)
        proxy = -4.0 * gaps + 0.5 * (r + low.max())
        if spare_last:
            proxy = proxy - 100.0 * (cs + int(cells[:, 1].max()) >= cols - 1)
        found += [(float(proxy[j]), i, int(cs[j]), int(r[j])) for j in np.flatnonzero(r >= 0)]
    found.sort(key=lambda f: -f[0])
    return [(i, c, r) for _, i, c, r in found[:keep]]


def _plan(board: np.ndarray, kind: str, well: bool = True,
          keep: int | None = None) -> tuple[int, int, int] | None:
    """The best ``(turn, column, row)`` to put a piece, or None if there is nowhere.

    With ``keep`` set, only that many candidates are scored in full (for wide boards).
    """
    best, pick = -1e9, None
    top = _tops(board)
    if keep is not None:
        rows = board.shape[0]
        spare = well and rows - int(top.min()) < round(rows * _DANGER)
        for i, c, r in _shortlist(top, kind, keep, spare):
            s = _score(board, _ROTS[kind][i], r, c, well)
            if s > best:
                best, pick = s, (i, c, r)
        return pick
    cols = board.shape[1]
    for i, cells in enumerate(_ROTS[kind]):
        for c in range(cols - int(cells[:, 1].max())):
            r = _landing(top, cells, c)
            if r is None:
                continue
            s = _score(board, cells, r, c, well)
            if s > best:
                best, pick = s, (i, c, r)
    return pick


def _geometry(w: int, h: int, wide: bool = False) -> dict | None:
    """Cell size and where the board sits, or None when the terminal is too small."""
    if wide:
        ch = 1
        while ch < 8 and ((w - 4) // (2 * ch) > _WIDE_COLS_MAX or (h - 1) // ch > _WIDE_ROWS_MAX):
            ch += 1
        cw = 2 * ch
        cols, rows = min((w - 4) // cw, _WIDE_COLS_MAX), min((h - 1) // ch, _WIDE_ROWS_MAX)
        if cols < 16 or rows < 12:
            return None
    else:
        ch = max(1, min(h // _ROWS_MAX, (w - 4) // (2 * _COLS)))
        cw = 2 * ch
        cols, rows = _COLS, min(_ROWS_MAX, (h - 1) // ch)
        if rows < 12 or w < cols * cw + 4:
            return None
    return {"ch": ch, "cw": cw, "rows": rows, "cols": cols, "h": h,
            "top": (h - (rows * ch + 1)) // 2, "left": (w - cols * cw) // 2}


_WIDE_COLS_MAX, _WIDE_ROWS_MAX = 64, 32


def _state(rows: int, cols: int = _COLS, sparks: int = _SPARKS) -> dict:
    return {"board": np.zeros((rows, cols), dtype=np.int8), "hit": np.zeros((rows, cols), np.float32),
            "rng": np.random.default_rng(_SEED), "bag": [], "piece": None, "clock": 0.0,
            "prev": 0.0, "u": 0.0, "clear": None, "over": None, "impact": 0.0, "rows": rows,
            "cols": cols, "landed": 0, "cleared": 0,
            "sy": np.full(sparks, -1.0), "sx": np.zeros(sparks), "svy": np.zeros(sparks),
            "svx": np.zeros(sparks), "sl": np.zeros(sparks), "sl0": np.ones(sparks)}


def _pick(ctx: Ctx, st: dict) -> str:
    """The next piece: a drum choosing its own family, else the bag."""
    drum = named(ctx.drums or {}) if ctx.onsets else []
    if drum and drum[0] in _BY_DRUM:
        return str(st["rng"].choice(list(_BY_DRUM[drum[0]])))
    return _from_bag(st)


def _from_bag(st: dict) -> str:
    if not st["bag"]:
        st["bag"] = list(st["rng"].permutation(list(_KINDS)))
    return str(st["bag"].pop())


def _game_over(st: dict) -> None:
    """Grey the stack and wipe it away; the caller stops sending pieces until it is done."""
    st["over"] = {"board": st["board"].copy(), "t": 0.0}
    st["clear"] = None
    st["impact"] = 1.6
    st["board"][:] = 0
    st["hit"][:] = 0.0
    st["piece"] = None


def _spawn(ctx: Ctx, st: dict) -> None:
    board = st["board"]
    if board[:_TOP_FREE].any():
        _game_over(st)
        return
    kind = _pick(ctx, st)
    plan = _plan(board, kind)
    if plan is None:
        st["piece"] = None
        return
    turn, col, row = plan
    final = _ROTS[kind][turn]
    d = row + (int(final[:, 0].max()) + 1) / 2.0 - _Y0
    reach = min(1.0, (_FREE_BAND - _Y0) / d)
    st["piece"] = {"kind": kind, "turn": turn, "col": col, "row": row, "u": 0.0,
                   "u_end": float(np.clip(reach ** (1.0 / _FALL_POW), 0.25, 0.6))}


def _sparks(st: dict, geo: dict, full: np.ndarray) -> None:
    """Throw sparks off every cleared row."""
    rng, ch, cw, cols = st["rng"], geo["ch"], geo["cw"], geo["cols"]
    for r in full:
        free = np.flatnonzero(st["sy"] < 0)[:max(10, cols) + 4 * full.size]
        k = free.size
        if not k:
            return
        st["sy"][free] = geo["top"] + int(r) * ch + ch / 2.0
        st["sx"][free] = geo["left"] + rng.random(k) * cols * cw
        st["svy"][free] = -(3.0 + rng.random(k) * 11.0)
        st["svx"][free] = (rng.random(k) - 0.5) * 26.0
        st["sl"][free] = st["sl0"][free] = 0.35 + 0.45 * rng.random(k)


def _commit(st: dict, geo: dict, period: float, kind: str, turn: int, col: int, row: int,
            weight: float = 1.0) -> None:
    """Put a landed piece on the board, and start the sweep and the sparks if it fills a row."""
    board = st["board"]
    cells = _ROTS[kind][turn]
    rr, cc = cells[:, 0] + row, cells[:, 1] + col
    board[rr, cc] = _KINDS.index(kind) + 1
    st["hit"][rr, cc] = 1.0
    st["impact"] = max(st["impact"], weight)
    st["landed"] += 1
    done = board.all(axis=1)
    if not done.any():
        return
    rows = board.shape[0]
    full, keep = np.flatnonzero(done), np.flatnonzero(~done)
    old = board.copy()
    shifted = np.zeros_like(board)
    hit = np.zeros_like(st["hit"])
    shift = np.zeros(rows)
    if keep.size:
        shifted[-keep.size:] = board[keep]
        hit[-keep.size:] = st["hit"][keep]
        shift[-keep.size:] = np.arange(rows - keep.size, rows) - keep
    board[:] = shifted
    st["hit"][:] = hit
    st["clear"] = {"old": old, "full": full, "shift": shift, "t": 0.0,
                   "sweep": _SWEEP * period, "collapse": _COLLAPSE * period}
    st["impact"] = 1.0 + 0.5 * (full.size - 1)
    st["cleared"] += int(full.size)
    _sparks(st, geo, full)


def _lock(st: dict, geo: dict, period: float) -> None:
    p = st["piece"]
    st["piece"] = None
    _commit(st, geo, period, p["kind"], p["turn"], p["col"], p["row"])


def _advance(st: dict, geo: dict, dt: float) -> None:
    """Fade the lock glow, run the clear and game-over timers, and move the sparks."""
    st["impact"] *= float(np.exp(-dt / _IMPACT_S))
    st["hit"] = np.maximum(st["hit"] - dt / _HIT_S, 0.0)
    if st["clear"] is not None:
        st["clear"]["t"] += dt
        if st["clear"]["t"] >= st["clear"]["sweep"] + st["clear"]["collapse"]:
            st["clear"] = None
    if st["over"] is not None:
        st["over"]["t"] += dt
        if st["over"]["t"] >= _OVER_S + _HOLD_S:
            st["over"] = None
    alive = st["sy"] >= 0
    if alive.any():
        st["svy"][alive] += _SPARK_G * dt
        st["sy"][alive] += st["svy"][alive] * dt
        st["sx"][alive] += st["svx"][alive] * dt
        st["sl"][alive] -= dt
        st["sy"][alive & ((st["sl"] <= 0.0) | (st["sy"] >= geo["h"]))] = -1.0


def _step(ctx: Ctx, st: dict, geo: dict) -> None:
    dt = 0.0 if ctx.silent else max(ctx.dt, 0.0)
    tempo = ctx.tempo_bpm > 0.0
    period = min(_PERIOD[1], max(_PERIOD[0], 60.0 / ctx.tempo_bpm)) if tempo else _PERIOD_FREE_S
    beat = False
    if tempo:
        beat = ctx.beat_phase < st["prev"] - 0.5
        st["prev"] = ctx.beat_phase
        if not ctx.silent:
            st["u"] = float(np.clip(ctx.beat_phase, 0.0, 1.0))
    else:
        st["clock"] += dt
        if st["clock"] >= period:
            st["clock"] = 0.0
            beat = True
        if not ctx.silent:
            st["u"] = st["clock"] / period
    _advance(st, geo, dt)
    p = st["piece"]
    if p is not None:
        p["u"] = max(p["u"], st["u"])
    if beat and not ctx.silent:
        if st["piece"] is not None:
            st["piece"]["u"] = 1.0
            _lock(st, geo, period)
        if st["over"] is None:
            _spawn(ctx, st)


def _pose(p: dict, cols: int = _COLS) -> tuple[np.ndarray, float, int]:
    """Where the falling piece is now: its cells, its top edge in rows (fractional) and its left column.

    A piece with ``straight`` set drops in the column it will land in; the others start
    in the middle of the board and slide over.
    """
    u = min(1.0, p["u"])
    turns = _ROTS[p["kind"]]
    final = turns[p["turn"]]
    spin = min(1.0, u / (0.6 * p["u_end"]))
    cells = turns[min(p["turn"], int(spin * (p["turn"] + 1)))]
    w_s, h_s = int(cells[:, 1].max()) + 1, int(cells[:, 0].max()) + 1
    glide = min(1.0, u / p["u_end"])
    ease = glide * glide * (3.0 - 2.0 * glide)
    centre_end = p["col"] + (int(final[:, 1].max()) + 1) / 2.0
    mid = centre_end if p.get("straight") else cols / 2.0
    left = int(round(mid + (centre_end - mid) * ease - w_s / 2.0))
    left = int(np.clip(left, 0, cols - w_s))
    d = p["row"] + (int(final[:, 0].max()) + 1) / 2.0 - _Y0
    return cells, _Y0 + d * u ** _FALL_POW - h_s / 2.0, left


def _bevel(ch: int, cw: int) -> np.ndarray:
    """Light on the top and left of a cell, shade on the bottom and right."""
    rb, cb = np.zeros(ch, np.float32), np.zeros(cw, np.float32)
    if ch >= 2:
        rb[0], rb[-1] = _LIT, _SHADE
    cb[0], cb[-1] = _LIT, _SHADE
    return rb[:, None] + cb[None, :]


def _text(a: np.ndarray, ch: int, cw: int) -> np.ndarray:
    return np.repeat(np.repeat(a, ch, axis=0), cw, axis=1)


def _piece_layer(p: dict, geo: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The falling piece at half-row steps: a glyph, a brightness and a mask per text cell."""
    ch, cw, rows, cols = geo["ch"], geo["cw"], geo["rows"], geo["cols"]
    hr = 2 * ch
    mask = np.zeros((2 * rows * ch, cols * cw), bool)
    shade = np.zeros(mask.shape, np.float32)
    vb, hb = np.zeros(hr, np.float32), _bevel(1, cw)[0]
    if ch >= 2:
        vb[:2], vb[-2:] = _LIT, _SHADE
    cells, y_top, left = _pose(p, cols)
    y0 = int(round(y_top * hr))
    for dr, dc in cells:
        a = y0 + int(dr) * hr
        lo, hi = max(a, 0), min(a + hr, mask.shape[0])
        if hi <= lo:
            continue
        x = (left + int(dc)) * cw
        mask[lo:hi, x:x + cw] = True
        shade[lo:hi, x:x + cw] = vb[lo - a:hi - a][:, None] + hb[None, :]
    top, bot = mask[0::2], mask[1::2]
    glyph = np.where(top & bot, _BLOCK, np.where(top, _UPPER, np.where(bot, _LOWER, SPACE)))
    bright = np.where(top & bot, (shade[0::2] + shade[1::2]) / 2.0,
                      np.where(top, shade[0::2], shade[1::2]))
    return glyph.astype(np.int32), bright.astype(np.float32), top | bot


def _view(st: dict, hit_light: np.ndarray) -> tuple[np.ndarray, np.ndarray, bool]:
    """The board's cells and their light this frame: sweeping, draining or at rest."""
    over, clear = st["over"], st["clear"]
    rows, cols = st["board"].shape
    if over is not None:
        kind = np.where(over["board"] > 0, 1, 0)
        front = over["t"] / _OVER_S * (rows + 2) - 1.0
        r = np.arange(rows)[:, None]
        kind = np.where(r < front - 1.0, 0, kind)
        light = np.where((r >= front - 1.0) & (r < front), 1.5, 0.1)
        return kind, light * np.ones((1, cols)), True
    if clear is not None and clear["t"] < clear["sweep"]:
        kind = clear["old"].astype(np.int32)
        light = np.full(kind.shape, 0.62 + 0.25 * st["impact"])
        front = clear["t"] / clear["sweep"] * (cols + 4) - 2.0
        d = np.arange(cols) - front
        for r in clear["full"]:
            kind[r, d < -1.5] = 0
            hot = np.abs(d) <= 1.5
            kind[r, hot] = len(_KINDS)
            light[r, hot] = 1.4
            light[r, d > 1.5] = 1.3
        return kind, light, False
    return st["board"].astype(np.int32), hit_light, False


def _collapse(c: np.ndarray, x: np.ndarray, st: dict, ch: int, recede: int) -> None:
    """Let the rows above a cleared line fall, in place, over the collapse time."""
    clear = st["clear"]
    e = float(np.clip((clear["t"] - clear["sweep"]) / clear["collapse"], 0.0, 1.0))
    e = e * e * (3.0 - 2.0 * e)
    src_c, src_x = c.copy(), x.copy()
    c[:], x[:] = SPACE, recede
    for i in np.flatnonzero((st["board"] > 0).any(axis=1)):
        dest = int(i) * ch - int(round(clear["shift"][i] * (1.0 - e) * ch))
        c[dest:dest + ch], x[dest:dest + ch] = src_c[i * ch:(i + 1) * ch], src_x[i * ch:(i + 1) * ch]


def render(ctx: Ctx, st: dict, geo: dict, pieces: list[dict], ghost: bool = True):
    """Draw the board, the pieces in flight, the walls, the floor and the sparks."""
    w, h = ctx.w, ctx.h
    rows, cols, ch, cw = geo["rows"], geo["cols"], geo["ch"], geo["cw"]
    recede = recede_index(ctx.palette)

    light = 0.62 + 0.38 * st["hit"] + 0.25 * st["impact"]
    kind, light, cold = _view(st, light)
    tint = np.where(kind > 0, _TINT[np.maximum(kind - 1, 0)], 0.0)
    base = tint * 0.7 + 0.3 * np.minimum(light, 1.4)
    bevel = np.tile(_bevel(ch, cw), (rows, cols))
    pos = np.clip(_text(base, ch, cw) + bevel, 0.0, 1.0).astype(np.float32)
    filled = _text(kind > 0, ch, cw)
    body_c = np.where(filled, _BLOCK, SPACE).astype(np.int32)
    body_x = np.where(filled, np.asarray(ctx.ramp(pos), dtype=np.int32), recede).astype(np.int32)
    clear = st["clear"]
    if clear is not None and clear["t"] >= clear["sweep"] and not cold:
        _collapse(body_c, body_x, st, ch, recede)

    for p in pieces:
        k = _KINDS.index(p["kind"]) + 1
        if ghost:
            final = _ROTS[p["kind"]][p["turn"]]
            land = np.zeros((rows, cols), bool)
            land[final[:, 0] + p["row"], final[:, 1] + p["col"]] = True
            shadow = _text(land, ch, cw) & (body_c == SPACE)
            ghost_pos = np.full(int(shadow.sum()), 0.2 + 0.4 * _TINT[k - 1], np.float32)
            body_c[shadow] = _GHOST
            body_x[shadow] = np.asarray(ctx.ramp(ghost_pos), dtype=np.int32)
        glyph, bright, on = _piece_layer(p, geo)
        piece_pos = np.clip(_TINT[k - 1] * 0.7 + 0.3 + bright[on], 0.0, 1.0)
        body_c[on] = glyph[on]
        body_x[on] = np.asarray(ctx.ramp(piece_pos.astype(np.float32)), dtype=np.int32)

    codes = np.full((h, w), SPACE, dtype=np.int32)
    cidx = np.full((h, w), recede, dtype=np.int32)
    top, left, hb, wb = geo["top"], geo["left"], rows * ch, cols * cw
    nudge = 1 if st["impact"] > 0.55 else 0
    codes[top + nudge:top + hb, left:left + wb] = body_c[:hb - nudge]
    cidx[top + nudge:top + hb, left:left + wb] = body_x[:hb - nudge]

    bass, treble = ctx.range(0.0, 0.15), ctx.range(0.5, 1.0)
    for x, level in ((left - 1, bass), (left + wb, treble)):
        lit = int(round(float(np.clip(level * 1.6, 0.0, 1.0)) * hb))
        ys = np.arange(top, top + hb)
        up = (top + hb - 1 - ys) < lit
        codes[ys, x] = np.where(up, _WALL_ON, _WALL_OFF)
        hot = np.asarray(ctx.ramp(np.float32(0.35 + 0.6 * min(1.0, level * 1.6))))
        cidx[ys, x] = np.where(up, hot, recede)
    floor = top + hb
    codes[floor, left - 1:left + wb + 1] = _FLOOR
    codes[floor, left - 1], codes[floor, left + wb] = _CORNER_L, _CORNER_R
    cidx[floor, left - 1:left + wb + 1] = np.asarray(ctx.ramp(np.float32(0.35)))

    live = np.flatnonzero(st["sy"] >= 0)
    if live.size:
        yy, xx = np.round(st["sy"][live]).astype(int), np.round(st["sx"][live]).astype(int)
        ok = (yy >= 0) & (yy < h) & (xx >= 0) & (xx < w)
        life = (st["sl"][live] / st["sl0"][live])[ok]
        codes[yy[ok], xx[ok]] = np.where(life > 0.45, _SPARK_GLYPH[0], _SPARK_GLYPH[1])
        cidx[yy[ok], xx[ok]] = np.asarray(ctx.ramp((0.55 + 0.45 * life).astype(np.float32)))
    return codes, cidx


@mode("Tetris", group="wild", after="Shatter",
      blurb="a Tetris board that plays itself: a piece lands on every beat, kicks and snares choosing the shape")
def tetris(ctx: Ctx):
    """A self-playing Tetris board, one piece locked in on every beat."""
    geo = _geometry(ctx.w, ctx.h)
    if geo is None:
        return empty(ctx.w, ctx.h)
    rows = geo["rows"]
    st = ctx.scratch("tetris", lambda: _state(rows))
    if st["rows"] != rows:
        st.update(_state(rows))
    _step(ctx, st, geo)
    p = st["piece"]
    return render(ctx, st, geo, [p] if p is not None else [])
