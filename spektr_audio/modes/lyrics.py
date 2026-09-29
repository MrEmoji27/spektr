"""Lyrics: the words of the song, swept as they are sung."""

from __future__ import annotations

import unicodedata

import numpy as np

from . import Ctx, empty, mode

#: Below this there is nowhere to put a sentence, so it draws nothing.
_MIN_W, _MIN_H = 20, 6

#: The current line wraps to at most this many rows.
_ROWS = 3

#: Blank rows between the previous, current and next lines.
_GAP = 2

#: The song name is only worth a row when there is this much height.
_TRACK_ROW = 8

_UNSYNCED = "unsynced"

#: One line every four beats, or every four seconds with no tempo.
_UNSYNCED_BEATS = 4.0
_UNSYNCED_S = 4.0

_MESSAGES = {
    "off": (
        "Lyrics lookup is off. Turn it on in settings (it sends the song title "
        "and artist to lrclib.net)."
    ),
    "waiting": (
        "Waiting for the song title. Lyrics need now-playing, which works on "
        "Windows and Linux."
    ),
    "searching": "Looking for the lyrics...",
    "none": "No lyrics found for this song.",
}


def safe_text(text: str) -> str:
    """Characters a terminal can hold in one cell each.

    A fullwidth or wide character takes two columns, which would slide every
    row after it out of place, so it becomes ``?``. So does anything the
    terminal cannot print.
    """
    out = []
    for ch in text or "":
        if unicodedata.east_asian_width(ch) in "WF":
            out.append("?")
        elif ch.isprintable():
            out.append(ch)
        else:
            out.append(" ")
    return "".join(out)


def wrap(text: str, width: int, rows: int = _ROWS) -> list[str]:
    """Word wrap to ``width`` columns, at most ``rows`` rows of it."""
    width = max(4, int(width))
    out: list[str] = []
    row = ""
    for word in (text or "").split():
        while len(word) > width:
            if row:
                out.append(row)
                row = ""
            out.append(word[:width])
            word = word[width:]
        if not row:
            row = word
        elif len(row) + 1 + len(word) <= width:
            row = f"{row} {word}"
        else:
            out.append(row)
            row = word
    if row and len(out) < rows:
        out.append(row)
    return out[:rows]


def _pool(n: int) -> np.ndarray:
    """A soft bell over ``n`` characters, so the light sits in the middle."""
    if n <= 0:
        return np.zeros(0, dtype=np.float64)
    k = (np.arange(n, dtype=np.float64) + 0.5) / n
    return np.sin(np.pi * k) ** 1.4


def _fade(text: str, floor: float, top: float, gain: float = 1.0) -> np.ndarray:
    """Ramp position per character: ``floor`` at the edges, ``top`` in the middle."""
    return np.clip((floor + (top - floor) * _pool(len(text))) * gain, 0.0, 1.0)


def _sweep(text: str, progress: float, gain: float) -> np.ndarray:
    """Ramp position per character: the words sung so far lit, the rest behind."""
    n = len(text)
    at = min(1.0, max(0.0, float(progress))) * n
    sung = np.clip(at - np.arange(n, dtype=np.float64), 0.0, 1.0)
    return np.clip((0.40 + 0.60 * sung) * _pool(n) * gain, 0.0, 1.0)


def _gain(ctx: Ctx) -> float:
    """How lit the words are: the beat swell first, then the level of the music."""
    return 1.0 + 0.25 * ctx.pulse + 0.18 * float(ctx.energy)


def _place(h: int, rows: int, note: bool) -> tuple[int, int, int | None]:
    """Rows for the previous line, the current block and the next one."""
    bottom = h - 1 - (1 if note else 0)
    gap = _GAP if rows + 2 * _GAP <= bottom + 1 else 1
    top = max(0, (bottom + 1 - (rows + 2 * gap) + 1) // 2)
    below = top + 2 * gap + rows - 1
    return top, top + gap, below if below <= bottom else None


def _stamp(codes, cidx, row: int, text: str, colours: np.ndarray) -> None:
    """One centred row of text, one ramp index per character."""
    if row < 0 or row >= codes.shape[0] or not text:
        return
    w = codes.shape[1]
    text = text[:w]
    start = max(0, (w - len(text)) // 2)
    xs = np.arange(start, start + len(text))
    codes[row, xs] = np.array([ord(c) for c in text], dtype=np.int32)
    cidx[row, xs] = np.asarray(colours, dtype=np.int32)[:len(text)]


def _label(ctx: Ctx, codes, cidx, track) -> None:
    """The song, dim, on the top row when there is room for it."""
    if ctx.h < _TRACK_ROW or not track:
        return
    text = safe_text(str(track))[: ctx.w - 2]
    _stamp(codes, cidx, 0, text, ctx.ramp(_fade(text, 0.16, 0.45)))


def _say(ctx: Ctx, text: str, track=None) -> tuple:
    """A short sentence in plain words, centred, answering the beat."""
    codes, cidx = empty(ctx.w, ctx.h)
    rows = wrap(safe_text(text), ctx.w - 2)
    top = max(0, (ctx.h - len(rows)) // 2)
    for i, row in enumerate(rows):
        _stamp(codes, cidx, top + i, row, ctx.ramp(_fade(row, 0.28, 1.0, _gain(ctx))))
    _label(ctx, codes, cidx, track)
    return codes, cidx


#: The lyric column: as wide as the screen allows, up to this many columns.
_COL_MAX = 72

#: How long the display takes to catch up with a new line, in seconds.
_SCROLL_TAU = 0.16

#: A jump of more than this many lines (a seek) snaps instead of scrolling.
_SNAP = 6.0

#: The current line sits this far down the screen, as a share of the height.
_ANCHOR = 0.40

_DOT = "●"


def _fmt(seconds: float) -> str:
    """``m:ss`` for a time in seconds."""
    s = max(0, int(seconds))
    return f"{s // 60}:{s % 60:02d}"


def _put(codes, cidx, row: int, col: int, text: str, colours) -> None:
    """Text from ``col`` on one row, one ramp index per character, clipped."""
    if row < 0 or row >= codes.shape[0] or not text:
        return
    room = codes.shape[1] - col
    text = text[: max(0, room)]
    if not text:
        return
    xs = np.arange(col, col + len(text))
    codes[row, xs] = np.array([ord(c) for c in text], dtype=np.int32)
    cidx[row, xs] = np.asarray(colours, dtype=np.int32)[: len(text)]


def _wrapped(st: dict, lines, width: int) -> list[list[str]]:
    """Every line wrapped to the column, remembered while the words and width hold."""
    key = (id(lines), len(lines), width)
    if st.get("key") != key:
        st["key"] = key
        st["rows"] = [wrap(safe_text(t).strip(), width) for t in lines]
    return st["rows"]


def _offsets(rows: list[list[str]]) -> np.ndarray:
    """Top row of each line if the list started at row 0: a line, then one blank row."""
    heights = np.array([max(1, len(r)) + 1 for r in rows], dtype=np.float64)
    return np.concatenate([[0.0], np.cumsum(heights)])


def _lit(distance: float, past: bool) -> float:
    """How bright a line is by how far it is from the one being sung."""
    return max(0.20, 1.0 - 0.6 * distance) * (0.85 if past else 1.0)


@mode("Lyrics", group="scenes", after="Boot",
      blurb="the words of the song scrolling as they are sung, looked up by title and artist")
def lyrics(ctx: Ctx):
    """A scrolling lyric list: the line being sung bright and swept, the rest fading away."""
    w, h = ctx.w, ctx.h
    if w < _MIN_W or h < _MIN_H:
        return empty(w, h)

    view = ctx.lyric
    state = str(getattr(view, "state", "off"))
    track = getattr(view, "track", None)
    if state != "ready":
        return _say(ctx, _MESSAGES.get(state, _MESSAGES["off"]), track)

    lines = tuple(getattr(view, "lines", ()) or ())
    if not lines:
        return _say(ctx, _MESSAGES["none"], track)
    times = tuple(getattr(view, "times", ()) or ())
    index = int(getattr(view, "index", -1))
    progress = float(getattr(view, "progress", 0.0))
    position = float(getattr(view, "position", 0.0))
    synced = bool(getattr(view, "synced", False))
    exact = bool(getattr(view, "exact", False))
    playing = getattr(view, "playing", None)
    duration = getattr(view, "duration", None)

    col_w = min(w - 6, _COL_MAX)
    left = (w - col_w) // 2
    st = ctx.scratch("lyrics_scroll", dict)
    rows = _wrapped(st, lines, col_w)
    off = _offsets(rows)

    target = float(max(index, 0))
    if index < 0:
        target = -0.5
    disp = st.get("disp")
    if disp is None or abs(disp - target) > _SNAP:
        disp = target
    else:
        disp += (target - disp) * (1.0 - float(np.exp(-max(ctx.dt, 0.0) / _SCROLL_TAU)))
    st["disp"] = disp

    k = int(np.floor(max(disp, 0.0)))
    k = min(k, len(rows) - 1)
    span = off[k + 1] - off[k]
    at = off[k] + (disp - k) * span if disp >= 0 else disp * span
    anchor = int(h * _ANCHOR)
    gain = _gain(ctx)

    codes, cidx = empty(w, h)
    first = 1 if h >= _TRACK_ROW else 0
    last = h - 3 if h >= _TRACK_ROW else h - 1
    for i, block in enumerate(rows):
        y = int(round(anchor + off[i] - at))
        height = max(1, len(block))
        if y + height <= first or y > last:
            continue
        d = abs(i - disp)
        edge = 1.0 - 0.35 * max(0, (first + 2 - y), (y + height - 1 - (last - 2)))
        current = i == index
        if not block:
            if current:
                fill = np.clip(progress, 0.0, 1.0)
                for j in range(3):
                    lit = 0.30 + 0.70 * float(fill * 3.0 > j + 0.5)
                    _put(codes, cidx, y, left + 2 * j, _DOT, ctx.ramp(np.array([min(1.0, lit * gain)])))
            continue
        past = i < disp
        base = _lit(d, past) * max(0.2, edge)
        for r, text in enumerate(block):
            row = y + r
            if row < first or row > last:
                continue
            if current and synced:
                done = sum(len(t) for t in block[:r])
                n = len(text)
                sung = np.clip(progress * sum(len(t) for t in block) - done - np.arange(n), 0.0, 1.0)
                colours = np.clip((0.40 + 0.60 * sung) * gain, 0.0, 1.0)
            elif current:
                colours = np.full(len(text), min(1.0, gain))
            else:
                colours = np.full(len(text), min(1.0, base * 0.55))
            _put(codes, cidx, row, left, text, ctx.ramp(np.asarray(colours, dtype=np.float32)))

    if index < 0 and times:
        lead = times[0]
        fill = np.clip(position / lead, 0.0, 1.0) if lead > 0 else 1.0
        for j in range(3):
            lit = 0.30 + 0.70 * float(fill * 3.0 > j + 0.5)
            _put(codes, cidx, max(first, anchor - 2), left + 2 * j, _DOT,
                 ctx.ramp(np.array([min(1.0, lit * gain)])))

    if h >= _TRACK_ROW and track:
        head = safe_text(str(track))[: col_w - 12]
        _put(codes, cidx, 0, left, head, ctx.ramp(_fade(head, 0.20, 0.42)))
        if playing is False:
            tag = "II paused"
            _put(codes, cidx, 0, left + col_w - len(tag), tag, ctx.ramp(np.full(len(tag), 0.55, dtype=np.float32)))
    if h >= _TRACK_ROW:
        note = ""
        if not synced:
            note = "plain lyrics, scrolled by the song's length" if duration else "plain lyrics, stepping"
        elif not exact:
            note = "timing estimated: [ and ] to adjust"
        if note:
            _put(codes, cidx, h - 2, left, note, ctx.ramp(_fade(note, 0.16, 0.30)))
        if duration and exact:
            done = int(round(col_w * min(1.0, max(0.0, position / duration))))
            colours = np.where(np.arange(col_w) < done, 0.55, 0.18).astype(np.float32)
            _put(codes, cidx, h - 1, left, "▬" * col_w, ctx.ramp(colours))
            stamp = f"{_fmt(position)} / {_fmt(duration)}"
            _put(codes, cidx, h - 2, left + col_w - len(stamp), stamp,
                 ctx.ramp(np.full(len(stamp), 0.5, dtype=np.float32)))
    return codes, cidx
