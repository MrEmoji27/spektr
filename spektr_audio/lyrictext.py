"""Lyric text for a grid of cells: width, wrapping and drawing, for the scripts spektr can draw."""
from __future__ import annotations

import unicodedata
from enum import Enum
from functools import lru_cache

import numpy as np

from . import romanise

#: A wide character fills its own cell and this one, which a terminal draws as nothing.
ZWSP = "​"

UNDRAWABLE = "These lyrics are in a script spektr cannot draw yet."


class Script(Enum):
    LATIN = "latin"
    CYRILLIC = "cyrillic"
    GREEK = "greek"
    CJK = "cjk"
    INDIC = "indic"
    OTHER = "other"
    NONE = "none"


_NAMED = {
    "LATIN": Script.LATIN, "CYRILLIC": Script.CYRILLIC, "GREEK": Script.GREEK,
    "CJK": Script.CJK, "HIRAGANA": Script.CJK, "KATAKANA": Script.CJK, "HANGUL": Script.CJK,
    "BOPOMOFO": Script.CJK, "IDEOGRAPHIC": Script.CJK, "DEVANAGARI": Script.INDIC,
    "BENGALI": Script.INDIC, "GURMUKHI": Script.INDIC, "GUJARATI": Script.INDIC, "ORIYA": Script.INDIC,
    "TAMIL": Script.INDIC, "TELUGU": Script.INDIC, "KANNADA": Script.INDIC, "MALAYALAM": Script.INDIC,
}


@lru_cache(maxsize=4096)
def script_of(ch: str) -> Script:
    """The script of a letter, by its Unicode name; NONE for what is not a letter."""
    if not ch.isalpha():
        return Script.NONE
    words = unicodedata.name(ch, "").split()
    for word in words[:2]:
        if word in _NAMED:
            return _NAMED[word]
    return Script.OTHER


@lru_cache(maxsize=8192)
def is_wide(ch: str) -> bool:
    return unicodedata.east_asian_width(ch) in "WF"


def classify(text: str) -> Script:
    """The script most of the letters in ``text`` are in, or NONE when there are none."""
    counts: dict[Script, int] = {}
    for ch in text or "":
        s = script_of(ch)
        if s is not Script.NONE:
            counts[s] = counts.get(s, 0) + 1
    return max(counts, key=lambda s: counts[s]) if counts else Script.NONE


def undrawable(lines) -> str | None:
    """The message to show when most of the letters in ``lines`` are in a script spektr cannot draw.

    The Indian scripts do not count: they are written out in Latin letters (see :mod:`indic`).
    """
    other = total = 0
    for line in lines or ():
        for ch in line:
            s = script_of(ch)
            if s is not Script.NONE:
                total += 1
                other += s is Script.OTHER
    return UNDRAWABLE if total and other * 2 > total else None


@lru_cache(maxsize=8192)
def _tidy(ch: str) -> str:
    """What one character becomes: itself, a space, ``?`` for a letter spektr cannot draw, or nothing."""
    cat = unicodedata.category(ch)
    if ch.isspace() or cat == "Cc":
        return " "
    if cat in ("Cf", "Mn", "Me", "Cs", "Co", "Cn"):
        return ""
    if cat == "So" and is_wide(ch):
        return ""
    if script_of(ch) is Script.OTHER:
        return "?"
    return ch


def normalise(text: str, latin: bool = False) -> str:
    """The text composed (NFC), with only characters that take one cell, or a wide one that takes two.

    The Indian scripts become Latin letters (Hindi as Hinglish), always, because they cannot be drawn
    as they are. With ``latin`` set, Russian, Greek, Korean and Japanese kana do too (see
    :mod:`romanise`). Control and bidi characters go, accents that did not compose go, runs of spaces
    become one (an ideographic space is a space), wide symbols such as emoji go, and a letter in a
    script spektr cannot draw becomes ``?``.
    """
    return _normalise(text or "", bool(latin))


@lru_cache(maxsize=4096)
def _normalise(text: str, latin: bool) -> str:
    text = romanise.to_latin(unicodedata.normalize("NFC", text), native=not latin)
    return " ".join("".join(_tidy(ch) for ch in text).split())


@lru_cache(maxsize=8192)
def width(text: str) -> int:
    """How many cells ``text`` takes: one for most characters, two for a wide one."""
    if text.isascii():
        return len(text)
    return sum(2 if is_wide(ch) else 1 for ch in text)


@lru_cache(maxsize=2048)
def layout(text: str) -> np.ndarray:
    """The cells of ``text``: a code each, with a wide character followed by a zero-width space."""
    if text.isascii():
        out = np.frombuffer(text.encode("ascii"), dtype=np.uint8).astype(np.int32)
    else:
        codes: list[int] = []
        for ch in text:
            codes.append(ord(ch))
            if is_wide(ch):
                codes.append(ord(ZWSP))
        out = np.array(codes, dtype=np.int32)
    out.flags.writeable = False
    return out


def clip(text: str, cells: int) -> str:
    """The start of ``text`` that fits in ``cells`` cells, never half of a wide character."""
    if text.isascii():
        return text[:max(0, cells)]
    used = 0
    for i, ch in enumerate(text):
        used += 2 if is_wide(ch) else 1
        if used > cells:
            return text[:i]
    return text


def wrap(text: str, cells: int, rows: int = 3) -> list[str]:
    """Word wrap to ``cells`` cells, at most ``rows`` rows of it.

    A word longer than a row is broken wherever it fits, which is how a line with no spaces
    (Chinese, Japanese) wraps; a wide character is never split from its second cell.
    """
    cells = max(4, int(cells))
    out: list[str] = []
    row = ""
    for word in (text or "").split():
        while width(word) > cells:
            if row:
                out.append(row)
                row = ""
            head = clip(word, cells)
            out.append(head)
            word = word[len(head):]
        if not row:
            row = word
        elif width(row) + 1 + width(word) <= cells:
            row = f"{row} {word}"
        else:
            out.append(row)
            row = word
    if row and len(out) < rows:
        out.append(row)
    return out[:rows]


def put(codes: np.ndarray, cidx: np.ndarray, row: int, col: int, text: str, colours) -> None:
    """Text from ``col`` on one row, a colour per cell, clipped to the grid.

    ``colours`` has one entry per cell, ``width(text)`` of them. The second cell of a wide
    character always takes the colour of the first, so the writer sees one run. A wide
    character cut by an edge of the grid is dropped whole, not drawn in half.
    """
    h, w = codes.shape
    if row < 0 or row >= h or not text:
        return
    cells = layout(text)
    shade = np.asarray(colours, dtype=np.int32)[: len(cells)]
    if len(shade) < len(cells):
        shade = np.concatenate([shade, np.zeros(len(cells) - len(shade), dtype=np.int32)])
    x = np.arange(col, col + len(cells))
    keep = (x >= 0) & (x < w)
    lead = cells != ord(ZWSP)
    if lead.all():
        codes[row, x[keep]] = cells[keep]
        cidx[row, x[keep]] = shade[keep]
        return
    owner = np.maximum.accumulate(np.where(lead, np.arange(len(cells)), 0))
    shade = shade[owner]
    for i in np.flatnonzero(keep):
        pair_lo = owner[i]
        pair_hi = pair_lo + (2 if (pair_lo + 1 < len(cells) and cells[pair_lo + 1] == ord(ZWSP)) else 1)
        if not (keep[pair_lo] and keep[pair_hi - 1]):
            keep[i] = False
    codes[row, x[keep]] = cells[keep]
    cidx[row, x[keep]] = shade[keep]


def centre(codes: np.ndarray, cidx: np.ndarray, row: int, text: str, colours) -> None:
    """One row of text centred in the grid."""
    put(codes, cidx, row, max(0, (codes.shape[1] - width(text)) // 2), text, colours)
