"""ASCII Orb: a lit globe turning in space, drawn in characters picked by their shape.

The picture is worked out at six points a cell (two across, three down) as light, 0 to 1, and
``render.asciiart.to_ascii`` picks each cell's character by the shape of its light: the rim comes
out as ( ) / _ , not a blur of one shade. So it is ASCII art, every character from space to tilde,
and it moves every frame.

What moves it, beat first:

- A kick (or any onset): the orb swells, its rim flares, the spin takes a shove, and a shock
  ring rolls out from behind it.
- The spectrum: the rim bulges where its band is loud, low notes at the bottom, high at the top,
  the same on both sides.
- The bass: the tilted ring round the orb widens and brightens.
- The level: the spin speeds up.

All of it eases (a level rises fast and falls slow), and the spin is an angle carried from frame
to frame, so nothing jumps. With no music the globe keeps turning slowly under its light and the
stars twinkle: it is never a still picture.
"""
from __future__ import annotations

import math

import numpy as np

from ..render import SPACE, asciiart
from . import Ctx, empty, mode

#: The orb's radius against the shorter side of the screen.
SIZE = 0.30
#: The ring's radius against the orb's, and how much the bass adds to it.
RING = 1.75
RING_BASS = 0.30
#: The ring's tilt: its height against its width on screen.
RING_TILT = 0.28
#: How far a loud band pushes the rim out, against the radius.
BULGE = 0.16
#: Bands round the rim, per side.
RIM_BANDS = 12
#: The spin in radians a second: at rest, and how much a full level adds.
SPIN = 0.35
SPIN_LOUD = 1.1
#: A kick adds this much spin, which eases off over SHOVE_S.
SHOVE = 2.6
SHOVE_S = 0.45
#: A kick's swell and flare die away over this long.
PUNCH_S = 0.20
#: How much a kick swells the orb.
SWELL = 0.10
#: A shock ring's life, how far it travels (in orb radii), and the least time between two.
WAVE_S = 0.9
WAVE_REACH = 2.2
WAVE_GAP_S = 0.12
WAVES = 4
#: Rise and fall of the rim's bands, in seconds.
RISE_S = 0.05
FALL_S = 0.35
#: Faint stars: one in this many points of the picture.
STAR_EVERY = 160
#: A cell whose six points differ by less than this is flat: it takes a character from the ramp.
FLAT = 0.16
#: Brightness to character on a flat cell, dark to bright.
_RAMP = " .:-=+*#%@"
_RAMP_CODES = np.array([ord(c) for c in _RAMP], dtype=np.int32)


def _grid(ctx: Ctx, st: dict) -> dict:
    """Everything about the picture that only its size decides, built once a size: the points'
    coordinates (centred, in orb radii of the shorter side, the cell's shape taken in), the rim
    band each point reads, the ring's coordinates, the stars, and the box the orb can reach."""
    key = (ctx.w, ctx.h, round(float(getattr(ctx, "cell_aspect", 2.0)), 3))
    g = st.get("grid")
    if g is not None and g["key"] == key:
        return g
    rows, cols = 3 * ctx.h, 2 * ctx.w
    # One point is half a cell wide and a third of one tall: its height against its width.
    tall = float(getattr(ctx, "cell_aspect", 2.0)) * 2.0 / 3.0
    unit = min(cols, rows * tall) * SIZE
    y = ((np.arange(rows, dtype=np.float32) + 0.5 - rows / 2.0) * np.float32(tall / unit))[:, None]
    x = ((np.arange(cols, dtype=np.float32) + 0.5 - cols / 2.0) / np.float32(unit))[None, :]
    r = np.sqrt(x * x + y * y)

    # The box the orb can fill at its biggest (a full swell and a full bulge), and in it the rim
    # band each point reads (0 at the bottom to the top, both sides alike), as two bands and a mix.
    reach = 1.0 + SWELL + BULGE + 0.02
    rs = np.flatnonzero(np.abs(y[:, 0]) <= reach)
    cs = np.flatnonzero(np.abs(x[0, :]) <= reach)
    box = (slice(int(rs[0]), int(rs[-1]) + 1), slice(int(cs[0]), int(cs[-1]) + 1))
    bx, by = x[:, box[1]], y[box[0], :]
    br = r[box]
    up = (1.0 - np.abs(np.arctan2(by, bx)) / np.float32(math.pi)).astype(np.float32)
    pos = up * np.float32(RIM_BANDS - 1)
    lo = np.floor(pos).astype(np.intp)
    hi = np.minimum(lo + 1, RIM_BANDS - 1)
    frac = (pos - lo).astype(np.float32)

    # The ring, in its own plane: how far out (1 is its radius at rest) and where round it.
    ring_q = np.sqrt(x * x + (y / np.float32(RING_TILT)) ** 2).astype(np.float32)
    ring_phi = np.arctan2(y / np.float32(RING_TILT), x).astype(np.float32)
    # How fast ring_q grows across the screen at each point, so the ring's line can be one width
    # all the way round (a plain cut on ring_q is four times as thick at the ends as at the top).
    tilt2 = np.float32(RING_TILT * RING_TILT)
    ring_grad = (np.sqrt(x * x + (y / tilt2) ** 2) / np.maximum(ring_q, np.float32(1e-4))).astype(np.float32)
    # The points the ring can ever reach, at its smallest and its biggest: the ring is worked out
    # there only (flat indices), not over the whole screen.
    big = RING * (1.0 + RING_BASS) * (1.0 + 0.5 * SWELL)
    reach_ring = np.abs(np.clip(ring_q, RING, big) - ring_q) < np.float32(0.06) * ring_grad
    ring_at = np.flatnonzero(reach_ring)
    front_flat = np.broadcast_to(y > 0, (rows, cols)).ravel()

    rng = np.random.default_rng(rows * 7919 + cols)
    star = np.flatnonzero(rng.random(rows * cols) < 1.0 / STAR_EVERY)
    g = {"key": key, "rows": rows, "cols": cols, "x": x, "y": y, "r": r, "box": box,
         "bx": bx, "by": by, "br": br, "lo": lo, "hi": hi, "frac": frac,
         "ring_at": ring_at, "ring_q": ring_q.ravel()[ring_at], "ring_phi": ring_phi.ravel()[ring_at],
         "ring_grad": ring_grad.ravel()[ring_at], "ring_front": front_flat[ring_at],
         "star": star, "star_ink": (0.22 + 0.28 * rng.random(star.size)).astype(np.float32),
         "star_phase": (rng.random(star.size) * 2.0 * math.pi).astype(np.float32)}
    st["grid"] = g
    return g


def _state(ctx: Ctx) -> dict:
    st = ctx.state.get("ascii_orb")
    if st is None:
        st = ctx.state["ascii_orb"] = {
            "spin": 0.0, "shove": 0.0, "punch": 0.0, "since": 9.0, "waves": [],
            "seq": ctx.onset_seq, "rim": np.zeros(RIM_BANDS, np.float32), "bass": 0.0, "loud": 0.0,
        }
    return st


def _ease(old, new, dt: float):
    """Towards ``new``: quick on the way up, slow on the way down."""
    if dt <= 0:
        return old
    up = 1.0 - math.exp(-dt / RISE_S)
    down = 1.0 - math.exp(-dt / FALL_S)
    return old + (new - old) * np.where(new > old, up, down)


def _listen(ctx: Ctx, st: dict) -> None:
    """One frame of the sound into the orb's state."""
    dt = max(0.0, min(0.1, float(ctx.dt)))
    hit = 0.0
    if not ctx.silent:
        hit = float((ctx.drums or {}).get("kick", 0.0))
        if ctx.onset_seq != st["seq"] or ctx.onsets:
            hit = max(hit, min(1.0, float(ctx.onset_strength) or 0.7))
    st["seq"] = ctx.onset_seq
    fade = math.exp(-dt / PUNCH_S) if dt > 0 else 1.0
    st["punch"] = max(st["punch"] * fade, hit)
    st["shove"] = st["shove"] * (math.exp(-dt / SHOVE_S) if dt > 0 else 1.0) + SHOVE * hit * (1.0 - st["shove"] / (SHOVE * 2))

    bands = np.zeros(RIM_BANDS, np.float32) if ctx.silent else np.clip(ctx.display_bands(RIM_BANDS), 0.0, 1.0)
    st["rim"] = _ease(st["rim"], bands.astype(np.float32), dt).astype(np.float32)
    low = float(bands[: max(1, RIM_BANDS // 4)].mean()) if bands.size else 0.0
    st["bass"] = float(_ease(np.float32(st["bass"]), np.float32(low), dt))
    loud = 0.0 if ctx.silent else min(1.0, float(ctx.energy) / 0.35)
    st["loud"] = float(_ease(np.float32(st["loud"]), np.float32(loud), dt))
    st["spin"] = (st["spin"] + dt * (SPIN + SPIN_LOUD * st["loud"] + st["shove"])) % (2.0 * math.pi * 64.0)

    st["since"] += dt
    if hit > 0.45 and st["since"] >= WAVE_GAP_S:
        st["since"] = 0.0
        st["waves"].append([0.0, hit])
        del st["waves"][:-WAVES]
    for wave in st["waves"]:
        wave[0] += dt / WAVE_S
    st["waves"] = [w for w in st["waves"] if w[0] < 1.0]


def _light(ctx: Ctx, st: dict, g: dict) -> np.ndarray:
    """The picture as light, 0 to 1, six points a cell: stars, shock rings, the ring's back half,
    the orb, the ring's front half, in that order."""
    t = float(ctx.t)
    punch = float(st["punch"])
    rows, cols = g["rows"], g["cols"]
    f32 = np.float32

    light = np.zeros(rows * cols, np.float32)
    light[g["star"]] = g["star_ink"] * (f32(0.6) + f32(0.4) * np.sin(g["star_phase"] + f32(t * 1.3)))
    light = light.reshape(rows, cols)

    # Shock rings: thin, rolling out from the rim, behind the orb.
    r = g["r"]
    for age, strength in st["waves"]:
        radius = f32(1.0 + WAVE_REACH * age)
        ink = f32(0.7 * float(strength) * (1.0 - age) ** 2)
        width = f32(0.03 + 0.03 * age)
        np.maximum(light, (np.abs(r - radius) < width) * ink, out=light)

    # The ring: a tilted ellipse, its dashes running round; the back half goes behind the orb.
    # Worked out only on the points it can reach (ring_at, flat indices).
    ring_r = f32(RING * (1.0 + RING_BASS * st["bass"]) * (1.0 + 0.5 * SWELL * punch))
    on = np.abs(g["ring_q"] - ring_r) < f32(0.055) * g["ring_grad"]
    at = g["ring_at"][on]
    ink = (f32(0.7) + f32(0.3) * np.cos(g["ring_phi"][on] * f32(12.0) - f32(st["spin"] * 3.0)))         * f32(0.5 + 0.5 * min(1.0, st["bass"] * 1.5 + 0.3 * punch))
    ahead = g["ring_front"][on]
    flat_light = light.reshape(-1)
    back = at[~ahead]
    flat_light[back] = np.maximum(flat_light[back], ink[~ahead])

    # The orb, in its box: a sphere of the rim's radius at each angle, lit from the upper left,
    # turning under a pattern of land and latitude bands.
    box = g["box"]
    rim = st["rim"][g["lo"]] * (f32(1.0) - g["frac"]) + st["rim"][g["hi"]] * g["frac"]
    edge = f32(1.0 + SWELL * punch) + f32(BULGE) * rim * rim
    inside = g["br"] < edge
    inv = f32(1.0) / edge
    nx = g["bx"] * inv
    ny = g["by"] * inv
    nz = np.sqrt(np.maximum(f32(0.0), f32(1.0) - nx * nx - ny * ny))
    lx, ly, lz = -0.55 + 0.25 * math.sin(t * 0.21), -0.55, 0.63
    norm = math.sqrt(lx * lx + ly * ly + lz * lz)
    lambert = np.maximum(f32(0.0), nx * f32(lx / norm) + ny * f32(ly / norm) + nz * f32(lz / norm))

    tilt = 0.38
    ct, s_t = f32(math.cos(tilt)), f32(math.sin(tilt))
    oy = ny * ct - nz * s_t
    oz = ny * s_t + nz * ct
    spin = float(st["spin"])
    cs, sn = f32(math.cos(spin)), f32(math.sin(spin))
    ox = nx * cs + oz * sn
    oz2 = oz * cs - nx * sn
    land = (np.sin(ox * f32(3.1) + oy * f32(1.7)) * np.sin(oz2 * f32(2.6) - oy * f32(2.3))
            + np.sin(ox * f32(5.3) - oz2 * f32(4.1)) * f32(0.5))
    land = np.clip(land * f32(0.9) + f32(0.15), f32(0.0), f32(1.0))
    lat = f32(0.5) + f32(0.5) * np.cos(np.abs(oy) * f32(9.0))
    surface = f32(0.35) + f32(0.45) * land + f32(0.2) * lat * (f32(1.0) - land)

    flare = f32(0.25 + 0.75 * punch)
    rim_light = (f32(1.0) - nz) ** 3 * flare * (f32(0.6) + f32(0.4) * rim)
    shade = np.clip(f32(0.08) + f32(0.92) * lambert * surface + rim_light, f32(0.0), f32(1.0))
    sub = light[box]
    sub[inside] = shade[inside]

    # The ring's front half, over the orb.
    fore = at[ahead]
    flat_light[fore] = np.maximum(flat_light[fore], ink[ahead])
    return np.minimum(light, f32(1.0), out=light)


@mode("ASCII Orb", group="scenes", after="Boombox",
      blurb="a lit globe turning in space, all in ASCII picked by shape: kicks swell it and throw shock rings, "
            "the spectrum bulges its rim, the bass widens its ring. It never stands still")
def ascii_orb(ctx: Ctx):
    w, h = ctx.w, ctx.h
    if w < 20 or h < 8:
        return empty(w, h)
    st = _state(ctx)
    _listen(ctx, st)
    g = _grid(ctx, st)
    light = _light(ctx, st, g)
    codes = asciiart.to_ascii(light)
    # A cell's six points as six strided views: max, min and sum by five plain ops each on the
    # cell grid (a reduction over the reshaped axes was 0.7 ms for max alone at 190x50).
    parts = [light[r::3, c::2] for r in range(3) for c in range(2)]
    level = parts[0].copy()
    low = parts[0].copy()
    for p in parts[1:]:
        np.maximum(level, p, out=level)
        np.minimum(low, p, out=low)
    # Where a cell's light is flat (the face of the orb), the shape lookup has nothing to go on and
    # every cell turns the same stroke; there the character is picked by brightness from a density
    # ramp, so the globe's shading reads. Edges keep the shape pick.
    flat = (level - low < np.float32(FLAT)) & (level > np.float32(0.06))
    if flat.any():
        mean = parts[0] + parts[1]
        for p in parts[2:]:
            mean += p
        mean *= np.float32(1.0 / 6.0)
        step = np.clip(np.rint(np.power(mean, np.float32(0.8)) * np.float32(len(_RAMP) - 1)), 0, len(_RAMP) - 1).astype(np.intp)
        codes = np.where(flat, _RAMP_CODES[step], codes)
    codes[codes == 32] = SPACE
    cidx = ctx.ramp(0.30 + 0.70 * np.round(np.clip(level, 0.0, 1.0) * 16.0) * (1.0 / 16.0))
    return codes, cidx
