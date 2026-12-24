"""Bootleg: a netrunner's terminal. The line is cut out of a live log, and the word being said burns."""

from __future__ import annotations

import os
import re

import numpy as np

from .. import __version__, fonts
from .. import lyrictext as LT
from ..render import SPACE, pack_braille
from . import Ctx, empty, mode
from . import boot as B
from . import lyric_line as L
from .lyrics import (
    _MESSAGES,
    _MIN_H,
    _MIN_W,
    _finite,
    _gain,
    _latin,
    _native,
    _one,
    _undrawable,
    pop_sweep,
    reading_for,
    safe_text,
    stage_sheet,
    wrap,
)

DIM, TEXT, BRIGHT, HOT = B.DIM, B.TEXT, B.BRIGHT, B.HOT

_FULL = ord("█")
_SHADE = "▓"

_FONT = "geist-mono"      # 2026-11-05, was Alphabet
#: Not a font: the line as the terminal's own text, no art letters.
PLAIN = "plain"
_FONT_ENV = "SPEKTR_BOOTLEG_FONT"
_PAPER = ord("░")
_UNDERLINE = "━"

_DAEMONS = (
    "LOOPBACK.SYS", "BAND_SPLITTER.EXE", "SPECTRUM.ICE", "ONSET.DAEMON", "BEAT_TRACKER.EXE",
    "KEY_FINDER.EXE", "DRUM_SENSE.EXE", "LYRIC_LINK.SYS", "FRAME_PACER.SYS",
)

_AUTH_EVERY = 14

_PUSH_MAX = 3

_LOG, _GLOW, _GLOW_S = 0.0, 0.12, 0.6

_PAD = 2

_NEUTRAL, _NEUTRAL_EDGE = 0.62, 0.68
_UNSUNG, _UNSUNG_EDGE = 0.45, 0.5
_BURN, _BURN_EDGE = 0.95, 1.0

_FLASH, _FLASH_S = 0.60, 0.22

_NOTE_ROWS = 6
_SCALES = (6, 5, 4, 3, 2, 1)
_BIG_ROWS = 4

_SIDE_MIN_W, _SIDE_MIN_H = 76, 12

#: From this many rows of window, the window is three zones (2026-11-05): the log at the top, the
#: words in a band of their own, the signal trace at the foot. Before, the log filled the window and
#: the words were drawn over it, so big words covered every bit of the picture.
_ZONES_MIN_H = 18
_ZONE_SHARE = 0.2              # of the window's rows, for the log and for the trace each
_ZONE_MIN = 3
#: Tried in turn when the line does not fit the chosen font in its band, before the big letters.
_FALLBACK = ("geist-pixel",)
_TRACE, _TRACE_HOT = 0.32, 0.5     # the trace's level, and what the beat adds
_TRACE_FLOOR = 0.08                # the quietest peak the gain still lifts: below it, hiss stays small
_DIVIDER = 0.22
_LOG_ZONE = 0.3
_REVEAL_PER_BEAT = 2
_ACCESS_S = 0.45
_MATRIX = 5


def _font() -> str:
    """Bootleg's font: Geist Mono, unless ``SPEKTR_BOOTLEG_FONT`` names another, or ``plain``."""
    want = os.environ.get(_FONT_ENV, "").strip().lower()
    if want == PLAIN:
        return PLAIN
    return want if want and fonts.load(want) is not None else _FONT


def _layout(w: int, h: int) -> dict:
    """Where things go: the side panel, the terminal window, and the area the log and letters share."""
    side = min(30, max(24, w // 4)) if w >= _SIDE_MIN_W and h >= _SIDE_MIN_H else 0
    mw = w - side - (1 if side else 0)
    box = mw >= 30 and h >= 8
    prompt = box and h >= 10
    if box:
        lay = {"side": side, "mw": mw, "box": True, "prompt": prompt,
               "ax": 1, "ay": 1, "aw": mw - 2, "ah": h - 2 - (1 if prompt else 0)}
    else:
        lay = {"side": 0, "mw": w, "box": False, "prompt": False, "ax": 0, "ay": 0, "aw": w, "ah": h}
    ah = lay["ah"]
    if box and ah >= _ZONES_MIN_H:
        top = max(_ZONE_MIN, round(ah * _ZONE_SHARE))
        foot = max(_ZONE_MIN, round(ah * _ZONE_SHARE))
        ly = lay["ay"] + top + 1
        lh = ah - top - foot - 2
        lay.update(zones=True, log_h=top, trace_y=ly + lh + 1, trace_h=foot,
                   dividers=(lay["ay"] + top, ly + lh))
        lay["lyric"] = {**lay, "ay": ly, "ah": lh}
    else:
        lay.update(zones=False)
        lay["lyric"] = lay
    return lay


def _spawn(ctx: Ctx, lay: dict) -> dict:
    ah, aw = lay["ah"], lay["aw"]
    st = {
        "seq": ctx.onset_seq, "beat_prev": float(ctx.beat_phase), "clock": 0.0,
        "boot_t": ctx.t, "stamp": 0.0, "daemons": 0, "n": 0, "steps": 0, "flash": -9.0,
        "index": None, "track": None, "age": 0.0, "rng": np.random.default_rng(65),
        "grid": np.full((ah, aw), SPACE, dtype=np.int32),
        "born": np.full(ah, -9.0),
        "boot": _boot_state(ctx),
    }
    for _ in range(ah):
        _push(ctx, st, False, fresh=False)
    return st


def _boot_state(ctx: Ctx) -> dict:
    rng = np.random.default_rng(2077)
    return {"since": ctx.t, "shown": 0, "fill": 0.0, "hold": 0.0,
            "matrix": rng.integers(0, 256, size=(_MATRIX, _MATRIX)), "path": rng.permutation(_MATRIX * _MATRIX)}


def _chatter(ctx: Ctx, st: dict, onset: bool) -> str:
    """One log line, stamped, made from what the analyser hears."""
    rng = st["rng"]
    st["stamp"] = max(st["stamp"], ctx.t - st["boot_t"]) + 0.02 + 0.3 * float(rng.random())
    st["n"] += 1
    head = f"{st['stamp']:8.3f} >> "
    if ctx.silent:
        return head + "WARN: no signal on the loopback, jacked in to nothing"
    if st["n"] % _AUTH_EVERY == 1:
        return head + f"AUTH: runner {B.ADMIN} [ADMIN] session {st['n'] // _AUTH_EVERY + 1} granted"
    if not onset and st["daemons"] < len(_DAEMONS):
        st["daemons"] += 1
        return head + f"OK: daemon {_DAEMONS[st['daemons'] - 1]} uploaded"
    bands = ctx.display_bands(16)
    top = int(np.argmax(bands))
    pick = -1 if onset else int(rng.integers(0, 4))
    return head + (
        f"ICE: onset breached, strength {ctx.onset_strength:.2f}" if pick < 0 else
        f"BUF: band{top:02d} peak {float(bands[top]):.2f}" if pick == 0 else
        "DRM: kick {kick:.2f} snare {snare:.2f} hat {hat:.2f}".format(**B._drums(ctx)) if pick == 1 else
        f"KEY: {ctx.key or '?'}, confidence {ctx.key_confidence:.2f}" if pick == 2 else
        f"CLK: {ctx.tempo_bpm:.1f} bpm, beat {(ctx.beat_in_bar or 0) + 1}" if ctx.tempo_bpm > 0
        else f"PWR: energy {ctx.energy:.2f}"
    )


def _push(ctx: Ctx, st: dict, onset: bool, fresh: bool = True) -> None:
    """Scroll the log up one row and print a new line at the bottom."""
    aw = st["grid"].shape[1]
    line = _chatter(ctx, st, onset)[:aw].ljust(aw)
    st["grid"] = np.roll(st["grid"], -1, axis=0)
    st["grid"][-1] = np.frombuffer(line.encode("ascii", "replace"), dtype=np.uint8)
    st["born"] = np.roll(st["born"], -1)
    st["born"][-1] = ctx.t if fresh else -9.0


def _log(ctx: Ctx, lay: dict, st: dict):
    """The log in the window's area: dim text, new lines glowing, the whole of it swelling on the beat."""
    w, h = ctx.w, ctx.h
    ax, ay, aw, ah = lay["ax"], lay["ay"], lay["aw"], lay["ah"]
    codes = np.full((h, w), SPACE, dtype=np.int32)
    lv = np.zeros((h, w))
    glow = np.clip(1.0 - (ctx.t - st["born"]) / _GLOW_S, 0.0, 1.0)[:, None]
    level = (_LOG + _GLOW * glow) * (1.0 + 0.3 * float(ctx.pulse))
    grid = st["grid"]
    if lay.get("zones"):
        # Only the newest lines, in the log's own zone at the top, and readable there: dim was for a
        # log behind the words, and nothing is in front of it now.
        level = level + _LOG_ZONE * (1.0 + 0.3 * float(ctx.pulse))
        n = lay["log_h"]
        grid, level = grid[-n:], (level[-n:] if np.ndim(level) else level)
        ah = n
    codes[ay : ay + ah, ax : ax + aw] = grid
    lv[ay : ay + ah, ax : ax + aw] = np.where(grid == SPACE, 0.0, level)
    return codes, lv


def _zones(ctx: Ctx, lay: dict, codes, lv, late) -> None:
    """The two dividers, each naming the zone under it, and the signal trace: the waveform in braille."""
    ax, aw = lay["ax"], lay["aw"]
    edge = _DIVIDER + 0.2 * float(ctx.pulse)
    for y, label in zip(lay["dividers"], ("[ PAYLOAD ]", "[ SIGNAL TRACE ]")):
        line = "─" * 2 + label + "─" * max(0, aw - 2 - len(label))
        late.append((y, ax, line[:aw], np.full(min(aw, len(line)), edge)))
    ty, th = lay["trace_y"], lay["trace_h"]
    wave = np.asarray(getattr(ctx, "wave", None) if getattr(ctx, "wave", None) is not None else [], dtype=np.float64)
    dw, dh = aw * 2, th * 4
    dots = np.zeros((dh, dw), dtype=bool)
    if wave.size >= 2 and not ctx.silent:
        xs = np.linspace(0, wave.size - 1, dw)
        ys = np.interp(xs, np.arange(wave.size), wave)
        # A scope set to the signal: the peak reaches nine tenths of the zone. Live music came through
        # a dot or two either side of the middle of a six-row zone, and read as a flat line.
        ys = ys * (0.9 / max(float(np.abs(ys).max()), _TRACE_FLOOR))
        mid = (dh - 1) / 2.0
        rows = np.clip(np.rint(mid - np.clip(ys, -1.0, 1.0) * mid), 0, dh - 1).astype(int)
        # Each column lit from its dot to the one before it, so the trace never breaks.
        prev = np.concatenate((rows[:1], rows[:-1]))
        r = np.arange(dh)[:, None]
        dots = (r >= np.minimum(rows, prev)) & (r <= np.maximum(rows, prev))
    else:
        dots[dh // 2, ::2] = True          # no signal: a flat, broken line
    cells = pack_braille(dots)
    level = _TRACE + _TRACE_HOT * float(ctx.pulse)
    ink = (cells != SPACE) & (cells != 0x2800)
    codes[ty : ty + th, ax : ax + aw][ink] = cells[ink]
    lv[ty : ty + th, ax : ax + aw][ink] = level


def _hot(rows: list[str], progress: float, synced: bool) -> tuple[list[np.ndarray], str]:
    """Per row, per character: is it in the word being said. Only one word is, as the song goes on.

    A line with no timing for its words burns whole: better lit than guessed."""
    flags = [np.zeros(len(r), dtype=bool) for r in rows]
    if not synced:
        for f in flags:
            f[:] = True
        return flags, " ".join(rows)
    spans, g = [], 0
    for r, row in enumerate(rows):
        for m in re.finditer(r"\S+", row):
            spans.append((r, m.start(), m.end(), g + LT.width(row[: m.start()])))
        g += LT.width(row)
    if not spans:
        return flags, ""
    pos = float(np.clip(progress, 0.0, 1.0)) * g
    cur = spans[0]
    for span in spans:
        if span[3] <= pos:
            cur = span
        else:
            break
    r, i0, i1, _ = cur
    flags[r][i0:i1] = True
    return flags, rows[r][i0:i1]


def _inked(arts) -> list:
    """The rows without a font's paper: some (Pagga) fill the gaps between letters with ``░``, and lit,
    that paper puts every word in a grey box. Trimmed again, so centring sees only the letters."""
    out = []
    for text, art in arts:
        chars = np.where(art.chars == _PAPER, SPACE, art.chars)
        out.append((text, fonts._trim(chars, art.ink * (chars != SPACE), art.owner) or art))
    return out


def _sung(rows: list[str], progress: float, synced: bool) -> list[np.ndarray]:
    """Per row, per character, how much of it has been sung, 0 to 1: the karaoke sweep.

    It runs across the rows in reading order, a cell at a time, so a wide character takes two
    cells of the sweep. A line with no timing for its words is all sung: better lit than guessed."""
    if not synced:
        return [np.ones(len(r)) for r in rows]
    total = sum(LT.width(r) for r in rows)
    at = float(np.clip(progress, 0.0, 1.0)) * total
    out, done = [], 0
    for row in rows:
        cells = np.array([LT.width(c) for c in row], dtype=np.float64)
        start = done + np.concatenate(([0.0], np.cumsum(cells)[:-1])) if len(row) else np.zeros(0)
        out.append(np.clip((at - start) / np.maximum(cells, 1.0), 0.0, 1.0))
        done += LT.width(row)
    return out


def _lit(ctx: Ctx, rows: list[str], progress: float, synced: bool) -> list[np.ndarray]:
    """``_sung`` with the word pop on it (lyrics.pop_sweep): what the letters are lit by."""
    return [pop_sweep(ctx, r, rows[r], part, synced) for r, part in enumerate(_sung(rows, progress, synced))]


def _sweep(sung: np.ndarray, burn: float, calm: float, lo: float = None, hi: float = None) -> np.ndarray:
    """Ramp level for each character: unsung dim, sung burning, the edge of the sweep in between."""
    lo = (_UNSUNG if lo is None else lo) * calm
    hi = (_BURN if hi is None else hi) * burn
    return np.clip(lo + (hi - lo) * sung, 0.0, 1.0)


def _art(ctx: Ctx, lay: dict, codes, lv, arts, flags, age, burn, calm, sung=None) -> None:
    """The line in Bootleg's one fixed font, swept as it is sung. The word being said is underlined."""
    w, h = ctx.w, ctx.h
    arts = _inked(arts)
    ax, ay, aw, ah = lay["ax"], lay["ay"], lay["aw"], lay["ah"]
    gap = 2 if sum(a.height for _, a in arts) + 2 * len(arts) <= ah else 1
    total = sum(a.height for _, a in arts) + gap * (len(arts) - 1) + 1
    y0 = ay + max(0, (ah - total) // 2)
    mask = np.zeros((h, w), dtype=bool)
    for r, (text, art) in enumerate(arts):
        hot = flags[r][art.owner]
        visible = age >= art.owner * L._STAGGER_S
        if sung is None:
            level = np.clip(np.where(hot, _BURN * burn, _NEUTRAL * calm), 0.0, 1.0)
        else:
            level = _sweep(sung[r], burn, calm)[art.owner]
        xs = ax + max(0, (aw - art.width) // 2) + np.arange(art.width)
        fit = xs < ax + aw
        for y in range(art.height):
            yy = y0 + y
            if not ay <= yy < ay + ah:
                continue
            ink = fit & (art.chars[y] != SPACE) & visible
            codes[yy, xs[ink]] = art.chars[y][ink]
            lv[yy, xs[ink]] = level[ink]
            mask[yy, xs[ink]] = True
        under = y0 + art.height
        if ay <= under < ay + ah:
            line = fit & hot & visible
            inked = np.flatnonzero(line & (art.chars != SPACE).any(axis=0))
            if len(inked):
                line[: inked[0]] = False
                line[inked[-1] + 1 :] = False
            codes[under, xs[line]] = ord(_UNDERLINE)
            lv[under, xs[line]] = np.clip(_BURN * burn, 0.0, 1.0)
            mask[under, xs[line]] = True
        y0 += art.height + gap
    _band(lay, codes, lv, mask)


def _fit(text: str, aw: int, ah: int) -> tuple[int, list[str]] | None:
    """The biggest scale at which every word fits: letters made of text need more mass than solid ones."""
    words = text.split()
    for scale in _SCALES:
        per_row = (aw - 2 + scale) // (4 * scale)
        if per_row < 3:
            continue
        rows = wrap(text, per_row, _BIG_ROWS)
        if len(" ".join(rows).split()) != len(words) or any(len(r) > per_row for r in rows):
            continue
        if len(rows) * L._rows_needed(scale) + (len(rows) - 1) <= ah - 2:
            return scale, rows
    return None


def _letters(ctx: Ctx, lay: dict, st: dict, codes, lv, scale, rows, flags, age, burn, calm, sung=None) -> None:
    """The pixel letters in shade blocks; the word being said is solid and on fire."""
    w, h = ctx.w, ctx.h
    ax, ay, aw, ah = lay["ax"], lay["ay"], lay["aw"], lay["ah"]
    gap = 1
    need = L._rows_needed(scale)
    top = ay + max(0, (ah - (len(rows) * need + (len(rows) - 1) * gap)) // 2)
    step = 4 * scale
    mask = np.zeros((h, w), dtype=bool)
    for r, row in enumerate(rows):
        n = len(row)
        pix = L._pixels(row, scale, np.zeros(n))
        if scale >= 2:
            pix = pix | np.pad(pix, ((0, 0), (1, 0)))[:, :-1]
        cells = L._cells(pix)
        x0 = ax + max(0, (aw - n * step + scale) // 2)
        y0 = top + r * (need + gap)
        ya, yb = max(ay, y0), min(ay + ah, y0 + cells.shape[0])
        xb = min(ax + aw, x0 + cells.shape[1])
        if ya >= yb or x0 >= xb:
            continue
        span = np.arange(xb - x0)
        letter = np.minimum(span // step, n - 1)
        hot = flags[r][letter][None, :]
        sub = cells[ya - y0 : yb - y0, : xb - x0]
        ink = (sub != SPACE) & (age >= letter * L._STAGGER_S)[None, :]
        full = sub == _FULL
        if sung is None:
            glyph = np.where(full, np.where(hot, _FULL, ord(_SHADE)), sub)
            base = np.where(hot, np.where(full, _BURN, _BURN_EDGE) * burn,
                            np.where(full, _NEUTRAL, _NEUTRAL_EDGE) * calm)
        else:
            done = sung[r][letter][None, :]
            glyph = np.where(full, np.where(done >= 0.5, _FULL, ord(_SHADE)), sub)
            base = np.where(full, _sweep(done, burn, calm), _sweep(done, burn, calm, _UNSUNG_EDGE, _BURN_EDGE))
        codes[ya:yb, x0:xb][ink] = glyph[ink]
        lv[ya:yb, x0:xb][ink] = np.clip(base, 0.0, 1.0)[ink]
        mask[ya:yb, x0:xb] |= ink
    _band(lay, codes, lv, mask)


def _band(lay: dict, codes, lv, mask) -> None:
    """Clear the log from the rows the letters use, and ``_PAD`` rows around them, except under the letters."""
    ax, ay, aw, ah = lay["ax"], lay["ay"], lay["aw"], lay["ah"]
    rows_in = np.flatnonzero(mask.any(axis=1))
    if len(rows_in):
        band = slice(max(ay, int(rows_in[0]) - _PAD), min(ay + ah, int(rows_in[-1]) + 1 + _PAD))
        clear = ~mask[band][:, ax : ax + aw]
        inside = (band, slice(ax, ax + aw))
        codes[inside][clear] = SPACE
        lv[inside][clear] = 0.0


def _cut(lay: dict, codes, lv, y: int, x: int, n: int) -> None:
    """A dark band across the window around a row of plain text, so the words stay readable."""
    ax, ay, aw, ah = lay["ax"], lay["ay"], lay["aw"], lay["ah"]
    ya, yb = max(ay, y - 1), min(ay + ah, y + 2)
    codes[ya:yb, ax : ax + aw] = SPACE
    lv[ya:yb, ax : ax + aw] = 0.0


def _plain(ctx: Ctx, lay: dict, codes, lv, late, text, progress, synced, age, burn, calm,
           limit: int = 3, note: bool = False) -> str:
    """The text in ordinary type, wrapped, on a strip cut out of the log. Returns the word being said."""
    ax, ay, aw, ah = lay["ax"], lay["ay"], lay["aw"], lay["ah"]
    rows = wrap(text, max(4, aw - 4), limit)
    flags, word = _hot(rows, progress, synced and not note)
    sung = _lit(ctx, rows, progress, synced and not note)
    top = ay + max(0, (ah - len(rows)) // 2)
    seen = float(np.clip(age / L._RISE_S, 0.0, 1.0))
    for r, row in enumerate(rows):
        n = LT.width(row)
        if note:
            level = np.full(n, 0.9)
        else:
            done = np.repeat(sung[r], [LT.width(c) for c in row])
            level = _sweep(done, burn, calm) * (0.25 + 0.75 * seen)
        x0 = ax + max(0, (aw - n) // 2)
        _cut(lay, codes, lv, top + r, x0, n)
        late.append((top + r, x0, row, np.clip(level, 0.0, 1.0)))
    return word


def _loading(ctx: Ctx, lay: dict, codes, lv, late, fill: float, calm: float) -> None:
    """The wait for the next line: the next packet, as a loader bar."""
    ax, ay, aw, ah = lay["ax"], lay["ay"], lay["aw"], lay["ah"]
    inner = max(4, min(40, aw - 8))
    n = int(round(float(np.clip(fill, 0.0, 1.0)) * inner))
    bar = "[" + "█" * n + "░" * (inner - n) + "]"
    y = ay + ah // 2
    for dy, text, level in ((0, "AWAITING NEXT PACKET ...", 0.55), (1, bar, 0.85)):
        x0 = ax + max(0, (aw - len(text)) // 2)
        _cut(lay, codes, lv, y + dy, x0, len(text))
        late.append((y + dy, x0, text, np.full(len(text), min(1.0, level * calm))))


def _alarm(ctx: Ctx) -> float:
    """The frame's level: dim, flaring on the beat like an alarm."""
    return DIM + (HOT - DIM) * float(ctx.pulse)


def _window(ctx: Ctx, lay: dict, codes, lv, track, word: str, paused: bool) -> None:
    """The terminal window: a double frame, a title bar with the song, and a prompt that echoes the word."""
    h = ctx.h
    mw = lay["mw"]
    edge = _alarm(ctx)
    tail = ""
    room = mw - 28
    if track and room >= 6:
        shown = LT.clip(safe_text(str(track), False), room)
        tail = f"[ {shown} ]" if shown else ""
    head = "╔═[ NETRUN//BOOTLEG ]"
    mid = max(0, mw - len(head) - len(tail) - 2)
    B._put(codes, lv, 0, 0, head, edge)
    B._put(codes, lv, 0, 2, "[ NETRUN//BOOTLEG ]", BRIGHT)
    B._put(codes, lv, 0, len(head), "═" * mid, edge)
    B._put(codes, lv, 0, len(head) + mid, tail, BRIGHT)
    B._put(codes, lv, 0, mw - 2, "═╗", edge)
    B._column(codes, lv, 0, 1, h - 1, "║", edge)
    B._column(codes, lv, mw - 1, 1, h - 1, "║", edge)
    B._put(codes, lv, h - 1, 0, "╚" + "═" * (mw - 2) + "╝", edge)
    if lay["prompt"]:
        y = h - 2
        col = B._put(codes, lv, y, 1, f"{B.ADMIN}@netwatch:~# ", BRIGHT)
        said = "II paused" if paused else (f'exec "{word}"' if word else "")
        col = B._put(codes, lv, y, col, said[: max(0, mw - 2 - (col - 1) - 2)],
                     HOT if word and not paused else TEXT)
        if col < mw - 1 and int(ctx.t * 2.2) % 2 == 0:
            B._put(codes, lv, y, col, "█", HOT)


def _remaining(view) -> str:
    """The song's time left, as a breach timer."""
    duration = _finite(getattr(view, "duration", None))
    if duration <= 0:
        return "--:--"
    left = max(0, int(duration - _finite(getattr(view, "position", 0.0))))
    return f"{left // 60:02d}:{left % 60:02d}"


def _side(ctx: Ctx, lay: dict, st: dict, codes, lv, view) -> None:
    """The spectrum as a panel on the side, htop meters in a double frame, with the breach timer under it."""
    h = ctx.h
    x, pw = lay["mw"] + 1, lay["side"]
    edge = _alarm(ctx)
    loud = ctx.energy > 0.35 and not ctx.silent
    info = max(0, min(5, h - 3 - 6))
    meters = h - 2 - (info + 1 if info else 0)
    B._put(codes, lv, 0, x, "╔" + "═" * (pw - 2) + "╗", edge)
    B._put(codes, lv, 0, x + 2, "[ SPECTRUM//RAM ]"[: pw - 4], BRIGHT)
    B._column(codes, lv, x, 1, h - 1, "║", edge)
    B._column(codes, lv, x + pw - 1, 1, h - 1, "║", edge)
    B.meter_column(codes, lv, 1, x + 1, pw - 2, ctx.display_bands(meters))
    if info:
        sep = 1 + meters
        B._put(codes, lv, sep, x, "╠" + "═" * (pw - 2) + "╣", edge)
        stripe = "".join("/" if (i + st["steps"]) % 4 < 2 else " " for i in range(pw - 2))
        rows = (
            (("BREACH TIME ", TEXT), (_remaining(view), HOT)),
            (("TEMPO ", TEXT), (f"{ctx.tempo_bpm:.0f}" if ctx.tempo_bpm > 0 else "--", BRIGHT),
             ("  KEY ", TEXT), (ctx.key or "--", BRIGHT)),
            (("ICE ", TEXT), ("BREACHED" if loud else "ARMED", HOT if loud else DIM)),
            (("RUNNER ", TEXT), (B.ADMIN, BRIGHT), (" [ADMIN]", DIM)),
            ((stripe, HOT if ctx.pulse > 0.5 and loud else DIM),),
        )
        for j, parts in enumerate(rows[:info]):
            B._segments(codes, lv, sep + 1 + j, x + 1, parts)
    B._put(codes, lv, h - 1, x, "╚" + "═" * (pw - 2) + "╝", edge)


_ROWS = (
    ("NEURAL LINK", lambda c, v: "ESTABLISHED"),
    ("TARGET", lambda c, v: str(getattr(v, "track", None) or "UNKNOWN SIGNAL")),
    ("ICE LAYERS", lambda c, v: {
        "ready": f"{len(getattr(v, 'lines', ()) or ())} lines", "searching": "SCANNING...",
        "waiting": "NO TARGET", "none": "NONE FOUND", "offline": "NO CARRIER"}.get(str(getattr(v, "state", "off")), "LOCKED")),
    ("SYNC", lambda c, v: ("LOCKED" if getattr(v, "synced", False) else "DRIFTING")
        if str(getattr(v, "state", "off")) == "ready" else "--"),
    ("CLOCK", lambda c, v: f"{c.tempo_bpm:5.1f} BPM" if c.tempo_bpm > 0 else "LISTENING..."),
    ("DISPLAY", lambda c, v: f"{c.w}x{c.h} cells, {c.palette.name}"),
    ("RUNNER", lambda c, v: f"{B.ADMIN} [ADMIN]"),
)


def _jack(ctx: Ctx, st: dict, codes, lv, beats: int, view) -> bool:
    """Bootleg's own start-up: a jack-in. Lines on the beat, a breach on a code matrix, then access. True when done."""
    w, h = ctx.w, ctx.h
    b = st["boot"]
    dt = max(0.0, ctx.dt)
    b["shown"] += beats * _REVEAL_PER_BEAT
    all_in = b["shown"] >= len(_ROWS)
    if all_in and b["hold"] <= 0.0:
        b["fill"] = min(1.0, b["fill"] + dt * 0.8 + beats * 0.1)
    granted = b["fill"] >= 1.0
    if granted:
        b["hold"] += dt
    B._put(codes, lv, 0, 1, f"NETWATCH // BOOTLEG ICEBREAKER {__version__}", BRIGHT)
    B._put(codes, lv, 1, 1, f"(C) 2026 spektr systems  //  runner {B.ADMIN} [ADMIN]", TEXT)
    for i, (label, value) in enumerate(_ROWS[: b["shown"]]):
        B._segments(codes, lv, 3 + i, 1, ((f"{label:.<14} ", TEXT), (value(ctx, view)[: max(0, w - 20)], BRIGHT)))
    y = 4 + len(_ROWS)
    if all_in:
        cells = int(b["fill"] * _MATRIX)
        B._put(codes, lv, y, 1, "BREACH PROTOCOL", HOT)
        buffer = "".join(f"[ {int(b['matrix'].flat[b['path'][k]]):02X} ] " for k in range(cells))
        B._put(codes, lv, y + 1, 1, "BUFFER " + buffer + "[    ] " * (_MATRIX - cells), BRIGHT)
        inner = max(4, min(40, w - 16))
        n = int(b["fill"] * inner)
        B._put(codes, lv, y + 3, 1, "UPLOADING lyric.daemon", TEXT)
        B._put(codes, lv, y + 4, 1, "[" + "█" * n + "░" * (inner - n) + "]", BRIGHT)
        if granted and int(b["hold"] * 6) % 2 == 0:
            B._put(codes, lv, y + 6, 1, ">> ACCESS GRANTED <<", HOT)
    if w >= 60 and h >= 16:
        _matrix(ctx, b, codes, lv, w - 22, 3, int(b["fill"] * _MATRIX) if all_in else 0)
    if h - 2 > y + 6:
        level = 0.0 if ctx.silent else float(ctx.energy)
        B._meter(codes, lv, h - 2, 1, min(40, w - 2), "SIGNAL ", level, f"{100 * level:5.1f}%")
    B._put(codes, lv, h - 1, 1, "unauthorised access is a crime. you are authorised.", DIM)
    return granted and b["hold"] >= _ACCESS_S


def _matrix(ctx: Ctx, b: dict, codes, lv, x: int, y: int, taken: int) -> None:
    """A Breach Protocol code matrix; the cells the sequence has taken so far are lit."""
    B._put(codes, lv, y, x, "╔═[ CODE MATRIX ]═══╗", _alarm(ctx))
    lit = {int(k) for k in b["path"][:taken]}
    for r in range(_MATRIX):
        B._put(codes, lv, y + 1 + r, x, "║", DIM)
        B._put(codes, lv, y + 1 + r, x + 20, "║", DIM)
        for c in range(_MATRIX):
            k = r * _MATRIX + c
            B._put(codes, lv, y + 1 + r, x + 2 + 3 * c, f"{int(b['matrix'].flat[k]):02X}", HOT if k in lit else TEXT)
    B._put(codes, lv, y + 1 + _MATRIX, x, "╚" + "═" * 19 + "╝", DIM)


def _note(ctx: Ctx, st: dict) -> tuple[str | None, str, float, bool, float, bool | None]:
    """What to say: a note instead of words, or the line (text, progress, synced, fill, playing)."""
    view = ctx.lyric
    state = str(getattr(view, "state", "off"))
    if state != "ready":
        return _MESSAGES.get(state, _MESSAGES["off"]), "", 0.0, False, 0.0, None
    lines = tuple(getattr(view, "lines", ()) or ())
    if not lines:
        return _MESSAGES["none"], "", 0.0, False, 0.0, None
    native = _native(ctx)
    refusal = None if native else _undrawable(ctx.scratch("bootleg_script", dict), lines)
    if refusal:
        return refusal, "", 0.0, False, 0.0, None
    index = int(getattr(view, "index", -1))
    progress = _finite(getattr(view, "progress", 0.0))
    synced = bool(getattr(view, "synced", False))
    playing = getattr(view, "playing", None)
    if st["index"] != index:
        st["age"] = L._SETTLED_S if st["index"] is None else 0.0
        if st["index"] is not None:
            st["flash"] = ctx.t
        st["index"] = index
    raw = lines[index] if 0 <= index < len(lines) else ""
    # Native: a line in another script goes to the app as text (``_native_band``), in its own letters.
    # Japanese, Korean, Chinese, Cyrillic and Greek too: the grid can draw them, but the app draws
    # them in the font picked for lines in another script, as the Lyrics modes do.
    big = getattr(ctx, "overlay_big", True)
    st["native_line"] = bool(native and raw and (LT.has_native(raw) or (big and LT.classify(raw) in _APP_SCRIPTS)))
    text = LT.native_text(raw) if st["native_line"] else (safe_text(raw, _latin(ctx)) if raw else "")
    fill = progress if index >= 0 else 0.0
    if index < 0:
        times = tuple(getattr(view, "times", ()) or ())
        lead = times[0] if times else 0.0
        fill = _finite(getattr(view, "position", 0.0)) / lead if lead > 0 else 1.0
    return None, text, progress, synced, fill, playing


def _native_band(ctx: Ctx, lay: dict, codes, lv, text: str, progress: float, synced: bool,
                 burn: float) -> None:
    """A line in another script (Android, lyrics script native): a dark band cut out of the log, and
    the line handed to the app as one big overlay item over it (``rows`` > 1), to be set in a native
    font and lit as it is sung. The grid cannot shape these scripts; the app can."""
    ax, ay, aw, ah = lay["ax"], lay["ay"], lay["aw"], lay["ah"]
    boxed = getattr(ctx, "stage", None) is not None and getattr(ctx, "stage_apart", False)
    big = boxed or getattr(ctx, "overlay_big", True)       # real text takes any size
    rows = max(3, min(ah - 2, int(round(ah * _NATIVE_BAND)))) if big else 1
    top = ay + max(0, (ah - rows) // 2)
    ya, yb = max(ay, top - 1), min(ay + ah, top + rows + 1)
    codes[ya:yb, ax : ax + aw] = SPACE
    lv[ya:yb, ax : ax + aw] = 0.0
    if boxed:
        # The desktop with pixels: spektr draws the line in the box itself, in the script's own
        # face. Windows Terminal crams Indian scripts once the sweep starts rewriting the line
        # (2026-12-08). The box is in the grid's cells; the widget paints only there.
        stage_sheet(ctx, "line")
        ctx.stage.update(box=(top, ax + 2, rows, max(4, aw - 4)), track="", backdrop="off",
                         playing=None, gain=min(1.0, burn))
        return
    sung = LT.native_progress(text, progress) if synced else len(LT.clusters(text))
    ctx.overlay.append((top, ax + 2, max(4, aw - 4), text, _one(ctx, 0.32 * burn), _one(ctx, min(1.0, burn)),
                        sung, "centre", rows))


#: Scripts the grid draws that Bootleg still hands to the app as text when lyrics script is native.
_APP_SCRIPTS = (LT.Script.CJK, LT.Script.CYRILLIC, LT.Script.GREEK)

#: Share of the lyric zone's height the native band takes.
_NATIVE_BAND = 0.62


@mode("Bootleg", group="lyric", after="Lyric Line",
      blurb="a netrunner's terminal: the line cut out of a live log, the word being said on fire, the spectrum on the side")
def bootleg(ctx: Ctx):
    """Jack in, then a terminal: a log fills the window, the lyric line is cut out of it, one word burns."""
    w, h = ctx.w, ctx.h
    if w < _MIN_W or h < _MIN_H:
        return empty(w, h)
    lay = _layout(w, h)
    st = ctx.scratch("bootleg", lambda: _spawn(ctx, lay))
    beats, onset = B._ticks(ctx, st)
    for k in range(min(_PUSH_MAX, beats + int(onset))):
        _push(ctx, st, onset and k == 0)
    st["steps"] += beats
    st["age"] += max(0.0, float(ctx.dt))

    view = ctx.lyric
    bare = bool(getattr(ctx, "bare", False))
    track = getattr(view, "track", None)
    if track and st["track"] != track:
        if st["track"] is not None and st["boot"] is None and not bare:
            st["boot"] = _boot_state(ctx)
        st["track"] = track
    if bare:
        st["boot"] = None

    note, text, progress, synced, fill, playing = _note(ctx, st)
    age = L._SETTLED_S if bare else st["age"]
    calm = 0.55 if playing is False else 1.0
    burn = _gain(ctx) * calm
    late: list = []
    word = ""

    if st["boot"] is not None:
        codes = np.full((h, w), SPACE, dtype=np.int32)
        lv = np.zeros((h, w))
        if _jack(ctx, st, codes, lv, beats, view):
            st["boot"] = None
            st["age"] = 0.0
            st["flash"] = ctx.t
    else:
        codes, lv = _log(ctx, lay, st)
        if lay["zones"]:
            _zones(ctx, lay, codes, lv, late)
        zone = lay["lyric"]
        if note is not None:
            _plain(ctx, zone, codes, lv, late, "[ WARN ] " + note, 0.0, False, L._SETTLED_S, 1.0, 1.0,
                   _NOTE_ROWS, True)
        elif not text:
            _loading(ctx, zone, codes, lv, late, fill, calm)
        elif st.get("native_line"):
            _native_band(ctx, zone, codes, lv, text, progress, synced, burn)
        else:
            font = _font()
            arts = None
            for key in (() if font == PLAIN else (font, *_FALLBACK)):
                arts = L._art_fit(key, text, zone["aw"], zone["ah"]) if fonts.load(key) is not None else None
                if arts:
                    break
            if st["age"] >= L._WARM_AFTER_S and font != PLAIN:
                L.warm_next(st, ctx, font, zone["aw"], zone["ah"], _latin(ctx))
            big = L.bigify(text) if font != PLAIN else ""
            fit = _fit(big, zone["aw"], zone["ah"]) if big and not arts else None
            if arts:
                rows = [t for t, _ in arts]
                flags, word = _hot(rows, progress, synced)
                _art(ctx, zone, codes, lv, arts, flags, age, burn, calm, _lit(ctx, rows, progress, synced))
            elif fit:
                flags, word = _hot(fit[1], progress, synced)
                _letters(ctx, zone, st, codes, lv, fit[0], fit[1], flags, age, burn, calm,
                         _lit(ctx, fit[1], progress, synced))
            else:
                word = _plain(ctx, zone, codes, lv, late, text, progress, synced, age, burn, calm)
        said = reading_for(ctx, tuple(getattr(view, "lines", ()) or ()), int(getattr(view, "index", -1))) if text and note is None else ""
        if said:
            y = zone["ay"] + zone["ah"] - 1
            clipped = LT.clip(said, zone["aw"] - 2)
            x0 = zone["ax"] + max(0, (zone["aw"] - LT.width(clipped)) // 2)
            _cut(zone, codes, lv, y, x0, LT.width(clipped))
            late.append((y, x0, clipped, np.full(LT.width(clipped), 0.5 * calm)))
        if lay["box"]:
            _window(ctx, lay, codes, lv, track, word, playing is False)
        if lay["side"]:
            _side(ctx, lay, st, codes, lv, view)

    flash = max(0.0, 1.0 - (ctx.t - st["flash"]) / _FLASH_S)
    if flash:
        lv = np.maximum(lv, _FLASH * flash * (codes != SPACE))
    cidx = np.asarray(ctx.ramp(np.clip(lv, 0.0, 1.0)), dtype=np.int32)
    for y, x, row, level in late:
        LT.put(codes, cidx, y, x, row, ctx.ramp(np.asarray(level, dtype=np.float32)))
    return codes, cidx
