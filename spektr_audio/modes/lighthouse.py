"""Lighthouse: a light on a headland over a night sea, for music with no words."""
from __future__ import annotations

import math

import numpy as np

from ..render import cell_max, pack_braille
from . import Ctx, empty, mode, scene_height, speck_block, speck_grid
from .lanterns import BAR_SURE, _hear

#: Where the sea meets the sky, as a share of the height.
HORIZON = 0.62
#: With no bar to follow the lens turns once in this many seconds.
TURN_S = 8.0
#: How fast the lens falls in with the bar (seconds).
LOCK_S = 0.15
#: A ship's light is seen for about this long (seconds); no two ships put out closer than the gap.
SHIP_S = 16.0
SPAWN_GAP_S = 0.5
MAX_SHIPS = 10
#: Ships drift this share of the width a second, away from the rocks.
DRIFT = 0.004
#: Spray off the rocks on a downbeat, and the swell every beat leaves on the water (seconds to settle).
CRASH_S = 0.7
SWELL_S = 0.9
#: The beam reaches this share of the width when it lies flat across the picture.
REACH = 0.8
#: Where the tower stands and where the headland starts, in shares of the width.
TOWER_X, HEAD_X = 0.82, 0.66
TAU = 2.0 * math.pi


def _scenery(dr: int, dc: int, aspect: float) -> dict:
    """Everything that depends only on the size: the headland, the tower, the stars, the sea's waves."""
    rng = np.random.default_rng(67)
    yh = int(dr * HORIZON)
    sh = scene_height(dr, dc, aspect)           # sizes go by this; where things stand by dr
    unit = max(1, int(sh) // 100)
    y = np.arange(dr, dtype=np.float32)[:, None]
    x = np.arange(dc, dtype=np.float32)
    u = np.clip((x / dc - HEAD_X) / (1.0 - HEAD_X), 0.0, 1.0)

    # The headland: it climbs out of the sea, and its foot runs down the picture towards us.
    rise = u * u * (3.0 - 2.0 * u)
    crag = 0.012 * np.sin(u * 31.0) + 0.008 * np.sin(u * 77.0 + 1.0)
    top = yh - sh * (0.2 * np.clip(rise * 1.6, 0.0, 1.0) + crag * (u > 0.02))
    foot = yh + dr * (0.03 + 0.3 * u + 0.012 * np.sin(u * 53.0))
    on = (x / dc >= HEAD_X)[None, :]
    land = on & (y >= top[None, :]) & (y < foot[None, :])
    still = np.zeros((dr, dc), dtype=np.float32)
    still[on & (np.abs(y - top[None, :]) < 1.0)] = 0.4
    still[on & (np.abs(y - foot[None, :]) < 1.0)] = 0.22

    # The tower: tapered, in three bands, a gallery, the lamp room and its cap.
    cx = int(dc * TOWER_X)
    base = int(top[cx]) + unit
    tall = max(8, int(sh * 0.3))
    ty = base - tall
    yi = np.arange(dr, dtype=np.int32)[:, None]
    xi = np.arange(dc, dtype=np.int32)[None, :]
    climb = np.clip((base - y) / tall, 0.0, 1.0)
    half = (0.105 - 0.045 * climb) * tall * aspect
    off = np.abs(xi - cx)
    tower = (yi >= ty) & (yi < base) & (off <= half)
    band = ((base - yi) * 3 // max(1, tall)) % 2 == 0
    still[tower] = np.where(band, 0.6, 0.0)[np.nonzero(tower)[0], 0]
    still[tower & (off >= half - 1.0)] = 0.6
    room = max(3, int(tall * 0.1))
    gallery = (yi >= ty - unit) & (yi < ty) & (off <= 0.1 * tall * aspect)
    lamp_room = (yi >= ty - unit - room) & (yi < ty - unit) & (off <= 0.045 * tall * aspect)
    cap_h = max(2, room // 2)
    cap_y = ty - unit - room
    cap = (yi < cap_y) & (yi >= cap_y - cap_h) & (off <= 0.06 * tall * aspect * (1.0 - (cap_y - y) / cap_h))
    still[gallery | cap] = 0.55
    still[lamp_room] = 0.0
    still[lamp_room & (off >= 0.045 * tall * aspect - 1.0)] = 0.45
    land |= tower | gallery | lamp_room | cap
    ly = ty - unit - room // 2

    s = speck_block(sh)
    br, bc, blocks = speck_grid(dr, dc, s)
    stars = blocks(rng.random((br, bc)) < 0.002) & ~land & (y < yh - dr * 0.06)
    star_at = np.flatnonzero(stars)
    glow = (np.exp(-np.maximum(yh - y, 0.0) / (sh * 0.08)).astype(np.float32) * (y < yh) * ~land).astype(np.float32)

    # The sea: crests as short strokes, long near us and short far off. Laid out in shares of the
    # screen, so it is the same sea at double detail.
    rows = np.arange(yh, dr, dtype=np.float32)[:, None]
    depth = (rows - yh) / max(1, dr - yh)
    band = np.floor(np.sqrt(depth) * 40.0).astype(np.int32)        # bands of rows, thin far off, thick near us
    lane = np.random.default_rng(5).random((2, 64)) * 6.2832
    a = (x[None, :] / dc * 380.0) * (0.5 / (0.3 + 1.7 * depth)) + lane[0][band]
    b = a * 0.19 + lane[1][band]                                    # a second, longer wave: crests come in patches
    line = (band % 2 == 0)                                          # every other band carries a crest
    sea_land = land[yh:]
    wave_gain = ((0.35 + 0.5 * depth) * line * ~sea_land).astype(np.float32)

    # The beam's strip of rows, and the two patches round the lamp and at the foot of the rocks.
    reach = REACH * dc
    hb = int((2 * unit + reach * 0.07 * 1.7) / aspect) + 2
    b0, b1 = max(0, ly - hb), min(dr, ly + hb + 1)
    r_lamp = 12 * unit
    l0, l1, m0, m1 = max(0, ly - r_lamp), min(dr, ly + r_lamp + 1), max(0, cx - r_lamp), min(dc, cx + r_lamp + 1)
    lamp_d = np.sqrt((np.arange(m0, m1)[None, :] - cx) ** 2 + ((np.arange(l0, l1)[:, None] - ly) * aspect) ** 2)
    sx = int(dc * (HEAD_X + 0.03))
    sy = int(foot[sx])
    r_spray = max(4, int(sh * 0.14))
    s0, s1, t0, t1 = max(0, sy - r_spray), min(dr, sy + r_spray // 3), max(0, sx - r_spray), min(dc, sx + r_spray)
    spray_d = np.sqrt((np.arange(t0, t1)[None, :] - sx) ** 2 + ((np.arange(s0, s1)[:, None] - sy) * aspect) ** 2)
    star_phase = (rng.random(star_at.size) * 6.2832).astype(np.float32)
    grain = rng.random((dr, dc)).astype(np.float32)
    if s > 1:
        # A phase and a grain a block, so each star lights whole.
        star_phase = blocks(rng.random((br, bc)).astype(np.float32) * np.float32(6.2832)).ravel()[star_at]
        grain[stars] = blocks(rng.random((br, bc)).astype(np.float32))[stars]
    return {
        "yh": yh, "unit": unit, "still": still, "land": land, "glow": glow, "top": top,
        "tower": (cx, base, tall, ty, room, cap_y, cap_h, ly), "lanes": lane,
        "spray_c": (sx, sy, r_spray), "beam_band": (b0, b1),
        "star_at": star_at, "star_phase": star_phase,
        "wave_s": np.sin(a).astype(np.float32), "wave_c": np.cos(a).astype(np.float32),
        "patch_s": (0.6 * np.sin(b)).astype(np.float32), "patch_c": (0.6 * np.cos(b)).astype(np.float32),
        "wave_gain": wave_gain, "lamp": (cx, ly), "reach": reach,
        "beam_rows": slice(b0, b1), "beam_dy": (np.abs(np.arange(b0, b1) - ly) * aspect).astype(np.float32)[:, None],
        "beam_dx": x - cx, "beam_land": land[b0:b1],
        "lamp_at": (slice(l0, l1), slice(m0, m1)), "lamp_d": lamp_d.astype(np.float32), "lamp_r": float(r_lamp),
        "spray_at": (slice(s0, s1), slice(t0, t1)), "spray_d": spray_d.astype(np.float32), "spray_r": float(r_spray),
        "grain": grain,
    }


def _state(ctx: Ctx, dr: int, dc: int) -> dict:
    st = ctx.state.get("lighthouse")
    if st is None:
        st = ctx.state["lighthouse"] = {
            "chroma": np.zeros(12, np.float32), "bed": np.zeros(12, np.float32), "loud": 0.0,
            "last": -1, "since": 9.0, "swell": 0.0, "crash": 0.0, "sea": 0.0, "bar": None, "turn": 0.25 * TAU,
            "beat": ctx.beat_in_bar, "glow": 0.0, "size": None, "scene": None, "ships": [],
        }
    if st["size"] != (dr, dc):
        st["size"] = (dr, dc)
        st["scene"] = _scenery(dr, dc, float(ctx.dot_aspect))
    return st


def _beam(heat: np.ndarray, sc: dict, turn: float) -> None:
    """The two beams of the lens, seen from the side.

    A beam lying across the picture is at full length. One swinging towards us or away shortens
    to nothing; the one coming at us is the wide, bright one.
    """
    side, facing = math.sin(turn), math.cos(turn)
    strip = heat[sc["beam_rows"]]
    for way, near in ((1.0, facing), (-1.0, -facing)):
        length = sc["reach"] * abs(side)
        if length < 2.0:
            continue
        along = sc["beam_dx"] * np.float32(way if side >= 0 else -way)
        # Only the columns the beam reaches (ahead of the lamp, within its length): behind it the
        # width went below zero and the division blew up (inf, NaN) for a light of zero.
        on = np.flatnonzero((along > 0) & (along < np.float32(length)))
        if on.size == 0:
            continue
        c0, c1 = int(on[0]), int(on[-1]) + 1
        along = along[c0:c1]
        wide = 1.0 + 0.7 * near
        half = np.float32(sc["unit"]) + along * np.float32(0.07 * wide)
        power = np.clip(1.0 - along / np.float32(length), 0.0, 1.0) * (along > 0) * np.float32(0.3 + 0.22 * wide)
        edge = np.clip((half[None, :] - sc["beam_dy"]) / (0.4 * half[None, :] + 0.5), 0.0, 1.0)
        edge *= power[None, :]
        part = strip[:, c0:c1]
        np.maximum(part, edge, out=part)
    # The headland and the tower stand in front of the light.
    np.copyto(strip, sc["still"][sc["beam_rows"]], where=sc["beam_land"])


def _ships(heat: np.ndarray, ships: list, swell: float, sc: dict, t: float, dc: int, dr: int) -> None:
    """Each ship: a lamp on the horizon and its light lying on the water in a trembling line."""
    yh, unit = sc["yh"], sc["unit"]
    for x, light, n, phase in ships:
        heat[yh - 2 * unit:yh, max(0, x - unit):x + unit + 1] = light
        heat[max(0, yh - 4 * unit):yh - 2 * unit, x:x + max(1, unit // 2)] = 0.5 * light
        rows = np.arange(yh + 1, min(dr, yh + 1 + n))
        k = np.arange(rows.size, dtype=np.float32)
        sway = np.sin(k * 0.9 / unit + t * 2.1 + phase) * (0.5 + k * 0.05) * (1.0 + 1.5 * swell)
        cols = np.clip(x + sway.astype(np.int32), 0, dc - unit - 1)
        glint = (light * (1.0 - k / n) * (0.5 + 0.5 * np.sin(k * 1.7 / unit - t * 3.0 + phase))).astype(np.float32)
        for j in range(2 * unit):
            heat[rows, cols + j - unit] = np.maximum(heat[rows, cols + j - unit], glint)


def _advance(ctx: Ctx, st: dict) -> dict:
    """One frame of the music into the headland: the chord's glow, a ship for a melody note, the
    lens turning with the bar, the swell and the spray, the sea's run, every ship's drift. The
    picture is not touched: the terminal's drawing (``_heat``) and the tablet's GPU
    (``lighthouse_gpu``) both start from what this returns. The swell and the spray are read for
    this frame before they settle, as the drawing always read them."""
    sc = st["scene"]
    dt = max(ctx.dt, 0.0)
    dr, dc = ctx.dot_rows, ctx.dot_cols

    note, strength, chord = _hear(ctx, st)
    st["glow"] += (chord * (0.4 + 0.6 * st["loud"]) - st["glow"]) * (1.0 - math.exp(-dt / 0.8))

    # A melody note is a ship putting out: low notes far from the rocks, high notes close in.
    st["since"] += dt
    if note >= 0 and note != st["last"] and st["since"] >= SPAWN_GAP_S:
        st["since"] = 0.0
        seed = (ctx.frame * 7919 + note * 104729) % 2147483647
        jitter = (seed % 1000) / 1000.0 - 0.5
        st["ships"].append({"x": 0.04 + (note + 0.5 + jitter * 0.8) / 12.0 * (HEAD_X - 0.08), "age": 0.0,
                            "bright": 0.7 + 0.3 * min(1.0, 0.4 * st["loud"] + strength), "phase": seed % 628 / 100.0})
        del st["ships"][:-MAX_SHIPS]
    st["last"] = note

    # The lens: one turn a bar, so it flashes at us on the downbeat and again half way. No bar: a slow turn of its own.
    on_beat = ctx.bar_confidence >= BAR_SURE and ctx.beat_in_bar is not None
    if on_beat:
        # Go as far as the bar went since the last frame, then close what is left of the gap.
        bar = float(ctx.bar_phase) % 1.0
        went = (bar - st["bar"]) % 1.0 if st["bar"] is not None else 0.0
        st["turn"] += TAU * went if went < 0.2 else 0.0
        st["bar"] = bar
        err = (TAU * bar - st["turn"] + math.pi) % TAU - math.pi
        st["turn"] += err * (1.0 - math.exp(-dt / LOCK_S)) if dt > 0 else 0.0
        if ctx.beat_in_bar != st["beat"]:
            st["swell"] = 1.0 if ctx.beat_in_bar == 0 else max(st["swell"], 0.55)
            if ctx.beat_in_bar == 0:
                st["crash"] = 1.0
    else:
        st["turn"] += TAU / TURN_S * dt
        st["bar"] = None
    st["turn"] %= TAU
    st["beat"] = ctx.beat_in_bar

    # The sea: crests run in towards the rocks. Loud music raises more of them; a beat's swell more still.
    st["sea"] += (0.5 + 0.9 * st["loud"]) * dt

    unit = sc["unit"]
    alive, ships = [], []
    for ship in st["ships"]:
        ship["age"] += dt
        ship["x"] -= DRIFT * dt
        if ship["age"] > SHIP_S or ship["x"] < 0.01:
            continue
        alive.append(ship)
        fade = min(1.0, ship["age"] * 2.0) * max(0.0, 1.0 - ship["age"] / SHIP_S) ** 0.6
        ships.append((int(ship["x"] * dc), ship["bright"] * fade, max(2, int(dr * 0.2 * fade)), ship["phase"]))
    st["ships"] = alive
    out = {"glow": st["glow"], "loud": st["loud"], "swell": st["swell"], "crash": st["crash"], "sea": st["sea"],
           "turn": st["turn"], "ships": ships, "unit": unit}
    if dt > 0:
        st["crash"] *= math.exp(-dt / CRASH_S)
        st["swell"] *= math.exp(-dt / SWELL_S)
    return out


def _heat(ctx: Ctx, st: dict, now: dict) -> np.ndarray:
    """The light of every dot: sky, headland and tower, the sea, the ships, the beam, the lamp, spray."""
    sc = st["scene"]
    t = float(ctx.t)
    dr, dc = ctx.dot_rows, ctx.dot_cols
    yh = sc["yh"]

    # The sky: the glow on the horizon (the chord), the stars, then the land and the tower.
    heat = sc["glow"] * np.float32(0.05 + 0.25 * now["glow"] + 0.1 * now["loud"])
    np.maximum(heat, sc["still"], out=heat)
    flat = heat.reshape(-1)
    flat[sc["star_at"]] = 0.22 + 0.12 * np.sin(sc["star_phase"] + np.float32(t * 1.7))

    ph = now["sea"]
    crest = sc["wave_s"] * np.float32(math.cos(ph)) - sc["wave_c"] * np.float32(math.sin(ph))
    slow = 0.35 * t
    crest += sc["patch_s"] * np.float32(math.cos(slow))
    crest += sc["patch_c"] * np.float32(math.sin(slow))
    crest -= np.float32(1.38 - 0.25 * now["loud"] - 0.3 * now["swell"])
    np.clip(crest, 0.0, None, out=crest)
    crest *= sc["wave_gain"]
    crest *= np.float32(3.0)
    sea = heat[yh:]
    np.maximum(sea, crest, out=sea)
    heat[yh, :] = np.maximum(heat[yh, :], 0.07 + 0.1 * now["glow"])

    _ships(heat, now["ships"], now["swell"], sc, t, dc, dr)
    _beam(heat, sc, now["turn"])

    # The lamp: a glow that is always there, and a flare each time a beam swings through us.
    flare = abs(math.cos(now["turn"])) ** 8
    rows, cols = sc["lamp_at"]
    patch = heat[rows, cols]
    radius = sc["lamp_r"] * (0.3 + 0.7 * flare)
    np.maximum(patch, np.clip(1.0 - sc["lamp_d"] / np.float32(radius), 0.0, 1.0) * np.float32(0.7 + 0.9 * flare), out=patch)

    # Spray: the downbeat's wave breaks on the foot of the rocks, opens out and is gone.
    if now["crash"] > 0.02:
        rows, cols = sc["spray_at"]
        patch = heat[rows, cols]
        opened = sc["spray_r"] * (1.0 - 0.75 * now["crash"])
        np.maximum(patch, np.clip(1.0 - sc["spray_d"] / np.float32(opened), 0.0, 1.0) * np.float32(0.75 * now["crash"]), out=patch)
    return heat


#: Floats in a ``lighthouse_gpu`` frame: the head, MAX_SHIPS ships of four, the sea's 2 x 64
#: lane phases, the colour table.
GPU_HEAD = 32
GPU_FLOATS = GPU_HEAD + 4 * MAX_SHIPS + 128 + 17


def lighthouse_gpu(ctx: Ctx) -> np.ndarray | None:
    """Lighthouse for a GPU (the Android app): the music advanced exactly as for the dot picture,
    then the headland as ``GPU_FLOATS`` float32, for a shader that draws it at the screen's own
    detail from the same formulas (``tests/test_lighthouse_gpu.py``). ``None`` when too small.

    Head: design width and height, horizon, unit, time, the dot aspect, the glow's weight, the
    shore line's light, the sea's run, the crest threshold, the swell, the lens's turn, the spray,
    the beam's reach, the beam's first and last row; the tower (column, base, height, top, lamp
    room, cap row, cap height, lamp row); the spray's centre and radius, the lamp's radius; the
    ship count. Then ships (column, light, reflection rows, phase), the lanes, the colours."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 16 or dc < 24:
        return None
    st = _state(ctx, dr, dc)
    now = _advance(ctx, st)
    sc = st["scene"]
    cx, base, tall, ty, room, cap_y, cap_h, ly = sc["tower"]
    sx, sy, r_spray = sc["spray_c"]
    b0, b1 = sc["beam_band"]
    head = [dc, dr, sc["yh"], sc["unit"], float(ctx.t), float(ctx.dot_aspect),
            0.05 + 0.25 * now["glow"] + 0.1 * now["loud"], 0.07 + 0.1 * now["glow"], now["sea"],
            1.38 - 0.25 * now["loud"] - 0.3 * now["swell"], now["swell"], now["turn"], now["crash"],
            sc["reach"], b0, b1, cx, base, tall, ty, room, cap_y, cap_h, ly, sx, sy, r_spray, sc["lamp_r"],
            len(now["ships"]), 0.0, 0.0, 0.0]
    assert len(head) == GPU_HEAD
    ships = np.zeros(4 * MAX_SHIPS)
    for k, ship in enumerate(now["ships"][:MAX_SHIPS]):
        ships[4 * k:4 * k + 4] = ship
    lut = np.asarray(ctx.ramp(0.4 + 0.6 * np.arange(17, dtype=np.float32) / 16.0), dtype=np.float64)
    return np.concatenate([np.asarray(head, dtype=np.float64), ships, sc["lanes"].ravel(), lut]).astype(np.float32)


@mode("Lighthouse", group="lofi", after="Skyline",
      blurb="a lighthouse over a night sea: its beam turns once a bar and flashes on the beat, every melody note puts a ship's light on the horizon, the downbeat throws spray off the rocks")
def lighthouse(ctx: Ctx):
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 16 or dc < 24:
        return empty(ctx.w, ctx.h)
    st = _state(ctx, dr, dc)
    now = _advance(ctx, st)
    heat = _heat(ctx, st, now)
    sc = st["scene"]

    lit = sc["grain"] < heat * np.float32(1.7)
    codes = pack_braille(lit)
    # Dot density carries the brightness; the colour starts at 40% of the ramp (true black blackens the ramp's bottom third).
    cidx = ctx.ramp(0.4 + 0.6 * np.round(cell_max(np.clip(heat, 0.0, 1.0)) * 16.0) * (1.0 / 16.0))
    return codes, cidx
