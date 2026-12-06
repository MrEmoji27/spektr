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
ZOOM = 2.0        # the most the card closes in on where the picture is
KEEP = 0.97       # how slowly the card forgets where the picture was, a card frame
MASS = 0.01       # light this share of the whole, at each edge, is left out of the frame

_POP = np.array([bin(i).count("1") for i in range(256)], dtype=np.float32) / 8.0
# A braille cell's dots: bit -> (row, column) in its 4 x 2.
_BITS = np.zeros((256, 4, 2), dtype=np.float32)
for _v in range(256):
    for _bit, (_r, _c) in enumerate(((0, 0), (1, 0), (2, 0), (0, 1), (1, 1), (2, 1), (3, 0), (3, 1))):
        _BITS[_v, _r, _c] = float((_v >> _bit) & 1)


def light(codes: np.ndarray, bidx: np.ndarray | None = None) -> np.ndarray:
    """How lit each cell is, 0..1: braille by its lit dots, a blank by nothing, any other glyph
    mostly, a painted background (``bidx`` > 0) whole. Steers the frame: a pad counts here, as
    it marks where the mode's face is, though it draws no dot."""
    codes = np.asarray(codes)
    braille = (codes >= BRAILLE) & (codes <= BRAILLE + 0xFF)
    v = np.where(braille, _POP[np.clip(codes - BRAILLE, 0, 255)], 0.0).astype(np.float32)
    text = ~braille & (codes != SPACE) & (codes != 0)          # pads too: they mark the face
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
# PADS are a panel's unlit cells (JP Bars' `·`, LED Wall's `░`): shrunk, a grid of them is noise.
PADS = "·.∙░"
_PAD_CODES = np.array([ord(c) for c in PADS])
GLYPHS = {
    "█": _shape((0, 1, 2, 3)), "▇": _shape((0, 1, 2, 3)), "▆": _shape((1, 2, 3)), "▅": _shape((1, 2, 3)),
    "▄": _shape((2, 3)), "▃": _shape((2, 3)), "▂": _shape((3,)), "▁": _shape((3,)),
    "▀": _shape((0, 1)), "▔": _shape((0,)), "▌": _shape((0, 1, 2, 3), (0,)), "▐": _shape((0, 1, 2, 3), (1,)),
    "▖": _shape((2, 3), (0,)), "▗": _shape((2, 3), (1,)), "▘": _shape((0, 1), (0,)), "▝": _shape((0, 1), (1,)),
"▒": _shape(cells=((0, 0), (1, 1), (2, 0), (3, 1))),
    "▓": _shape(cells=((0, 0), (0, 1), (1, 1), (2, 0), (2, 1), (3, 1))),
    "•": _shape((1, 2)), "●": _shape((1, 2)), "○": _shape(cells=((1, 0), (1, 1), (2, 0), (2, 1))),
    "■": _shape((1, 2)), "▪": _shape((1, 2)), "◆": _shape((1, 2)),
    "─": _shape((2,)), "━": _shape((1, 2)), "-": _shape((2,)), "_": _shape((3,)), "=": _shape((1, 3)),
    "│": _shape((0, 1, 2, 3), (0,)), "┃": _shape((0, 1, 2, 3)), "|": _shape((0, 1, 2, 3), (0,)),
}
_GLYPH_CODES = {ord(k): v for k, v in GLYPHS.items()}


def dots(codes: np.ndarray, bidx: np.ndarray | None = None) -> np.ndarray:
    """The screen's dots, (4 rows, 2 columns) a cell, 0..1: a braille cell's own, a known glyph
    (GLYPHS) by its shape, a pad (PADS) by none, any other glyph lighting its cell evenly at
    TEXT_LIGHT, a painted background lighting it whole."""
    codes = np.asarray(codes)
    rows, cols = codes.shape
    braille = (codes >= BRAILLE) & (codes <= BRAILLE + 0xFF)
    cell = _BITS[np.where(braille, codes - BRAILLE, 0)]                        # (R, C, 4, 2)
    text = ~braille & (codes != SPACE) & (codes != 0) & ~np.isin(codes, _PAD_CODES)
    if text.any():
        uniq, inv = np.unique(np.where(text, codes, 0), return_inverse=True)
        table = np.stack([_GLYPH_CODES.get(int(u), np.full((4, 2), TEXT_LIGHT, np.float32)) for u in uniq])
        glyph = table[inv.reshape(rows, cols)]
        cell = np.where(text[:, :, None, None], glyph, cell)
    if bidx is not None:
        cell = np.where((np.asarray(bidx) > 0)[:, :, None, None], np.float32(1.0), cell)
    return cell.transpose(0, 2, 1, 3).reshape(rows * 4, cols * 2)


def frame(rows: int, cols: int, w: int, h: int, seen=None, was=None) -> tuple:
    """The part of the picture a ``w`` x ``h`` card shows: (top, left, rows, cols), floats.

    ``seen`` is (light by row, light by column), the picture's light remembered over time
    (`remember`). The frame closes in, up to ZOOM, on where that light is, leaving out MASS of it
    at each edge (a corner label must not hold the frame open). Square pixels need ``h / w`` rows
    a column (a cell is twice as tall as wide); up to SQUASH times that by flattening. ``was``, the
    last frame, glides toward the new one by GLIDE."""
    lo_y, hi_y, lo_x, hi_x = 0.0, float(rows), 0.0, float(cols)
    if seen is not None and float(seen[0].sum()) > 0:
        lo_y, hi_y = _span(seen[0])
        lo_x, hi_x = _span(seen[1])
        pad_y, pad_x = (hi_y - lo_y) * 0.08 + 1, (hi_x - lo_x) * 0.04 + 2
        lo_y, hi_y, lo_x, hi_x = lo_y - pad_y, hi_y + pad_y, lo_x - pad_x, hi_x + pad_x
    aspect = h / max(1, w)
    rx = min(float(cols), max(hi_x - lo_x, cols / ZOOM, (hi_y - lo_y) / (aspect * SQUASH)))
    ry = min(float(rows), max(hi_y - lo_y, rx * aspect), rx * aspect * SQUASH)
    if seen is None:
        cy = ry / 2.0                     # nothing seen: from the top
    else:
        cy = (lo_y + hi_y) / 2.0
    top = min(max(0.0, cy - ry / 2.0), rows - ry)
    left = min(max(0.0, (lo_x + hi_x) / 2.0 - rx / 2.0), cols - rx)
    new = (top, left, ry, rx)
    if was is None:
        return new
    return tuple(a + (b - a) * GLIDE for a, b in zip(was, new))


def _span(mass: np.ndarray) -> tuple[float, float]:
    """Where a run of light starts and ends, leaving out MASS of it at each end."""
    c = np.cumsum(mass, dtype=np.float64)
    total = c[-1]
    return float(np.searchsorted(c, total * MASS)), float(np.searchsorted(c, total * (1 - MASS)) + 1)


def remember(v: np.ndarray, seen=None) -> tuple:
    """The picture's light by row and by column, held: a new peak at once, an old one fading by
    KEEP a call. So the frame follows where the picture lives, not where it is this instant."""
    now = (v.sum(axis=1), v.sum(axis=0))
    if seen is None or seen[0].shape != now[0].shape or seen[1].shape != now[1].shape:
        return now
    return tuple(np.maximum(a * KEEP, b) for a, b in zip(seen, now))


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


def thumbnail(codes, cidx, bidx, w: int, h: int, box=None):
    """The picture as a ``w`` x ``h`` card of braille: (codes, colour index), each (h, w). ``box``
    is the part shown, (top, left, rows, cols) from `frame`; None: `frame` with nothing seen."""
    codes = np.asarray(codes)
    rows, cols = codes.shape
    top, left, ry, rx = frame(rows, cols, w, h) if box is None else box
    y0 = int(round(min(max(0.0, top), rows - 1)))
    x0 = int(round(min(max(0.0, left), cols - 1)))
    sl = (slice(y0, min(rows, y0 + max(1, int(round(ry))))), slice(x0, min(cols, x0 + max(1, int(round(rx))))))
    d = dots(codes[sl], None if bidx is None else np.asarray(bidx)[sl])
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
    # Pads: one faint dot a card cell, in a fixed spot, where the patch holds a pad. A regular
    # grid reads as the panel; dithered, the same pads read as noise.
    pads = np.repeat(np.repeat(np.isin(codes[sl], _PAD_CODES), 4, axis=0), 2, axis=1).astype(np.float32)
    pad = np.add.reduceat(np.add.reduceat(pads, sy, axis=0), sx, axis=1) > 0
    grid = (np.arange(ty)[:, None] % 4 == 2) & (np.arange(tx)[None, :] % 2 == 0)
    only_pad = (pad & grid & ~lit).reshape(h, 4, w, 2).any(axis=(1, 3)) & ~lit.reshape(h, 4, w, 2).any(axis=(1, 3))
    lit = lit | (pad & grid & np.repeat(np.repeat(only_pad, 4, axis=0), 2, axis=1))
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
    if only_pad.any():
        pad_col = np.where(pads > 0, np.repeat(np.repeat(np.asarray(cidx, dtype=np.int32)[sl], 4, axis=0), 2, axis=1), -1)
        pad_col = np.maximum.reduceat(np.maximum.reduceat(pad_col, sy, axis=0), sx, axis=1).reshape(h, 4, w, 2).max(axis=(1, 3))
        colour = np.where(only_pad, pad_col, colour)
        level = np.where(only_pad, 1, level)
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
