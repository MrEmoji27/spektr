"""Full-field modes: waterfall, plasma, and level meters."""

from __future__ import annotations

import math

import numpy as np

from ..render import (
    shade_cells,
    subcell_rows,
)
from . import Ctx, empty, mode
from .conductor import conduct

_UPPER_HALF = ord("▀")

_HOLD_S = 1.5
_FLASH_S = 0.12
_FLASH_DOWN, _FLASH_BEAT = 1.0, 0.6
_GLIDE_S = 0.12
_DRIFT = 0.06
_SPIN_KICK, _SPIN_KICK_DOWN, _SPIN_S = 2.0, 3.2, 0.07


def _figure(c: float, e: float) -> tuple[float, float]:
    """The plate mode the music asks for: the pitch centre picks ``m``, the highs pick ``n``."""
    m = float(2 + round(c * 4.0))
    n = float(3 + round(e * 4.0))
    if n == m:
        n += 1.0
    return m, n


def _may_change(ctx: Ctx, st: dict, beat) -> bool:
    """Whether a held figure may change now: on the downbeat; with no tempo, on a hit after ``_HOLD_S``."""
    st["held"] += max(ctx.dt, 0.0)
    if ctx.silent:
        return False
    if ctx.tempo_bpm > 0.0:
        return bool(beat.down)
    return bool(ctx.onsets) and st["held"] >= _HOLD_S


def _flash(ctx: Ctx, st: dict, beat) -> float:
    """How lit the nodal lines are by the beat: full on the downbeat, most of it on a beat, gone in a blink."""
    if beat.beat and not ctx.silent:
        st["flash"] = max(st["flash"], _FLASH_DOWN if beat.down else _FLASH_BEAT)
    else:
        st["flash"] *= math.exp(-max(ctx.dt, 0.0) / _FLASH_S)
    return st["flash"]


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

    bands8 = ctx.display_bands(8).astype(np.float64)
    total = float(bands8.sum())
    centroid = float((bands8 * np.arange(8)).sum() / total / 7.0) if total > 1e-9 else 0.0
    highs = ctx.range(0.6, 1.0)

    st = ctx.scratch("chladni_ease", lambda: {"c": centroid, "e": highs, "m": None, "n": None,
                                               "held": 0.0, "flash": 0.0})
    beat = conduct(ctx, st)
    st["c"] += (centroid - st["c"]) * min(1.0, ctx.dt / 0.35)
    st["e"] += (highs - st["e"]) * min(1.0, ctx.dt / 0.35)

    if st["m"] is None:
        st["m"], st["n"] = _figure(st["c"], st["e"])
    elif _may_change(ctx, st, beat):
        m, n = _figure(st["c"], st["e"])
        if (m, n) == (st["m"], st["n"]):
            n = 3.0 + (n - 2.0) % 5.0
            if n == m:
                n = 3.0 + (n - 2.0) % 5.0
        st["m"], st["n"], st["held"] = m, n, 0.0
    m, n = st["m"], st["n"]
    flash = _flash(ctx, st, beat)

    sx_m = np.sin(np.float32(m * math.pi) * x)
    sy_n = np.sin(np.float32(n * math.pi) * y)
    sx_n = np.sin(np.float32(n * math.pi) * x)
    sy_m = np.sin(np.float32(m * math.pi) * y)
    z = sx_m * sy_n - sx_n * sy_m

    sharpness = np.float32((1.4 + ctx.energy * 3.2) * (1.0 - 0.45 * flash))
    nodal = np.clip(np.float32(1.0) - np.abs(z) * sharpness, 0.0, 1.0)
    nodal *= nodal
    if flash > 0.0:
        nodal = np.clip(nodal * np.float32(1.0 + 0.5 * flash), 0.0, 1.0)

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

    bands8 = ctx.display_bands(8).astype(np.float64)
    total = float(bands8.sum())
    centroid = float((bands8 * np.arange(8)).sum() / total / 7.0) if total > 1e-9 else 0.0
    highs = ctx.range(0.6, 1.0)

    st = ctx.scratch("chladni_flow_ease", lambda: {"c": 0.3, "e": 0.5, "m": None, "n": None, "tm": None,
                                                    "tn": None, "held": 0.0, "flash": 0.0, "ang": 0.0,
                                                    "spin": 0.0})
    beat = conduct(ctx, st)
    dt = max(ctx.dt, 0.0)
    st["c"] += (centroid - st["c"]) * min(1.0, dt / 0.35)
    st["e"] += (highs - st["e"]) * min(1.0, dt / 0.35)

    want_m, want_n = 2.0 + st["c"] * 4.4, 3.2 + st["e"] * 4.4
    if st["tm"] is None:
        st["tm"] = st["m"] = want_m
        st["tn"] = st["n"] = want_n
    elif _may_change(ctx, st, beat):
        if abs(want_m - st["tm"]) < 0.35 and abs(want_n - st["tn"]) < 0.35:
            want_m = 2.0 + (want_m - 2.0 + 1.1) % 4.4
        st["tm"], st["tn"], st["held"] = want_m, want_n, 0.0
    glide = 1.0 - math.exp(-dt / _GLIDE_S)
    st["m"] += (st["tm"] - st["m"]) * glide
    st["n"] += (st["tn"] - st["n"]) * glide
    m, n = st["m"], st["n"]

    if beat.beat and not ctx.silent:
        st["spin"] += _SPIN_KICK_DOWN if beat.down else _SPIN_KICK
    st["ang"] += (_DRIFT + st["spin"]) * dt
    st["spin"] *= math.exp(-dt / _SPIN_S)
    flash = _flash(ctx, st, beat)

    ang = st["ang"]
    cs, sn = math.cos(ang), math.sin(ang)

    ax = x - np.float32(0.5)
    by = y - np.float32(0.5)
    sx_m, sy_m = _rot_sines(m, cs, sn, ax, by)
    sx_n, sy_n = _rot_sines(n, cs, sn, ax, by)
    z = sx_m * sy_n - sx_n * sy_m

    np.abs(z, out=z)
    z *= np.float32((1.4 + ctx.energy * 3.2) * (1.0 - 0.45 * flash))
    np.subtract(np.float32(1.0), z, out=z)
    np.clip(z, 0.0, 1.0, out=z)
    z *= z
    if flash > 0.0:
        z *= np.float32(1.0 + 0.5 * flash)
        np.clip(z, 0.0, 1.0, out=z)
    nodal = z

    if octant:
        return shade_cells(np.repeat(nodal, 2, axis=1), block=12)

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


_X_FIGURES = ((2.0, 3.0), (3.0, 5.0), (4.0, 2.0), (5.0, 3.0), (3.0, 4.0), (6.0, 5.0),
              (2.0, 5.0), (5.0, 6.0), (4.0, 7.0), (7.0, 3.0))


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

    bands8 = ctx.display_bands(8).astype(np.float64)
    total = float(bands8.sum())
    centroid = float((bands8 * np.arange(8)).sum() / total / 7.0) if total > 1e-9 else 0.0
    highs = ctx.range(0.6, 1.0)

    st = ctx.scratch(
        "chladni_x",
        lambda: {
            "c": centroid, "e": highs, "charge": 0.0, "spin": 0.0,
            "punch": 0.0, "hit_t": -99.0,
            "level": ctx.energy, "figure": 0,
        },
    )
    beat = conduct(ctx, st)
    st["c"] += (centroid - st["c"]) * min(1.0, ctx.dt / 0.12)
    st["e"] += (highs - st["e"]) * min(1.0, ctx.dt / 0.12)

    groove = float(np.clip((ctx.flatness - 0.35) / 0.45, 0.0, 1.0))
    if beat.beat and not ctx.silent:
        st["figure"] = (st["figure"] + (3 if beat.down else 1)) % len(_X_FIGURES)
        st["punch"] = 1.4 if beat.down else 1.1
        st["spin"] += 0.9 if beat.down else 0.5
        st["hit_t"] = ctx.t
    elif ctx.onsets and (ctx.t - st["hit_t"]) > 0.09:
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
    fm, fn = _X_FIGURES[st["figure"]]
    m = min(fm + st["c"] * 1.6 + charge * 0.6, lim_m)
    n = min(fn + st["e"] * 1.6 + charge * 0.8, lim_n)

    st["spin"] = (
        st["spin"] + (0.06 + charge * 0.55 + punch * 2.6) * max(ctx.dt, 0.0)
    ) % (2 * math.pi)
    cs, sn = math.cos(st["spin"]), math.sin(st["spin"])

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
        return shade_cells(np.repeat(nodal, 2, axis=1), block=8)

    nodal *= np.float32(8.0)
    np.round(nodal, 0, out=nodal)
    nodal *= np.float32(1.0 / 8.0)



    idx = ctx.ramp(nodal)
    codes = np.full((h, w), _UPPER_HALF, dtype=np.int32)
    return codes, idx[0::2], idx[1::2]


@mode(
    "Chladni Extreme",
    group="fields",
    blurb="a plate driven past its modes: every beat snaps it to a new figure, the music bends it between",
)
def chladni_extreme(ctx: Ctx):
    return _chladni_extreme(ctx, "half")


@mode("Chladni Extreme (o)", hidden=True, after="Chladni Extreme", group="fields",
      blurb="the overdriven plate at eight samples a cell — needs Unicode 16 octants")
def chladni_extreme_fine(ctx: Ctx):
    return _chladni_extreme(ctx, "octant")
