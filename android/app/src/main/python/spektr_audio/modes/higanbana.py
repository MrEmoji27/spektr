"""Spider Lily: red spider lilies on a riverbank at night, for music with no words.

Higanbana: six thin petals curled back, a crown of long stamens arching out and up, on a bare
stem. A big moon over a slow river; its light lies on the water in broken slices, the current
carries a fallen flower past now and then. Along the far bank a line of tiny lilies; on the near
bank a field of them, and twelve buds, one for each note: every melody note unfurls its bud, C on
the left to B on the right, and the flower stays open a while before it folds again. A few big
blooms stand in front. Every beat sends a sway rolling through the field from left to right and
the stamens pulse; a drop throws a gust that bends them all and lifts petals into the sky. The
chord warms the moon and the far bank. In silence the field stands still and only the river
moves."""
from __future__ import annotations

import math

import numpy as np

from ..render import cell_max, pack_braille
from . import Ctx, empty, mode, scene_height, speck_block, speck_grid
from .conductor import conduct
from .lanterns import _hear

TAU = 2.0 * math.pi
#: The far bank (where the river starts) and the near bank, as shares of the height.
FAR_BANK = 0.43
NEAR_BANK = 0.6
#: A bud unfurls over UNFURL_S, stays open LIFE_S, folds over FOLD_S.
UNFURL_S = 1.3
LIFE_S = 24.0
FOLD_S = 2.5
SPAWN_GAP_S = 0.15
#: A beat's sway: how far it leans the flowers (scene heights), how fast it rolls (widths a
#: second), how long one lean lasts (seconds).
SWAY = 0.022
ROLL = 1.4
LEAN_S = 0.22
#: The drop's gust: lean, how long it takes to die down; petals it lifts.
GUST = 0.06
GUST_S = 1.6
PETALS = 70
PETAL_S = 4.5
#: A flower floats down the river every this many seconds or so, at this many widths a second.
FLOAT_EVERY_S = 9.0
CURRENT = 0.025


def _shape(rng: np.random.Generator, scale: float) -> dict:
    """One flower's own make: where its petals and stamens point and how they bend."""
    # Petals all round, short, curled tight: the flower's red heart is a ball of curls.
    petals = (np.arange(14) + rng.random(14) * 0.6) / 14.0 * TAU
    # Stamens thrown out to both sides and up, a few down: each sweeps out, its tip curling up.
    side = np.where(np.arange(16) % 2 == 0, 0.0, math.pi)
    stamens = side + np.where(side == 0.0, -1.0, 1.0) * (-0.35 + rng.random(16) * 1.5)
    return {"scale": scale, "petals": petals.astype(np.float32),
            "plen": (0.3 + 0.1 * rng.random(14)).astype(np.float32),
            "curl": (1.8 + 0.8 * rng.random(14)).astype(np.float32),
            "stamens": stamens.astype(np.float32),
            "slen": (0.8 + 0.3 * rng.random(16)).astype(np.float32),
            "bend": (0.35 + 0.25 * rng.random(16)).astype(np.float32)}


def _scenery(dr: int, dc: int, aspect: float) -> dict:
    rng = np.random.default_rng(1009)
    sh = scene_height(dr, dc, aspect)
    y = np.arange(dr, dtype=np.float32)[:, None]
    x = np.arange(dc, dtype=np.float32)[None, :]
    yf, yn = int(dr * FAR_BANK), int(dr * NEAR_BANK)

    # Sky: stars a block each, the moon with its seas, its glow.
    s = speck_block(sh)
    br, bc, blocks = speck_grid(dr, dc, s)
    stars = blocks(rng.random((br, bc)) < 0.0018) & (y < yf - sh * 0.1)
    mx, my, mr = dc * 0.72, dr * 0.17, max(3.0, sh * 0.075)
    box = (int(max(0, my - mr * 3 / aspect)), int(min(dr, my + mr * 3 / aspect + 1)),
           int(max(0, mx - mr * 3)), int(min(dc, mx + mr * 3 + 1)))
    gx = x[:, box[2]:box[3]] - mx
    gy = (y[box[0]:box[1]] - my) * aspect
    d = np.sqrt(gx * gx + gy * gy)
    disc = np.clip(mr + 0.5 - d, 0.0, 1.0) * 0.95
    for sx, sy, sr in ((-0.3, -0.25, 0.32), (0.28, 0.2, 0.25), (-0.1, 0.4, 0.18)):
        sea = np.sqrt((gx - sx * mr) ** 2 + (gy - sy * mr) ** 2) < sr * mr
        disc = np.where(sea & (d < mr - 1.0), 0.62, disc)
    halo = np.exp(-np.maximum(d - mr, 0.0) / (mr * 0.32)) * (d > mr)

    # The far bank: low hills, their line lit; tiny lilies along it.
    u = np.arange(dc, dtype=np.float32) / dc
    hills = yf - sh * (0.035 + 0.025 * np.sin(u * 5.1 + 1.0) + 0.015 * np.sin(u * 13.0 + 2.0))
    far_x = np.sort(rng.random(int(dc / max(2.0, sh * 0.02)))) * dc
    # The near field: small lilies, smaller further back.
    n_small = int(dc / max(1.0, sh * 0.03))
    small = []
    for _ in range(n_small):
        depth = rng.random()
        small.append({"x": float(rng.random() * dc), "y": float(yn + 2 + (dr - yn) * (0.03 + 0.17 * depth)),
                      "shape": _shape(rng, 0.13 + 0.17 * depth)})
    small.sort(key=lambda f: f["y"])
    # Twelve note flowers across the bank, staggered in two rows; the big ones in front.
    slots = []
    for k in range(12):
        slots.append({"x": float(dc * (0.1 + 0.8 * (k + 0.5) / 12.0 + (rng.random() - 0.5) * 0.025)),
                      "y": float(dr * (0.7 if k % 2 == 0 else 0.76) + (rng.random() - 0.5) * sh * 0.02),
                      "shape": _shape(rng, 0.62 + 0.12 * rng.random()), "p": 0.0, "age": 0.0, "open": False,
                      "flash": 0.0})
    heroes = [{"x": float(dc * hx), "y": float(dr * hy), "shape": _shape(rng, hs)}
              for hx, hy, hs in ((0.06, 0.62, 1.35), (0.94, 0.66, 1.2), (0.27, 0.82, 1.0))]
    glow = np.exp(-np.maximum(yf - y, 0.0) / (sh * 0.045)).astype(np.float32)
    return {
        "sh": sh, "aspect": aspect, "yf": yf, "yn": yn, "stars_at": np.flatnonzero(stars),
        "moon": (mx, my, mr), "moon_box": box, "moon_disc": disc.astype(np.float32),
        "moon_halo": halo.astype(np.float32), "hills": hills.astype(np.float32), "far_x": far_x,
        "small": small, "slots": slots, "heroes": heroes, "glow": glow,
        "grain": rng.random((dr, dc)).astype(np.float32),
    }


def _state(ctx: Ctx, dr: int, dc: int) -> dict:
    st = ctx.state.get("higanbana")
    if st is None:
        st = ctx.state["higanbana"] = {
            "chroma": np.zeros(12, np.float32), "bed": np.zeros(12, np.float32), "loud": 0.0, "glow": 0.0,
            "last": -1, "since": 9.0, "waves": [], "gust": 0.0, "petals": [], "floats": [],
            "next_float": 3.0, "pulse": 0.0, "breeze": 0.0, "seen_drops": ctx.drops,
            "rng": np.random.default_rng(31), "size": None, "scene": None, "slots": None,
        }
    if st["size"] != (dr, dc):
        st["size"] = (dr, dc)
        st["scene"] = sc = _scenery(dr, dc, float(ctx.dot_aspect))
        # The note flowers keep how open they are across a resize.
        if st["slots"] is not None:
            for new, old in zip(sc["slots"], st["slots"]):
                for key in ("p", "age", "open", "flash"):
                    new[key] = old[key]
        st["slots"] = sc["slots"]
        st["petals"], st["floats"] = [], []
    return st


def _advance(ctx: Ctx, st: dict, dr: int, dc: int) -> None:
    """One frame of the music into the riverbank."""
    sc = st["scene"]
    dt = min(max(ctx.dt, 0.0), 0.1)
    t = float(ctx.t)
    note, strength, chord = _hear(ctx, st)
    st["glow"] += (chord * (0.4 + 0.6 * st["loud"]) - st["glow"]) * (1.0 - math.exp(-dt / 0.9))
    m = conduct(ctx, st)
    rng = st["rng"]
    sh = sc["sh"]

    # A note unfurls its flower, or, already open, makes its stamens flash and keeps it open.
    st["since"] += dt
    if note >= 0 and note != st["last"] and st["since"] >= SPAWN_GAP_S:
        st["since"] = 0.0
        f = st["slots"][note]
        if f["open"] and f["p"] > 0.6:
            f["flash"] = 1.0
        f["open"], f["age"] = True, 0.0
    st["last"] = note
    for f in st["slots"]:
        f["flash"] *= math.exp(-dt / 0.4)
        if f["open"]:
            f["p"] = min(1.0, f["p"] + dt / UNFURL_S)
            f["age"] += dt
            if f["age"] > LIFE_S:
                f["open"] = False
        else:
            f["p"] = max(0.0, f["p"] - dt / FOLD_S)

    # The beat: a sway rolling through the field, and the stamens' pulse.
    if m.beat and not ctx.silent:
        st["waves"].append((t, 0.6 + 0.4 * m.intensity))
        st["waves"] = st["waves"][-4:]
        st["pulse"] = 1.0
    st["pulse"] *= math.exp(-dt / 0.18)
    st["breeze"] += ((0.0 if ctx.silent else 0.4 + 0.6 * st["loud"]) - st["breeze"]) * (1.0 - math.exp(-dt / 1.5))

    # The drop: a gust, and petals torn off into the sky.
    drop = (m.drop or ctx.drops != st["seen_drops"]) and not ctx.silent
    st["seen_drops"] = ctx.drops
    if drop:
        st["gust"] = 1.0
        sources = sc["heroes"] + [f for f in st["slots"] if f["p"] > 0.5]
        for _ in range(PETALS):
            src = sources[int(rng.integers(len(sources)))]
            reach = sh * 0.11 * src["shape"]["scale"]
            st["petals"].append({"x": src["x"] + (rng.random() - 0.5) * reach * 2,
                                 "y": src["y"] + (rng.random() - 0.5) * reach / sc["aspect"],
                                 "vx": dc * (0.08 + 0.12 * rng.random()), "vy": -dr * (0.05 + 0.1 * rng.random()),
                                 "spin": rng.random() * TAU, "turn": (rng.random() - 0.5) * 8.0, "age": 0.0})
        del st["petals"][:-PETALS * 2]
    st["gust"] *= math.exp(-dt / GUST_S)
    for p in st["petals"]:
        p["age"] += dt
        p["x"] += p["vx"] * dt
        p["y"] += p["vy"] * dt
        p["vy"] += dr * 0.02 * dt                       # they drift, slowly falling once the gust is spent
        p["vx"] *= math.exp(-dt / 2.0)
        p["spin"] += p["turn"] * dt
    st["petals"] = [p for p in st["petals"] if p["age"] < PETAL_S and -dc * 0.1 < p["x"] < dc * 1.1]

    # The river carries a fallen flower past now and then (more after a gust).
    st["next_float"] -= dt
    if st["next_float"] <= 0.0 or (drop and len(st["floats"]) < 4):
        st["next_float"] = FLOAT_EVERY_S * (0.6 + 0.8 * rng.random())
        yf, yn = sc["yf"], sc["yn"]
        st["floats"].append({"x": -dc * 0.05, "y": yf + (yn - yf) * (0.25 + 0.6 * rng.random()),
                             "shape": _shape(rng, 0.28), "bob": rng.random() * TAU})
    for fl in st["floats"]:
        fl["x"] += CURRENT * dc * dt * (0.6 + 0.8 * (fl["y"] - sc["yf"]) / max(1, sc["yn"] - sc["yf"]))
        fl["bob"] += dt
    st["floats"] = [fl for fl in st["floats"] if fl["x"] < dc * 1.05]
    _ = t


_BLOBS: dict[int, tuple[np.ndarray, np.ndarray]] = {}


def _blob(r: int) -> tuple[np.ndarray, np.ndarray]:
    """The offsets of a filled square ``r`` dots from its middle, made once."""
    got = _BLOBS.get(r)
    if got is None:
        oy, ox = np.mgrid[-r:r + 1, -r:r + 1]
        got = _BLOBS[r] = (ox.ravel().astype(np.float32), oy.ravel().astype(np.float32))
    return got


class _Ink:
    """Dots to light, gathered by brightness and laid down brightest last, so overlaps keep the most."""

    def __init__(self, dr: int, dc: int) -> None:
        self.dr, self.dc = dr, dc
        self.by: dict[float, list] = {}

    def add(self, xs: np.ndarray, ys: np.ndarray, value: float) -> None:
        xi = xs.astype(np.int32).ravel()
        yi = ys.astype(np.int32).ravel()
        ok = (xi >= 0) & (xi < self.dc) & (yi >= 0) & (yi < self.dr)
        if ok.any():
            self.by.setdefault(round(float(value), 2), []).append(yi[ok] * self.dc + xi[ok])

    def lay(self, heat: np.ndarray) -> None:
        flat = heat.reshape(-1)
        for value in sorted(self.by):
            at = np.concatenate(self.by[value])
            flat[at] = np.maximum(flat[at], np.float32(value))


def _flower(ink: _Ink, f: dict, base_y: float, lean: float, p: float, sh: float, aspect: float,
            pulse: float, flash: float, flat_y: float = 1.0, stem: bool = True) -> None:
    """A spider lily at f's place: the stem from ``base_y`` up to the head, leaning ``lean``
    columns; at ``p`` 0 a bud, at 1 open: petals curled back, stamens arched out and up, pollen."""
    shp = f["shape"]
    reach = sh * 0.11 * shp["scale"]
    hx, hy = f["x"] + lean, f["y"]
    step = 0.6
    # The stem: a gentle curve from the ground to the head.
    if stem and base_y > hy:
        n = int((base_y - hy) / step) + 2
        t = np.linspace(0.0, 1.0, n, dtype=np.float32)
        sx = f["x"] + lean * t * t
        sy = base_y - (base_y - hy) * t
        width = max(1, int(reach * 0.05))
        ink.add(sx[None, :] + np.arange(width, dtype=np.float32)[:, None], np.broadcast_to(sy, (width, n)), 0.6)
    if p <= 0.02:
        # A bud: a closed tip on the stem.
        t = np.linspace(0.0, 1.0, max(4, int(reach * 0.3 / step)), dtype=np.float32)
        bw = reach * 0.07 * np.sin(t * math.pi)
        for side in (-1.0, 0.0, 1.0):
            ink.add(hx + side * bw, hy - t * reach * 0.3 / aspect, 0.7)
        return
    ease = 1.0 - (1.0 - p) ** 3
    # Petals: thin, from the middle out, curling back at the tips.
    pk = max(6, int(reach * 0.55 / step))
    t = np.linspace(0.0, 1.0, pk, dtype=np.float32)[None, :]
    a0 = shp["petals"][:, None]
    side = np.sign(np.cos(a0))
    side = np.where(side == 0, 1.0, side)
    ang = a0 + side * shp["curl"][:, None] * t * t * ease
    r = reach * shp["plen"][:, None] * t * ease
    px = hx + r * np.cos(ang)
    py = hy + r * np.sin(ang) * flat_y / aspect
    ink.add(px, py, 0.85)
    w = reach * 0.05 * np.sin(t * math.pi) * ease             # a petal is widest half way out
    ink.add(px + w * np.sin(ang), py - w * np.cos(ang) / aspect, 0.85)
    ink.add(px - w * np.sin(ang), py + w * np.cos(ang) / aspect, 0.85)
    # Stamens: long, arching out then up, a grain of pollen at each tip; they come after the petals.
    sp = max(0.0, (p - 0.25) / 0.75)
    if sp > 0.0:
        se = 1.0 - (1.0 - sp) ** 2
        sk = max(8, int(reach * 1.1 / step))
        t = np.linspace(0.0, 1.0, sk, dtype=np.float32)[None, :]
        a0 = shp["stamens"][:, None]
        up = (-math.pi / 2 - ((a0 + math.pi) % TAU - math.pi))           # the turn that would point it straight up
        up = (up + math.pi) % TAU - math.pi
        ang = a0 + up * shp["bend"][:, None] * t ** 3
        length = reach * shp["slen"][:, None] * se * (1.0 + 0.07 * pulse)
        sx = hx + length * t * np.cos(ang)
        sy = hy + length * t * np.sin(ang) * flat_y / aspect
        ink.add(sx, sy, 0.6)
        ox, oy = _blob(max(1, int(reach * 0.018)))
        ink.add(sx[:, -1:] + ox[None, :], sy[:, -1:] + oy[None, :], min(1.0, 0.85 + 0.15 * flash))
    # The heart.
    ox, oy = _blob(max(1, int(reach * 0.06)))
    ink.add(hx + ox, hy + oy, 0.9)


def _smalls(ink: _Ink, flowers: list, leans: np.ndarray, sh: float, aspect: float) -> None:
    """The far lilies, all at once: too small for petals, a red knot with its stamens fanned up
    round it, on a stem."""
    x = np.array([f["x"] for f in flowers], np.float32)
    y = np.array([f["y"] for f in flowers], np.float32)
    reach = np.array([sh * 0.11 * f["shape"]["scale"] for f in flowers], np.float32)
    hx = x + leans
    n = max(3, int(reach.max() * 1.2))
    t = np.linspace(0.0, 1.0, n, dtype=np.float32)[None, :]
    ink.add(x[:, None] + leans[:, None] * t, y[:, None] + (1.0 - t) * reach[:, None] * 1.6 / aspect, 0.5)
    a = (-math.pi / 2 + np.linspace(-1.3, 1.3, 7, dtype=np.float32))[None, :, None]
    rt = reach[:, None, None] * t[None, :, :]
    ink.add(hx[:, None, None] + rt * np.cos(a), y[:, None, None] + rt * np.sin(a) / aspect, 0.6)
    k = np.maximum(1, (reach * 0.18).astype(np.int32))
    for r in np.unique(k):
        sel = k == r
        ox, oy = _blob(int(r))
        ink.add(hx[sel][:, None] + ox[None, :], y[sel][:, None] + oy[None, :], 0.85)


def _lean(st: dict, x: float, dc: int, t: float, sh: float) -> float:
    """How far the beat's rolling sways, the breeze and the gust push a flower at ``x``, in columns."""
    lean = st["breeze"] * sh * 0.006 * math.sin(t * 0.9 + x * 0.02)
    for tb, size in st["waves"]:
        u = (t - tb) - (x / dc) / ROLL
        if -LEAN_S * 3 < u < LEAN_S * 4:
            lean += SWAY * sh * size * math.exp(-(u / LEAN_S) ** 2)
    return lean + GUST * sh * st["gust"]


def _heat(ctx: Ctx, st: dict, dr: int, dc: int) -> np.ndarray:
    sc = st["scene"]
    sh, aspect = sc["sh"], sc["aspect"]
    t = float(ctx.t)
    yf, yn = sc["yf"], sc["yn"]
    heat = np.zeros((dr, dc), dtype=np.float32)
    flat = heat.reshape(-1)

    # The sky: the far bank's glow (the chord), stars, the moon.
    heat[:yf] = sc["glow"][:yf] * np.float32(0.01 + 0.07 * st["glow"])
    flat[sc["stars_at"]] = 0.5
    b0, b1, c0, c1 = sc["moon_box"]
    moon = np.maximum(sc["moon_disc"], sc["moon_halo"] * np.float32(0.05 + 0.08 * st["glow"]))
    np.maximum(heat[b0:b1, c0:c1], moon, out=heat[b0:b1, c0:c1])

    # The far bank: dark hills, their line lit; tiny lilies along it.
    hills = sc["hills"].astype(np.int32)
    rows = np.arange(int(hills.min()) - 1, yf + 1, dtype=np.int32)[:, None]
    band = heat[rows[0, 0]:yf + 1]
    band[rows >= hills[None, :]] = 0.0
    lo = np.minimum(hills, np.minimum(np.roll(hills, 1), np.roll(hills, -1)))
    band[(rows >= lo[None, :]) & (rows <= hills[None, :])] = 0.55
    fx = sc["far_x"].astype(np.int32)
    fy = hills[np.clip(fx, 0, dc - 1)] - 1
    ink = _Ink(dr, dc)
    for dy, dx in ((0, 0), (-1, 0), (-1, -1), (-1, 1)):
        ink.add(fx + dx, fy + dy, 0.75)

    # The river: the moon's light in broken slices, the current's dashes, floating flowers.
    mx, my, mr = sc["moon"]
    rr = np.arange(yf + 1, yn, dtype=np.float32)
    depth = (rr - yf) / max(1.0, yn - yf)
    cx = mx + np.sin(rr * 0.6 + t * 1.4) * mr * 0.12 + np.sin(rr * 0.21 - t * 0.7) * mr * 0.08
    half = mr * (0.55 + 0.9 * depth)
    water = heat[yf + 1:yn]
    # The moon's slices: only the columns its light can reach, every other pair of rows.
    c0, c1 = int(max(0, mx - mr * 1.8)), int(min(dc, mx + mr * 1.8 + 1))
    keep = np.floor(rr * 0.5) % 2 == 0
    rk, ck = rr[keep][:, None], cx[keep][:, None]
    xs = np.arange(c0, c1, dtype=np.float32)[None, :]
    lit = (np.abs(xs - ck) < half[keep][:, None]) \
        & (np.cos((xs - ck) * 0.35 / (1.0 + depth[keep][:, None]) + rk * 1.3 + t * 1.8) > -0.35)
    band = water[keep, c0:c1]
    band[lit] = np.maximum(band[lit], 0.75)
    water[keep, c0:c1] = band
    # The current: dashes on a few rows, drifting downstream, faster near us.
    flow = t * CURRENT * dc
    rows_c = np.flatnonzero((rr.astype(np.int32) * 7) % 11 == 0)
    xa = np.arange(dc, dtype=np.float32)[None, :]
    dc_ = depth[rows_c][:, None]
    dash = (((xa - flow * (0.6 + 0.8 * dc_)) * (0.03 / (0.4 + dc_)) + rr[rows_c][:, None] * 0.37) % 1.0) < 0.22
    lines = water[rows_c]
    lines[dash] = np.maximum(lines[dash], 0.6)
    water[rows_c] = lines
    heat[yn, :] = 0.55                                     # the near bank's edge
    for fl in st["floats"]:
        bob = math.sin(fl["bob"] * 1.3) * 0.6
        _flower(ink, {"x": fl["x"], "y": fl["y"] + bob, "shape": fl["shape"]}, 0.0, 0.0, 1.0, sh, aspect,
                0.0, 0.0, flat_y=0.45, stem=False)

    # The field: small lilies, the note flowers, the big ones in front.
    pulse = st["pulse"]
    leans = np.array([_lean(st, f["x"], dc, t, sh) * 0.5 for f in sc["small"]], np.float32)
    _smalls(ink, sc["small"], leans, sh, aspect)
    for f in st["slots"]:
        _flower(ink, f, dr, _lean(st, f["x"], dc, t, sh), f["p"], sh, aspect, pulse, f["flash"])
    for f in sc["heroes"]:
        _flower(ink, f, dr, _lean(st, f["x"], dc, t, sh) * 0.8, 1.0, sh, aspect, pulse, 0.0)

    # Petals the gust tore off: short curved slivers, fading.
    if st["petals"]:
        k = np.linspace(0.0, 1.0, 6, dtype=np.float32)[None, :]
        ln = sh * 0.025
        px = np.array([q["x"] for q in st["petals"]], np.float32)[:, None]
        py = np.array([q["y"] for q in st["petals"]], np.float32)[:, None]
        spin = np.array([q["spin"] for q in st["petals"]], np.float32)[:, None]
        fade = np.array([1.0 - q["age"] / PETAL_S for q in st["petals"]], np.float32)
        a = spin + k * 1.2
        xs_p, ys_p = px + np.cos(a) * ln * k, py + np.sin(a) * ln * k / aspect
        # Three brightnesses are plenty for fading slivers.
        for lo_f, hi_f, v in ((0.0, 0.33, 0.45), (0.33, 0.66, 0.65), (0.66, 1.01, 0.85)):
            sel = (fade >= lo_f) & (fade < hi_f)
            if sel.any():
                ink.add(xs_p[sel], ys_p[sel], v)
    ink.lay(heat)
    return heat


@mode("Spider Lily", group="lofi", after="Night Train",
      blurb="red spider lilies on a riverbank at night: every melody note unfurls a flower, every beat rolls a sway through the field, a drop lifts petals into the sky, the river carries a flower past")
def spider_lily(ctx: Ctx):
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 24 or dc < 32:
        return empty(ctx.w, ctx.h)
    st = _state(ctx, dr, dc)
    _advance(ctx, st, dr, dc)
    heat = _heat(ctx, st, dr, dc)
    sc = st["scene"]
    lit = sc["grain"] < heat * np.float32(1.7)
    shade = np.clip(heat, 0.0, 1.0)
    codes = pack_braille(lit)
    cidx = ctx.ramp(0.4 + 0.6 * np.round(cell_max(shade) * 16.0) * (1.0 / 16.0))
    return codes, cidx
