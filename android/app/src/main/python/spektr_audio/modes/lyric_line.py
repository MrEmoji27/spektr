"""Lyric Line: the one line being sung, as big as the screen lets it be."""

from __future__ import annotations

import unicodedata

import numpy as np

from .. import lyrictext as LT
from ..analysis import resample_bands
from ..render import SPACE
from . import Ctx, empty, mode
from .lyrics import (
    _DOT,
    _MESSAGES,
    _MIN_H,
    _MIN_W,
    _gain,
    _latin,
    _put,
    _say,
    _undrawable,
    safe_text,
    wrap,
)

#: Top half, bottom half, both halves: two pixel rows in one cell.
_UPPER, _LOWER, _FULL = "▀", "▄", "█"

#: The pixel font is 3 wide and 5 tall. It is drawn at 3x, 2x and 1x, biggest first.
_SCALES = (3, 2, 1)

#: Most rows of words a big line may take, by scale.
_BIG_ROWS = {3: 2, 2: 2, 1: 3}

#: The plain line wraps to at most this many rows.
_PLAIN_ROWS = 3

#: A letter takes this long to rise into place, and each one starts a little later.
_RISE_S = 0.16
_STAGGER_S = 0.014

#: How far a rising letter starts below its place, in pixel rows per scale step.
_RISE_PIXELS = 3

#: The very first line is simply there.
_SETTLED_S = 10.0

#: The spectrum backdrop: a light shade, in the dimmest part of the ramp, so it never fights the words.
_BACKDROP_GLYPH = "░"
_BACKDROP_LOW, _BACKDROP_RANGE, _BACKDROP_TOP = 0.10, 0.22, 0.34

#: Standard 3x5 pixel font — crisp and readable
_GLYPHS_STANDARD = {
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

#: Bold 3x5 — thicker strokes from patorjk-inspired designs
_GLYPHS_BOLD = {
    "A": ("###", "###", "#.#", "###", "###"),
    "B": ("##.", "###", "##.", "###", "##."),
    "C": ("###", "##.", "##.", "##.", "###"),
    "D": ("##.", "###", "###", "###", "##."),
    "E": ("###", "##.", "###", "##.", "###"),
    "F": ("###", "##.", "###", "##.", "##."),
    "G": ("###", "##.", "#.#", "###", "###"),
    "H": ("###", "###", "###", "###", "###"),
    "I": ("###", ".#.", ".#.", ".#.", "###"),
    "J": ("###", "..#", "..#", "#.#", "###"),
    "K": ("###", "##.", "###", "###", "###"),
    "L": ("##.", "##.", "##.", "##.", "###"),
    "M": ("###", "###", "###", "###", "###"),
    "N": ("###", "###", "###", "###", "###"),
    "O": ("###", "###", "###", "###", "###"),
    "P": ("##.", "###", "###", "##.", "##."),
    "Q": ("###", "###", "###", "###", "..#"),
    "R": ("##.", "###", "###", "###", "###"),
    "S": ("###", "##.", "###", "..#", "###"),
    "T": ("###", ".#.", ".#.", ".#.", ".#."),
    "U": ("###", "###", "###", "###", "###"),
    "V": ("###", "###", "###", "###", ".#."),
    "W": ("###", "###", "###", "###", "###"),
    "X": ("###", "###", ".#.", "###", "###"),
    "Y": ("###", "###", ".#.", ".#.", ".#."),
    "Z": ("###", "..#", ".#.", "##.", "###"),
    "0": ("###", "###", "###", "###", "###"),
    "1": ("###", "###", ".#.", ".#.", "###"),
    "2": ("###", "..#", "###", "##.", "###"),
    "3": ("###", "..#", "###", "..#", "###"),
    "4": ("###", "###", "###", "..#", "..#"),
    "5": ("###", "##.", "###", "..#", "###"),
    "6": ("###", "##.", "###", "###", "###"),
    "7": ("###", "..#", ".#.", ".#.", ".#."),
    "8": ("###", "###", "###", "###", "###"),
    "9": ("###", "###", "###", "..#", "###"),
    ".": ("...", "...", "...", "...", "###"),
    ",": ("...", "...", "...", "###", ".#."),
    "!": ("###", "###", "###", "...", "###"),
    "?": ("###", "..#", "###", "...", "###"),
    "'": ("###", "###", "...", "...", "..."),
    '"': ("###", "###", "...", "...", "..."),
    "-": ("...", "...", "###", "...", "..."),
    ":": ("...", "###", "...", "###", "..."),
    "(": ("###", "##.", "##.", "##.", "###"),
    ")": ("###", "..#", "..#", "..#", "###"),
    "/": ("..#", "..#", ".#.", "##.", "##."),
    " ": ("...", "...", "...", "...", "..."),
}

#: Slant 3x5 — italicized letters, patorjk-inspired
_GLYPHS_SLANT = {
    "A": ("..#", "#.#", ".##", "#.#", "#.."),
    "B": (".##", "#.#", ".##", "#.#", ".##"),
    "C": (".##", "#..", "#..", "#..", ".##"),
    "D": (".##", "#.#", "#.#", "#.#", ".##"),
    "E": (".##", "#..", ".##", "#..", ".##"),
    "F": (".##", "#..", ".##", "#..", "#.."),
    "G": (".##", "#..", "#.#", "#.#", ".##"),
    "H": ("#.#", "#.#", ".##", "#.#", "#.."),
    "I": (".##", "..#", "..#", "..#", ".##"),
    "J": ("..#", "..#", "..#", "#.#", ".#."),
    "K": ("#.#", "#.#", ".##", "#.#", "#.."),
    "L": ("#..", "#..", "#..", "#..", ".##"),
    "M": ("#.#", "###", "###", "#.#", "#.."),
    "N": ("##.", "#.#", "#.#", "#.#", "#.."),
    "O": (".##", "#.#", "#.#", "#.#", ".##"),
    "P": (".##", "#.#", ".##", "#..", "#.."),
    "Q": (".##", "#.#", "#.#", ".##", "..#"),
    "R": (".##", "#.#", ".##", "#.#", "#.."),
    "S": (".##", "#..", ".#.", "..#", ".##"),
    "T": (".##", "..#", "..#", "..#", "..#"),
    "U": ("#.#", "#.#", "#.#", "#.#", ".##"),
    "V": ("#.#", "#.#", "#.#", ".#.", "..#"),
    "W": ("#.#", "#.#", "###", "###", "#.."),
    "X": ("#.#", "#.#", ".#.", "#.#", "#.."),
    "Y": ("#.#", "#.#", ".#.", "..#", ".##"),
    "Z": (".##", "..#", ".#.", "#..", ".##"),
    "0": (".##", "#.#", "#.#", "#.#", ".##"),
    "1": ("..#", ".##", "..#", "..#", ".##"),
    "2": (".##", "..#", ".#.", "#..", ".##"),
    "3": (".##", "..#", ".#.", "..#", ".##"),
    "4": ("#.#", "#.#", ".##", "..#", "..#"),
    "5": (".##", "#..", ".##", "..#", ".##"),
    "6": (".##", "#..", ".##", "#.#", ".##"),
    "7": (".##", "..#", ".#.", ".#.", "..#"),
    "8": (".##", "#.#", ".##", "#.#", ".##"),
    "9": (".##", "#.#", ".##", "..#", ".##"),
    ".": ("...", "...", "...", "...", ".#."),
    ",": ("...", "...", "...", ".#.", "#.."),
    "!": (".#.", ".#.", ".#.", "...", ".#."),
    "?": (".##", "..#", ".#.", "...", ".#."),
    "'": (".#.", ".#.", "...", "...", "..."),
    '"': ("#.#", "#.#", "...", "...", "..."),
    "-": ("...", "...", ".##", "...", "..."),
    ":": ("...", ".#.", "...", ".#.", "..."),
    "(": ("..#", ".#.", ".#.", ".#.", "..#"),
    ")": ("#..", ".#.", ".#.", ".#.", "#.."),
    "/": ("..#", "..#", ".#.", "#..", "#.."),
    " ": ("...", "...", "...", "...", "..."),
}

#: Small 3x5 — compact, minimalist (still 3 chars wide)
_GLYPHS_SMALL = {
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

#: Double 3x5 — thicker, more filled
_GLYPHS_DOUBLE = {
    "A": ("###", "###", "#.#", "###", "###"),
    "B": ("##.", "###", "##.", "###", "##."),
    "C": ("###", "##.", "##.", "##.", "###"),
    "D": ("##.", "###", "###", "###", "##."),
    "E": ("###", "##.", "###", "##.", "###"),
    "F": ("###", "##.", "###", "##.", "##."),
    "G": ("###", "##.", "#.#", "###", "###"),
    "H": ("###", "###", "###", "###", "###"),
    "I": ("###", ".#.", ".#.", ".#.", "###"),
    "J": ("###", "..#", "..#", "#.#", ".#."),
    "K": ("###", "###", "###", "###", "###"),
    "L": ("##.", "##.", "##.", "##.", "###"),
    "M": ("###", "###", "###", "###", "###"),
    "N": ("###", "###", "###", "###", "###"),
    "O": ("###", "###", "###", "###", "###"),
    "P": ("##.", "###", "###", "##.", "##."),
    "Q": ("###", "###", "###", "###", "..#"),
    "R": ("##.", "###", "###", "###", "###"),
    "S": ("###", "##.", ".#.", "..#", "###"),
    "T": ("###", ".#.", ".#.", ".#.", ".#."),
    "U": ("###", "###", "###", "###", "###"),
    "V": ("###", "###", "###", "###", ".#."),
    "W": ("###", "###", "###", "###", "###"),
    "X": ("###", "###", ".#.", "###", "###"),
    "Y": ("###", "###", ".#.", ".#.", ".#."),
    "Z": ("###", "..#", ".#.", "##.", "###"),
    "0": ("###", "###", "###", "###", "###"),
    "1": (".#.", "##.", ".#.", ".#.", "###"),
    "2": ("###", "..#", "###", "##.", "###"),
    "3": ("###", "..#", "###", "..#", "###"),
    "4": ("###", "###", "###", "..#", "..#"),
    "5": ("###", "##.", "###", "..#", "###"),
    "6": ("###", "##.", "###", "###", "###"),
    "7": ("###", "..#", ".#.", ".#.", ".#."),
    "8": ("###", "###", "###", "###", "###"),
    "9": ("###", "###", "###", "..#", "###"),
    ".": ("...", "...", "...", "...", ".#."),
    ",": ("...", "...", "...", ".#.", "#.."),
    "!": (".#.", ".#.", ".#.", "...", ".#."),
    "?": ("###", "..#", ".#.", "...", ".#."),
    "'": (".#.", ".#.", "...", "...", "..."),
    '"': ("#.#", "#.#", "...", "...", "..."),
    "-": ("...", "...", "###", "...", "..."),
    ":": ("...", ".#.", "...", ".#.", "..."),
    "(": (".#.", "#..", "#..", "#..", ".#."),
    ")": (".#.", "..#", "..#", "..#", ".#."),
    "/": ("..#", "..#", ".#.", "#..", "#.."),
    " ": ("...", "...", "...", "...", "..."),
}

#: Outline 3x5 — just borders, hollow letters
_GLYPHS_OUTLINE = {
    "A": (".#.", "#.#", "#.#", "#.#", "#.#"),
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
    "0": (".#.", "#.#", "#.#", "#.#", ".#."),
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

#: Thin 3x5 — minimal strokes, sparse
_GLYPHS_THIN = {
    "A": ("..#", ".#.", "#..", "...", "..."),
    "B": ("#..", "#..", "#..", "#..", "#.."),
    "C": ("..#", ".#.", ".#.", ".#.", "..#"),
    "D": ("#..", "#.#", "#.#", "#.#", "#.."),
    "E": ("#..", "#..", "##.", "#..", "#.."),
    "F": ("#..", "#..", "##.", "#..", "..."),
    "G": ("..#", ".#.", "#.#", "#.#", "..#"),
    "H": ("#.#", "#.#", "###", "#.#", "#.#"),
    "I": (".#.", ".#.", ".#.", ".#.", ".#."),
    "J": ("..#", "..#", "..#", "#.#", ".#."),
    "K": ("#.#", "#..", "##.", "#..", "#.#"),
    "L": ("#..", "#..", "#..", "#..", "###"),
    "M": ("#.#", "###", "#.#", "#..", "#.."),
    "N": ("##.", "#.#", "#.#", "#..", "#.."),
    "O": ("..#", "#.#", "#.#", "#.#", "..#"),
    "P": ("##.", "#.#", "##.", "#..", "..."),
    "Q": ("..#", "#.#", "#.#", ".##", "..#"),
    "R": ("##.", "#.#", "##.", "#.#", "#.#"),
    "S": (".##", "#..", ".#.", "..#", "##."),
    "T": ("###", ".#.", ".#.", ".#.", ".#."),
    "U": ("#.#", "#.#", "#.#", "#.#", ".#."),
    "V": ("#.#", "#.#", "#.#", ".#.", "..#"),
    "W": ("#.#", "#.#", "#.#", "#..", "#.."),
    "X": ("#.#", ".#.", ".#.", ".#.", "#.#"),
    "Y": ("#.#", ".#.", ".#.", ".#.", "..."),
    "Z": ("###", "..#", ".#.", "#..", "###"),
    "0": ("..#", "#.#", "#.#", "#.#", "..#"),
    "1": (".#.", "#..", ".#.", ".#.", "###"),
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
    "-": ("...", "...", ".#.", "...", "..."),
    ":": ("...", ".#.", "...", ".#.", "..."),
    "(": (".#.", "#..", "#..", "#..", ".#."),
    ")": (".#.", "..#", "..#", "..#", ".#."),
    "/": ("..#", "..#", ".#.", "#..", "#.."),
    " ": ("...", "...", "...", "...", "..."),
}

#: Bitmap sets for each font family
_BITMAPS_STANDARD = {
    ch: np.array([[c == "#" for c in row] for row in rows], dtype=bool)
    for ch, rows in _GLYPHS_STANDARD.items()
}

_BITMAPS_BOLD = {
    ch: np.array([[c == "#" for c in row] for row in rows], dtype=bool)
    for ch, rows in _GLYPHS_BOLD.items()
}

_BITMAPS_SLANT = {
    ch: np.array([[c == "#" for c in row] for row in rows], dtype=bool)
    for ch, rows in _GLYPHS_SLANT.items()
}

_BITMAPS_SMALL = {
    ch: np.array([[c == "#" for c in row] for row in rows], dtype=bool)
    for ch, rows in _GLYPHS_SMALL.items()
}

_BITMAPS_DOUBLE = {
    ch: np.array([[c == "#" for c in row] for row in rows], dtype=bool)
    for ch, rows in _GLYPHS_DOUBLE.items()
}

_BITMAPS_OUTLINE = {
    ch: np.array([[c == "#" for c in row] for row in rows], dtype=bool)
    for ch, rows in _GLYPHS_OUTLINE.items()
}

_BITMAPS_THIN = {
    ch: np.array([[c == "#" for c in row] for row in rows], dtype=bool)
    for ch, rows in _GLYPHS_THIN.items()
}

#: Font family to bitmap map
_FONT_BITMAPS = {
    "standard": _BITMAPS_STANDARD,
    "bold": _BITMAPS_BOLD,
    "slant": _BITMAPS_SLANT,
    "small": _BITMAPS_SMALL,
    "double": _BITMAPS_DOUBLE,
    "outline": _BITMAPS_OUTLINE,
    "thin": _BITMAPS_THIN,
}

#: Default glyph and bitmap sets
_GLYPHS = _GLYPHS_STANDARD
_BITMAPS = _BITMAPS_STANDARD

#: Typographic marks that have a plain twin in the font.
_TWINS = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "…": "."})


def bigify(text: str, glyph_set: dict = None) -> str | None:
    """The line in the font's capitals, or ``None`` if any letter is not in it.

    Accents are dropped (``é`` is drawn as ``E``), because a mark needs a row of
    its own the font does not have. Plain text keeps them.
    """
    if glyph_set is None:
        glyph_set = _GLYPHS
    flat = unicodedata.normalize("NFD", text.translate(_TWINS))
    flat = "".join(c for c in flat if not unicodedata.combining(c)).upper()
    flat = " ".join(flat.split())
    if not flat or any(c not in glyph_set for c in flat):
        return None
    return flat


def _rows_needed(scale: int) -> int:
    """Text rows one row of letters takes: five pixel rows, two to a cell."""
    return (5 * scale + 1) // 2


def _fit(text: str, w: int, h: int, bitmaps: dict = None) -> tuple[int, list[str]] | None:
    """The biggest scale at which every word fits, with the words wrapped for it."""
    if bitmaps is None:
        bitmaps = _BITMAPS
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


def _pixels(row: str, scale: int, rise: np.ndarray, bitmaps: dict = None) -> np.ndarray:
    """One row of letters as pixels, each letter lowered by its own ``rise``."""
    if bitmaps is None:
        bitmaps = _BITMAPS
    tall = 5 * scale
    pad = _RISE_PIXELS * scale
    step = 4 * scale
    canvas = np.zeros((tall + pad + (tall + pad) % 2, step * len(row)), dtype=bool)
    for i, ch in enumerate(row):
        glyph = np.kron(bitmaps[ch], np.ones((scale, scale), dtype=bool))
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


def _big(ctx, codes, cidx, scale, rows, progress, synced, age, gain, bitmaps=None) -> None:
    """The line in the pixel font, centred, the sung part lit."""
    if bitmaps is None:
        bitmaps = _BITMAPS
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
            sung = np.clip(progress * total - done - index, 0.0, 1.0)
        else:
            sung = np.ones(n)
        level = np.clip((0.40 + 0.60 * sung) * gain * (0.25 + 0.75 * seen), 0.0, 1.0)
        pix = _pixels(row, scale, rise, bitmaps)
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
            sung = np.clip(progress * total - done - np.arange(n), 0.0, 1.0)
        else:
            sung = np.ones(n)
        level = np.clip((0.40 + 0.60 * sung) * gain * (0.25 + 0.75 * seen), 0.0, 1.0)
        x0 = max(0, (ctx.w - n) // 2)
        _put(codes, cidx, top + r, x0, row, ctx.ramp(level.astype(np.float32)))
        done += n


@mode("Lyric Line", group="lyrics", after="Lyrics",
      blurb="only the line being sung, as big as fits, swept as it is sung")
def lyric_line(ctx: Ctx):
    """One lyric line at a time: block letters if they fit, ordinary type if not."""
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
    refusal = _undrawable(ctx.scratch("now_line_script", dict), lines)
    if refusal:
        return _say(ctx, refusal, track)
    index = int(getattr(view, "index", -1))
    progress = float(getattr(view, "progress", 0.0))
    synced = bool(getattr(view, "synced", False))
    playing = getattr(view, "playing", None)

    st = ctx.scratch("now_line", dict)
    if st.get("index") != index:
        st["age"] = _SETTLED_S if "index" not in st else 0.0
        st["index"] = index
    st["age"] = float(st.get("age", 0.0)) + max(0.0, float(ctx.dt))
    age = st["age"]

    gain = _gain(ctx) * (0.55 if playing is False else 1.0)
    codes, cidx = empty(w, h)
    text = safe_text(lines[index], _latin(ctx)) if 0 <= index < len(lines) else ""

    if not text:
        fill = progress if index >= 0 else 0.0
        if index < 0:
            times = tuple(getattr(view, "times", ()) or ())
            lead = times[0] if times else 0.0
            pos = float(getattr(view, "position", 0.0))
            fill = pos / lead if lead > 0 else 1.0
        _dots(ctx, codes, cidx, h // 2, fill, gain)
    else:
        font = str(getattr(ctx, "lyric_line_font", "standard"))
        bitmaps = _FONT_BITMAPS.get(font)
        glyph_map = {
            "standard": _GLYPHS_STANDARD,
            "bold": _GLYPHS_BOLD,
            "slant": _GLYPHS_SLANT,
            "small": _GLYPHS_SMALL,
            "double": _GLYPHS_DOUBLE,
            "outline": _GLYPHS_OUTLINE,
            "thin": _GLYPHS_THIN,
        }
        big = bigify(text, glyph_map.get(font))
        fit = None
        if font != "plain" and big and bitmaps:
            fit = _fit(big, w, h, bitmaps)
        if fit:
            _big(ctx, codes, cidx, fit[0], fit[1], progress, synced, age, gain, bitmaps)
        else:
            _plain(ctx, codes, cidx, text, progress, synced, age, gain)

    if ctx.backdrop == "spectrum":
        _backdrop(ctx, codes, cidx)
    if playing is False and h >= 8:
        tag = "II paused"
        _put(codes, cidx, h - 1, max(0, (w - len(tag)) // 2), tag,
             ctx.ramp(np.full(len(tag), 0.5, dtype=np.float32)))
    return codes, cidx

