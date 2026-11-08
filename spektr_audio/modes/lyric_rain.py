"""Lyric Rain: the words falling (or rising) in streams, Matrix + Rain + Lyrics.

Matrix gives the glyph columns, Rain gives the streaks that never stop. The
song's lines travel vertically as the Matrix drops do: words are streams, and
the stream being sung burns brightest and is swept as it is sung, as in
Lyric Line. Every stream moves either down or up, alternating by line (even
lyric lines fall, odd ones rise) so neighbours cross on their way past each
other. Motion is seconds-based (`off` accumulated from `ctx.dt`), so the
same seconds at 30 and 120 fps land in the same place; sub-cell motion rides
on the glyph heads' fractional brightness (the head and tail cells fade by
fraction, as the brief allows) and on a faint trailing row that follows the
words. Paused (`playing is False`) the rain freezes and dims a little.

No song, searching, or no lyrics shows the same sentence the other lyric
modes show (`_MESSAGES`), with the glyph rain behind it so the mode keeps
moving. With no view object at all the rain holds still, as Lyrics' off
message does.
"""

from __future__ import annotations

import numpy as np

from .. import lyrictext as LT
from ..render import SPACE
from . import Ctx, empty, mode
from .gonio_beat import _kicks
from .lyrics import (
    _DOT,
    _MESSAGES,
    _MIN_H,
    _MIN_W,
    _fade,
    _finite,
    _gain,
    _latin,
    _put,
    _undrawable,
    safe_text,
    wrap,
)

#: Words travel this many rows a second, in constant motion.
_WORD_SPEED = 6.0

#: Rows per stream slot (block + gap): phases are spaced this far apart.
_SLOT = 4

#: The lyric column: as wide as the screen allows, up to this many columns.
_COL_MAX = 64

#: A lyric line wraps to at most this many rows in its stream.
_ROWS = 2

#: Lyric lines shown either side of the one being sung.
_HALF = 3

#: Glyph rain brightness against the words (a share of the word gain).
_BG_DIM = 0.34

#: How far everything dims while paused.
_PAUSED_DIM = 0.60

#: Trailing row weight against the word it follows.
_TRAIL = 0.22

#: Seconds a kick flash takes to fade.
_GLOW_TAU = 0.12

#: Matrix's glyph pool: digits, katakana, symbols — no Latin letters, so a
#: word cell is never confused with the rain behind it.
_GLYPHS = np.array(
    [ord(c) for c in "0123456789ｱｲｳｴｵｶｷｸｹｺｻｼｽｾｿﾀﾁﾂﾃﾄﾅﾆﾇﾈﾉﾊﾋﾌﾍﾎﾏﾐﾑﾒﾓﾔﾕﾖﾗﾘﾙﾚﾛﾜﾝ<>|=+*"],
    dtype=np.int32,
)


def _lit(distance: float, past: bool) -> float:
    """How bright a non-current line is by its distance from the sung one."""
    return max(0.20, 1.0 - 0.6 * distance) * (0.85 if past else 1.0)


def _spawn(w: int, h: int) -> dict:
    """Static glyph columns for Matrix-style rain: one head per text column."""
    rng = np.random.default_rng(11)
    length = rng.integers(max(3, h // 5), max(5, h), w).astype(np.float64)
    return {
        "phase": rng.uniform(0.0, 1.0, w) * (h + 2 * length),
        "spd": rng.uniform(5.0, 18.0, w),
        "len": length,
        "glyph": _GLYPHS[rng.integers(0, len(_GLYPHS), (h, w))],
    }


def _background(ctx: Ctx, st: dict, off: float, gain: float, glow: float, codes, cidx) -> None:
    """Dim glyph columns falling down, fractional heads, into `codes`/`cidx`."""
    w, h = ctx.w, ctx.h
    length = st["len"]
    # A column travels from fully above (head = -len) to fully below
    # (head = h + len), so it must wrap over h + 2*len.
    period = h + 2 * length
    heads = np.mod(st["phase"] + off * st["spd"], period) - length
    # Snap heads that land a hair from a whole row (frame-rate summation
    # error), so the same seconds at 30 and 120 fps draw the same picture.
    near = np.rint(heads)
    heads = np.where(np.abs(heads - near) < 1e-6, near, heads)
    y = np.arange(h)[:, None]
    behind = heads[None, :] - y
    lit = (behind >= 0) & (behind < length[None, :])
    bright = np.where(lit, 1.0 - behind / length[None, :], 0.0) ** 1.6
    level = bright * (_BG_DIM * gain)
    codes[:] = np.where(lit, st["glyph"], SPACE)
    cidx[:] = ctx.ramp(np.clip(level, 0.0, 1.0))
    headrow = np.rint(heads).astype(np.int32)
    ok = (headrow >= 0) & (headrow < h)
    cols = np.flatnonzero(ok)
    if cols.size:
        head_lvl = min(1.0, 0.75 + 0.40 * glow)
        cidx[headrow[cols], cols] = int(ctx.ramp(np.array([head_lvl], dtype=np.float32))[0])


def _draw_message(ctx: Ctx, codes, cidx, text: str, gain: float) -> None:
    """A short sentence centred, as the other lyric modes draw it."""
    rows = wrap(safe_text(text, _latin(ctx)), ctx.w - 2, 3)
    top = max(0, (ctx.h - len(rows)) // 2)
    for i, row in enumerate(rows):
        if not row:
            continue
        x0 = max(0, (ctx.w - LT.width(row)) // 2)
        _put(codes, cidx, top + i, x0, row, ctx.ramp(_fade(row, 0.28, 1.0, gain)))


@mode("Lyric Rain", group="lyric", after="Lyric Gonio",
      blurb="the song's lines falling and rising like rain, the one being sung brightest")
def lyric_rain(ctx: Ctx):
    """Lyric lines as Matrix rain: falling and rising streams, the sung line brightest."""
    w, h = ctx.w, ctx.h
    if w < _MIN_W or h < _MIN_H:
        return empty(w, h)

    view = ctx.lyric
    state = str(getattr(view, "state", "off"))
    lines = tuple(getattr(view, "lines", ()) or ())
    index = int(_finite(getattr(view, "index", -1), -1))
    progress = _finite(getattr(view, "progress", 0.0))
    synced = bool(getattr(view, "synced", False))
    playing = getattr(view, "playing", None)
    paused = playing is False

    kick_st = ctx.scratch("lyric_rain_kick", dict)
    kick, _env, _changed = _kicks(ctx, kick_st)
    if paused or view is None:
        kick = 0.0

    dt = max(0.0, _finite(ctx.dt, 1.0 / 60.0))
    st = ctx.scratch("lyric_rain", lambda: {"off": 0.0, "glow": 0.0, **_spawn(w, h)})
    st["off"] += dt * (0.0 if (paused or view is None) else 1.0)
    decay = float(np.exp(-dt / _GLOW_TAU))
    st["glow"] = max(float(st.get("glow", 0.0)) * decay, float(kick) if kick else 0.0)
    glow = float(st["glow"])

    gain = _finite(_gain(ctx), 1.0)
    gain = (_finite(gain, 1.0) + 0.35 * glow) * (_PAUSED_DIM if paused else 1.0)
    gain = float(min(2.0, max(0.0, gain)))

    codes, cidx = empty(w, h)
    _background(ctx, st, float(st["off"]), gain, glow, codes, cidx)

    message = None
    if state != "ready":
        message = _MESSAGES.get(state, _MESSAGES["off"])
    elif not lines:
        message = _MESSAGES["none"]
    else:
        refusal = _undrawable(ctx.scratch("lyric_rain_script", dict), lines)
        if refusal:
            message = refusal
    if message is not None:
        _draw_message(ctx, codes, cidx, message, gain)
        return codes, cidx

    latin = _latin(ctx)
    col_w = min(w - 4, _COL_MAX)
    n = len(lines)
    eff = index if 0 <= index < n else (-1 if index < 0 else n - 1)
    start = max(0, eff - _HALF) if eff >= 0 else 0
    end = min(n, eff + _HALF + 1) if eff >= 0 else min(n, _HALF + 1)
    period = h + _SLOT

    blocks = []
    for i in range(start, end):
        text = safe_text(str(lines[i]), latin)
        rows = wrap(text, col_w, _ROWS) if text else []
        direction = 1 if i % 2 == 0 else -1
        phase = (i * _SLOT) % period
        y_float = ((phase + float(st["off"]) * _WORD_SPEED * direction) % period) - _SLOT
        nearest = round(y_float)
        if abs(y_float - nearest) < 1e-6:
            y_float = float(nearest)
        y_int = int(np.floor(y_float))
        frac = y_float - y_int
        block_h = len(rows)
        edge = 1.0 - 0.4 * (max(0.0, -y_float) + max(0.0, y_float + block_h - h))
        edge = max(0.15, edge)
        current = i == index
        dist = abs(i - eff) if eff >= 0 else i + 1
        past = i < eff if eff >= 0 else False
        total = sum(LT.width(r) for r in rows)
        levels = []
        done = 0
        for row in rows:
            cells = LT.width(row)
            if cells <= 0:
                levels.append(np.zeros(0, dtype=np.float64))
                continue
            if current and synced:
                sung = np.clip(progress * total - done - np.arange(cells, dtype=np.float64), 0.0, 1.0)
                lvl = (0.40 + 0.60 * sung) * gain * edge
            elif current:
                lvl = np.full(cells, gain * edge, dtype=np.float64)
            else:
                lvl = np.full(cells, _lit(dist, past) * 0.55 * gain * edge, dtype=np.float64)
            levels.append(np.clip(lvl, 0.0, 1.0))
            done += cells
        blocks.append((i, rows, levels, y_int, frac, direction, current, edge))

    # Trails first (dim, one row behind the motion), mains on top of them.
    for i, rows, levels, y_int, frac, direction, current, edge in blocks:
        if not rows:
            continue
        if direction == 1:
            ty, lvl = y_int - 1, levels[0]
            w_factor = _TRAIL * (0.4 + 0.6 * frac)
        else:
            ty, lvl = y_int + len(rows), levels[-1]
            w_factor = _TRAIL * (0.4 + 0.6 * (1.0 - frac))
        text_row = rows[0] if direction == 1 else rows[-1]
        if 0 <= ty < h and lvl.size:
            x0 = max(0, (w - LT.width(text_row)) // 2)
            _put(codes, cidx, ty, x0, text_row,
                 ctx.ramp(np.clip(lvl * w_factor, 0.0, 1.0).astype(np.float32)))

    for i, rows, levels, y_int, frac, direction, current, edge in blocks:
        if not rows:
            if current and 0 <= y_int < h:
                fill = float(min(1.0, max(0.0, progress)))
                x0 = max(0, (w - 5) // 2)
                for j in range(3):
                    lit_v = 0.30 + 0.70 * float(fill * 3.0 > j + 0.5)
                    _put(codes, cidx, y_int, x0 + 2 * j, _DOT,
                         ctx.ramp(np.array([min(1.0, lit_v * gain)], dtype=np.float32)))
            continue
        for r, row in enumerate(rows):
            y = y_int + r
            if y < 0 or y >= h:
                continue
            lvl = levels[r] * (1.0 - 0.10 * frac)
            if not lvl.size:
                continue
            x0 = max(0, (w - LT.width(row)) // 2)
            _put(codes, cidx, y, x0, row,
                 ctx.ramp(np.clip(lvl, 0.0, 1.0).astype(np.float32)))

    return codes, cidx
