"""Lyric Line: the one line being sung, as big as the screen lets it be."""

from __future__ import annotations

import unicodedata
from functools import lru_cache

import numpy as np

from .. import fonts
from .. import lyrictext as LT
from ..analysis import resample_bands
from ..render import SPACE
from . import Ctx, empty, mode
from .lyrics import (
    _DOT,
    _MESSAGES,
    _MIN_H,
    _MIN_W,
    _finite,
    _gain,
    _latin,
    _native,
    _one,
    _put,
    _say,
    _undrawable,
    cells_of,
    pop_sweep,
    reading_for,
    reading_row,
    safe_text,
    stage_sheet,
    wrap,
)

_UPPER, _LOWER, _FULL = "▀", "▄", "█"

_SCALES = (3, 2, 1)

_BIG_ROWS = {3: 2, 2: 2, 1: 3}

_PLAIN_ROWS = 3

_RISE_S = 0.16
_STAGGER_S = 0.014

_RISE_PIXELS = 3

_ART_RISE = 2

_SETTLED_S = 10.0

_BACKDROP_GLYPH = "░"
_BACKDROP_LOW, _BACKDROP_RANGE, _BACKDROP_TOP = 0.10, 0.22, 0.34

_GLYPHS = {
    "A": (".#.", "#.#", "###", "#.#", "#.#"),
    "B": ("##.", "#.#", "##.", "#.#", "##."),
    "C": (".##", "#..", "#..", "#..", ".##"),
    "D": ("##.", "#.#", "#.#", "#.#", "##."),
    "E": ("###", "#..", "##.", "#..", "###"),
    "F": ("###", "#..", "##.", "#..", "#.."),
    "G": (".##", "#..", "#.#", "#.#", ".##"),
    "H": ("#.#", "#.#", "###", "#.#", "#.#"),
    "I": ("###", ".#.", ".#.", ".#.", "###"),
    "J": ("..#", "..#", "..#", "#.#", ".#."),
    "K": ("#.#", "#.#", "##.", "#.#", "#.#"),
    "L": ("#..", "#..", "#..", "#..", "###"),
    "M": ("#.#", "###", "###", "#.#", "#.#"),
    "N": ("##.", "#.#", "#.#", "#.#", "#.#"),
    "O": (".#.", "#.#", "#.#", "#.#", ".#."),
    "P": ("##.", "#.#", "##.", "#..", "#.."),
    "Q": (".#.", "#.#", "#.#", "###", "..#"),
    "R": ("##.", "#.#", "##.", "#.#", "#.#"),
    "S": (".##", "#..", ".#.", "..#", "##."),
    "T": ("###", ".#.", ".#.", ".#.", ".#."),
    "U": ("#.#", "#.#", "#.#", "#.#", "###"),
    "V": ("#.#", "#.#", "#.#", "#.#", ".#."),
    "W": ("#.#", "#.#", "###", "###", "#.#"),
    "X": ("#.#", "#.#", ".#.", "#.#", "#.#"),
    "Y": ("#.#", "#.#", ".#.", ".#.", ".#."),
    "Z": ("###", "..#", ".#.", "#..", "###"),
    "0": ("###", "#.#", "#.#", "#.#", "###"),
    "1": (".#.", "##.", ".#.", ".#.", "###"),
    "2": ("##.", "..#", ".#.", "#..", "###"),
    "3": ("##.", "..#", ".#.", "..#", "##."),
    "4": ("#.#", "#.#", "###", "..#", "..#"),
    "5": ("###", "#..", "##.", "..#", "##."),
    "6": (".##", "#..", "###", "#.#", "###"),
    "7": ("###", "..#", ".#.", ".#.", ".#."),
    "8": ("###", "#.#", "###", "#.#", "###"),
    "9": ("###", "#.#", "###", "..#", "##."),
    ".": ("...", "...", "...", "...", ".#."),
    ",": ("...", "...", "...", ".#.", "#.."),
    "!": (".#.", ".#.", ".#.", "...", ".#."),
    "?": ("##.", "..#", ".#.", "...", ".#."),
    "'": (".#.", ".#.", "...", "...", "..."),
    '"': ("#.#", "#.#", "...", "...", "..."),
    "-": ("...", "...", "###", "...", "..."),
    ":": ("...", ".#.", "...", ".#.", "..."),
    "(": (".#.", "#..", "#..", "#..", ".#."),
    ")": (".#.", "..#", "..#", "..#", ".#."),
    "/": ("..#", "..#", ".#.", "#..", "#.."),
    " ": ("...", "...", "...", "...", "..."),
}

_BITMAPS = {
    ch: np.array([[c == "#" for c in row] for row in rows], dtype=bool)
    for ch, rows in _GLYPHS.items()
}

_TWINS = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "…": "."})


def bigify(text: str) -> str | None:
    """The line in the font's capitals, or ``None`` if any letter is not in it."""
    flat = unicodedata.normalize("NFD", text.translate(_TWINS))
    flat = "".join(c for c in flat if not unicodedata.combining(c)).upper()
    flat = " ".join(flat.split())
    if not flat or any(c not in _BITMAPS for c in flat):
        return None
    return flat


def _rows_needed(scale: int) -> int:
    """Text rows one row of letters takes: five pixel rows, two to a cell."""
    return (5 * scale + 1) // 2


def _fit(text: str, w: int, h: int) -> tuple[int, list[str]] | None:
    """The biggest scale at which every word fits, with the words wrapped for it."""
    words = text.split()
    for scale in _SCALES:
        per_row = (w - 2 + scale) // (4 * scale)
        if per_row < 3:
            continue
        rows = wrap(text, per_row, _BIG_ROWS[scale])
        if len(" ".join(rows).split()) != len(words) or any(len(r) > per_row for r in rows):
            continue
        height = len(rows) * _rows_needed(scale) + (len(rows) - 1)
        if height <= h - 2:
            return scale, rows
    return None


def _pixels(row: str, scale: int, rise: np.ndarray) -> np.ndarray:
    """One row of letters as pixels, each letter lowered by its own ``rise``."""
    tall = 5 * scale
    pad = _RISE_PIXELS * scale
    step = 4 * scale
    canvas = np.zeros((tall + pad + (tall + pad) % 2, step * len(row)), dtype=bool)
    for i, ch in enumerate(row):
        glyph = np.kron(_BITMAPS[ch], np.ones((scale, scale), dtype=bool))
        y = int(round(float(rise[i]) * pad))
        canvas[y : y + tall, i * step : i * step + 3 * scale] = glyph
    return canvas


def _cells(pixels: np.ndarray) -> np.ndarray:
    """Pairs of pixel rows folded into half-block characters."""
    top, bottom = pixels[0::2], pixels[1::2]
    codes = np.full(top.shape, SPACE, dtype=np.int32)
    codes[top & ~bottom] = ord(_UPPER)
    codes[~top & bottom] = ord(_LOWER)
    codes[top & bottom] = ord(_FULL)
    return codes


def _dots(ctx: Ctx, codes, cidx, row: int, fill: float, gain: float) -> None:
    """Three dots that fill in as the wait for the next line runs out."""
    start = max(0, (ctx.w - 5) // 2)
    for j in range(3):
        lit = 0.30 + 0.70 * float(np.clip(fill, 0.0, 1.0) * 3.0 > j + 0.5)
        _put(codes, cidx, row, start + 2 * j, _DOT, ctx.ramp(np.array([min(1.0, lit * gain)])))


def _backdrop(ctx: Ctx, codes, cidx) -> None:
    """Faint bars that move with the music, in the cells the words left empty."""
    w, h = ctx.w, ctx.h
    step = 3 if w >= 90 else 2
    n = max(4, w // step)
    levels = np.clip(resample_bands(ctx.bands, n) * 1.4, 0.0, 1.0)
    tall = np.rint(levels * (h - 1)).astype(int)
    x = np.arange(w)
    bar = np.minimum(x // step, n - 1)
    solid = (x % step) < step - 1
    rows = np.arange(h)[:, None]
    lit = (rows >= (h - tall[bar])[None, :]) & solid[None, :] & (codes == SPACE)
    depth = (h - np.arange(h)) / max(1, h)
    pos = np.clip(_BACKDROP_LOW + _BACKDROP_RANGE * depth * (0.7 + 0.5 * float(ctx.pulse)),
                  0.0, _BACKDROP_TOP).astype(np.float32)
    colours = np.asarray(ctx.ramp(pos), dtype=np.int32)
    codes[lit] = ord(_BACKDROP_GLYPH)
    cidx[lit] = np.broadcast_to(colours[:, None], lit.shape)[lit]


def _big(ctx, codes, cidx, scale, rows, progress, synced, age, gain) -> None:
    """The line in the pixel font, centred, the sung part lit."""
    w, h = ctx.w, ctx.h
    gap = 1
    height = len(rows) * _rows_needed(scale) + (len(rows) - 1) * gap
    top = max(0, (h - height) // 2)
    total = sum(len(r) for r in rows)
    done = 0
    for r, row in enumerate(rows):
        n = len(row)
        index = np.arange(n)
        rise = 1.0 - np.clip((age - index * _STAGGER_S) / _RISE_S, 0.0, 1.0)
        seen = 1.0 - rise
        if synced:
            sung = pop_sweep(ctx, r, row, np.clip(progress * total - done - index, 0.0, 1.0))
        else:
            sung = np.ones(n)
        level = np.clip((0.40 + 0.60 * sung) * gain * (0.25 + 0.75 * seen), 0.0, 1.0)
        pix = _pixels(row, scale, rise)
        cells = _cells(pix)
        colours = ctx.ramp(np.repeat(level, 4 * scale).astype(np.float32))
        x0 = max(0, (w - pix.shape[1] + scale) // 2)
        y0 = top + r * (_rows_needed(scale) + gap)
        for cy in range(cells.shape[0]):
            y = y0 + cy
            if y < 0 or y >= h:
                continue
            line = cells[cy][: max(0, w - x0)]
            xs = np.arange(x0, x0 + len(line))
            lit = line != SPACE
            codes[y, xs[lit]] = line[lit]
            cidx[y, xs[lit]] = np.asarray(colours, dtype=np.int32)[: len(line)][lit]
        done += n


def _plain(ctx, codes, cidx, text, progress, synced, age, gain) -> None:
    """The line in ordinary type, wrapped, for whatever the font cannot draw."""
    rows = wrap(text, ctx.w - 4, _PLAIN_ROWS)
    top = max(0, (ctx.h - len(rows)) // 2)
    total = sum(LT.width(r) for r in rows)
    done = 0
    seen = float(np.clip(age / _RISE_S, 0.0, 1.0))
    for r, row in enumerate(rows):
        n = LT.width(row)
        if synced:
            sung = pop_sweep(ctx, r, cells_of(row), np.clip(progress * total - done - np.arange(n), 0.0, 1.0))
        else:
            sung = np.ones(n)
        level = np.clip((0.40 + 0.60 * sung) * gain * (0.25 + 0.75 * seen), 0.0, 1.0)
        x0 = max(0, (ctx.w - n) // 2)
        _put(codes, cidx, top + r, x0, row, ctx.ramp(level.astype(np.float32)))
        done += n


@lru_cache(maxsize=64)
def _art_fit(key: str, text: str, w: int, h: int) -> tuple | None:
    """The line in an art font, wrapped by words into rows that fit the screen, or None."""
    font = fonts.load(key)
    spelled = fonts.prepare(text, font) if font is not None else None
    if not spelled:
        return None
    rows: list[str] = []
    for word in spelled.split():
        trial = f"{rows[-1]} {word}" if rows else word
        art = fonts.render(key, trial)
        if rows and art is not None and art.width <= w - 2:
            rows[-1] = trial
            continue
        art = fonts.render(key, word)
        if art is None or art.width > w - 2 or art.height > h - 2:
            return None
        rows.append(word)
    arts = tuple((row, fonts.render(key, row)) for row in rows)
    height = sum(a.height for _, a in arts) + len(arts) - 1
    return arts if height <= h - 2 else None


_WARM_AFTER_S = 0.25


def warm_next(st: dict, ctx: Ctx, key: str, w: int, h: int, latin: bool) -> None:
    """Draw the next line's letters early, once the current line has settled, so the change costs nothing.

    ``_art_fit`` is cached; this asks for exactly what the mode will ask for when the next line arrives
    (same font, same text after ``safe_text``, same size). Cheap when already warm: one tuple compare."""
    view = ctx.lyric
    lines = tuple(getattr(view, "lines", ()) or ())
    nxt = int(getattr(view, "index", -1)) + 1
    if not 0 <= nxt < len(lines) or st.get("warmed") == (nxt, key, w, h, latin):
        return
    st["warmed"] = (nxt, key, w, h, latin)
    text = safe_text(lines[nxt], latin)
    if text and fonts.load(key) is not None:
        _art_fit(key, text, w, h)


def _art(ctx, codes, cidx, rows, progress, synced, age, gain) -> None:
    """The line in an art font, centred, each letter rising in and lit as it is sung."""
    w, h = ctx.w, ctx.h
    y0 = max(0, (h - sum(a.height for _, a in rows) - len(rows) + 1) // 2)
    total = sum(len(t) for t, _ in rows)
    done = 0
    for r, (text, art) in enumerate(rows):
        index = np.arange(len(text))
        rise = 1.0 - np.clip((age - index * _STAGGER_S) / _RISE_S, 0.0, 1.0)
        if synced:
            sung = pop_sweep(ctx, r, text, np.clip(progress * total - done - index, 0.0, 1.0))
        else:
            sung = np.ones(len(text))
        level = np.clip((0.40 + 0.60 * sung) * gain * (0.25 + 0.75 * (1.0 - rise)), 0.0, 1.0)
        lit = level[art.owner].astype(np.float32)
        drop = np.rint(rise[art.owner] * _ART_RISE).astype(int)
        xs = max(0, (w - art.width) // 2) + np.arange(art.width)
        for y in range(art.height):
            ys = y0 + y + drop
            ok = (xs < w) & (ys >= 0) & (ys < h)
            ink = ok & (art.chars[y] != SPACE)
            if ink.any():
                codes[ys[ink], xs[ink]] = art.chars[y][ink]
                cidx[ys[ink], xs[ink]] = ctx.ramp((art.ink[y] * lit)[ink])
        y0 += art.height + 1
        done += len(text)


def _native_line(ctx: Ctx, codes, cidx, lines, index: int, raw: str, progress: float, synced: bool,
                 age: float, gain: float, playing) -> tuple:
    """A line in a script the grid cannot hold (lyrics script native): handed to the renderer as
    one line of real text two rows tall (``Ctx.overlay``), which the terminal prints at double
    size where it can (``render.direct.Screen.text_over``) and the app sets big. It rises in like
    the drawn lines, and its clusters light as they are sung. The two rows stay empty under it,
    the backdrop too: a double-size row doubles whatever else is on it."""
    h, w = codes.shape
    text = LT.native_text(raw)
    # The terminal doubles two rows at most; the app sets the line as big as a band of rows.
    tall = max(3, int(h * 0.4)) if getattr(ctx, "overlay_big", True) else 2
    row = max(0, h // 2 - tall // 2)
    rise = min(1.0, age / _RISE_S)
    groups = LT.clusters(text)
    sung = (LT.native_progress(text, progress) if synced else len(groups))
    lo = _one(ctx, (0.30 + 0.15 * rise) * gain)
    hi = _one(ctx, min(1.0, gain * (0.6 + 0.4 * rise)))
    said = reading_for(ctx, lines, index)
    if said and row + tall + 1 < h - 1:
        reading_row(ctx, codes, cidx, row + tall + 1, said, 0.5 * gain)
    if ctx.backdrop == "spectrum":
        _backdrop(ctx, codes, cidx)
        codes[row:row + tall, :] = SPACE
    ctx.overlay.append((row, 2, max(4, w - 4), text, lo, hi, sung, "centre", tall))
    if playing is False and h >= 8:
        tag = "II paused"
        _put(codes, cidx, h - 1, max(0, (w - len(tag)) // 2), tag,
             ctx.ramp(np.full(len(tag), 0.5, dtype=np.float32)))
    return codes, cidx


@mode("Lyric Line", group="lyric", after="Lyrics",
      blurb="only the line being sung, as big as fits, swept as it is sung")
def lyric_line(ctx: Ctx):
    """One lyric line at a time: block letters if they fit, ordinary type if not."""
    return draw_line(ctx)


def _staged(ctx: Ctx, boost: float):
    """The line goes out as real text (``ctx.stage``): the grid keeps only the backdrop. The
    desktop's real text is one picture over the whole mode: the bars go in it too
    (render/stage.py _backdrop). On Android the grid below keeps them."""
    stage_sheet(ctx, "line", boost)
    ctx.stage["backdrop"] = ctx.backdrop
    ctx.stage["bands"] = tuple(float(v) for v in np.asarray(ctx.bands, dtype=np.float64)) if ctx.bands is not None else ()
    ctx.stage["pulse"] = float(ctx.pulse)
    codes, cidx = empty(ctx.w, ctx.h)
    if ctx.backdrop == "spectrum":
        _backdrop(ctx, codes, cidx)
    return codes, cidx


def draw_line(ctx: Ctx, boost: float = 0.0):
    """Lyric Line's picture; ``boost`` lifts the words for a moment (Lyric Gonio's kick)."""
    w, h = ctx.w, ctx.h
    if w < _MIN_W or h < _MIN_H:
        return empty(w, h)

    apart = getattr(ctx, "stage", None) is not None and getattr(ctx, "stage_apart", False)
    if getattr(ctx, "stage", None) is not None and not apart:
        return _staged(ctx, boost)

    view = ctx.lyric
    state = str(getattr(view, "state", "off"))
    track = getattr(view, "track", None)
    if state != "ready":
        return _say(ctx, _MESSAGES.get(state, _MESSAGES["off"]), track)

    lines = tuple(getattr(view, "lines", ()) or ())
    if not lines:
        return _say(ctx, _MESSAGES["none"], track)
    refusal = None if _native(ctx) else _undrawable(ctx.scratch("now_line_script", dict), lines)
    if refusal:
        return _say(ctx, refusal, track)
    index = int(getattr(view, "index", -1))
    progress = _finite(getattr(view, "progress", 0.0))
    synced = bool(getattr(view, "synced", False))
    playing = getattr(view, "playing", None)

    st = ctx.scratch("now_line", dict)
    if st.get("index") != index:
        st["age"] = _SETTLED_S if "index" not in st else 0.0
        st["index"] = index
    st["age"] = float(st.get("age", 0.0)) + max(0.0, float(ctx.dt))
    age = _SETTLED_S if getattr(ctx, "bare", False) else st["age"]

    gain = (_gain(ctx) + boost) * (0.55 if playing is False else 1.0)
    codes, cidx = empty(w, h)
    raw = str(lines[index]) if 0 <= index < len(lines) else ""
    if raw and _native(ctx) and LT.has_native(raw):
        if apart:
            return _staged(ctx, boost)
        return _native_line(ctx, codes, cidx, lines, index, raw, progress, synced, age, gain, playing)
    text = safe_text(lines[index], _latin(ctx)) if 0 <= index < len(lines) else ""

    if not text:
        fill = progress if index >= 0 else 0.0
        if index < 0:
            times = tuple(getattr(view, "times", ()) or ())
            lead = times[0] if times else 0.0
            pos = _finite(getattr(view, "position", 0.0))
            fill = pos / lead if lead > 0 else 1.0
        _dots(ctx, codes, cidx, h // 2, fill, gain)
    else:
        font = str(getattr(ctx, "lyric_line_font", "pixel"))
        art = _art_fit(font, text, w, h) if fonts.known(font) else None
        if fonts.known(font) and st["age"] >= _WARM_AFTER_S:
            warm_next(st, ctx, font, w, h, _latin(ctx))
        if art:
            _art(ctx, codes, cidx, art, progress, synced, age, gain)
        else:
            big = bigify(text) if font != "plain" else None
            fit = _fit(big, w, h) if big else None
            if fit:
                _big(ctx, codes, cidx, fit[0], fit[1], progress, synced, age, gain)
            elif big is None and font != "plain" and getattr(ctx, "overlay", None) is not None:
                # No font here has these letters (kana, hanzi, hangul...): the renderer prints the
                # line as text at double size, not small plain type in the middle of the screen.
                if apart:
                    return _staged(ctx, boost)
                return _native_line(ctx, codes, cidx, lines, index, text, progress, synced, age, gain, playing)
            else:
                _plain(ctx, codes, cidx, text, progress, synced, age, gain)

    # The reading, two rows under whatever the line was drawn in.
    said = reading_for(ctx, lines, index) if text else ""
    if said:
        used = np.flatnonzero((codes != SPACE).any(axis=1))
        if used.size and used[-1] + 2 < h - 1:
            reading_row(ctx, codes, cidx, int(used[-1]) + 2, said, 0.5 * gain)
    if ctx.backdrop == "spectrum":
        _backdrop(ctx, codes, cidx)
    if playing is False and h >= 8:
        tag = "II paused"
        _put(codes, cidx, h - 1, max(0, (w - len(tag)) // 2), tag,
             ctx.ramp(np.full(len(tag), 0.5, dtype=np.float32)))
    return codes, cidx

