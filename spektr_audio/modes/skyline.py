"""Skyline: a city at night seen from the road, for music with no words."""
from __future__ import annotations

import math

import numpy as np

from ..render import cell_max, pack_braille
from . import Ctx, empty, mode, scene_height, speck_block, speck_grid
from .lanterns import BAR_SURE, _hear

#: Where the street starts, as a share of the height.
GROUND = 0.88
#: A window stays lit about this long (seconds), each one a little more or less.
WINDOW_S = 14.0
#: No two notes light windows closer in time than this.
SPAWN_GAP_S = 0.3
#: Windows a note lights: this many, plus up to MORE with a strong note in loud music.
WINDOWS, MORE = 6, 12
#: Below this a window is dark.
WINDOW_OUT = 0.1
#: The share of windows that are on all night, dimly, so a quiet city is still a city.
NIGHT_OWLS = 0.12
#: A tower light's blink, seconds to fade; and its own slow blink when there is no beat to follow.
BLINK_S = 0.28
IDLE_BLINK_S = 1.8
#: A beat pushes the traffic forward; the push dies in this long (seconds).
RUSH_S = 0.35
#: How many of the tallest buildings carry a mast with a light.
MASTS = 4
#: Cars on the road, both lanes together.
CARS = 12
#: The three rows of buildings, back to front: (lowest, tallest, narrowest, widest, gap) in shares
#: of the screen, then how bright the body, its outline and its windows are. The towers stand in
#: the middle row; the front row is low, so the eye goes over it.
LAYERS = (
    (0.14, 0.42, 0.020, 0.050, 0.004, 0.0, 0.16, 0.4),
    (0.22, 0.74, 0.035, 0.070, 0.030, 0.0, 0.30, 0.7),
    (0.10, 0.40, 0.050, 0.110, 0.050, 0.0, 0.50, 1.0),
)
#: Roof shapes, and how often each comes up.
ROOFS = ("flat", "flat", "flat", "step", "step", "spire", "slant", "dome")


def _roof(kind: str, u: np.ndarray, crown: float, flip: bool) -> np.ndarray:
    """How far the roof rises above the top floor, in dots, across the building (u runs 0..1)."""
    off = np.abs(u - 0.5)
    if kind == "step":
        return crown * (0.5 * (off < 0.32) + 0.5 * (off < 0.16))
    if kind == "spire":
        return crown * 1.6 * np.clip(1.0 - off / 0.2, 0.0, 1.0)
    if kind == "slant":
        return crown * 0.7 * ((1.0 - u) if flip else u)
    if kind == "dome":
        return crown * 0.8 * np.sqrt(np.clip(1.0 - (off / 0.5) ** 2, 0.0, 1.0))
    return np.zeros_like(u)


def _town(rng) -> list[tuple]:
    """The buildings in shares of the screen, so the town is the same town at any size."""
    out = []
    for layer, (lo, hi, min_w, max_w, gap, *_light_levels) in enumerate(LAYERS):
        x = -rng.random() * min_w
        while x < 1.0:
            w = min_w + (max_w - min_w) * rng.random()
            centre = 1.0 - abs(x + w / 2.0 - 0.5) * 1.5                 # tall downtown, low at the edges
            tall = lo + (hi - lo) * rng.random() * max(0.25, centre)
            kind = ROOFS[int(rng.random() * len(ROOFS))]
            out.append((layer, x, x + w, tall, kind, rng.random() < 0.5, 1 + int(rng.random() * 3) // 2))
            x += w + rng.random() * gap
    return out


def _scenery(dr: int, dc: int, aspect: float) -> dict:
    """Everything that depends only on the size: buildings, windows, masts, stars, the moon, the road."""
    rng = np.random.default_rng(41)
    town = _town(rng)
    yg = int(dr * GROUND)
    sh = scene_height(dr, dc, aspect)           # sizes go by this; where things stand by dr
    unit = max(1, int(sh) // 100)                       # the smallest window is this many dots across
    y = np.arange(dr, dtype=np.float32)[:, None]
    yi = np.arange(dr, dtype=np.int32)[:, None]

    still = np.zeros((dr, dc), dtype=np.float32)
    owner = np.full((dr, dc), -1, dtype=np.int32)
    roofline = np.full(dc, yg, dtype=np.int32)      # the highest roof over each column
    win_px, win_of, win_own, win_note, win_gain = [], [], [], [], []
    tops = []
    k = 0
    for bid, (layer, x0, x1, tall, kind, flip, wide) in enumerate(town):
        fill, edge, shine = LAYERS[layer][5:]
        a, b = max(0, int(round(x0 * dc))), min(dc, int(round(x1 * dc)))
        if b - a < 3:
            continue
        roof = yg - max(3, int(sh * tall))
        u = (np.arange(a, b, dtype=np.float32) - x0 * dc) / max(1.0, (x1 - x0) * dc)
        top = np.maximum(1, roof - _roof(kind, u, sh * 0.07, flip).astype(np.int32))
        body = (yi[:yg] >= top[None, :])
        inner = body.copy()
        inner[1:] &= body[:-1]
        inner[:, 1:] &= body[:, :-1]
        inner[:, :-1] &= body[:, 1:]
        inner[:, 0] = inner[:, -1] = False
        block = still[:yg, a:b]
        block[body] = fill
        block[body & ~inner] = edge
        owner[:yg, a:b][body] = bid
        roofline[a:b] = np.minimum(roofline[a:b], top)
        if layer:
            peak = int(np.argmin(top))
            tops.append((int(top[peak]), a + peak, bid))
        # Windows, a regular grid under the top floor. The far row has none of its own: pinpricks, below.
        if layer == 0:
            continue
        s = unit if layer == 1 else 2 * unit
        wx, wy = s * wide, max(1, int(round(0.75 * s / aspect)))
        gy = np.arange(roof + wy + s, yg - wy - s, wy + s + unit, dtype=np.int64)
        gx = np.arange(a + s + unit, b - wx - s, wx + s + unit, dtype=np.int64)
        if not gy.size or not gx.size:
            continue
        origin = (gy[:, None] * dc + gx[None, :]).reshape(-1, 1)
        dots = (np.arange(wy, dtype=np.int64)[:, None] * dc + np.arange(wx, dtype=np.int64)[None, :]).reshape(1, -1)
        px = origin + dots
        n = px.shape[0]
        win_px.append(px.ravel())
        win_of.append(np.repeat(np.arange(k, k + n, dtype=np.int32), px.shape[1]))
        win_own.append(np.full(px.size, bid, dtype=np.int32))
        win_note.append(np.full(n, min(11, int((a + b) / 2.0 / dc * 12)), dtype=np.int32))
        win_gain.append(np.full(n, shine, dtype=np.float32))
        k += n
    land = owner >= 0

    # A window hidden behind a nearer building is not drawn.
    if win_px:
        px, of, own = np.concatenate(win_px), np.concatenate(win_of), np.concatenate(win_own)
        seen = owner.reshape(-1)[px] == own
        px, of = px[seen], of[seen]
        note, gain = np.concatenate(win_note), np.concatenate(win_gain)
    else:
        px, of = np.zeros(0, np.int64), np.zeros(0, np.int32)
        note, gain = np.zeros(0, np.int32), np.zeros(0, np.float32)

    # The far row: a few lit pinpricks, always on. Too far away to tell one window from the next.
    far_ids = np.array([i for i, bld in enumerate(town) if bld[0] == 0], dtype=np.int32)
    coarse = rng.random(((dr + 3 * unit) // (3 * unit), (dc + 3 * unit) // (3 * unit))) < 0.1
    prick = np.repeat(np.repeat(coarse, 3 * unit, axis=0), 3 * unit, axis=1)[:dr, :dc]
    cell = (np.arange(dr)[:, None] % (3 * unit) < unit) & (np.arange(dc)[None, :] % (3 * unit) < unit)
    still[prick & cell & np.isin(owner, far_ids) & (still == LAYERS[0][5])] = LAYERS[0][7]

    # A thin moon, high on the left: a disc with a second disc bitten out of it.
    xx = np.arange(dc, dtype=np.float32)[None, :]
    mx, my, mr = dc * 0.14, dr * 0.16, max(2.0, sh * 0.07)
    d1 = np.sqrt((xx - mx) ** 2 + ((y - my) * aspect) ** 2)
    d2 = np.sqrt((xx - mx - mr * 0.55) ** 2 + ((y - my + mr * 0.2) * aspect) ** 2)
    moon = (np.clip(mr + 0.5 - d1, 0.0, 1.0) * (d2 > mr * 0.95) * 0.9).astype(np.float32)
    still = np.maximum(still, np.where(land, 0.0, moon)).astype(np.float32)
    s = speck_block(sh)
    br, bc, blocks = speck_grid(dr, dc, s)
    # No star in front of the moon: one written over its disc punched a dark dot in the crescent
    # (user, 2026-12-01).
    stars = blocks(rng.random((br, bc)) < 0.0012) & ~land & (y < dr * 0.5) & (d1 > mr + 1.5)
    star_at = np.flatnonzero(stars)

    # Masts on the tallest buildings, each with a lamp: a small disc that the blink swells.
    masts = []
    r = 3 * unit
    seen_tops = [(top, cx) for top, cx, bid in sorted(tops) if owner[top, cx] == bid]
    for top, cx in seen_tops[:MASTS]:
        tip = max(r + 1, top - max(3, int(sh * 0.05)))
        still[tip:top, cx] = 0.3
        y0, y1, x0, x1 = max(0, tip - r), min(dr, tip + r + 1), max(0, cx - r), min(dc, cx + r + 1)
        d = np.sqrt((np.arange(x0, x1)[None, :] - cx) ** 2 + ((np.arange(y0, y1)[:, None] - tip) * aspect) ** 2)
        masts.append((tip, cx, slice(y0, y1), slice(x0, x1), np.clip(1.0 - d / (r + 0.5), 0.0, 1.0).astype(np.float32)))

    # The street: a kerb, a broken line down the middle, two lanes.
    still[yg, :] = 0.3
    road = dr - yg
    mid = yg + road // 2
    if road >= 6:
        still[mid, (np.arange(dc) // (6 * unit)) % 3 == 0] = 0.16
    lanes = (yg + max(1, road // 4), min(dr - unit, yg + (3 * road) // 4))

    glow = (np.exp(-np.maximum(yg - y, 0.0) / (sh * 0.16)).astype(np.float32) * (y < yg) * ~land).astype(np.float32)
    life = (WINDOW_S * (0.6 + 0.8 * rng.random(k))).astype(np.float32)
    floor = np.where(rng.random(k) < NIGHT_OWLS, 0.3 + 0.2 * rng.random(k), 0.0).astype(np.float32)
    car = np.random.default_rng(7)
    star_phase = (rng.random(star_at.size) * 6.2832).astype(np.float32)
    grain = rng.random((dr, dc)).astype(np.float32)
    if s > 1:
        # A phase and a grain a block, so each star lights whole.
        star_phase = blocks(rng.random((br, bc)).astype(np.float32) * np.float32(6.2832)).ravel()[star_at]
        grain[stars] = blocks(rng.random((br, bc)).astype(np.float32))[stars]
    return {
        "yg": yg, "still": still, "glow": glow, "unit": unit, "roofline": roofline, "land": land,
        "win_px": px, "win_of": of, "win_note": note, "win_gain": gain, "life": life, "floor": floor,
        "star_at": star_at, "star_phase": star_phase,
        "masts": masts, "lanes": lanes,
        "car_at": car.random(CARS), "car_pace": 0.6 + 0.8 * car.random(CARS),
        "grain": grain,
    }


def _state(ctx: Ctx, dr: int, dc: int) -> dict:
    st = ctx.state.get("skyline")
    if st is None:
        st = ctx.state["skyline"] = {
            "chroma": np.zeros(12, np.float32), "bed": np.zeros(12, np.float32), "loud": 0.0,
            "last": -1, "since": 9.0, "rush": 0.0, "blink": 0.0, "idle": 0.0,
            "beat": ctx.beat_in_bar, "glow": 0.0, "size": None, "scene": None, "win": None, "cars": None,
        }
    if st["size"] != (dr, dc):
        st["size"] = (dr, dc)
        st["scene"] = _scenery(dr, dc, float(ctx.dot_aspect))
        st["win"] = st["scene"]["floor"].copy()
        if st["cars"] is None:
            st["cars"] = st["scene"]["car_at"].copy()
    return st


def _light(st: dict, sc: dict, note: int, strength: float, frame: int) -> None:
    """A melody note lights windows in the part of town its pitch names: low notes on the left, high on the right."""
    win, notes = st["win"], sc["win_note"]
    if not win.size:
        return
    near = np.flatnonzero(np.abs(notes - note) <= 1)
    dark = near[win[near] < 0.35]
    if not dark.size:
        return
    rng = np.random.default_rng((frame * 7919 + note * 104729) % 2147483647)
    count = min(dark.size, WINDOWS + int(MORE * min(1.0, 0.5 * st["loud"] + strength)))
    pick = rng.choice(dark, size=count, replace=False)
    win[pick] = (0.7 + 0.3 * rng.random(count)).astype(np.float32)


def _traffic(st: dict, sc: dict, dt: float, dc: int) -> tuple[int, list]:
    """Cars as streaks of light, one lane each way. Loud music drives faster; a beat shoves them on.
    Moves them; returns the streaks' length and each car as (head column, row, going right)."""
    cars, unit = st["cars"], sc["unit"]
    push = st["rush"] * RUSH_S * (1.0 - math.exp(-dt / RUSH_S)) if dt > 0 else 0.0
    step = (0.02 + 0.07 * st["loud"]) * dt + 0.09 * push
    cars += sc["car_pace"] * step
    cars %= 1.2
    tail = max(2 * unit, int(dc * (0.012 + 0.03 * st["loud"] + 0.03 * st["rush"])))
    half = CARS // 2
    out = []
    for i in range(CARS):
        right = i < half
        x = int((cars[i] - 0.1) * dc) if right else int((1.1 - cars[i]) * dc)
        out.append((x, sc["lanes"][0 if right else 1], right))
    return tail, out


def _draw_traffic(heat: np.ndarray, unit: int, tail: int, cars: list, dc: int) -> None:
    for x, row, right in cars:
        a, b = (x - tail, x) if right else (x + 1, x + 1 + tail)
        a0, b0 = max(0, a), min(dc, b)
        if a0 < b0:
            fade = np.linspace(0.12, 0.6, tail, dtype=np.float32)
            if not right:
                fade = fade[::-1]
            band = heat[row:row + unit, a0:b0]
            np.maximum(band, fade[a0 - a:b0 - a][None, :], out=band)
        if 0 <= x < dc:
            heat[row:row + unit, max(0, x - unit):x + unit] = 1.0


def _advance(ctx: Ctx, st: dict) -> dict:
    """One frame of the music into the city: the chord's glow, windows lit by a note and going out,
    the tower lights' blink and the traffic's rush on the beat, the cars moving, the plane. The
    picture is not touched: the terminal's drawing (``_heat``) and the tablet's GPU
    (``skyline_gpu``) both start from what this returns. The blink and the rush are read for this
    frame before they settle, as the drawing always read them."""
    sc = st["scene"]
    dr, dc = ctx.dot_rows, ctx.dot_cols
    dt = max(ctx.dt, 0.0)
    t = float(ctx.t)

    note, strength, chord = _hear(ctx, st)
    st["glow"] += (chord * (0.4 + 0.6 * st["loud"]) - st["glow"]) * (1.0 - math.exp(-dt / 0.8))

    # Windows go out slowly, each at its own pace, down to the few that are on all night.
    win = st["win"]
    if dt > 0 and win.size:
        win *= np.exp(-dt / sc["life"])
        np.maximum(win, sc["floor"], out=win)
    st["since"] += dt
    if note >= 0 and note != st["last"] and st["since"] >= SPAWN_GAP_S:
        st["since"] = 0.0
        _light(st, sc, note, strength, ctx.frame)
    st["last"] = note

    # The beat: the tower lights blink and the traffic lurches. With no beat to follow the lights blink slowly on their own.
    on_beat = ctx.bar_confidence >= BAR_SURE and ctx.beat_in_bar is not None
    if on_beat and ctx.beat_in_bar != st["beat"]:
        down = ctx.beat_in_bar == 0
        st["blink"] = 1.0 if down else max(st["blink"], 0.7)
        st["rush"] = 1.0 if down else max(st["rush"], 0.55)
        st["idle"] = 0.0
    elif not on_beat:
        st["idle"] += dt
        if st["idle"] >= IDLE_BLINK_S:
            st["idle"] = 0.0
            st["blink"] = max(st["blink"], 0.6)
    st["beat"] = ctx.beat_in_bar

    # A plane crosses high up, one slow pass every fifty seconds, its lamp on the same blink.
    unit = sc["unit"]
    lap = (t / 50.0) % 1.0
    plane = (int((lap * 1.3 - 0.15) * dc), int(dr * (0.07 + 0.08 * lap)), 0.3 + 0.7 * st["blink"])
    tail, cars = _traffic(st, sc, dt, dc)
    now = {"sky": 0.12 + 0.55 * st["glow"] + 0.3 * st["loud"], "shine": (win * sc["win_gain"]),
           "lamp": 0.35 + 1.4 * st["blink"], "plane": plane, "tail": tail, "cars": cars, "unit": unit}
    if dt > 0:
        st["blink"] *= math.exp(-dt / BLINK_S)
        st["rush"] *= math.exp(-dt / RUSH_S)
    return now


def _heat(ctx: Ctx, st: dict, now: dict) -> np.ndarray:
    """The light of every dot: the sky's glow, the town, the stars, the windows, the masts' lamps,
    the plane, the traffic."""
    sc = st["scene"]
    dc = ctx.dot_cols
    t = float(ctx.t)
    # The sky: the glow behind the town (the chord), a few stars; then the town itself.
    # Loud music lifts the glow too, so the town answers the level even with no chord to hear.
    heat = sc["glow"] * np.float32(now["sky"])
    np.maximum(heat, sc["still"], out=heat)
    flat = heat.reshape(-1)
    stars = sc["star_at"]
    flat[stars] = np.maximum(flat[stars], 0.2 + 0.1 * np.sin(sc["star_phase"] + np.float32(t * 1.7)))
    flat[sc["win_px"]] = now["shine"][sc["win_of"]]
    lamp = np.float32(now["lamp"])
    for _tip, _cx, rows, cols, disc in sc["masts"]:
        patch = heat[rows, cols]
        np.maximum(patch, disc * lamp, out=patch)
    unit = sc["unit"]
    px, py, v = now["plane"]
    if 0 <= px < dc - 4 * unit:
        # A plane at night: a thin dim body and its lamp at the nose on the blink. It was a solid
        # block and read as a stray brick in the sky (user, 2026-12-01).
        row = py + unit // 2
        body = heat[row, px:px + 3 * unit]
        np.maximum(body, np.float32(0.3), out=body)
        nose = heat[py:py + unit, px + 3 * unit:px + 4 * unit]
        np.maximum(nose, np.float32(v), out=nose)
    _draw_traffic(heat, unit, now["tail"], now["cars"], dc)
    return heat


#: Floats in a ``skyline_gpu`` frame: the head, CARS cars of four, the colour table.
GPU_HEAD = 16
GPU_FLOATS = GPU_HEAD + 4 * CARS + 17


def skyline_gpu(ctx: Ctx) -> np.ndarray | None:
    """Skyline for a GPU (the Android app): the music advanced exactly as for the dot picture, then
    the city's moving parts as ``GPU_FLOATS`` float32. The town itself goes up once as textures
    (``skyline_gpu_bytes``), built at the size the app draws, one texel a dot. ``None`` when small.

    Head: width and height in dots, ground row, unit, time, the sky glow's weight, the masts'
    lamp, the plane's column, row and light, the streaks' length, how many windows, the windows'
    dark level, then 0s. Cars: head column, row, going right, 0. Then the colour table."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 16 or dc < 24:
        return None
    st = _state(ctx, dr, dc)
    now = _advance(ctx, st)
    st["gpu_now"] = now
    sc = st["scene"]
    px, py, pv = now["plane"]
    head = [dc, dr, sc["yg"], sc["unit"], float(ctx.t), now["sky"], now["lamp"], px, py, pv, now["tail"],
            float(st["win"].size), WINDOW_OUT, 0.0, 0.0, 0.0]
    assert len(head) == GPU_HEAD
    cars = np.zeros(4 * CARS)
    for k, (x, row, right) in enumerate(now["cars"]):
        cars[4 * k:4 * k + 3] = (x, row, 1.0 if right else 0.0)
    lut = np.asarray(ctx.ramp(0.4 + 0.6 * np.arange(17, dtype=np.float32) / 16.0), dtype=np.float64)
    return np.concatenate([np.asarray(head, dtype=np.float64), cars, lut]).astype(np.float32)


def skyline_gpu_bytes(ctx: Ctx, town: bool) -> bytes:
    """After ``skyline_gpu``: every window's light this frame, a byte each; with ``town``, then the
    town as two pictures one texel a dot, row by row from the top: RGBA (still light, the sky
    glow's shape, the masts' lamp discs, land) and the window each dot belongs to (16-bit, little
    end first, 0 for none, else the window's number plus one)."""
    st = ctx.state.get("skyline")
    if st is None or "gpu_now" not in st:
        return b""
    sc = st["scene"]
    shine = np.clip(np.rint(st["gpu_now"]["shine"] * 255.0), 0, 255).astype(np.uint8)
    if not town:
        return shine.tobytes()
    dr, dc = ctx.dot_rows, ctx.dot_cols
    lamps = np.zeros((dr, dc), np.float32)
    for _tip, _cx, rows, cols, disc in sc["masts"]:
        np.maximum(lamps[rows, cols], disc, out=lamps[rows, cols])
    rgba = np.stack([sc["still"], sc["glow"], lamps, sc["land"].astype(np.float32)], axis=-1)
    rgba = np.clip(np.rint(rgba * 255.0), 0, 255).astype(np.uint8)
    ids = np.zeros(dr * dc, np.uint16)
    ids[sc["win_px"]] = (sc["win_of"] + 1).astype(np.uint16)
    return shine.tobytes() + rgba.tobytes() + ids.astype("<u2").tobytes()


@mode("Skyline", group="lofi", after="Lanterns",
      blurb="a city at night from the road: every melody note lights windows, the beat blinks the tower lights and shoves the traffic on, the chord warms the sky")
def skyline(ctx: Ctx):
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 16 or dc < 24:
        return empty(ctx.w, ctx.h)
    st = _state(ctx, dr, dc)
    now = _advance(ctx, st)
    heat = _heat(ctx, st, now)
    sc = st["scene"]

    lit = sc["grain"] < heat * np.float32(1.7)
    # A window is a whole square until it is out: its colour fades, not its dots.
    lit.reshape(-1)[sc["win_px"]] = now["shine"][sc["win_of"]] > WINDOW_OUT
    codes = pack_braille(lit)
    # Dot density carries the brightness; the colour starts at 40% of the ramp (true black blackens the ramp's bottom third).
    cidx = ctx.ramp(0.4 + 0.6 * np.round(cell_max(np.clip(heat, 0.0, 1.0)) * 16.0) * (1.0 / 16.0))
    return codes, cidx
