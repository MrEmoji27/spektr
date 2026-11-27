"""Night Train: the view from a train window at night, for music with a pulse.

A window with rounded corners, and through it the country going by. The moon stands still, far
off; mountains crawl, the hills with their village move a little faster, a wood of firs faster
again, and the telegraph poles flash past, one through the middle of the window on every beat,
blurred by the speed, the wires dipping and rising between them. Every beat the rail joint jolts
the view. Every melody note lights a window in the village, the house nearest its pitch, C on the
left to B on the right. The chord warms the horizon. A drop sends a train past the other way,
its windows drawn out into streaks of light. In silence the train slows to a stop."""
from __future__ import annotations

import math

import numpy as np

from ..render import cell_max, pack_braille
from . import Ctx, empty, mode, scene_height, speck_block, speck_grid
from .conductor import conduct
from .lanterns import _hear

#: Where the mountains, the hills and the ground stand, as shares of the height.
FAR_LINE = 0.5
HILL_LINE = 0.6
GROUND = 0.8
#: The poles' spacing (screen widths); how fast each layer moves, as a share of the poles' speed.
POLE_GAP = 0.6
FAR = 0.025
HILLS = 0.1
TREES = 0.4
BALLAST = 1.8
#: With no beat, poles a second at full loudness; silence stops the train over STOP_S.
POLES_S = 1.6
STOP_S = 2.5
START_S = 1.2
#: The jolt of a rail joint on the beat: how far (scene heights) and how fast it settles.
JOLT = 0.008
JOLT_S = 0.12
#: A window lit by a note fades over WINDOW_S; no two notes closer than SPAWN_GAP_S.
WINDOW_S = 6.0
SPAWN_GAP_S = 0.3
#: The passing train: seconds to go by, and its length in screen widths.
PASS_S = 1.8
PASS_LEN = 3.0
#: Motion blur: the exposure, seconds.
EXPO_S = 0.03


def _heights(rng: np.random.Generator, loop: int, dc: int, base: float, swell: float, waves: int) -> np.ndarray:
    """A rolling skyline along a loop ``loop`` columns long: a few sines that close on themselves."""
    x = np.arange(loop, dtype=np.float32) / loop * 2.0 * math.pi
    h = np.zeros(loop, dtype=np.float32)
    for k in range(waves):
        f = int(rng.integers(1 + k * 2, 3 + k * 3)) * max(1, loop // dc)
        h += np.float32(swell / (k + 1)) * np.sin(x * f + rng.random() * 6.2832).astype(np.float32)
    return np.float32(base) + h


def _firs(rng: np.random.Generator, loop: int, sh: float, aspect: float) -> np.ndarray:
    """A wood of firs along a loop: pointed tops of random heights, close, over a low undergrowth."""
    wx = np.arange(loop, dtype=np.float32)
    h = np.full(loop, sh * 0.04, dtype=np.float32)
    at = 0.0
    while at < loop:
        tall = sh * (0.07 + 0.08 * rng.random())
        half = tall * (0.28 + 0.1 * rng.random()) / max(aspect, 1e-6)
        d = np.abs(wx - at)
        d = np.minimum(d, loop - d)
        # A fir's side is stepped, branch over branch.
        side = 1.0 - d / max(half, 1.0)
        steps = np.floor(side * 5.0) / 5.0 + 0.06 * np.sin(d * 0.9)
        h = np.maximum(h, tall * np.clip(np.maximum(side, steps * 0.92), 0.0, 1.0))
        at += half * (0.5 + 0.7 * rng.random())
    return h


def _outline(yy: np.ndarray, top: np.ndarray) -> np.ndarray:
    """A skyline's edge, whole: each column lit from its own height to the lower of its
    neighbours', so a steep slope is a line, not a column of dots."""
    lo = np.minimum(top, np.minimum(np.roll(top, 1), np.roll(top, -1)))
    return (yy >= lo[None, :]) & (yy <= top[None, :])


def _scenery(dr: int, dc: int, aspect: float) -> dict:
    rng = np.random.default_rng(53)
    sh = scene_height(dr, dc, aspect)
    y = np.arange(dr, dtype=np.float32)[:, None]
    x = np.arange(dc, dtype=np.float32)[None, :]

    # The window: rounded corners; the frame round it dark, its inner lip catching the light.
    mx, my = int(dc * 0.035), int(dr * 0.07)
    rc = sh * 0.09
    ix = np.clip(np.maximum(mx + rc - x, x - (dc - 1 - mx - rc)), 0.0, None)
    iy = np.clip(np.maximum(my + rc / aspect - y, y - (dr - 1 - my - rc / aspect)), 0.0, None) * aspect
    inside = (np.sqrt(ix * ix + iy * iy) <= rc) & (x >= mx) & (x < dc - mx) & (y >= my) & (y < dr - my)
    lip = inside & ~(np.roll(inside, 1, 0) & np.roll(inside, -1, 0) & np.roll(inside, 1, 1) & np.roll(inside, -1, 1))

    # The sky: stars a block each, the moon and its halo, the horizon's glow.
    s = speck_block(sh)
    br, bc, blocks = speck_grid(dr, dc, s)
    stars = blocks(rng.random((br, bc)) < 0.0016) & (y < dr * FAR_LINE - sh * 0.12)
    mxm, mym, mr = dc * 0.76, dr * 0.22, max(2.0, sh * 0.05)
    d = np.sqrt((x - mxm) ** 2 + ((y - mym) * aspect) ** 2)
    moon = (np.clip(mr + 0.5 - d, 0.0, 1.0) * 0.95
            + np.exp(-np.maximum(d - mr, 0.0) / (mr * 0.9)) * 0.16 * (d > mr)).astype(np.float32)
    # The moon's face: two darker seas.
    for sx, sy, sr in ((-0.3, -0.2, 0.35), (0.25, 0.3, 0.28)):
        ds = np.sqrt((x - mxm - sx * mr) ** 2 + ((y - mym) * aspect - sy * mr) ** 2)
        moon = np.where((ds < sr * mr) & (d < mr), 0.6, moon).astype(np.float32)
    glow = np.exp(-np.maximum(dr * HILL_LINE - y, 0.0) / (sh * 0.08)).astype(np.float32)

    loop_far, loop_hill, loop_tree = 6 * dc, 5 * dc, 4 * dc
    far = _heights(rng, loop_far, dc, sh * 0.13, sh * 0.06, 3)
    # Moonlit snow on the high ground: a few dots under the ridge, only where it stands tall.
    hill = _heights(rng, loop_hill, dc, sh * 0.06, sh * 0.03, 3)
    trees = _firs(rng, loop_tree, sh, aspect)
    # The village on the hills: houses at places along the hills' loop.
    houses = []
    at = rng.random() * dc * 0.3
    while at < loop_hill - dc * 0.05:
        if rng.random() < 0.55:
            w = dc * (0.018 + 0.016 * rng.random())
            h = sh * (0.03 + 0.025 * rng.random())
            houses.append({"x": float(at), "w": float(w), "h": float(h), "dim": float(rng.random() < 0.3),
                           "roof": float(0.5 + 0.4 * rng.random())})
            at += w * (1.4 + 1.5 * rng.random())
        else:
            at += dc * (0.05 + 0.2 * rng.random())
    streaks = rng.random((4, 64)).astype(np.float32)
    return {
        "sh": sh, "aspect": aspect, "inside": inside, "outside_at": np.flatnonzero(~inside),
        "lip_at": np.flatnonzero(lip), "window": (mx, my), "stars_at": np.flatnonzero(stars),
        "moon": moon, "moon_box": (int(max(0, mym - 4 * mr / aspect)), int(min(dr, mym + 4 * mr / aspect)),
                                   int(max(0, mxm - 4 * mr)), int(min(dc, mxm + 4 * mr))),
        "glow": glow, "far": far, "hill": hill, "trees": trees, "houses": houses, "streaks": streaks,
        "grain": rng.random((dr, dc)).astype(np.float32),
    }


def _state(ctx: Ctx, dr: int, dc: int) -> dict:
    st = ctx.state.get("train")
    if st is None:
        st = ctx.state["train"] = {
            "chroma": np.zeros(12, np.float32), "bed": np.zeros(12, np.float32), "loud": 0.0, "glow": 0.0,
            "pos": 0.0, "speed": 0.0 if ctx.silent else POLES_S, "lit": {}, "last": -1, "since": 9.0,
            "seen_drops": ctx.drops, "pass": None, "jolt": 0.0, "size": None, "scene": None,
        }
    if st["size"] != (dr, dc):
        st["size"] = (dr, dc)
        st["scene"] = _scenery(dr, dc, float(ctx.dot_aspect))
    return st


def _advance(ctx: Ctx, st: dict, dc: int) -> None:
    """One frame of the music into the journey."""
    dt = min(max(ctx.dt, 0.0), 0.1)
    t = float(ctx.t)
    note, strength, chord = _hear(ctx, st)
    st["glow"] += (chord * (0.4 + 0.6 * st["loud"]) - st["glow"]) * (1.0 - math.exp(-dt / 0.8))
    m = conduct(ctx, st)

    # Speed in poles a second: one a beat with a tempo; louder runs faster with none; silence stops.
    if ctx.silent:
        want = 0.0
    elif ctx.tempo_bpm > 0.0:
        want = 1.0 / max(m.beat_s, 0.2)
    else:
        want = POLES_S * (0.6 + 0.8 * st["loud"])
    st["speed"] += (want - st["speed"]) * (1.0 - math.exp(-dt / (STOP_S if want < st["speed"] else START_S)))
    st["pos"] += st["speed"] * dt
    if ctx.tempo_bpm > 0.0 and not ctx.silent:
        # Lean onto the beat: a pole through the middle of the window on it.
        err = ((st["pos"] - m.phase) + 0.5) % 1.0 - 0.5
        st["pos"] -= err * min(1.0, dt / 0.25)
        if m.beat:
            st["jolt"] = 1.0 if m.down else 0.6
    st["jolt"] *= math.exp(-dt / JOLT_S)

    # A note lights a window: the house nearest its pitch on screen.
    st["since"] += dt
    sc = st["scene"]
    if note >= 0 and note != st["last"] and st["since"] >= SPAWN_GAP_S and sc["houses"]:
        st["since"] = 0.0
        want_x = dc * (0.08 + 0.84 * (note + 0.5) / 12.0)
        loop = sc["hill"].size
        shift = st["pos"] * POLE_GAP * HILLS * dc
        best, best_d = None, 1e9
        for i, h in enumerate(sc["houses"]):
            sx = (h["x"] - shift) % loop
            if sx < dc and abs(sx - want_x) < best_d:
                best, best_d = i, abs(sx - want_x)
        if best is not None:
            st["lit"][best] = max(st["lit"].get(best, 0.0), 0.75 + 0.25 * min(1.0, st["loud"] + strength))
    st["last"] = note
    k = math.exp(-dt / WINDOW_S)
    st["lit"] = {i: v * k for i, v in st["lit"].items() if v * k > 0.08}

    if (m.drop or ctx.drops != st["seen_drops"]) and not ctx.silent:
        st["pass"] = t
    st["seen_drops"] = ctx.drops
    if st["pass"] is not None and t - st["pass"] > PASS_S:
        st["pass"] = None


def _layer(heat: np.ndarray, top: np.ndarray, floor: int, edge: float) -> None:
    """A skyline: everything under ``top`` down to ``floor`` dark, its edge lit ``edge``."""
    dr = heat.shape[0]
    t0 = int(max(0, top.min() - 1))
    rows = np.arange(t0, min(floor, dr), dtype=np.int32)[:, None]
    under = rows >= top[None, :]
    band = heat[t0:min(floor, dr)]
    band[under] = 0.0
    band[_outline(rows, top)] = edge


def _heat(ctx: Ctx, st: dict, dr: int, dc: int) -> np.ndarray:
    sc = st["scene"]
    sh, asp = sc["sh"], sc["aspect"]
    t = float(ctx.t)
    heat = np.zeros((dr, dc), dtype=np.float32)
    flat = heat.reshape(-1)
    yf, yh, yg = int(dr * FAR_LINE), int(dr * HILL_LINE), int(dr * GROUND)
    pos = st["pos"] * POLE_GAP * dc                   # columns travelled by the near layer
    cols = np.arange(dc)

    # Sky: the horizon's glow (the chord), the stars, the moon.
    g = np.float32(0.025 + 0.2 * st["glow"])
    heat[:yh] = sc["glow"][:yh] * g
    flat[sc["stars_at"]] = 0.5
    y0, y1, x0, x1 = sc["moon_box"]
    np.maximum(heat[y0:y1, x0:x1], sc["moon"][y0:y1, x0:x1], out=heat[y0:y1, x0:x1])

    # Mountains, crawling; their ridge moonlit.
    far = sc["far"]
    top = (yf - far[(cols + int(pos * FAR)) % far.size]).astype(np.int32)
    _layer(heat, top, yg, 0.6)
    # Further off, fainter: the mountains hatched at twice the hills' spacing.
    rows = np.arange(int(max(0, top.min())), yg, dtype=np.int32)[:, None]
    far_lit = (rows > top[None, :] + 1) & (rows % 9 == 0)
    band = heat[int(max(0, top.min())):yg]
    band[far_lit] = 0.4

    # Hills, a little faster, and the village on them.
    hill = sc["hill"]
    shift = pos * HILLS
    hcol = (cols + int(shift)) % hill.size
    htop = (yh - hill[hcol]).astype(np.int32)
    _layer(heat, htop, yg, 0.55)
    # The hills are moonlit: hatched, row on row, so the wood stands black against them.
    rows = np.arange(int(max(0, htop.min())), yg, dtype=np.int32)[:, None]
    lit = (rows > htop[None, :] + 1) & (rows % 5 == 0)
    band = heat[int(max(0, htop.min())):yg]
    band[lit] = np.maximum(band[lit], 0.5)
    loop = hill.size
    for i, h in enumerate(sc["houses"]):
        sx = (h["x"] - shift) % loop
        if sx > dc + h["w"]:
            continue
        a, b = int(sx - h["w"] / 2), int(sx + h["w"] / 2) + 1
        if b <= 0 or a >= dc:
            continue
        base = int(yh - hill[int(h["x"]) % loop]) + 1
        wall = int(h["h"] * 0.55)
        roof = int(h["h"] * 0.45 * h["roof"]) + 1
        aa, bb = max(0, a), min(dc, b)
        heat[max(0, base - wall):base, aa:bb] = 0.0
        heat[max(0, base - wall), aa:bb] = 0.35
        # The roof: a ridge rising from both eaves.
        for c in range(aa, bb):
            u = abs((c - (a + b) / 2) / max(1.0, (b - a) / 2))
            ry = int(base - wall - roof * (1.0 - u))
            heat[max(0, ry):max(0, base - wall), c] = 0.0
            heat[max(0, ry), c] = 0.5
        light = max(st["lit"].get(i, 0.0), 0.35 * h["dim"])
        if light > 0.0:
            ww = max(1, (b - a) // 5)
            wy = base - wall + max(1, wall // 3)
            wh = max(1, wall // 3)
            for wx in ((a + b) // 2 - ww * 2, (a + b) // 2 + ww):
                heat[wy:wy + wh, max(0, wx):min(dc, wx + ww)] = light

    # The wood, faster: firs in silhouette with moonlit tips.
    trees = sc["trees"]
    ttop = (yg - trees[(cols + int(pos * TREES)) % trees.size]).astype(np.int32)
    _layer(heat, ttop, yg, 0.5)

    # The ground: the embankment's edge, and the ballast streaming past in streaks.
    heat[yg, :] = 0.5
    speed = st["speed"] * POLE_GAP * dc                  # columns a second, the near layer
    blur = max(1.0, speed * BALLAST * EXPO_S * 4.0)
    sk = sc["streaks"]
    for r in range(4):
        y = yg + 2 + int((dr - yg) * (0.12 + 0.18 * r))
        if y >= dr:
            continue
        period = dc * (0.08 + 0.04 * r)
        phase = (cols + pos * BALLAST * (1.0 + 0.3 * r)) % period / period
        idx = ((cols + pos * BALLAST * (1.0 + 0.3 * r)) // period).astype(np.int64) % sk.shape[1]
        length = (0.15 + 0.5 * sk[r][idx]) * min(1.0, blur / period * 3.0 + 0.15)
        heat[y, phase < length] = 0.3 + 0.1 * r

    # The poles: dark, lit on the moon's side, blurred by the speed; wires between them.
    ptop = yg - sh * 0.62
    arm = ptop + sh * 0.05
    first = math.floor(pos / (POLE_GAP * dc)) - 1
    xs = [(k * POLE_GAP * dc - pos) + dc * 0.5 for k in range(first, first + int(1.0 / POLE_GAP) + 3)]
    w = max(1.0, sh * 0.011)
    for xc in xs:
        a, b = int(xc - w), int(xc + w) + 1
        if b <= 0 or a >= dc:
            continue
        aa, bb = max(0, a), min(dc, b)
        # A dark post: its moon side lit, the far side a fainter line; the top capped.
        heat[int(ptop):yg, aa:bb] = 0.0
        if 0 <= b - 1 < dc:
            heat[int(ptop):yg, b - 1] = 0.75
        if 0 <= a < dc:
            heat[int(ptop):yg, a] = 0.4
        heat[int(ptop), aa:bb] = 0.6
        aw = int(sh * 0.07)
        heat[int(arm):int(arm) + max(1, int(sh * 0.006)), max(0, int(xc) - aw):min(dc, int(xc) + aw + 1)] = 0.55
        for ox in (-aw * 0.8, aw * 0.8):
            ix = int(xc + ox)
            if 0 <= ix < dc:
                heat[max(0, int(arm) - 2):int(arm), max(0, ix - 1):min(dc, ix + 2)] = 0.85   # the insulators
    sag = sh * 0.06
    for xa, xb in zip(xs, xs[1:]):
        a, b = max(0, int(xa)), min(dc, int(xb))
        if a >= b:
            continue
        cx = np.arange(a, b)
        v = (cx - xa) / max(1.0, xb - xa)
        for drop_y, dip in ((-2.0, 1.0), (sh * 0.03, 1.25)):
            yw = (arm + drop_y + sag * dip * 4.0 * v * (1.0 - v)).astype(np.int32)
            heat[np.clip(yw, 0, dr - 1), cx] = 0.6

    # The train the other way: a dark body, its windows drawn out into streaks by the speed.
    if st["pass"] is not None:
        p = (t - st["pass"]) / PASS_S
        front = dc * (1.0 - p * (PASS_LEN + 1.2))
        a, b = int(max(0, front)), int(min(dc, front + PASS_LEN * dc))
        if a < b:
            top_y = int(yg - sh * 0.4)
            heat[top_y:dr, a:b] = 0.0
            heat[top_y, a:b] = 0.5
            u = (cols[a:b] - front) / dc
            car = (u * 3.0) % 1.0
            lit = (car > 0.04) & (car < 0.96)                   # the gaps between carriages
            r0, r1 = int(top_y + sh * 0.4 * 0.22), int(top_y + sh * 0.4 * 0.32)
            heat[r0:r1, a:b] = np.where(lit, 0.75, 0.0)[None, :]
            for f in (0.12, 0.42, 0.8):                          # the roof's edge, the belt, the skirt
                heat[int(top_y + sh * 0.4 * f), a:b] = np.where(lit, 0.4, 0.0)
            heat[top_y + 1:dr, a:b][:, ~lit] = 0.0

    # The rail joint's jolt: the view drops a little and settles; the frame does not move.
    k = int(round(st["jolt"] * JOLT * sh))
    if k > 0:
        heat[k:] = heat[:-k].copy()
        heat[:k] = 0.0
    flat[sc["outside_at"]] = 0.0
    flat[sc["lip_at"]] = 0.7
    _ = asp
    return heat


GPU_HEAD = 32
MAX_HOUSES = 24
GPU_FLOATS = GPU_HEAD + 6 * MAX_HOUSES + 17


def _houses_on_screen(st: dict, dr: int, dc: int) -> list:
    """The houses in view this frame: centre column, width, base row, wall, roof, light."""
    sc = st["scene"]
    hill = sc["hill"]
    loop = hill.size
    yh = int(dr * HILL_LINE)
    shift = st["pos"] * POLE_GAP * dc * HILLS
    out = []
    for i, h in enumerate(sc["houses"]):
        sx = (h["x"] - shift) % loop
        if sx > dc + h["w"]:
            continue
        if int(sx + h["w"] / 2) + 1 <= 0 or int(sx - h["w"] / 2) >= dc:
            continue
        base = int(yh - hill[int(h["x"]) % loop]) + 1
        light = max(st["lit"].get(i, 0.0), 0.35 * h["dim"])
        out.append((sx, h["w"], base, int(h["h"] * 0.55), int(h["h"] * 0.45 * h["roof"]) + 1, light))
    return out[:MAX_HOUSES]


def night_train_gpu(ctx: Ctx) -> np.ndarray | None:
    """Night Train for a GPU (the Android app): the journey advanced exactly as for the dots, then
    ``GPU_FLOATS`` float32. The shader draws the window, the sky, the moon, the three layers of
    country, the village, the ground, the poles and wires and the passing train at the screen's own
    detail, from ``_heat``'s rules; the skylines and the ballast come once per size in
    ``night_train_gpu_bytes``. ``tests/test_night_train_gpu.py`` holds the two to each other.

    Head: design width and height, the scene height, the dot aspect, columns travelled by the
    near layer, its speed in columns a second, the sky glow's weight, the jolt in rows, the passing
    train's progress (-1: none), the far, hill and ground rows, the window's margins and corner,
    the moon's x, y and radius, the three skyline loops' lengths, how many houses, the speck size.
    Then each house: centre, width, base, wall, roof, light. Then the 17 colours."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 24 or dc < 32:
        return None
    st = _state(ctx, dr, dc)
    _advance(ctx, st, dc)
    sc = st["scene"]
    sh = sc["sh"]
    mx, my = sc["window"]
    p = (float(ctx.t) - st["pass"]) / PASS_S if st["pass"] is not None else -1.0
    head = [dc, dr, sh, sc["aspect"], st["pos"] * POLE_GAP * dc, st["speed"] * POLE_GAP * dc,
            0.025 + 0.2 * st["glow"], st["jolt"] * JOLT * sh, p,
            int(dr * FAR_LINE), int(dr * HILL_LINE), int(dr * GROUND), mx, my, sh * 0.09,
            dc * 0.76, dr * 0.22, max(2.0, sh * 0.05),
            sc["far"].size, sc["hill"].size, sc["trees"].size, 0, speck_block(sh)]
    houses = _houses_on_screen(st, dr, dc)
    head[21] = len(houses)
    out = np.zeros(GPU_FLOATS, dtype=np.float64)
    out[:len(head)] = head
    for k, h in enumerate(houses):
        out[GPU_HEAD + 6 * k:GPU_HEAD + 6 * k + 6] = h
    out[GPU_HEAD + 6 * MAX_HOUSES:] = ctx.ramp(0.4 + 0.6 * np.arange(17, dtype=np.float32) / 16.0)
    return out.astype(np.float32)


def night_train_gpu_bytes(ctx: Ctx, town: bool) -> bytes:
    """After ``night_train_gpu``, when the size is new: the far, hill and tree skylines (a height a
    column, round their loops) and the ballast's 4 x 64 streak lengths, float32 in that order."""
    if not town:
        return b""
    st = ctx.state.get("train")
    if st is None or st.get("scene") is None:
        return b""
    sc = st["scene"]
    table = np.concatenate([sc["far"], sc["hill"], sc["trees"], sc["streaks"].reshape(-1)])
    return np.asarray(table, dtype="<f4").tobytes()


@mode("Night Train", group="lofi", after="Accelerando",
      blurb="a train window at night: a telegraph pole flashes past on every beat and the rail joint jolts the view, every melody note lights a window in the village on the hills, a drop sends a train past")
def night_train(ctx: Ctx):
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 24 or dc < 32:
        return empty(ctx.w, ctx.h)
    st = _state(ctx, dr, dc)
    _advance(ctx, st, dc)
    heat = _heat(ctx, st, dr, dc)
    sc = st["scene"]
    lit = sc["grain"] < heat * np.float32(1.7)
    shade = np.clip(heat, 0.0, 1.0)
    codes = pack_braille(lit)
    cidx = ctx.ramp(0.4 + 0.6 * np.round(cell_max(shade) * 16.0) * (1.0 / 16.0))
    return codes, cidx
