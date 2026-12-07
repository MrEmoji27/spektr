"""TTY: the song played in a bare terminal. Lines print as they are sung; the one being sung is big."""

from __future__ import annotations

import os
import re

import numpy as np

from .. import __version__, fonts, rtl
from .. import lyrictext as LT
from ..render import SPACE
from . import Ctx, empty, mode
from . import boot as B
from . import bootleg as BL
from . import lyric_line as L
from .lyrics import (
    _MIN_H,
    _MIN_W,
    _finite,
    _gain,
    _latin,
    _native,
    _one,
    reading_for,
    safe_text,
    stage_sheet,
    wrap,
)

_FONT = "geist-pixel"
_FONT_ENV = "SPEKTR_TTY_FONT"
#: Tried in turn when a line does not fit the chosen font, before plain type. A long line in a big
#: font used to drop straight to plain type, so most fonts looked as if they never loaded.
_FALLBACK = ("small", "mini")

_USER = f"{B.ADMIN}@spektr:~$ "

_X = 1

_PROMPT, _CMD = 0.40, 0.70
#: The lines already sung above the one being sung, newest first: each a step dimmer. With the
#: line being sung, four lines at most are on screen.
_RANKS = (0.34, 0.25, 0.17)
_HISTORY_MAX = len(_RANKS)
#: Over this long after a line ends, the lines above step down a rank in brightness.
_SHIFT_S = 0.4
#: The ramble on the title bar: each fact slides in from _TICK_SLIDE cells right over _TICK_IN_S,
#: holds _TICK_HOLD_BEATS beats, fades out over _TICK_OUT_S. Quick, and it stays at the right end.
_TICK_SLIDE = 4
_TICK_IN_S = 0.25
_TICK_OUT_S = 0.25
_TICK_HOLD_BEATS = 4
_TICK_MIN = 12

_STATUS = 0.35

_GLOW = 0.2
_SCAN = 0.15

_DOTS = 10

_SPARK = "▁▂▃▄▅▆▇█"
_SPARK_BANDS = 12


_TITLE_MIN_H = 10
_DOTS_BAR = "●  ●  ●"
_TITLE, _RAMBLE, _CHROME = 0.80, 0.55, 0.30
_EDGE, _EDGE_FLARE = 0.22, 0.30


def _facts(ctx: Ctx, view) -> list[str]:
    """What the title bar says on its right, bar by bar: true things about spektr, then a ramble."""
    from . import names

    lines = tuple(getattr(view, "lines", ()) or ())
    index = int(getattr(view, "index", -1))
    dt = float(ctx.dt or 0.0)
    return [
        f"spektr {__version__}",
        "every frame drawn from scratch",
        f"{round(1.0 / dt)} fps" if dt > 0 else "fps: counting",
        "no gpu was harmed",
        f"{ctx.tempo_bpm:.1f} bpm" if ctx.tempo_bpm > 0 else "tempo: listening",
        "the beat tracker found you",
        f"key {ctx.key} {ctx.key_confidence:.2f}" if ctx.key else "key: unsure",
        "numpy does the heavy lifting",
        f"palette {ctx.palette.name}",
        f"onset #{ctx.onset_seq}",
        "c++ rewrite: mid 2027",
        (f"line {index + 1}/{len(lines)} · {'synced' if getattr(view, 'synced', False) else 'plain'}"
         if lines and index >= 0 else "lyrics: waiting"),
        f"{ctx.w * ctx.h} cells, each one by hand",
        f"{len(names())} modes registered",
        "a terminal pretending to be a terminal",
    ]


def _title(ctx: Ctx, st: dict, view, late: list) -> None:
    """A terminal emulator's title row: window dots, who and where, and a rotating ramble on the right."""
    w = ctx.w
    centre = f"{B.ADMIN}@spektr: ~ — play — {w}×{ctx.h}"
    cx = _centre(w, LT.width(centre))
    if cx + LT.width(centre) > w - _X:
        centre = LT.clip(centre, w - 2 * _X)
        cx = _X
    late.append((0, cx, centre, np.full(LT.width(centre), _TITLE)))
    if _X + len(_DOTS_BAR) + 2 <= cx:
        late.append((0, _X, _DOTS_BAR, np.full(len(_DOTS_BAR), _CHROME)))
    _ticker(ctx, st, view, late, cx + LT.width(centre) + 2, w - _X)
    edge = "─" * w
    late.append((1, 0, edge, np.full(w, _EDGE + _EDGE_FLARE * float(ctx.pulse))))


def _font() -> str:
    """TTY's font: Geist Pixel, a real pixel typeface in braille dots, unless ``SPEKTR_TTY_FONT`` names another."""
    want = os.environ.get(_FONT_ENV, "").strip().lower()
    if want == BL.PLAIN:
        return BL.PLAIN
    return want if want and fonts.load(want) is not None else _FONT


def _slug(track) -> str:
    """The song as a file name: ``Tum Hi Ho - Arijit Singh`` is ``tum_hi_ho.lrc``."""
    title = str(track or "").split(" - ")[0]
    stem = re.sub(r"[^0-9a-z]+", "_", title.casefold()).strip("_")
    return (stem or "track") + ".lrc"


def _clock(seconds) -> str:
    s = _finite(seconds, -1.0)
    if s < 0:
        return "--:--"
    s = int(s)
    return f"{s // 60:02d}:{s % 60:02d}"


def _ticker(ctx: Ctx, st: dict, view, late: list, x0: int, x1: int) -> None:
    """The title bar's ramble, at the right end where it always sat: each fact slides in a few
    cells and fades in, holds ``_TICK_HOLD_BEATS`` beats, then fades out, and the next comes. The
    fact is read when it comes in, so a number in it holds still."""
    lane = x1 - x0
    if lane < _TICK_MIN:
        return
    beat = 60.0 / ctx.tempo_bpm if ctx.tempo_bpm > 0 else 0.5
    life = _TICK_IN_S + _TICK_HOLD_BEATS * beat + _TICK_OUT_S
    st["tick_t"] = st.get("tick_t", life) + max(0.0, float(ctx.dt))
    if st["tick_t"] >= life or st.get("tick_text") is None:
        facts = _facts(ctx, view)
        st["tick_i"] = (st.get("tick_i", -1) + 1) % len(facts)
        st["tick_text"] = LT.clip(facts[st["tick_i"]], lane)
        st["tick_t"] = 0.0
    t, text = st["tick_t"], st["tick_text"]
    rise = min(1.0, t / _TICK_IN_S)
    fall = min(1.0, max(0.0, (life - t) / _TICK_OUT_S))
    slide = int(round((1.0 - rise) * _TICK_SLIDE))
    x = x1 - LT.width(text) + slide
    shown = text[: max(0, x1 - x)]
    if shown:
        late.append((0, x, shown, np.full(LT.width(shown), _RAMBLE * rise * fall)))


def _text(y: int, text: str, level) -> tuple:
    """A row of plain type: where, what, and a level per cell."""
    n = LT.width(text)
    return ("text", y, text, np.full(n, level) if np.isscalar(level) else np.asarray(level, dtype=np.float64))


def _block(ctx: Ctx, text: str, progress: float, synced: bool, age: float, burn: float, calm: float,
           room: int) -> list:
    """The line being sung: in the font if it fits, else a smaller one, else plain type; swept as sung."""
    w = ctx.w
    arts = None
    chosen = _font()
    for key in (() if chosen == BL.PLAIN else (chosen, *_FALLBACK)):
        arts = L._art_fit(key, text, w - _X, room) if fonts.load(key) is not None else None
        if arts:
            break
    if arts:
        rows = [t for t, _ in arts]
        sung = BL._sung(rows, progress, synced)
        lit = BL._lit(ctx, rows, progress, synced)
        out = []
        for r, (_t, art) in enumerate(arts):
            level = BL._sweep(lit[r], burn, calm)[art.owner]
            # The cursor types the line as it is sung: a letter shows once its singing starts.
            # Plain lyrics have no times to type by, so they come in at once, as before.
            shown = (sung[r] > 0.0)[art.owner] if synced else age >= art.owner * L._STAGGER_S
            out.append(("art", art, level, shown))
        return out
    rows = wrap(text, max(4, w - 2 * _X), 4)
    sung = BL._sung(rows, progress, synced)
    lit = BL._lit(ctx, rows, progress, synced)
    out = []
    for r, row in enumerate(rows):
        level = np.repeat(BL._sweep(lit[r], burn, calm), [LT.width(c) for c in row])
        full = LT.width(row)
        if synced:
            row = row[: int((sung[r] > 0.0).sum())]
            level = level[: LT.width(row)]
        # Centred by the whole row, not what is typed so far: typed text grows in place.
        out.append(("lyric", row, level, full))
    return out


def _centre(w: int, width: int) -> int:
    """Where a lyric row starts so it sits in the middle; never left of the margin."""
    return max(_X, (w - width) // 2)


def _draw_native(ctx: Ctx, y: int, item: tuple, burn: float) -> tuple[int, int]:
    """The line being sung in another script, as text for the renderer (``Ctx.overlay``): the
    clusters sung so far, hot, centred; where the cursor goes after them."""
    _kind, text, progress, synced = item[:4]
    groups = LT.clusters(text)
    typed = LT.native_progress(text, progress) if synced else len(groups)
    shown = "".join(groups[:typed])
    cells = LT.term_width(shown)
    x0 = _centre(ctx.w, cells)
    if shown:
        hot = _one(ctx, min(1.0, B.HOT * max(0.6, burn)))
        ctx.overlay.append((y, _X, ctx.w - 2 * _X, shown, hot, hot, len(groups[:typed]), "centre"))
    if rtl.has_rtl(text):
        return y, max(_X, x0 - 2)       # right to left: the line grows leftwards, the cursor leads it
    return y, x0 + cells


#: Rows the line being sung takes when spektr draws a native line itself (``Ctx.stage_apart``):
#: big, as the figlet line is for the grid's scripts.
_NATIVE_ROWS = 3


def _height(item) -> int:
    if item[0] == "native" and len(item) > 4:
        return item[4]
    return item[1].height + 1 if item[0] == "art" else 1


def _one_row(text: str, cells: int) -> str:
    """``text`` cut to one row of ``cells``, ending in ``…`` when something was cut."""
    if LT.width(text) <= cells:
        return text
    return LT.clip(text, max(0, cells - 1)) + "…"


def _history(ctx: Ctx, st: dict, view, index: int) -> list[tuple]:
    """The lines sung before the one being sung, oldest first, one row each: ``(shown, level, width)``.

    When a line ends it moves up here whole, as it was: it is not typed out again (until
    2026-11-07 it was, and read as the same line drawn twice). The lines above it step down a rank
    in brightness over ``_SHIFT_S``. At most ``_HISTORY_MAX`` of them, so with the line being sung
    four lines are on screen, each older one dimmer."""
    latin = _latin(ctx)
    native = _native(ctx)
    lines = tuple(getattr(view, "lines", ()) or ())
    done = [i for i in range(min(max(index, 0), len(lines))) if str(lines[i]).strip()][-_HISTORY_MAX:]
    moved = float(np.clip((ctx.t - st["last"]) / _SHIFT_S, 0.0, 1.0))
    out = []
    for k, i in enumerate(done):
        rank = len(done) - 1 - k
        raw = str(lines[i])
        if native and LT.has_native(raw):
            row = LT.native_text(raw)        # printed by the renderer (``_draw_native``)
        else:
            row = _one_row(safe_text(raw, latin), max(4, ctx.w - 2 * _X))
        n = LT.width(row)
        if rank == 0:
            # The line just sung: from the current line's light down to its rank as it settles.
            level = _RANKS[0] + (B.HOT - _RANKS[0]) * (1.0 - moved)
        else:
            level = _RANKS[rank - 1] + (_RANKS[rank] - _RANKS[rank - 1]) * moved
        out.append((row, np.full(n, min(1.0, level)), n))
    return out


def _status(ctx: Ctx, view) -> str:
    """The foot of the screen: the song's time, and the spectrum as a one-row sparkline."""
    position = getattr(view, "position", None)
    duration = getattr(view, "duration", None)
    spark = "" if ctx.silent else "".join(
        _SPARK[min(len(_SPARK) - 1, int(float(v) * len(_SPARK)))] for v in ctx.display_bands(_SPARK_BANDS))
    return f"[ {_clock(position)} / {_clock(duration)} ]  {spark}".rstrip()


@mode("TTY", group="lyric", after="Bootleg",
      blurb="the song played in a bare terminal: each line printed as it is sung, the one being sung "
            "big in classic figlet letters, swept karaoke style")
def tty(ctx: Ctx):
    """A plain shell session: ``play song.lrc``, the lines so far as output, the line being sung big."""
    w, h = ctx.w, ctx.h
    if w < _MIN_W or h < _MIN_H:
        return empty(w, h)
    st = ctx.scratch("tty", lambda: {"index": None, "age": 0.0, "flash": -9.0, "track": None, "beats": 0,
                                     "seq": ctx.onset_seq, "beat_prev": float(ctx.beat_phase), "clock": 0.0,
                                     "last": -9.0})
    st["age"] += max(0.0, float(ctx.dt))
    beats, _onset = B._ticks(ctx, st)
    st["beats"] += beats
    top = 2 if h >= _TITLE_MIN_H else 0
    view = ctx.lyric
    bare = bool(getattr(ctx, "bare", False))
    track = getattr(view, "track", None)
    if track != st["track"]:
        st["track"] = track
        st["index"] = None
        st["last"] = -9.0
    before = st["index"]

    note, text, progress, synced, fill, playing = BL._note(ctx, st)
    # Android, real text: the app draws the words (the lines so far and the one being typed) in the
    # band between the prompt and the foot; the grid keeps the terminal round them.
    # Windows, terminal style, pixels on: ``stage_apart``. The grid keeps the terminal; only the
    # lines in a script it cannot hold go to real text, each in its box (2026-12-08: Windows
    # Terminal crammed them).
    apart = getattr(ctx, "stage", None) is not None and getattr(ctx, "stage_apart", False)
    boxes: list = []
    staged = getattr(ctx, "stage", None) is not None and not apart
    if staged:
        stage_sheet(ctx, "tty")
        ctx.stage["band"] = ((top + 1) / h, (h - 1) / h)
    if before is not None and before >= 0 and st["index"] != before and not bare:
        st["last"] = ctx.t
    age = L._SETTLED_S if bare else st["age"]
    calm = 0.55 if playing is False else 1.0
    burn = _gain(ctx) * calm
    blink = int(ctx.t * 2.2) % 2 == 0

    head = _USER + "play " + _slug(track)
    items: list = [("prompt", head)]
    history: list = []
    block: list = []
    cursor = False
    if note is not None:
        items.append(("plain", "play: " + note[:1].lower() + note[1:], np.full(LT.width(note) + 6, 0.7)))
        items.append(("prompt", _USER))
        cursor = True
    else:
        index = int(getattr(view, "index", -1))
        history = [] if staged else [("lyric", shown, levels, full)
                                     for shown, levels, full in _history(ctx, st, view, index)]
        room = max(3, h - 2 - top)
        if st["age"] >= L._WARM_AFTER_S and _font() != BL.PLAIN and not staged:
            L.warm_next(st, ctx, _font(), w - _X, room, _latin(ctx))
        if staged and index >= 0:
            block = [("plain", "", np.zeros(0))]
            # the app draws the cursor after what it has typed (see below)
        elif text and st.get("native_line") and _native(ctx):
            # A script the grid cannot hold (lyrics script native): one row of real text, handed to
            # the renderer, typed out a letter cluster at a time as it is sung.
            block = [("native", text, progress, synced, _NATIVE_ROWS if apart else 1)]
        elif text:
            block = _block(ctx, text, progress, synced, age, burn, calm, room)
            said = reading_for(ctx, tuple(getattr(view, "lines", ()) or ()), index)
            if said:
                said = LT.clip(said, w - 2 * _X)
                # After the block, and not where the cursor goes: the cursor stays on the line being typed.
                block.append(("reading", said, np.full(LT.width(said), 0.5 * calm), LT.width(said)))
        elif index < 0:
            dots = "." * int(round(float(np.clip(fill, 0.0, 1.0)) * _DOTS))
            block = [("plain", "buffering" + dots, np.full(9 + len(dots), 0.5))]
        else:
            block = [("plain", "", np.zeros(0))]
        cursor = not (staged and index >= 0)   # on the stage the app draws it

    avail = h - 1
    # The line being sung sits in the middle of the screen; the lines already sung stack up
    # above it, dim, as many as fit under the prompt.
    placed: list = []
    if block:
        first = top + 1
        bh = sum(_height(i) for i in block) - (1 if block[-1][0] == "art" else 0)
        if block[-1][0] == "reading" and len(block) > 1 and block[-2][0] != "art":
            block.insert(-1, ("plain", "", np.zeros(0)))      # a blank row between plain type and its reading
            bh += 1
        by = max(first, first + (avail - first - bh) // 2)
        placed = [(top, items[0])]
        y_up = by - 1
        for item in reversed(history):
            if y_up < first:
                break
            placed.insert(1, (y_up, item))
            y_up -= 1
        y = by
        for item in block:
            placed.append((y, item))
            y += _height(item)
    else:
        heights = [_height(i) for i in items]
        while sum(heights) > avail - top and len(items) > 1:
            items.pop(0)
            heights.pop(0)
        y = top
        for item in items:
            placed.append((y, item))
            y += _height(item)

    codes = np.full((h, w), SPACE, dtype=np.int32)
    lv = np.zeros((h, w))
    late: list = []
    if top:
        _title(ctx, st, view, late)
    end = (top, _X)
    for y, item in placed:
        kind = item[0]
        if kind == "prompt":
            row = item[1]
            level = np.full(LT.width(row), _CMD)
            level[: LT.width(_USER)] = _PROMPT
            late.append((y, _X, LT.clip(row, w - _X), level))
            end = (y, _X + LT.width(row))
        elif apart and (kind == "native" or (kind == "lyric" and _native(ctx) and LT.has_native(item[1]))):
            if kind == "native":
                _k, line, prog, sync = item[:4]
                typed = LT.native_progress(line, prog) if sync else len(LT.clusters(line))
                boxes.append({"row": y, "col": _X, "rows": _height(item), "cols": w - 2 * _X, "text": line,
                              "lo": None, "hi": min(1.0, B.HOT * max(0.6, burn)), "sung": typed,
                              "cursor": (blink or (sync and 0.0 < prog < 1.0)) and playing is not False})
                cursor = False                   # drawn with the words
            else:
                level = float(item[2][0]) if len(item[2]) else 0.5
                boxes.append({"row": y, "col": _X, "rows": 1, "cols": w - 2 * _X, "text": item[1],
                              "lo": level, "hi": level})
        elif kind == "native" or (kind == "lyric" and _native(ctx) and LT.has_native(item[1])):
            end = _draw_native(ctx, y, item, burn) if kind == "native" else end
            if kind == "lyric":
                level = float(item[2][0]) if len(item[2]) else 0.5
                ctx.overlay.append((y, _X, w - 2 * _X, item[1], _one(ctx, level), _one(ctx, level), 0, "centre"))
        elif kind in ("plain", "lyric", "reading"):
            row = LT.clip(item[1], w - _X)
            x0 = _centre(w, item[3] if len(item) > 3 else LT.width(row)) if kind != "plain" else _X
            late.append((y, x0, row, item[2][: LT.width(row)]))
            if kind != "reading" and (item[1] or kind == "lyric"):
                end = (y, x0 + LT.width(row))
        else:
            _, art, level, shown = item
            x0 = _centre(w, art.width)
            xs = x0 + np.arange(art.width)
            fit = xs < w
            for r in range(art.height):
                if y + r >= avail:
                    break
                ink = fit & (art.chars[r] != SPACE) & shown
                codes[y + r, xs[ink]] = art.chars[r][ink]
                lv[y + r, xs[ink]] = level[ink]
            last = int(np.flatnonzero(shown)[-1]) + 1 if shown.any() else 0
            end = (min(avail - 1, y + art.height - 1), x0 + last)
    if boxes:
        stage_sheet(ctx, "items")
        ctx.stage.update(items=tuple(boxes), mode="TTY", track="", playing=None)
    typing = synced and 0.0 < progress < 1.0
    if cursor and (blink or typing) and end[1] < w and playing is not False:
        late.append((end[0], end[1] + (1 if end[1] > _X else 0), "█", np.array([B.HOT])))
    foot = LT.clip(_status(ctx, view) + ("  II paused" if playing is False else ""), w - _X)
    late.append((h - 1, _X, foot, np.full(LT.width(foot), _STATUS)))

    phase = float(ctx.beat_phase) if ctx.tempo_bpm > 0 else (ctx.t * 2.0) % 1.0
    scan = top + int(phase * (avail - top))
    lift = 1.0 + _GLOW * float(ctx.pulse)
    lv = lv * lift
    lv[scan] += _SCAN * (codes[scan] != SPACE)
    cidx = np.asarray(ctx.ramp(np.clip(lv, 0.0, 1.0)), dtype=np.int32)
    for yy, x, row, level in late:
        level = np.asarray(level, dtype=np.float64) * lift + (_SCAN if yy == scan else 0.0)
        LT.put(codes, cidx, yy, x, row, ctx.ramp(np.clip(level, 0.0, 1.0).astype(np.float32)))
    return codes, cidx

