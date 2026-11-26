"""Breakers: a beach at night with the sea coming in, for music with no words."""
from __future__ import annotations

import math

import numpy as np

from ..render import cell_max, pack_braille
from . import Ctx, empty, mode, scene_height, speck_block, speck_grid
from .lanterns import BAR_SURE, _hear

#: Where the sea meets the sky and where it meets the sand, as shares of the height.
HORIZON = 0.34
SHORE = 0.8
#: A roller takes this many bars from the horizon to the sand, so it breaks on a downbeat. With no
#: bar to follow it takes TRAVEL_S seconds and a new one starts every BORN_GAP_S.
TRAVEL_BARS = 4
TRAVEL_S = 9.0
BORN_GAP_S = 2.25
#: After it breaks, the wash runs up the sand and back in this share of the travel (one bar of four).
WASH = 0.25
#: How steeply rollers bunch up towards the horizon.
PERSPECTIVE = 1.7
#: A glint on the water lasts this long (seconds); no two closer than the gap; this many at most.
GLINT_S = 3.2
GLINT_GAP_S = 0.45
MAX_GLINTS = 14
#: A beat's lift on the crests, seconds to settle.
SWELL_S = 0.9
TAU = 2.0 * math.pi


def _scenery(dr: int, dc: int, aspect: float) -> dict:
    """Everything that depends only on the size: the moon on the horizon, the stars, the moon's path, the sand."""
    rng = np.random.default_rng(131)
    yh, ys = int(dr * HORIZON), int(dr * SHORE)
    sh = scene_height(dr, dc, aspect)           # sizes go by this; where things stand by dr
    unit = max(1, int(sh) // 100)
    y = np.arange(dr, dtype=np.float32)[:, None]
    x = np.arange(dc, dtype=np.float32)[None, :]

    # The moon, half risen out of the sea, and its halo.
    mx, mr = dc * 0.3, max(3.0, sh * 0.085)
    d = np.sqrt(((x - mx) / aspect) ** 2 + (y - yh) ** 2)
    sky = y < yh
    still = (np.clip(mr + 0.5 - d, 0.0, 1.0) * 0.95 * sky).astype(np.float32)
    halo = (np.exp(-np.maximum(d - mr, 0.0) / (mr * 1.5)) * (d > mr) * sky).astype(np.float32)
    s = speck_block(sh)
    br, bc, blocks = speck_grid(dr, dc, s)
    stars = blocks(rng.random((br, bc)) < 0.0028) & (y < yh - dr * 0.03) & (d > mr * 1.6)
    star_at = np.flatnonzero(stars)

    # The moon's path on the water: narrow at the horizon, wide at our feet, broken into streaks.
    rows = np.arange(yh, ys, dtype=np.float32)[:, None]
    depth = (rows - yh) / max(1, ys - yh)
    wide = dc * (0.02 + 0.2 * depth)
    path = np.exp(-(((x - mx) / wide) ** 2)).astype(np.float32) * (0.9 - 0.45 * depth)
    a = x / dc * 300.0 / (0.25 + 1.6 * depth) + rows * 1.9
    sr, sc_, sand_blocks = speck_grid(dr - ys, dc, s)
    sand = (sand_blocks(rng.random((sr, sc_)) < 0.012) * 0.16).astype(np.float32)
    star_phase = (rng.random(star_at.size) * 6.2832).astype(np.float32)
    grain = rng.random((dr, dc)).astype(np.float32)
    foam = rng.random((dr, dc)).astype(np.float32)
    if s > 1:
        # A phase and a grain a block, so each star and grain of sand lights whole.
        star_phase = blocks(rng.random((br, bc)).astype(np.float32) * np.float32(6.2832)).ravel()[star_at]
        grain[stars] = blocks(rng.random((br, bc)).astype(np.float32))[stars]
        on_sand = sand > 0
        grain[ys:][on_sand] = sand_blocks(rng.random((sr, sc_)).astype(np.float32))[on_sand]
    return {
        "yh": yh, "ys": ys, "unit": unit, "sh": sh, "mr": mr, "still": still, "halo": halo,
        "star_at": star_at, "star_phase": star_phase,
        "path": path, "wave_s": np.sin(a).astype(np.float32), "wave_c": np.cos(a).astype(np.float32),
        "sand": sand, "u": (x[0] / dc).astype(np.float32),
        "grain": grain, "foam": foam,
    }


def _state(ctx: Ctx, dr: int, dc: int) -> dict:
    st = ctx.state.get("breakers")
    if st is None:
        st = ctx.state["breakers"] = {
            "chroma": np.zeros(12, np.float32), "bed": np.zeros(12, np.float32), "loud": 0.0,
            "rollers": [{"d": d, "phase": 1.7 * i, "amp": 0.8} for i, d in enumerate((0.78, 0.52, 0.27, 0.03))],
            "glints": [], "last": -1, "since": 9.0, "born": 0.0, "swell": 0.0, "beat": ctx.beat_in_bar,
            "glow": 0.0, "size": None, "scene": None, "n": 4,
        }
    if st["size"] != (dr, dc):
        st["size"] = (dr, dc)
        st["scene"] = _scenery(dr, dc, float(ctx.dot_aspect))
    return st


def _roller(heat: np.ndarray, sc: dict, r: dict, t: float, lift: float) -> None:
    """One roller, drawn over whatever is behind it: a lit crest, a face that darkens down to the trough, foam as it breaks."""
    dr, dc = heat.shape
    yh, ys = sc["yh"], sc["ys"]
    e = min(1.0, r["d"])
    near = e ** PERSPECTIVE
    base = yh + (ys - yh) * near
    tall = sc["sh"] * (0.004 + 0.085 * e * e) * r["amp"] * lift
    u = sc["u"]
    shape = 0.72 + 0.2 * np.sin(u * TAU * 1.5 + r["phase"] + t * 0.35) + 0.08 * np.sin(u * TAU * 5.0 - r["phase"] * 2.0)
    top = base - tall * shape
    y0, y1 = max(yh, int(top.min()) - 1), min(ys + 1, int(base) + 2)
    if y1 <= y0:
        return
    rel = np.arange(y0, y1, dtype=np.float32)[:, None] - top[None, :]
    span = np.maximum(base - top, 1.0)[None, :]
    body = (rel >= 0.0) & (rel < span)
    edge = max(1.0, tall * 0.16)
    bright = 0.4 + 0.55 * e
    face = np.clip(1.0 - rel / span, 0.0, 1.0) ** 1.6 * (0.1 + 0.3 * e)
    value = np.where(rel < edge, bright, face)
    breaking = (e - 0.76) / 0.24
    if breaking > 0.0:
        foam = sc["foam"][y0:y1]
        value = np.where((rel < span * (0.35 + 0.65 * breaking)) & (foam < 0.75 * breaking), 0.85, value)
    patch = heat[y0:y1]
    patch[body] = value[body].astype(np.float32)


def _wash(heat: np.ndarray, sc: dict, r: dict) -> None:
    """A broken roller's foam running up the sand and sliding back."""
    dr, dc = heat.shape
    ys, unit = sc["ys"], sc["unit"]
    w = min(1.0, (r["d"] - 1.0) / WASH)
    run = math.sin(math.pi * min(1.0, w * 1.15)) ** 0.8 if w < 1.0 / 1.15 else 0.0
    reach = (dr - ys) * 0.8 * run * r["amp"]
    front = ys + reach + unit * 2.0 * np.sin(sc["u"] * TAU * 3.0 + r["phase"])
    rel = np.arange(ys, dr, dtype=np.float32)[:, None] - front[None, :]
    fade = 1.0 - w
    sheet = (rel < 0.0) * (0.12 + 0.3 * fade) * (sc["foam"][ys:] < 0.25 + 0.6 * fade)
    line = (np.abs(rel) < 1.0 + unit) * (0.35 + 0.55 * fade)
    patch = heat[ys:]
    np.maximum(patch, np.maximum(sheet, line).astype(np.float32), out=patch)


def _advance(ctx: Ctx, st: dict) -> tuple[float, list, list]:
    """One frame of the music into the beach: the chord's glow, the bar's rollers and swell, a
    glint for a melody note. The picture is not touched: the terminal's drawing (``_heat``) and the
    tablet's GPU (``breakers_gpu``) both start from this. Returns the crests' lift, the rollers
    far to near, and the glints to draw now as (column, row, half width, half height, light)."""
    sc = st["scene"]
    dt = max(ctx.dt, 0.0)
    t = float(ctx.t)
    yh, ys, unit = sc["yh"], sc["ys"], sc["unit"]
    dc = ctx.dot_cols

    note, strength, chord = _hear(ctx, st)
    st["glow"] += (chord * (0.4 + 0.6 * st["loud"]) - st["glow"]) * (1.0 - math.exp(-dt / 0.8))

    # The bar drives the sea: a roller leaves the horizon on a downbeat and reaches the sand four bars on.
    barred = ctx.bar_confidence >= BAR_SURE and ctx.beat_in_bar is not None and ctx.tempo_bpm > 0.0
    st["born"] += dt
    born = False
    if barred:
        if ctx.beat_in_bar != st["beat"]:
            st["swell"] = 1.0 if ctx.beat_in_bar == 0 else max(st["swell"], 0.55)
            born = ctx.beat_in_bar == 0 and st["born"] >= 1.0
        rate = dt / (TRAVEL_BARS * 4.0 * 60.0 / float(ctx.tempo_bpm))
    else:
        born = st["born"] >= BORN_GAP_S
        rate = dt / TRAVEL_S
    st["beat"] = ctx.beat_in_bar
    st["swell"] *= math.exp(-dt / SWELL_S) if dt > 0 else 1.0
    if born:
        st["born"] = 0.0
        st["n"] += 1
        st["rollers"].append({"d": 0.0, "phase": (st["n"] * 1.7) % TAU, "amp": 0.6 + 0.5 * st["loud"]})
    for r in st["rollers"]:
        r["d"] += rate
    st["rollers"] = [r for r in st["rollers"] if r["d"] < 1.0 + WASH][-8:]

    # A melody note is a glint on the water: low notes to the left, high notes to the right.
    st["since"] += dt
    if note >= 0 and note != st["last"] and st["since"] >= GLINT_GAP_S:
        st["since"] = 0.0
        seed = (ctx.frame * 7919 + note * 104729) % 2147483647
        jitter = (seed % 1000) / 1000.0 - 0.5
        st["glints"].append({"u": 0.06 + (note + 0.5 + jitter * 0.8) / 12.0 * 0.88, "e": 0.12 + 0.8 * ((seed // 1000) % 100) / 100.0,
                             "age": 0.0, "bright": 0.7 + 0.3 * min(1.0, 0.4 * st["loud"] + strength),
                             "phase": seed % 628 / 100.0})
        del st["glints"][:-MAX_GLINTS]
    st["last"] = note

    lift = 0.75 + 0.45 * st["loud"] + 0.35 * st["swell"]
    rollers = sorted(st["rollers"], key=lambda r: r["d"])
    alive, glints = [], []
    for g in st["glints"]:
        g["age"] += dt
        if g["age"] > GLINT_S:
            continue
        alive.append(g)
        fade = min(1.0, g["age"] * 6.0) * max(0.0, 1.0 - g["age"] / GLINT_S) ** 0.6
        blink = 0.75 + 0.25 * math.sin(t * 9.0 + g["phase"])
        cy = int(yh + (ys - yh) * g["e"] ** PERSPECTIVE)
        cx = int(g["u"] * dc)
        across, up = unit * (2 + int(3 * g["e"])), unit * (1 + int(1.5 * g["e"]))
        glints.append((cx, cy, across, up, g["bright"] * fade * blink))
    st["glints"] = alive
    return lift, rollers, glints


def _heat(ctx: Ctx, st: dict, lift: float, rollers: list, glints: list) -> np.ndarray:
    """The light of every dot: the sky, the moon's path, the sand, the rollers, the glints."""
    sc = st["scene"]
    t = float(ctx.t)
    yh, ys, unit = sc["yh"], sc["ys"], sc["unit"]
    dc = ctx.dot_cols

    # The sky: the moon on the horizon, its halo (the chord), the stars.
    heat = sc["halo"] * np.float32(0.1 + 0.32 * st["glow"])
    np.maximum(heat, sc["still"], out=heat)
    flat = heat.reshape(-1)
    twinkle = (0.22 + 0.12 * np.sin(sc["star_phase"] + np.float32(t * 1.7))).astype(np.float32)
    flat[sc["star_at"]] = np.maximum(flat[sc["star_at"]], twinkle)

    # The open water: the moon's path, shimmering; brighter when the chord is full.
    ph = t * 0.7
    streak = sc["wave_s"] * np.float32(0.5 * math.cos(ph)) + sc["wave_c"] * np.float32(0.5 * math.sin(ph))
    streak += np.float32(0.5)
    heat[yh:ys] = sc["path"] * streak * np.float32(0.3 + 0.5 * st["glow"])
    heat[yh, :] = np.maximum(heat[yh, :], 0.1)

    # The sand, then the sea on top of it: far rollers first, so a near one hides what is behind it.
    heat[ys:] = sc["sand"]
    for r in rollers:
        if r["d"] < 1.0:
            _roller(heat, sc, r, t, lift)
        else:
            _wash(heat, sc, r)

    # A four-point sparkle: a long thin arm across, a short one up and down; bigger near us.
    thin = max(1, unit // 2)
    for cx, cy, across, up, light in glints:
        v = np.float32(light)
        y0, y1, x0, x1 = max(yh, cy), min(ys, cy + thin), max(0, cx - across), min(dc, cx + across + 1)
        if y0 < y1 and x0 < x1:
            np.maximum(heat[y0:y1, x0:x1], v, out=heat[y0:y1, x0:x1])
        y0, y1, x0, x1 = max(yh, cy - up), min(ys, cy + up + 1), max(0, cx), min(dc, cx + thin)
        if y0 < y1 and x0 < x1:
            np.maximum(heat[y0:y1, x0:x1], v, out=heat[y0:y1, x0:x1])
    return heat


#: Floats in a ``breakers_gpu`` frame: the head, 8 rollers of four, MAX_GLINTS glints of five,
#: the colour table.
GPU_HEAD = 16
GPU_ROLLERS = 8
GPU_FLOATS = GPU_HEAD + 4 * GPU_ROLLERS + 5 * MAX_GLINTS + 17


def breakers_gpu(ctx: Ctx) -> np.ndarray | None:
    """Breakers for a GPU (the Android app): the music advanced exactly as for the dot picture,
    then the beach as ``GPU_FLOATS`` float32, for a shader that draws it at the screen's own detail
    from the same formulas (``tests/test_breakers_gpu.py``). ``None`` when too small.

    Head: design width and height in dots, horizon row, shore row, time, the crests' lift, the
    halo's weight, the path's weight, the dot aspect, the moon's x and radius, the unit, how many
    rollers, how many glints. Rollers far to near: distance, phase, height, 0. Glints: column,
    row, half width, half height, light. Then the colour for each sixteenth of light."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 20 or dc < 24:
        return None
    st = _state(ctx, dr, dc)
    lift, rollers, glints = _advance(ctx, st)
    sc = st["scene"]
    head = [dc, dr, sc["yh"], sc["ys"], float(ctx.t), lift, 0.1 + 0.32 * st["glow"], 0.3 + 0.5 * st["glow"],
            float(ctx.dot_aspect), dc * 0.3, sc["mr"], sc["unit"], len(rollers), len(glints), 0.0, 0.0]
    assert len(head) == GPU_HEAD
    rolls = np.zeros(4 * GPU_ROLLERS)
    for k, r in enumerate(rollers[-GPU_ROLLERS:]):
        rolls[4 * k:4 * k + 3] = (r["d"], r["phase"], r["amp"])
    sparks = np.zeros(5 * MAX_GLINTS)
    for k, g in enumerate(glints[:MAX_GLINTS]):
        sparks[5 * k:5 * k + 5] = g
    lut = np.asarray(ctx.ramp(0.4 + 0.6 * np.arange(17, dtype=np.float32) / 16.0), dtype=np.float64)
    return np.concatenate([np.asarray(head, dtype=np.float64), rolls, sparks, lut]).astype(np.float32)


@mode("Breakers", group="lofi", after="Static Shooting Star",
      blurb="a beach at night: rollers come in from the horizon and break on the downbeat, every melody note is a glint on the water, the chord lights the moon's path")
def breakers(ctx: Ctx):
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 20 or dc < 24:
        return empty(ctx.w, ctx.h)
    st = _state(ctx, dr, dc)
    lift, rollers, glints = _advance(ctx, st)
    heat = _heat(ctx, st, lift, rollers, glints)
    sc = st["scene"]

    lit = sc["grain"] < heat * np.float32(1.7)
    codes = pack_braille(lit)
    shade = np.clip(heat, 0.0, 1.0)
    # Dot density carries the brightness; the colour starts at 40% of the ramp, as in Lanterns.
    cidx = ctx.ramp(0.4 + 0.6 * np.round(cell_max(shade) * 16.0) * (1.0 / 16.0))
    return codes, cidx
