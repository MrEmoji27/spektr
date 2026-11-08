"""Lyric Gonio: the goniometer's own beam writes the line being sung.

Second cut (2026-11-08). The first put Lyric Line's block letters in front of Gonio Beat's trace;
the user: "what i had in mind was that gonio own effect would form words". A goniometer is an XY
scope, and an XY scope can write: the beam is steered along the letters' strokes, a vector
display. So here the trace IS the text.

- The letters are strokes. Lyric Line's 3x5 pixel font, each lit pixel joined to its lit
  neighbours (across, down, and diagonally where no corner joins them), sampled along its length:
  one path through the whole line.
- Every frame the beam runs that path once, and each point of it carries the music's own
  Lissajous wobble (the stereo sample that drew it, L against R, as in Gonio), so the letters
  shimmer the way the trace does: crisp in a quiet passage, frayed when it is loud.
- The phosphor is Gonio Beat's: decay, the afterglow a kick leaves, the kick punch, and the echo,
  here a ghost of the words swelling outward.
- The figure forms the words: a new line pulls the points from the Lissajous figure onto the
  letters over ``FORM_S``; with no line (a gap, the lead-in) they let go and the figure plays.
- The part sung so far is drawn at full ink, the rest at ``UNSUNG``.

A line the font cannot spell (another script) gets the plain trace and the line in ordinary type
at the foot. Grid only, desktop and Android alike: the beam is the picture.

Lyric Gonio Hollow (2026-11-08, the user: "invert the gonio effect so the words will be hollow and
the gonio effect will be around them"): the letters are thickened into solid shapes
(``_hollow``), the beam runs their outlines instead of their strokes, their insides are kept dark,
and Gonio's figure plays big all around (``HOLLOW_SCOPE``, ``HOLLOW_FIGURE``). Same kicks, echoes
and sweep.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

from ..render import SPACE, cell_max, pack_braille
from . import Ctx, empty, mode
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
from .lyrics import _MESSAGES, _finite, _gain, _latin, _put, safe_text, wrap

FORM_S = 0.35         # the figure pulls onto the letters, or lets go, over about this long
UNSUNG = 0.35         # ink of the letters not sung yet, against the sung ones
WOBBLE = 0.45         # the Lissajous on each point of the path, in dots, at full level ...
WOBBLE_LOUD = 1.1     # ... plus this much more with the music's energy
STEP = 0.55           # dots of stroke length between two path samples
MIN_POINTS = 1200     # the beam draws at least this many points a frame
HOLLOW_SCOPE = 1.45   # Hollow: the figure plays this much bigger than Gonio's, round the words
HOLLOW_FIGURE = 0.55  # and at this share of the ink, so the outlines lead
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
                    continue                    # a corner already joins them: no diagonal
                segs.append((x, y, nx, ny))
            if alone:
                segs.append((x, y, x, y))       # a dot on its own: the full stop, the colon
    return segs


@lru_cache(maxsize=32)
def _path(text: str, dc: int, dr: int, aspect: float) -> tuple | None:
    """The line as one path of points in dot space, each point's letter index, and the letter
    count; None if it does not fit at any size. Wrapped to at most three rows, as big as fits."""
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
            k += 1                                  # the space the wrap took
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


@lru_cache(maxsize=16)
def _hollow(text: str, dc: int, dr: int, aspect: float) -> tuple | None:
    """The line as thick letters in dot space: the points of their outline (for the beam), each
    point's letter, the letter count, and the inside of the letters (kept dark). None if the line
    does not fit."""
    path = _path(text, dc, dr, aspect)
    if path is None:
        return None
    xs, ys, owner, chars, unit = path
    ix = np.clip(np.rint(xs).astype(np.int32), 0, dc - 1)
    iy = np.clip(np.rint(ys).astype(np.int32), 0, dr - 1)
    core = np.zeros((dr, dc), dtype=bool)
    core[iy, ix] = True
    whose = np.full((dr, dc), -1, dtype=np.int32)
    whose[iy, ix] = owner
    rad = max(1, int(unit * 0.3))           # thin enough that neighbours keep a gap
    solid = core.copy()
    grown = whose.copy()
    for dy in range(-rad, rad + 1):
        for dx in range(-rad, rad + 1):
            if (dy or dx) and dy * dy + dx * dx <= rad * rad + rad:
                _shift_or(solid, core, dy, dx, np.logical_or)
                _shift_or(grown, whose, dy, dx, np.maximum)
    inside = solid.copy()
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        shifted = np.ones_like(solid)
        _shift_or(shifted, solid, dy, dx, np.logical_and)
        inside &= shifted
    edge = solid & ~inside
    ey, ex = np.nonzero(edge)
    return ex.astype(np.float32), ey.astype(np.float32), grown[ey, ex], chars, inside


def _beam(ctx: Ctx, n: int) -> tuple[np.ndarray, np.ndarray]:
    """The music's Lissajous, n points of it, centred on 0, unit size: Gonio's x and y."""
    ch = ctx.stereo
    if ch is None or not np.size(ch) or ctx.silent:
        return np.zeros(n, dtype=np.float32), np.zeros(n, dtype=np.float32)
    if ch.ndim == 1:
        left = right = np.clip(ch, -1.0, 1.0)
    else:
        left, right = np.clip(ch[:, 0], -1.0, 1.0), np.clip(ch[:, 1], -1.0, 1.0)
    x = ((right - left) * 0.7071).astype(np.float32)
    y = ((right + left) * 0.7071).astype(np.float32)
    idx = np.arange(n) % max(1, x.size)
    return x[idx], y[idx]


def _foot(ctx: Ctx, codes, cidx, text: str) -> None:
    """Up to two rows of plain type low on the screen, the trace cleared behind them."""
    w, h = ctx.w, ctx.h
    if not text or h < 6:
        return
    rows = wrap(text, max(10, w - 4), 2)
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
    big = bigify(text) if text else None
    da = float(ctx.dot_aspect)
    path = (_hollow if hollow else _path)(big, dc, dr, round(da, 3)) if big else None

    # The figure pulls onto the letters while there is a line, and lets go when there is none.
    target = 1.0 if path is not None else 0.0
    st["form"] += (target - st["form"]) * (1.0 - float(np.exp(-dt / (FORM_S / 3.0))))
    if path is not None:
        st["path"] = path
    form = float(st["form"])
    keep = st.get("path") if form > 0.01 else None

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
        gx, gy = cx + bx * big_r, cy - by * (big_r / da)
        gx = np.clip(np.rint(gx).astype(np.int32), 0, dc - 1)
        gy = np.clip(np.rint(gy).astype(np.int32), 0, dr - 1)
        np.add.at(field, (gy, gx), np.float32(ink_one * HOLLOW_FIGURE))
        bx, by = _beam(ctx, n)
    # Gonio's own figure: where each point is with no words.
    fx, fy = cx + bx * r, cy - by * (r / da)
    ink = np.full(n, ink_one, dtype=np.float32)
    if keep is not None:
        pxs, pys, owner, chars = keep[:4]
        # The beam runs the path once a frame, from a phase that creeps on, so no point is favoured.
        st["phase"] = (st["phase"] + dt * 0.37) % 1.0
        pick = ((np.arange(n) / n + st["phase"]) * pxs.size).astype(np.int64) % pxs.size
        wob = (WOBBLE + WOBBLE_LOUD * float(np.clip(ctx.energy, 0.0, 1.0))) * punch
        lx = cx + (pxs[pick] - cx) * punch + bx * wob
        ly = cy + (pys[pick] - cy) * punch - by * wob / da
        ease = form * form * (3.0 - 2.0 * form)
        fx = fx + (lx - fx) * ease
        fy = fy + (ly - fy) * ease
        if synced and path is not None:
            ink *= np.where(owner[pick] < progress * chars, 1.0, UNSUNG).astype(np.float32)
        if hollow:
            ink *= np.float32(ease)        # the outline comes up as the words form

    px = np.clip(np.rint(fx).astype(np.int32), 0, dc - 1)
    py = np.clip(np.rint(fy).astype(np.int32), 0, dr - 1)
    gain = _gain(ctx) * (0.55 if playing is False else 1.0)
    if not (hollow and keep is None):
        np.add.at(field, (py, px), ink * np.float32(min(1.5, gain)))
    np.minimum(field, 1.0, out=field)
    if hollow and keep is not None:
        # Inside the letters stays dark, so the words read as holes cut in the light.
        field[keep[4]] *= np.float32(1.0 - form)

    # A kick, or a change of section, sends out a ghost of what is drawn now, swelling.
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
    # Gonio's own threshold for the free figure; a higher one as the words form, so a stroke is
    # the line the beam keeps to and not every dot its wobble ever touched.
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
    elif text and big is None:
        _foot(ctx, codes, cidx, text)
    if playing is False and h >= 8:
        tag = "II paused"
        codes[h - 1, :] = SPACE
        _put(codes, cidx, h - 1, max(0, (w - len(tag)) // 2), tag,
             ctx.ramp(np.full(len(tag), 0.5, dtype=np.float32)))
    return codes, cidx
