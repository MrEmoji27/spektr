"""Grid primitives and the Strip pipeline."""

from __future__ import annotations

import numpy as np
from rich.segment import Segment
from textual.strip import Strip

from .palette import RAMP_STEPS, Palette

try:  # the C kernels (render/_dots.c): same values, one pass; numpy below when not built
    from . import _dots as _c
except ImportError:
    _c = None
import os as _os

if _os.environ.get("SPEKTR_NO_ACCEL"):
    _c = None

BRAILLE_BASE = 0x2800
BRAILLE_BITS = np.array(
    [
        [0x01, 0x08],
        [0x02, 0x10],
        [0x04, 0x20],
        [0x40, 0x80],
    ],
    dtype=np.uint32,
)

UPPER_HALF = ord("▀")

BLOCKS_UP = " ▁▂▃▄▅▆▇█"
BLOCKS_LEFT = " ▏▎▍▌▋▊▉█"
SHADES = " ░▒▓█"

SPACE = ord(" ")


def pack_braille(dots: np.ndarray) -> np.ndarray:
    """``(h*4, w*2)`` bool dot grid -> ``(h, w)`` braille codepoints."""
    h4, w2 = dots.shape
    h, w = h4 // 4, w2 // 2
    d = dots[: h * 4, : w * 2]

    if d.dtype == np.bool_ and _c is not None and dots.flags.c_contiguous and h and w:
        out = np.empty((h, w), dtype=np.int32)
        _c.pack_braille(dots, out)
        return out

    if d.dtype == np.bool_:
        # Bytes, not int32: the eight strided ORs move a quarter of the memory, one widening at
        # the end. A third faster at 400x100. Other dtypes take the old path, which shifts the
        # raw values (a 2 is not a True there).
        u = d.view(np.uint8)
        o = u[0::4, 0::2].copy()
        o |= u[1::4, 0::2] << 1
        o |= u[2::4, 0::2] << 2
        o |= u[3::4, 0::2] << 6
        o |= u[0::4, 1::2] << 3
        o |= u[1::4, 1::2] << 4
        o |= u[2::4, 1::2] << 5
        o |= u[3::4, 1::2] << 7
        out = o.astype(np.int32)
        out += BRAILLE_BASE
        return out

    out = d[0::4, 0::2].astype(np.int32)
    out |= d[1::4, 0::2] << 1
    out |= d[2::4, 0::2] << 2
    out |= d[3::4, 0::2] << 6
    out |= d[0::4, 1::2] << 3
    out |= d[1::4, 1::2] << 4
    out |= d[2::4, 1::2] << 5
    out |= d[3::4, 1::2] << 7
    out += BRAILLE_BASE
    return out


def _dot_table() -> np.ndarray:
    """Each braille pattern's 4 x 2 dots, by its low byte."""
    table = np.zeros((256, 4, 2), dtype=bool)
    for r in range(4):
        for c in range(2):
            table[:, r, c] = (np.arange(256) & int(BRAILLE_BITS[r, c])) != 0
    return table


_DOT_TABLE = _dot_table()


def zoom_braille(codes: np.ndarray, rows: np.ndarray, cols: np.ndarray) -> np.ndarray:
    """A braille picture with every dot read from another place, dot for dot: output dot (R, C) is
    source dot (``rows[R]``, ``cols[C]``); ``rows`` has 4 per cell row, ``cols`` 2 per cell column.
    A space or any non-braille cell reads as no dots. One pass in C (render/_dots.c); numpy: unpack
    through a table, gather, pack."""
    codes = np.ascontiguousarray(codes, dtype=np.int32)
    rows = np.ascontiguousarray(rows, dtype=np.int64).reshape(1, -1)
    cols = np.ascontiguousarray(cols, dtype=np.int64).reshape(1, -1)
    if _c is not None and hasattr(_c, "zoom_braille"):
        out = np.empty_like(codes)
        _c.zoom_braille(codes, rows, cols, out)
        return out
    h, w = codes.shape
    bits = np.where((codes > BRAILLE_BASE) & (codes <= BRAILLE_BASE + 0xFF), codes - BRAILLE_BASE, 0)
    dots = _DOT_TABLE[bits.astype(np.uint8)].transpose(0, 2, 1, 3).reshape(h * 4, w * 2)
    return pack_braille(dots[rows[0]][:, cols[0]])


def cell_max(field: np.ndarray) -> np.ndarray:
    """Reduce a dot-resolution float field to one value per text cell."""
    h4, w2 = field.shape
    h, w = h4 // 4, w2 // 2
    if (_c is not None and h and w and field.dtype in (np.float32, np.float64)
            and field.flags.c_contiguous):
        out = np.empty((h, w), dtype=field.dtype)
        _c.cell_max(field, out)
        return out
    g = field[: h * 4, : w * 2]

    m = np.maximum(g[0::4, 0::2], g[1::4, 0::2])
    m = np.maximum(m, g[2::4, 0::2])
    m = np.maximum(m, g[3::4, 0::2])
    m = np.maximum(m, g[0::4, 1::2])
    m = np.maximum(m, g[1::4, 1::2])
    m = np.maximum(m, g[2::4, 1::2])
    m = np.maximum(m, g[3::4, 1::2])
    return m


def table_cells(numbers: np.ndarray, table: np.ndarray, floor: float) -> tuple[np.ndarray, np.ndarray]:
    """A picture whose dots each look their light up: ``numbers`` is a ``(h*4, w*2)`` uint16 grid,
    ``table`` 65536 float32. Gives the braille of the dots lit above ``floor`` and each cell's
    brightest light: ``pack_braille(f > floor), cell_max(f)`` for ``f = table[numbers]``, without
    ever writing that field out."""
    if (_c is not None and hasattr(_c, "table_cells") and numbers.flags.c_contiguous
            and numbers.shape[0] >= 4 and numbers.shape[1] >= 2):
        h, w = numbers.shape[0] // 4, numbers.shape[1] // 2
        codes, light = np.empty((h, w), dtype=np.int32), np.empty((h, w), dtype=np.float32)
        _c.table_cells(numbers, table.reshape(1, -1), floor, codes, light)
        return codes, light
    field = table[numbers]
    return pack_braille(field > np.float32(floor)), cell_max(field)


def cell_mean(field: np.ndarray) -> np.ndarray:
    h4, w2 = field.shape
    h, w = h4 // 4, w2 // 2
    g = field[: h * 4, : w * 2]

    total = g[0::4, 0::2] + g[1::4, 0::2] + g[2::4, 0::2] + g[3::4, 0::2]
    total = total + g[0::4, 1::2] + g[1::4, 1::2] + g[2::4, 1::2] + g[3::4, 1::2]
    return total * 0.125


OCTANT_BASE = 0x1CD00

OCTANT_BITS = np.array(
    [
        [0x01, 0x02],
        [0x04, 0x08],
        [0x10, 0x20],
        [0x40, 0x80],
    ],
    dtype=np.int32,
)

_OCTANT_ELSEWHERE = {
    0b00000000: 0x0020,
    0b00000001: 0x1CEA8,
    0b00000010: 0x1CEAB,
    0b00000011: 0x1FB82,
    0b00000101: 0x2598,
    0b00001010: 0x259D,
    0b00001111: 0x2580,
    0b00010100: 0x1FBE6,
    0b00101000: 0x1FBE7,
    0b00111111: 0x1FB85,
    0b01000000: 0x1CEA3,
    0b01010000: 0x2596,
    0b01010101: 0x258C,
    0b01011010: 0x259E,
    0b01011111: 0x259B,
    0b10000000: 0x1CEA0,
    0b10100000: 0x2597,
    0b10100101: 0x259A,
    0b10101010: 0x2590,
    0b10101111: 0x259C,
    0b11000000: 0x2582,
    0b11110000: 0x2584,
    0b11110101: 0x2599,
    0b11111010: 0x259F,
    0b11111100: 0x2586,
    0b11111111: 0x2588,
}


def _octant_lut() -> np.ndarray:
    lut = np.zeros(256, dtype=np.int32)
    n = 0
    for mask in range(256):
        cp = _OCTANT_ELSEWHERE.get(mask)
        if cp is None:
            cp = OCTANT_BASE + n
            n += 1
        lut[mask] = cp
    return lut


OCTANT_LUT = _octant_lut()

_OCTANT_WIDEN = {
    0b00000001: 0b00000101,
    0b00000010: 0b00001010,
    0b00000011: 0b00001111,
    0b00010100: 0b00010101,
    0b00101000: 0b00101010,
    0b00111111: 0b11111111,
    0b01000000: 0b01010000,
    0b10000000: 0b10100000,
}

OCTANT_LUT_WIDE = OCTANT_LUT[[_OCTANT_WIDEN.get(m, m) for m in range(256)]]


def _octant_subcells(field: np.ndarray) -> tuple[list[np.ndarray], int, int]:
    h4, w2 = field.shape
    h, w = h4 // 4, w2 // 2
    g = field[: h * 4, : w * 2]
    return [g[r::4, c::2] for r in range(4) for c in range(2)], h, w


def cell_hilo(field: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """``(4h, 2w)`` dot field -> per-cell ``(lo, hi)``."""
    sub, _, _ = _octant_subcells(field)
    lo = sub[0].copy()
    hi = sub[0].copy()
    for s in sub[1:]:
        np.minimum(lo, s, out=lo)
        np.maximum(hi, s, out=hi)
    return lo, hi


QUADRANT_LUT = np.array(
    [
        0x0020,
        0x2598,
        0x259D,
        0x2580,
        0x2596,
        0x258C,
        0x259E,
        0x259B,
        0x2597,
        0x259A,
        0x2590,
        0x259C,
        0x2584,
        0x2599,
        0x259F,
        0x2588,
    ],
    dtype=np.int32,
)

QUADRANT_DITHER = np.array([[0.25, 0.25], [0.75, 0.75]], dtype=np.float32)

CELL_MODE = "octant"


def set_cell_mode(mode: str) -> None:
    """Choose octant or quadrant cells for every mode that draws with them."""
    global CELL_MODE
    if mode not in ("octant", "quadrant"):
        raise ValueError(f"cell mode must be octant or quadrant, not {mode!r}")
    CELL_MODE = mode


def subcell_rows() -> int:
    """Subcell rows per text cell in the current mode: 4 octant, 2 quadrant."""
    return 2 if CELL_MODE == "quadrant" else 4


def _quadrant_direct(field: np.ndarray) -> tuple[list[np.ndarray], int, int]:
    """The four quadrants of each cell, from a field already at ``(2h, 2w)``."""
    h2, w2 = field.shape
    h, w = h2 // 2, w2 // 2
    g = field[: h * 2, : w * 2]
    return [g[0::2, 0::2], g[0::2, 1::2], g[1::2, 0::2], g[1::2, 1::2]], h, w


def _quadrant_subcells(field: np.ndarray) -> tuple[list[np.ndarray], int, int]:
    """A ``(4h, 2w)`` subcell field reduced to the four quadrants of each cell."""
    h4, w2 = field.shape
    h, w = h4 // 4, w2 // 2
    g = field[: h * 4, : w * 2]
    return (
        [
            np.maximum(g[0::4, 0::2], g[1::4, 0::2]),
            np.maximum(g[0::4, 1::2], g[1::4, 1::2]),
            np.maximum(g[2::4, 0::2], g[3::4, 0::2]),
            np.maximum(g[2::4, 1::2], g[3::4, 1::2]),
        ],
        h,
        w,
    )


def _pack_quadrant(field, lo, hi, dither: bool) -> np.ndarray:
    sub, h, w = _quadrant_subcells(field)
    span = hi - lo
    mask = np.zeros((h, w), dtype=np.int32)
    k = 0
    for r in range(2):
        for c in range(2):
            thr = lo + span * (QUADRANT_DITHER[r, c] if dither else np.float32(0.5))
            np.add(mask, np.where(sub[k] >= thr, 1 << k, 0), out=mask)
            k += 1
    return QUADRANT_LUT[mask]


def pack_octant_bits(lit: np.ndarray) -> np.ndarray:
    """``(4h, 2w)`` bool subcell grid -> ``(h, w)`` octant codepoints."""
    if CELL_MODE == "quadrant":
        f = lit.astype(np.float32)
        return _pack_quadrant(f, np.float32(0.0), np.float32(1.0), dither=False)

    sub, h, w = _octant_subcells(lit)
    mask = np.zeros((h, w), dtype=np.int32)
    k = 0
    for r in range(4):
        for c in range(2):
            np.add(mask, np.where(sub[k], OCTANT_BITS[r, c], 0), out=mask)
            k += 1
    return OCTANT_LUT_WIDE[mask]


OCTANT_DITHER = np.array(
    [[0.125, 0.125], [0.625, 0.625], [0.375, 0.375], [0.875, 0.875]],
    dtype=np.float32,
)


def shade_block_for(cells: int, subcells: int) -> int:
    """How wide the colour pair should be, in ramp steps."""
    fine = max(2, subcells // 2)
    if cells <= 56_000:
        return fine
    if cells <= 200_000:
        return fine * 2
    return fine * 3


def shade_cells(
    field: np.ndarray, steps: int = RAMP_STEPS, block: int | None = None
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """``(4h, 2w)`` field -> ``(codes, fg_index, bg_index)``, shaded not masked."""
    if CELL_MODE != "quadrant":
        return _shade_octant(field, steps, block)
    if CELL_MODE == "quadrant":
        sub, h, w = _quadrant_direct(field)
        bits = None
        rows, cols = 2, 2
    else:
        sub, h, w = _octant_subcells(field)
        bits = OCTANT_BITS
        rows, cols = 4, 2

    lo = sub[0].copy()
    hi = sub[0].copy()
    for s in sub[1:]:
        np.minimum(lo, s, out=lo)
        np.maximum(hi, s, out=hi)

    top = np.float32(steps - 1)
    nsub = rows * cols
    b = np.float32(shade_block_for(h * w, nsub) if block is None else block)

    edge = (hi - lo) * top >= np.float32(1.5)

    mid = (lo + hi) * np.float32(0.5) * top

    half = len(sub) // 2
    top_mean = sub[0].copy()
    for s in sub[1:half]:
        top_mean += s
    top_mean *= np.float32(1.0 / half)
    bot_mean = sub[half].copy()
    for s in sub[half + 1:]:
        bot_mean += s
    bot_mean *= np.float32(1.0 / half)

    mask = np.zeros((h, w), dtype=np.int32)
    on_sum = np.zeros((h, w), dtype=np.float32)
    n_on = np.zeros((h, w), dtype=np.float32)
    k = 0
    for r in range(rows):
        for c in range(cols):
            on = sub[k] * top >= mid
            weight = (1 << k) if bits is None else bits[r, c]
            np.add(mask, np.where(on, weight, 0), out=mask)
            np.add(on_sum, sub[k], out=on_sum, where=on)
            np.add(n_on, np.float32(1.0), out=n_on, where=on)
            k += 1

    lut = QUADRANT_LUT if CELL_MODE == "quadrant" else OCTANT_LUT_WIDE
    codes = np.where(edge, lut[mask], np.int32(UPPER_HALF))

    total = (top_mean + bot_mean) * np.float32(half)
    fg_mean = on_sum / np.maximum(n_on, np.float32(1.0))
    bg_mean = (total - on_sum) / np.maximum(np.float32(nsub) - n_on, np.float32(1.0))

    e_fg = np.clip(np.rint(np.clip(fg_mean * top, 0.0, top) / b) * b, 0.0, top)
    e_bg = np.clip(np.rint(np.clip(bg_mean * top, 0.0, top) / b) * b, 0.0, top)

    flat_fg = np.clip(top_mean * top, 0.0, top)
    flat_bg = np.clip(bot_mean * top, 0.0, top)
    fg = np.where(edge, e_fg, flat_fg).astype(np.int32)
    bg = np.where(edge, e_bg, flat_bg).astype(np.int32)
    return codes, fg, bg


_OCTANT_W8 = OCTANT_BITS.reshape(8).astype(np.uint8)


def _shade_octant(field: np.ndarray, steps: int, block: int | None):
    """shade_cells for octants, the same numbers out, a third faster.

    The eight sub-cells of every cell are copied once into one contiguous (8, h, w) stack. The
    strided views the general path walks touch a cache line per value; the stack is read in
    order. Sums run in the same order as before (0, 1, 2, ...), so every float is the same.
    """
    h4, w2 = field.shape
    h, w = h4 // 4, w2 // 2
    g = np.asarray(field[: h * 4, : w * 2])
    st = np.ascontiguousarray(g.reshape(h, 4, w, 2).transpose(1, 3, 0, 2)).reshape(8, h, w)
    return _shade_stack(st, h, w, steps, block)


def shade_cells_doubled(field: np.ndarray, steps: int = RAMP_STEPS, block: int | None = None):
    """``shade_cells(np.repeat(field, 2, axis=1))``, without making the doubled field.

    For a ``(4h, w)`` field whose two columns in a cell are one sample: each row of samples is
    used twice in the stack directly.
    """
    if CELL_MODE == "quadrant":
        return shade_cells(np.repeat(field, 2, axis=1), steps, block)
    h4, w = field.shape
    h = h4 // 4
    g = np.asarray(field[: h * 4])
    st = np.repeat(np.ascontiguousarray(g.reshape(h, 4, w).transpose(1, 0, 2)), 2, axis=0)
    return _shade_stack(st, h, w, steps, block)


def _shade_stack(st: np.ndarray, h: int, w: int, steps: int, block: int | None):
    """The shading, from the (8, h, w) stack of every cell's sub-cells, row by row."""
    lo = st.min(axis=0)
    hi = st.max(axis=0)

    top = np.float32(steps - 1)
    b = np.float32(shade_block_for(h * w, 8) if block is None else block)
    edge = (hi - lo) * top >= np.float32(1.5)
    mid = (lo + hi) * np.float32(0.5) * top

    top_mean = st[0] + st[1]
    top_mean += st[2]
    top_mean += st[3]
    top_mean *= np.float32(0.25)
    bot_mean = st[4] + st[5]
    bot_mean += st[6]
    bot_mean += st[7]
    bot_mean *= np.float32(0.25)

    on = (st * top) >= mid
    mask = np.zeros((h, w), dtype=np.uint8)
    on_sum = np.zeros((h, w), dtype=np.float32)
    n_on = np.zeros((h, w), dtype=np.float32)
    for k in range(8):
        o = on[k]
        mask |= o.view(np.uint8) * _OCTANT_W8[k]
        np.add(on_sum, st[k], out=on_sum, where=o)
        n_on += o

    codes = np.where(edge, OCTANT_LUT_WIDE[mask], np.int32(UPPER_HALF))
    total = (top_mean + bot_mean) * np.float32(4)
    fg_mean = on_sum / np.maximum(n_on, np.float32(1.0))
    bg_mean = (total - on_sum) / np.maximum(np.float32(8) - n_on, np.float32(1.0))
    e_fg = np.clip(np.rint(np.clip(fg_mean * top, 0.0, top) / b) * b, 0.0, top)
    e_bg = np.clip(np.rint(np.clip(bg_mean * top, 0.0, top) / b) * b, 0.0, top)
    flat_fg = np.clip(top_mean * top, 0.0, top)
    flat_bg = np.clip(bot_mean * top, 0.0, top)
    fg = np.where(edge, e_fg, flat_fg).astype(np.int32)
    bg = np.where(edge, e_bg, flat_bg).astype(np.int32)
    return codes, fg, bg


def pack_octant_smooth(
    field: np.ndarray, lo: np.ndarray | None = None, hi: np.ndarray | None = None
) -> np.ndarray:
    """``(4h, 2w)`` field -> ``(h, w)`` codepoints, with the edge antialiased."""
    if lo is None or hi is None:
        lo, hi = cell_hilo(field)
    if CELL_MODE == "quadrant":
        return _pack_quadrant(field, lo, hi, dither=True)

    sub, h, w = _octant_subcells(field)
    span = hi - lo

    mask = np.zeros((h, w), dtype=np.int32)
    k = 0
    for r in range(4):
        for c in range(2):
            on = sub[k] >= lo + span * OCTANT_DITHER[r, c]
            np.add(mask, np.where(on, OCTANT_BITS[r, c], 0), out=mask)
            k += 1
    return OCTANT_LUT_WIDE[mask]


def pack_octant(field: np.ndarray, lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    """``(4h, 2w)`` float field -> ``(h, w)`` octant codepoints."""
    if CELL_MODE == "quadrant":
        return _pack_quadrant(field, lo, hi, dither=False)

    sub, h, w = _octant_subcells(field)
    thr = (lo + hi) * np.float32(0.5)
    mask = np.zeros((h, w), dtype=np.int32)
    k = 0
    for r in range(4):
        for c in range(2):
            np.add(mask, np.where(sub[k] >= thr, OCTANT_BITS[r, c], 0), out=mask)
            k += 1
    return OCTANT_LUT_WIDE[mask]


_NOISE_BASE: dict[tuple[int, int], np.ndarray] = {}
_INV24 = np.float32(1.0 / 0x1000000)


def noise(shape: tuple[int, int], seed: int) -> np.ndarray:
    """Deterministic hash noise in [0, 1)."""
    return _noise_bits(shape, seed).astype(np.float32) * _INV24


def _noise_bits(shape: tuple[int, int], seed: int) -> np.ndarray:
    """The hash itself, as 24-bit integers."""
    if _c is not None and len(shape) == 2 and shape[0] > 0 and shape[1] > 0:
        out = np.empty(shape, dtype=np.uint32)
        _c.noise_bits(out, (int(seed) * 104729) & 0xFFFFFFFF)
        return out
    base = _NOISE_BASE.get(shape)
    if base is None:
        if len(_NOISE_BASE) > 4:
            _NOISE_BASE.clear()
        rows = np.arange(shape[0], dtype=np.uint32)[:, None]
        cols = np.arange(shape[1], dtype=np.uint32)[None, :]
        base = rows * np.uint32(6271) + cols * np.uint32(3037)
        _NOISE_BASE[shape] = base

    with np.errstate(over="ignore"):
        h = base + np.uint32((int(seed) * 104729) & 0xFFFFFFFF)
        h ^= h >> np.uint32(16)
        h *= np.uint32(0x45D9F3B)
        h ^= h >> np.uint32(16)
        np.bitwise_and(h, np.uint32(0xFFFFFF), out=h)
    return h


def noise_level(level: np.ndarray | float) -> np.ndarray:
    """A 0..1 dither threshold, pre-scaled into :func:`noise_below`'s space."""
    scaled = np.ceil(np.clip(np.asarray(level, dtype=np.float64), 0.0, 1.0) * 0x1000000)
    return scaled.astype(np.uint32)


def noise_below(shape: tuple[int, int], seed: int, level: np.ndarray) -> np.ndarray:
    """``noise(shape, seed) < level``, without building the float field."""
    return _noise_bits(shape, seed) < level


def frac(x: np.ndarray) -> np.ndarray:
    """Fractional part — ``x - floor(x)``, equivalent to ``np.mod(x, 1.0)``."""
    return x - np.floor(x)


def blocks_from_levels(levels: np.ndarray, h: int, chars: str = BLOCKS_UP) -> np.ndarray:
    """Column heights in 0..1 -> ``(h, len(levels))`` partial-block codepoints."""
    n = len(chars) - 1
    rows = np.arange(h - 1, -1, -1, dtype=np.float64)[:, None]
    lo = rows / h
    hi = (rows + 1) / h
    lv = np.asarray(levels, dtype=np.float64)[None, :]

    frac = np.clip((lv - lo) / (hi - lo), 0.0, 1.0)
    idx = np.rint(frac * n).astype(np.int32)
    lut = np.array([ord(c) for c in chars], dtype=np.int32)
    return lut[idx]


def row_gradient(h: int, top_is_hot: bool = True) -> np.ndarray:
    """A vertical 0..1 ramp, one value per text row."""
    v = np.linspace(1.0, 0.0, h) if top_is_hot else np.linspace(0.0, 1.0, h)
    return v


def broadcast_rows(values: np.ndarray, w: int) -> np.ndarray:
    """``(h,)`` per-row values -> ``(h, w)``, for modes coloured by height."""
    return np.repeat(np.asarray(values)[:, None], w, axis=1)


def make_strips(
    codes: np.ndarray,
    cidx: np.ndarray,
    palette: Palette,
    bidx: np.ndarray | None = None,
    clear: np.ndarray | None = None,
) -> list[Strip]:
    """``(h, w)`` codepoints + ramp indices -> one Strip per row."""
    h, w = codes.shape
    styles = palette.styles
    n = len(styles)            # RAMP_STEPS, or an animated theme's paint table (palette.py)
    base = n
    if bidx is not None and palette.transparent:
        if clear is None:
            clear = bidx == 0
        if clear.any():
            codes = np.where(clear & (cidx == bidx), np.int32(SPACE), codes)
            bidx = np.where(clear, np.int32(n), bidx)
            base = n + 1
    strips: list[Strip] = []
    budget = palette.rle_budget if base == n else palette.rle_budget_clear
    tol = budget.max()

    text_all = codes.astype("<u4", copy=False).tobytes().decode("utf-32-le", errors="replace")

    if h == 0 or w == 0:
        return strips

    if bidx is None:
        blank = (codes == SPACE) | (codes == BRAILLE_BASE)
        if blank.any():
            src = np.where(blank, np.int32(0), np.arange(w, dtype=np.int32)[None, :])
            np.maximum.accumulate(src, axis=1, out=src)
            cidx = np.take_along_axis(cidx, src, axis=1)

    chg = np.empty((h, w), dtype=bool)
    chg[:, 0] = True
    np.not_equal(cidx[:, 1:], cidx[:, :-1], out=chg[:, 1:])
    if bidx is not None:
        np.bitwise_or(chg[:, 1:], np.not_equal(bidx[:, 1:], bidx[:, :-1]), out=chg[:, 1:])
    flat = np.flatnonzero(chg.ravel())
    starts = flat.tolist()

    if bidx is None:
        arr = cidx.ravel()[flat]
        vals = arr.tolist()
        if tol and np.any(np.abs(np.diff(arr)) <= budget[arr[:-1]]):
            ms, mv, ends = _rle_merge(starts, vals, w, budget.tolist())
        else:
            ms, mv, ends = starts, vals, _row_clamped_ends(flat, h, w)
        row_end = w
        segs: list[Segment] = []
        for s, e, c in zip(ms, ends, mv):
            if s >= row_end:
                strips.append(Strip(segs, w))
                segs = []
                row_end += w
            segs.append(Segment(text_all[s:e], styles[c]))
        strips.append(Strip(segs, w))
        return strips

    cache = palette.pair_styles
    pair_style = palette.pair_style
    f_arr = cidx.ravel()[flat]
    b_arr = bidx.ravel()[flat]
    if tol and np.any(
        (np.abs(np.diff(f_arr)) <= budget[f_arr[:-1]])
        & (np.abs(np.diff(b_arr)) <= budget[b_arr[:-1]])
    ):
        ms, mv, ends = _rle_merge_pair(
            starts, f_arr.tolist(), b_arr.tolist(), w, budget.tolist(), base
        )
    else:
        ms = starts
        mv = (f_arr.astype(np.int32) * base + b_arr).tolist()
        ends = _row_clamped_ends(flat, h, w)
    row_end = w
    segs = []
    if base == n:
        for s, e, key in zip(ms, ends, mv):
            if s >= row_end:
                strips.append(Strip(segs, w))
                segs = []
                row_end += w
            st = cache.get(key)
            if st is None:
                st = pair_style(key)
            segs.append(Segment(text_all[s:e], st))
    else:
        for s, e, key in zip(ms, ends, mv):
            if s >= row_end:
                strips.append(Strip(segs, w))
                segs = []
                row_end += w
            f, b = divmod(key, base)
            if b == n:
                st = styles[f]
            else:
                key = f * n + b
                st = cache.get(key)
                if st is None:
                    st = pair_style(key)
            segs.append(Segment(text_all[s:e], st))
    strips.append(Strip(segs, w))
    return strips


def _rle_merge(starts, vals, w, budget):
    """Merge runs whose colour stays within ``tol`` of the current run's start."""
    ms = [0]
    mv = [vals[0]]
    me: list[int] = []
    v0 = vals[0]
    row_end = w
    for k in range(1, len(starts)):
        p = starts[k]
        v = vals[k]
        if p >= row_end or abs(v - v0) > budget[v0]:
            me.append(row_end if p >= row_end else p)
            ms.append(p)
            mv.append(v)
            v0 = v
            if p >= row_end:
                row_end += w
    me.append(row_end)
    return ms, mv, me


def _rle_merge_pair(starts, fvals, bvals, w, budget, base=RAMP_STEPS):
    """Pair version of :func:`_rle_merge`."""
    ms = [0]
    mv = [fvals[0] * base + bvals[0]]
    me: list[int] = []
    f0, b0 = fvals[0], bvals[0]
    fb, bb = budget[f0], budget[b0]
    row_end = w
    for k in range(1, len(starts)):
        p = starts[k]
        f, b = fvals[k], bvals[k]
        if (
            p >= row_end
            or f > f0 + fb
            or f < f0 - fb
            or b > b0 + bb
            or b < b0 - bb
        ):
            me.append(row_end if p >= row_end else p)
            ms.append(p)
            mv.append(f * base + b)
            f0, b0 = f, b
            fb, bb = budget[f0], budget[b0]
            if p >= row_end:
                row_end += w
    me.append(row_end)
    return ms, mv, me


def _row_clamped_ends(flat, h, w):
    """Exclusive end of every run, clamped to its start's row end."""
    ends = np.empty_like(flat)
    ends[:-1] = flat[1:]
    ends[-1] = h * w
    np.minimum(ends, (flat // w + 1) * w, out=ends)
    return ends.tolist()


def blank(w: int, h: int) -> tuple[np.ndarray, np.ndarray]:
    return (
        np.full((h, w), SPACE, dtype=np.int32),
        np.zeros((h, w), dtype=np.int32),
    )


__all__ = [
    "zoom_braille",
    "BLOCKS_LEFT",
    "BLOCKS_UP",
    "BRAILLE_BASE",
    "OCTANT_BASE",
    "OCTANT_BITS",
    "OCTANT_DITHER",
    "OCTANT_LUT",
    "OCTANT_LUT_WIDE",
    "QUADRANT_DITHER",
    "QUADRANT_LUT",
    "set_cell_mode",
    "RAMP_STEPS",
    "SHADES",
    "SPACE",
    "UPPER_HALF",
    "blank",
    "blocks_from_levels",
    "broadcast_rows",
    "cell_hilo",
    "cell_max",
    "cell_mean",
    "frac",
    "make_strips",
    "noise",
    "noise_below",
    "noise_level",
    "pack_braille",
    "pack_octant",
    "pack_octant_bits",
    "pack_octant_smooth",
    "shade_cells",
    "shade_cells_doubled",
    "subcell_rows",
    "row_gradient",
]




