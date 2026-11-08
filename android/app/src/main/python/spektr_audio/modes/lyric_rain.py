"""Lyric Rain: the song's lines fall down the screen, all of them, in one steady stream.

The words themselves are the rain. Every line of the song sits in one column, spaced by when it
is sung, and the column falls at a constant speed: a line comes in at the top, crosses the "now"
row as it is sung (bright, swept letter by letter, as in Lyric Line), and falls on out at the
bottom, dimming. Nothing else is drawn: no glyph rain, no trail (a trail of the line's own
letters read as the line drawn three times). Until 2026-11-08 this was Matrix glyph rain with lines
riding in it, half of them rising; the user asked for the text itself to travel instead.

How it moves:

- **Song time.** The view's line and sweep give the song time (``times[index]`` plus the sweep's
  share of the line). A clock of its own runs on ``ctx.dt`` and is nudged toward that time by at
  most ``_NUDGE`` of its rate, so the fall stays smooth between the player's updates and never
  stops on a coarse one; a seek (``_JUMP_S`` off) moves it at once. Paused, it stops.
- **Constant speed.** ``_speed(h)`` rows a second, so a line's place is its sung time times the
  speed. Lines sung close together would crowd, so each line keeps at least its rows and two
  empty ones after the one before it; only there does the stream run faster.
- **Between rows.** A cell cannot move by less than a row, so a line sitting between two rows
  draws at full light in the one it is mostly in and a faint lead-in in the next (``_CROSS_MIN``,
  ``_LEAD``): it glides instead of stepping.

Untimed words (or times that say nothing) are spaced as if every line took ``_STEP_S``.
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
    _finite,
    _gain,
    _latin,
    _put,
    _say,
    _undrawable,
    safe_text,
    wrap,
)

#: The lyric column: as wide as the screen allows, up to this many columns.
_COL_MAX = 64

#: A lyric line wraps to at most this many rows.
_ROWS = 2

#: Empty rows kept at least between one line and the next.
_GAP = 2

#: Where the line being sung crosses, down the screen.
_NOW = 0.58

#: Untimed lines: each takes this long.
_STEP_S = 3.0

#: The clock leans toward the song time by at most this share of its rate; further off than
#: _JUMP_S seconds, it jumps.
_NUDGE = 0.15
_JUMP_S = 3.0
_PULL = 0.8

#: How far everything dims while paused.
_PAUSED_DIM = 0.60

#: How far into its next row a line is before that row shows a faint lead-in of it, and how bright
#: that lead-in gets at the half-way point.
_CROSS_MIN = 0.3
_LEAD = 0.45

#: Seconds a kick's glow takes to fade.
_GLOW_TAU = 0.12


def _speed(h: int) -> float:
    """Rows a second: a fourteenth of the screen, never under two, so a line crosses a tall screen
    in about fourteen seconds and a short one still moves."""
    return max(2.0, h / 14.0)


def _times(view, n: int) -> tuple[np.ndarray, bool]:
    """Each line's start in seconds, and whether those are the song's own (else ``_STEP_S`` apart)."""
    raw = tuple(getattr(view, "times", ()) or ())
    if len(raw) == n and n:
        t = np.array([_finite(x, np.nan) for x in raw], dtype=np.float64)
        if np.isfinite(t).all() and (np.diff(t) >= 0).all() and t[-1] - t[0] > 0:
            return t, True
    return np.arange(n, dtype=np.float64) * _STEP_S, False


def _song_time(view, times: np.ndarray, real: bool, index: int, progress: float) -> float:
    """Where the song is, in the times' own seconds: the line being sung and its sweep."""
    n = len(times)
    if 0 <= index < n:
        nxt = times[index + 1] if index + 1 < n else times[index] + (_STEP_S if not real else max(
            _STEP_S, _finite(getattr(view, "duration", 0.0) or 0.0) - times[index]))
        return float(times[index] + float(np.clip(progress, 0.0, 1.0)) * max(0.0, nxt - times[index]))
    if index >= n and n:
        return float(times[-1] + _STEP_S)
    pos = _finite(getattr(view, "position", 0.0)) if real else 0.0
    return float(min(pos, times[0])) if n else 0.0


def _layout(st: dict, lines, w: int, h: int, latin: bool, view) -> dict:
    """Wrapped rows and each line's place in the stream (rows), kept while the words and size hold."""
    key = (_words_key(lines), w, h, latin, tuple(getattr(view, "times", ()) or ()))
    lay = st.get("layout")
    if lay is not None and lay["key"] == key:
        return lay
    col_w = max(4, min(w - 4, _COL_MAX))
    rows = []
    for line in lines:
        text = safe_text(str(line), latin)
        rows.append(wrap(text, col_w, _ROWS) if text.strip() else [])
    times, real = _times(view, len(lines))
    v = _speed(h)
    place = np.zeros(len(lines), dtype=np.float64)
    for i in range(1, len(lines)):
        gap = max(1, len(rows[i - 1])) + _GAP
        place[i] = place[i - 1] + max(gap, (times[i] - times[i - 1]) * v)
    lay = {"key": key, "rows": rows, "times": times, "real": real, "place": place, "speed": v}
    st["layout"] = lay
    return lay


def _words_key(lines) -> tuple:
    return tuple(str(x) for x in lines)


def _offset(lay: dict, clock: float) -> float:
    """The stream's offset in rows at ``clock``: between two lines' times, between their places;
    before the first and after the last, on at the plain speed."""
    t, p, v = lay["times"], lay["place"], lay["speed"]
    if len(t) == 0:
        return clock * v
    if clock <= t[0]:
        return p[0] + (clock - t[0]) * v
    if clock >= t[-1]:
        return p[-1] + (clock - t[-1]) * v
    return float(np.interp(clock, t, p))


@mode("Lyric Rain", group="lyric", after="Lyric Gonio Hollow",
      blurb="the song's lines falling down the screen in one steady stream, each crossing the middle "
            "as it is sung")
def lyric_rain(ctx: Ctx):
    """The words as rain: every line falls at one steady speed, sung as it crosses the middle."""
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
    st = ctx.scratch("lyric_rain", lambda: {"clock": None, "glow": 0.0})
    st["glow"] = max(float(st["glow"]) * float(np.exp(-dt / _GLOW_TAU)), float(kick))
    gain = (_finite(_gain(ctx), 1.0) + 0.35 * st["glow"]) * (_PAUSED_DIM if paused else 1.0)
    gain = float(min(2.0, max(0.0, gain)))

    codes, cidx = empty(w, h)
    message = None
    if state != "ready":
        message = _MESSAGES.get(state, _MESSAGES["off"])
    elif not lines:
        message = _MESSAGES["none"]
    else:
        message = _undrawable(ctx.scratch("lyric_rain_script", dict), lines)
    if message:
        st["clock"] = None
        return _say(ctx, message, getattr(view, "track", None))

    latin = _latin(ctx)
    lay = _layout(st, lines, w, h, latin, view)
    target = _song_time(view, lay["times"], lay["real"], index, progress)
    clock = st["clock"]
    if clock is None or not np.isfinite(clock) or abs(target - clock) > _JUMP_S:
        clock = target
    if not paused:
        # Toward the song time at rate 1 + 0.8 * (how far off), solved exactly over dt so 30 and
        # 120 fps land in the same place, and never faster or slower than _NUDGE allows.
        e = target - clock
        after = (e + 1.0 / _PULL) * float(np.exp(-_PULL * dt)) - 1.0 / _PULL
        clock += float(np.clip(e - after, dt * (1.0 - _NUDGE), dt * (1.0 + _NUDGE)))
    st["clock"] = clock

    now = int(round(h * _NOW))
    offset = _offset(lay, clock)
    n = len(lines)
    current = index if 0 <= index < n else -1
    rows_of, place = lay["rows"], lay["place"]

    # Visible lines only: a line's top row is the now row plus how far the stream has run past it.
    tops = now + (offset - place)
    seen = np.nonzero((tops > -_ROWS - 2) & (tops < h + 1))[0]
    for i in seen:
        rows = rows_of[i]
        y_float = float(tops[i])
        if abs(y_float - round(y_float)) < 1e-6:
            y_float = float(round(y_float))
        y_int = int(np.floor(y_float))
        frac = y_float - y_int
        mid = y_float + max(1, len(rows)) / 2.0
        dist = abs(mid - (now + 0.5)) / max(1.0, h * 0.5)
        past = mid > now + 1
        # Dim toward the edges, so a line comes out of the dark at the top and goes back into it.
        edge = float(np.clip(min(y_float + 2.0, h + 1.0 - y_float) / 3.0, 0.15, 1.0))
        is_now = i == current
        if not rows:
            if is_now and 0 <= y_int < h:
                fill = float(min(1.0, max(0.0, progress)))
                x0 = max(0, (w - 5) // 2)
                for j in range(3):
                    lit_v = 0.30 + 0.70 * float(fill * 3.0 > j + 0.5)
                    _put(codes, cidx, y_int, x0 + 2 * j, _DOT,
                         ctx.ramp(np.array([min(1.0, lit_v * gain)], dtype=np.float32)))
            continue
        total = sum(LT.width(r) for r in rows)
        done = 0
        for r, row in enumerate(rows):
            cells = LT.width(row)
            if cells <= 0:
                continue
            if is_now and synced:
                sung = np.clip(progress * total - done - np.arange(cells, dtype=np.float64), 0.0, 1.0)
                level = (0.40 + 0.60 * sung) * gain * edge
            elif is_now:
                level = np.full(cells, gain * edge)
            else:
                level = np.full(cells, max(0.12, 1.0 - dist) * 0.55 * (0.8 if past else 1.0) * gain * edge)
            level = np.clip(level, 0.0, 1.0)
            done += cells
            x0 = max(0, (w - cells) // 2)
            y_row = y_float + r
            near = int(np.floor(y_row + 0.5))
            far = near + (1 if frac < 0.5 else -1)
            lead = min(frac, 1.0 - frac)
            span = slice(max(0, x0 - 1), min(w, x0 + cells + 1))
            if 0 <= near < h:
                codes[near, span] = SPACE
                _put(codes, cidx, near, x0, row, ctx.ramp(level.astype(np.float32)))
            if 0 <= far < h and lead >= _CROSS_MIN and r == (0 if far < near else len(rows) - 1):
                ghost = ((lead - _CROSS_MIN) / (0.5 - _CROSS_MIN)) ** 1.5 * _LEAD
                _put(codes, cidx, far, x0, row, ctx.ramp(np.clip(level * ghost, 0.0, 1.0).astype(np.float32)))

    return codes, cidx
