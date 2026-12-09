"""Night Train: the view from a train window at night, for music with a pulse.

A window with rounded corners, and through it the country going by. The moon stands still, far
off; mountains crawl, the hills with their village move a little faster, a wood of firs faster
again, and the telegraph poles flash past, one through the middle of the window on every beat,
blurred by the speed, the wires dipping and rising between them. Every beat the rail joint jolts
the view. Every melody note lights a window in the village, the house nearest its pitch, C on the
left to B on the right. The chord warms the horizon. The moon lights the land in a stipple that
rides with it, brighter on the slopes facing it, with snow on the high peaks; the gravel by the
line streams past. A drop sends a train past the other way: an engine, then carriages of lit
windows with people in some. In silence the train slows to a stop."""
from __future__ import annotations

import math

import numpy as np

from ..bluenoise import mask as _blue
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
PASS_S = 3.0      # 1.8 before 2026-12-07: too fast to see the carriages it now has
PASS_LEN = 3.0
#: Motion blur: the exposure, seconds.
EXPO_S = 0.03
#: Moonlight on the land, as a share of dots lit by a blue-noise stipple that moves with its layer
#: (2026-12-07: the hatching it replaced read as streaks of lines). Each layer is brightest at its
#: ridge and darkens down the slope over its FALL (scene heights); slopes facing the moon get more.
FAR_LIGHT, FAR_FALL = 0.11, 0.06
SNOW, SNOW_DEEP = 0.5, 0.022
HILL_LIGHT, HILL_FALL = 0.2, 0.07
GRAVEL = 0.07
GRAVEL_SMEAR = 3   # the longest a grain is drawn out by the speed, in specks: dashes, not lines
#: The passing train: its height (scene heights) and windows to a carriage (a screen wide each).
TRAIN_TALL = 0.4
CAR_WINDOWS = 9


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
        # Only the columns under this fir: past ``half`` its side is below zero and the
        # undergrowth wins. (Over the whole loop, per fir, this took ~100 ms at start.)
        at_cols = np.arange(int(math.floor(at - half)) - 1, int(math.ceil(at + half)) + 2) % loop
        d = np.abs(wx[at_cols] - at)
        d = np.minimum(d, loop - d)
        # A fir's side is stepped, branch over branch.
        side = 1.0 - d / max(half, 1.0)
        steps = np.floor(side * 5.0) / 5.0 + 0.06 * np.sin(d * 0.9)
        h[at_cols] = np.maximum(h[at_cols], tall * np.clip(np.maximum(side, steps * 0.92), 0.0, 1.0))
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
            # Seated on the lowest ground under its whole width: by the centre alone a house on a
            # slope floated on one side and sank on the other (user, 2026-12-09).
            span = np.arange(int(at - w / 2), int(at + w / 2) + 2) % loop_hill
            houses.append({"x": float(at), "w": float(w), "h": float(h), "dim": float(rng.random() < 0.3),
                           "roof": float(0.5 + 0.4 * rng.random()), "low": float(hill[span].min())})
            at += w * (1.4 + 1.5 * rng.random())
        else:
            at += dc * (0.05 + 0.2 * rng.random())
    return {
        "sh": sh, "aspect": aspect, "inside": inside, "outside_at": np.flatnonzero(~inside),
        "lip_at": np.flatnonzero(lip), "window": (mx, my), "stars_at": np.flatnonzero(stars),
        "moon": moon, "moon_box": (int(max(0, mym - 4 * mr / aspect)), int(min(dr, mym + 4 * mr / aspect)),
                                   int(max(0, mxm - 4 * mr)), int(min(dc, mxm + 4 * mr))),
        "glow": glow, "far": far, "hill": hill, "trees": trees, "houses": houses,
        "grain": rng.random((dr, dc)).astype(np.float32),
        "blue": _blue(64).astype(np.float32), "speck": s, "snow_at": float(np.percentile(far, 70)),
        "heads": rng.random(64).astype(np.float32),
    }


def _stipple(sc: dict, rows: np.ndarray, wcols: np.ndarray) -> np.ndarray:
    """The blue-noise rank at dot rows ``rows`` (column vector) and world columns ``wcols``, in
    speck blocks, so the stipple is anchored to the land it lies on and moves with it."""
    blue, s = sc["blue"], sc["speck"]
    n = blue.shape[0]
    return blue[(rows // s) % n, (wcols.astype(np.int64) // s) % n]


def _lit_world(sc: dict, line_row: int, heights: np.ndarray, floor: int, light: float, fall: float,
               snow: bool) -> tuple[int, np.ndarray]:
    """A layer's moonlight round its whole loop, made once a size: (first row, codes), codes rows
    from that row down to ``floor`` by world column, 1 a moonlit dot, 2 snow. The stipple is
    brightest at the ridge and thins down the slope over ``fall``; slopes facing the moon (up and
    to the right) get more. Snow is a thick stipple just under the ridge, where it stands tall. A
    frame takes its columns (``_wear``): the light moves with the land, and costs a gather."""
    loop = heights.size
    top = (line_row - heights).astype(np.int64)
    r0 = int(max(0, top.min()))
    rows = np.arange(r0, max(r0, floor), dtype=np.int64)[:, None]
    w = np.arange(loop, dtype=np.int64)
    depth = (rows - top[None, :]).astype(np.float32)
    face = np.clip(0.45 + 0.35 * (np.roll(top, -3) - np.roll(top, 3)), 0.1, 1.0).astype(np.float32)
    rank = _stipple(sc, rows, w[None, :])
    density = light * face[None, :] * np.exp(-depth / max(1.0, fall * sc["sh"]))
    codes = ((depth > 1.0) & (rank < density)).astype(np.uint8)
    if snow:
        deep = max(2, int(sc["sh"] * SNOW_DEEP))
        reach = deep * (0.6 + 0.4 * _stipple(sc, np.int64(7), w))
        cap = (heights > sc["snow_at"])[None, :] & (depth > 0) & (depth < reach[None, :]) & (rank < SNOW)
        codes[cap] = 2
    return r0, codes


def _wear(heat: np.ndarray, lit: tuple[int, np.ndarray], wcols: np.ndarray, level: float) -> None:
    """Lay a layer's moonlight (``_lit_world``) on the frame at world columns ``wcols``."""
    r0, codes = lit
    if not codes.size:
        return
    got = codes[:, wcols % codes.shape[1]]
    band = heat[r0:r0 + got.shape[0]]
    on = got == 1
    band[on] = np.maximum(band[on], level)
    band[got == 2] = 0.65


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
        sc = st["scene"] = _scenery(dr, dc, float(ctx.dot_aspect))
        yf, yh, yg = int(dr * FAR_LINE), int(dr * HILL_LINE), int(dr * GROUND)
        sc["far_lit"] = _lit_world(sc, yf, sc["far"], yg, FAR_LIGHT, FAR_FALL, True)
        sc["hill_lit"] = _lit_world(sc, yh, sc["hill"], yg, HILL_LIGHT, HILL_FALL, False)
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
    _wear(heat, sc["far_lit"], cols + int(pos * FAR), 0.6)       # moonlit faces, snow on the tall ones

    # Hills, a little faster, and the village on them.
    hill = sc["hill"]
    shift = pos * HILLS
    hcol = (cols + int(shift)) % hill.size
    htop = (yh - hill[hcol]).astype(np.int32)
    _layer(heat, htop, yg, 0.55)
    # The hills are moonlit, so the wood stands black against them.
    _wear(heat, sc["hill_lit"], cols + int(shift), 0.62)
    loop = hill.size
    for i, h in enumerate(sc["houses"]):
        sx = (h["x"] - shift) % loop
        if sx > dc + h["w"]:
            continue
        a, b = int(sx - h["w"] / 2), int(sx + h["w"] / 2) + 1
        if b <= 0 or a >= dc:
            continue
        base = int(yh - h["low"]) + 1
        wall = int(h["h"] * 0.55)
        roof = int(h["h"] * 0.45 * h["roof"]) + 1
        aa, bb = max(0, a), min(dc, b)
        heat[max(0, base - wall):base, aa:bb] = 0.0
        heat[max(0, base - wall), aa:bb] = 0.35
        # The walls drawn as well as filled: black on the night sky, a house was a roof and two
        # windows hanging in the air.
        for c in (a, b - 1):
            if 0 <= c < dc:
                heat[max(0, base - wall):base, c] = 0.35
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
    if yg + 2 < dr:
        rows = np.arange(yg + 2, dr, dtype=np.int64)[:, None]
        near = (rows - yg).astype(np.float32) / max(1, dr - yg)      # 0 at the edge, 1 at the sill
        rate = BALLAST * (0.7 + 0.8 * near)
        smear = np.clip(speed * rate * EXPO_S * 4.0, 1.0, GRAVEL_SMEAR * sc["speck"])
        wx = (cols[None, :] + pos * rate) / smear
        grain = _stipple(sc, rows, np.floor(wx) * sc["speck"]) < GRAVEL * (1.2 - 0.6 * near)
        heat[yg + 2:dr][grain] = 0.5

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

    # The train the other way, a carriage a screen wide.
    if st["pass"] is not None:
        _passing(heat, sc, (t - st["pass"]) / PASS_S, yg, dr, dc)

    # The rail joint's jolt: the view drops a little and settles; the frame does not move.
    k = int(round(st["jolt"] * JOLT * sh))
    if k > 0:
        heat[k:] = heat[:-k].copy()
        heat[:k] = 0.0
    flat[sc["outside_at"]] = 0.0
    flat[sc["lip_at"]] = 0.7
    _ = asp
    return heat


def _passing(heat: np.ndarray, sc: dict, p: float, yg: int, dr: int, dc: int) -> None:
    """The train going by the other way, ``p`` 0..1 through its pass, painted over the view where
    it stands (``_carriage``)."""
    sh = sc["sh"]
    front = dc * (1.0 - p * (PASS_LEN + 1.2))
    a, b = int(max(0, front)), int(min(dc, front + PASS_LEN * dc))
    if a >= b:
        return
    top_y = int(yg - sh * TRAIN_TALL)
    y0 = max(0, int(top_y - sh * 0.035))
    Y = np.arange(y0, dr, dtype=np.float32)[:, None]
    X = np.arange(a, b, dtype=np.float32)[None, :]
    val, cover = _carriage(X, Y, front, top_y, sh * TRAIN_TALL, dc, sc["heads"])
    region = heat[y0:dr, a:b]
    region[cover] = val[cover]


def _carriage(X: np.ndarray, Y: np.ndarray, front: float, top_y: float, H: float, dc: int,
              heads: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """What the passing train shows at dots (X, Y): (heat, covered). An engine with a sloped nose,
    a lit cab and a headlamp, louvred grilles and a lit plate on its side, a pantograph; then
    carriages a screen wide with a rounded roof and two boxes on it, a row of lit windows between
    pillars with heads in some, a door near each end, a belt and a skirt, bogies on two wheels a
    side, bellows between the carriages, a red lamp on the tail. Rule after rule, the later on
    top, as the shader (NIGHT_TRAIN_FS ``carriage``) runs them."""
    ua = (X - front) / dc
    car = np.floor(ua)
    u = ua - car                                             # 0 at a carriage's nose, 1 at its tail
    v = (Y - top_y) / H                                      # 0 at the roof, 1 at the rail
    px, py = 1.0 / dc, 1.0 / H                               # a dot, in carriage lengths / heights
    engine, coach = car == 0, car > 0
    end = np.minimum(u, 1.0 - u)
    gap = end < 0.006
    roof = 0.05 * np.clip(1.0 - end / 0.025, 0.0, 1.0) ** 2
    roof = np.where(engine, np.maximum(roof, np.clip(1.0 - u / 0.11, 0.0, 1.0) * 0.4), roof)
    body = (v >= roof) & (v <= 1.0) & ~gap
    cover = body.copy()
    val = np.zeros(np.broadcast(X, Y).shape, np.float32)

    def put(where, value):
        np.copyto(val, np.float32(value), where=where)

    put(body & (v < roof + py * 1.2), 0.6)                   # the roof line
    for c0, c1 in ((0.22, 0.32), (0.68, 0.78)):              # boxes on a carriage's roof
        kit = coach & (u > c0) & (u < c1) & (v < 0.0) & (v > -0.07)
        cover |= kit
        put(kit & ((v < -0.07 + py * 1.2) | (np.abs(u - c0) < px * 1.5) | (np.abs(u - c1) < px * 1.5)), 0.6)
    zig = np.abs(np.abs((u - 0.4) * 6.0) - (v + 0.075) / 0.075 * 0.6) < px * 8.0
    pan = engine & (u > 0.3) & (u < 0.5) & (v < 0.0) & (v > -0.075) & zig
    cover |= pan
    put(pan, 0.6)                                            # the pantograph

    # The window row: lit glass between pillars, a head in some.
    slot = u * CAR_WINDOWS
    w_at = np.floor(slot)
    w_in = slot - w_at
    glass = coach & (v > 0.2) & (v < 0.36) & (w_in > 0.12) & (w_in < 0.88) & (u > 0.12) & (u < 0.88)
    put(glass, 0.78)
    hv = heads[((car * CAR_WINDOWS + w_at) % heads.size).astype(np.int64)]
    hx = (w_in - (0.35 + 0.3 * hv)) * (dc / CAR_WINDOWS) / max(1.0, H * 0.06)
    hy = (v - 0.315) / 0.06
    put(glass & (hv > 0.45) & ((hx * hx + hy * hy * 0.8 < 1.0) | ((v > 0.33) & (np.abs(hx) < 1.8))), 0.0)
    # The engine's cab glass and its pillar, its cab door, grilles and plate.
    cab = engine & (v > roof + 0.05) & (v < 0.36) & (u > 0.04) & (u < 0.2) & (v > 0.4 - u * 2.6)
    put(cab, 0.82)
    put(cab & (np.abs(u - 0.15) < px * 1.5), 0.0)
    put(engine & (v > 0.16) & (v < 0.8) & ((np.abs(u - 0.21) < px * 1.2) | (np.abs(u - 0.25) < px * 1.2)), 0.5)
    for g0 in (0.3, 0.52, 0.74):
        grille = engine & (u > g0) & (u < g0 + 0.16) & (v > 0.18) & (v < 0.38)
        rim = ((np.abs(u - g0) < px * 1.2) | (np.abs(u - g0 - 0.16) < px * 1.2) | (np.abs(v - 0.18) < py * 0.7)
               | (np.abs(v - 0.38) < py * 0.7))
        put(grille & (rim | (np.floor((u - g0) / (px * 4.0)) % 2 == 0)), 0.5)
    put(engine & (u > 0.47) & (u < 0.51) & (v > 0.25) & (v < 0.31), 0.85)
    # A door near each end of a carriage: its edges and lintel, a small window.
    for d0 in (0.06, 0.88):
        d1 = d0 + 0.05
        door = coach & (u > d0) & (u < d1) & (v > 0.18) & (v < 0.8)
        put(door & ((np.abs(u - d0) < px * 1.2) | (np.abs(u - d1) < px * 1.2) | (v < 0.18 + py * 1.2)), 0.45)
        put(door & (v > 0.24) & (v < 0.36) & (u > d0 + 0.012) & (u < d1 - 0.012), 0.7)
    # The belt, two lines, and the skirt.
    for f, k in ((0.44, 0.6), (0.47, 0.45), (0.8, 0.6)):
        put(body & (np.abs(v - f) < py * 0.6), k)
    # Bogies near each end: a frame and two wheels.
    for bc in (0.12, 0.88):
        for wo in (-0.03, 0.03):
            dx = (u - bc - wo) * dc / H / 0.06
            dy = (v - 0.9) / 0.06
            r = np.sqrt(dx * dx + dy * dy)
            put(body & ((np.abs(r - 1.0) < 0.3) | (r < 0.25)), 0.5)
        put(body & (np.abs(u - bc) < 0.055) & (np.abs(v - 0.83) < py * 0.7), 0.5)
    put(engine & (u < 0.03) & (v > 0.58) & (v < 0.68), 1.0)                                # headlamp
    put((car == int(PASS_LEN) - 1) & (u > 0.975) & (v > 0.58) & (v < 0.66) & body, 0.95)  # tail lamp
    # Bellows between carriages: folds, faint; above and below them the view shows through.
    bellows = gap & coach & (v > 0.15) & (v < 0.85)
    cover |= bellows
    put(bellows, 0.0)
    put(bellows & (np.floor(Y / 2.0) % 2 == 0), 0.3)
    return val, cover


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
        base = int(yh - h["low"]) + 1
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
    the moon's x, y and radius, the three skyline loops' lengths, how many houses, the speck size,
    the height over which a mountain wears snow.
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
            sc["far"].size, sc["hill"].size, sc["trees"].size, 0, speck_block(sh), sc["snow_at"]]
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
    column, round their loops), the 64 x 64 blue-noise stipple (row by row) and the 64 passengers
    (``_carriage``'s heads), float32 in that order."""
    if not town:
        return b""
    st = ctx.state.get("train")
    if st is None or st.get("scene") is None:
        return b""
    sc = st["scene"]
    table = np.concatenate([sc["far"], sc["hill"], sc["trees"], sc["blue"].reshape(-1), sc["heads"]])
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
