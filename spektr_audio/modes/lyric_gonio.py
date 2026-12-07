"""Lyric Gonio: the goniometer's own beam writes the line being sung."""
from __future__ import annotations

from functools import lru_cache

import numpy as np

from .. import lyrictext as LT
from ..render import SPACE, cell_max, pack_braille
from . import Ctx, dotfont, empty, mode
from .gonio_beat import (
    ECHO_GROW,
    ECHO_INK,
    ECHO_S,
    GLOW,
    GLOW_S,
    INK,
    LIT,
    MAX_ECHOES,
    PUNCH_BASS,
    PUNCH_LOW,
    SCOPE,
    TAU_S,
    _kicks,
)
from .lyric_line import _GLYPHS, bigify
from .lyrics import (
    _MESSAGES,
    _finite,
    _gain,
    _latin,
    _native,
    _one,
    _put,
    pop_sweep,
    reading_for,
    reading_row,
    safe_text,
    stage_sheet,
    wrap,
)

FORM_S = 0.35         # the figure pulls onto the letters, or lets go, over about this long
UNSUNG = 0.35         # ink of the letters not sung yet, against the sung ones
WOBBLE = 0.45         # the Lissajous on each point of the path, in dots, at full level ...
WOBBLE_LOUD = 1.1     # ... plus this much more with the music's energy
STEP = 0.55           # dots of stroke length between two path samples
MIN_POINTS = 1200     # the beam draws at least this many points a frame
HOLLOW_SCOPE = 1.45   # Hollow: the figure plays this much bigger than Gonio's, round the words
HOLLOW_FIGURE = 0.55  # and at this share of the ink, so the outlines lead
HOLLOW_WIDE = 0.9     # Hollow: the words take up to this share of the width ...
HOLLOW_TALL = 0.62    # ... and this share of the height, at the biggest size that fits
HOLLOW_ROWS = 3       # on at most this many rows
HALO = 0.9            # how far the figure dims next to a letter, so the words stay readable
FIGURE_DOTS = 50      # Hollow's figure: one beam point for every this many dots of screen
LIT_WORDS = 0.2       # a dot lights only where the beam passes often: thin strokes, not a smear


def _strokes(ch: str) -> list[tuple[int, int, int, int]]:
    """The letter as line segments in its own 3x5 pixel grid: lit pixels joined to lit neighbours."""
    rows = _GLYPHS.get(ch)
    if rows is None:
        return []
    lit = [[c == "#" for c in r] for r in rows]
    h, w = len(lit), len(lit[0])
    segs: list[tuple[int, int, int, int]] = []
    for y in range(h):
        for x in range(w):
            if not lit[y][x]:
                continue
            alone = True
            for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1), (0, -1), (-1, 0), (-1, 1), (-1, -1)):
                ny, nx = y + dy, x + dx
                if 0 <= ny < h and 0 <= nx < w and lit[ny][nx]:
                    alone = False
            for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
                ny, nx = y + dy, x + dx
                if not (0 <= ny < h and 0 <= nx < w and lit[ny][nx]):
                    continue
                if dy and dx and (lit[y][nx] or lit[ny][x]):
                    continue
                segs.append((x, y, nx, ny))
            if alone:
                segs.append((x, y, x, y))
    return segs


@lru_cache(maxsize=32)
def _path(text: str, dc: int, dr: int, aspect: float) -> tuple | None:
    """The line as one path of points in dot space, each point's letter index, and the letter count; None if it does not fit at any size."""
    words = text.split()
    for unit in (5, 4, 3, 2):
        ux, uy = float(unit), unit / aspect
        per_row = int((dc * 0.84) // (4 * ux))
        if per_row < 3:
            continue
        rows = wrap(text, per_row, 3)
        if len(" ".join(rows).split()) != len(words) or any(len(r) > per_row for r in rows):
            continue
        gap = 3 * uy
        height = len(rows) * 4 * uy + (len(rows) - 1) * gap
        if height > dr * 0.66:
            continue
        top = (dr - height) / 2.0
        xs, ys, owner = [], [], []
        k = 0
        for r, row in enumerate(rows):
            left = (dc - (len(row) * 4 - 1) * ux) / 2.0
            y0 = top + r * (4 * uy + gap)
            for i, ch in enumerate(row):
                for x1, y1, x2, y2 in _strokes(ch):
                    ax, ay = left + (i * 4 + x1) * ux, y0 + y1 * uy
                    bx, by = left + (i * 4 + x2) * ux, y0 + y2 * uy
                    n = max(1, int(np.hypot(bx - ax, by - ay) / STEP))
                    t = np.linspace(0.0, 1.0, n + 1)
                    xs.append(ax + (bx - ax) * t)
                    ys.append(ay + (by - ay) * t)
                    owner.append(np.full(n + 1, k, dtype=np.int32))
                k += 1
            k += 1
        if not xs:
            return None
        return (np.concatenate(xs).astype(np.float32), np.concatenate(ys).astype(np.float32),
                np.concatenate(owner), k, unit)
    return None


def _shift_or(mask: np.ndarray, src: np.ndarray, dy: int, dx: int, op) -> None:
    """``mask = op(mask, src shifted by (dy, dx))``, edges left as they are."""
    h, w = src.shape
    ys, yd = (slice(0, h - dy), slice(dy, h)) if dy >= 0 else (slice(-dy, h), slice(0, h + dy))
    xs, xd = (slice(0, w - dx), slice(dx, w)) if dx >= 0 else (slice(-dx, w), slice(0, w + dx))
    op(mask[yd, xd], src[ys, xs], out=mask[yd, xd])


def _rows_for(text: str, rows: int) -> list[str] | None:
    """The line on exactly as few columns as ``rows`` rows allow, every word kept; None if it cannot be."""
    words = text.split()
    for per_row in range(max(len(w) for w in words), len(text) + 1):
        got = wrap(text, per_row, rows)
        if len(" ".join(got).split()) == len(words) and all(len(r) <= per_row for r in got):
            return got
    return None


@lru_cache(maxsize=16)
def _hollow(text: str, dc: int, dr: int, aspect: float) -> tuple | None:
    """The line as big hollow letters in dot space, at the biggest size that fits: the points of their outline (for the beam), each point's letter, the letter count, the inside of the letters (kept dark), and the ground round them (where the figure dims)."""
    if not text.split():
        return None
    best = None
    for n in range(1, HOLLOW_ROWS + 1):
        rows = _rows_for(text, n)
        if rows is None:
            continue
        cols = max(len(r) for r in rows)
        unit = min(int(dc * HOLLOW_WIDE // (cols * dotfont.ADVANCE - 1)),
                   int(dr * HOLLOW_TALL * aspect // (len(rows) * dotfont.LEADING - 3)))
        if unit >= 1 and (best is None or unit > best[0]):
            best = (unit, rows)
    if best is None:
        return None
    unit, rows = best
    ux, uy = unit, max(1, int(round(unit / aspect)))
    lit, who, chars = dotfont.raster(tuple(rows), ux, uy)
    h, w = lit.shape
    if h > dr or w > dc:
        return None
    top, left = (dr - h) // 2, (dc - w) // 2
    solid = np.zeros((dr, dc), dtype=bool)
    solid[top:top + h, left:left + w] = lit
    whose = np.full((dr, dc), -1, dtype=np.int32)
    whose[top:top + h, left:left + w] = who
    solid = dotfont.rounded(solid, min(ux, uy))
    reach = max(1, unit // 3 + 1)
    grown = whose.copy()
    for dy in (-reach, 0, reach):
        for dx in (-reach, 0, reach):
            if dy or dx:
                _shift_or(grown, whose, dy, dx, np.maximum)
    inside = dotfont.shrink(solid, max(1, min(ux, uy) // 4)) if min(ux, uy) >= 3 else np.zeros_like(solid)
    edge = solid & ~inside
    ey, ex = np.nonzero(edge)
    if not ex.size:
        return None
    halo = dotfont.grow(solid, max(2, unit))
    return ex.astype(np.float32), ey.astype(np.float32), grown[ey, ex], chars, inside, halo


def _xy(ctx: Ctx) -> tuple[np.ndarray, np.ndarray] | None:
    """The music's Lissajous as it came: Gonio's x and y, one point a sample; None in silence."""
    ch = ctx.stereo
    if ch is None or not np.size(ch) or ctx.silent:
        return None
    if ch.ndim == 1:
        left = right = np.clip(ch, -1.0, 1.0)
    else:
        left, right = np.clip(ch[:, 0], -1.0, 1.0), np.clip(ch[:, 1], -1.0, 1.0)
    return ((right - left) * 0.7071).astype(np.float32), ((right + left) * 0.7071).astype(np.float32)


def _beam_drawn(ctx: Ctx, n: int) -> tuple[np.ndarray, np.ndarray]:
    """The Lissajous as one unbroken line of n points: the beam's path between two samples filled in, so the figure stays a line on a screen with four times the dots."""
    xy = _xy(ctx)
    if xy is None or xy[0].size < 2:
        return np.zeros(n, dtype=np.float32), np.zeros(n, dtype=np.float32)
    x, y = xy
    at = np.linspace(0.0, x.size - 1.0, n)
    base = np.arange(x.size)
    return np.interp(at, base, x).astype(np.float32), np.interp(at, base, y).astype(np.float32)


def _beam(ctx: Ctx, n: int) -> tuple[np.ndarray, np.ndarray]:
    """The music's Lissajous, n points of it, centred on 0, unit size: Gonio's x and y."""
    xy = _xy(ctx)
    if xy is None:
        return np.zeros(n, dtype=np.float32), np.zeros(n, dtype=np.float32)
    x, y = xy
    idx = np.arange(n) % max(1, x.size)
    return x[idx], y[idx]


def _foot(ctx: Ctx, codes, cidx, text: str, said: str = "") -> None:
    """Up to three rows of plain type low on the screen, the trace cleared behind them; ``said``,
    the line's reading, on a row of its own under them."""
    w, h = ctx.w, ctx.h
    if not text or h < 6:
        return
    rows = wrap(text, max(10, w - 4), 3)   # three: "lookup is off" lost its end at 60 wide in two
    if said:
        reading_row(ctx, codes, cidx, min(h - 1, int(h * 0.78)) + len(rows), said, 0.4)
        if int(h * 0.78) + len(rows) >= h - 1:
            rows = rows[:1]
    # Four fifths down, not on the last rows: Android's control bar sits over the bottom of the screen.
    top = min(h - len(rows) - 1, int(h * 0.78))
    for k, row in enumerate(rows):
        y = top + k
        codes[y, :] = SPACE
        _put(codes, cidx, y, max(0, (w - len(row)) // 2), row, ctx.ramp(np.full(len(row), 0.6, dtype=np.float32)))


@mode("Lyric Gonio", group="lyric", after="TTY",
      blurb="the goniometer's beam writes the line being sung, shaking with the music; a kick echoes the words")
def lyric_gonio(ctx: Ctx):
    """Gonio's trace pulled into the letters of the line being sung."""
    return _draw(ctx, hollow=False)


@mode("Lyric Gonio Hollow", group="lyric", after="Lyric Gonio",
      blurb="Lyric Gonio turned inside out: the words are hollow, the beam runs round them and the figure plays around")
def lyric_gonio_hollow(ctx: Ctx):
    """The words cut out of Gonio's light: the beam traces their outlines, their insides stay dark."""
    return _draw(ctx, hollow=True)


def _draw(ctx: Ctx, hollow: bool):
    """Lyric Gonio, or (``hollow``) its inside-out twin."""
    w, h = ctx.w, ctx.h
    dr, dc = ctx.dot_rows, ctx.dot_cols
    st = ctx.scratch("lyric_gonio_hollow" if hollow else "lyric_gonio", lambda: {"field": np.zeros((dr, dc), dtype=np.float32),
                                            "echoes": [], "glow": 0.0, "form": 0.0, "phase": 0.0})
    field = st["field"]
    if field.shape != (dr, dc):
        field = st["field"] = np.zeros((dr, dc), dtype=np.float32)
        st["echoes"] = []
    dt = max(1e-4, float(ctx.dt))
    t = ctx.t

    kick, env, changed = _kicks(ctx, st)
    if kick:
        st["glow"] = max(st["glow"], kick)
    st["glow"] *= float(np.exp(-dt / GLOW_S))
    field *= float(np.exp(-dt / (TAU_S * (1.0 + GLOW * st["glow"]))))

    view = ctx.lyric
    state = str(getattr(view, "state", "off"))
    lines = tuple(getattr(view, "lines", ()) or ())
    index = int(getattr(view, "index", -1))
    progress = _finite(getattr(view, "progress", 0.0))
    synced = bool(getattr(view, "synced", False))
    playing = getattr(view, "playing", None)
    raw = lines[index] if state == "ready" and 0 <= index < len(lines) else ""
    text = safe_text(raw, _latin(ctx)) if raw else ""
    # A line in another script (lyrics script native) is printed at the foot, not spelt by the beam.
    big = None if raw and _native(ctx) and LT.has_native(raw) else (bigify(text) if text else None)
    da = float(ctx.dot_aspect)
    path = (_hollow if hollow else _path)(big, dc, dr, round(da, 3)) if big else None

    # The figure pulls onto the letters while there is a line, and lets go when there is none.
    target = 1.0 if path is not None else 0.0
    st["form"] += (target - st["form"]) * (1.0 - float(np.exp(-dt / (FORM_S / 3.0))))
    if path is not None:
        st["path"] = path
    form = float(st["form"])
    keep = st.get("path") if form > 0.01 else None
    if hollow and keep is not None and keep[4].shape != field.shape:
        keep = None
    ease = form * form * (3.0 - 2.0 * form)

    cx, cy = (dc - 1) / 2.0, (dr - 1) / 2.0
    room = min(cx, cy * da)
    punch = 1.0 + PUNCH_LOW * float(env[0]) + PUNCH_BASS * float(env[1])
    r = room * SCOPE * punch

    n = max(MIN_POINTS, keep[0].size if keep is not None else 0)
    bx, by = _beam(ctx, n)
    ink_one = INK * min(3.0, dt * 60.0) * (1.0 + 0.2 * float(env.sum()))
    if hollow:
        # The figure plays big and stays a figure, around the words; it never forms them.
        big_r = r * HOLLOW_SCOPE
        hx, hy = _beam_drawn(ctx, max(MIN_POINTS, (dc * dr) // FIGURE_DOTS))
        gx = np.clip(np.rint(cx + hx * big_r).astype(np.int32), 0, dc - 1)
        gy = np.clip(np.rint(cy - hy * (big_r / da)).astype(np.int32), 0, dr - 1)
        drop = np.full(gx.size, ink_one * HOLLOW_FIGURE, dtype=np.float32)
        if keep is not None:
            drop *= np.where(keep[5][gy, gx], np.float32(1.0 - HALO * ease), np.float32(1.0))
        np.add.at(field, (gy, gx), drop)
    fx, fy = cx + bx * r, cy - by * (r / da)
    ink = np.full(n, ink_one, dtype=np.float32)
    if keep is not None:
        pxs, pys, owner, chars = keep[:4]
        st["phase"] = (st["phase"] + dt * 0.37) % 1.0
        pick = ((np.arange(n) / n + st["phase"]) * pxs.size).astype(np.int64) % pxs.size
        wob = (WOBBLE + WOBBLE_LOUD * float(np.clip(ctx.energy, 0.0, 1.0))) * punch
        lx = cx + (pxs[pick] - cx) * punch + bx * wob
        ly = cy + (pys[pick] - cy) * punch - by * wob / da
        fx = fx + (lx - fx) * ease
        fy = fy + (ly - fy) * ease
        if synced and path is not None and getattr(ctx, "lyric_pop", "off") in ("glow", "jump") and len(big) <= chars:
            # The path counts a letter number for every row's end as well: pad the words to match.
            lit = pop_sweep(ctx, 0, big.ljust(chars), np.clip(progress * chars - np.arange(chars), 0.0, 1.0))
            ink *= (UNSUNG + (1.0 - UNSUNG) * lit[np.clip(owner[pick], 0, chars - 1)]).astype(np.float32)
        elif synced and path is not None:
            ink *= np.where(owner[pick] < progress * chars, 1.0, UNSUNG).astype(np.float32)
        if hollow:
            ink *= np.float32(ease)

    px = np.clip(np.rint(fx).astype(np.int32), 0, dc - 1)
    py = np.clip(np.rint(fy).astype(np.int32), 0, dr - 1)
    gain = _gain(ctx) * (0.55 if playing is False else 1.0)
    if not (hollow and keep is None):
        np.add.at(field, (py, px), ink * np.float32(min(1.5, gain)))
    np.minimum(field, 1.0, out=field)
    if hollow and keep is not None:
        field[keep[4]] *= np.float32(1.0 - form)

    if (kick or changed) and not ctx.silent:
        step = max(1, n // 320)
        st["echoes"].append((t, fx[::step] - cx, fy[::step] - cy, 1.0 if changed else kick,
                             1.0 if changed else ECHO_GROW))
        st["echoes"] = st["echoes"][-MAX_ECHOES:]
    layer = field
    if st["echoes"]:
        layer = field.copy()
        alive = []
        for born, ex, ey, s, grow in st["echoes"]:
            u = (t - born) / ECHO_S
            if not 0.0 <= u < 1.0:
                continue
            alive.append((born, ex, ey, s, grow))
            scale = 1.0 + grow * (1.0 - (1.0 - u) ** 2)
            qx = np.rint(cx + ex * scale).astype(np.int32)
            qy = np.rint(cy + ey * scale).astype(np.int32)
            ok = (qx >= 0) & (qx < dc) & (qy >= 0) & (qy < dr)
            np.maximum.at(layer, (qy[ok], qx[ok]),
                          np.float32(ECHO_INK * (1.0 - u) ** 2 * (0.6 + 0.4 * min(1.0, s))))
        st["echoes"] = alive

    codes, cidx = empty(w, h)
    # Gonio's own threshold for the free figure; a higher one as the words form, so a stroke is the line the beam keeps to and not every dot its wobble ever touched.
    packed = pack_braille(layer > (LIT + (LIT_WORDS - LIT) * form * (0.5 if hollow else 1.0)))
    tint = np.asarray(ctx.ramp(np.sqrt(cell_max(layer))), dtype=np.int32)
    hh, ww = min(h, packed.shape[0]), min(w, packed.shape[1])
    codes[:hh, :ww] = packed[:hh, :ww]
    cidx[:hh, :ww] = tint[:hh, :ww]

    # What the beam cannot write goes at the foot in plain type: a message, or another script.
    if state != "ready":
        _foot(ctx, codes, cidx, _MESSAGES.get(state, _MESSAGES["off"]))
    elif not lines:
        _foot(ctx, codes, cidx, _MESSAGES["none"])
    elif raw and big is None and _native(ctx) and LT.has_native(raw):
        # Another script (lyrics script native): the renderer prints it at the foot, the trace
        # cleared behind it, the sung clusters lit.
        top = min(h - 2, int(h * 0.78))
        if h >= 8 and getattr(ctx, "stage", None) is not None and getattr(ctx, "stage_apart", False):
            # The desktop with pixels: spektr draws the line and its reading in a box at the foot.
            # Windows Terminal crams Indian scripts once the sweep rewrites them (2026-12-08).
            top, rows = min(top, h - 4), 3
            codes[top:top + rows, :] = SPACE
            stage_sheet(ctx, "line")
            ctx.stage.update(box=(top, 2, rows, max(4, w - 4)), track="", backdrop="off", playing=None,
                             gain=0.9)
        elif h >= 6:
            codes[top, :] = SPACE
            said = reading_for(ctx, lines, index)
            if said and top + 1 < h - 1:
                reading_row(ctx, codes, cidx, top + 1, said, 0.4)
            native = LT.native_text(raw)
            sung = LT.native_progress(native, progress) if synced else len(LT.clusters(native))
            ctx.overlay.append((top, 2, max(4, w - 4), native, _one(ctx, 0.35), _one(ctx, 0.9), sung, "centre"))
    elif text and big is None:
        _foot(ctx, codes, cidx, text, reading_for(ctx, lines, index))
    if playing is False and h >= 8:
        tag = "II paused"
        codes[h - 1, :] = SPACE
        _put(codes, cidx, h - 1, max(0, (w - len(tag)) // 2), tag,
             ctx.ramp(np.full(len(tag), 0.5, dtype=np.float32)))
    return codes, cidx
