"""Koi Pond: looking down into a pond at night, for music with no words.

The moon lies on the water, trembling. Stones close the pond's edge; lily pads float, one with a
lotus that the chord brings into bloom. Every melody note drops a ripple, placed by its pitch, C on
the left to B on the right, and the nearest koi turns and swims up to it. The koi glide on their
own, bodies swaying as they swim; each beat flicks their tails, a burst and a turn, and a drop
scatters them to the edges. In silence no ripple falls and the fish only drift.

NOT PLUGGED IN. This module registers no mode: the app, the catalog and the tests never see it.
To try it, import ``mode`` from ``.`` again, put
``@mode("Koi Pond", group="lofi", after="Accelerando", blurb=...)`` back on ``koi_pond`` and run
``python tools/build_catalog.py``; then the usual new-mode steps (FINE_MODES, DESKTOP_ONLY,
goldens, the CLI list)."""
from __future__ import annotations

import math

import numpy as np

from ..render import cell_max, pack_braille
from . import Ctx, empty, scene_height
from .conductor import conduct
from .lanterns import _hear

TAU = 2.0 * math.pi
#: Fish in the pond, and how many points make a spine.
FISH = 5
SPINE = 10
#: Cruising speed and a beat's burst, in fish lengths a second; the burst settles over KICK_S.
CRUISE = 0.3
DRIFT = 0.07
KICK = 1.4
KICK_S = 0.5
#: A ripple spreads at this many scene heights a second and lives RING_S seconds.
SPREAD = 0.13
RING_S = 2.4
MAX_RINGS = 16
SPAWN_GAP_S = 0.3
#: A fish called by a ripple swims to it for this long.
CALLED_S = 2.5
#: The body's width along it, head to tail, as shares of its half-width.
PROFILE = np.array([0.5, 0.86, 1.0, 0.98, 0.9, 0.78, 0.63, 0.48, 0.33, 0.2], np.float32)


def _box(cx: float, cy: float, rx: float, ry: float, aspect: float, dr: int, dc: int):
    """Rows and columns round a centre (columns; ``cy`` in columns too), clipped; None if off screen."""
    r0, r1 = int(max(0, (cy - ry) / aspect)), int(min(dr, (cy + ry) / aspect + 2))
    c0, c1 = int(max(0, cx - rx)), int(min(dc, cx + rx + 2))
    return (r0, r1, c0, c1) if r0 < r1 and c0 < c1 else None


def _scenery(dr: int, dc: int, aspect: float) -> dict:
    """Everything that depends only on the size: stones, pads, the lotus, the moon's place."""
    rng = np.random.default_rng(211)
    sh = scene_height(dr, dc, aspect)
    y = np.arange(dr, dtype=np.float32)[:, None] * aspect      # rows in columns
    x = np.arange(dc, dtype=np.float32)[None, :]

    # Stones along the bottom-left and right edges: rounded, overlapping, their moon side lit.
    label = np.zeros((dr, dc), dtype=np.int32)
    lit_side = np.zeros((dr, dc), dtype=bool)
    groups = [(0.0, 1.0, 9, 0.11), (1.0, 0.75, 6, 0.09), (0.55, 1.02, 4, 0.07)]
    k = 0
    for gx, gy, n, size in groups:
        for _ in range(n):
            k += 1
            cx = (gx + (rng.random() - 0.5) * (0.5 if gx < 0.5 else 0.08)) * dc
            cy = (gy + (rng.random() - 0.5) * (0.55 if gx > 0.9 else 0.1)) * dr * aspect
            rx = sh * size * (0.7 + 0.6 * rng.random())
            ry = rx * (0.6 + 0.3 * rng.random())
            p3, p5 = rng.random() * TAU, rng.random() * TAU
            # Worked in its own box only.
            b = _box(cx, cy, rx * 1.2, ry * 1.2, aspect, dr, dc)
            if b is None:
                continue
            xb, yb = x[:, b[2]:b[3]], y[b[0]:b[1]]
            # A pebble, not an ellipse: the radius wanders a little round it.
            a = np.arctan2((yb - cy) / ry, (xb - cx) / rx)
            wob = 1.0 + 0.08 * np.sin(a * 3.0 + p3) + 0.05 * np.sin(a * 5.0 + p5)
            e = np.sqrt(((xb - cx) / rx) ** 2 + ((yb - cy) / ry) ** 2) / wob
            stone = e < 1.0
            lab, lit = label[b[0]:b[1], b[2]:b[3]], lit_side[b[0]:b[1], b[2]:b[3]]
            lab[stone] = k
            lit[stone] = False
            # The moon is up and to the right: a thin rim on that side catches it, and a
            # highlight inside on the same side, the stone's round top.
            lit |= stone & (e > 1.0 - 2.2 / rx) & (np.cos(a + 0.8) > 0.35)
            lit |= stone & (np.abs(e - 0.62) < 0.9 / rx) & (np.cos(a + 0.8) > 0.6)
    stones = label > 0
    edge = stones & ((label != np.roll(label, 1, 0)) | (label != np.roll(label, -1, 0))
                     | (label != np.roll(label, 1, 1)) | (label != np.roll(label, -1, 1)))
    joints = np.zeros_like(stones)

    # Lily pads: a disc with a thin slit to the middle, veins, a lit rim.
    pads = np.zeros((dr, dc), dtype=bool)
    veins = np.zeros((dr, dc), dtype=bool)
    spots = [(0.2, 0.22, 0.1), (0.8, 0.6, 0.085), (0.6, 0.15, 0.065), (0.36, 0.72, 0.075), (0.46, 0.4, 0.05)]
    lotus_at = spots[0]
    for i, (px, py, pr) in enumerate(spots):
        cx, cy, r = px * dc, py * dr * aspect, pr * sh
        slit_a = rng.random() * TAU
        b = _box(cx, cy, r + 1, r + 1, aspect, dr, dc)
        if b is None:
            continue
        xb, yb = x[:, b[2]:b[3]], y[b[0]:b[1]]
        d = np.sqrt((xb - cx) ** 2 + (yb - cy) ** 2)
        a = np.arctan2(yb - cy, xb - cx)
        rel = np.abs((a - slit_a + math.pi) % TAU - math.pi)
        pad = (d < r) & ~(rel < 0.13 * (d / r) + 0.02)
        pads[b[0]:b[1], b[2]:b[3]] |= pad
        vb = veins[b[0]:b[1], b[2]:b[3]]
        for k in range(7):
            va = slit_a + 0.45 + k * (TAU - 0.9) / 6.0
            vb |= pad & (np.abs(np.sin(a - va)) * d < 0.6) & (np.cos(a - va) > 0) & (d > r * 0.12) & (d < r * 0.88)
    pad_edge = pads & ~(np.roll(pads, 1, 0) & np.roll(pads, -1, 0) & np.roll(pads, 1, 1) & np.roll(pads, -1, 1))
    leaf = pads & (np.arange(dr)[:, None] % 3 == 0) & ~veins

    # The lotus on the first pad: two rings of pointed petals and a bright heart; ``bloom`` opens it.
    lx, ly, lr = lotus_at[0] * dc, lotus_at[1] * dr * aspect, lotus_at[2] * sh * 0.55
    box = (int(max(0, (ly - lr * 1.1) / aspect)), int(min(dr, (ly + lr * 1.1) / aspect + 1)),
           int(max(0, lx - lr * 1.1)), int(min(dc, lx + lr * 1.1 + 1)))
    xb, yb = x[:, box[2]:box[3]], y[box[0]:box[1]]
    d = np.sqrt((xb - lx) ** 2 + (yb - ly) ** 2)
    a = np.arctan2(yb - ly, xb - lx)
    outer = (d < lr * (0.55 + 0.45 * np.abs(np.cos(a * 4.0)) ** 0.6))
    inner = (d < lr * 0.6 * (0.55 + 0.45 * np.abs(np.cos(a * 4.0 + math.pi / 4)) ** 0.6))
    heart = d < lr * 0.18

    # The moon's reflection: a disc on the water, up and to the right.
    moon = (dc * 0.7, dr * aspect * 0.32, sh * 0.07)
    shore = stones | pads
    return {
        "sh": sh, "aspect": aspect, "length": sh * 0.22,
        "stones_at": np.flatnonzero(stones), "stone_edge_at": np.flatnonzero(edge & ~lit_side),
        "stone_lit_at": np.flatnonzero(lit_side), "joints_at": np.flatnonzero(joints),
        "pads_at": np.flatnonzero(pads & ~stones), "pad_edge_at": np.flatnonzero(pad_edge & ~stones),
        "leaf_at": np.flatnonzero(leaf & ~pad_edge & ~stones),
        "lotus": {"box": box, "outer": outer, "inner": inner, "heart": heart},
        "moon": moon, "shore": shore,
        "grain": rng.random((dr, dc)).astype(np.float32),
    }


def _new_fish(rng: np.random.Generator, dc: int, dr: int, aspect: float, length: float) -> dict:
    x, y = dc * (0.2 + 0.6 * rng.random()), dr * aspect * (0.2 + 0.6 * rng.random())
    heading = rng.random() * TAU
    size = 0.75 + 0.5 * rng.random()
    link = length * size / SPINE
    spine = np.array([[x - math.cos(heading) * link * i, y - math.sin(heading) * link * i] for i in range(SPINE)],
                     dtype=np.float32)
    # The pattern: a few dark patches on a pale body, placed along it (s) and across it (v).
    patches = [(0.15 + 0.7 * rng.random(), (rng.random() - 0.5) * 1.2, 0.12 + 0.12 * rng.random())
               for _ in range(int(rng.integers(1, 4)))]
    return {"spine": spine, "heading": heading, "turn": 0.0, "kick": 0.0, "wag": rng.random() * TAU,
            "size": size, "patches": patches, "wander": rng.random() * 100.0, "called": None}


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
            # A new size: the fish keep their places as shares of the pond.
            scale = np.array([dc / old[1], dr / old[0]], np.float32)
            for f in st["fish"]:
                f["spine"] = f["spine"] * scale
            for r in st["rings"]:
                r["x"], r["y"] = r["x"] * scale[0], r["y"] * scale[1]
    return st


def _advance(ctx: Ctx, st: dict, dr: int, dc: int) -> None:
    """One frame of the music into the pond."""
    sc = st["scene"]
    dt = min(max(ctx.dt, 0.0), 0.1)
    note, strength, chord = _hear(ctx, st)
    st["glow"] += (chord - st["glow"]) * (1.0 - math.exp(-dt / 1.2))
    m = conduct(ctx, st)
    rng = st["rng"]
    aspect = sc["aspect"]
    w, h = float(dc), float(dr) * aspect
    length = sc["length"]

    st["since"] += dt
    if note >= 0 and note != st["last"] and st["since"] >= SPAWN_GAP_S:
        st["since"] = 0.0
        x = w * (0.1 + 0.8 * (note + 0.5 + (rng.random() - 0.5) * 0.6) / 12.0)
        y = h * (0.2 + 0.6 * rng.random())
        st["rings"].append({"x": x, "y": y, "age": 0.0, "amp": 0.6 + 0.4 * min(1.0, st["loud"] + strength)})
        del st["rings"][:-MAX_RINGS]
        # The nearest free koi comes up to it.
        free = [f for f in st["fish"] if f["called"] is None]
        if free:
            near = min(free, key=lambda f: float(np.hypot(*(f["spine"][0] - (x, y)))))
            near["called"] = (x, y, CALLED_S)
    st["last"] = note
    for r in st["rings"]:
        r["age"] += dt
    st["rings"] = [r for r in st["rings"] if r["age"] < RING_S]

    drop = (m.drop or ctx.drops != st["seen_drops"]) and not ctx.silent
    st["seen_drops"] = ctx.drops
    for f in st["fish"]:
        hx, hy = (float(v) for v in f["spine"][0])
        if m.beat and not ctx.silent:
            f["kick"] = max(f["kick"], KICK * (0.6 + 0.4 * m.intensity))
            f["turn"] += (rng.random() - 0.5) * 1.2
        if drop:
            f["heading"] = math.atan2(hy - h / 2, hx - w / 2) + (rng.random() - 0.5) * 0.6
            f["kick"] = KICK * 2.2
            f["called"] = None
        f["kick"] *= math.exp(-dt / KICK_S)
        cruise = DRIFT if ctx.silent else CRUISE * (0.6 + 0.8 * st["loud"])
        speed = (cruise + f["kick"]) * length * f["size"]
        f["wander"] += dt
        steer = 0.5 * math.sin(f["wander"] * 0.31 + f["size"] * 9.0) + 0.3 * math.sin(f["wander"] * 0.83)
        if f["called"] is not None:
            tx, ty, left = f["called"]
            left -= dt
            f["called"] = (tx, ty, left) if left > 0 and math.hypot(tx - hx, ty - hy) > length * 0.25 else None
            steer += 3.0 * math.sin(math.atan2(ty - hy, tx - hx) - f["heading"])
            speed += 0.3 * length
        margin = length * 0.9
        push_x = (margin - hx) if hx < margin else (w - margin - hx) if hx > w - margin else 0.0
        push_y = (margin - hy) if hy < margin else (h - margin - hy) if hy > h - margin else 0.0
        if push_x or push_y:
            steer += 2.5 * math.sin(math.atan2(push_y, push_x) - f["heading"])
        take = f["turn"] * min(1.0, dt / 0.3)
        f["turn"] -= take
        f["heading"] += steer * 0.6 * dt + take
        f["wag"] += dt * (3.0 + 9.0 * f["kick"] + speed / max(length, 1.0) * 3.0)
        head = f["spine"][0] + np.array([math.cos(f["heading"]), math.sin(f["heading"])], np.float32) * (speed * dt)
        spine = f["spine"]
        spine[0] = head
        link = length * f["size"] / SPINE
        for i in range(1, SPINE):
            d = spine[i - 1] - spine[i]
            n = float(math.hypot(d[0], d[1]))
            if n > 1e-6:
                spine[i] = spine[i - 1] - d / n * link


def _fish(heat: np.ndarray, f: dict, length: float, aspect: float) -> None:
    """A koi from above: a round body, pale with dark patches, swaying; fan tail and fins; eyes."""
    dr, dc = heat.shape
    sp = f["spine"].astype(np.float64)
    half = length * f["size"] * 0.1
    # The sway: a wave down the body, growing to the tail.
    d = np.gradient(sp, axis=0)
    n = np.stack([-d[:, 1], d[:, 0]], axis=1)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6)
    i = np.arange(SPINE)
    sway = np.sin(f["wag"] - i * 0.66) * half * 0.9 * (i / (SPINE - 1)) ** 1.5
    pts_a = sp + n * sway[:, None]
    # Plain floats from here: a float64 scalar would turn every float32 array op into float64.
    pts = pts_a.tolist()
    nl = n.tolist()
    rad = (PROFILE * half).tolist()

    lo = pts_a.min(axis=0) - half * 4
    hi = pts_a.max(axis=0) + half * 4
    x0, x1 = int(max(0, lo[0])), int(min(dc, hi[0] + 1))
    y0, y1 = int(max(0, lo[1] / aspect)), int(min(dr, hi[1] / aspect + 1))
    if x0 >= x1 or y0 >= y1:
        return
    out = np.zeros((y1 - y0, x1 - x0), dtype=np.float32)
    asp = np.float32(aspect)

    def near(px0: float, py0: float, px1: float, py1: float, reach: float):
        """The fish box's rows and columns within ``reach`` of a stretch, and their coordinates."""
        c0 = int(max(x0, min(px0, px1) - reach)) - x0
        c1 = int(min(x1, max(px0, px1) + reach + 1)) - x0
        r0 = int(max(y0, (min(py0, py1) - reach) / aspect)) - y0
        r1 = int(min(y1, (max(py0, py1) + reach) / aspect + 1)) - y0
        if c0 >= c1 or r0 >= r1:
            return None
        gx = np.arange(x0 + c0, x0 + c1, dtype=np.float32)[None, :]
        gy = np.arange(y0 + r0, y0 + r1, dtype=np.float32)[:, None] * asp
        return (slice(r0, r1), slice(c0, c1)), gx, gy

    # Fins first, under the body: the tail a fan with rays, the pectorals two swept blades.
    tx, ty = pts[-1]
    back = math.atan2(ty - pts[-3][1], tx - pts[-3][0])
    flap = math.sin(f["wag"] - SPINE * 0.66) * 0.35
    tl = half * 3.2
    # The fan's own box: the tip and the ends of its edges, not a square round the tip.
    ends = [(tx + math.cos(back + flap + da) * tl, ty + math.sin(back + flap + da) * tl) for da in (-0.62, 0.0, 0.62)]
    fx = [tx] + [e[0] for e in ends]
    fy = [ty] + [e[1] for e in ends]
    got = near(min(fx), min(fy), max(fx), max(fy), 1.5)
    if got is not None:
        at, gx, gy = got
        ang = np.arctan2(gy - ty, gx - tx)
        dist = np.sqrt((gx - tx) ** 2 + (gy - ty) ** 2)
        rel = (ang - back - flap + math.pi) % TAU - math.pi
        reach = tl * (0.75 + 0.25 * np.cos(rel * 5.0))                 # a notched, flowing edge
        fan = (np.abs(rel) < 0.62) & (dist < reach) & (dist > half * 0.2)
        rays = fan & (np.abs(np.sin(rel * 9.0)) < 0.22)
        o = out[at]
        o[rays | (fan & (dist > reach - 1.2))] = 0.65
    bx, by = pts[3]
    fwd = math.atan2(pts[2][1] - pts[4][1], pts[2][0] - pts[4][0])
    for side in (-1.0, 1.0):
        a = fwd + math.pi + side * (1.05 + 0.25 * math.sin(f["wag"] * 0.7))
        ex, ey = bx + math.cos(a) * half * 2.2, by + math.sin(a) * half * 2.2
        got = near(bx, by, ex, ey, half * 0.8)
        if got is None:
            continue
        at, gx, gy = got
        vx, vy = ex - bx, ey - by
        u = np.clip(((gx - bx) * vx + (gy - by) * vy) / (vx * vx + vy * vy + 1e-6), 0.0, 1.0)
        dd = np.sqrt((gx - bx - u * vx) ** 2 + (gy - by - u * vy) ** 2)
        w = half * (0.75 - 0.55 * u)
        o = out[at]
        o[(dd < w) & ((dd > w - 1.0) | (np.abs(dd - half * 0.3) < 0.5))] = 0.6

    # The body: nearest point of the spine, how far along (s) and across (v); shaded round.
    # Each stretch of spine is worked only near itself.
    best = np.full(out.shape, 9.0, dtype=np.float32)
    s_at = np.zeros(out.shape, dtype=np.float32)
    v_at = np.zeros(out.shape, dtype=np.float32)
    for k in range(SPINE - 1):
        ax, ay = pts[k]
        bx2, by2 = pts[k + 1]
        got = near(ax, ay, bx2, by2, float(max(rad[k], rad[k + 1])) + 1.0)
        if got is None:
            continue
        at, gx, gy = got
        vx, vy = bx2 - ax, by2 - ay
        u = np.clip(((gx - ax) * vx + (gy - ay) * vy) / (vx * vx + vy * vy + 1e-6), 0.0, 1.0)
        ex, ey = gx - ax - u * vx, gy - ay - u * vy
        r = np.float32(rad[k]) + np.float32(rad[k + 1] - rad[k]) * u
        q = np.sqrt(ex * ex + ey * ey) / np.maximum(r, np.float32(1e-3))
        bb = best[at]
        closer = q < bb
        if not closer.any():
            continue
        bb[closer] = q[closer]
        s_at[at][closer] = ((u[closer] if u.shape == q.shape else np.broadcast_to(u, q.shape)[closer]) + k) / (SPINE - 1)
        side = ex * np.float32(-vy) + ey * np.float32(vx)
        v_at[at][closer] = np.copysign(q, side)[closer]
    # Shade only the body's own dots: a tenth of the box.
    by_, bx_ = np.nonzero(best < 1.0)
    q = best[by_, bx_]
    ss, vv = s_at[by_, bx_], v_at[by_, bx_]
    tone = 0.5 + 0.45 * np.sqrt(np.clip(1.0 - q * q, 0.0, 1.0))
    dark = np.zeros(q.shape, dtype=bool)
    for ps, pv, pr in f["patches"]:
        dark |= ((ss - ps) / pr) ** 2 + ((vv - pv) / 0.7) ** 2 < 1.0
    tone = np.where(dark, np.where((by_ + y0) % 2 == 0, 0.75, 0.0), tone)
    tone = np.where(q > 0.86, 0.7, tone)                         # the outline
    out[by_, bx_] = tone.astype(np.float32)
    # Eyes: two dark dots either side of the head.
    er = max(0.8, half * 0.13)
    for side in (-1.0, 1.0):
        ex = pts[1][0] + nl[1][0] * rad[1] * 0.6 * side
        ey = pts[1][1] + nl[1][1] * rad[1] * 0.6 * side
        got = near(ex, ey, ex, ey, er + 1.0)
        if got is None:
            continue
        at, gx, gy = got
        o = out[at]
        o[(gx - ex) ** 2 + (gy - ey) ** 2 < er * er] = 0.0
    patch = heat[y0:y1, x0:x1]
    np.maximum(patch, out, out=patch)


def _heat(ctx: Ctx, st: dict, dr: int, dc: int) -> np.ndarray:
    sc = st["scene"]
    aspect = sc["aspect"]
    sh = sc["sh"]
    t = float(ctx.t)
    heat = np.zeros((dr, dc), dtype=np.float32)
    flat = heat.reshape(-1)

    # The moon on the water: a disc broken into trembling slices, and its haze.
    mx, my, mr = sc["moon"]
    r0, r1 = int(max(0, (my - mr * 2.2) / aspect)), int(min(dr, (my + mr * 2.2) / aspect + 1))
    c0, c1 = int(max(0, mx - mr * 3)), int(min(dc, mx + mr * 3 + 1))
    rows = np.arange(r0, r1, dtype=np.float32)[:, None]
    shake = np.sin(rows * 0.7 + t * 1.6) * mr * 0.08 + np.sin(rows * 0.23 - t * 0.9) * mr * 0.05
    xs = np.arange(c0, c1, dtype=np.float32)[None, :] - mx - shake
    ys = rows * aspect - my
    d = np.sqrt(xs * xs + ys * ys)
    slices = (np.floor(rows * 0.5) % 3 != 0) | (d < mr * 0.55)     # the water breaks it into slices
    disc = np.clip(mr + 0.5 - d, 0.0, 1.0) * 0.8 * slices
    # Glints off the ripples round it: short dashes on the slices, fewer further out.
    glint = (np.floor(rows * 0.5) % 3 == 1) & (np.cos(xs * 0.35 + rows * 1.7 + t * 2.0) > 0.85) \
        & (d > mr * 1.1) & (d < mr * 2.0)
    light = np.maximum(disc, glint * 0.65)
    np.maximum(heat[r0:r1, c0:c1], light.astype(np.float32), out=heat[r0:r1, c0:c1])

    # The fish, under the surface.
    for f in st["fish"]:
        _fish(heat, f, sc["length"], aspect)

    # The ripples, on top: a bright crest and a fainter ring inside it, fading as they spread.
    across = np.arange(-0.6, 0.61, 0.6, dtype=np.float32)[None, :]
    for r in st["rings"]:
        age = r["age"]
        life = 1.0 - age / RING_S
        for back, part in ((0.0, 1.0), (0.09, 0.55)):
            rad = SPREAD * sh * age + 1.0 - back * sh
            if rad <= 0.5:
                continue
            ang = np.arange(0.0, TAU, 0.7 / rad, dtype=np.float32)
            rr = np.float32(rad) + across
            px = (r["x"] + rr * np.cos(ang)[:, None]).astype(np.int32)
            py = ((r["y"] + rr * np.sin(ang)[:, None]) / aspect).astype(np.int32)
            ok = (px >= 0) & (px < dc) & (py >= 0) & (py < dr)
            at = py[ok] * dc + px[ok]
            flat[at] = np.maximum(flat[at], np.float32((0.2 + 0.65 * life ** 1.5) * part * r["amp"]))

    # The pads and the lotus, floating over all of it.
    flat[sc["pads_at"]] = 0.0
    flat[sc["leaf_at"]] = 0.62
    flat[sc["pad_edge_at"]] = 0.7
    lo = sc["lotus"]
    b0, b1, b2, b3 = lo["box"]
    bloom = 0.35 + 0.65 * st["glow"]
    patch = heat[b0:b1, b2:b3]
    patch[lo["outer"]] = 0.45 * bloom + 0.15
    patch[lo["inner"]] = 0.6 * bloom + 0.2
    patch[lo["heart"]] = 0.9
    # The stones close the edge: dark, outlined, the moon on their upper side.
    flat[sc["stones_at"]] = 0.0
    flat[sc["stone_edge_at"]] = 0.62
    flat[sc["stone_lit_at"]] = 0.85
    return heat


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
