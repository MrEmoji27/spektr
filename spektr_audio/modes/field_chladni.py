"""Full-field modes: waterfall, plasma, and level meters."""

from __future__ import annotations

import math

import numpy as np

from ..render import (
    shade_cells,
    shade_cells_doubled,
    subcell_rows,
)
from . import Ctx, empty, mode

_UPPER_HALF = ord("▀")


def _centroid_highs(ctx: Ctx) -> tuple[float, float]:
    bands8 = ctx.display_bands(8).astype(np.float64)
    total = float(bands8.sum())
    centroid = float((bands8 * np.arange(8)).sum() / total / 7.0) if total > 1e-9 else 0.0
    return centroid, ctx.range(0.6, 1.0)


def _chladni_modes(ctx: Ctx) -> tuple[float, float]:
    """Chladni's plate modes this frame, eased toward the spectrum's centroid and its highs."""
    centroid, highs = _centroid_highs(ctx)
    st = ctx.scratch("chladni_ease", lambda: {"c": centroid, "e": highs})
    st["c"] += (centroid - st["c"]) * min(1.0, ctx.dt / 0.35)
    st["e"] += (highs - st["e"]) * min(1.0, ctx.dt / 0.35)
    m = float(2 + round(st["c"] * 4.0))
    n = float(3 + round(st["e"] * 4.0))
    if n == m:
        n += 1.0
    return m, n


def _chladni(ctx: Ctx, cells: str):
    """A vibrating-plate figure, not a warped colour field."""
    w, h = ctx.w, ctx.h
    if w < 4 or h < 4:
        return empty(w, h)

    octant = cells == "octant"
    rows2 = h * subcell_rows() if octant else h * 2
    cols = w * 2 if octant else w

    def geo():
        y = (np.arange(rows2, dtype=np.float32)[:, None] + np.float32(0.5)) / np.float32(rows2)
        x = (np.arange(cols, dtype=np.float32)[None, :] + np.float32(0.5)) / np.float32(cols)
        return y, x

    y, x = ctx.scratch("chladni_geo", geo)
    m, n = _chladni_modes(ctx)

    sx_m = np.sin(np.float32(m * math.pi) * x)
    sy_n = np.sin(np.float32(n * math.pi) * y)
    sx_n = np.sin(np.float32(n * math.pi) * x)
    sy_m = np.sin(np.float32(m * math.pi) * y)
    z = sx_m * sy_n - sx_n * sy_m

    sharpness = np.float32(1.4 + ctx.energy * 3.2)
    nodal = np.clip(np.float32(1.0) - np.abs(z) * sharpness, 0.0, 1.0)
    nodal *= nodal

    if octant:
        return shade_cells(nodal)

    nodal = np.round(nodal * np.float32(12.0)) * np.float32(1.0 / 12.0)

    idx = ctx.ramp(nodal)
    codes = np.full((h, w), _UPPER_HALF, dtype=np.int32)
    return codes, idx[0::2], idx[1::2]


@mode("Chladni", group="fields",
      blurb="nodal interference pattern, plate modes set by the dominant pitch")
def chladni(ctx: Ctx):
    return _chladni(ctx, "half")


@mode("Chladni (o)", hidden=True, after="Chladni", group="fields",
      blurb="the same plate at eight samples a cell, nodal lines antialiased — needs Unicode 16 octants")
def chladni_fine(ctx: Ctx):
    """Chladni on octant cells."""
    return _chladni(ctx, "octant")


def _flow_modes(ctx: Ctx) -> tuple[float, float, float, float]:
    """Chladni Flow's plate modes this frame (eased, never snapped) and its slow turn."""
    centroid, highs = _centroid_highs(ctx)
    st = ctx.scratch("chladni_flow_ease", lambda: {"c": 0.3, "e": 0.5})
    st["c"] += (centroid - st["c"]) * min(1.0, ctx.dt / 0.35)
    st["e"] += (highs - st["e"]) * min(1.0, ctx.dt / 0.35)
    ang = ctx.t * 0.06
    return 2.0 + st["c"] * 4.4, 3.2 + st["e"] * 4.4, math.cos(ang), math.sin(ang)


def _chladni_flow(ctx: Ctx, cells: str):
    """A vibrating-plate figure that morphs rather than snapping."""
    w, h = ctx.w, ctx.h
    if w < 4 or h < 4:
        return empty(w, h)

    octant = cells == "octant"
    rows2 = h * subcell_rows() if octant else h * 2
    cols = w

    def geo():
        y = np.arange(rows2, dtype=np.float32)[:, None] / np.float32(max(1, rows2 - 1))
        x = np.arange(cols, dtype=np.float32)[None, :] / np.float32(max(1, cols - 1))
        return y, x

    y, x = ctx.scratch("chladni_flow_geo", geo)
    m, n, cs, sn = _flow_modes(ctx)

    ax = x - np.float32(0.5)
    by = y - np.float32(0.5)
    sx_m, sy_m = _rot_sines(m, cs, sn, ax, by)
    sx_n, sy_n = _rot_sines(n, cs, sn, ax, by)
    z = sx_m * sy_n - sx_n * sy_m

    np.abs(z, out=z)
    z *= np.float32(1.4 + ctx.energy * 3.2)
    np.subtract(np.float32(1.0), z, out=z)
    np.clip(z, 0.0, 1.0, out=z)
    z *= z
    nodal = z

    if octant:
        return shade_cells_doubled(nodal, block=12)

    nodal = np.round(nodal * np.float32(12.0)) * np.float32(1.0 / 12.0)

    idx = ctx.ramp(nodal)
    codes = np.full((h, w), _UPPER_HALF, dtype=np.int32)
    return codes, idx[0::2], idx[1::2]


@mode(
    "Chladni Flow",
    group="fields",
    blurb="a plate figure melting continuously from one resonance into the next",
)
def chladni_flow(ctx: Ctx):
    return _chladni_flow(ctx, "half")


@mode("Chladni Flow (o)", hidden=True, after="Chladni Flow", group="fields",
      blurb="the melting plate at eight samples a cell — needs Unicode 16 octants")
def chladni_flow_fine(ctx: Ctx):
    return _chladni_flow(ctx, "octant")


def _rot_sines(k: float, cs: float, sn: float, ax: np.ndarray, by: np.ndarray):
    """``sin(k*pi*xr)`` and ``sin(k*pi*yr)`` without a transcendental over the field."""
    kp = k * math.pi
    u = kp * cs * ax + kp * 0.5
    v = -kp * sn * by
    pp = kp * sn * ax + kp * 0.5
    q = kp * cs * by
    return (
        np.sin(u) * np.cos(v) + np.cos(u) * np.sin(v),
        np.sin(pp) * np.cos(q) + np.cos(pp) * np.sin(q),
    )


def _extreme_modes(ctx: Ctx, rows2: int):
    """Chladni Extreme's numbers this frame: the plate modes (capped by the grid), the turn, the
    charge a loud stretch builds, the punch a hit throws, and the caps."""
    w = ctx.w

    centroid, highs = _centroid_highs(ctx)

    st = ctx.scratch(
        "chladni_x",
        lambda: {
            "c": centroid, "e": highs, "charge": 0.0, "spin": 0.0,
            "punch": 0.0, "hit_t": -99.0,
            "level": ctx.energy,
        },
    )
    st["c"] += (centroid - st["c"]) * min(1.0, ctx.dt / 0.12)
    st["e"] += (highs - st["e"]) * min(1.0, ctx.dt / 0.12)

    groove = float(np.clip((ctx.flatness - 0.35) / 0.45, 0.0, 1.0))
    if ctx.onsets and (ctx.t - st["hit_t"]) > 0.09:
        st["hit_t"] = ctx.t
        st["punch"] = min(
            1.4, st["punch"] + (0.45 + ctx.onset_strength * 1.6) * (0.35 + groove)
        )
    st["punch"] *= math.exp(-max(ctx.dt, 0.0) / 0.16)
    punch = st["punch"]

    st["level"] += (ctx.energy - st["level"]) * min(1.0, ctx.dt / 1.5)
    drive = 1.0 if st["level"] > 0.22 else -1.0
    st["charge"] = min(1.0, max(0.0, st["charge"] + drive * ctx.dt / 8.0))
    charge = st["charge"]

    lim_m = max(2.0, w / 9.0)
    lim_n = max(2.0, rows2 / 9.0)
    m = min(1.8 + st["c"] * 5.2 + charge * 0.8, lim_m)
    n = min(2.6 + st["e"] * 5.2 + charge * 1.0, lim_n)

    st["spin"] = (
        st["spin"] + (0.06 + charge * 0.55 + punch * 1.9) * max(ctx.dt, 0.0)
    ) % (2 * math.pi)
    cs, sn = math.cos(st["spin"]), math.sin(st["spin"])

    return m, n, cs, sn, charge, punch, lim_m, lim_n


def _chladni_extreme(ctx: Ctx, cells: str):
    """``Chladni``, driven far past what a real plate would survive."""
    w, h = ctx.w, ctx.h
    if w < 4 or h < 4:
        return empty(w, h)

    octant = cells == "octant"
    rows2 = h * subcell_rows() if octant else h * 2
    cols = w

    def geo():
        by = (np.arange(rows2, dtype=np.float32)[:, None] / np.float32(max(1, rows2 - 1))) - np.float32(0.5)
        ax = (np.arange(cols, dtype=np.float32)[None, :] / np.float32(max(1, cols - 1))) - np.float32(0.5)
        return by, ax

    by, ax = ctx.scratch("chladni_x_geo", geo)
    m, n, cs, sn, charge, punch, lim_m, lim_n = _extreme_modes(ctx, rows2)

    mx, my = _rot_sines(m, cs, sn, ax, by)
    nx, ny = _rot_sines(n, cs, sn, ax, by)
    z = mx * ny - nx * my

    if charge > 0.05:
        hm = min(m * 1.7, lim_m * 1.35)
        hn = min(n * 1.7, lim_n * 1.35)
        hmx, hmy = _rot_sines(hm, cs, sn, ax, by)
        hnx, hny = _rot_sines(hn, cs, sn, ax, by)
        mix = 0.22 * charge
        z = z * (1.0 - mix) + (hmx * hny - hnx * hmy) * mix

    np.abs(z, out=z)
    z *= np.float32(1.4 + ctx.energy * 3.2 + charge * 1.0 + punch * 2.2)
    np.subtract(np.float32(1.0), z, out=z)
    np.clip(z, 0.0, 1.0, out=z)
    z *= z
    nodal = z
    if octant:
        return shade_cells_doubled(nodal, block=8)

    nodal *= np.float32(8.0)
    np.round(nodal, 0, out=nodal)
    nodal *= np.float32(1.0 / 8.0)



    idx = ctx.ramp(nodal)
    codes = np.full((h, w), _UPPER_HALF, dtype=np.int32)
    return codes, idx[0::2], idx[1::2]


@mode(
    "Chladni Extreme",
    group="fields",
    blurb="a plate driven past its modes - morphs, escalates, and snaps on the beat",
)
def chladni_extreme(ctx: Ctx):
    return _chladni_extreme(ctx, "half")


@mode("Chladni Extreme (o)", hidden=True, after="Chladni Extreme", group="fields",
      blurb="the overdriven plate at eight samples a cell — needs Unicode 16 octants")
def chladni_extreme_fine(ctx: Ctx):
    return _chladni_extreme(ctx, "octant")


#: Floats in a ``chladni_gpu`` frame: the head, the colour table.
CHLADNI_GPU_FLOATS = 16 + 17


def _chladni_frame(ctx: Ctx, head: list) -> np.ndarray:
    head = head + [0.0] * (16 - len(head))
    lut = np.asarray(ctx.ramp(np.arange(17, dtype=np.float32) / 16.0), dtype=np.float64)
    return np.concatenate([np.asarray(head, dtype=np.float64), lut]).astype(np.float32)


def chladni_gpu(ctx: Ctx) -> np.ndarray | None:
    """Chladni for a GPU (the Android app): the plate's numbers, eased exactly as for the cells, as
    ``CHLADNI_GPU_FLOATS`` float32; GridRenderer.CHLADNI_FS draws the nodal lines at the screen's own
    detail. Head: samples across and down, the variant (0), m, n, cos and sin of the turn (1, 0), the
    sharpness, the harmonic's m and n and its mix (0s), the terminal's steps (12). Colours after."""
    if ctx.w < 4 or ctx.h < 4:
        return None
    m, n = _chladni_modes(ctx)
    return _chladni_frame(ctx, [ctx.w, ctx.h * 2, 0.0, m, n, 1.0, 0.0, 1.4 + ctx.energy * 3.2, 0.0, 0.0, 0.0, 12.0])


def chladni_flow_gpu(ctx: Ctx) -> np.ndarray | None:
    """Chladni Flow for a GPU: as ``chladni_gpu``, variant 1, the plate turning."""
    if ctx.w < 4 or ctx.h < 4:
        return None
    m, n, cs, sn = _flow_modes(ctx)
    return _chladni_frame(ctx, [ctx.w, ctx.h * 2, 1.0, m, n, cs, sn, 1.4 + ctx.energy * 3.2, 0.0, 0.0, 0.0, 12.0])


def chladni_extreme_gpu(ctx: Ctx) -> np.ndarray | None:
    """Chladni Extreme for a GPU: as ``chladni_gpu``, variant 2, with the harmonic mixed in by the
    charge and the sharpness the punch adds."""
    if ctx.w < 4 or ctx.h < 4:
        return None
    rows2 = ctx.h * 2
    m, n, cs, sn, charge, punch, lim_m, lim_n = _extreme_modes(ctx, rows2)
    mix = 0.22 * charge if charge > 0.05 else 0.0
    hm, hn = min(m * 1.7, lim_m * 1.35), min(n * 1.7, lim_n * 1.35)
    sharp = 1.4 + ctx.energy * 3.2 + charge * 1.0 + punch * 2.2
    return _chladni_frame(ctx, [ctx.w, rows2, 2.0, m, n, cs, sn, sharp, hm, hn, mix, 8.0])
