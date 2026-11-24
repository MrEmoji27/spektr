"""Full-field modes: waterfall, plasma, and level meters."""

from __future__ import annotations

import math

import numpy as np

from ..analysis import resample_bands
from ..render import (
    SHADES,
    shade_cells,
    subcell_rows,
)
from . import Ctx, empty, mode

SPECTRO_COLS_PER_SEC = 60.0

_UPPER_HALF = ord("▀")
_FULL = ord("█")
_TICK = ord("┃")
_DOT = ord("·")
_BOLD_DOT = ord("•")
_FLAG = ord("▲")


@mode("Spectro", group="fields", blurb="scrolling waterfall — frequency up, time across")
def spectrogram(ctx: Ctx):
    """History is the point of this one, so it keeps a rolling buffer."""
    w, h = ctx.w, ctx.h
    if w < 4 or h < 3:
        return empty(w, h)

    hist = ctx.scratch("spectro", lambda: np.zeros((h, w), dtype=np.float32))
    acc = ctx.scratch("spectro_acc", lambda: {"v": 0.0})

    column = resample_bands(ctx.bands, h)[::-1]

    acc["v"] += SPECTRO_COLS_PER_SEC * max(ctx.dt, 0.0)
    step = int(min(w, acc["v"]))
    if step:
        acc["v"] -= step
        hist[:, :-step] = hist[:, step:]
        hist[:, -step:] = column[:, None]
    else:
        np.maximum(hist[:, -1], column, out=hist[:, -1])

    lut = np.array([ord(c) for c in SHADES], dtype=np.int32)
    step = np.clip((hist * (len(SHADES) - 1) * 1.35).astype(np.int32), 0, len(SHADES) - 1)
    codes = lut[step]
    cidx = ctx.ramp(hist)
    return codes, cidx


def _plasma(ctx: Ctx, cells: str):
    """Drawn with ``▀`` so each cell carries two colours — foreground for the top half, background for the bottom."""
    w, h = ctx.w, ctx.h
    if w < 2 or h < 2:
        return empty(w, h)

    octant = cells == "octant"
    rows2 = h * subcell_rows() if octant else h * 2
    cols = w * 2 if octant else w

    def geo():
        y = np.arange(rows2, dtype=np.float32)[:, None] / np.float32(max(1, rows2 - 1))
        x = np.arange(cols, dtype=np.float32)[None, :] / np.float32(max(1, cols - 1))
        r = np.sqrt((x - np.float32(0.5)) ** 2 * np.float32(2.2)
                    + (y - np.float32(0.5)) ** 2) * np.float32(7.0)
        r = r.astype(np.float32)
        return y, x, np.sin(r), np.cos(r), np.float32(2.0) * x, np.float32(2.0) * y

    y, x, sin_r, cos_r, x2, y2 = ctx.scratch("plasma", geo)

    t = np.float32(ctx.t)
    lows = np.float32(ctx.range(0.00, 0.20))
    mids = np.float32(ctx.range(0.25, 0.62))
    highs = np.float32(ctx.range(0.70, 1.00))

    # Four waves. The first two are a row and a column. The diagonal one splits:
    # sin(2x + 2y + c) = sin(2x + c) cos(2y) + cos(2x + c) sin(2y). The ripple, sin(r - p), comes
    # from sin r and cos r kept for the size: sin r cos p - cos r sin p. No full-grid sine at all.
    c = t * np.float32(0.9)
    p = float(t * np.float32(2.2) * (np.float32(0.4) + highs * np.float32(2.0)))
    v = sin_r * np.float32(math.cos(p))
    v -= cos_r * np.float32(math.sin(p))
    v += np.sin(x2 + c) * np.cos(y2)
    v += np.cos(x2 + c) * np.sin(y2)
    v += np.sin((x * np.float32(3.0) + t * np.float32(0.7)) * (np.float32(1.0) + lows * np.float32(1.4)))
    v += np.sin((y * np.float32(2.5) - t * np.float32(0.5)) * (np.float32(1.0) + mids * np.float32(1.2)))
    field = (v + np.float32(4.0)) * np.float32(0.125)
    field = np.clip(field * np.float32(0.35 + ctx.energy * 1.5), 0.0, 1.0)

    if octant:
        return shade_cells(field)

    idx = ctx.ramp(field)
    codes = np.full((h, w), _UPPER_HALF, dtype=np.int32)
    return codes, idx[0::2], idx[1::2]


#: Floats in a ``plasma_gpu`` frame: the head, the colour table.
PLASMA_GPU_FLOATS = 16 + 17


def plasma_gpu(ctx: Ctx) -> np.ndarray | None:
    """Plasma for a GPU (the Android app): ``PLASMA_GPU_FLOATS`` float32; the shader works the four
    waves out at the screen's own detail. The grid the terminal samples is the cell grid with two
    rows a cell; the shader is asked between its samples too.

    Head: the samples across and down, time, the lows, mids and highs, the energy, then 0s. Then the
    colour for each sixteenth of the field."""
    w, h = ctx.w, ctx.h
    if w < 2 or h < 2:
        return None
    head = [w, h * 2, float(ctx.t), ctx.range(0.00, 0.20), ctx.range(0.25, 0.62), ctx.range(0.70, 1.00),
            float(ctx.energy)] + [0.0] * 9
    lut = np.asarray(ctx.ramp(np.arange(17, dtype=np.float32) / 16.0), dtype=np.float64)
    return np.concatenate([np.asarray(head, dtype=np.float64), lut]).astype(np.float32)


@mode("Plasma", group="fields",
      blurb="solid colour field, warped by the spectrum")
def plasma(ctx: Ctx):
    return _plasma(ctx, "half")


@mode("Plasma (o)", hidden=True, after="Plasma", group="fields",
      blurb="the same field at eight samples a cell instead of two — needs Unicode 16 octants")
def plasma_fine(ctx: Ctx):
    return _plasma(ctx, "octant")
