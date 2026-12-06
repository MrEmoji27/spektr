"""The postcard: the picture on screen, shrunk into a banner. Braille, eight dots a cell.

Before 2026-12-03 a postcard drew the mode a second time at the banner's size (48 x 7 on a
maximised window). Eleven modes could not draw that small and fell to the name card; many more
came out as a line or a few specks, since a mode's idea does not fit in seven rows. This takes the
picture the widget just drew instead, at whatever detail it was drawn (plain, double, fine; dots,
text or blocks), and shrinks it: every mode shows what it looks like, it always fits, and it does
not care whether the screen is text or sixel.

2026-12-07, the user: "blurry and all the detail is gone". The first cut summed each cell's light
into half blocks, two pixels a cell, so a thin line became a smear. Now the screen's own dots are
unpacked (a braille cell is 2 x 4 of them; any other glyph lights its cell evenly, a painted
background whole) and shrunk into braille, eight dots a cell: four times the pixels. Each card
dot is lit by its patch of screen dots: a patch holding a line lights it (LINE), a thinly lit
patch (stipple, a halo) by a blue-noise dither of its share of light times GAIN, so the dims keep
their density instead of going solid. A card cell takes the brightest colour under it. The banner
gives the picture the rows the screen's shape asks for (banner.POSTCARD_ROWS).

The picture is wider than tall by less than the card: it is squashed up to SQUASH, and the rows
still too many are cropped, the window gliding to where the light is.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
from rich.style import Style
from rich.text import Text

from ..bluenoise import mask as _blue
from ..render import SPACE, pack_braille
from ..render.palette import mix

BRAILLE = 0x2800
BLOCK = 0x2588
SQUASH = 1.5      # the most a postcard flattens the picture; past that it crops
GAIN = 2.2        # a card dot's share of light, times this, against the dither: thin stipple still shows
CHAIN = 5         # a lit screen dot with this many more touching it in one direction lies on a line
SOLID = 0.5       # a card cell at least this much painted background is a solid block, as on screen
LEVELS = 8        # brightness steps a card cell's colour takes, from its share of light
GLIDE = 0.15      # how far the crop window moves toward the light each frame
TEXT_LIGHT = 0.6  # a cell holding a glyph that is not braille: about this much of it is ink

_POP = np.array([bin(i).count("1") for i in range(256)], dtype=np.float32) / 8.0
# A braille cell's dots: bit -> (row, column) in its 4 x 2.
_BITS = np.zeros((256, 4, 2), dtype=np.float32)
for _v in range(256):
    for _bit, (_r, _c) in enumerate(((0, 0), (1, 0), (2, 0), (0, 1), (1, 1), (2, 1), (3, 0), (3, 1))):
        _BITS[_v, _r, _c] = float((_v >> _bit) & 1)


def light(codes: np.ndarray, bidx: np.ndarray | None = None) -> np.ndarray:
    """How lit each cell is, 0..1: braille by its lit dots, a blank by nothing, any other glyph
    mostly, a painted background (``bidx`` > 0) whole. Steers the crop."""
    codes = np.asarray(codes)
    braille = (codes >= BRAILLE) & (codes <= BRAILLE + 0xFF)
    v = np.where(braille, _POP[np.clip(codes - BRAILLE, 0, 255)], 0.0).astype(np.float32)
    text = ~braille & (codes != SPACE) & (codes != 0)
    v = np.where(text, TEXT_LIGHT, v)
    if bidx is not None:
        v = np.where(np.asarray(bidx) > 0, 1.0, v)
    return v


def _shape(rows_lit=(), cols_lit=(0, 1), cells=()) -> np.ndarray:
    m = np.zeros((4, 2), dtype=np.float32)
    for r in rows_lit:
        m[r, list(cols_lit)] = 1.0
    for r, c in cells:
        m[r, c] = 1.0
    return m


# A glyph's ink as braille dots, for the glyphs modes draw pictures with (blocks, dots, rules).
# 2026-12-07: the JP modes fill the screen with `·` unlit pads and `▆` LEDs; counted as TEXT_LIGHT
# a cell each, the card went solid. Any glyph not here lights its cell evenly at TEXT_LIGHT.
GLYPHS = {
    "█": _shape((0, 1, 2, 3)), "▇": _shape((0, 1, 2, 3)), "▆": _shape((1, 2, 3)), "▅": _shape((1, 2, 3)),
    "▄": _shape((2, 3)), "▃": _shape((2, 3)), "▂": _shape((3,)), "▁": _shape((3,)),
    "▀": _shape((0, 1)), "▔": _shape((0,)), "▌": _shape((0, 1, 2, 3), (0,)), "▐": _shape((0, 1, 2, 3), (1,)),
    "▖": _shape((2, 3), (0,)), "▗": _shape((2, 3), (1,)), "▘": _shape((0, 1), (0,)), "▝": _shape((0, 1), (1,)),
    "░": _shape(cells=((0, 0), (2, 1))), "▒": _shape(cells=((0, 0), (1, 1), (2, 0), (3, 1))),
    "▓": _shape(cells=((0, 0), (0, 1), (1, 1), (2, 0), (2, 1), (3, 1))),
    "·": _shape(cells=((2, 0),)), ".": _shape(cells=((3, 0),)), "∙": _shape(cells=((2, 0),)),
    "•": _shape((1, 2)), "●": _shape((1, 2)), "○": _shape(cells=((1, 0), (1, 1), (2, 0), (2, 1))),
    "■": _shape((1, 2)), "▪": _shape((1, 2)), "◆": _shape((1, 2)),
    "─": _shape((2,)), "━": _shape((1, 2)), "-": _shape((2,)), "_": _shape((3,)), "=": _shape((1, 3)),
    "│": _shape((0, 1, 2, 3), (0,)), "┃": _shape((0, 1, 2, 3)), "|": _shape((0, 1, 2, 3), (0,)),
}
_GLYPH_CODES = {ord(k): v for k, v in GLYPHS.items()}


def dots(codes: np.ndarray, bidx: np.ndarray | None = None, cidx: np.ndarray | None = None,
         weight: np.ndarray | None = None) -> np.ndarray:
    """The screen's dots, (4 rows, 2 columns) a cell, 0..1: a braille cell's own, a known glyph
    (GLYPHS) by its shape, any other glyph lighting its cell evenly at TEXT_LIGHT, a painted
    background lighting it whole. With ``weight`` (0..1 a colour index) a glyph's dots are as
    bright as its colour, so a dim unlit pad stays faint; braille keeps its dots whole."""
    codes = np.asarray(codes)
    rows, cols = codes.shape
    braille = (codes >= BRAILLE) & (codes <= BRAILLE + 0xFF)
    cell = _BITS[np.where(braille, codes - BRAILLE, 0)]                        # (R, C, 4, 2)
    text = ~braille & (codes != SPACE) & (codes != 0)
    if text.any():
        uniq, inv = np.unique(np.where(text, codes, 0), return_inverse=True)
        table = np.stack([_GLYPH_CODES.get(int(u), np.full((4, 2), TEXT_LIGHT, np.float32)) for u in uniq])
        glyph = table[inv.reshape(rows, cols)]
        if weight is not None and cidx is not None:
            wt = np.asarray(weight, dtype=np.float32)
            glyph = glyph * wt[np.clip(np.asarray(cidx), 0, len(wt) - 1)][:, :, None, None]
        cell = np.where(text[:, :, None, None], glyph, cell)
    if bidx is not None:
        cell = np.where((np.asarray(bidx) > 0)[:, :, None, None], np.float32(1.0), cell)
    return cell.transpose(0, 2, 1, 3).reshape(rows * 4, cols * 2)


def weights(hexes) -> np.ndarray:
    """How bright each colour of the palette is, 0..1, against its brightest (a square root, so a
    mid colour is not lost): a glyph in a dim colour lights its dots that much."""
    return _weights(tuple(hexes))


@lru_cache(maxsize=64)
def _weights(hexes: tuple) -> np.ndarray:
    lum = []
    for h in hexes:
        h = str(h).lstrip("#")
        try:
            r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
        except ValueError:
            r = g = b = 1.0
        lum.append(0.2126 * r + 0.7152 * g + 0.0722 * b)
    lum = np.asarray(lum, dtype=np.float32)
    return np.sqrt(lum / max(float(lum.max()), 1e-6)) if lum.size else lum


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


def _edges(n_from: int, n_to: int) -> np.ndarray:
    e = np.linspace(0, n_from, n_to + 1).astype(np.int64)
    e[-1] = n_from
    return e


def chained(on: np.ndarray) -> np.ndarray:
    """The lit dots that lie on a line: CHAIN more lit dots touch on in a row, one column (or one
    row) at a time, slanting at most one dot a step. Stipple is spread out (blue noise) and seldom
    chains that far; a drawn line, even a slanted one, always does."""
    def run(a: np.ndarray) -> np.ndarray:
        # Rightward: a dot whose chain reaches CHAIN columns on. Then back: every dot on that chain.
        reach = a.copy()
        for _ in range(CHAIN):
            near = reach.copy()
            near[1:] |= reach[:-1]
            near[:-1] |= reach[1:]
            reach = a.copy()
            reach[:, :-1] &= near[:, 1:]
            reach[:, -1] = False
        on_line = reach.copy()
        for _ in range(CHAIN):
            near = on_line.copy()
            near[1:] |= on_line[:-1]
            near[:-1] |= on_line[1:]
            on_line[:, 1:] |= near[:, :-1] & a[:, 1:]
        return on_line

    return run(on) | run(on[:, ::-1])[:, ::-1] | run(on.T).T | run(on.T[:, ::-1])[:, ::-1].T


def thumbnail(codes, cidx, bidx, w: int, h: int, top: float = 0.0, weight=None):
    """The picture as a ``w`` x ``h`` card of braille: (codes, colour index), each (h, w)."""
    codes = np.asarray(codes)
    rows, cols = codes.shape
    take = window(rows, cols, w, h)
    y0 = int(round(min(max(0.0, top), rows - take)))
    sl = slice(y0, y0 + take)
    d = dots(codes[sl], None if bidx is None else np.asarray(bidx)[sl], np.asarray(cidx)[sl], weight)
    col = np.asarray(cidx)[sl] if bidx is None else np.where(np.asarray(bidx)[sl] > 0, np.asarray(bidx)[sl],
                                                             np.asarray(cidx)[sl])
    ty, tx = 4 * h, 2 * w
    ey, ex = _edges(d.shape[0], ty), _edges(d.shape[1], tx)
    sy, sx = np.minimum(ey[:-1], d.shape[0] - 1), np.minimum(ex[:-1], d.shape[1] - 1)
    area = np.maximum(1, np.diff(ey))[:, None] * np.maximum(1, np.diff(ex))[None, :]
    share = np.add.reduceat(np.add.reduceat(d, sy, axis=0), sx, axis=1) / area
    line = np.logical_or.reduceat(np.logical_or.reduceat(chained(d >= 0.5), sy, axis=0), sx, axis=1)
    noise = _blue(64)
    rank = noise[np.arange(ty)[:, None] % 64, np.arange(tx)[None, :] % 64]
    lit = line | (np.clip(share * GAIN, 0.0, 1.0) > rank)
    card = pack_braille(lit)
    if bidx is not None:
        painted = np.repeat(np.repeat(np.asarray(bidx)[sl] > 0, 4, axis=0), 2, axis=1).astype(np.float32)
        solid = np.add.reduceat(np.add.reduceat(painted, sy, axis=0), sx, axis=1) / area
        card = np.where(solid.reshape(h, 4, w, 2).mean(axis=(1, 3)) >= SOLID, BLOCK, card)
    # How bright each card cell is: its lines whole, the rest by its share of light.
    glow = np.where(line, 1.0, np.clip(share * GAIN, 0.0, 1.0)).reshape(h, 4, w, 2).max(axis=(1, 3))
    level = np.clip(np.rint(np.sqrt(glow) * (LEVELS - 1)), 1, LEVELS - 1).astype(np.int64)
    # Colour: the brightest under each card cell (the ramp runs dim to bright).
    # Taken over the same patches as the dots, so a dot never lands in a cell without its colour.
    lit_col = np.where(d > 0, np.repeat(np.repeat(np.asarray(col, dtype=np.int32), 4, axis=0), 2, axis=1), -1)
    colour = np.maximum.reduceat(np.maximum.reduceat(lit_col, sy, axis=0), sx, axis=1).reshape(h, 4, w, 2).max(axis=(1, 3))
    return card, colour * LEVELS + level


@lru_cache(maxsize=4096)
def _ink(hexes: tuple, paper: str, index: int, level: int) -> Style:
    """A card cell's colour: the picture's, toward the card's paper as the cell holds less light."""
    hexes_at = hexes[min(max(index, 0), len(hexes) - 1)]
    return Style(color=mix(paper, hexes_at, level / (LEVELS - 1)) if paper else hexes_at)


def to_text(card: np.ndarray, colour: np.ndarray, hexes: list[str], paper: str | None = None) -> list[Text]:
    """Braille rows, each cell in its colour (``thumbnail``'s index and brightness, packed as
    ``index * LEVELS + level``); a cell with no dots is a space on the card."""
    hexes = tuple(hexes)
    out = []
    for y in range(card.shape[0]):
        row = Text(no_wrap=True, overflow="crop")
        for x in range(card.shape[1]):
            code = int(card[y, x])
            if code == BRAILLE or code == SPACE or code == 0:
                row.append(" ")
            else:
                packed = int(colour[y, x])
                row.append(chr(code), _ink(hexes, paper or "", packed // LEVELS, packed % LEVELS))
        out.append(row)
    return out
