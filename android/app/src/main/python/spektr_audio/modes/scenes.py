"""Scene modes — things with a horizon, a depth axis, or their own particles."""

from __future__ import annotations

import math

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from ..palette import RAMP_STEPS
from ..render import (
    SPACE,
    cell_max,
    frac,
    pack_braille,
)
from . import (
    Ctx,
    band_columns,
    bg_contrast,
    contrast_ramp,
    empty,
    mode,
    spread,
    wild_beat,
)
from . import (
    angular_lut as _angular_lut,
)
from . import (
    polar_grid as _polar,
)
from .conductor import conduct


def _decay(value: float, dt: float, tau: float) -> float:
    return value * math.exp(-dt / tau)

_FULL = ord("█")

_RETRO_STRIPE_HZ = 0.35
#: With a tempo the floor and the sun's stripes move in a step on each beat, eased in this long,
#: and rest between: sliding at a steady speed they buried the kick (beat contrast 1.1).
_RETRO_STEP_S = 0.07


def _retro_advance(ctx: Ctx, horizon: int):
    """One frame of the music into the sunset: the kick's surge, the sun's stripes sliding, the
    floor scrolling, the stars twinkling on the hats. Returns (state, the conductor's reading).
    The terminal's drawing and the tablet's GPU (``retro_gpu``) both start from this."""
    dc = ctx.dot_cols
    sc = ctx.scratch("retro_scroll", lambda: {"v": 0.0, "surge": 0.0, "stripe": 0.0,
                                              "v_to": 0.0, "stripe_to": 0.0,
                                              "stars": None, "twinkle": None})
    m = conduct(ctx, sc)
    dt = max(ctx.dt, 0.0)
    sc["surge"] = _decay(sc["surge"], dt, 0.2) + 1.6 * m.kick
    lines_per_beat = 0.0 if ctx.silent else 0.4 + 1.2 * m.intensity
    seen, sc["drops"] = sc.get("drops", ctx.drops), ctx.drops
    if ctx.drops != seen:
        # The drop: the floor lurches two lines and the stripes half a step, at once.
        sc["v_to"] = sc["v"] + 2.0
        sc["stripe_to"] = sc["stripe"] + 0.5
    if ctx.tempo_bpm > 0.0 and not ctx.silent:
        if m.beat:
            sc["v_to"] += lines_per_beat
            sc["stripe_to"] += _RETRO_STRIPE_HZ * m.beat_s
        sc["v_to"] += 0.35 * m.kick
        k = 1.0 - math.exp(-dt / _RETRO_STEP_S)
        sc["v"] += (sc["v_to"] - sc["v"]) * k
        sc["stripe"] += (sc["stripe_to"] - sc["stripe"]) * k
    else:
        sc["v"] += (lines_per_beat / m.beat_s + sc["surge"]) * dt
        sc["stripe"] += dt * _RETRO_STRIPE_HZ
        sc["v_to"], sc["stripe_to"] = sc["v"], sc["stripe"]
    for key in ("v", "stripe"):
        whole = math.floor(sc[key])
        sc[key] -= whole
        sc[key + "_to"] -= whole
    if sc["stars"] is None or sc["stars"][0].max(initial=0) >= horizon:
        rng = np.random.default_rng(41)
        n = max(8, dc // 6)
        sc["stars"] = (rng.integers(0, max(1, horizon - 2), n), rng.integers(0, dc, n), rng)
        sc["twinkle"] = np.zeros(n)
    sy, sx, srng = sc["stars"]
    sc["twinkle"] *= math.exp(-dt / 0.25)
    if m.hat:
        sc["twinkle"][srng.integers(0, sy.size, 3)] = 1.0
    return sc, m


#: Floats in a ``retro_gpu`` frame: the head, 32 stars of four, the colour table.
RETRO_GPU_FLOATS = 16 + 4 * 32 + 17


def retro_gpu(ctx: Ctx):
    """Retro for a GPU (the Android app): the music advanced exactly as for the dots, then
    ``RETRO_GPU_FLOATS`` float32; ``retro_gpu_bytes`` sends the spectrum one level a column. The
    shader draws the striped sun, the floor's perspective lines and its scrolling rows (smoothly,
    where the terminal snaps them to dots), the spectrum's skyline and the twinkling stars.

    Head: design width and height, the horizon row, the stripes' slide, the floor's scroll, the
    intensity, the surge, how many stars, 0s. A star: column, row, light, 0 (32 at most, the
    brightest). Then the colour for each sixteenth of light."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 12 or dc < 12:
        return None
    horizon = max(2, dr * 2 // 5)
    sc, m = _retro_advance(ctx, horizon)
    sy, sx, _ = sc["stars"]
    tw = sc["twinkle"]
    on = np.flatnonzero(tw > 0.15)
    on = on[np.argsort(-tw[on])][:32]
    out = np.zeros(RETRO_GPU_FLOATS, dtype=np.float64)
    out[:8] = (dc, dr, horizon, sc["stripe"], sc["v"], float(m.intensity), sc["surge"], on.size)
    for k, i in enumerate(on):
        out[16 + 4 * k:19 + 4 * k] = (sx[i], sy[i], 0.5 + 0.4 * tw[i])
    out[16 + 128:] = ctx.ramp(np.arange(17, dtype=np.float32) / 16.0)
    sc["gpu_levels"] = spread(ctx.display_bands(), dc)
    return out.astype(np.float32)


def retro_gpu_bytes(ctx: Ctx, town: bool) -> bytes:
    """After ``retro_gpu``: the spectrum spread over the columns, float32 a column."""
    sc = ctx.state.get(("retro_scroll", ctx.w, ctx.h))
    if sc is None or "gpu_levels" not in sc:
        return b""
    return np.asarray(sc["gpu_levels"], dtype="<f4").tobytes()


@mode("Retro", group="scenes", blurb="sunset grid, with the spectrum as the horizon")
def retro(ctx: Ctx):
    """The other mode that was still a nested Python loop — 18 ms per frame at 200x50, and the reason fullscreen Retro was dropping to 33 fps."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 12 or dc < 12:
        return empty(ctx.w, ctx.h)

    horizon = max(2, dr * 2 // 5)
    floor_r = dr - horizon
    cx = (dc - 1) / 2.0

    rows = np.arange(dr)[:, None]
    cols = np.arange(dc)[None, :]

    grid = np.zeros((dr, dc), dtype=np.int8)

    sc, m = _retro_advance(ctx, horizon)
    sun_r = horizon * 0.85
    rd = (horizon - rows).astype(np.float64)
    above = (rows < horizon) & (rd <= sun_r)
    hw = np.sqrt(np.maximum(sun_r * sun_r - rd * rd, 0.0))

    band_zone = sun_r * 0.62
    period = max(3.0, sun_r * 0.17)
    sink = np.clip(1.0 - rd / max(band_zone, 1e-6), 0.0, 1.0)
    slit = np.clip(period * (0.22 + sink * 0.28), 0.8, 3.0)
    shifted = rd + sc["stripe"] * period
    into_period = shifted - np.floor(shifted / period) * period
    banded = (rd < band_zone) & (into_period < slit)

    sun = above & (np.abs(cols - cx) <= hw) & ~banded
    grid[sun] = 3

    grid[horizon, :] = 1

    below = np.arange(horizon + 1, dr)
    if below.size:
        t_ = ((below - horizon) / max(1, floor_r - 1))[:, None]
        bx = (np.arange(19) * (dc - 1) / 18.0)[None, :]
        ix = np.rint(cx + (bx - cx) * t_).astype(np.int32)
        ok = (ix >= 0) & (ix < dc)
        yy = np.repeat(below[:, None], 19, axis=1)
        grid[yy[ok], ix[ok]] = 1

    scroll = sc["v"]
    z = frac((np.arange(10) + scroll) / 10.0)
    ys = horizon + 1 + (z * z * max(1, floor_r - 2)).astype(np.int32)
    ys = ys[(ys > horizon) & (ys < dr)]
    grid[ys, :] = 1

    levels = spread(ctx.display_bands(), dc)
    max_wv = horizon * 0.85
    wy = np.clip(horizon - (np.maximum(levels, 0.03) * max_wv).astype(np.int32), 0, dr - 1)
    prev = np.empty_like(wy)
    prev[0] = wy[0]
    prev[1:] = wy[:-1]
    lo = np.minimum(wy, prev)[None, :]
    hi = np.maximum(wy, prev)[None, :]
    grid[(rows >= lo) & (rows <= hi)] = 2

    sy, sx, srng = sc["stars"]
    shine = sc["twinkle"] > 0.15
    free = shine & (grid[sy, sx] == 0)
    grid[sy[free], sx[free]] = 4

    dots = grid != 0
    codes = pack_braille(dots)

    heat = np.zeros((dr, dc), dtype=np.float64)
    heat[grid == 1] = 0.08 + 0.14 * m.intensity + 0.1 * min(1.0, sc["surge"])
    heat[sy[free], sx[free]] = 0.5 + 0.4 * sc["twinkle"][free]
    sun_heat = 0.34 + 0.38 * np.clip(1.0 - rd / max(sun_r, 1e-6), 0.0, 1.0)
    heat = np.where(grid == 3, np.broadcast_to(sun_heat, heat.shape), heat)
    heat[grid == 2] = 1.0
    cidx = ctx.ramp(cell_max(heat))
    return codes, cidx


def _aurora_advance(ctx: Ctx):
    """One frame of the music into the ribbon: the kick, the snare's ripple, the hat's sparkle,
    the downbeat's flare. Returns (those, the conductor's reading)."""
    sk = ctx.scratch("aurora_beat", lambda: {"kick": 0.0, "ripple": 0.0, "hat": 0.0, "flare": 0.0})
    m = conduct(ctx, sk)
    dt = max(ctx.dt, 0.0)
    sk["kick"] = max(_decay(sk["kick"], dt, 0.25), m.kick)
    sk["ripple"] = max(_decay(sk["ripple"], dt, 0.45), m.snare)
    sk["hat"] = max(_decay(sk["hat"], dt, 0.15), m.hat)
    sk["flare"] = max(_decay(sk["flare"], dt, 0.4), 1.0 if (m.down or m.drop) else 0.0)
    return sk, m


#: Floats in an ``auroras_gpu`` frame: the head, 14 bands, the colour table.
AURORA_GPU_FLOATS = 16 + 16 + 17


def auroras_gpu(ctx: Ctx):
    """Auroras for a GPU (the Android app): the music advanced exactly as for the dots, then
    ``AURORA_GPU_FLOATS`` float32; the shader works the ribbon out per pixel, its columns' weights
    from the bands, sheared by the sway, lit by a grain. ``None`` when small. Head: design width and
    height, time, how many bands, lows, treble, pulse, intensity, kick, ripple, hat, flare, 0s.
    Then the bands (16 slots), then the colours."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 12 or dc < 16:
        return None
    n = int(np.clip(dc // 26, 6, 14))
    lows = ctx.range(0.00, 0.20)
    treble = ctx.range(0.60, 1.00)
    sk, m = _aurora_advance(ctx)
    head = [dc, dr, float(ctx.t), n, lows, treble, float(ctx.pulse), float(m.intensity), sk["kick"],
            sk["ripple"], sk["hat"], sk["flare"], 0.0, 0.0, 0.0, 0.0]
    bands = np.zeros(16)
    bands[:n] = ctx.display_bands(n)
    lut = np.asarray(ctx.ramp(np.arange(17, dtype=np.float32) / 16.0), dtype=np.float64)
    return np.concatenate([np.asarray(head, dtype=np.float64), bands, lut]).astype(np.float32)


@mode("Auroras", group="scenes", blurb="a light ribbon whose lower rim rides the spectrum")
def auroras(ctx: Ctx):
    """A ribbon of light across the sky, its lower rim riding the spectrum."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 12 or dc < 16:
        return empty(ctx.w, ctx.h)

    n = int(np.clip(dc // 26, 6, 14))
    lows = ctx.range(0.00, 0.20)
    treble = ctx.range(0.60, 1.00)
    sk, m = _aurora_advance(ctx)

    cols = np.arange(dc, dtype=np.float32)
    lv = ctx.display_bands(n).astype(np.float32)
    spacing = dc / n

    wsum = np.full(dc, 1e-3, dtype=np.float32)
    bsum = np.zeros(dc, dtype=np.float32)
    hsum = np.zeros(dc, dtype=np.float32)
    gsum = np.zeros(dc, dtype=np.float32)
    for i in range(n):
        level = float(lv[i])
        centre = (i + 0.5) * spacing + math.sin(ctx.t * (0.21 + 0.06 * i) + i * 2.1) * spacing * 0.35
        d = np.abs(cols - centre)
        edge = np.clip(1.0 - d / (spacing * 0.9), 0.0, 1.0)
        w = edge * edge + np.float32(0.02)
        wsum += w
        gsum += w * (0.18 + 0.82 * level) * np.float32(1.0 + 0.15 * ctx.pulse)
        bsum += w * (0.34 + 0.52 * level)
        hsum += w * (0.26 + 0.40 * level)
    inv_w = 1.0 / wsum
    bright = gsum * inv_w
    bottom = bsum * inv_w
    inv_h = 1.0 / np.maximum(hsum * inv_w, 1e-3)

    bright *= 0.66 + 0.34 * np.sin(cols * (0.8 * (160.0 / dc)) + ctx.t * 0.5).astype(np.float32)
    bright *= np.float32((0.6 + 0.55 * m.intensity) * (1.0 + 0.25 * sk["flare"]))

    bright3 = np.tile(bright, 3)
    boh3 = np.tile(bottom * inv_h, 3)
    inv_h3 = np.tile(inv_h, 3)

    y = np.arange(dr, dtype=np.float32) / max(1, dr - 1)
    sway = min((0.03 + 0.10 * treble + 0.12 * sk["ripple"]) * dc, dc * 0.9)
    shift = (
        np.sin(y * 3.1 + ctx.t * 0.9) * sway
        + np.sin(y * 7.7 - ctx.t * 0.55) * sway * 0.4
    )
    off = np.clip((shift + dc).astype(np.int32), 0, 2 * dc)
    bright_sheared = sliding_window_view(bright3, dc)[off]
    boh_sheared = sliding_window_view(boh3, dc)[off]
    inv_h_sheared = sliding_window_view(inv_h3, dc)[off]

    u = boh_sheared - y[:, None] * inv_h_sheared
    rim = np.clip(1.0 - u * np.float32(5.0), 0.0, 1.0)

    gain = np.float32(0.55 + 0.75 * lows + 0.4 * sk["kick"])
    rim *= np.float32(0.90)
    rim += np.float32(0.16) + np.float32(0.34) * (1.0 - u)
    rim *= gain
    heat = bright_sheared
    heat *= rim
    heat *= (u >= 0.0) & (u <= 1.0)

    grain = ctx.scratch(
        "aurora_grain",
        lambda: np.random.default_rng(31).random((dr, dc)).astype(np.float32),
    )
    lit = grain < heat * np.float32(1.9)
    if sk["hat"] > 0.1:
        rim_zone = (u >= 0.0) & (u <= 0.12)
        lit |= rim_zone & (grain > np.float32(1.0 - 0.06 * sk["hat"]))

    codes = pack_braille(lit)
    shade = np.clip(heat, 0.0, 1.0)
    cidx = ctx.ramp(np.round(cell_max(shade) * 16.0) * (1.0 / 16.0))
    return codes, cidx


@mode("Keys", group="scenes", blurb="a lit keyboard; struck bands scroll away as falling notes")
def keys(ctx: Ctx):
    """A piano roll, not another bar chart."""
    w, h = ctx.w, ctx.h
    if w < 16 or h < 8:
        return empty(w, h)

    n = min(ctx.n_display, max(4, w // 3))
    col_band, active = band_columns(w, n)
    lv = ctx.display_bands(n)
    roll_h = h - 2

    def spawn():
        return {"roll": np.zeros((roll_h, n), dtype=np.float32), "held": np.zeros(n, dtype=bool)}

    st = ctx.scratch("keys", spawn)
    if st["roll"].shape[1] != n:
        st["roll"] = np.zeros((roll_h, n), dtype=np.float32)
        st["held"] = np.zeros(n, dtype=bool)
    roll = st["roll"]

    struck = (lv > 0.24) & ~st["held"]
    st["held"] = lv > 0.16

    acc = ctx.scratch("keys_acc", lambda: {"v": 0.0})
    m = conduct(ctx, acc)
    acc["v"] += roll_h / (8.0 * m.beat_s) * ctx.dt
    shift = min(int(acc["v"]), roll_h)
    if shift:
        acc["v"] -= shift
        roll[: roll_h - shift] = roll[shift:]
        roll[roll_h - shift :] = 0.0

    roll *= 0.995
    strike = np.where(lv > 0.16, np.maximum(lv, np.where(struck, 1.0, 0.0)), 0.0)
    third = max(1, n // 3)
    for drum, keys_hit in (("kick", slice(0, third)), ("snare", slice(third, n - third)),
                           ("hat", slice(n - third, n))):
        s = getattr(m, drum)
        if s:
            strike[keys_hit] = np.maximum(strike[keys_hit], 0.55 + 0.45 * s)
    if m.down and not ctx.silent:
        strike = np.maximum(strike, 0.1)
    roll[-1] = np.maximum(roll[-1], strike)

    roll_wide = np.where(active[None, :], roll[:, col_band], 0.0)
    lit = roll_wide > 0.05

    codes = np.full((h, w), SPACE, dtype=np.int32)
    cidx = np.zeros((h, w), dtype=np.int32)
    codes[:roll_h][lit] = _FULL
    cidx[:roll_h] = ctx.ramp(roll_wide)

    key0, key1 = h - 2, h - 1
    pressed = active & (lv[col_band] > 0.16)
    idle = active & ~pressed
    codes[key0, active] = _FULL
    codes[key1, active] = _FULL
    cidx[key0, idle] = ctx.palette.index(0.28)
    cidx[key1, idle] = ctx.palette.index(0.20)
    press_heat = ctx.ramp(np.clip(lv[col_band], 0.0, 1.0))
    cidx[key0, pressed] = press_heat[pressed]
    cidx[key1, pressed] = press_heat[pressed]
    return codes, cidx


def _tunnel_geometry(dr: int, dc: int, dist, turn, max_r, ring_gap: float = 3.5) -> dict:
    """Everything about a wireframe corridor of this size that does not move."""
    cy, cx = dr / 2.0, dc / 2.0
    s = np.float32(cy / max(cx, 1.0))
    yy = (np.arange(dr, dtype=np.float32) - np.float32(cy))[:, None]
    xx = (np.arange(dc, dtype=np.float32) - np.float32(cx))[None, :]
    safe = np.maximum(dist, np.float32(0.5))
    near = np.clip(dist / np.float32(max_r), 0.0, 1.0)

    grad = np.sqrt((s * s) * (xx * s) ** 2 + yy * yy) / safe
    per_dot = np.float32(0.55 * max_r) * grad / (safe * safe)
    cut = np.float32(math.sqrt(ring_gap * 0.55 * max_r))
    tail = cut if ring_gap >= 3.5 else np.float32(0.6) * cut
    ring_fade = np.clip((dist - cut) / tail, 0.0, 1.0)

    spoke = np.rint(turn * np.float32(16.0)).astype(np.int32) % 16
    k = spoke.astype(np.float32) * np.float32(2.0 * math.pi / 16.0)
    ux, uy = np.cos(k) / s, np.sin(k)
    norm = np.sqrt(ux * ux + uy * uy)
    perp = np.abs(xx * uy - yy * ux) / norm
    step = np.float32(2.0 * math.pi / 16.0)
    fuse = np.float32(2.5)
    hole = np.float32(min(0.25 * max_r, max(0.07 * max_r, 3.0 / float(step))))
    dots = np.sqrt(xx * xx + yy * yy)
    reach_in = np.where(spoke % 4 == 0, fuse / (4 * step),
                        np.where(spoke % 2 == 0, fuse / (2 * step), fuse / step)).astype(np.float32)
    outer = (perp <= np.float32(0.55) + np.float32(0.45) * near) & (dist > hole)
    inner = (perp <= np.float32(0.5)) & (dist <= hole) & (dots >= reach_in)
    walls = outer | inner
    edge = dots * hole / np.maximum(dist, np.float32(1e-3))
    fade = np.clip((dots - reach_in) / np.maximum(edge - reach_in, np.float32(1e-3)), 0.0, 1.0)
    spoke_value = np.where(
        outer, np.float32(0.25) + np.float32(0.35) * np.clip((dist - hole) / np.float32(0.8 * max_r), 0.0, 1.0),
        np.float32(0.0)).astype(np.float32)
    spoke_fade = np.where(inner, fade ** np.float32(1.5), np.float32(0.0)).astype(np.float32)

    return {
        "depth055": (np.float32(max_r) / np.maximum(dist, np.float32(0.9)) * np.float32(0.55)).astype(np.float32),
        "ring_base": (per_dot * (np.float32(0.55) + np.float32(0.30) * near)).astype(np.float32),
        "ring_loud": (per_dot * np.float32(1.10)).astype(np.float32),
        "ring_depth_cut": float(0.55 * max_r / cut),
        "ring_value": (ring_fade * (np.float32(0.25 if ring_gap >= 3.5 else 0.5)
                                    + np.float32(0.75 if ring_gap >= 3.5 else 0.5) * near)).astype(np.float32),
        "walls": walls,
        "spoke_value": spoke_value,
        "spoke_fade": spoke_fade,
        "per_dot": per_dot.astype(np.float32),
        "ring_floor": np.where(dist < np.float32(3.0) * cut, per_dot * np.float32(_TUNNEL_RING_FLOOR), np.float32(0.0)).astype(np.float32)
        if ring_gap < 3.5 else None,
    }


def _tunnel_advance(ctx, inward: bool):
    """One frame of the music into the pipe: the surge a kick throws, the kick, the snare, the
    downbeat's ring, how far the ribs have travelled. Returns (phase, the conductor's reading, the
    ribs' shift). The terminal's drawing and the tablet's GPU (``tunnel_gpu``) both start here."""
    phase = ctx.scratch("tunnel{}_phase".format("_in" if inward else ""),
                        lambda: {"v": 0.0, "surge": 0.0, "kick": 0.0, "snare": 0.0, "ring": 0.0})
    m = conduct(ctx, phase)
    dt = max(ctx.dt, 0.0)
    phase["surge"] = _decay(phase["surge"], dt, 0.25) + 2.0 * m.kick + (3.0 if m.drop else 0.0)
    phase["kick"] = max(_decay(phase["kick"], dt, 0.18), m.kick)
    phase["snare"] = max(_decay(phase["snare"], dt, 0.15), m.snare, 0.2 * m.hat)
    phase["ring"] = max(_decay(phase["ring"], dt, 0.3), 1.0 if (m.down or m.drop) else 0.0)
    travel = _TUNNEL_IDLE_RIBS_PER_S if ctx.silent else (0.5 + 1.0 * m.intensity) / m.beat_s
    phase["v"] += (travel + phase["surge"]) * dt
    direction = -1 if inward else 1
    return phase, m, np.float32(direction * (phase["v"] % 1.0))


#: Floats in a ``tunnel_gpu`` frame: the head, 16 bands, the colour table.
TUNNEL_GPU_FLOATS = 16 + 16 + 17


def _tunnel_gpu(ctx, inward: bool):
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 8 or dc < 8:
        return None
    n = min(16, ctx.n_display)
    phase, m, shift = _tunnel_advance(ctx, inward)
    lo = _faint_walk_point(ctx.palette, _TUNNEL_FADE_FLOOR, 3.0)
    head = [dc, dr, float(shift), phase["kick"], phase["snare"], phase["ring"], float(m.intensity),
            float(ctx.t * 0.024) % 1.0, n, lo] + [0.0] * 6
    bands = np.zeros(16)
    bands[:n] = ctx.display_bands(n)
    lut = contrast_ramp(ctx.palette, np.arange(17) / 16.0, faint=_TUNNEL_FADE_FLOOR)
    return np.concatenate([np.asarray(head, dtype=np.float64), bands, lut]).astype(np.float32)


def tunnel_gpu(ctx):
    """Tunnel for a GPU (the Android app): the music advanced exactly as for the dots, then
    ``TUNNEL_GPU_FLOATS`` float32. The shader builds the pipe itself, at the screen's own detail.
    Head: design width and height, the ribs' shift, kick, snare, the downbeat's ring, intensity,
    the band table's spin, how many bands, the faint floor's walk point, 0s. Then the bands (16
    slots), then the colour for each sixteenth of light."""
    return _tunnel_gpu(ctx, inward=False)


def tunnel_in_gpu(ctx):
    """Tunnel In for a GPU: as ``tunnel_gpu``, the ribs coming at you."""
    return _tunnel_gpu(ctx, inward=True)


def _tunnel(ctx, inward: bool):
    """Ribs travel down the pipe at an audio-reactive speed."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 8 or dc < 8:
        return empty(ctx.w, ctx.h)

    dist, turn, max_r = _polar(ctx)

    geo = ctx.scratch("tunnel_rings", lambda: _tunnel_geometry(dr, dc, dist, turn, max_r, _TUNNEL_RING_GAP))

    n = min(16, ctx.n_display)
    phase, m, shift = _tunnel_advance(ctx, inward)
    f = geo["depth055"] - shift
    centre = np.rint(f)
    np.subtract(f, centre, out=f)
    np.abs(f, out=f)
    # A rib's reach is at most 0.14 (or the ring floor), so only dots that close to a ring can be
    # on one: the band energy, the reach and the rib shade are worked out on those dots only.
    floor = geo.get("ring_floor")
    most = np.float32(0.14) if floor is None else np.maximum(np.float32(0.14), floor)
    cand = np.flatnonzero(f <= most)
    lut, aidx = _angular_lut(ctx, turn.ravel()[cand], n, ctx.t * 0.024)
    nrg = lut[aidx].astype(np.float32, copy=False)
    reach = geo["ring_loud"].ravel()[cand] * (nrg + np.float32(0.6 * phase["kick"]))
    reach += geo["ring_base"].ravel()[cand]
    np.minimum(reach, np.float32(0.14), out=reach)
    if floor is not None:
        np.maximum(reach, floor.ravel()[cand], out=reach)
    rib_c = f.ravel()[cand] <= reach
    rib_c &= (centre.ravel()[cand] + shift) <= np.float32(geo["ring_depth_cut"])
    ribs = np.zeros(f.shape, dtype=bool)
    ribs.ravel()[cand] = rib_c

    lit = ribs | geo["walls"]
    codes = pack_braille(lit)

    shade_c = nrg * np.float32(0.55)
    shade_c += np.float32(0.3 + 0.15 * m.intensity + 0.35 * phase["ring"])
    shade_c *= geo["ring_value"].ravel()[cand]
    shade_c *= rib_c
    shade = np.zeros(f.shape, dtype=np.float32)
    shade.ravel()[cand] = shade_c
    np.maximum(shade, geo["spoke_value"] * np.float32(1.0 + 0.8 * phase["snare"]), out=shade)
    lo = _faint_walk_point(ctx.palette, _TUNNEL_FADE_FLOOR, 3.0)
    shade *= np.float32(1.0 - lo)
    shade += np.float32(lo)
    np.multiply(shade, lit, out=shade)
    fade = geo["spoke_fade"] * np.float32(lo + (1.0 - lo) * 0.25)
    np.maximum(shade, fade, out=shade)
    return codes, contrast_ramp(ctx.palette, cell_max(shade), faint=_TUNNEL_FADE_FLOOR)


_TUNNEL_FADE_FLOOR = 1.3

_TUNNEL_RING_FLOOR = 0.8
_TUNNEL_RING_GAP = 1.8

# 2026-11-07 the user: rings froze at idle. Silence still drifts, slowly,
# instead of stopping; music keeps the beat-driven speed above.
_TUNNEL_IDLE_RIBS_PER_S = 0.08


def _faint_walk_point(palette, faint: float, target: float) -> float:
    """Where on ``contrast_ramp``'s walk from ``faint`` a contrast of ``target`` sits, 0..1."""
    cr = bg_contrast(palette)
    lo = int(np.argmin(np.abs(cr - faint)))
    hi = int(np.argmax(cr))
    if hi == lo:
        return 0.0
    for v in np.linspace(0.0, 1.0, 65):
        if cr[int(round(lo + (hi - lo) * v))] >= target:
            return float(v)
    return 1.0


@mode("Tunnel", group="scenes", blurb="flying down a pipe, ribbed by the beat")
def tunnel(ctx: Ctx):
    return _tunnel(ctx, inward=False)


def _warp_advance(ctx: Ctx) -> dict:
    """One frame of the music into the starfield: the surge and the streak, a snare's burst, every
    star flown out, the ones past the edge reborn near the middle, a hat's sparkle picked. Returns
    the shown stars' places (floats, in dots), distances out, angles, which sparkle and which
    streak. The terminal's drawing and the tablet's GPU (``warp_gpu``) both start from this."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    count = int(np.clip(dc * 1.4, 60, 900))

    def spawn():
        rng = np.random.default_rng(7)
        return {
            "ang": rng.uniform(0, 2 * math.pi, count),
            "rad": rng.uniform(0.5, 1.0, count) ** 2,
            "spd": rng.uniform(0.55, 1.6, count),
            "rng": rng,
        }

    st = ctx.scratch("warp", spawn)
    rng = st["rng"]
    m = conduct(ctx, st)
    dt = max(ctx.dt, 0.0)
    st["surge"] = _decay(st.get("surge", 0.0), dt, 0.3) + 1.5 * m.kick + (4.0 if m.drop else 0.0)
    st["streak"] = max(_decay(st.get("streak", 0.0), dt, 0.25), 1.0 if (m.down or m.drop) else 0.0)
    if m.snare:
        burst = rng.random(count) < 0.08
        st["rad"][burst] = rng.uniform(0.02, 0.08, int(burst.sum()))
        st["spd"][burst] = rng.uniform(1.4, 2.2, int(burst.sum()))

    max_r = min(dr, dc) / 2.0
    pace = 0.0 if ctx.silent else 0.15 + 1.6 * m.intensity + ctx.drive * 0.6
    st["rad"] += st["spd"] * dt * (pace + st["surge"])

    gone = st["rad"] >= 1.0
    if gone.any():
        k = int(gone.sum())
        st["rad"][gone] = rng.uniform(0.02, 0.10, k)
        st["ang"][gone] = rng.uniform(0, 2 * math.pi, k)
        st["spd"][gone] = rng.uniform(0.55, 1.6, k)

    r = st["rad"] * max_r
    cx, cy = dc / 2.0, dr / 2.0
    shown = int(count * (0.35 + 0.65 * min(1.0, m.intensity + 0.2)))
    rads = st["rad"][:shown]
    lit = rng.integers(0, shown, max(1, shown // 25)) if m.hat else np.zeros(0, dtype=np.int64)
    return {"x": (cx + np.cos(st["ang"]) * r * 2.0)[:shown], "y": (cy + np.sin(st["ang"]) * r)[:shown],
            "rads": rads, "ang": st["ang"][:shown], "hat": m.hat, "hat_lit": lit,
            "fast": rads > 0.55 - 0.3 * st["streak"], "streak": st["streak"]}


def warp_gpu(ctx: Ctx):
    """Warp for a GPU (the Android app), on the points path (``_points``): the music advanced
    exactly as for the dots, then every shown star as a point where it really is (between dots)
    and every fast one as a streak fading back toward the middle, longer on the downbeat's streak.
    ``warp_gpu_bytes`` hands over the bytes. ``None`` when small."""
    from ._points import points_frame

    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 8 or dc < 8:
        return None
    now = _warp_advance(ctx)
    val = now["rads"].copy()
    if now["hat"]:
        np.add.at(val, now["hat_lit"], 0.5 * now["hat"])
    val = np.clip(val, 0.0, 1.0)
    pts = np.stack([now["x"], now["y"], val, np.zeros(val.size)], axis=1)
    f = np.flatnonzero(now["fast"])
    length = (2.0 + 6.0 * now["streak"]) * now["rads"][f]
    ca, sa = np.cos(now["ang"][f]), np.sin(now["ang"][f])
    lines = np.stack([now["x"][f], now["y"][f], val[f] * 0.9, now["x"][f] - ca * length * 2.0,
                      now["y"][f] - sa * length, np.zeros(f.size)], axis=1)
    lut = ctx.ramp(np.arange(17, dtype=np.float32) / 16.0)
    st = ctx.scratch("warp", lambda: None)
    vals, st["gpu_bytes"] = points_frame(dc, dr, lut, 0.05, 0, (), points=pts, lines=lines)
    return vals


def warp_gpu_bytes(ctx: Ctx, town: bool) -> bytes:
    """After ``warp_gpu``: this frame's stars and streaks."""
    st = ctx.state.get(("warp", ctx.w, ctx.h))
    return b"" if st is None else st.get("gpu_bytes", b"")


@mode("Warp", group="scenes", blurb="starfield, accelerating with the music")
def warp(ctx: Ctx):
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 8 or dc < 8:
        return empty(ctx.w, ctx.h)

    now = _warp_advance(ctx)
    x = np.clip(np.rint(now["x"]).astype(np.int32), 0, dc - 1)
    y = np.clip(np.rint(now["y"]).astype(np.int32), 0, dr - 1)
    rads = now["rads"]
    field = np.zeros((dr, dc), dtype=np.float64)
    np.add.at(field, (y, x), rads)
    if now["hat"]:
        lit = now["hat_lit"]
        field[y[lit], x[lit]] += 0.5 * now["hat"]
    fast = now["fast"]
    if fast.any():
        ang = now["ang"][fast]
        x2 = np.clip(x[fast] + np.sign(np.cos(ang)).astype(np.int32), 0, dc - 1)
        np.add.at(field, (y[fast], x2), rads[fast] * 0.7)

    np.clip(field, 0.0, 1.0, out=field)
    dots = field > 0.05
    codes = pack_braille(dots)
    cidx = ctx.ramp(cell_max(field))
    return codes, cidx


_MATRIX_GLYPHS = np.array(
    [ord(c) for c in "0123456789ｱｲｳｴｵｶｷｸｹｺｻｼｽｾｿﾀﾁﾂﾃﾄﾅﾆﾇﾈﾉﾊﾋﾌﾍﾎﾏﾐﾑﾒﾓﾔﾕﾖﾗﾘﾙﾚﾛﾜﾝ<>|=+*"],
    dtype=np.int32,
)


@mode("Matrix", group="scenes", blurb="digital rain, falling faster when it's loud")
def matrix(ctx: Ctx):
    w, h = ctx.w, ctx.h
    if h < 3 or w < 4:
        return empty(w, h)

    def spawn():
        rng = np.random.default_rng(11)
        return {
            "head": rng.uniform(-h, 0.0, w),
            "spd": rng.uniform(6.0, 22.0, w),
            "len": rng.integers(max(3, h // 5), max(5, h), w).astype(np.float64),
            "glyph": _MATRIX_GLYPHS[rng.integers(0, len(_MATRIX_GLYPHS), (h, w))],
            "rng": rng,
        }

    st = ctx.scratch("matrix", spawn)
    rng = st["rng"]

    drive = spread(ctx.display_bands(), w)
    st["head"] += st["spd"] * ctx.dt * (0.35 + drive * 2.2 + ctx.drive * 1.1)

    done = st["head"] - st["len"] > h
    if done.any():
        k = int(done.sum())
        st["head"][done] = rng.uniform(-h * 0.4, 0.0, k)
        st["spd"][done] = rng.uniform(6.0, 22.0, k)
        st["len"][done] = rng.integers(max(3, h // 5), max(5, h), k)

    churn = max(1, (h * w) // 90)
    ys = rng.integers(0, h, churn)
    xs = rng.integers(0, w, churn)
    st["glyph"][ys, xs] = _MATRIX_GLYPHS[rng.integers(0, len(_MATRIX_GLYPHS), churn)]

    y = np.arange(h)[:, None]
    behind = st["head"][None, :] - y
    lit = (behind >= 0) & (behind < st["len"][None, :])
    bright = (1.0 - behind / np.maximum(st["len"][None, :], 1.0)) * lit

    codes = np.where(lit, st["glyph"], SPACE).astype(np.int32)
    cidx = ctx.ramp(bright ** 1.6)
    headrow = np.rint(st["head"]).astype(np.int32)
    ok = (headrow >= 0) & (headrow < h)
    cols = np.flatnonzero(ok)
    if cols.size:
        cidx[headrow[cols], cols] = RAMP_STEPS - 1
    return codes, cidx


@mode("Tunnel In", group="scenes", after="Tunnel",
      blurb="rings thrown out of the centre on the beat, rushing past you")
def tunnel_in(ctx: Ctx):
    return _tunnel(ctx, inward=True)


_XC_SIDES = 8

_XC_FLASH_TAU = 0.085

_XC_RISE = 0.045

_XC_HIT = 0.68
_XC_TOUCH = 0.3

_XC_RIPPLE_S = 0.018

_XC_RIPPLE_REACH = 6.0
_XC_RIPPLE_GAP = 0.3


_XC_TURN_STEPS = 4096

_XC_STROBE_HZ = 9.0

_XC_DASH = 14.0
_XC_DASH_ON = 0.64


def _crosscurrent_geometry(dr: int, dc: int, dist, turn, max_r, base: dict) -> dict:
    """Everything about the spinning corridor that does not depend on the spin."""
    n = _XC_TURN_STEPS
    cy, cx = dr / 2.0, dc / 2.0
    s = cy / max(cx, 1.0)
    yy = (np.arange(dr, dtype=np.float32) - np.float32(cy))[:, None]
    xx = (np.arange(dc, dtype=np.float32) - np.float32(cx))[None, :]
    dots = np.sqrt(xx * xx + yy * yy)
    near = np.clip(dist / np.float32(max_r), 0.0, 1.0)
    cut = float(math.sqrt(2.0 * 3.5 * 0.55 * max_r))

    step = 2.0 * math.pi / 16.0
    fuse = 2.5
    hole = float(min(0.25 * max_r, max(0.07 * max_r, 3.0 / step)))

    rel = np.arange(n, dtype=np.float64) / n
    kf = np.rint(rel * 16.0)
    k = kf.astype(np.int32) % 16
    sector = 2.0 * math.pi / _XC_SIDES
    oct_table = np.cos(((rel * _XC_SIDES) % 1.0) * sector - sector / 2.0) / math.cos(sector / 2.0)
    reach_in = np.where(k % 4 == 0, fuse / (4 * step), np.where(k % 2 == 0, fuse / (2 * step), fuse / step))

    inner_idx = np.flatnonzero((dist <= np.float32(hole)).ravel())
    depth055 = base["depth055"].ravel()
    by_depth = np.argsort(depth055, kind="stable")
    return {
        "turn_idx": ((turn * np.float32(n)).astype(np.int32) & (n - 1)).ravel(),
        "turn": turn.ravel(),
        "spoke_index": _xc_spoke_index(dist, turn, hole),
        "by_depth": by_depth,
        "depth_sorted": depth055[by_depth],
        "dist": dist.ravel(),
        "dots": dots.ravel().astype(np.float32),
        "near": near.ravel().astype(np.float32),
        "stretch": s,
        "hole": hole,
        "outer_width": (np.float32(0.55) + np.float32(0.45) * near).ravel().astype(np.float32),
        "outer_value": (np.float32(0.25) + np.float32(0.35) * np.clip((dist - np.float32(hole)) / np.float32(0.8 * max_r), 0.0, 1.0)).ravel().astype(np.float32),
        "inner_idx": inner_idx,
        "edge": (dots * np.float32(hole) / np.maximum(dist, np.float32(1e-3))).ravel()[inner_idx].astype(np.float32),
        "k_table": k,
        "off_table": (kf / 16.0 - rel),
        "face_table": (np.floor(rel * _XC_SIDES) + 0.5) / _XC_SIDES,
        "oct_table": oct_table.astype(np.float32),
        "reach_table": reach_in.astype(np.float32),
        "depth_cut": float(0.55 * max_r / cut),
        "corner": float(0.55 * max_r / (float(dist.max()) - 6.0)),
        "ring_value": (np.clip((dist - np.float32(cut)) / np.float32(cut), 0.0, 1.0)
                       * (np.float32(0.3) + np.float32(0.7) * near)).ravel().astype(np.float32),
        "per_dot": base["per_dot"].ravel(),
        "depth055": base["depth055"].ravel(),
    }


def _xc_spoke_index(dist, turn, hole: float) -> tuple:
    """Where the outer spokes can be, for any spin: dots sorted by angle within rings of radius."""
    n = _XC_TURN_STEPS
    dist_r = dist.ravel()
    turn_r = turn.ravel().astype(np.float64)
    far = np.flatnonzero(dist_r > np.float32(hole))
    edges = [hole]
    top = float(dist_r.max()) + 1.0
    while edges[-1] < top:
        edges.append(edges[-1] * 1.25)
    group = np.searchsorted(np.array(edges), dist_r[far].astype(np.float64), side="right") - 1
    wrap = 1.0 / 32.0 + 2.0 / n
    keys, members, groups, halves = [], [], [], []
    for g in range(len(edges) - 1):
        m = far[group == g]
        if not m.size:
            continue
        t = turn_r[m]
        order = np.argsort(t, kind="stable")
        t, m = t[order], m[order]
        head, tail = t < wrap, t >= 1.0 - wrap
        keys.append(np.concatenate([t[tail] - 1.0, t, t[head] + 1.0]) + 4.0 * g)
        members.append(np.concatenate([m[tail], m, m[head]]))
        groups.append(g)
        halves.append(min(math.asin(min(1.0, 1.0 / edges[g])) / (2.0 * math.pi), 1.0 / 32.0) + 2.0 / n)
    return (np.concatenate(keys), np.concatenate(members),
            np.array(groups, dtype=np.float64), np.array(halves, dtype=np.float64))


def _xc_spoke_candidates(xc: dict, spin: float) -> np.ndarray:
    """Indices of every dot that could be on an outer spoke, each once."""
    keys, members, groups, halves = xc["spoke_index"]
    centres = (spin + np.arange(16) / 16.0) % 1.0
    base = 4.0 * groups[:, None] + centres[None, :]
    lo = np.searchsorted(keys, (base - halves[:, None]).ravel(), side="left")
    hi = np.searchsorted(keys, (base + halves[:, None]).ravel(), side="right")
    return _xc_ranges(members, lo, hi, unique=bool(halves.max() >= 1.0 / 32.0))


def _xc_depth_bands(xc: dict, bands) -> np.ndarray:
    """Indices of the dots whose round depth lies in any band, each once."""
    ds = xc["depth_sorted"]
    lo = np.searchsorted(ds, np.array([a for a, _ in bands], dtype=np.float32), side="left")
    hi = np.searchsorted(ds, np.array([b for _, b in bands], dtype=np.float32), side="right")
    hi = np.maximum.accumulate(hi)
    lo[1:] = np.maximum(lo[1:], hi[:-1])
    return _xc_ranges(xc["by_depth"], lo, hi, unique=False)


def _xc_ranges(members: np.ndarray, lo: np.ndarray, hi: np.ndarray, unique: bool) -> np.ndarray:
    """``members[lo[i]:hi[i]]`` for every i, gathered at once; sorted and de-duplicated only when asked, because the order of the dots never changes what is drawn."""
    lengths = np.maximum(hi - lo, 0)
    total = int(lengths.sum())
    if total == 0:
        return np.zeros(0, dtype=np.int64)
    starts = np.repeat(lo - (np.cumsum(lengths) - lengths), lengths)
    got = members[starts + np.arange(total)]
    return np.unique(got) if unique else got


def _crosscurrent_spin_tables(xc: dict, spin_idx: int):
    """Per-frame tables for the current spin: how far a dot at each relative angle is from its nearest spoke, as a multiple of its stretched radius."""
    n = _XC_TURN_STEPS
    s = xc["stretch"]
    spin = spin_idx / n
    theta = (spin + xc["k_table"] / 16.0) * 2.0 * math.pi
    norm = np.sqrt((np.cos(theta) / s) ** 2 + np.sin(theta) ** 2)
    to_spoke = (np.abs(np.sin(2.0 * math.pi * xc["off_table"])) / (s * norm)).astype(np.float32)
    face = (spin + xc["face_table"]) * 2.0 * math.pi
    phi = (spin + np.arange(n) / n) * 2.0 * math.pi
    along_face = np.sqrt((s * np.cos(face)) ** 2 + np.sin(face) ** 2) / math.cos(math.pi / _XC_SIDES)
    along_radius = np.sqrt((s * np.cos(phi)) ** 2 + np.sin(phi) ** 2)
    return to_spoke, (along_face / along_radius).astype(np.float32)


def _xc_state(ctx: Ctx) -> dict:
    """Crosscurrent's memory between frames: the streams, the spin, the strobe, the flashes."""
    return ctx.scratch("crosscurrent", lambda: {
        "out": 0.0, "in": 0.5, "spin": 0.0, "spin_v": 0.01, "strobe": 0.0,
        "slow": np.zeros(9, dtype=np.float64),
        "flash": np.zeros(16, dtype=np.float64),
        "due": np.full(16, -1.0), "amp": np.zeros(16),
        "surge": 0.0, "kick": 0.0,
    })


def _xc_advance(ctx: Ctx, st: dict) -> tuple[bool, float]:
    """One frame of Crosscurrent's music, everything but the dots: ``(strobe_dark, dash_shift)``.

    Shared by the dot picture and by the Android GPU path, which ships the result as numbers and lets
    a shader find the dots, so both hear the music the same way."""
    dt = max(ctx.dt, 0.0)
    levels = ctx.display_bands(9).astype(np.float64)
    rise = np.maximum(levels - st["slow"], 0.0)
    st["slow"] += (levels - st["slow"]) * min(1.0, dt / 0.3)
    low = ctx.range(0.0, 0.45)
    high = ctx.range(0.45, 1.0)
    a = min(1.0, dt / 4.0)
    st["avg_lo"] = st.get("avg_lo", low) + (low - st.get("avg_lo", low)) * a
    st["avg_hi"] = st.get("avg_hi", high) + (high - st.get("avg_hi", high)) * a
    drive_lo = min(1.5, low / max(2.0 * st["avg_lo"], 0.04))
    drive_hi = min(1.5, high / max(2.0 * st["avg_hi"], 0.04))

    flash = st["flash"]
    flash *= math.exp(-dt / _XC_FLASH_TAU)
    k16 = np.arange(16)
    from_axis = np.minimum(k16 % 8, 8 - k16 % 8)
    sector = from_axis * 2
    sector_rise = rise[sector]
    ranked = np.sort(rise[[0, 2, 4, 6, 8]])
    strongest = sector_rise >= ranked[-2]
    np.maximum(flash, np.where(strongest, np.clip((sector_rise - _XC_RISE) * 7.0, 0.0, 1.0), 0.0), out=flash)

    st["surge"] *= math.exp(-dt / 0.45)
    st["kick"] *= math.exp(-dt / 0.2)
    m = conduct(ctx, st)
    hit = max(m.kick, m.snare)
    if m.kick or m.drop:
        st["surge"] = max(st["surge"], 1.0 if m.drop else m.kick)
        st["kick"] = max(st["kick"], 1.0 if m.drop else m.kick)
    # The wild family's flagship: on the family's beat (the beat clock, doubled for fast songs it
    # halves; what the slam laid over every wild mode keys on) the tunnel throws itself forward,
    # its spin jumps and a sweep runs round the spokes from the loudest, whatever the drum
    # classifier made of the onsets. A sweep, never all sixteen at once: no strobe.
    beat, _, _, _ = wild_beat(ctx)
    if beat:
        st["surge"] = max(st["surge"], beat)
        st["kick"] = max(st["kick"], beat)
        st["beat_spin"] = 0.35 * beat
        origin = int(np.argmax(sector_rise)) if sector_rise.max() > 0 else int(np.argmax(levels[sector]))
        gap = np.abs(k16 - origin)
        gap = np.minimum(gap, 16 - gap)
        st["due"] = ctx.t + gap * _XC_RIPPLE_S
        st["amp"] = (0.55 + 0.45 * beat) * np.clip(1.0 - gap / _XC_RIPPLE_REACH, 0.0, 1.0) ** 1.5
        st["rippled"] = ctx.t
    if m.hat:
        origin = int(np.argmax(sector_rise)) if sector_rise.max() > 0 else int(np.argmax(levels[sector]))
        gap = np.abs(k16 - origin)
        gap = np.minimum(gap, 16 - gap)
        np.maximum(flash, np.where(gap <= 1, (0.35 + 0.35 * m.hat) * (1.0 - 0.35 * gap), 0.0), out=flash)
    if (m.snare or hit >= _XC_HIT) and ctx.t - st.get("rippled", -9.0) >= _XC_RIPPLE_GAP:
        origin = int(np.argmax(sector_rise)) if sector_rise.max() > 0 else 0
        gap = np.abs(k16 - origin)
        gap = np.minimum(gap, 16 - gap)
        st["due"] = ctx.t + gap * _XC_RIPPLE_S
        st["amp"] = (0.55 + 0.45 * hit) * np.clip(1.0 - gap / _XC_RIPPLE_REACH, 0.0, 1.0) ** 1.5
        st["rippled"] = ctx.t
    elif hit >= _XC_TOUCH:
        origin = int(np.argmax(sector_rise)) if sector_rise.max() > 0 else int(np.argmax(levels[sector]))
        gap = np.abs(k16 - origin)
        gap = np.minimum(gap, 16 - gap)
        np.maximum(flash, np.where(gap <= 1, (0.45 + 0.4 * hit) * (1.0 - 0.35 * gap), 0.0), out=flash)
    ready = (st["due"] >= 0.0) & (ctx.t >= st["due"])
    if ready.any():
        np.maximum(flash, np.where(ready, st["amp"], 0.0), out=flash)
        st["due"][ready] = -1.0

    lift = 0.5 + 0.8 * m.intensity
    st["out"] += (0.08 + (0.9 * drive_lo + 1.1 * st["surge"]) * lift) * dt
    st["in"] += (0.08 + (0.9 * drive_hi + 0.8 * st["surge"]) * lift) * dt

    activity = min(1.5, ctx.drive + 0.6 * max(0.0, drive_lo + drive_hi - 1.0) + 0.5 * st["surge"])
    pace = ctx.tempo_bpm / 60.0 / 16.0 if ctx.tempo_bpm > 0 else 0.1
    target = 0.01 if ctx.silent else 0.01 + pace * (0.15 + 1.5 * activity * activity)
    st["spin_v"] += (target - st["spin_v"]) * min(1.0, dt / 0.5)
    if hit >= _XC_HIT:
        st["spin_v"] += 0.2 * pace * hit
    st["spin_v"] += st.pop("beat_spin", 0.0) * pace
    st["spin"] = (st["spin"] + st["spin_v"] * dt) % 1.0

    strobe_hz = min(16.0, 4.0 * ctx.tempo_bpm / 60.0) if ctx.tempo_bpm > 0 else _XC_STROBE_HZ
    st["strobe"] += strobe_hz * dt
    strobe_dark = (st["strobe"] % 1.0) >= 0.5 and m.intensity > 0.4
    dash_shift = (math.floor(st["strobe"]) * 0.37) % 1.0
    return strobe_dark, dash_shift


#: Crosscurrent as numbers for a shader: XC_GPU_HEAD constants and state, then the 16 spoke flashes,
#: then 16 bands. DotRenderer.kt reads them by index; the two must move together.
XC_GPU_HEAD = 24
XC_GPU_FLOATS = XC_GPU_HEAD + 16 + 16


def crosscurrent_gpu(ctx: Ctx, fine: int = 1) -> np.ndarray | None:
    """Crosscurrent for a GPU: the music advanced exactly as for the dot picture, plus the corridor's
    constants, as ``XC_GPU_FLOATS`` float32. A shader then decides every dot itself.

    On the Android tablet the dot picture cost 6 to 11 ms of Python a frame, nearly all of it
    gathering index lists of dots; asked per dot on a GPU, the same tests are free. ``None`` when the
    grid is too small to draw.

    ``fine``: the grid is this many times the screen's dots each way (the bridge's GPU_FINE). Lines
    stay a dot wide, so they come out that many times thinner; the lengths the picture keeps in dots
    (the hole's least size, the strobe's dashes, the inner spokes' start) grow with it, so the shape
    is the same. Head slot 20 carries it to the shader."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 8 or dc < 8:
        return None
    st = _xc_state(ctx)
    strobe_dark, dash_shift = _xc_advance(ctx, st)
    cy, cx = dr / 2.0, dc / 2.0
    s = cy / max(cx, 1.0)
    max_r = max(1.0, cy - 1.0)
    step = 2.0 * math.pi / 16.0
    hole = min(0.25 * max_r, max(0.07 * max_r, 3.0 * fine / step))
    cut = math.sqrt(2.0 * 3.5 * 0.55 * max_r)
    far = math.sqrt((cx * s) ** 2 + cy ** 2)        # polar_grid's largest distance: the corner dot
    corner = 0.55 * max_r / (far - 6.0 * fine)
    steps = _XC_TURN_STEPS
    spin_idx = int(round(st["spin"] * steps)) & (steps - 1)
    rel0 = ((-spin_idx) & (steps - 1)) / steps
    sector = 2.0 * math.pi / _XC_SIDES
    oct0 = math.cos(((rel0 * _XC_SIDES) % 1.0) * sector - sector / 2.0) / math.cos(sector / 2.0)
    cr = bg_contrast(ctx.palette)
    n = min(16, ctx.n_display)
    bands = np.zeros(16)
    bands[:n] = ctx.display_bands(n)
    head = [
        dc, dr, s, max_r, hole, cut, 0.55 * max_r / cut, corner, corner / oct0,
        spin_idx / steps, float(-st["spin"]) % 1.0, st["out"] % 1.0, st["in"] % 1.0, st["kick"],
        1.0 if strobe_dark else 0.0, dash_shift,
        _faint_walk_point(ctx.palette, _TUNNEL_FADE_FLOOR, 3.0),
        int(np.argmin(np.abs(cr - _TUNNEL_FADE_FLOOR))), int(np.argmax(cr)), n, float(fine), 0.0, 0.0, 0.0,
    ]
    assert len(head) == XC_GPU_HEAD
    return np.concatenate([np.asarray(head, dtype=np.float64), st["flash"], bands]).astype(np.float32)


_ONE_TURN = np.zeros((1, 1), dtype=np.float32)      # angular_lut's table needs no dots


@mode("Crosscurrent", group="scenes", after="Tunnel In",
      blurb="a spinning tunnel of two ring streams, rushing out and drawn in, flickering on the beat")
def crosscurrent(ctx: Ctx):
    """A spinning tunnel carrying two opposing streams, and the music where they meet."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 8 or dc < 8:
        return empty(ctx.w, ctx.h)

    def build():
        # The tunnel's own geometry only feeds this build: kept, it was 7 MB a frame never read.
        dist, turn, max_r = _polar(ctx)
        geo = _crosscurrent_geometry(dr, dc, dist, turn, max_r, _tunnel_geometry(dr, dc, dist, turn, max_r))
        geo["max_r"] = max_r
        return geo

    xc = ctx.scratch("crosscurrent_geo", build)
    max_r = xc["max_r"]

    st = _xc_state(ctx)
    strobe_dark, dash_shift = _xc_advance(ctx, st)
    flash = st["flash"]

    n = min(16, ctx.n_display)
    lut = _angular_lut(ctx, _ONE_TURN, n, -st["spin"])[0]
    lut_turn = xc["turn"]
    lut_offset = np.float32(float(-st["spin"]) % 1.0)

    def nrg_at(idx):
        return lut[((lut_turn[idx] + lut_offset) * np.float32(512)).astype(np.int32) & 511]

    kick = np.float32(st["kick"])

    steps = _XC_TURN_STEPS
    spin_idx = int(round(st["spin"] * steps)) & (steps - 1)
    gtab, oct_rate = _crosscurrent_spin_tables(xc, spin_idx)
    turn_idx = xc["turn_idx"]
    dist_f = xc["dist"]

    def rel_at(idx):
        return (turn_idx[idx] - spin_idx) & (steps - 1)

    cand = _xc_spoke_candidates(xc, spin_idx / steps)
    outer = cand[dist_f[cand] * gtab[rel_at(cand)] <= xc["outer_width"][cand]]
    inn = xc["inner_idx"]
    inn_rel = rel_at(inn)
    reach_i_in = xc["reach_table"][inn_rel]
    inner_ok = (dist_f[inn] * gtab[inn_rel] <= np.float32(0.5)) & (xc["dots"][inn] >= reach_i_in)
    inner = inn[inner_ok]
    edge = xc["edge"][inner_ok]
    reach_ok = reach_i_in[inner_ok]
    fade = np.clip((xc["dots"][inner] - reach_ok) / np.maximum(edge - reach_ok, np.float32(1e-3)), 0.0, 1.0) ** np.float32(1.5)

    spoke_of_outer = xc["k_table"][rel_at(outer)]
    st["spokes"] = (outer, inner, spoke_of_outer)
    pulse_level = flash[spoke_of_outer]
    if strobe_dark and (pulse_level > 0.2).any():
        pulsing = pulse_level > 0.2
        along = xc["dots"][outer]
        lead = along - along * np.float32(xc["hole"]) / np.maximum(dist_f[outer], np.float32(1e-3))
        end = np.zeros(16, dtype=np.float32)
        np.maximum.at(end, spoke_of_outer, along)
        dash = (along / np.float32(_XC_DASH) + np.float32(dash_shift)) % np.float32(1.0)
        piece = np.minimum(np.float32(_XC_DASH_ON * _XC_DASH), end[spoke_of_outer] - (along - dash * np.float32(_XC_DASH)))
        keep = ~pulsing | (lead < np.float32(_XC_DASH)) | ((dash < np.float32(_XC_DASH_ON)) & (piece >= np.float32(6.0)))
        outer, spoke_of_outer, pulse_level = outer[keep], spoke_of_outer[keep], pulse_level[keep]

    cap = np.float32(0.11)
    near = xc["near"]
    per_o = xc["per_dot"]
    depth055 = xc["depth055"]
    depth_cut = np.float32(xc["depth_cut"])

    def half_at(idx):
        h_ = np.float32(0.45) + np.float32(0.2) * near[idx]
        h_ += np.float32(0.4) * nrg_at(idx)
        h_ += np.float32(0.25) * kick
        return h_

    shift_o = np.float32(st["out"] % 1.0)
    corner_o = np.float32(xc["corner"])

    def out_at(idx):
        f_ = depth055[idx] + shift_o
        c_ = np.rint(f_)
        f_ -= c_
        np.abs(f_, out=f_)
        c_ -= shift_o
        return f_, (c_ <= depth_cut) & (c_ >= corner_o)

    shift_i = np.float32(st["in"] % 1.0)
    oct_table = xc["oct_table"]
    corner_i = xc["corner"] / oct_table[rel_at(np.zeros(1, dtype=np.int64))][0]
    depth_scale = np.float32(0.55 * max_r)

    def in_at(idx):
        o_ = oct_table[rel_at(idx)]
        f_ = depth_scale / np.maximum(dist_f[idx] * o_, np.float32(0.9))
        f_ -= shift_i
        c_ = np.rint(f_)
        f_ -= c_
        np.abs(f_, out=f_)
        c_ += shift_i
        return f_, (c_ <= depth_cut) & (c_ >= np.float32(corner_i)), o_

    lo_m = math.floor(xc["corner"] + float(shift_o)) - 1
    hi_m = math.ceil(xc["depth_cut"] + float(shift_o)) + 1
    super_o = _xc_depth_bands(xc, [(m - float(shift_o) - 0.111, m - float(shift_o) + 0.111)
                                   for m in range(lo_m, hi_m + 1)])
    fo, ok_o = out_at(super_o)
    cand_o = super_o[(fo <= cap) & ok_o]
    fo_c = fo[(fo <= cap) & ok_o]
    half_o = half_at(cand_o)
    on_o = fo_c <= np.minimum(per_o[cand_o] * half_o, cap)
    idx_o = cand_o[on_o]
    half_o = half_o[on_o]

    lo_m = math.floor(corner_i - float(shift_i)) - 1
    hi_m = math.ceil(xc["depth_cut"] - float(shift_i)) + 1
    widen = 1.0 / math.cos(math.pi / _XC_SIDES)
    super_i = _xc_depth_bands(xc, [(m + float(shift_i) - 0.111, (m + float(shift_i) + 0.111) * widen + 0.001)
                                   for m in range(lo_m, hi_m + 1)])
    fi, ok_i, oct_scale = in_at(super_i)
    keep_i = (fi <= cap) & ok_i
    cand_i = super_i[keep_i]
    fi_c = fi[keep_i]
    oct_c = oct_scale[keep_i]

    fi_o, ok_i_o, oct_o = in_at(idx_o)
    per_i_o = per_o[idx_o] * oct_rate[rel_at(idx_o)] / (oct_o * oct_o)
    flare = idx_o[(fi_o <= per_i_o * (half_o + np.float32(1.5))) & ok_i_o]
    half_c = half_at(cand_i)
    fo_i = out_at(cand_i)[0]
    beside = np.clip(fo_i / np.maximum(per_o[cand_i], np.float32(1e-6)) / np.float32(3.0), 0.0, 1.0)
    half_i = np.float32(0.5) + (half_c - np.float32(0.5)) * beside
    per_i_c = per_o[cand_i] * oct_rate[rel_at(cand_i)] / (oct_c * oct_c)
    idx_i = cand_i[fi_c <= np.minimum(per_i_c * half_i, cap)]

    lit_f = np.zeros(dr * dc, dtype=bool)
    lit_f[outer] = True
    lit_f[inner] = True
    lit_f[idx_o] = True
    lit_f[idx_i] = True
    lit = lit_f.reshape(dr, dc)
    codes = pack_braille(lit)
    st["drawn"] = outer

    ring_value = xc["ring_value"]
    shade_f = np.zeros(dr * dc, dtype=np.float32)
    rings_idx = np.concatenate([idx_o, idx_i])
    lift = np.float32(0.35) + np.float32(0.35) * nrg_at(rings_idx)
    lift += np.float32(0.2) * kick
    shade_f[rings_idx] = lift * ring_value[rings_idx]
    shade_f[flare] = np.maximum(shade_f[flare], np.float32(0.35) + np.float32(0.65) * ring_value[flare])

    rest = xc["outer_value"][outer] * np.float32(0.55)
    pulse = rest + (np.float32(1.0) - rest) * pulse_level.astype(np.float32)
    shade_f[outer] = np.maximum(shade_f[outer], pulse)

    lo = _faint_walk_point(ctx.palette, _TUNNEL_FADE_FLOOR, 3.0)
    drawn_all = np.concatenate([rings_idx, outer, inner])
    part = shade_f[drawn_all]
    part *= np.float32(1.0 - lo)
    part += np.float32(lo)
    shade_f[drawn_all] = part
    shade_f[inner] = np.maximum(shade_f[inner], fade * np.float32(lo + (1.0 - lo) * 0.25))
    return codes, contrast_ramp(ctx.palette, cell_max(shade_f.reshape(dr, dc)), faint=_TUNNEL_FADE_FLOOR)
