"""Real pixels: the dot modes as a sixel image instead of braille characters."""
from __future__ import annotations

import re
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
    """Pixel start and end (exclusive) of each of ``n`` dots along one axis, ``per_cell`` dots to a cell of ``cell`` pixels."""
    k = np.arange(n + 1, dtype=np.int64)
    edge = (k * cell) // per_cell
    start, end = edge[:-1], edge[1:]
    gap = 1 if cell // per_cell >= 3 else 0
    return start, np.maximum(start + 1, end - gap)


_DOT_R = np.array([r for r, _ in _DOT], dtype=np.int64)
_DOT_C = np.array([c for _, c in _DOT], dtype=np.int64)


def _lit_dots(codes: np.ndarray, cidx: np.ndarray):
    """Every lit dot as (dot row, dot column, register); None when a cell holds something other than braille or a blank."""
    blank = (codes == 32) | (codes == BRAILLE)
    braille = (codes > BRAILLE) & (codes <= BRAILLE + 0xFF)
    if not (blank | braille).all():
        return None
    bits = np.where(braille, codes - BRAILLE, 0).astype(np.uint8)
    y, x, k = np.nonzero(np.unpackbits(bits[:, :, None], axis=2, bitorder="little"))
    return y * 4 + _DOT_R[k], x * 2 + _DOT_C[k], cidx[y, x].astype(np.int64) + 1


@lru_cache(maxsize=8)
def _row_bands(n_rows: int, cell: int, per_cell: int):
    """For each dot row, the sixel bands its pixels fall in and its bits there: two (n_rows, K) arrays, K the most bands one dot row spans, bits 0 where a row spans fewer."""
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
    """Tokens as bytes."""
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


try:
    from ._sixel import encode as _c_encode
except ImportError:  # pragma: no cover - a build without the C extension
    _c_encode = None
try:
    from ._sixel import index_body as _c_index
except ImportError:  # pragma: no cover - no C extension, or one built before this was in it
    _c_index = None


def _filled(body: str, w: int, h: int) -> str:
    """The image body with the background painted in, band by band, so every pixel of it is drawn.

    Windows Terminal builds the image only from the first band that has a pixel, and only as wide
    as what is drawn. Outside that the cells stay text cells: they keep the last text frame (a
    text mode's leftovers under a pixel mode) or the theme's background, while inside the image
    an unlit pixel came out black, not the background asked for. The seam between the two moved
    with the picture's top edge, on every beat (seen 2026-11-14, glow making it plain). So each
    band starts with one run of register 0, the background, its whole width; the picture goes on
    top. About nine bytes a band. The last band is cut to the rows the image has."""
    n_bands = (h + 5) // 6
    last = (1 << (h - 6 * (n_bands - 1))) - 1
    bands = body.split("-")
    out = []
    for k in range(n_bands):
        rest = bands[k] if k < len(bands) else ""
        out.append(f"#0!{w}{chr(63 + (last if k == n_bands - 1 else 63))}" + ("$" + rest if rest else ""))
    return "-".join(out) + "-"            # and the line feed after the last band, as before


_RASTER = re.compile(r'"1;1;(\d+);(\d+)')


def on_last_row(picture: str) -> str:
    """An image fit to end on the terminal's last row without scrolling it: whole bands only, and no line feed after the last one (Windows Terminal scrolls when a band hangs past the bottom edge, or on that line feed; seen 2026-11-16). Up to five pixel rows at the very bottom stay background."""
    found = _RASTER.search(picture)
    if found is None or not picture.endswith("-\x1b\\"):
        return picture
    h = int(found.group(2))
    bands = picture[:-3].split("-")
    if h % 6 and len(bands) > 1:
        bands = bands[:-1]
        h -= h % 6
    body = "-".join(bands)
    return body[:found.start(2)] + str(h) + body[found.end(2):] + "\x1b\\"


def image(codes: np.ndarray, cidx: np.ndarray, cell_px: tuple[int, int], regs: str,
          scale: int = 1) -> str | None:
    """The sixel image of a dot frame, or None when it holds anything but braille and blanks (``image_numpy`` says how; this hands the work to the C encoder when it is built)."""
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
    return f'\x1bP0;0;0q"1;1;{w};{h}' + regs + _filled(body.decode("ascii"), w, h) + "\x1b\\"


def image_numpy(codes: np.ndarray, cidx: np.ndarray, cell_px: tuple[int, int], regs: str,
                scale: int = 1) -> str | None:
    """The sixel image of a dot frame, or None when it holds anything but braille and blanks."""
    rows, cols = codes.shape
    cw, ch = cell_px
    h, w = rows * ch // scale, cols * cw // scale
    lit = _lit_dots(codes, cidx)
    if lit is None:
        return None
    head = f'\x1bP0;0;0q"1;1;{w};{h}' + regs
    rr, cc, reg = lit
    if rr.size == 0:
        return head + _filled("", w, h) + "\x1b\\"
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
    group = key // n_col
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
    return head + _filled(body, w, h) + "\x1b\\"


def indexed(img: np.ndarray, table: list) -> str:
    """An indexed picture (``img`` of registers, 0 the background; ``table`` their RGB) as sixel.

    For real text (render/stage.py): mostly background, a few shades a band."""
    h, w = img.shape
    regs = "".join(f"#{i};2;{r * 100 // 255};{g * 100 // 255};{b * 100 // 255}" for i, (r, g, b) in enumerate(table))
    body = _index_body(img) if _c_index is None else _c_index(np.ascontiguousarray(img)).decode("ascii")
    return f'\x1bP0;0;0q"1;1;{w};{h}' + regs + _filled(body, w, h) + "\x1b\\"


def _index_body(img: np.ndarray) -> str:
    """``indexed``'s bands without the C helper: the same bytes, some twenty times slower."""
    h = img.shape[0]
    weights = (1 << np.arange(6, dtype=np.uint8))[:, None]
    bands = []
    for y in range(0, h, 6):
        block = img[y:y + 6]
        cols = np.flatnonzero(block.any(axis=0))
        if not cols.size:
            bands.append("")
            continue
        end = int(cols[-1]) + 1
        block = block[:, :end]
        used = np.flatnonzero(np.bincount(block.ravel(), minlength=1))
        used = used[used > 0]
        # One row of six bits per register present, all at once.
        bits = ((block[None, :, :] == used[:, None, None].astype(np.uint8))
                * weights[None, :block.shape[0], :]).sum(axis=1, dtype=np.uint8)
        parts = []
        for reg, row in zip(used.tolist(), bits):
            lit = np.flatnonzero(row)
            row = row[:int(lit[-1]) + 1]
            starts = np.flatnonzero(np.concatenate(([True], row[1:] != row[:-1])))
            counts = np.diff(np.append(starts, row.size))
            out = [f"#{reg}"]
            for value, n in zip((row[starts] + 63).tolist(), counts.tolist()):
                out.append(f"!{n}{chr(value)}" if n > 3 else chr(value) * n)
            parts.append("".join(out))
        bands.append("$".join(parts))
    return "-".join(bands)


def is_dots(codes: np.ndarray) -> bool:
    """Whether a frame is braille and blanks only: what ``image`` can draw."""
    return bool(((codes == 32) | ((codes >= BRAILLE) & (codes <= BRAILLE + 0xFF))).all())


def _halve_luts() -> np.ndarray:
    """For each of the 2 x 2 cells folded into one, the bits a cell's pattern lights in the result.
    A cell's 4 x 2 dots fold 2 x 2 to a 2 x 1 strip: the top-left cell is the result's left column,
    rows 0-1; top-right its right column, rows 0-1; the bottom two rows 2-3."""
    luts = np.zeros((4, 256), dtype=np.int32)
    bit = {rc: k for k, rc in enumerate(_DOT)}
    for p in range(256):
        for k, (r, c) in enumerate(_DOT):
            if p >> k & 1:
                for q, (dr, dc) in enumerate(((0, 0), (0, 1), (2, 0), (2, 1))):
                    luts[q, p] |= 1 << bit[(dr + r // 2, dc)]
    return luts


_HALVE = _halve_luts()


def halve(codes: np.ndarray, cidx: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """A double-detail dot frame folded to one braille cell per terminal cell, for when it has to go
    out as text: each dot of the result is lit if any of the 2 x 2 dots under it is. By table, a
    cell's pattern at a time: the dot by dot fold took 11 ms at fine detail, every morph frame."""
    rows, cols = codes.shape[0] // 2, codes.shape[1] // 2
    codes, cidx = codes[:rows * 2, :cols * 2], cidx[:rows * 2, :cols * 2]
    bits = np.where((codes > BRAILLE) & (codes <= BRAILLE + 0xFF), codes - BRAILLE, 0)
    out = _HALVE[0][bits[0::2, 0::2]] | _HALVE[1][bits[0::2, 1::2]] \
        | _HALVE[2][bits[1::2, 0::2]] | _HALVE[3][bits[1::2, 1::2]]
    lit = (bits != 0).reshape(rows, 2, cols, 2)
    col = np.where(lit, cidx.reshape(rows, 2, cols, 2), -1).max(axis=(1, 3))
    out_codes = np.where(out != 0, out + BRAILLE, 32).astype(codes.dtype)
    return out_codes, np.maximum(col, 0).astype(cidx.dtype)




def to_plain(codes: np.ndarray, cidx: np.ndarray, scale: int) -> tuple[np.ndarray, np.ndarray]:
    """A dot frame drawn at ``scale`` (1, 2 or 4) folded to one braille cell per terminal cell."""
    while scale > 1:
        codes, cidx = halve(codes, cidx)
        scale //= 2
    return codes, cidx
