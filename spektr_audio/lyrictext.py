"""Lyric text for a grid of cells: width, wrapping and drawing, for the scripts spektr can draw."""
from __future__ import annotations

import unicodedata
from enum import Enum
from functools import lru_cache

import numpy as np

from . import romanise

#: A wide character fills its own cell and this one, which a terminal draws as nothing.
ZWSP = "\u200b"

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


@lru_cache(maxsize=4096)
def term_width(text: str) -> int:
    """How many cells a terminal moves for ``text`` printed whole, for the scripts it shapes:
    every code point but the marks that sit on another letter (Mn, Me) and the joiners (Cf), two
    for a wide one. A vowel sign that takes room of its own (Mc: ा ि ी) is a cell of its own.
    Measured in Windows Terminal 2026-11-24 by asking it where the cursor landed: right on 35 of
    39 lines in 17 scripts, never more than a cell out (a conjunct like क्य is one cell fewer, and
    WT measures by the font's glyphs, so no rule is exact). ``clusters`` counted 2-5 too few on a
    Hindi line."""
    n = 0
    for ch in text or "":
        cat = unicodedata.category(ch)
        if cat in ("Mn", "Me", "Cf"):
            continue
        n += 2 if is_wide(ch) else 1
    return n


@lru_cache(maxsize=1)
def _wide_table() -> np.ndarray:
    """Which code points below U+10000 are wide, one bool each (built once, about 30 ms)."""
    return np.fromiter((unicodedata.east_asian_width(chr(c)) in "WF" for c in range(0x10000)),
                       dtype=bool, count=0x10000)


def mend_wide(codes: np.ndarray) -> np.ndarray:
    """``codes`` with every wide character that lost its partner cell, and every partner that lost
    its character, made a space. A wide glyph without its partner pushes the rest of its row one
    cell right on the terminal, and what the writer thinks is on screen is then wrong: letters
    stay behind for seconds (the stray kana of 2026-11-21, from the morph moving cells one by one).
    Frames with no wide character come back untouched, at the cost of one compare."""
    c = np.asarray(codes)
    if c.ndim != 2 or c.size == 0:
        return codes
    maybe = (c >= 0x1100) & ((c < 0x2800) | (c >= 0x2E80))      # braille and blocks are never wide
    if not maybe.any():
        return codes
    small = np.where(c < 0x10000, c, 0).astype(np.intp)
    wide = _wide_table()[small] & maybe
    wide |= (c >= 0x20000) & (c < 0x40000)
    zw = c == 0x200B
    paired = np.zeros_like(wide)
    paired[:, :-1] = wide[:, :-1] & zw[:, 1:]
    lone_wide = wide & ~paired
    lone_zw = zw.copy()
    lone_zw[:, 1:] &= ~paired[:, :-1]
    bad = lone_wide | lone_zw
    if not bad.any():
        return codes
    out = c.copy()
    out[bad] = 0x20
    return out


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
    as they are. With ``latin`` set, Russian, Greek, Korean and Japanese do too, kanji read from a
    word list when the line has kana (see :mod:`romanise` and :mod:`kanji`). Control and bidi characters go, accents that did not compose go, runs of spaces
    become one (an ideographic space is a space), wide symbols such as emoji go, and a letter in a
    script spektr cannot draw becomes ``?``.
    """
    return _normalise(text or "", bool(latin))


@lru_cache(maxsize=512)
def _normalise(text: str, latin: bool) -> str:
    text = romanise.to_latin(unicodedata.normalize("NFC", text), native=not latin, kanji=latin)
    return " ".join("".join(_tidy(ch) for ch in text).split())


@lru_cache(maxsize=2048)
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


# ── Native script (Android first) ────────────────────────────────────────────
#
# The grid holds one code point a cell, and many of the world's scripts do not fit that: a conjunct
# is three code points drawn as one shape, a vowel sign typed after its consonant is drawn before
# it, Arabic letters join and run right to left. So the Indian scripts are written in Latin letters
# (``normalise``) and the rest get a message. Where the renderer can shape a whole line itself
# (the Android app, ``lyric_script`` "native"), the lyric modes hand it the line as text instead and
# leave its cells empty. These helpers lay that text out: where a cluster ends, about how many cells
# a line takes, where to wrap it.

#: The virama of each Indian script: it joins the consonant after it into the same shape.
_VIRAMAS = frozenset("्্੍્୍்్್്")
_JOINERS = frozenset("‌‍")

#: About how many cells one cluster of an Indian script takes, drawn at the grid's row height.
#: An estimate for wrapping only: the renderer measures the real line and narrows it if it must.
NATIVE_CELLS = 1.6


#: Left out of native drawing on purpose: the user said no to Hebrew (see the code notes).
_NOT_NATIVE = ("HEBREW",)


@lru_cache(maxsize=4096)
def _native_letter(ch: str) -> bool:
    """A letter the grid cannot draw but a shaping renderer can: the Indian scripts and every other
    script spektr has no cells for (Arabic, Persian, Urdu, Thai, Lao, Khmer, Burmese, Sinhala,
    Tibetan, Georgian, Armenian, Ethiopic...). Latin, Cyrillic, Greek and CJK stay on the grid."""
    kind = script_of(ch)
    if kind is Script.INDIC:
        return True
    return kind is Script.OTHER and unicodedata.name(ch, "").split(" ")[0] not in _NOT_NATIVE


def has_native(text: str) -> bool:
    """Whether ``text`` has letters only a shaping renderer can draw (``_native_letter``)."""
    return any(_native_letter(ch) for ch in text or "")


def own_script_share(lines) -> float:
    """The share of the letters in ``lines`` in a script other than Latin (Hebrew left out, as in
    ``_NOT_NATIVE``): high for a song written in its own letters, Japanese, Russian, Arabic or
    Malayalam alike; low for a romanised copy."""
    own = total = 0
    for line in lines or ():
        for ch in line:
            kind = script_of(ch)
            if kind is not Script.NONE:
                total += 1
                own += kind is not Script.LATIN and unicodedata.name(ch, "").split(" ")[0] not in _NOT_NATIVE
    return own / total if total else 0.0


def native_share(lines) -> float:
    """The share of the letters in ``lines`` that only a shaping renderer can draw."""
    native = total = 0
    for line in lines or ():
        for ch in line:
            if script_of(ch) is not Script.NONE:
                total += 1
                native += _native_letter(ch)
    return native / total if total else 0.0


@lru_cache(maxsize=4096)
def native_text(text: str) -> str:
    """The line as a shaping renderer gets it: composed, controls out, joiners kept, spaces single."""
    out = []
    for ch in unicodedata.normalize("NFC", text or ""):
        cat = unicodedata.category(ch)
        if ch in _JOINERS:
            out.append(ch)
        elif ch.isspace() or cat == "Cc":
            out.append(" ")
        elif cat in ("Cf", "Cs", "Co", "Cn") or (cat == "So" and is_wide(ch)):
            continue
        else:
            out.append(ch)
    return " ".join("".join(out).split())


def clusters(text: str) -> list[str]:
    """``text`` cut where a reader would see one letter end: a base, its marks and joiners, and
    any consonant a virama ties on (android LyricOverlay.clusterEnd cuts by the same rule). The karaoke sweep moves a cluster at a time, never inside one."""
    out: list[str] = []
    for ch in text or "":
        if out:
            prev = out[-1][-1]
            cat = unicodedata.category(ch)
            if (cat in ("Mn", "Mc", "Me") or ch in _JOINERS
                    or (prev in _VIRAMAS and _native_letter(ch))):
                out[-1] += ch
                continue
        out.append(ch)
    return out


def native_width(text: str) -> int:
    """About how many cells ``text`` takes in the renderer's font (``NATIVE_CELLS`` a cluster)."""
    cells = 0.0
    for c in clusters(text):
        cells += NATIVE_CELLS if has_native(c) else (2 if is_wide(c[0]) else 1)
    return int(np.ceil(cells))


def native_wrap(text: str, cells: int, rows: int = 3) -> list[str]:
    """Word wrap by ``native_width``, at most ``rows`` rows; the last row keeps the rest."""
    lines: list[str] = []
    line = ""
    for word in text.split():
        trial = f"{line} {word}" if line else word
        if line and native_width(trial) > cells and len(lines) < rows - 1:
            lines.append(line)
            line = word
        else:
            line = trial
    if line:
        lines.append(line)
    return lines


def native_progress(text: str, frac: float) -> int:
    """How many clusters of ``text`` are sung at ``frac`` of the way through it, whole ones only."""
    n = len(clusters(text))
    return int(np.floor(min(1.0, max(0.0, float(frac))) * n + 1e-9))


#: Unicode blocks by the language spektr names a song for (``language``). Japanese is kana; a
#: song of kanji alone is Chinese. Order matters only for ties.
_BLOCKS = (
    ("ja", ((0x3040, 0x30FF), (0x31F0, 0x31FF), (0xFF66, 0xFF9F))),
    ("ko", ((0xAC00, 0xD7AF), (0x1100, 0x11FF), (0x3130, 0x318F))),
    ("zh", ((0x4E00, 0x9FFF), (0x3400, 0x4DBF))),
    ("hi", ((0x0900, 0x097F),)),
    ("bn", ((0x0980, 0x09FF),)),
    ("pa", ((0x0A00, 0x0A7F),)),
    ("gu", ((0x0A80, 0x0AFF),)),
    ("ta", ((0x0B80, 0x0BFF),)),
    ("te", ((0x0C00, 0x0C7F),)),
    ("kn", ((0x0C80, 0x0CFF),)),
    ("ml", ((0x0D00, 0x0D7F),)),
    ("th", ((0x0E00, 0x0E7F),)),
    ("ar", ((0x0600, 0x06FF), (0x0750, 0x077F))),
    ("ru", ((0x0400, 0x04FF),)),
    ("el", ((0x0370, 0x03FF),)),
)


def language(lines, title: str = "") -> str:
    """The song's language as its letters tell it, a short code ("ja", "hi", "ml", "ru"...), or ""
    for Latin letters (English, or a song written romanised). The words decide; the title only when
    the words say nothing (no lyrics yet). A kanji song with any kana is Japanese."""
    def count(texts) -> dict:
        seen: dict = {}
        latin = 0
        for text in texts:
            for ch in text or "":
                cp = ord(ch)
                if ch.isascii():
                    latin += ch.isalpha()
                    continue
                for code, ranges in _BLOCKS:
                    if any(lo <= cp <= hi for lo, hi in ranges):
                        seen[code] = seen.get(code, 0) + 1
                        break
        return seen, latin

    for texts in (list(lines or ()), [title]):
        seen, latin = count(texts)
        own = sum(seen.values())
        if own == 0 and latin == 0:
            continue                      # nothing to read here: ask the title
        if own == 0 or own < latin * 0.5:
            return ""
        if seen.get("ja") and seen.get("zh"):
            return "ja"
        return max(seen, key=seen.get)
    return ""
