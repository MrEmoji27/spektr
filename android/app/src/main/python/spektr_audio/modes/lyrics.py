"""Lyrics: the words of the song, swept as they are sung."""

from __future__ import annotations

import math

import numpy as np

from .. import kanji, romanise
from .. import lyrictext as LT
from ..lyrics import scroll_index
from ..render import SPACE as SPACE_CODE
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
        "and artist to lrclib.net, and to Kugou and Kuwo when lrclib has no timed words)."
    ),
    "waiting": (
        "Waiting for the song title. The player has to say what it is playing; "
        "on a Mac spektr cannot ask it yet."
    ),
    "searching": "Looking for the lyrics...",
    # Android, capture off: the player's song is known, but spektr is not listening to it.
    "idle": "Start capture and the words follow the song.",
    "none": "No lyrics found for this song.",
    "offline": "Could not reach the lyrics site. Trying again soon. spektr --doctor says why.",
}


def safe_text(text: str, latin: bool = False) -> str:
    """The text as the grid can draw it: composed, cleaned, wide characters kept (see ``lyrictext``).

    ``latin`` writes the scripts spektr can romanise in Latin letters (the Indian ones always are).
    """
    return LT.normalise(text, latin)


def _latin(ctx: Ctx) -> bool:
    """Whether the setting asks for Latin letters."""
    return getattr(ctx, "lyric_script", "original") == "english"


def wrap(text: str, width: int, rows: int = _ROWS) -> list[str]:
    """Word wrap to ``width`` cells, at most ``rows`` rows of it."""
    return LT.wrap(text, width, rows)


def _pool(n: int) -> np.ndarray:
    """A soft bell over ``n`` characters, so the light sits in the middle."""
    if n <= 0:
        return np.zeros(0, dtype=np.float64)
    k = (np.arange(n, dtype=np.float64) + 0.5) / n
    return np.sin(np.pi * k) ** 1.4


def _fade(text: str, floor: float, top: float, gain: float = 1.0) -> np.ndarray:
    """Ramp position per character: ``floor`` at the edges, ``top`` in the middle."""
    return np.clip((floor + (top - floor) * _pool(LT.width(text))) * gain, 0.0, 1.0)


def _sweep(text: str, progress: float, gain: float) -> np.ndarray:
    """Ramp position per character: the words sung so far lit, the rest behind."""
    n = LT.width(text)
    at = min(1.0, max(0.0, float(progress))) * n
    sung = np.clip(at - np.arange(n, dtype=np.float64), 0.0, 1.0)
    return np.clip((0.40 + 0.60 * sung) * _pool(n) * gain, 0.0, 1.0)


def _gain(ctx: Ctx) -> float:
    """How lit the words are: the beat swell first, then the level of the music."""
    return 1.0 + 0.25 * ctx.pulse + 0.18 * float(ctx.energy)


#: A break's dot that has not filled yet. Held still: the words swell with the beat (``_gain``), but on
#: a dot this small and dim the same swell is a blink.
DOT_WAIT = 0.36


def dot_light(fill: float, j: int) -> float:
    """How lit dot ``j`` of a break's three is, ``fill`` (0..1) of the way through the wait."""
    return 1.0 if fill * 3.0 > j + 0.5 else DOT_WAIT


def _place(h: int, rows: int, note: bool) -> tuple[int, int, int | None]:
    """Rows for the previous line, the current block and the next one."""
    bottom = h - 1 - (1 if note else 0)
    gap = _GAP if rows + 2 * _GAP <= bottom + 1 else 1
    top = max(0, (bottom + 1 - (rows + 2 * gap) + 1) // 2)
    below = top + 2 * gap + rows - 1
    return top, top + gap, below if below <= bottom else None


def _stamp(codes, cidx, row: int, text: str, colours: np.ndarray) -> None:
    """One centred row of text, one ramp index per cell."""
    LT.centre(codes, cidx, row, text, colours)


def _label(ctx: Ctx, codes, cidx, track) -> None:
    """The song, dim, on the top row when there is room for it."""
    if ctx.h < _TRACK_ROW or not track:
        return
    text = LT.clip(safe_text(str(track), _latin(ctx)), ctx.w - 2)
    _stamp(codes, cidx, 0, text, ctx.ramp(_fade(text, 0.16, 0.45)))


def _say(ctx: Ctx, text: str, track=None) -> tuple:
    """A short sentence in plain words, centred, answering the beat."""
    codes, cidx = empty(ctx.w, ctx.h)
    rows = wrap(safe_text(text, _latin(ctx)), ctx.w - 2)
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


def _finite(value, default: float = 0.0) -> float:
    """``value`` as a float, or ``default`` when it is missing, not a number, or infinite.

    A player can report a position of NaN. Every lyric mode reads its times through this, so a
    bad number from outside never reaches an ``int()`` or the colour ramp."""
    try:
        x = float(value)
    except (TypeError, ValueError):
        return default
    return x if math.isfinite(x) else default


def _fmt(seconds: float) -> str:
    """``m:ss`` for a time in seconds."""
    s = max(0, int(_finite(seconds)))
    return f"{s // 60}:{s % 60:02d}"


def _put(codes, cidx, row: int, col: int, text: str, colours) -> None:
    """Text from ``col`` on one row, one ramp index per cell, clipped."""
    LT.put(codes, cidx, row, col, text, colours)


def _words_key(lines):
    """A key for a song's words that holds while the words do, whatever tuple carries them.

    A tuple of strings hashes fast: each string keeps its own hash. Keyed on ``id`` alone, a cache
    missed every frame the app handed over a new tuple of the same words."""
    try:
        return (len(lines), hash(lines))
    except TypeError:
        return (len(lines), hash(tuple(lines)))


def _undrawable(st: dict, lines) -> str | None:
    """The message for a song in a script spektr cannot draw, worked out once per song."""
    key = _words_key(lines)
    if st.get("undrawable_key") != key:
        st["undrawable_key"] = key
        st["undrawable"] = LT.undrawable(lines)
    return st["undrawable"]


def _wrapped(st: dict, lines, width: int, latin: bool = False, native: bool = False) -> list[list[str]]:
    """Every line wrapped to the column, remembered while the words, width and script hold.

    ``native``: a line in a script the grid cannot draw stays in its own letters, wrapped by the renderer's
    estimated width (``LT.native_wrap``), and ``st["native"]`` marks it for the overlay."""
    key = (_words_key(lines), width, latin, native)
    if st.get("key") != key:
        st["key"] = key
        rows, marks = [], []
        for t in lines:
            mine = native and LT.has_native(t)
            rows.append(LT.native_wrap(LT.native_text(t), width) if mine else wrap(safe_text(t, latin), width))
            marks.append(mine)
        st["rows"], st["native"] = rows, marks
    return st["rows"]


def _align(ctx: Ctx) -> str:
    """Where the lines sit in the column: "left" (as always), "centre" or "right"."""
    a = getattr(ctx, "lyric_align", "left")
    return a if a in ("left", "centre", "right") else "left"


def _x(align: str, left: int, col_w: int, cells: int) -> int:
    """The first column of a row ``cells`` wide, placed in the column by ``align``."""
    cells = min(cells, col_w)
    if align == "centre":
        return left + (col_w - cells) // 2
    if align == "right":
        return left + col_w - cells
    return left


def _native(ctx: Ctx) -> bool:
    """Whether this frame hands lines in scripts the grid cannot draw to the renderer as text
    (Android, the setting)."""
    return getattr(ctx, "lyric_script", "original") == "native" and getattr(ctx, "overlay", None) is not None


def _one(ctx: Ctx, level: float) -> int:
    """The ramp index of one brightness."""
    return int(ctx.ramp(np.array([min(1.0, max(0.0, level))], dtype=np.float32))[0])


def _overlay(ctx: Ctx, row: int, col: int, cells: int, text: str, lo: float, hi: float,
             sung: int = 0, align: str = "left") -> None:
    """One line of text for the renderer to shape and draw over the empty cells: ``sung`` clusters
    from the start in the ``hi`` colour, the rest in ``lo``; placed in its ``cells`` by ``align``
    (the renderer knows the real width, the engine only an estimate)."""
    ctx.overlay.append((row, col, cells, text, _one(ctx, lo), _one(ctx, hi), sung, align))


#: The brightness steps the sheet carries as ramp indices, 0 to 1: the app looks a level up here.
STAGE_LEVELS = 21


def stage_sheet(ctx: Ctx, kind: str, boost: float = 0.0) -> None:
    """Fill ``ctx.stage`` for the app to draw the words as real text (Android): ``kind`` "list"
    (Lyrics) or "line" (Lyric Line). Everything the grid would show of the words, nothing drawn.

    Lines are in the script the setting asks for: own letters in native, else what the grid would
    draw (Indian scripts in Latin letters). The app animates the scroll and the sweep itself."""
    view = ctx.lyric
    state = str(getattr(view, "state", "off"))
    native = getattr(ctx, "lyric_script", "original") == "native"
    latin = _latin(ctx)
    lines = tuple(getattr(view, "lines", ()) or ())
    st = ctx.scratch("lyrics_stage", dict)
    key = (_words_key(lines), native, latin)
    if st.get("key") != key:
        st["key"] = key
        st["lines"] = tuple(LT.native_text(t) if native else safe_text(t, latin) for t in lines)
        st["id"] = f"{abs(hash(key)):x}"
        st["repeats"] = _repeats(st["lines"])
        ja = LT.language(st["lines"]) == "ja"
        st["roman"] = tuple(_reading(t, ja) for t in st["lines"])
    message = ""
    if state != "ready":
        message = _MESSAGES.get(state, _MESSAGES["off"])
    elif not lines:
        message = _MESSAGES["none"]
    elif not native:
        message = _undrawable(st, lines) or ""
    track = getattr(view, "track", None) or ""
    times = tuple(getattr(view, "times", ()) or ())
    playing = getattr(view, "playing", None)
    levels = ctx.ramp(np.linspace(0.0, 1.0, STAGE_LEVELS, dtype=np.float32))
    ctx.stage.update(
        kind=kind, id=st["id"], lines=st["lines"], message=message,
        track=LT.native_text(str(track)) if native else safe_text(str(track), latin),
        index=int(getattr(view, "index", -1)), progress=_finite(getattr(view, "progress", 0.0)),
        synced=bool(getattr(view, "synced", False)), exact=bool(getattr(view, "exact", False)),
        playing=-1 if playing is None else int(bool(playing)),
        position=_finite(getattr(view, "position", 0.0)),
        duration=_finite(getattr(view, "duration", 0.0) or 0.0),
        lead=_finite(times[0]) if times else 0.0, scroll=_going(view, times),
        align=_align(ctx) if kind == "list" else "centre", gain=float(_gain(ctx) + boost),
        levels=tuple(int(x) for x in levels),
        kick=_stage_kick(ctx, st), repeats=st["repeats"], roman=st["roman"],
    )


def _going(view, times) -> int:
    """The line the app's list scrolls to (``scroll_index``)."""
    index = int(getattr(view, "index", -1))
    if not getattr(view, "synced", False):
        return index
    return scroll_index(times, index, _finite(getattr(view, "position", 0.0)))


def _repeats(lines) -> tuple:
    """For each line, how many times the same words were sung before it (0 the first time): the
    app lights a chorus brighter each time it comes back."""
    seen: dict = {}
    out = []
    for t in lines:
        k = " ".join("".join(ch for ch in t.lower() if ch.isalnum() or ch.isspace()).split())
        out.append(seen.get(k, 0) if k else 0)
        if k:
            seen[k] = seen.get(k, 0) + 1
    return tuple(out)


def _reading(text: str, ja: bool = False) -> str:
    """The line in Latin letters, for the app's optional second line under a native one: kana and
    kanji, Hangul, Cyrillic, Greek and the Indian scripts romanised. "" when the line is Latin
    already, or when it stays mostly in its own letters (Chinese has no reading here). ``ja``: the
    song is Japanese, so a line of kanji alone is read as Japanese too."""
    if not LT.has_native(text) and LT.own_script_share([text]) == 0.0:
        return ""
    if ja and kanji.has_kanji(text) and not romanise.has_kana(text):
        text = kanji.to_kana(text) or text
    out = LT.normalise(text, True)
    if not out.strip() or out == text or LT.own_script_share([out]) > 0.3 or "?" in out:
        return ""
    return out


def _stage_kick(ctx: Ctx, st: dict) -> float:
    """A kick's light for the words to nod to, 0..1, easing off over a fifth of a second: the
    hit detector's low band when there is one, else the onsets."""
    dt = max(0.0, float(ctx.dt))
    k = st.get("kick", 0.0) * float(np.exp(-dt / 0.2))
    if getattr(ctx, "hits", None) is not None:
        k = max(k, float(ctx.hit_env()[0]))
    elif ctx.onsets:
        k = max(k, float(ctx.onset_strength) or 0.8)
    st["kick"] = min(1.0, k)
    return st["kick"]


def _offsets(rows: list[list[str]], reads: list[list[str]] | None = None) -> np.ndarray:
    """Top row of each line if the list started at row 0: a line, its reading if it has one, then one blank row."""
    heights = np.array([max(1, len(r)) + (len(reads[i]) if reads else 0) + 1 for i, r in enumerate(rows)],
                       dtype=np.float64)
    return np.concatenate([[0.0], np.cumsum(heights)])


#: The words not sung yet, and the ones sung: the sung ones a step under full light, so the word
#: the sweep is on (the pop) and a chorus come back have somewhere to go.
_UNSUNG, _SUNG = 0.40, 0.82
#: Each time the same words come back they are lit this much brighter, up to three times.
_CHORUS = 0.06
#: The word the sweep reaches burns at full light and cools in this long (the app's 0.32 s pop).
_POP_S = 0.32
#: How far ahead of the sweep the popped word is lit.
_POP_AHEAD = 0.35


def _song_notes(st: dict, lines, width: int, reading: bool) -> tuple:
    """Per line, worked out once per song: how often its words came before, and its reading wrapped to the column."""
    key = (_words_key(lines), width, reading)
    if st.get("notes_key") != key:
        st["notes_key"] = key
        st["reps"] = _repeats(lines)
        reads = None
        if reading:
            ja = LT.language(lines) == "ja"
            reads = [wrap(safe_text(said), width) if (said := _reading(t, ja)) else [] for t in lines]
        st["reads"] = reads
    return st["reps"], st["reads"]


def _word_cells(text: str) -> list[tuple[int, int]]:
    """Each word's first cell and the cell after its last. A row with no spaces: a character at a time."""
    spans, at, start = [], 0, None
    spaced = any(ch.isspace() for ch in text.strip())
    for ch in text:
        n = LT.width(ch)
        if ch.isspace():
            if start is not None:
                spans.append((start, at))
                start = None
        elif not spaced:
            if n:
                spans.append((at, at + n))
        elif start is None:
            start = at
        at += n
    if start is not None:
        spans.append((start, at))
    return spans


def _pop(st: dict, line: int, row: int, text: str, head: float, t: float, whole: bool) -> list:
    """The words of this row that are popping, as (first cell, cell after, strength 1..0).

    A word pops once, the moment the sweep's head reaches it, and cools over ``_POP_S``.
    ``whole``: the line lit all at once (the "line" sweep), so every word pops together, once."""
    pops = st.setdefault("pops", {})
    if st.get("pop_line") != line:
        st["pop_line"] = line
        pops.clear()
    for c0, c1 in _word_cells(text):
        if (c0 < head <= c1 or whole) and (row, c0) not in pops:
            pops[(row, c0)] = (c1, t)
    out = []
    for (r, c0), (c1, seen) in pops.items():
        k = 1.0 - (t - seen) / _POP_S
        if r == row and k > 0.0:
            out.append((c0, c1, min(1.0, k)))
    return out


def _lit(distance: float, past: bool) -> float:
    """How bright a line is by how far it is from the one being sung."""
    return max(0.20, 1.0 - 0.6 * distance) * (0.85 if past else 1.0)


#: The same two levels as shares of the sweep (0 unsung, 1 sung), for the modes that light by
#: a share and not by a level: where a sung letter rests, and how far ahead a popped word is lit.
_SUNG_SHARE = (_SUNG - _UNSUNG) / (1.0 - _UNSUNG)
_AHEAD_SHARE = _POP_AHEAD / (1.0 - _UNSUNG)


def pop_sweep(ctx: Ctx, row: int, chars, sung: np.ndarray, synced: bool = True) -> np.ndarray:
    """The sweep with the word pop on it, for every lyric mode but Lyrics (which works in cells).

    ``sung``: per letter of this row, how much of it is sung, 0 to 1. ``chars``: the row's letters,
    one per entry of ``sung``. Back comes the same shape, to light by. With the pop off, or no
    timing, it is ``sung`` untouched. With it on, a sung letter rests at ``_SUNG_SHARE``; the word
    the sweep has just reached is at 1, lit a little ahead, and cools over ``_POP_S``."""
    if not synced or getattr(ctx, "lyric_pop", "off") not in ("glow", "jump") or chars is None or len(chars) != len(sung):
        return sung
    st = ctx.scratch("lyric_pop", dict)
    line, t = int(getattr(ctx.lyric, "index", -1)), float(ctx.t)
    pops = st.setdefault("pops", {})
    if st.get("line") != line:
        st["line"], st["fresh"] = line, t
        pops.clear()
    n = len(sung)
    head = float(np.sum(sung))
    whole = head >= n and st.get("fresh") == t          # the line lit all at once: every word pops, once
    spaced = any(str(ch).isspace() for ch in chars)
    start = None
    for i in range(n + 1):
        gap = i == n or str(chars[i]).isspace()
        if not spaced and i < n:
            start, gap = i, False
        if start is not None and (gap or not spaced):
            end = i if gap else i + 1
            if (start < head <= end or whole) and (row, start) not in pops:
                pops[(row, start)] = (end, t)
            start = None
        elif start is None and not gap:
            start = i
    out = _SUNG_SHARE * np.asarray(sung, dtype=np.float64)
    for (r, a), (b, seen) in pops.items():
        k = 1.0 - (t - seen) / _POP_S
        if r == row and k > 0.0:
            part = sung[a:b]
            out[a:b] = np.maximum(out[a:b], np.where(part > 0.0, _SUNG_SHARE + (1.0 - _SUNG_SHARE) * k, _AHEAD_SHARE * k))
    return out


def cells_of(row: str) -> str:
    """The row a cell at a time: a wide character twice. For ``pop_sweep`` where the sweep counts cells."""
    return "".join(ch * LT.width(ch) for ch in row)


def reading_for(ctx: Ctx, lines, index: int) -> str:
    """The reading in Latin letters of the line being sung, for the second line under it. "" when
    the setting is off, the line is drawn in Latin letters anyway, or it has no reading."""
    if not getattr(ctx, "lyric_reading", False) or not 0 <= index < len(lines) or _latin(ctx):
        return ""
    st = ctx.scratch("lyric_said", dict)
    key = _words_key(lines)
    if st.get("key") != key:
        st["key"], st["ja"], st["said"] = key, LT.language(lines) == "ja", {}
    if index not in st["said"]:
        said = safe_text(_reading(lines[index], st["ja"]))
        st["said"][index] = "" if said.strip() == safe_text(lines[index]).strip() else said
    return st["said"][index]


def reading_row(ctx: Ctx, codes, cidx, row: int, text: str, level: float, x0: int = 0, room: int | None = None) -> None:
    """The reading on one row, centred in ``room`` cells from ``x0``, the row cleared under it."""
    room = ctx.w - x0 if room is None else room
    if not text or not 0 <= row < ctx.h or room < 8:
        return
    text = LT.clip(text, room - 2)
    n = LT.width(text)
    codes[row, x0:x0 + room] = SPACE_CODE
    _put(codes, cidx, row, x0 + max(0, (room - n) // 2), text,
         ctx.ramp(np.full(n, min(1.0, max(0.0, level)), dtype=np.float32)))


def _native_song(ctx: Ctx) -> bool:
    """Terminal style (``ctx.stage_apart``): the whole list goes to real text when the song has a
    line the grid cannot hold. Windows Terminal crams Tamil and the other Indian scripts once the
    sweep starts colouring and rewriting a line piece by piece (2026-12-08)."""
    view = ctx.lyric
    if not _native(ctx) or str(getattr(view, "state", "off")) != "ready":
        return False
    return any(LT.has_native(str(t)) for t in (getattr(view, "lines", ()) or ()))


@mode("Lyrics", group="lyric", after="Boot",
      blurb="the words of the song scrolling as they are sung, looked up by title and artist")
def lyrics(ctx: Ctx):
    """A scrolling lyric list: the line being sung bright and swept, the rest fading away."""
    w, h = ctx.w, ctx.h
    if w < _MIN_W or h < _MIN_H:
        return empty(w, h)

    if getattr(ctx, "stage", None) is not None:
        if not getattr(ctx, "stage_apart", False) or _native_song(ctx):
            stage_sheet(ctx, "list")
            return empty(w, h)
    view = ctx.lyric
    state = str(getattr(view, "state", "off"))
    track = getattr(view, "track", None)
    if state != "ready":
        return _say(ctx, _MESSAGES.get(state, _MESSAGES["off"]), track)

    lines = tuple(getattr(view, "lines", ()) or ())
    if not lines:
        return _say(ctx, _MESSAGES["none"], track)
    st = ctx.scratch("lyrics_scroll", dict)
    # Native: the renderer draws every script itself, so nothing is refused.
    refusal = None if _native(ctx) else _undrawable(st, lines)
    if refusal:
        return _say(ctx, refusal, track)
    times = tuple(getattr(view, "times", ()) or ())
    index = int(getattr(view, "index", -1))
    progress = _finite(getattr(view, "progress", 0.0))
    position = _finite(getattr(view, "position", 0.0))
    synced = bool(getattr(view, "synced", False))
    exact = bool(getattr(view, "exact", False))
    playing = getattr(view, "playing", None)
    duration = getattr(view, "duration", None)

    col_w = min(w - 6, _COL_MAX)
    left = (w - col_w) // 2
    native = _native(ctx)
    rows = _wrapped(st, lines, col_w, _latin(ctx), native)
    marks = st.get("native") or [False] * len(rows)
    reps, reads = _song_notes(st, lines, col_w, bool(getattr(ctx, "lyric_reading", False)) and not native)
    off = _offsets(rows, reads)
    popping = getattr(ctx, "lyric_pop", "off") in ("glow", "jump")

    going = scroll_index(times, index, position) if synced else index
    target = float(going) if going >= 0 else -0.5
    disp = st.get("disp")
    if disp is None or abs(disp - target) > _SNAP:
        disp = target
    else:
        disp += (target - disp) * (1.0 - float(np.exp(-max(ctx.dt, 0.0) / _SCROLL_TAU)))
        if getattr(ctx, "bare", False):
            disp = target
    st["disp"] = disp

    k = int(np.floor(max(disp, 0.0)))
    k = min(k, len(rows) - 1)
    span = off[k + 1] - off[k]
    at = off[k] + (disp - k) * span if disp >= 0 else disp * span
    anchor = int(h * _ANCHOR)
    gain = _gain(ctx)
    align = _align(ctx)

    codes, cidx = empty(w, h)
    first = 1 if h >= _TRACK_ROW else 0
    last = h - 3 if h >= _TRACK_ROW else h - 1
    for i, block in enumerate(rows):
        y = int(round(anchor + off[i] - at))
        said = reads[i] if reads else []
        height = max(1, len(block)) + len(said)
        if y + height <= first or y > last:
            continue
        d = abs(i - disp)
        edge = 1.0 - 0.35 * max(0, (first + 2 - y), (y + height - 1 - (last - 2)))
        current = i == index
        if not block:
            if current:
                fill = np.clip(progress, 0.0, 1.0)
                x0 = _x(align, left, col_w, 5)
                for j in range(3):
                    _put(codes, cidx, y, x0 + 2 * j, _DOT, ctx.ramp(np.array([dot_light(fill, j)])))
            continue
        past = i < disp
        base = _lit(d, past) * max(0.2, edge)
        if synced and i > index:
            base = min(base, _UNSUNG * gain / 0.55)      # never brighter waiting than when its turn starts
        if marks[i]:
            counts = [len(LT.clusters(t)) for t in block]
            for r, text in enumerate(block):
                row = y + r
                if row < first or row > last:
                    continue
                if current and synced:
                    sung = int(min(counts[r], max(0, LT.native_progress(
                        " ".join(block), progress) - sum(counts[:r]) - r)))
                    _overlay(ctx, row, left, col_w, text, 0.40 * gain, gain, sung, align)
                elif current:
                    _overlay(ctx, row, left, col_w, text, gain, gain, 0, align)
                else:
                    _overlay(ctx, row, left, col_w, text, base * 0.55, base * 0.55, 0, align)
            continue
        for r, text in enumerate(block):
            row = y + r
            if row < first or row > last:
                continue
            if current and synced:
                done = sum(LT.width(t) for t in block[:r])
                n = LT.width(text)
                head = progress * sum(LT.width(t) for t in block) - done
                sung = np.clip(head - np.arange(n), 0.0, 1.0)
                top = min(1.0, _SUNG + _CHORUS * min(3, reps[i]))
                colours = _UNSUNG + (top - _UNSUNG) * sung
                if popping:
                    whole = progress >= 1.0 and st.get("pop_line") != i
                    for c0, c1, k in _pop(st, i, r, text, head, float(ctx.t), whole or st.get("pop_whole") == i):
                        word = slice(c0, min(c1, n))
                        colours[word] = np.maximum(
                            colours[word], np.where(sung[word] > 0.0, top + (1.0 - top) * k, _UNSUNG + _POP_AHEAD * k))
                    if whole:
                        st["pop_whole"] = i
                colours = np.clip(colours * gain, 0.0, 1.0)
            elif current:
                colours = np.full(LT.width(text), min(1.0, gain))
            else:
                colours = np.full(LT.width(text), min(1.0, base * 0.55))
            _put(codes, cidx, row, _x(align, left, col_w, LT.width(text)), text,
                 ctx.ramp(np.asarray(colours, dtype=np.float32)))
        # The reading, under the line: dimmer than its line, never swept.
        for r, text in enumerate(said):
            row = y + len(block) + r
            if first <= row <= last:
                level = min(1.0, (0.50 * gain) if current else base * 0.36)
                _put(codes, cidx, row, _x(align, left, col_w, LT.width(text)), text,
                     ctx.ramp(np.full(LT.width(text), level, dtype=np.float32)))

    if index < 0 and times:
        lead = times[0]
        fill = np.clip(position / lead, 0.0, 1.0) if lead > 0 else 1.0
        x0 = _x(align, left, col_w, 5)
        for j in range(3):
            _put(codes, cidx, max(first, anchor - 2), x0 + 2 * j, _DOT, ctx.ramp(np.array([dot_light(fill, j)])))

    # The song's name follows the lines (left, centre, right); "II paused" takes the far side.
    tag = "II paused"
    if h >= _TRACK_ROW and track and native and LT.has_native(str(track)):
        room = col_w - 12
        x0 = left + 12 if align == "right" else left + 6 if align == "centre" else left
        _overlay(ctx, 0, x0, room, LT.native_text(str(track)), 0.36, 0.36, 0, align)
    elif h >= _TRACK_ROW and track:
        head = LT.clip(safe_text(str(track), _latin(ctx)), col_w - 12)
        _put(codes, cidx, 0, _x(align, left, col_w, LT.width(head)), head, ctx.ramp(_fade(head, 0.20, 0.42)))
    if h >= _TRACK_ROW and track and playing is False:
        tx = left if align == "right" else left + col_w - len(tag)
        _put(codes, cidx, 0, tx, tag, ctx.ramp(np.full(len(tag), 0.55, dtype=np.float32)))
    # No note at the foot ("plain lyrics...", "timing estimated..."): it was noise (2026-11-07). The time and the
    # bar stay.
    if h >= _TRACK_ROW:
        if duration and exact:
            done = int(round(col_w * min(1.0, max(0.0, position / duration))))
            colours = np.where(np.arange(col_w) < done, 0.55, 0.18).astype(np.float32)
            _put(codes, cidx, h - 1, left, "▬" * col_w, ctx.ramp(colours))
            stamp = f"{_fmt(position)} / {_fmt(duration)}"
            _put(codes, cidx, h - 2, left + col_w - len(stamp), stamp,
                 ctx.ramp(np.full(len(stamp), 0.5, dtype=np.float32)))
    return codes, cidx
