"""Night Train: the view from a train window at night, for music with a pulse.

The near things go past fastest: a telegraph pole passes the middle of the window on every beat,
its wires dipping and rising between them. Behind, a line of trees; far off, hills with a village
on them, and every melody note lights a window there, the nearest house to its pitch, C on the
left to B on the right. The chord warms the horizon. A drop sends a train past the other way on
the next track, a streak of lit windows. In silence the train slows to a stop."""
from __future__ import annotations

import math

import numpy as np

from ..render import cell_max, pack_braille
from . import Ctx, empty, mode, scene_height, speck_block, speck_grid
from .conductor import conduct
from .lanterns import _hear

#: The ground line, the hills' foot and how far apart the poles are (shares of the screen).
GROUND = 0.8
HILLS = 0.55
POLE_GAP = 0.6
#: How fast each layer passes, as a share of the poles' speed.
TREES = 0.35
FAR = 0.06
#: With no beat, the poles pass at this many a second; silence brings the train to a stop over STOP_S.
POLES_S = 1.6
STOP_S = 2.5
START_S = 1.2
#: A lit window fades over WINDOW_S seconds.
WINDOW_S = 5.0
SPAWN_GAP_S = 0.3
#: The passing train: how long it takes to go by (seconds) and how many screens long it is.
PASS_S = 1.8
PASS_LEN = 3.5


def _ridge(u: np.ndarray, seed: float, scale: float) -> np.ndarray:
    """A rolling line along ``u`` (screen widths): a sum of sines, the same for the same ``u``."""
    return (0.5 * np.sin(u * 2.1 * scale + seed) + 0.3 * np.sin(u * 5.3 * scale + seed * 2.0)
            + 0.15 * np.sin(u * 13.0 * scale + seed * 3.0) + 0.05 * np.sin(u * 31.0 * scale + seed))


def _outline(yy: np.ndarray, top: np.ndarray) -> np.ndarray:
    """A skyline's edge, whole: each column lit from its own height up to the lower of its
    neighbours', so a steep slope is a line, not a column of dots."""
    lo = np.minimum(top, np.minimum(np.roll(top, 1), np.roll(top, -1)))
    return (yy >= lo[None, :]) & (yy <= top[None, :])


def _scenery(dr: int, dc: int, aspect: float) -> dict:
    rng = np.random.default_rng(53)
    sh = scene_height(dr, dc, aspect)
    s = speck_block(sh)
    br, bc, blocks = speck_grid(dr, dc, s)
    yg = int(dr * GROUND)
    stars = blocks(rng.random((br, bc)) < 0.0022)
    stars[int(dr * HILLS) - int(sh * 0.15):] = False
    # Houses on the far hills: a world position (screen widths, along a loop 4 widths long), a
    # width, a height; one window each.
    n = 22
    hx = np.sort(rng.random(n) * 4.0)
    # The treeline, along a loop LOOP widths long: pointed firs of random heights, close together,
    # over a low rolling undergrowth. A frame reads it at its own offset.
    loop = 4 * dc
    wx = np.arange(loop, dtype=np.float32)
    trees = sh * (0.05 + 0.02 * _ridge(wx / dc, 4.1, 3.0))
    at = 0.0
    while at < loop:
        tall = sh * (0.06 + 0.07 * rng.random())
        half = tall * (0.3 + 0.12 * rng.random()) / max(aspect, 1e-6)
        cx = at
        d = np.abs(wx - cx)
        d = np.minimum(d, loop - d)
        trees = np.maximum(trees, tall * (1.0 - d / max(half, 1.0)))
        at += half * (0.45 + 0.6 * rng.random())
    return {
        "sh": sh, "aspect": aspect, "yg": yg, "stars_at": np.flatnonzero(stars), "trees": trees.astype(np.float32),
        "houses": [(float(x), 0.012 + 0.01 * rng.random(), 0.018 + 0.012 * rng.random()) for x in hx],
        "grain": rng.random((dr, dc)).astype(np.float32),
        "glow": np.exp(-np.maximum(dr * HILLS - np.arange(dr, dtype=np.float32), 0.0) / (sh * 0.05))[:, None].astype(np.float32),
    }


def _state(ctx: Ctx, dr: int, dc: int) -> dict:
    st = ctx.state.get("train")
    if st is None:
        st = ctx.state["train"] = {
            "chroma": np.zeros(12, np.float32), "bed": np.zeros(12, np.float32), "loud": 0.0, "glow": 0.0,
            "pos": 0.0, "speed": 0.0 if ctx.silent else 1.0, "lit": {}, "last": -1, "since": 9.0,
            "seen_drops": ctx.drops, "pass": None, "size": None, "scene": None,
        }
    if st["size"] != (dr, dc):
        st["size"] = (dr, dc)
        st["scene"] = _scenery(dr, dc, float(ctx.dot_aspect))
    return st


def _advance(ctx: Ctx, st: dict) -> None:
    """One frame of the music into the journey: the poles on the beat, a window for a note, a
    train on the drop."""
    dt = min(max(ctx.dt, 0.0), 0.1)
    t = float(ctx.t)
    note, strength, chord = _hear(ctx, st)
    st["glow"] += (chord * (0.4 + 0.6 * st["loud"]) - st["glow"]) * (1.0 - math.exp(-dt / 0.8))
    m = conduct(ctx, st)

    # Speed in poles a second: one a beat with a tempo; eased to a stop in silence.
    if ctx.silent:
        want = 0.0
    elif ctx.tempo_bpm > 0.0:
        want = 1.0 / max(m.beat_s, 0.2)
    else:
        want = POLES_S * (0.6 + 0.8 * st["loud"])
    tau = STOP_S if want < st["speed"] else START_S
    st["speed"] += (want - st["speed"]) * (1.0 - math.exp(-dt / tau))
    st["pos"] += st["speed"] * dt
    # With a beat, lean the poles onto it: a pole at the middle of the window on the beat.
    if ctx.tempo_bpm > 0.0 and not ctx.silent:
        err = ((st["pos"] - m.phase) + 0.5) % 1.0 - 0.5
        st["pos"] -= err * min(1.0, dt / 0.25)

    # A window for a melody note: the house nearest its pitch on the screen.
    st["since"] += dt
    if note >= 0 and note != st["last"] and st["since"] >= SPAWN_GAP_S:
        st["since"] = 0.0
        want_x = 0.06 + 0.88 * (note + 0.5) / 12.0
        shift = st["pos"] * POLE_GAP * FAR
        best, best_d = None, 9.0
        for i, (hx, _, _) in enumerate(st["scene"]["houses"]):
            sx = (hx - shift) % 4.0
            if sx < 1.0 and abs(sx - want_x) < best_d:
                best, best_d = i, abs(sx - want_x)
        if best is not None:
            st["lit"][best] = max(st["lit"].get(best, 0.0), 0.6 + 0.4 * min(1.0, st["loud"] + strength))
    st["last"] = note
    k = math.exp(-dt / WINDOW_S)
    st["lit"] = {i: v * k for i, v in st["lit"].items() if v * k > 0.05}

    drop = (m.drop or ctx.drops != st["seen_drops"]) and not ctx.silent
    st["seen_drops"] = ctx.drops
    if drop:
        st["pass"] = t
    if st["pass"] is not None and t - st["pass"] > PASS_S:
        st["pass"] = None


def _heat(ctx: Ctx, st: dict, dr: int, dc: int) -> np.ndarray:
    sc = st["scene"]
    sh, asp, yg = sc["sh"], sc["aspect"], sc["yg"]
    t = float(ctx.t)
    heat = np.zeros((dr, dc), dtype=np.float32)
    flat = heat.reshape(-1)
    u = np.arange(dc, dtype=np.float32) / dc
    pos = st["pos"] * POLE_GAP                  # screen widths travelled by the near layer
    yy = np.arange(dr, dtype=np.int32)[:, None]

    # Sky: the stars and the horizon's glow (the chord).
    flat[sc["stars_at"]] = 0.45
    yh = int(dr * HILLS)
    heat[:yh] = np.maximum(heat[:yh], sc["glow"][:yh] * np.float32(0.02 + 0.14 * st["glow"]))

    # Far hills, slow, drawn by their lit edge; the village on them.
    far = yh - sh * (0.1 + 0.06 * _ridge(u + pos * FAR, 1.3, 1.0))
    far_i = far.astype(np.int32)
    hills = yy >= far_i[None, :]
    heat[hills] = 0.0
    heat[_outline(yy, far_i) & (yy < yg)] = 0.65
    shift = pos * FAR
    for i, (hx, hw, hh) in enumerate(sc["houses"]):
        sx = (hx - shift) % 4.0
        if sx > 1.05:
            continue
        x0 = int((sx - hw / 2) * dc)
        x1 = int((sx + hw / 2) * dc) + 1
        if x1 <= 0 or x0 >= dc:
            continue
        cx = min(max(int(sx * dc), 0), dc - 1)
        base = int(far_i[cx]) + 1
        top = base - int(hh * sh * 3.0)
        a, b = max(0, x0), min(dc, x1)
        heat[max(0, top):base, a:b] = 0.0
        heat[max(0, top), a:b] = 0.4                                     # the roof's line
        lit = st["lit"].get(i, 0.0)
        if lit > 0.0:
            wy = max(0, (top + base) // 2 - 1)
            wx = (a + b) // 2
            w = max(1, (b - a) // 4)
            heat[wy:wy + max(2, int(sh * 0.012)), max(0, wx - w):wx + w] = lit

    # Trees, faster, a bumpy dark line with a lit top.
    loop = sc["trees"].size
    off = int(pos * TREES * dc) % loop
    tree_i = (yg - sc["trees"][(np.arange(dc) + off) % loop]).astype(np.int32)
    wood = (yy >= tree_i[None, :]) & (yy < yg)
    heat[wood] = 0.0
    heat[wood & (yy % 4 == 0)] = 0.6                                       # the wood, hatched
    heat[_outline(yy, tree_i) & (yy < yg)] = 0.7

    # The ground: a line, and the ballast streaming past below it.
    heat[yg, :] = 0.5
    stream = ((u + pos * 1.6) * 60.0) % 1.0 < 0.35
    rows = slice(yg + max(2, int((dr - yg) * 0.4)), yg + max(3, int((dr - yg) * 0.4)) + 1)
    heat[rows] = np.where(stream, 0.4, 0.0)[None, :]

    # The poles: one every POLE_GAP widths, the near layer; wires between them dip and rise.
    top = yg - sh * 0.62
    arm = top + sh * 0.04
    first = math.floor(pos / POLE_GAP) - 1
    poles = []
    for k in range(first, first + int(1.0 / POLE_GAP) + 3):
        x = (k * POLE_GAP - pos + 0.5) * dc
        poles.append(x)
        xi = int(round(x))
        w = max(1, int(sh * 0.012))
        if -w <= xi < dc + w:
            a, b = max(0, xi - w), min(dc, xi + w + 1)
            heat[int(top):yg, a:b] = 0.0
            heat[int(top):yg, a] = 0.55
            heat[int(top):yg, b - 1] = 0.55
            aw = int(sh * 0.06)
            heat[int(arm):int(arm) + 2, max(0, xi - aw):min(dc, xi + aw + 1)] = 0.6
    sag = sh * 0.05
    for x0, x1 in zip(poles, poles[1:]):
        a, b = max(0, int(x0)), min(dc, int(x1))
        if a >= b:
            continue
        xs = np.arange(a, b, dtype=np.float32)
        v = (xs - x0) / max(1.0, x1 - x0)
        for off in (-0.05, 0.05):
            y = arm + sag * 4.0 * v * (1.0 - v) + off * sh * 0.1
            heat[np.clip(y.astype(np.int32), 0, dr - 1), xs.astype(np.int32)] = 0.5

    # The train going the other way, on a drop: dark carriages with a streak of lit windows.
    if st["pass"] is not None:
        p = (t - st["pass"]) / PASS_S
        y0, y1 = int(yg - sh * 0.32), yg
        heat[y0:y1] = 0.0
        heat[y0] = 0.5
        front = 1.0 - p * (PASS_LEN + 1.0)                                # screens, the train's nose
        car = ((u - front) * 4.0) % 1.0
        pane = ((u - front) * 4.0 * 6.0) % 1.0
        body = (u >= front) & (u <= front + PASS_LEN)
        on = body & (car > 0.1) & (car < 0.9) & (pane > 0.3) & (pane < 0.7)
        wy0, wy1 = int(y0 + (y1 - y0) * 0.3), int(y0 + (y1 - y0) * 0.42)
        heat[wy0:wy1, on] = 0.7
        heat[y0 + 1, body] = 0.45                                         # the roof
        gaps = body & ((car < 0.03) | (car > 0.97))
        heat[y0:y1, gaps] = 0.0
    _ = asp
    return heat


@mode("Night Train", group="lofi", after="Koi Pond",
      blurb="a train window at night: a telegraph pole passes on every beat, every melody note lights a window in a far village, a drop sends a train past")
def night_train(ctx: Ctx):
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 20 or dc < 24:
        return empty(ctx.w, ctx.h)
    st = _state(ctx, dr, dc)
    _advance(ctx, st)
    heat = _heat(ctx, st, dr, dc)
    sc = st["scene"]
    lit = sc["grain"] < heat * np.float32(1.7)
    shade = np.clip(heat, 0.0, 1.0)
    codes = pack_braille(lit)
    cidx = ctx.ramp(0.4 + 0.6 * np.round(cell_max(shade) * 16.0) * (1.0 / 16.0))
    return codes, cidx
