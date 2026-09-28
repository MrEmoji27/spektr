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


def _stepped(ctx: Ctx, view) -> tuple[str, str, str]:
    """Three plain lines out of untimed ones: one a bar, one a four seconds."""
    words = [safe_text(s).strip() for s in (getattr(view, "lines", ()) or ())]
    words = [s for s in words if s]
    if not words:
        return "", "", ""
    every = (_UNSYNCED_BEATS * 60.0 / ctx.tempo_bpm
             if ctx.tempo_bpm > 0.0 else _UNSYNCED_S)
    index = int(float(getattr(view, "position", 0.0)) / max(every, 0.5)) % len(words)
    return (
        words[index - 1] if index > 0 else "",
        words[index],
        words[index + 1] if index + 1 < len(words) else "",
    )


@mode("Lyrics", group="scenes", after="Boot",
      blurb="the words of the song as they are sung, looked up by title and artist")
def lyrics(ctx: Ctx):
    """The line being sung, centred and swept, with the ones around it."""
    w, h = ctx.w, ctx.h
    if w < _MIN_W or h < _MIN_H:
        return empty(w, h)

    view = ctx.lyric
    state = str(getattr(view, "state", "off"))
    track = getattr(view, "track", None)
    synced = bool(getattr(view, "synced", False))
    if state != "ready":
        return _say(ctx, _MESSAGES.get(state, _MESSAGES["off"]), track)

    if synced:
        prev = safe_text(getattr(view, "prev", "")).strip()
        current = safe_text(getattr(view, "current", "")).strip()
        following = safe_text(getattr(view, "next", "")).strip()
        progress = float(getattr(view, "progress", 0.0))
        note = False
    else:
        prev, current, following = _stepped(ctx, view)
        progress = 0.0
        note = True
    if not current:
        return _say(ctx, _MESSAGES["none"], track)

    rows = wrap(current, w - 2)
    if not rows:
        return _say(ctx, _MESSAGES["none"], track)

    codes, cidx = empty(w, h)
    gain = _gain(ctx)
    above, top, below = _place(h, len(rows), note)
    if prev:
        _stamp(codes, cidx, above, prev, ctx.ramp(_fade(prev, 0.12, 0.40)))
    for i, row in enumerate(rows):
        lit = _fade(row, 0.40, 1.0, gain) if note else _sweep(row, progress, gain)
        _stamp(codes, cidx, top + i, row, ctx.ramp(lit))
    if following and below is not None:
        _stamp(codes, cidx, below, following, ctx.ramp(_fade(following, 0.12, 0.40)))
    if note:
        _stamp(codes, cidx, h - 1, _UNSYNCED, ctx.ramp(_fade(_UNSYNCED, 0.16, 0.50)))
    _label(ctx, codes, cidx, track)
    return codes, cidx
