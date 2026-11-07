"""Real pixels: the dot modes as a sixel image instead of braille characters.

A braille cell holds 2 x 4 dots drawn by the font: on most fonts they are small, round-ish and set
apart unevenly. Sixel lets spektr paint each dot itself, a crisp square of real pixels on an even
grid, sized from the terminal's own cell size (termcaps.py). Windows Terminal draws sixel since
1.22; so do xterm (with -ti vt340), WezTerm, foot, mlterm, Konsole, iTerm2, mintty and Contour.

Only frames made of braille dots and blanks go out this way (``dots_pixels`` says None otherwise):
text and block characters (readouts, lyrics, meters) cannot be redrawn as pixels without a font,
so those frames stay on the text writer.

The format, in short: ``ESC P 0;0;0 q``, a raster size, colour registers ``#n;2;r;g;b`` (in
percent), then the image six pixel rows at a time ("bands"). In a band each colour gets a line:
``#n`` and one character per column, ``chr(63 + bits)`` where bit k is pixel row k of the six, with
``!count`` for runs; ``$`` returns to the band's start for the next colour, ``-`` goes to the next
band. ``ESC \\`` ends it. Register 0 is the background: with P2 = 0 the terminal fills every pixel
no colour sets with it, so the background is never sent pixel by pixel.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

BRAILLE = 0x2800
_BITS = np.array([1, 2, 4, 8, 16, 32], dtype=np.int32)
# The braille dot each bit lights, as (row, column) in the cell's 4 x 2 grid.
_DOT = ((0, 0), (1, 0), (2, 0), (0, 1), (1, 1), (2, 1), (3, 0), (3, 1))


def _rgb(hexcolour: str) -> tuple[int, int, int]:
    h = hexcolour.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def registers(hexes: list[str], background: str) -> str:
    """Colour register 0 the background, 1.. the ramp, in sixel's percent RGB."""
    out = []
    for i, hx in enumerate([background] + list(hexes)):
        r, g, b = _rgb(hx)
        out.append(f"#{i};2;{r * 100 // 255};{g * 100 // 255};{b * 100 // 255}")
    return "".join(out)


@lru_cache(maxsize=8)
def _spans(n: int, cell: int, per_cell: int) -> tuple[np.ndarray, np.ndarray]:
    """Pixel start and end (exclusive) of each of ``n`` dots along one axis, ``per_cell`` dots to a
    cell of ``cell`` pixels; the last pixel of a slot is the gap when the slot has room for one."""
    k = np.arange(n + 1, dtype=np.int64)
    edge = (k * cell) // per_cell
    start, end = edge[:-1], edge[1:]
    gap = 1 if cell // per_cell >= 2 else 0
    return start, np.maximum(start + 1, end - gap)


def dots_pixels(codes: np.ndarray, cidx: np.ndarray, cell_px: tuple[int, int]):
    """The lit pixels: ``(ys, xs, register)`` (register 1 + ramp index), and the image's height
    and width; None when any cell holds something other than braille or a blank.

    Straight from the lit dots, each expanded to its own block of pixels: no full-size image."""
    rows, cols = codes.shape
    blank = (codes == 32) | (codes == BRAILLE)
    braille = (codes > BRAILLE) & (codes <= BRAILLE + 0xFF)
    if not (blank | braille).all():
        return None
    cw, ch = cell_px
    bits = np.where(braille, codes - BRAILLE, 0).astype(np.int32)
    rr, cc, kk = [], [], []
    for k, (r, c) in enumerate(_DOT):
        on_y, on_x = np.nonzero((bits >> k) & 1)
        rr.append(on_y * 4 + r)
        cc.append(on_x * 2 + c)
        kk.append(cidx[on_y, on_x].astype(np.int32) + 1)
    rr, cc, kk = np.concatenate(rr), np.concatenate(cc), np.concatenate(kk)
    y0, y1 = _spans(rows * 4, ch, 4)
    x0, x1 = _spans(cols * 2, cw, 2)
    hy, hx = int((y1 - y0).max()), int((x1 - x0).max())
    oy = np.arange(hy)[None, :, None]
    ox = np.arange(hx)[None, None, :]
    ys = y0[rr][:, None, None] + oy
    xs = x0[cc][:, None, None] + ox
    ok = (ys < y1[rr][:, None, None]) & (xs < x1[cc][:, None, None])
    ys, xs = np.broadcast_to(ys, ok.shape)[ok], np.broadcast_to(xs, ok.shape)[ok]
    reg = np.broadcast_to(kk[:, None, None], ok.shape)[ok]
    return ys, xs, reg, rows * ch, cols * cw


_CHARS = np.array([chr(63 + v) for v in range(64)], dtype=object)


def _run(n: int, c: str) -> str:
    return f"!{n}{c}" if n > 3 else c * n


def encode(pixels, regs: str) -> str:
    """The sixel image for ``dots_pixels``' lit pixels.

    Sparse: only lit pixels are touched. Each is keyed (band, colour, column) and the six rows of a
    band are summed into its sixel bits with one ``np.unique`` and one ``bincount``; runs are then
    found on those keys, so the cost follows what is drawn, not the size of the window (a dense
    pass over every band was 50 ms a frame at 200x50 for Gonio)."""
    ys, xs, reg, h, w = pixels
    n_bands = (h + 5) // 6
    out = [f'P0;0;0q"1;1;{w};{h}', regs]
    if ys.size == 0:
        out.append("-" * n_bands)
        out.append("\\")
        return "".join(out)
    n_reg = int(reg.max()) + 1
    key = ((ys // 6).astype(np.int64) * n_reg + reg) * w + xs
    uk, inv = np.unique(key, return_inverse=True)
    val = np.bincount(inv, weights=_BITS[ys % 6]).astype(np.int64)
    x = uk % w
    group = uk // w                                # band * n_reg + colour, sorted
    # A run starts where the group changes, the column jumps, or the bits change.
    start = np.ones(uk.size, dtype=bool)
    start[1:] = (group[1:] != group[:-1]) | (x[1:] != x[:-1] + 1) | (val[1:] != val[:-1])
    si = np.flatnonzero(start)
    length = np.diff(np.append(si, uk.size))
    rg, rx, rv = group[si], x[si], val[si]
    # Blank columns before each run: from the group's start (0), or from the last run's end.
    new_group = np.ones(si.size, dtype=bool)
    new_group[1:] = rg[1:] != rg[:-1]
    prev_end = np.zeros(si.size, dtype=np.int64)
    prev_end[1:] = rx[:-1] + length[:-1]
    gap = np.where(new_group, rx, rx - prev_end)
    chars = _CHARS[rv].tolist()
    band_of = (rg // n_reg).tolist()
    colour_of = (rg % n_reg).tolist()
    lines: dict[int, list[str]] = {}
    cur_line: list[str] | None = None
    for j, (g0, gp, n, c) in enumerate(zip(new_group.tolist(), gap.tolist(), length.tolist(), chars)):
        if g0:
            cur_line = [f"#{colour_of[j]}"]
            lines.setdefault(band_of[j], []).append(cur_line)
        if gp:
            cur_line.append(_run(gp, "?"))
        cur_line.append(_run(n, c))
    for b in range(n_bands):
        got = lines.get(b)
        if got:
            out.append("$".join("".join(line) for line in got))
        out.append("-")
    out.append("\\")
    return "".join(out)
