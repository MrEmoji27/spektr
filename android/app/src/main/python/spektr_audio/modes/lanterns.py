"""Lanterns: a lake at night, for music with no words."""
from __future__ import annotations

import math

import numpy as np

from ..render import cell_max, pack_braille
from . import Ctx, empty, mode, scene_height, speck_block, speck_grid

#: How fast the heard chroma is followed, and the bed (what has sounded a while), in seconds.
FOLLOW_S = 0.06
BED_S = 2.5
#: A melody note rises at least this share of the loudest class above the bed, and is itself at
#: least MELODY_SHARE of the loudest.
RISE = 0.12
MELODY_SHARE = 0.45
#: No two lanterns closer in time than this, and never more than this many up at once.
SPAWN_GAP_S = 0.55
MAX_LANTERNS = 16
#: A lantern's life, seconds, and its climb, in screen heights a second.
LIFE_S = 13.0
CLIMB = 0.04
#: Where the water starts, as a share of the height.
HORIZON = 0.64
#: A beat's swell on the water, how long it takes to settle (seconds).
SWELL_S = 0.9
BAR_SURE = 0.5
#: Silence this long puts the night out: the moon, the stars and the moonlit range fade away and
#: only the ridges stay. They fade out over NIGHT_OUT_S and come back over NIGHT_IN_S.
HUSH_S = 1.5
NIGHT_OUT_S = 0.8
NIGHT_IN_S = 0.4


def _hear(ctx: Ctx, st: dict) -> tuple[int, float, float]:
    """The melody note now (or -1), how strong it is, and how full the chord under it is."""
    dt = max(ctx.dt, 0.0)
    k = np.float32(1.0 - math.exp(-dt / FOLLOW_S)) if dt > 0 else np.float32(1.0)
    heard = np.zeros(12, np.float32) if ctx.silent else np.asarray(ctx.chroma, np.float32)[:12]
    st["chroma"] += (heard - st["chroma"]) * k
    loud = 0.0 if ctx.silent else min(1.0, float(ctx.energy) / 0.35)
    st["loud"] += (loud - st["loud"]) * float(k)
    c = st["chroma"]
    top = float(c.max())
    if ctx.silent or top <= 1e-4:
        st["bed"] *= np.float32(0.98)
        return -1, 0.0, 0.0
    share = c / top
    kb = np.float32(1.0 - math.exp(-dt / BED_S)) if dt > 0 else np.float32(1.0)
    st["bed"] += (share - st["bed"]) * kb
    rise = np.where(share >= MELODY_SHARE, share - st["bed"], 0.0)
    note = int(np.argmax(rise))
    strength = float(rise[note])
    chord = float(np.clip((np.sort(st["bed"])[-3:].sum() - 1.0) / 1.5, 0.0, 1.0))
    return (note if strength >= RISE else -1), strength, chord


def _scenery(dr: int, dc: int, aspect: float) -> dict:
    """Everything that depends only on the size: ridges, stars, the moon's disc, the noise."""
    rng = np.random.default_rng(23)
    x = np.arange(dc, dtype=np.float32)
    yh = int(dr * HORIZON)
    sh = scene_height(dr, dc, aspect)           # sizes go by this; where things stand by dr
    u = x / max(1, dc - 1)
    far = yh - sh * (0.13 + 0.07 * np.sin(u * 7.1 + 1.3) + 0.04 * np.sin(u * 17.0 + 0.4)
                     + 0.02 * np.sin(u * 41.0))
    near = yh - sh * np.clip(0.11 * np.sin(u * 4.3 - 0.9) + 0.03 * np.sin(u * 23.0) - 0.02, 0.0, None)
    y = np.arange(dr, dtype=np.float32)[:, None]
    behind_far = y >= far[None, :]
    behind_near = y >= near[None, :]
    land = (behind_far | behind_near) & (y < yh)
    rim = (np.abs(y - far[None, :]) < 1.0) & ~behind_near & (y < yh)
    near_rim = (np.abs(y - near[None, :]) < 1.0) & (near[None, :] < yh - 1) & (y < yh)
    far_body = behind_far & ~behind_near & (y < yh)
    # Stars and specks are drawn on a block grid (one dot a block at double detail), so their
    # count and size on screen do not change with the detail.
    s = speck_block(sh)
    br, bc, blocks = speck_grid(dr, dc, s)
    star_y = (np.arange(br, dtype=np.float32) * s)[:, None]
    star_x = np.minimum(np.arange(bc) * s, dc - 1)
    stars = blocks((rng.random((br, bc)) < 0.0035) & (star_y < far[None, star_x] - 2))
    star_phase = blocks(rng.random((br, bc)).astype(np.float32) * np.float32(6.2832))
    mx, my = dc * 0.77, dr * 0.2
    mr = max(2.0, sh * 0.075)
    xx = np.arange(dc, dtype=np.float32)[None, :]
    d = np.sqrt((xx - mx) ** 2 + ((y - my) * aspect) ** 2)
    moon = np.clip(mr + 0.5 - d, 0.0, 1.0) * 0.95
    moon += np.exp(-np.maximum(d - mr, 0.0) / (mr * 1.6)).astype(np.float32) * 0.22 * (d > mr)
    moon = np.where(land, 0.0, moon).astype(np.float32)
    glow_shape = np.exp(-np.maximum(yh - y, 0.0) / (sh * 0.09)).astype(np.float32) * (y < yh)
    # Built once: the ridges drawn by their lit edge (always there), and the night that silence
    # puts out (the moon, the far range faintly moonlit). The land is dark.
    night = np.where(land, 0.0, moon)
    night = np.where(far_body, 0.015, night).astype(np.float32)
    ridges = np.where(rim, 0.85, 0.0)
    ridges = np.where(near_rim, 0.55, ridges).astype(np.float32)
    glow = (np.broadcast_to(glow_shape, (dr, dc)) * ~land).astype(np.float32)
    star_at = np.flatnonzero(stars)
    # The water's shimmer, sin(a + phase) = sin a cos phase + cos a sin phase, so a frame only mixes two stored waves.
    rows = np.arange(yh, dr, dtype=np.float32)[:, None]
    a = np.arange(dc, dtype=np.float32)[None, :] * np.float32(0.21) + rows * np.float32(1.9)
    grain = rng.random((dr, dc)).astype(np.float32)
    if s > 1:
        # One grain a block where the stars are, so each lights whole. The far range's moonlit
        # specks stay one dot each, as fine as the moon's haze: as blocks they read twice as thick
        # as the sky's dots (user, 2026-12-03, at fine detail).
        grain[stars] = blocks(rng.random((br, bc)).astype(np.float32))[stars]
    return {
        "yh": yh, "mr": mr, "ridges": ridges, "night": night, "glow": glow,
        "star_at": star_at, "star_phase": star_phase.ravel()[star_at],
        "wave_s": np.sin(a).astype(np.float32), "wave_c": np.cos(a).astype(np.float32),
        "depth": ((np.arange(yh, dr) - yh) / max(1, dr - yh)).astype(np.float32),
        "grain": grain,
    }


def _state(ctx: Ctx, dr: int, dc: int) -> dict:
    st = ctx.state.get("lanterns")
    if st is None:
        st = ctx.state["lanterns"] = {
            "chroma": np.zeros(12, np.float32), "bed": np.zeros(12, np.float32), "loud": 0.0,
            "lights": [], "last": -1, "since": 9.0, "swell": 0.0, "beat": ctx.beat_in_bar,
            "glow": 0.0, "size": None, "scene": None,
            "night": 0.0 if ctx.silent else 1.0, "hush": 0.0,
        }
    if st["size"] != (dr, dc):
        st["size"] = (dr, dc)
        st["scene"] = _scenery(dr, dc, float(ctx.dot_aspect))
    return st


def _advance(ctx: Ctx, st: dict, dr: int, dc: int) -> list[tuple[float, float, float, float]]:
    """One frame of the music into the lake: the chord's glow, a lantern for a melody note, the
    beat's swell, every lantern's climb. The lanterns to draw now: (x, y, radius, light), in dots.
    The picture is not touched: the terminal's drawing (``_heat``) and the tablet's GPU
    (``lanterns_gpu``) both start from this."""
    sc = st["scene"]
    dt = max(ctx.dt, 0.0)
    t = float(ctx.t)
    yh = sc["yh"]

    note, strength, chord = _hear(ctx, st)
    st["glow"] += (chord * (0.4 + 0.6 * st["loud"]) - st["glow"]) * (1.0 - math.exp(-dt / 0.8))
    st["hush"] = st["hush"] + dt if ctx.silent else 0.0
    out = st["hush"] >= HUSH_S
    st["night"] += ((0.0 if out else 1.0) - st["night"]) * (1.0 - math.exp(-dt / (NIGHT_OUT_S if out else NIGHT_IN_S)))
    if out and st["night"] < 0.01:
        st["night"] = 0.0

    st["since"] += dt
    if note >= 0 and note != st["last"] and st["since"] >= SPAWN_GAP_S:
        st["since"] = 0.0
        seed = (ctx.frame * 7919 + note * 104729) % 2147483647
        jitter = (seed % 1000) / 1000.0 - 0.5
        margin = dc * 0.08
        x = margin + (note + 0.5 + jitter * 0.8) / 12.0 * (dc - 2 * margin)
        size = 2.0 + 1.8 * min(1.0, 0.4 * st["loud"] + strength)
        st["lights"].append({"x": x, "y": float(yh - 2), "age": 0.0, "size": size,
                             "bright": 0.75 + 0.25 * st["loud"], "phase": seed % 628 / 100.0,
                             "climb": CLIMB * (0.8 + 0.4 * ((seed // 1000) % 100) / 100.0)})
        del st["lights"][:-MAX_LANTERNS]
    st["last"] = note

    if ctx.bar_confidence >= BAR_SURE and ctx.beat_in_bar is not None and ctx.beat_in_bar != st["beat"]:
        st["swell"] = 1.0 if ctx.beat_in_bar == 0 else max(st["swell"], 0.55)
    st["beat"] = ctx.beat_in_bar
    st["swell"] *= math.exp(-dt / SWELL_S) if dt > 0 else 1.0

    alive, shown = [], []
    for lt in st["lights"]:
        lt["age"] += dt
        lt["y"] -= lt["climb"] * dr * dt
        if lt["age"] > LIFE_S or lt["y"] < -4:
            continue
        alive.append(lt)
        fade = min(1.0, lt["age"] * 3.0) * max(0.0, 1.0 - lt["age"] / LIFE_S) ** 0.7
        cx = lt["x"] + math.sin(t * 0.7 + lt["phase"]) * 2.5 * min(1.0, lt["age"] / 2.0)
        shown.append((cx, lt["y"], lt["size"], lt["bright"] * fade))
    st["lights"] = alive
    return shown


def _heat(ctx: Ctx, st: dict, shown, dr: int, dc: int) -> np.ndarray:
    """The light of every dot, 0 and up: the sky, the lanterns, the water giving them back."""
    sc = st["scene"]
    t = float(ctx.t)
    yh = sc["yh"]

    # The sky: the horizon's glow (the chord), the ridges, and the night (moon, moonlit range,
    # stars) as bright as the music lets it be; the land hides them.
    # Whole-screen arrays are kept from frame to frame: at fine detail the screen is a million
    # dots, and a new 4 MB array for each step cost Lanterns 2-3 ms a frame (2026-12-10).
    buf = st.get("_heat_buf")
    if buf is None or buf[0].shape != (dr, dc):
        buf = st["_heat_buf"] = (np.empty((dr, dc), np.float32), np.empty((dr, dc), np.float32),
                                 np.empty((dr, dc), bool))
    heat, tmp, mask = buf
    np.multiply(sc["glow"], np.float32(0.06 + 0.3 * st["glow"]), out=heat)
    np.maximum(heat, sc["ridges"], out=heat)
    night = np.float32(st["night"])
    if night > 0.0:
        np.multiply(sc["night"], night, out=tmp)
        np.maximum(heat, tmp, out=heat)
        flat = heat.reshape(-1)
        twinkle = (0.22 + 0.12 * np.sin(sc["star_phase"] + np.float32(t * 1.7))) * night
        flat[sc["star_at"]] = np.maximum(flat[sc["star_at"]], twinkle.astype(np.float32))

    # The lanterns, in front of the mountains: a bright core and a soft glow, fading with age.
    for cx, cy, r, glow in shown:
        reach = int(r * 4) + 2
        x0, x1 = max(0, int(cx) - reach), min(dc, int(cx) + reach + 1)
        y0, y1 = max(0, int(cy) - reach), min(yh, int(cy) + reach + 1)
        if x0 >= x1 or y0 >= y1:
            continue
        gx = np.arange(x0, x1, dtype=np.float32)[None, :] - cx
        gy = (np.arange(y0, y1, dtype=np.float32)[:, None] - cy) * np.float32(ctx.dot_aspect) * 0.62
        d = np.sqrt(gx * gx * 1.35 + gy * gy)
        light = (np.clip(r + 0.5 - d, 0.0, 1.0) + np.exp(-d / (r * 0.9)) * 0.22 * (d > r)) * glow
        patch = heat[y0:y1, x0:x1]
        np.maximum(patch, light.astype(np.float32), out=patch)

    # The water gives the sky back, upside down, broken into trembling streaks; the swell of a beat bends it further.
    rows = np.arange(yh, dr)
    depth = sc["depth"]
    src = np.clip(2 * yh - rows - 1, 0, yh - 1)
    amp = (0.4 + 2.5 * depth) * (1.0 + 2.5 * st["swell"])
    shift = (np.sin(rows * 0.9 + t * 1.3) * amp + np.sin(rows * 0.37 - t * 0.8) * amp * 0.6).astype(np.int32)
    # Each water row is its sky row turned by ``shift``: two slices a row, not a gather of every dot.
    mirror = tmp[:rows.size]
    for i, (s_row, k) in enumerate(zip(src.tolist(), (shift % dc).tolist())):
        sky = heat[s_row]
        mirror[i, :dc - k] = sky[k:]
        mirror[i, dc - k:] = sky[:k]
    dim = mask[:rows.size]
    np.less_equal(mirror, 0.3, out=dim)
    mirror[dim] = 0.0
    ph = t * 0.6
    water = heat[yh:]
    np.multiply(sc["wave_s"], np.float32(0.45 * math.cos(ph)), out=water)
    streak = tmp[rows.size:2 * rows.size] if 2 * rows.size <= dr else np.empty_like(water)
    np.multiply(sc["wave_c"], np.float32(0.45 * math.sin(ph)), out=streak)
    water += streak
    water += np.float32(0.55)
    water *= (0.5 * (1.0 - 0.6 * depth))[:, None]
    water *= mirror
    heat[yh, :] = np.maximum(heat[yh, :], 0.06 + 0.1 * st["glow"])
    return heat


#: Floats in a ``lanterns_gpu`` frame: the head, MAX_LANTERNS lanterns of four, the colour table.
GPU_HEAD = 16
GPU_FLOATS = GPU_HEAD + 4 * MAX_LANTERNS + 17


def lanterns_gpu(ctx: Ctx) -> np.ndarray | None:
    """Lanterns for a GPU (the Android app): the music advanced exactly as for the dot picture,
    then the lake as ``GPU_FLOATS`` float32. A shader draws the scene from these at the screen's
    own detail, from the same formulas as ``_scenery`` and ``_heat`` (``tests/test_lanterns_gpu.py``
    holds the two to each other). ``None`` when the grid is too small to draw.

    Head: design width and height in dots, horizon row, time, the sky glow's weight, the shore
    line's light, the swell, the dot aspect, how many lanterns, the moon's x, y and radius, and
    the night (1 with music, fading to 0 in silence: the moon, stars and moonlit range).
    Then each lantern's x, y, radius and light; then the palette index of ``ramp(0.4 + 0.6 q/16)``
    for q = 0..16, the colour of a dot whose light rounds to q sixteenths."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 16 or dc < 24:
        return None
    st = _state(ctx, dr, dc)
    shown = _advance(ctx, st, dr, dc)
    head = [dc, dr, st["scene"]["yh"], float(ctx.t), 0.06 + 0.3 * st["glow"], 0.06 + 0.1 * st["glow"],
            st["swell"], float(ctx.dot_aspect), len(shown), dc * 0.77, dr * 0.2, st["scene"]["mr"],
            st["night"], 0.0, 0.0, 0.0]
    assert len(head) == GPU_HEAD
    lamps = np.zeros(4 * MAX_LANTERNS)
    for k, lamp in enumerate(shown[:MAX_LANTERNS]):
        lamps[4 * k:4 * k + 4] = lamp
    lut = np.asarray(ctx.ramp(0.4 + 0.6 * np.arange(17, dtype=np.float32) / 16.0), dtype=np.float64)
    return np.concatenate([np.asarray(head, dtype=np.float64), lamps, lut]).astype(np.float32)


@mode("Lanterns", group="lofi", after="Ember",
      blurb="a lake at night: every melody note sends a lantern up from the shore, the chord warms the sky")
def lanterns(ctx: Ctx):
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 16 or dc < 24:
        return empty(ctx.w, ctx.h)
    st = _state(ctx, dr, dc)
    shown = _advance(ctx, st, dr, dc)
    heat = _heat(ctx, st, shown, dr, dc)
    sc = st["scene"]

    _, tmp, lit = st["_heat_buf"]                  # _heat's spare arrays, free again by now
    np.multiply(heat, np.float32(1.7), out=tmp)
    np.less(sc["grain"], tmp, out=lit)
    codes = pack_braille(lit)
    shade = np.clip(heat, 0.0, 1.0, out=tmp)
    # Dot density carries the brightness; the colour starts at 40% of the ramp, so a faint glow is still a colour (true black blackens the ramp's bottom third).
    cidx = ctx.ramp(0.4 + 0.6 * np.round(cell_max(shade) * 16.0) * (1.0 / 16.0))
    return codes, cidx
