"""Full-field modes: waterfall, plasma, and level meters."""

from __future__ import annotations

import math

import numpy as np

from ..palette import RAMP_STEPS
from ..render import (
    SPACE,
    cell_max,
    pack_braille,
)
from . import Ctx, empty, mode, spread

SPECTRO_COLS_PER_SEC = 60.0

_UPPER_HALF = ord("▀")
_FULL = ord("█")
_TICK = ord("┃")
_DOT = ord("·")
_BOLD_DOT = ord("•")
_FLAG = ord("▲")

@mode("VFD", group="fields", blurb="vacuum-fluorescent bargraph with phosphor afterglow")
def vfd(ctx: Ctx):
    """The other Japanese hi-fi display technology, next to the LED meters."""
    w, h = ctx.w, ctx.h
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 4 or dc < 4:
        return empty(w, h)

    buf = ctx.scratch("vfd", lambda: np.zeros((dr, dc), dtype=np.float32))

    level = spread(ctx.display_bands(), dc)
    rows = np.arange(dr - 1, -1, -1, dtype=np.float32) / dr
    bar = (level[None, :] > rows[:, None]).astype(np.float32)

    decay = float(np.exp(-max(ctx.dt, 0.0) / 0.12))
    buf *= decay
    np.maximum(buf, bar, out=buf)

    dots = buf > 0.04
    codes = pack_braille(dots)
    cidx = ctx.ramp(cell_max(buf * dots))
    return codes, cidx


def _vu_level(ctx: Ctx) -> np.ndarray:
    """Per-channel loudness, weighted like a real VU rather than flat."""
    weight = np.linspace(0.55, 1.25, len(ctx.bands_l))
    return np.array(
        [
            float(np.clip((ctx.bands_l * weight).mean() * 1.5, 0.0, 1.0)),
            float(np.clip((ctx.bands_r * weight).mean() * 1.5, 0.0, 1.0)),
        ]
    )


#: With react "hits" the bands carry each hit's lift, and the meters read the bands: on a loud
#: 160 BPM acid track they sat pinned in the red. 0.65 was right while the fast attack ran on every
#: hit; with it on the big hits only, 0.85 puts them where they were without hits.
HITS_SCALE = 0.85


def _meter_level(ctx: Ctx, env, jolt: float) -> np.ndarray:
    """The meters' reading: as before without hits; with them, rescaled and jolted by the kick."""
    lvl = _vu_level(ctx)
    if ctx.hits is None:
        return lvl
    return np.minimum(1.0, lvl * HITS_SCALE + jolt * float(env[0]))


def _peak_hold(st: dict, lvl: np.ndarray, dt: float) -> np.ndarray:
    """Instant attack, held, then a slow fall — the mechanical meter's ballistic."""
    rise = lvl >= st["peak"]
    st["peak"][rise] = lvl[rise]
    st["hold"][rise] = 0.9
    st["hold"][~rise] -= dt
    falling = st["hold"] <= 0
    st["peak"][falling] = np.maximum(lvl[falling], st["peak"][falling] - 0.7 * dt)
    return st["peak"]


def _needle_advance(ctx: Ctx) -> dict:
    """One frame of the music into the meter: the level with the kick's jolt, the peak held then
    falling, a change's flash, the hats' shine, and the angles they make. The terminal's glyphs
    and the tablet's GPU (``needle_gpu``) both draw from this."""
    st = ctx.scratch("needle_peak", lambda: {"peak": np.zeros(2), "hold": np.zeros(2)})
    env = ctx.hit_env()
    # A kick jolts the needle, as a real one jumps on a hard transient.
    lvl = _meter_level(ctx, env, 0.18)
    peak = _peak_hold(st, lvl, ctx.dt)
    level = float(lvl.mean())
    peak_level = float(peak.max())
    flash = st.setdefault("flash", -1e9)
    if ctx.changed():
        st["flash"] = flash = ctx.t
    lo, hi = math.radians(160.0), math.radians(20.0)
    return {
        "level": level, "env": env,
        "lit": max(0.0, 1.0 - (ctx.t - flash) / 0.3), "shine": float(max(env[3], env[4])),
        "lo": lo, "hi": hi, "sweep": lo + (hi - lo) * level,
        "peak_sweep": lo + (hi - lo) * min(1.0, peak_level), "red_from": lo + (hi - lo) * 0.78,
    }


#: The ticks' places along the scale.
NEEDLE_TICKS = (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)

#: Floats in a ``needle_gpu`` frame.
NEEDLE_GPU_FLOATS = 24


def needle_gpu(ctx: Ctx):
    """Needle for a GPU (the Android app): the ballistics advanced exactly as for the glyphs, then
    ``NEEDLE_GPU_FLOATS`` float32, and the shader draws the meter at the screen's own detail: a thin
    arc with its red zone bolder, the six ticks and finer ones between, a tapered needle, the peak
    flag, the pivot. Grid width and height in cells, a cell's height over its width, the radius in
    cell heights, the needle's angle, the peak's, where the red starts, the scale's two ends; then
    palette indexes: the arc, the red, the needle, the flag, the pivot, the six ticks.
    ``None`` when small."""
    w, h = ctx.w, ctx.h
    if w < 20 or h < 6:
        return None
    m = _needle_advance(ctx)
    radius = max(2.0, min(h - 1.5, (w * 0.5) * 0.5 - 1.0))
    pal = ctx.palette
    out = np.zeros(NEEDLE_GPU_FLOATS, dtype=np.float64)
    out[:9] = (w, h, ctx.cell_aspect, radius, m["sweep"], m["peak_sweep"], m["red_from"], m["lo"], m["hi"])
    out[9] = pal.index(min(1.0, 0.2 + 0.5 * m["shine"] + 0.8 * m["lit"]))
    out[10] = RAMP_STEPS - 1
    out[11] = int(np.asarray(ctx.ramp(np.clip(np.float32(0.25 + m["level"]), 0.0, 1.0))).ravel()[0])
    out[12] = RAMP_STEPS - 1
    out[13] = pal.index(min(1.0, 0.45 + 0.55 * max(m["lit"], float(m["env"][0]))))
    out[14:20] = [pal.index(0.3 + 0.5 * f) for f in NEEDLE_TICKS]
    return out.astype(np.float32)


@mode("Needle", group="stereo", blurb="analogue VU — one sweeping needle, one red zone")
def needle(ctx: Ctx):
    """A hardware VU meter: pivot, arc, red zone, and a peak flag."""
    w, h = ctx.w, ctx.h
    if w < 20 or h < 6:
        return empty(w, h)

    def geo():
        cx = (w - 1) / 2.0
        cy = h - 1.0
        dx = (np.arange(w, dtype=np.float64) - cx) * (1.0 / ctx.cell_aspect)   # cells to heights
        dy = cy - np.arange(h, dtype=np.float64)
        dist = np.sqrt(dx[None, :] ** 2 + dy[:, None] ** 2)
        ang = np.arctan2(dy[:, None] + np.zeros_like(dx)[None, :], dx[None, :] + np.zeros_like(dy)[:, None])
        radius = max(2.0, min(h - 1.5, (w * 0.5) * 0.5 - 1.0))
        return dist, ang, radius

    dist, ang, radius = ctx.scratch("needle", geo)
    m = _needle_advance(ctx)
    level, lit, shine, env = m["level"], m["lit"], m["shine"], m["env"]
    lo, hi, sweep, peak_sweep, red_from = m["lo"], m["hi"], m["sweep"], m["peak_sweep"], m["red_from"]

    on_arc = (np.abs(dist - radius) < 0.75) & (ang <= lo) & (ang >= hi)
    red = on_arc & (ang <= red_from)

    codes, cidx = empty(w, h)
    codes[on_arc] = _DOT
    # Snares and hats light the arc; a change lights all of it.
    cidx[on_arc] = ctx.palette.index(min(1.0, 0.2 + 0.5 * shine + 0.8 * lit))
    codes[red] = _BOLD_DOT
    cidx[red] = RAMP_STEPS - 1

    tol_tick = 1.0 / np.maximum(dist, 1.0)
    for frac in NEEDLE_TICKS:
        a = lo + (hi - lo) * frac
        tick = (np.abs(ang - a) < tol_tick) & (np.abs(dist - radius * 0.86) < 0.8)
        codes[tick] = _TICK
        cidx[tick] = ctx.palette.index(0.3 + 0.5 * frac)

    tol = 1.1 / np.maximum(dist, 1.0)
    shaft = (np.abs(ang - sweep) < tol) & (dist <= radius * 0.92)
    codes[shaft] = _FULL
    cidx[shaft] = ctx.ramp(np.clip(0.25 + level, 0.0, 1.0))

    flag = (np.abs(ang - peak_sweep) < tol_tick * 0.8) & (np.abs(dist - radius * 1.04) < 0.8)
    codes[flag] = _FLAG
    cidx[flag] = RAMP_STEPS - 1

    pivot = dist < 1.6
    codes[pivot] = _FULL
    cidx[pivot] = ctx.palette.index(min(1.0, 0.45 + 0.55 * max(lit, float(env[0]))))
    return codes, cidx


@mode("VU", group="stereo", blurb="big L/R LED meters with peak hold")
def vu(ctx: Ctx):
    w, h = ctx.w, ctx.h
    if w < 12 or h < 4:
        return empty(w, h)

    def init():
        return {"peak": np.zeros(2), "hold": np.zeros(2)}

    st = ctx.scratch("vu", init)

    env = ctx.hit_env()
    # A kick throws both bars up; snares and hats flare the peak markers.
    lvl = _meter_level(ctx, env, 0.12)
    _peak_hold(st, lvl, ctx.dt)
    flare = float(max(env[3], env[4])) > 0.5

    codes, cidx = empty(w, h)

    gap = 1 if h >= 6 else 0
    band_h = max(1, (h - gap) // 2)
    top = 0
    bottom = band_h + gap

    xs = np.arange(w)
    heat = ctx.ramp(xs / max(1, w - 1))
    gutter = (xs % 4) == 3

    for ch, y0 in ((0, top), (1, bottom)):
        n_lit = int(round(lvl[ch] * w))
        lit = (xs < n_lit) & ~gutter
        y1 = min(h, y0 + band_h)
        if y1 <= y0:
            continue
        rows = slice(y0, y1)
        codes[rows, lit] = _FULL
        cidx[rows] = heat

        px = int(round(st["peak"][ch] * (w - 1)))
        if px > 0:
            codes[rows, px] = _FULL if flare else _TICK
            cidx[rows, px] = RAMP_STEPS - 1
            if flare and px + 1 < w:
                codes[rows, px + 1] = _TICK
                cidx[rows, px + 1] = RAMP_STEPS - 1

    if gap:
        codes[band_h] = SPACE
    return codes, cidx
