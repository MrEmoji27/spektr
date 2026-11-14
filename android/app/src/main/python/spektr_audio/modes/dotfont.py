"""A 5x7 dot font: words drawn as dots, any size, so they move by a dot and go out as pixels."""
from __future__ import annotations

from functools import lru_cache

import numpy as np

W, H = 5, 7          # a letter, in font pixels
ADVANCE = 6          # letter to letter: the letter and one empty column
LEADING = 10         # row to row: the letter and three empty rows

_ART = {
    "A": (".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "B": ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    "C": (".###.", "#...#", "#....", "#....", "#....", "#...#", ".###."),
    "D": ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    "E": ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    "F": ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
    "G": (".###.", "#...#", "#....", "#.###", "#...#", "#...#", ".###."),
    "H": ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "I": (".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "J": ("..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."),
    "K": ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    "L": ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    "M": ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    "N": ("#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"),
    "O": (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "P": ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    "Q": (".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"),
    "R": ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    "S": (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    "T": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    "U": ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "V": ("#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
    "W": ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
    "X": ("#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"),
    "Y": ("#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."),
    "Z": ("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"),
    "0": (".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."),
    "1": ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "2": (".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"),
    "3": ("####.", "....#", "....#", ".###.", "....#", "....#", "####."),
    "4": ("...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."),
    "5": ("#####", "#....", "####.", "....#", "....#", "#...#", ".###."),
    "6": (".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."),
    "7": ("#####", "....#", "...#.", "..#..", ".#...", ".#...", ".#..."),
    "8": (".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."),
    "9": (".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."),
    ".": (".....", ".....", ".....", ".....", ".....", ".##..", ".##.."),
    ",": (".....", ".....", ".....", ".....", ".##..", "..#..", ".#..."),
    "!": ("..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."),
    "?": (".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."),
    "'": ("..#..", "..#..", ".#...", ".....", ".....", ".....", "....."),
    '"': (".#.#.", ".#.#.", ".#.#.", ".....", ".....", ".....", "....."),
    "-": (".....", ".....", ".....", ".###.", ".....", ".....", "....."),
    ":": (".....", ".##..", ".##..", ".....", ".##..", ".##..", "....."),
    "(": ("...#.", "..#..", ".#...", ".#...", ".#...", "..#..", "...#."),
    ")": (".#...", "..#..", "...#.", "...#.", "...#.", "..#..", ".#..."),
    "/": ("....#", "....#", "...#.", "..#..", ".#...", "#....", "#...."),
    " ": (".....",) * 7,
}

GLYPHS = {ch: np.array([[c == "#" for c in row] for row in rows], dtype=bool) for ch, rows in _ART.items()}


def covers(text: str) -> bool:
    """Whether every character of ``text`` (already in capitals) is in the font."""
    return all(c in GLYPHS for c in text)


@lru_cache(maxsize=256)
def raster(rows: tuple[str, ...], ux: int, uy: int) -> tuple[np.ndarray, np.ndarray, int]:
    """The rows as dots, each font pixel ``ux`` by ``uy`` dots, rows centred on the widest: the lit dots, each dot's letter number (-1 where none; letters count on across rows, spaces too), and the letter count."""
    cols = max((len(r) for r in rows), default=0)
    fw = max(1, cols * ADVANCE - 1)
    fh = max(1, len(rows) * LEADING - (LEADING - H))
    lit = np.zeros((fh, fw), dtype=bool)
    owner = np.full((fh, fw), -1, dtype=np.int32)
    k = 0
    for r, row in enumerate(rows):
        x0 = (cols - len(row)) * ADVANCE // 2
        y0 = r * LEADING
        for i, ch in enumerate(row):
            g = GLYPHS.get(ch)
            if g is not None:
                x = x0 + i * ADVANCE
                lit[y0:y0 + H, x:x + W] = g
                owner[y0:y0 + H, x:x + W] = k
            k += 1
        k += 1
    big = np.repeat(np.repeat(lit, uy, axis=0), ux, axis=1)
    who = np.repeat(np.repeat(owner, uy, axis=0), ux, axis=1)
    return big, who, max(1, k - 1)


def size(rows: tuple[str, ...] | list[str], ux: int, uy: int) -> tuple[int, int]:
    """Dots wide and tall that ``raster`` makes of these rows."""
    cols = max((len(r) for r in rows), default=0)
    return max(1, cols * ADVANCE - 1) * ux, max(1, len(rows) * LEADING - (LEADING - H)) * uy


def box(mask: np.ndarray, r: int) -> np.ndarray:
    """How many lit dots lie within ``r`` of each dot (a square window), as a share 0..1."""
    if r <= 0:
        return mask.astype(np.float32)
    h, w = mask.shape
    pad = np.zeros((h + 2 * r + 1, w + 2 * r + 1), dtype=np.int32)
    pad[r + 1:r + 1 + h, r + 1:r + 1 + w] = mask
    c = pad.cumsum(axis=0).cumsum(axis=1)
    k = 2 * r + 1
    total = c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]
    return (total / float(k * k)).astype(np.float32)


def grow(mask: np.ndarray, r: int) -> np.ndarray:
    """The mask spread by ``r`` dots every way."""
    return box(mask, r) > 0.0 if r > 0 else mask


def shrink(mask: np.ndarray, r: int) -> np.ndarray:
    """The mask eaten back by ``r`` dots every way."""
    return box(mask, r) >= 1.0 - 1e-6 if r > 0 else mask


def rounded(mask: np.ndarray, unit: int) -> np.ndarray:
    """Blocky letters with their corners rounded off, once a font pixel is big enough to have corners."""
    r = unit // 3
    if r < 1:
        return mask
    return box(mask, r) >= 0.4
