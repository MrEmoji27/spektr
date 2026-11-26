"""Koi Pond: looking down into a pond at night, for music with no words.

Every melody note drops a ripple, placed by its pitch, C on the left to B on the right; the rings
spread and fade. The koi glide on their own; each beat flicks their tails, a burst of speed and a
turn, and a drop scatters them. The chord brightens the rings. Lily pads float still; what passes
under them is hidden. In silence no ripple falls and the fish only drift."""
from __future__ import annotations

import math

import numpy as np

from ..render import cell_max, pack_braille
from . import Ctx, empty, mode, scene_height
from .conductor import conduct
from .lanterns import _hear

TAU = 2.0 * math.pi
#: Fish in the pond, and how many points make a spine.
FISH = 5
SPINE = 10
#: Cruising speed and a beat's burst, in fish lengths a second; the burst settles over KICK_S.
CRUISE = 0.35
DRIFT = 0.08
KICK = 1.6
KICK_S = 0.45
#: A ripple's rings spread at this many scene heights a second and live RING_S seconds.
SPREAD = 0.16
RING_S = 2.6
MAX_RINGS = 24
SPAWN_GAP_S = 0.25


def _scenery(dr: int, dc: int, aspect: float) -> dict:
    """Everything that depends only on the size: the pads, the fish's size, the grain."""
    rng = np.random.default_rng(211)
    sh = scene_height(dr, dc, aspect)
    y = np.arange(dr, dtype=np.float32)[:, None]
    x = np.arange(dc, dtype=np.float32)[None, :]
    pads = np.zeros((dr, dc), dtype=bool)
    rims = np.zeros((dr, dc), dtype=bool)
    spots = [(0.16, 0.24, 0.10), (0.83, 0.70, 0.085), (0.62, 0.17, 0.065), (0.30, 0.80, 0.07)]
    for px, py, pr in spots:
        cx, cy, r = px * dc, py * dr, pr * sh
        d = np.sqrt((x - cx) ** 2 + ((y - cy) * aspect) ** 2)
        a = np.arctan2((y - cy) * aspect, x - cx)
        notch = np.abs(((a - rng.random() * TAU) + math.pi) % TAU - math.pi) < 0.32
        pad = (d < r) & ~(notch & (d > r * 0.12))
        pads |= pad
    # The rim: pad dots with open water beside them, the notch's edges too; the leaf hatched.
    edge = np.zeros_like(pads)
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        edge |= pads & ~np.roll(np.roll(pads, dy, 0), dx, 1)
    rims = edge | (pads & (np.arange(dr)[:, None] % 3 == 0))
    return {
        "sh": sh, "aspect": aspect, "pads": pads, "pads_at": np.flatnonzero(pads),
        "rims_at": np.flatnonzero(rims & ~edge), "edges_at": np.flatnonzero(edge), "length": sh * 0.2,
        "grain": rng.random((dr, dc)).astype(np.float32),
    }


def _new_fish(rng: np.random.Generator, dc: int, dr: int, aspect: float, length: float) -> dict:
    x, y = rng.random() * dc, rng.random() * dr * aspect
    heading = rng.random() * TAU
    spine = np.array([[x - math.cos(heading) * length * i / SPINE, y - math.sin(heading) * length * i / SPINE]
                      for i in range(SPINE)], dtype=np.float32)
    return {"spine": spine, "heading": heading, "turn": 0.0, "kick": 0.0, "wag": rng.random() * TAU,
            "size": 0.8 + 0.4 * rng.random(), "patches": rng.random(4).astype(np.float32),
            "wander": rng.random() * 100.0}


def _state(ctx: Ctx, dr: int, dc: int) -> dict:
    st = ctx.state.get("koi")
    if st is None:
        st = ctx.state["koi"] = {
            "chroma": np.zeros(12, np.float32), "bed": np.zeros(12, np.float32), "loud": 0.0, "glow": 0.0,
            "rings": [], "last": -1, "since": 9.0, "fish": None, "size": None, "scene": None,
            "seen_drops": ctx.drops, "rng": np.random.default_rng(7),
        }
    if st["size"] != (dr, dc):
        old = st["size"]
        st["size"] = (dr, dc)
        st["scene"] = sc = _scenery(dr, dc, float(ctx.dot_aspect))
        if st["fish"] is None or old is None:
            st["fish"] = [_new_fish(st["rng"], dc, dr, sc["aspect"], sc["length"]) for _ in range(FISH)]
        else:
            # A new size: the fish keep where they are, as shares of the pond.
            fx, fy = dc / old[1], dr / old[0]
            for f in st["fish"]:
                f["spine"] = f["spine"] * np.array([fx, fy], np.float32)
        st["rings"] = [{**r, "x": r["x"] * dc / old[1], "y": r["y"] * dr / old[0]} for r in st["rings"]] if old else []
    return st


def _advance(ctx: Ctx, st: dict, dr: int, dc: int) -> None:
    """One frame of the music into the pond: a ripple for a melody note, the fish on the beat."""
    sc = st["scene"]
    dt = min(max(ctx.dt, 0.0), 0.1)
    t = float(ctx.t)
    note, strength, chord = _hear(ctx, st)
    st["glow"] += (chord - st["glow"]) * (1.0 - math.exp(-dt / 0.8))
    m = conduct(ctx, st)
    rng = st["rng"]
    aspect = sc["aspect"]

    st["since"] += dt
    if note >= 0 and note != st["last"] and st["since"] >= SPAWN_GAP_S:
        st["since"] = 0.0
        x = dc * (0.08 + 0.84 * (note + 0.5 + (rng.random() - 0.5) * 0.7) / 12.0)
        y = dr * aspect * (0.15 + 0.7 * rng.random())
        st["rings"].append({"x": x, "y": y, "age": 0.0, "amp": 0.55 + 0.45 * min(1.0, st["loud"] + strength)})
        del st["rings"][:-MAX_RINGS]
    st["last"] = note
    for r in st["rings"]:
        r["age"] += dt
    st["rings"] = [r for r in st["rings"] if r["age"] < RING_S]

    drop = (m.drop or ctx.drops != st["seen_drops"]) and not ctx.silent
    st["seen_drops"] = ctx.drops
    length = sc["length"]
    w, h = float(dc), float(dr) * aspect
    for f in st["fish"]:
        if m.beat and not ctx.silent:
            f["kick"] = max(f["kick"], KICK * (0.6 + 0.4 * m.intensity))
            f["turn"] += (rng.random() - 0.5) * 1.4
        if drop:
            # Scatter: away from the middle, fast.
            hx, hy = f["spine"][0]
            f["heading"] = math.atan2(hy - h / 2, hx - w / 2) + (rng.random() - 0.5) * 0.6
            f["kick"] = KICK * 2.2
        f["kick"] *= math.exp(-dt / KICK_S)
        cruise = DRIFT if ctx.silent else CRUISE * (0.6 + 0.8 * st["loud"])
        speed = (cruise + f["kick"]) * length * f["size"]
        # Wander: a slow noise on the heading, a turn eased in, and the walls pushing back.
        f["wander"] += dt
        steer = 0.6 * math.sin(f["wander"] * 0.37 + f["size"] * 9.0) + 0.35 * math.sin(f["wander"] * 0.91)
        hx, hy = f["spine"][0]
        margin = length * 0.8
        push_x = (margin - hx) if hx < margin else (w - margin - hx) if hx > w - margin else 0.0
        push_y = (margin - hy) if hy < margin else (h - margin - hy) if hy > h - margin else 0.0
        if push_x or push_y:
            want = math.atan2(push_y, push_x)
            steer += 2.5 * math.sin(want - f["heading"])
        take = f["turn"] * min(1.0, dt / 0.3)
        f["turn"] -= take
        f["heading"] += (steer * 0.6) * dt + take
        f["wag"] += dt * (4.0 + 10.0 * f["kick"])
        step = speed * dt
        head = f["spine"][0] + np.array([math.cos(f["heading"]), math.sin(f["heading"])], np.float32) * step
        # The body follows the head, each point a fixed distance behind the one before.
        spine = f["spine"]
        spine[0] = head
        link = length * f["size"] / SPINE
        for i in range(1, SPINE):
            d = spine[i - 1] - spine[i]
            n = float(math.hypot(d[0], d[1]))
            if n > 1e-6:
                spine[i] = spine[i - 1] - d / n * link
    _ = t


def _heat(ctx: Ctx, st: dict, dr: int, dc: int) -> np.ndarray:
    sc = st["scene"]
    aspect = sc["aspect"]
    heat = np.zeros((dr, dc), dtype=np.float32)
    sh = sc["sh"]
    width = max(0.6, sh * 0.0022)

    # The rings: each ripple three rings, the outer ones behind. A ring stays crisp and breaks
    # into dashes as it dies, rather than dimming to dust.
    bright = 0.6 + 0.4 * st["glow"]
    flat = heat.reshape(-1)
    across = np.arange(-width, width + 0.01, 0.7, dtype=np.float32)[None, :]
    for r in st["rings"]:
        age = r["age"]
        life = 1.0 - age / RING_S
        value = np.float32(0.4 + 0.5 * r["amp"] * bright)
        outer = SPREAD * sh * age + 1.0
        for k, (back, part) in enumerate(((0.0, 1.0), (0.22, 0.75), (0.44, 0.55))):
            rad = outer - back * sh * 0.25
            if rad <= 0.5:
                continue
            # Points round the circle, 0.7 dots apart, a ring's width across. Dashes, about a
            # fourteenth of the scene apart, thin out as the ring dies.
            ang = np.arange(0.0, TAU, 0.7 / rad, dtype=np.float32)
            dashes = max(6, int(rad * TAU / (sh * 0.07)))
            ang = ang[np.cos(ang * dashes + r["x"] * 0.1 + k) > (1.0 - 2.0 * life * part)]
            if ang.size == 0:
                continue
            rr = np.float32(rad) + across
            px = (r["x"] + rr * np.cos(ang)[:, None]).astype(np.int32)
            py = ((r["y"] + rr * np.sin(ang)[:, None]) / aspect).astype(np.int32)
            ok = (px >= 0) & (px < dc) & (py >= 0) & (py < dr)
            at = py[ok] * dc + px[ok]
            flat[at] = np.maximum(flat[at], value)

    # The fish: a tapered body down the spine, a forked tail that wags, two fins; patches of
    # brighter and darker scales. Each piece is worked only in its own small box.
    length = sc["length"]

    def piece(ax: float, ay: float, bx: float, by: float, r0: float, r1: float, value: float) -> None:
        """A tapered stroke from (ax, ay), r0 wide, to (bx, by), r1 wide, in columns."""
        reach = max(r0, r1) + 1.0
        x0, x1 = int(max(0, min(ax, bx) - reach)), int(min(dc, max(ax, bx) + reach + 1))
        y0, y1 = int(max(0, (min(ay, by) - reach) / aspect)), int(min(dr, (max(ay, by) + reach) / aspect + 1))
        if x0 >= x1 or y0 >= y1:
            return
        gx = np.arange(x0, x1, dtype=np.float32)[None, :] - np.float32(ax)
        gy = np.arange(y0, y1, dtype=np.float32)[:, None] * np.float32(aspect) - np.float32(ay)
        vx, vy = np.float32(bx - ax), np.float32(by - ay)
        u = np.clip((gx * vx + gy * vy) / (vx * vx + vy * vy + np.float32(1e-6)), 0.0, 1.0)
        ex, ey = gx - u * vx, gy - u * vy
        rad = np.float32(r0) + np.float32(r1 - r0) * u
        patch = heat[y0:y1, x0:x1]
        np.maximum(patch, (ex * ex + ey * ey < rad * rad) * np.float32(value), out=patch)

    for f in st["fish"]:
        sp = f["spine"].astype(float)
        half = length * f["size"] * 0.11
        prof = np.array([0.55, 0.9, 1.0, 0.95, 0.85, 0.7, 0.55, 0.4, 0.28, 0.2]) * half
        wag = math.sin(f["wag"])
        for i in range(SPINE - 1):
            value = 0.55 + 0.4 * (f["patches"][(i * 4) // SPINE] > 0.45)
            piece(sp[i, 0], sp[i, 1], sp[i + 1, 0], sp[i + 1, 1], prof[i], prof[i + 1], value)
        # Tail: two fins off the last point, spread by the wag.
        tx, ty = sp[-1]
        back = math.atan2(ty - sp[-2, 1], tx - sp[-2, 0])
        for side in (-1.0, 1.0):
            a = back + side * 0.45 + wag * 0.35
            piece(tx, ty, tx + math.cos(a) * half * 2.6, ty + math.sin(a) * half * 2.6, half * 0.25, half * 0.75, 0.6)
        # Fins: one each side, a third of the way back, swept back.
        fx, fy = sp[2]
        fwd = math.atan2(sp[1, 1] - fy, sp[1, 0] - fx)
        for side in (-1.0, 1.0):
            a = fwd + math.pi + side * 1.0
            piece(fx, fy, fx + math.cos(a) * half * 1.8, fy + math.sin(a) * half * 1.8, half * 0.5, half * 0.2, 0.45)

    # The pads: on top of everything, dark with a lit rim.
    flat = heat.reshape(-1)
    flat[sc["pads_at"]] = 0.0
    flat[sc["rims_at"]] = 0.3
    flat[sc["edges_at"]] = 0.75
    return heat


@mode("Koi Pond", group="lofi", after="Accelerando",
      blurb="a pond at night from above: every melody note drops a ripple, the koi flick and turn on the beat, a drop scatters them")
def koi_pond(ctx: Ctx):
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 20 or dc < 24:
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
