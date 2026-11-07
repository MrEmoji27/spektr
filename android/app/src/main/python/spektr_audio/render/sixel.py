"""Real pixels: the dot modes as a sixel image instead of braille characters.

A braille cell holds 2 x 4 dots drawn by the font: on most fonts they are small, round-ish and set
apart unevenly. Sixel lets spektr paint each dot itself, a crisp square of real pixels on an even
grid, sized from the terminal's own cell size (termcaps.py). Windows Terminal draws sixel since
1.22; so do xterm (with -ti vt340), WezTerm, foot, mlterm, Konsole, iTerm2, mintty and Contour.

Only frames made of braille dots and blanks go out this way (``image`` says None otherwise):
text and block characters (readouts, lyrics, meters) cannot be redrawn as pixels without a font,
so those frames stay on the text writer.

Double detail: a cell is some 10 x 20 real pixels, and braille spends them on 2 x 4 dots. So when
pixels are on, the widget draws a dot mode on a grid twice as wide and twice as tall (``scale`` 2)
and each cell of the screen carries 4 x 8 dots. Where such a frame has to go out as text after all
(a banner over it, the last row), ``halve`` folds it back to one braille cell per cell.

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
    cell of ``cell`` pixels. The last pixel of a slot is a gap when the slot is 3 pixels or more;
    smaller dots touch (a 1-pixel dot and a 1-pixel gap reads as noise, not as a dot)."""
    k = np.arange(n + 1, dtype=np.int64)
    edge = (k * cell) // per_cell
    start, end = edge[:-1], edge[1:]
    gap = 1 if cell // per_cell >= 3 else 0
    return start, np.maximum(start + 1, end - gap)


_DOT_R = np.array([r for r, _ in _DOT], dtype=np.int64)
_DOT_C = np.array([c for _, c in _DOT], dtype=np.int64)


def _lit_dots(codes: np.ndarray, cidx: np.ndarray):
    """Every lit dot as (dot row, dot column, register); None when a cell holds something other
    than braille or a blank."""
    blank = (codes == 32) | (codes == BRAILLE)
    braille = (codes > BRAILLE) & (codes <= BRAILLE + 0xFF)
    if not (blank | braille).all():
        return None
    bits = np.where(braille, codes - BRAILLE, 0).astype(np.uint8)
    y, x, k = np.nonzero(np.unpackbits(bits[:, :, None], axis=2, bitorder="little"))
    return y * 4 + _DOT_R[k], x * 2 + _DOT_C[k], cidx[y, x].astype(np.int64) + 1


@lru_cache(maxsize=8)
def _row_bands(n_rows: int, cell: int, per_cell: int):
    """For each dot row, the sixel bands its pixels fall in and its bits there: two (n_rows, K)
    arrays, K the most bands one dot row spans, bits 0 where a row spans fewer."""
    y0, y1 = _spans(n_rows, cell, per_cell)
    first, last = y0 // 6, (y1 - 1) // 6
    k = int((last - first).max()) + 1
    band = first[:, None] + np.arange(k)[None, :]
    bits = np.zeros((n_rows, k), dtype=np.int64)
    for j in range(k):
        lo = np.maximum(y0, band[:, j] * 6)
        hi = np.minimum(y1, band[:, j] * 6 + 6)
        n = np.maximum(hi - lo, 0)
        bits[:, j] = ((1 << n) - 1) << (lo - band[:, j] * 6) * (n > 0)
    return band, bits


_POW = 10 ** np.arange(4, -1, -1, dtype=np.int64)       # 10000 .. 1: five digits are plenty


def _ndigits(n: np.ndarray) -> np.ndarray:
    return 1 + (n >= 10) + (n >= 100) + (n >= 1000) + (n >= 10000)


_RUN, _LIT, _NUM = 0, 1, 2      # token kinds: a sixel run, plain bytes, "#" and a colour number


def _bytes(count: np.ndarray, char: np.ndarray, kind: np.ndarray) -> np.ndarray:
    """Tokens as bytes. A run is ``count`` times ``char``, or ``!count`` and ``char`` past three;
    a plain token is ``count`` times ``char``, never shortened; a number is ``#count``.

    Every token is first laid down as its last byte repeated to its length (one ``np.repeat``),
    then the few with a number get their "!" or "#" and digits written over the front."""
    nd = _ndigits(count)
    numbered = (kind == _NUM) | ((kind == _RUN) & (count > 3))
    length = np.where(numbered, nd + (kind == _RUN) + 1, count)
    buf = np.repeat(char, length)
    start = np.cumsum(length) - length
    at, n, d = start[numbered], count[numbered], nd[numbered]
    buf[at] = np.where(kind[numbered] == _NUM, ord("#"), ord("!"))
    # The digits, all five places at once; a number's own places are its last ``d``.
    place = np.arange(5)[None, :]
    mine = place >= (5 - d)[:, None]
    digit = (n[:, None] // _POW[None, :]) % 10
    buf[(at[:, None] + 1 + place - (5 - d)[:, None])[mine]] = (ord("0") + digit[mine])
    return buf


try:  # the encoder in C (render/_sixel.c), 10x and more faster; the numpy one below is the fallback
    from ._sixel import encode as _c_encode
except ImportError:  # pragma: no cover - a build without the C extension
    _c_encode = None


def image(codes: np.ndarray, cidx: np.ndarray, cell_px: tuple[int, int], regs: str,
          scale: int = 1) -> str | None:
    """The sixel image of a dot frame, or None when it holds anything but braille and blanks
    (``image_numpy`` says how; this hands the work to the C encoder when it is built)."""
    if _c_encode is None:
        return image_numpy(codes, cidx, cell_px, regs, scale)
    if not is_dots(codes):
        return None
    rows, cols = codes.shape
    cw, ch = cell_px
    h, w = rows * ch // scale, cols * cw // scale
    y0, y1 = _spans(rows * 4, ch, 4 * scale)
    x0, x1 = _spans(cols * 2, cw, 2 * scale)
    body = _c_encode(np.ascontiguousarray(codes), np.ascontiguousarray(cidx), y0, y1, x0, x1, h, w)
    return f'\x1bP0;0;0q"1;1;{w};{h}' + regs + body.decode("ascii") + "\x1b\\"


def image_numpy(codes: np.ndarray, cidx: np.ndarray, cell_px: tuple[int, int], regs: str,
                scale: int = 1) -> str | None:
    """The sixel image of a dot frame, or None when it holds anything but braille and blanks.

    ``cell_px`` is the terminal's cell in pixels; ``scale`` 2 means the frame is at double detail,
    two of its rows and columns to a cell (so both must divide by it). ``regs`` is ``registers``.

    The work follows the lit dots, never the window's pixels, and has no Python loop over them.
    Within one band every pixel column of a dot is the same, so each lit dot becomes an entry
    (band, colour, dot column, bits): one sort gathers the entries, touching dot columns with the
    same bits merge into runs, and the runs, the colour headers and the band breaks become one
    token stream that ``_bytes`` lays out."""
    rows, cols = codes.shape
    cw, ch = cell_px
    h, w = rows * ch // scale, cols * cw // scale
    lit = _lit_dots(codes, cidx)
    if lit is None:
        return None
    n_bands = (h + 5) // 6
    head = f'\x1bP0;0;0q"1;1;{w};{h}' + regs
    rr, cc, reg = lit
    if rr.size == 0:
        return head + "-" * n_bands + "\x1b\\"
    band_of, bits_of = _row_bands(rows * 4, ch, 4 * scale)
    x0, x1 = _spans(cols * 2, cw, 2 * scale)
    k = band_of.shape[1]
    n_col, n_reg = cols * 2, int(reg.max()) + 1
    bits = bits_of[rr].ravel()
    keep = bits > 0
    key = (band_of[rr].ravel() * n_reg + np.repeat(reg, k)) * n_col + np.repeat(cc, k)
    # The bits ride in the key's low six: a plain sort, no argsort and gather.
    key = np.sort((key[keep] << 6) | bits[keep])
    bits, key = key & 63, key >> 6
    first = np.ones(key.size, dtype=bool)
    first[1:] = key[1:] != key[:-1]
    at = np.flatnonzero(first)
    key = key[at]
    val = np.add.reduceat(bits, at)                 # dots of one column never share a pixel row
    dcol = key % n_col
    group = key // n_col                            # band * n_reg + register, sorted
    px0, px1 = x0[dcol], x1[dcol]
    # A run starts where the group or the bits change, or the pixels do not touch.
    start = np.ones(key.size, dtype=bool)
    start[1:] = (group[1:] != group[:-1]) | (val[1:] != val[:-1]) | (px0[1:] != px1[:-1])
    si = np.flatnonzero(start)
    ei = np.append(si[1:], key.size) - 1
    rg, run0, run1, rv = group[si], px0[si], px1[ei], val[si]
    new_group = np.ones(si.size, dtype=bool)
    new_group[1:] = rg[1:] != rg[:-1]
    prev_end = np.zeros(si.size, dtype=np.int64)
    prev_end[1:] = run1[:-1]
    gap = np.where(new_group, run0, run0 - prev_end)
    # Each run is up to five tokens: on a new colour line, the band breaks ("-") since the last
    # line, a "$" if the band already had a line, and "#colour"; then the gap and the run.
    band, colour = rg // n_reg, rg % n_reg
    prev_band = np.zeros(si.size, dtype=np.int64)
    prev_band[1:] = band[:-1]
    breaks = np.where(new_group, band - prev_band, 0)
    breaks[0] = band[0]
    dollar = new_group & (breaks == 0)
    dollar[0] = False
    count = np.stack([breaks, dollar.astype(np.int64), colour, gap, run1 - run0], axis=1)
    char = np.stack([np.full(si.size, ord("-")), np.full(si.size, ord("$")), np.zeros(si.size, np.int64),
                     np.full(si.size, 63), 63 + rv], axis=1).astype(np.uint8)
    kind = np.broadcast_to(np.array([_LIT, _LIT, _NUM, _RUN, _RUN]), count.shape)
    use = np.where(kind == _NUM, new_group[:, None], count > 0)
    body = _bytes(count[use], char[use], kind[use]).tobytes().decode("ascii")
    return head + body + "-" * (n_bands - int(band[-1])) + "\x1b\\"


def is_dots(codes: np.ndarray) -> bool:
    """Whether a frame is braille and blanks only: what ``image`` can draw."""
    return bool(((codes == 32) | ((codes >= BRAILLE) & (codes <= BRAILLE + 0xFF))).all())


def halve(codes: np.ndarray, cidx: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """A double-detail dot frame folded to one braille cell per terminal cell, for when it has to
    go out as text. A dot is lit when any of the four it stands for is; a cell takes the highest
    colour of its lit quarters (the ramp's bright end is the loud end)."""
    rows, cols = codes.shape[0] // 2, codes.shape[1] // 2
    codes, cidx = codes[:rows * 2, :cols * 2], cidx[:rows * 2, :cols * 2]
    bits = np.where((codes > BRAILLE) & (codes <= BRAILLE + 0xFF), codes - BRAILLE, 0)
    dots = np.zeros((rows * 8, cols * 4), dtype=bool)
    for k, (r, c) in enumerate(_DOT):
        dots[r::4, c::2] = (bits >> k) & 1
    small = dots.reshape(rows * 4, 2, cols * 2, 2).any(axis=(1, 3))
    out = np.zeros((rows, cols), dtype=np.int32)
    for k, (r, c) in enumerate(_DOT):
        out |= small[r::4, c::2].astype(np.int32) << k
    lit = (bits != 0).reshape(rows, 2, cols, 2)
    col = np.where(lit, cidx.reshape(rows, 2, cols, 2), -1).max(axis=(1, 3))
    out_codes = np.where(out != 0, out + BRAILLE, 32).astype(codes.dtype)
    return out_codes, np.maximum(col, 0).astype(cidx.dtype)


