"""Full-field modes: waterfall, plasma, and level meters."""

from __future__ import annotations

import math

import numpy as np

from ..analysis import resample_bands
from ..render import (
    cell_mean,
    pack_braille,
)
from . import Ctx, empty, mode


@mode("Dither", group="fields", blurb="the spectrum printed as a newspaper halftone, in one-bit crosshatch")
def dither(ctx: Ctx):
    """The spectrum as a continuous two-dimensional field, thresholded to one bit by an ordered dither — so the whole frame is one textured surface, not a row of bars."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 8 or dc < 8:
        return empty(ctx.w, ctx.h)

    def grid():
        x = (np.arange(dc, dtype=np.float32) - np.float32((dc - 1) / 2.0)) / np.float32(max(dc - 1, 1))
        y = (np.arange(dr, dtype=np.float32) - np.float32((dr - 1) / 2.0)) / np.float32(max(dr - 1, 1))
        twopi = np.float32(2 * math.pi)
        ph = []
        for q in range(8):
            thq = np.float32(math.pi * q / 8.0)
            kq = np.float32(1.4 + 5.2 * (q / 7.0))
            wx = np.cos(thq) * twopi * kq
            wy = np.sin(thq) * twopi * kq
            ph.append(np.sin(wx * x[None, :] + wy * y[:, None]).astype(np.float32))
        s = 8 if (dr >= 16 and dc >= 16) else 4
        b = np.zeros((1, 1), dtype=np.float32)
        size = 1
        while size < s:
            b = np.block([[4 * b, 4 * b + 2], [4 * b + 3, 4 * b + 1]])
            size *= 2
        b = b / np.float32(size * size)
        th = b[np.arange(dr, dtype=np.int32) % s][:, np.arange(dc, dtype=np.int32) % s]
        driftx = (np.arange(dc, dtype=np.float32) / np.float32(max(dc - 1, 1)))[None, :] * np.float32(1.5)
        return {"sinph": np.ascontiguousarray(np.stack(ph)), "driftx": driftx,
                "th": th, "th_rowmax": th.max(axis=1).astype(np.float32),
                "th_argmax": np.argmax(th, axis=1).astype(np.int32)}

    g = ctx.scratch("dither_grid", grid)

    prof = resample_bands(ctx.bands, dc).astype(np.float32)
    prof = (prof + np.roll(prof, 1) + np.roll(prof, -1)) * np.float32(1.0 / 3.0)

    v = (np.arange(dr - 1, -1, -1, dtype=np.float32) / np.float32(max(dr - 1, 1)))[:, None]
    edge = np.clip((prof[None, :] * np.float32(1.05) - v) * np.float32(6.0), 0.0, 1.0)

    shade = np.float32(0.30) + np.float32(0.62) * (np.float32(1.0) - v)

    ph = ctx.scratch("dither_drift", lambda: {"v": 0.0})
    ph["v"] += (0.05 + ctx.energy * 0.20) * max(ctx.dt, 0.0)
    swell = np.sin((g["driftx"] + np.float32(ph["v"])) * np.float32(2 * math.pi)) * np.float32(0.10)

    field = (edge * (shade + swell)).astype(np.float32)
    lit = field > g["th"]
    hot = field.max(axis=1) > g["th_rowmax"]
    if bool(hot.any()):
        cols = g["th_argmax"]
        lit[hot, cols[hot]] = False
    codes = pack_braille(lit)

    col = cell_mean(np.clip(field, 0.0, 1.0))
    np.rint(col * 8.0, out=col)
    idx = ctx.ramp(np.clip(col * 0.125, 0.0, 1.0))
    return codes, idx
