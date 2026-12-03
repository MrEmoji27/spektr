"""The postcard: the picture on screen, shrunk into a banner. Half blocks, two colour pixels a cell.

Before 2026-12-03 a postcard drew the mode a second time at the banner's size (48 x 7 on a
maximised window). Eleven modes could not draw that small and fell to the name card; many more
came out as a line or a few specks, since a mode's idea does not fit in seven rows. This takes the
picture the widget just drew instead, at whatever detail it was drawn (plain, double, fine; dots,
text or blocks), and shrinks it: every mode shows what it looks like, it always fits, and it does
not care whether the screen is text or sixel.

How: each cell of the picture counts as light (a braille cell by its lit dots, any other glyph as
mostly lit, a painted background as lit). The light is summed into the thumbnail's pixels, square
ones, two to a cell. The picture is wider than tall by less than the card: it is squashed up to
SQUASH, and the rows still too many are cropped, the window gliding to where the light is.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
from rich.style import Style
from rich.text import Text

from ..render import SPACE
from ..render.palette import mix

BRAILLE = 0x2800
SQUASH = 1.5      # the most a postcard flattens the picture; past that it crops
GAIN = 2.6        # a thumbnail pixel this much brighter than its share of light: sparse modes still show
LEVELS = 8        # brightness steps a pixel takes (colours made once each)
GLIDE = 0.15      # how far the crop window moves toward the light each frame
TEXT_LIGHT = 0.6  # a cell holding a glyph that is not braille: about this much of it is ink

_POP = np.array([bin(i).count("1") for i in range(256)], dtype=np.float32) / 8.0


def light(codes: np.ndarray, bidx: np.ndarray | None = None) -> np.ndarray:
    """How lit each cell is, 0..1: braille by its dots, a blank by nothing, any other glyph mostly,
    a painted background (``bidx`` > 0) whole."""
    codes = np.asarray(codes)
    braille = (codes >= BRAILLE) & (codes <= BRAILLE + 0xFF)
    v = np.where(braille, _POP[np.clip(codes - BRAILLE, 0, 255)], 0.0).astype(np.float32)
    text = ~braille & (codes != SPACE) & (codes != 0)
    v = np.where(text, TEXT_LIGHT, v)
    if bidx is not None:
        v = np.where(np.asarray(bidx) > 0, 1.0, v)
    return v


def window(rows: int, cols: int, w: int, h: int) -> int:
    """How many of the picture's rows a ``w`` x ``h`` card shows: square pixels need ``h * cols / w``
    (a cell is twice as tall as wide); up to SQUASH times that by flattening."""
    return int(min(rows, max(1, round(h * cols / max(1, w) * SQUASH))))


def crop_top(v: np.ndarray, take: int, was: float | None) -> float:
    """Where the crop window starts: glides from ``was`` toward the run of rows holding the most light."""
    rows = v.shape[0]
    if take >= rows:
        return 0.0
    per_row = v.sum(axis=1)
    run = np.convolve(per_row, np.ones(take, dtype=np.float32), mode="valid")
    best = float(np.argmax(run)) if run.max() > 0 else (rows - take) / 2.0
    if was is None:
        return best
    return was + (best - was) * GLIDE


def thumbnail(codes, cidx, bidx, w: int, h: int, top: float = 0.0):
    """The picture as ``h`` rows of ``w`` cells of two pixels: (brightness, colour index), each (2h, w)."""
    v = light(codes, bidx)
    col = np.where(np.asarray(bidx) > 0, bidx, cidx) if bidx is not None else np.asarray(cidx)
    rows, cols = v.shape
    take = window(rows, cols, w, h)
    y0 = int(round(min(max(0.0, top), rows - take)))
    v, col = v[y0:y0 + take], col[y0:y0 + take]
    ry = np.linspace(0, take, 2 * h + 1).astype(np.int64)
    rx = np.linspace(0, cols, w + 1).astype(np.int64)
    ry[-1], rx[-1] = take, cols
    ry0, rx0 = np.minimum(ry[:-1], take - 1), np.minimum(rx[:-1], cols - 1)
    sums = np.add.reduceat(np.add.reduceat(v, ry0, axis=0), rx0, axis=1)
    area = np.maximum(1, np.diff(ry))[:, None] * np.maximum(1, np.diff(rx))[None, :]
    bright = np.clip(sums / area * GAIN, 0.0, 1.0)
    lit_col = np.where(v > 0, col, -1)
    colour = np.maximum.reduceat(np.maximum.reduceat(lit_col, ry0, axis=0), rx0, axis=1)
    return bright, colour


@lru_cache(maxsize=4096)
def _shade(hexes: tuple, paper: str, index: int, level: int) -> str:
    return mix(paper, hexes[min(max(index, 0), len(hexes) - 1)], level / (LEVELS - 1))


@lru_cache(maxsize=8192)
def _cell(top: str, bottom: str) -> Style:
    return Style(color=top, bgcolor=bottom)


def to_text(bright: np.ndarray, colour: np.ndarray, hexes: list[str], paper: str) -> list[Text]:
    """Half-block rows: the upper pixel in the glyph's colour, the lower in the cell's background."""
    hexes = tuple(hexes)
    level = np.rint(bright * (LEVELS - 1)).astype(np.int64)
    out = []
    for y in range(0, bright.shape[0] - 1, 2):
        row = Text(no_wrap=True, overflow="crop")
        for x in range(bright.shape[1]):
            a, b = int(level[y, x]), int(level[y + 1, x])
            if a == 0 and b == 0:
                row.append(" ")
                continue
            top = _shade(hexes, paper, int(colour[y, x]), a) if a else paper
            bottom = _shade(hexes, paper, int(colour[y + 1, x]), b) if b else paper
            row.append("▀", _cell(top, bottom))
        out.append(row)
    return out
