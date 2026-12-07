"""Lyric Rain: the song's lines fall down the screen, all of them, each waiting in the middle while sung.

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
- **The wait** (since 2026-12-08; it was one constant speed, and a line fell half the screen while
  it was sung: the user, "goes too fast and doesn't wait until the whole lyric is covered").
  Lines sit one above the next, a gap apart. The line being sung stays centred on the now row,
  drifting a little, until it has been sung (``lyrics.sweep_span``); then the stream glides,
  eased, to the next line, taking at least ``_MOVE_S`` (``_knots``, ``_offset``). Untimed words
  have no singing to wait for: there the stream runs steady, centre to centre.
- **Between rows.** A cell cannot move by less than a row, so a line sitting between two rows
  draws at full light in the one it is mostly in and a faint lead-in in the next (``_CROSS_MIN``,
  ``_LEAD``): it glides instead of stepping.

Untimed words (or times that say nothing) are spaced as if every line took ``_STEP_S``.

Since 2026-11-14 the words are dots, not type, whenever the song is in letters the dot font has
(``dotfont``, A-Z, digits, common marks; accents dropped). Type can only move a whole row at a
time. Dots move one dot at a time, a quarter of a row, and with pixels on an eighth: the stream
glides, and the whole frame goes out as pixels. Other scripts keep the type and its lead-in.

Since 2026-12-08 a song in a script of its own (Tamil, Hindi, Urdu...) with the lyrics script on
native rains in its own letters on Windows: each line drawn once from the script's face
(``fontstyles.NATIVE``) and turned into dots (``_native_layout``, ``_native_raster``), swept by
cluster. Elsewhere (Android) it stays as before.
"""

from __future__ import annotations

import unicodedata

import numpy as np

from .. import lyrictext as LT
from ..lyrics import sweep_span
from ..render import SPACE, cell_max, pack_braille
from . import Ctx, dotfont, empty, mode
from .gonio_beat import _kicks
from .lyric_line import _TWINS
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
    cells_of,
    pop_sweep,
    reading_for,
    reading_row,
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

#: Dots: a font pixel is one dot for every this many dot rows of screen (2 at 50 rows, 4 with pixels) ...
_DOTS_PER_UNIT = 100
#: ... but never so big that a row holds fewer letters than this; under _DOT_MIN_CHARS the type is used.
_DOT_CHARS = 16
_DOT_MIN_CHARS = 8
#: A line goes as dots if at least this share of its letters is in the dot font (the rest are dropped).
_DOT_SHARE = 0.8
#: Dots: the share of the width the words may take.
_DOT_WIDE = 0.9


#: The wait (2026-12-08, user: "goes too fast and doesn't wait until the whole lyric is covered"):
#: the line being sung sits on the now row while it is sung, drifting this share of its height,
#: then the stream glides on to the next line, taking at least _MOVE_S. Values picked side by side
#: by the user, 2026-12-08: drift 1.0 and 0.7 s over 0.5 and 0.45 s ("the soft").
_DRIFT = 1.0
_MOVE_S = 0.7

#: Native script (desktop): a line's box is this many dot-font letters tall, drawn from the
#: script's own face (``fontstyles.NATIVE``) as dots; a dot is lit at this coverage.
_NATIVE_TALL = 2.4
_NATIVE_INK = 110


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
    """Where the song is, in the times' own seconds: the player's position when the times are
    the song's own (the sweep ends when the singing does, often well before the next line: read
    as a share of the gap it ran the clock ahead), else the line being sung and its sweep."""
    n = len(times)
    pos = _finite(getattr(view, "position", np.nan), np.nan)
    if real and n and np.isfinite(pos) and getattr(view, "synced", False):
        return float(pos)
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
    tall = [max(1, len(r)) for r in rows]
    place = _place(tall, _GAP)
    kt, ko = _knots(lines, times, real, place, tall)
    lay = {"key": key, "rows": rows, "times": times, "real": real, "place": place, "speed": v,
           "kt": kt, "ko": ko}
    st["layout"] = lay
    return lay


def _words_key(lines) -> tuple:
    return tuple(str(x) for x in lines)


def _place(tall, gap: float) -> np.ndarray:
    """Each line's place in the stream: the next line sits above, clear of it by ``gap``. (The
    gap went by the lower line's height until 2026-12-08: a two-row line after a one-row line
    came a row too close.)"""
    place = np.zeros(len(tall), dtype=np.float64)
    for i in range(1, len(tall)):
        place[i] = place[i - 1] + max(1.0, float(tall[i])) + gap
    return place


def _knots(lines, times: np.ndarray, real: bool, place: np.ndarray, tall) -> tuple:
    """Where the stream is when: line ``i`` sits centred on the now row from its time until it
    has been sung (drifting ``_DRIFT`` of its height), then the stream glides to the next line,
    taking at least ``_MOVE_S``: when the singing runs right up to the next line, the glide runs
    into that line's first moment, never into the end of this one. Even knots start a wait, odd
    ones start a glide."""
    n = len(times)
    if not real:
        # Untimed words: nothing says when a line is sung, so a steady stream, centre to centre.
        return np.asarray(times, dtype=np.float64), np.array([place[i] - tall[i] / 2.0 for i in range(n)])
    pairs = list(zip(times, lines))
    kt, ko = [], []
    start = float(times[0]) if n else 0.0
    for i in range(n):
        centre = place[i] - tall[i] / 2.0
        drift = _DRIFT * tall[i] / 2.0
        nxt = float(times[i + 1]) if i + 1 < n else float(times[i]) + _STEP_S
        sung = sweep_span(pairs, i) if real else nxt - float(times[i])
        glide = max(start, min(float(times[i]) + max(0.0, sung), nxt))
        kt += [start, glide]
        ko += [centre - drift, centre + drift]
        start = max(nxt, glide + _MOVE_S)
    return np.array(kt), np.array(ko)


def _offset(lay: dict, clock: float) -> float:
    """The stream's offset at ``clock`` (``_knots``): waits linear, glides eased; before the first
    line and after the last, on at the plain speed."""
    kt, ko, v = lay["kt"], lay["ko"], lay["speed"]
    if len(kt) == 0:
        return clock * v
    if clock <= kt[0]:
        return float(ko[0] + (clock - kt[0]) * v)
    if clock >= kt[-1]:
        return float(ko[-1] + (clock - kt[-1]) * v)
    if not lay["real"]:
        return float(np.interp(clock, kt, ko))
    j = int(np.searchsorted(kt, clock, side="right")) - 1
    span = kt[j + 1] - kt[j]
    u = 1.0 if span <= 1e-9 else (clock - kt[j]) / span
    if j % 2:                                   # a glide: eased in and out
        u = u * u * (3.0 - 2.0 * u)
    return float(ko[j] + u * (ko[j + 1] - ko[j]))


def _dot_text(line: str) -> str | None:
    """The line in the dot font's capitals, letters it lacks dropped; None when too much would go."""
    flat = unicodedata.normalize("NFD", line.translate(_TWINS))
    flat = "".join(c for c in flat if not unicodedata.combining(c)).upper()
    letters = sum(1 for c in flat if not c.isspace())
    kept = " ".join("".join(c if c in dotfont.GLYPHS else " " for c in flat).split())
    if letters and sum(1 for c in kept if c != " ") < _DOT_SHARE * letters:
        return None
    return kept


def _dot_layout(st: dict, lines, ctx: Ctx, latin: bool, view) -> dict | None:
    """The song as dot words: each line's rows, the font pixel's size in dots, and each line's place in the stream (dot rows). None when the song is not in the dot font's letters, or the screen is too narrow."""
    dc, dr = ctx.dot_cols, ctx.dot_rows
    aspect = round(float(ctx.dot_aspect), 3)
    key = (_words_key(lines), dc, dr, aspect, latin, tuple(getattr(view, "times", ()) or ()))
    if st.get("dots_key") == key:
        return st["dots"]
    st["dots_key"], st["dots"] = key, None
    texts = [_dot_text(safe_text(str(line), latin)) for line in lines]
    if any(t is None for t in texts) or not any(texts):
        return None
    wide = int(dc * _DOT_WIDE)
    ux = max(1, min(dr // _DOTS_PER_UNIT, wide // (dotfont.ADVANCE * _DOT_CHARS)))
    per_row = wide // (dotfont.ADVANCE * ux)
    if per_row < _DOT_MIN_CHARS:
        return None
    uy = max(1, int(round(ux / aspect)))
    rows = [tuple(wrap(t, per_row, _ROWS)) if t else () for t in texts]
    tall = [dotfont.size(r, ux, uy)[1] if r else dotfont.H * uy for r in rows]
    times, real = _times(view, len(lines))
    v = _speed(ctx.h) * 4.0
    place = _place(tall, dotfont.LEADING * uy)
    kt, ko = _knots(lines, times, real, place, tall)
    st["dots"] = {"key": key, "rows": rows, "tall": tall, "ux": ux, "uy": uy, "times": times,
                  "real": real, "place": place, "speed": v, "kt": kt, "ko": ko}
    return st["dots"]


def _rain_native(ctx: Ctx) -> bool:
    """Lyrics script native: Rain draws the song's own letters as its own dots. It needs no text
    handed to the terminal (``Ctx.overlay``), so it does not wait for one: the overlay goes away
    while a notice shows or the theme is see-through, and Rain fell back to Latin letters then
    (user's screenshot, 2026-12-08: the Shift+F notice up, a song romanised)."""
    return getattr(ctx, "lyric_script", "original") == "native"


def _native_song(st: dict, lines) -> bool:
    """Whether a line of the song is in a script of its own (Indian, Arabic: ``LT.has_native``),
    worked out once per song."""
    key = _words_key(lines)
    if st.get("native_song_key") != key:
        st["native_song_key"] = key
        st["native_song"] = any(LT.has_native(str(x)) for x in lines)
    return st["native_song"]


def _native_layout(st: dict, lines, ctx: Ctx, view) -> dict | None:
    """The song as dots drawn from the script's own face, for a song the dot font cannot spell
    (lyrics script native; Windows, where spektr can draw text: ``textraster``). Same stream as
    ``_dot_layout``; each line's dots are made the first time it shows (``_native_raster``)."""
    from ..render import stage as S
    from ..render import textraster as TR

    if not TR.available():
        return None
    dc, dr = ctx.dot_cols, ctx.dot_rows
    aspect = max(0.25, float(ctx.dot_aspect))
    key = (_words_key(lines), dc, dr, round(aspect, 3), tuple(getattr(view, "times", ()) or ()))
    if st.get("native_key") == key:
        return st["native"]
    st["native_key"], st["native"] = key, None
    ux = max(1, min(dr // _DOTS_PER_UNIT, int(dc * _DOT_WIDE) // (dotfont.ADVANCE * _DOT_CHARS)))
    uy = max(1, int(round(ux / aspect)))
    px = max(10, int(round(_NATIVE_TALL * dotfont.H * uy * aspect)))   # the face's size, in dot widths
    wide = int(dc * _DOT_WIDE)
    japanese = LT.language(lines) == "ja"
    blocks = []
    for line in lines:
        text = LT.native_text(str(line)).strip()
        if not text:
            blocks.append(None)
            continue
        family, weight = S.styled("", text, "Lyric Rain", 700, japanese)
        b = S.Block(text, px, wide, weight, family)
        while len(b.rows) > _ROWS and b.px > 8:
            b = S.Block(text, int(b.px * 0.85), wide, weight, family)
        blocks.append(b)
    tall = [int(np.ceil(b.height / aspect)) if b else dotfont.H * uy for b in blocks]
    times, real = _times(view, len(lines))
    place = _place(tall, dotfont.LEADING * uy)
    kt, ko = _knots(lines, times, real, place, tall)
    st["native"] = {"key": key, "blocks": blocks, "raster": {}, "aspect": aspect, "tall": tall,
                    "ux": ux, "uy": uy, "times": times, "real": real, "place": place,
                    "speed": _speed(ctx.h) * 4.0, "kt": kt, "ko": ko}
    return st["native"]


def _native_raster(lay: dict, i: int) -> tuple:
    """Line ``i`` of a native layout as dots: (lit, cluster of each dot or -1, clusters, letters
    for the word pop), rows centred, made once."""
    from ..render import textraster as TR

    got = lay["raster"].get(i)
    if got is not None:
        return got
    b, aspect = lay["blocks"][i], lay["aspect"]
    tall_px = max(1, b.height)
    width = max(1, b.width)
    lit = np.zeros((tall_px, width), dtype=bool)
    who = np.full((tall_px, width), -1, dtype=np.int32)
    k0 = 0
    letters = []
    for r, (_a, _b, text) in enumerate(b.rows):
        m, pad = TR.mask(text, b.px, b.weight, b.family, b.rtl)
        groups = LT.clusters(text)
        ends = np.array([TR.size("".join(groups[:j + 1]), b.px, b.weight, b.family, b.rtl)[0]
                         for j in range(len(groups))], dtype=np.int32)
        rw = int(ends[-1]) if len(ends) else 0
        x0 = (width - rw) // 2
        y0 = r * b.line_h
        ink = np.asarray(m)[pad:pad + b.line_h, pad:pad + rw] >= _NATIVE_INK
        hh, ww = min(ink.shape[0], tall_px - y0), min(ink.shape[1], width - x0)
        if hh <= 0 or ww <= 0:
            continue
        cols = np.arange(ww)
        if b.rtl:
            cols = rw - 1 - cols
        owner = np.minimum(np.searchsorted(ends, cols, side="right"), len(groups) - 1) + k0
        lit[y0:y0 + hh, x0:x0 + ww] |= ink[:hh, :ww]
        who[y0:y0 + hh, x0:x0 + ww] = np.where(ink[:hh, :ww], owner[None, :], who[y0:y0 + hh, x0:x0 + ww])
        letters += [" " if g.isspace() else "x" for g in groups] + [" "]
        k0 += len(groups) + 1
    if abs(aspect - 1.0) > 0.05:                 # dots taller than wide: fewer dot rows
        pick = np.minimum((np.arange(int(np.ceil(tall_px / aspect))) * aspect).astype(int), tall_px - 1)
        lit, who = lit[pick], who[pick]
    got = lay["raster"][i] = (lit, who, max(1, k0 - 1), "".join(letters[:max(1, k0 - 1)]) + " ")
    return got


def _rain_dots(ctx: Ctx, lay: dict, clock: float, current: int, progress: float, synced: bool,
               gain: float):
    """The stream as dot words: every line that is on screen, where the clock puts it, to the dot."""
    dc, dr = ctx.dot_cols, ctx.dot_rows
    ux, uy = lay["ux"], lay["uy"]
    level = np.zeros((dr, dc), dtype=np.float32)
    now = int(round(dr * _NOW))
    tops = now + (_offset(lay, clock) - lay["place"])
    seen = np.nonzero((tops > -np.array(lay["tall"]) - 1) & (tops < dr + 1))[0]
    for i in seen:
        native = "blocks" in lay
        rows = (lay["blocks"][i],) if native and lay["blocks"][i] is not None else (() if native else lay["rows"][i])
        tall = lay["tall"][i]
        y0 = int(round(float(tops[i])))
        dist = abs(y0 + tall / 2.0 - now) / max(1.0, dr * 0.5)
        past = y0 > now + tall
        edge = float(np.clip(min(y0 + tall, dr - y0) / (3.0 * dotfont.H * uy), 0.15, 1.0))
        is_now = i == current
        if not rows:
            if is_now:
                fill = float(min(1.0, max(0.0, progress)))
                side = 2 * ux
                x0 = (dc - 5 * side) // 2
                for j in range(3):
                    lit_v = (0.30 + 0.70 * float(fill * 3.0 > j + 0.5)) * gain
                    ys = slice(max(0, y0), max(0, min(dr, y0 + 2 * uy)))
                    level[ys, x0 + 2 * j * side:x0 + (2 * j + 1) * side] = min(1.0, lit_v)
            continue
        if native:
            mask, who, chars, letters = _native_raster(lay, i)
        else:
            mask, who, chars = dotfont.raster(rows, ux, uy)
            letters = " ".join(rows) + " "
        bh, bw = mask.shape
        x0 = (dc - bw) // 2
        ya, yb = max(0, y0), min(dr, y0 + bh)
        xa, xb = max(0, x0), min(dc, x0 + bw)
        if ya >= yb or xa >= xb:
            continue
        part = mask[ya - y0:yb - y0, xa - x0:xb - x0]
        if is_now and synced:
            sung = pop_sweep(ctx, 0, letters,
                             np.clip(progress * chars - np.arange(chars + 1, dtype=np.float64), 0.0, 1.0))
            per = np.clip((0.40 + 0.60 * sung) * gain * edge, 0.0, 1.0).astype(np.float32)
            value = per[np.maximum(who[ya - y0:yb - y0, xa - x0:xb - x0], 0)]
        elif is_now:
            value = np.float32(min(1.0, gain * edge))
        else:
            value = np.float32(min(1.0, max(0.12, 1.0 - dist) * 0.55 * (0.8 if past else 1.0) * gain * edge))
        np.maximum(level[ya:yb, xa:xb], np.where(part, value, np.float32(0.0)), out=level[ya:yb, xa:xb])

    codes, cidx = empty(ctx.w, ctx.h)
    packed = pack_braille(level > 0.0)
    tint = np.asarray(ctx.ramp(cell_max(level)), dtype=np.int32)
    hh, ww = min(ctx.h, packed.shape[0]), min(ctx.w, packed.shape[1])
    codes[:hh, :ww] = packed[:hh, :ww]
    cidx[:hh, :ww] = tint[:hh, :ww]
    return codes, cidx


#: Lyrics script native, a song in a script the rain's dot letters cannot spell.
_RAIN_LATIN = "Lyric Rain spells in Latin dots. Lyrics, Lyric Line, TTY and Bootleg show this script."


@mode("Lyric Rain", group="lyric", after="Lyric Gonio Hollow",
      blurb="the song's lines falling down the screen, each waiting in the middle until it is sung, "
            "then the rain moves on")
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
        if _rain_native(ctx) and _native_song(st, lines):
            message = None if _native_layout(st, lines, ctx, view) is not None else (message and _RAIN_LATIN)
    if message:
        st["clock"] = None
        return _say(ctx, message, getattr(view, "track", None))

    latin = _latin(ctx)
    dots = st.get("native") if _rain_native(ctx) and _native_song(st, lines) else None
    dots = dots or _dot_layout(st, lines, ctx, latin, view)
    lay = dots if dots is not None else _layout(st, lines, w, h, latin, view)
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
    if dots is not None:
        return _rain_dots(ctx, dots, clock, index if 0 <= index < len(lines) else -1,
                          float(np.clip(progress, 0.0, 1.0)), synced, gain)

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
                sung = pop_sweep(ctx, r, cells_of(row),
                                 np.clip(progress * total - done - np.arange(cells, dtype=np.float64), 0.0, 1.0))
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

    # The reading of the line being sung, at the foot: the lines themselves are falling.
    reading_row(ctx, codes, cidx, h - 1, reading_for(ctx, lines, current), 0.45 * gain)
    return codes, cidx
