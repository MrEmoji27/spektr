"""Cosmology modes — the sky, and things crossing it."""

from __future__ import annotations

import math

import numpy as np

from ..render import cell_max, noise, pack_braille
from . import Ctx, contrast_ramp, empty, mode
from .lanterns import BAR_SURE, _hear

_STAR_DENSITY = 1.0 / 260.0

# Shooting Star (third cut, 2026-11-07). The user: meteors "blaze past"; wanted the anime look, a
# fast head that leaves a visible trail behind it which fades slowly toward where it went, with a
# bunch of small ones following it as a cluster; gentle single ones on lo-fi; one now and then at
# idle. So each meteor carries its trail: where its head has been, every point fading on the
# meteor's own time, so the old end goes first and the trail outlives the head by a moment.
_SHOOT_IDLE_S = (8.0, 12.0)   # silence: one slow, faint meteor every this many seconds
_SHOOT_GENTLE_GAP_S = 3.5     # lo-fi: at most one gentle meteor this often
_SHOOT_SINGLE_GAP_S = 0.7
_SHOOT_CLUSTER_GAP_S = 1.8    # a cluster at most this often: dense music must not flood the sky
_SHOOT_GENTLE = 0.30          # how hard a hit (strength, energy, drive mixed) asks for ...
_SHOOT_SINGLE = 0.48          # ... a gentle meteor, a meteor with a fragment or two,
_SHOOT_CLUSTER = 0.66         # ... and a cluster
_SHOOT_HAT = 0.50             # an onset softer than this throws at most a gentle one, never more
_SHOOT_MAX = 40               # meteors alive at once, fragments included
_SHOOT_LIT = 0.04             # the trail ends where it is fainter than this
# kind: (speed in sky diagonals a second, brightness, head life s, trail fade s, fragments)
_SHOOT_KINDS = {
    "note": ((0.45, 0.60), (0.50, 0.75), 2.0, 0.28, (0, 0)),
    "gentle": ((0.40, 0.55), (0.45, 0.65), 2.4, 0.30, (0, 0)),
    "single": ((0.80, 1.00), (0.75, 0.95), 1.6, 0.20, (1, 2)),
    "cluster": ((0.95, 1.20), (0.95, 1.00), 1.4, 0.22, (3, 8)),
}
# Braille has no brightness to speak of, so a trail fades by thinning: below _SHOOT_SOLID a trail
# dot is drawn only where it beats a fixed noise (fixed, so the tail does not shimmer), so the old
# end breaks into sparser and sparser dots. Above _SHOOT_WIDE, behind a lead, it is two dots wide.
_SHOOT_SOLID = 0.55
_SHOOT_WIDE = 0.62
_SHOOT_FRAGMENT_FADE = 0.6    # a fragment's trail fades this much sooner than its lead's
# Shooting Star, calm (2026-11-15). The user: the meteors were too fast and too often; it should
# move like a scene does, without becoming one. Same sky, same rules, about half the speed, twice
# the life (so a meteor still crosses), a longer trail, and three to four times the wait.
_CALM_KINDS = {
    "gentle": ((0.18, 0.26), (0.45, 0.65), 5.0, 0.55, (0, 0)),
    "single": ((0.34, 0.44), (0.75, 0.95), 3.6, 0.45, (1, 2)),
    "cluster": ((0.42, 0.55), (0.95, 1.00), 3.2, 0.45, (3, 8)),
}
_CALM_GAPS_S = {"gentle": 6.0, "single": 2.5, "cluster": 5.0}
_CALM_IDLE_S = (16.0, 24.0)
# Static Shooting Star (2026-11-15): the scene. As Lanterns and Lighthouse listen: a ridge along the
# bottom, every melody note a meteor that crosses high for a high note and low for a low one, the
# chord a glow behind the ridge, the beat a swell in that glow and in the stars. It keeps the fast
# meteors and the short waits above.
# The rare one (2026-11-16, the user: a twinkle at the end of a very few, and their trail a bit
# brighter). About one lead in eight. It does not fly off the screen: it burns out in the sky, at
# full brightness to the end, and where it stops a four-point star blinks and goes.
_SPARK_ODDS = 0.12            # a lead meteor is one of these this often; fragments never
_SPARK_TRAIL = 1.35           # its trail, this much brighter
_SPARK_FADE = 1.3             # ... and this much longer
_SPARK_S = 1.3                # the twinkle, seconds
_SPARK_BLINKS = 3             # ... it swells and shrinks this many times
_SPARK_REACH = 0.04           # its arms at their longest, as a share of the sky's short side
_SHOOT_NOTE_GAP_S = 0.9       # melody: at most one meteor this often
_SHOOT_RIDGE = 0.86           # the ridge's base line, as a share of the height
_SHOOT_SWELL_S = 0.9          # a beat's swell, seconds to settle


def _sky_colour(ctx: Ctx, field: np.ndarray) -> np.ndarray:
    """Cell colours for a sky field, where the field value means *brightness*."""
    return contrast_ramp(ctx.palette, cell_max(field))


def _star_twinkle(st: dict, ctx: Ctx) -> np.ndarray:
    """Advance the family's shared scintillation model, return the per-star gain."""
    tick = int(ctx.t * 10.0)
    if tick != st["tw_tick"]:
        st["tw"] += (1.0 - st["tw"]) * 0.48
        flash = st["rng"].random(st["tw"].size) < 0.055 + 0.06 * ctx.drive
        if flash.any():
            st["tw"][flash] = st["rng"].uniform(1.04, 1.28, int(flash.sum()))
        st["tw_tick"] = tick
    return st["tw"]


def _sky_lift(ctx: Ctx) -> float:
    """How bright the whole sky sits this frame, 0..1."""
    return min(1.0, 0.55 + 0.45 * min(1.0, ctx.energy * 1.8) + 0.10 * ctx.pulse)


def _edge_entry(rx: float, ry: float, ca, sa, dr: int, dc: int):
    """Where a meteor enters the display, given a direction of travel."""
    vx, vy = -ca, -sa
    tx = np.full_like(vx, np.inf)
    tx[vx > 0] = (dc - 1 - rx) / vx[vx > 0]
    tx[vx < 0] = (0.0 - rx) / vx[vx < 0]
    ty = np.full_like(vy, np.inf)
    ty[vy > 0] = (dr - 1 - ry) / vy[vy > 0]
    ty[vy < 0] = (0.0 - ry) / vy[vy < 0]
    t = np.minimum(tx, ty)
    return rx + vx * t, ry + vy * t


def _blur_merge(acc: np.ndarray, amount: float) -> np.ndarray:
    """Smear the accumulated field toward its neighbours, in place."""
    if amount <= 0.0:
        return acc
    w = 0.25 * amount
    s = acc * (1.0 - amount)
    s[:, 1:] += acc[:, :-1] * w
    s[:, :-1] += acc[:, 1:] * w
    s[1:, :] += acc[:-1, :] * w
    s[:-1, :] += acc[1:, :] * w
    acc[:] = s
    return acc


def _sky(dr: int, dc: int, scene: bool = False) -> dict:
    """The sky's state. ``scene``: the ridge and what hears the melody (Static Shooting Star); without it the calm cosmos sky."""
    rng = np.random.default_rng(19)
    n = int(np.clip(dr * dc * _STAR_DENSITY, 40, 2200))
    sy, sx = rng.integers(0, dr, n), rng.integers(0, dc, n)
    mag = rng.uniform(0.10, 1.0, n) ** 2.2
    # The ridge: two ranges of hills in one line; stars behind it are not there.
    u = np.arange(dc, dtype=np.float32) / max(1, dc - 1)
    ridge = dr * (_SHOOT_RIDGE - 0.05 * np.sin(u * 5.3 + 0.8) - 0.03 * np.sin(u * 13.0 + 2.1)
                  - 0.012 * np.sin(u * 37.0))
    ridge = np.minimum(ridge, dr - 2.0).astype(np.float32)
    y = np.arange(dr, dtype=np.float32)[:, None]
    land = y >= ridge[None, :]
    top = max(0, int(ridge.min() - dr * 0.32))
    shape = np.exp(-np.maximum(ridge[None, :] - y[top:], 0.0) / (dr * 0.09)).astype(np.float32)
    shape *= ~land[top:]
    up = sy < ridge[sx] - 1 if scene else np.ones(n, dtype=bool)
    return {
        "scene": scene,
        "kinds": _SHOOT_KINDS if scene else _CALM_KINDS,
        "gaps": ({"gentle": _SHOOT_GENTLE_GAP_S, "single": _SHOOT_SINGLE_GAP_S, "cluster": _SHOOT_CLUSTER_GAP_S}
                 if scene else _CALM_GAPS_S),
        "idle": _SHOOT_IDLE_S if scene else _CALM_IDLE_S,
        "sy": sy[up],
        "sx": sx[up],
        "mag": mag[up],
        "land": land, "glow_top": top, "glow_shape": shape,
        "rim": (np.clip(np.rint(ridge).astype(np.int64), 0, dr - 1), np.arange(dc)),
        "chroma": np.zeros(12, np.float32), "bed": np.zeros(12, np.float32), "loud": 0.0,
        "glow": 0.0, "swell": 0.0, "beat": None, "note": -1, "since": 9.0,
        "tw": np.ones(int(up.sum()), dtype=np.float32),
        "tw_tick": -1,
        "meteors": [],
        "grain": noise((dr, dc), 919),
        "rad": float(rng.uniform(0, 2 * math.pi)),
        "next_idle": float(rng.uniform(*(_SHOOT_IDLE_S if scene else _CALM_IDLE_S))) * 0.5,
        "last": {"gentle": -9.0, "single": -9.0, "cluster": -9.0},
        "rng": rng,
    }


def _ask(ctx: Ctx) -> float:
    """How hard this frame's hit asks for meteors, 0..1: mostly the hit, then how loud and how busy
    the music is. Lo-fi (soft hits, low energy) lands near the gentle end; a hard drop at the top."""
    hit = float(np.clip(ctx.onset_strength, 0.0, 1.0))
    return 0.55 * hit + 0.25 * min(1.0, ctx.energy * 1.6) + 0.20 * float(ctx.drive)


def _throw(st: dict, dr: int, dc: int, kind: str, ask: float, t: float, pitch: float | None = None) -> None:
    """Start a meteor (gentle, single) or a cluster, from the drifting radiant's side of the sky.

    With ``pitch`` (0 low .. 1 high, a melody note) it flies through a point that high in the sky.

    A meteor is a dict: head position and velocity in dots, brightness, ``size`` (1 a lead, under
    1 a fragment), head ``age`` and ``life``, its trail's ``fade`` time, and ``trail``: where the
    head has been, as [y, x, time] rows."""
    rng = st["rng"]
    rx = dc * (0.5 + 0.42 * math.cos(st["rad"]))
    ry = dr * (0.5 + 0.42 * math.sin(st["rad"] * 0.7))
    if pitch is None:
        aim = math.atan2(dr * 0.5 - ry, dc * 0.5 - rx) + float(rng.uniform(-0.5, 0.5))
    else:
        sky = dr * _SHOOT_RIDGE
        ry = min(ry, sky * 0.9)
        py = sky * (0.82 - 0.72 * pitch)
        px = dc * float(rng.uniform(0.3, 0.7))
        aim = math.atan2(py - ry, px - rx) if abs(py - ry) + abs(px - rx) > 4 else float(rng.uniform(-0.4, 0.4))
    sa, ca = math.sin(aim), math.cos(aim)
    ex, ey = _edge_entry(rx, ry, np.array([ca]), np.array([sa]), dr, dc)
    ex, ey = float(ex[0]), float(ey[0])
    (s0, s1), (b0, b1), life, fade, (f0, f1) = st["kinds"][kind]
    speed = math.hypot(dr, dc) * float(rng.uniform(s0, s1))
    bright = float(rng.uniform(b0, b1))
    if kind == "cluster":
        followers = int(round(f0 + (f1 - f0) * min(1.0, (ask - _SHOOT_CLUSTER) / (1 - _SHOOT_CLUSTER))))
    else:
        followers = int(rng.integers(f0, f1 + 1))

    def meteor(y, x, a, sp, b, sz, fd, lf, star=False):
        return {"y": y, "x": x, "vy": math.sin(a) * sp, "vx": math.cos(a) * sp, "bright": b,
                "size": sz, "age": 0.0, "life": lf, "fade": fd, "trail": [[y, x, t]],
                "star": star, "lit": None}

    # The rare one: its life is cut so it stops inside the sky, where its twinkle can be seen.
    star = float(rng.random()) < _SPARK_ODDS
    if star:
        across = min((dc - 1 - ex) / ca if ca > 1e-6 else (-ex / ca if ca < -1e-6 else math.inf),
                     (dr - 1 - ey) / sa if sa > 1e-6 else (-ey / sa if sa < -1e-6 else math.inf))
        if pitch is None:
            reach = across * float(rng.uniform(0.4, 0.7))
        else:
            reach = min(math.hypot(px - ex, py - ey) * float(rng.uniform(0.9, 1.2)), across * 0.85)
        sy, sx = int(ey + sa * reach), int(ex + ca * reach)
        star = (math.isfinite(reach) and reach >= 0.25 * math.hypot(dr, dc) and 2 <= sy < dr - 2 and 2 <= sx < dc - 2
                and not (st["scene"] and st["land"][min(dr - 1, sy + 3), sx]))
        if star:
            life, fade = reach / speed, fade * _SPARK_FADE

    mets = st["meteors"]
    mets.append(meteor(ey, ex, aim, speed, bright, 1.0, fade, life, star))
    # The fragments: just behind the lead and to its sides, a hair off its line, a little slower or
    # faster so the cluster loosens as it flies; smaller, dimmer, shorter trails.
    for _ in range(followers):
        back = float(rng.uniform(2.0, 16.0))
        side = float(rng.normal(0.0, 2.5))
        a = aim + float(rng.normal(0.0, 0.03))
        mets.append(meteor(ey - sa * back + ca * side, ex - ca * back - sa * side, a,
                           speed * float(rng.uniform(0.9, 1.03)),
                           bright * float(rng.uniform(0.40, 0.65)), float(rng.uniform(0.3, 0.6)),
                           fade * _SHOOT_FRAGMENT_FADE, life * float(rng.uniform(0.8, 1.0))))
    del mets[:-_SHOOT_MAX]


def _ink_segments(layer: np.ndarray, y0, x0, y1, x1, v) -> None:
    """Ink many straight segments at once, each at its own value, every dot along each."""
    if y0.size == 0:
        return
    dr, dc = layer.shape
    n = (np.maximum(np.abs(y1 - y0), np.abs(x1 - x0)) + 2).astype(np.int64)
    seg = np.repeat(np.arange(n.size), n)
    first = np.cumsum(n) - n
    f = (np.arange(int(n.sum())) - first[seg]) / np.maximum(n[seg] - 1, 1)
    ys = np.rint(y0[seg] + (y1 - y0)[seg] * f).astype(np.int32)
    xs = np.rint(x0[seg] + (x1 - x0)[seg] * f).astype(np.int32)
    ok = (ys >= 0) & (ys < dr) & (xs >= 0) & (xs < dc)
    if ok.any():
        np.maximum.at(layer, (ys[ok], xs[ok]), v[seg][ok].astype(np.float32))


def _twinkle(field: np.ndarray, y: int, x: int, u: float) -> None:
    """The rare meteor's end, ``u`` 0..1 through it: a four-point star that swells and shrinks a few times, smaller each time."""
    dr, dc = field.shape
    full = max(2.0, min(dr, dc) * _SPARK_REACH)
    r = full * math.sin(math.pi * u) ** 0.5 * (0.55 + 0.45 * math.cos(u * 2 * math.pi * _SPARK_BLINKS))
    n = int(r)
    for k in range(-n, n + 1):
        v = 1.0 - 0.7 * abs(k) / max(r, 1.0)
        for yy, xx, vv in ((y + k, x, v), (y, x + k, v), (y + k, x + k, v * 0.7), (y + k, x - k, v * 0.7)):
            if 0 <= yy < dr and 0 <= xx < dc and (yy == y or xx == x or abs(k) <= r * 0.45):
                field[yy, xx] = max(field[yy, xx], vv)


@mode("Shooting Star", group="cosmos",
      blurb="a night sky: slow meteors with long trails, a cluster of them on the big hits")
def shooting_star(ctx: Ctx):
    """A sky that is mostly empty, and a beat that puts something across it, unhurried."""
    return _shoot(ctx, "shooting_star", False)


@mode("Static Shooting Star", group="lofi", after="Lighthouse",
      blurb="a night sky over a ridge: every melody note sends a meteor across, the chord glows behind the hills")
def static_shooting_star(ctx: Ctx):
    """The scene: the sky stands over a ridge and the melody throws the meteors."""
    return _shoot(ctx, "static_shooting_star", True)


def _shoot(ctx: Ctx, key: str, scene: bool):
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 12 or dc < 16:
        return empty(ctx.w, ctx.h)
    st = ctx.scratch(key, lambda: _sky(dr, dc, scene))
    now = _shoot_advance(ctx, st)
    field = _shoot_heat(ctx, st, now)
    dots = field > _SHOOT_LIT
    codes = pack_braille(dots)
    cidx = _sky_colour(ctx, field)
    return codes, cidx


#: Floats in a ``static_shooting_star_gpu`` frame: the head, up to _SHOOT_MAX meteors of 12, the colour table.
GPU_HEAD = 16
GPU_METEOR = 12
GPU_FLOATS = GPU_HEAD + GPU_METEOR * _SHOOT_MAX + 17


def static_shooting_star_gpu(ctx: Ctx) -> np.ndarray | None:
    """Static Shooting Star for a GPU: see ``_shoot_gpu``."""
    return _shoot_gpu(ctx, "static_shooting_star", True)


def shooting_star_gpu(ctx: Ctx) -> np.ndarray | None:
    """Shooting Star for a GPU: the same shader with no ridge and no glow (see ``_shoot_gpu``)."""
    return _shoot_gpu(ctx, "shooting_star", False)


def _shoot_gpu(ctx: Ctx, key: str, scene: bool) -> np.ndarray | None:
    """A meteor sky for a GPU (the Android app): the music advanced exactly as for the dot
    picture, then the sky's moving parts as ``GPU_FLOATS`` float32. The shader draws the ridge, the
    glow and the stars from formulas and a hash, and each trail as a line: a meteor flies straight
    at one speed, so a point ``s`` dots behind its head was passed ``s / speed`` seconds before it.
    ``None`` when small.

    Head: design width and height in dots, time, the stars' lift, the ground's warmth, the glow's
    top row, how many meteors, the drive, 1 for the scene (a ridge, its glow) or 0, then 0s. A meteor: head row and column, the unit
    direction of travel (down, across), speed in dots a second, seconds since the head was
    there, the trail's length, its brightness (the rare one's 1.35 in it), its fade, the head's
    weight on the trail (head ** 0.3), flags (1 a lead, 2 the rare one, 4 flying, 8 twinkling),
    then the head's light when flying or how far through its twinkle. Then the colour table."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 12 or dc < 16:
        return None
    st = ctx.scratch(key, lambda: _sky(dr, dc, scene))
    now = st["gpu_now"] = _shoot_advance(ctx, st)
    t = now["t"]
    out = np.zeros(GPU_FLOATS, dtype=np.float64)
    drawn = now["drawn"][-_SHOOT_MAX:]
    out[:9] = (dc, dr, t, now["lift"], now["warm"], st["glow_top"], len(drawn), float(ctx.drive), 1.0 if scene else 0.0)
    for k, d in enumerate(drawn):
        m, tr = d["m"], d["tr"]
        sp = math.hypot(m["vx"], m["vy"]) or 1.0
        hy, hx, th = tr[-1]
        length = math.hypot(hy - tr[0, 0], hx - tr[0, 1]) if d["live"] and len(tr) >= 2 else 0.0
        flags = ((1 if m["size"] >= 1.0 else 0) | (2 if m["star"] else 0) | (4 if d["flying"] else 0)
                 | (8 if d["blinking"] else 0))
        last = (min(1.0, m["bright"] * d["head"] * 1.25) if d["flying"]
                else ((t - m["lit"]) / _SPARK_S if d["blinking"] else 0.0))
        out[GPU_HEAD + GPU_METEOR * k:GPU_HEAD + GPU_METEOR * (k + 1)] = (
            m["y"], m["x"], m["vy"] / sp, m["vx"] / sp, sp, t - th, length,
            m["bright"] * (0.55 + 0.35 * m["size"]) * (_SPARK_TRAIL if m["star"] else 1.0), m["fade"],
            d["head"] ** 0.3, flags, last)
    out[GPU_HEAD + GPU_METEOR * _SHOOT_MAX:] = contrast_ramp(ctx.palette, np.arange(17) / 16.0)
    return out.astype(np.float32)


def _shoot_advance(ctx: Ctx, st: dict) -> dict:
    """One frame of the music into the sky: what the scene hears, the stars' twinkle, the meteors
    thrown, flown and faded. The picture is not touched: the terminal's drawing (``_shoot_heat``)
    and the tablet's GPU (``static_shooting_star_gpu``) both start from what this returns: the
    swell, the sky's lift, the ground's warmth, and each meteor still to draw with its head's
    strength, its trail as points and values, and whether it flies or twinkles."""
    scene = st["scene"]
    dr, dc = st["land"].shape
    rng = st["rng"]
    dt = max(1e-4, ctx.dt)
    t = ctx.t

    # What the scene hears: the melody note, the chord under it, the beat of the bar.
    note, strength, swell = -1, 0.0, 0.0
    if scene:
        note, strength, chord = _hear(ctx, st)
        st["glow"] += (chord * (0.4 + 0.6 * st["loud"]) - st["glow"]) * (1.0 - math.exp(-dt / 0.8))
        if ctx.bar_confidence >= BAR_SURE and ctx.beat_in_bar is not None and ctx.beat_in_bar != st["beat"]:
            st["swell"] = 1.0 if ctx.beat_in_bar == 0 else max(st["swell"], 0.55)
        st["beat"] = ctx.beat_in_bar
        st["swell"] *= math.exp(-dt / _SHOOT_SWELL_S)
        swell = st["swell"] * st["loud"]

    lift = min(1.0, _sky_lift(ctx) + 0.2 * swell)
    tw = _star_twinkle(st, ctx)
    st["rad"] = (st["rad"] + dt * 0.035) % (2 * math.pi)

    # A melody note is a meteor: a high note crosses high, a low one skims the ridge.
    st["since"] += dt
    if note >= 0 and note != st["note"] and st["since"] >= _SHOOT_NOTE_GAP_S:
        st["since"] = 0.0
        _throw(st, dr, dc, "note", 0.0, t, pitch=(note + 0.5) / 12.0)
        st["meteors"][-1]["bright"] *= 0.8 + 0.2 * min(1.0, 0.4 * st["loud"] + strength)
        st["last"]["gentle"] = t
    st["note"] = note

    # What asks for a meteor: a hit, by how hard it asks; silence, now and then.
    last = st["last"]
    gaps = st["gaps"]
    if ctx.onsets:
        ask = _ask(ctx)
        soft = float(ctx.onset_strength) < _SHOOT_HAT
        if not soft and ask >= _SHOOT_CLUSTER and t - last["cluster"] >= gaps["cluster"]:
            _throw(st, dr, dc, "cluster", ask, t)
            last["cluster"] = last["single"] = last["gentle"] = t
        elif (not soft and ask >= _SHOOT_SINGLE and t - last["single"] >= gaps["single"]
              and t - last["cluster"] >= gaps["single"]):
            _throw(st, dr, dc, "single", ask, t)
            last["single"] = last["gentle"] = t
        elif ask >= _SHOOT_GENTLE and t - last["gentle"] >= gaps["gentle"]:
            _throw(st, dr, dc, "gentle", ask, t)
            last["gentle"] = t
    quiet = ctx.silent or ctx.energy < 0.04
    if quiet and t >= st["next_idle"] and not st["meteors"]:
        _throw(st, dr, dc, "gentle", 0.0, t)
        last["gentle"] = t
        st["next_idle"] = t + float(rng.uniform(*st["idle"]))
    elif not quiet:
        st["next_idle"] = max(st["next_idle"], t + st["idle"][0])

    # Fly. A head moves and adds where it is to its trail; each trail point fades on the meteor's
    # own time, so the old end goes first; a meteor is gone when its head is spent and its trail
    # has faded.
    keep, drawn = [], []
    for m in st["meteors"]:
        flying = m["age"] < m["life"] and -6 <= m["y"] <= dr + 6 and -6 <= m["x"] <= dc + 6
        if flying:
            m["y"] += m["vy"] * dt
            m["x"] += m["vx"] * dt
            m["age"] += dt
            m["trail"].append([m["y"], m["x"], t])
        elif m["star"] and m["lit"] is None:
            if m["age"] >= m["life"]:
                m["lit"] = t                                      # burnt out in the sky: the twinkle starts
            else:
                m["star"] = False                                 # it left the screen instead
        tr = np.asarray(m["trail"], dtype=np.float64)
        head = 1.0 if m["star"] else max(0.0, 1.0 - m["age"] / m["life"]) ** 0.5
        val = m["bright"] * (0.55 + 0.35 * m["size"]) * np.exp(-(t - tr[:, 2]) / m["fade"])
        if m["star"]:
            val = np.minimum(val * _SPARK_TRAIL, 1.0)
        live = val > _SHOOT_LIT
        if live.any():
            first = int(np.argmax(live))
            m["trail"] = m["trail"][max(0, first - 1):]
            tr, val = tr[max(0, first - 1):], val[max(0, first - 1):]
        blinking = m["lit"] is not None and t - m["lit"] < _SPARK_S
        if flying or live.any() or blinking:
            keep.append(m)
            drawn.append({"m": m, "flying": flying, "head": head, "tr": tr, "val": val,
                          "live": bool(live.any()), "blinking": blinking})
    st["meteors"] = keep
    return {"swell": swell, "lift": lift, "tw": tw, "warm": min(1.0, st["glow"] + 0.3 * swell),
            "drawn": drawn, "t": t}


def _shoot_heat(ctx: Ctx, st: dict, now: dict) -> np.ndarray:
    """The light of every dot: the stars, the meteors' heads, trails and twinkles, the ground."""
    dr, dc = st["land"].shape
    t = now["t"]
    field = np.zeros((dr, dc), dtype=np.float32)
    field[st["sy"], st["sx"]] = np.clip(st["mag"] * now["tw"] * now["lift"], 0.0, 1.0)
    segs = []
    for d in now["drawn"]:
        m, tr, val, head = d["m"], d["tr"], d["val"], d["head"]
        if d["live"] and len(tr) >= 2:
            v = val[1:] * head ** 0.3
            segs.append((tr[:-1, 0], tr[:-1, 1], tr[1:, 0], tr[1:, 1], v))
            wide = v > _SHOOT_WIDE
            if m["size"] >= 1.0 and wide.any():
                # the comet's body: the newest stretch again, one dot across
                sp = math.hypot(m["vx"], m["vy"]) or 1.0
                oy, ox = m["vx"] / sp, -m["vy"] / sp
                a, b = tr[:-1][wide], tr[1:][wide]
                segs.append((a[:, 0] + oy, a[:, 1] + ox, b[:, 0] + oy, b[:, 1] + ox, v[wide] * 0.9))
        if d["flying"]:
            hy, hx = int(round(m["y"])), int(round(m["x"]))
            if 0 <= hy < dr and 0 <= hx < dc:
                hv = min(1.0, m["bright"] * head * 1.25)
                field[hy, hx] = max(field[hy, hx], hv)
                if m["size"] >= 1.0 and hv > 0.5:
                    for oy, ox in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        gy, gx = hy + oy, hx + ox
                        if 0 <= gy < dr and 0 <= gx < dc:
                            field[gy, gx] = max(field[gy, gx], hv * 0.5)
        if d["blinking"]:
            _twinkle(field, int(round(m["y"])), int(round(m["x"])), (t - m["lit"]) / _SPARK_S)
    if segs:
        trail = np.zeros((dr, dc), dtype=np.float32)
        _ink_segments(trail, *(np.concatenate(c) for c in zip(*segs)))
        g = st["grain"]
        if g.shape != trail.shape:
            g = st["grain"] = noise((dr, dc), 919)
        thin = (trail < _SHOOT_SOLID) & (trail < _SHOOT_LIT + (_SHOOT_SOLID - _SHOOT_LIT) * g)
        trail[thin] = 0.0
        np.maximum(field, trail, out=field)

    if st["scene"]:
        # The ground: the chord's glow behind the ridge, thinning upward; the ridge hides what is
        # behind it and shows as one faint line.
        warm = now["warm"]
        if warm > 0.02:
            g = st["grain"]
            if g.shape != field.shape:
                g = st["grain"] = noise((dr, dc), 919)
            top = st["glow_top"]
            v = st["glow_shape"] * np.float32(0.75 * warm)
            band = field[top:]
            np.maximum(band, np.where(g[top:] < v, np.float32(0.1) + 0.5 * v, np.float32(0.0)), out=band)
        field[st["land"]] = 0.0
        field[st["rim"]] = 0.2 + 0.35 * warm
    return field


_CHART_DENSITY = 1.0 / 200.0

_EDGE_TAU = 9.0
_EDGE_CAP = 36

_CHART_BASE = 0.12
_CHART_ENERGY = 0.35
_CHART_ONSET = 1
_CHART_ONSET_HARD = 0.75

_CHART_FIGURE_EDGES = 6
_CHART_NEAREST = 3

_CHART_RAMP = 0.8


def _chart(dr: int, dc: int) -> dict:
    rng = np.random.default_rng(47)
    n = int(np.clip(dr * dc * _CHART_DENSITY, 30, 1200))
    return {
        "sy": rng.integers(0, dr, n),
        "sx": rng.integers(0, dc, n),
        "mag": rng.uniform(0.15, 1.0, n) ** 1.6,
        "tw": np.ones(n, dtype=np.float32),
        "tw_tick": -1,
        "edges": [],
        "tail": int(rng.integers(0, n)),
        "acc": 0.0,
        "fresh": True,
        "used": set(),
        "fig_edges": 0,
        "rng": rng,
    }


@mode("Constellations", group="cosmos",
      blurb="beats draw lines between fixed stars, then the figures fade")
def constellations(ctx: Ctx):
    """The music as a surveyor of the sky."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 12 or dc < 16:
        return empty(ctx.w, ctx.h)
    st = ctx.scratch("constellations", lambda: _chart(dr, dc))
    field = _chart_heat(ctx, st, _chart_advance(ctx, st))
    dots = field > 0.04
    codes = pack_braille(dots)
    cidx = _sky_colour(ctx, field)
    return codes, cidx


def _chart_advance(ctx: Ctx, st: dict) -> dict:
    """One frame of the music into the chart: the stars' twinkle and the sky's lift, the lines the
    beats and the level draw, the old ones dropped. Returns the stars' light and every line still
    up as (x0, y0, x1, y1, weight). The picture is not touched: the terminal's drawing
    (``_chart_heat``) and the tablet's GPU (``constellations_gpu``) both start from this."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    tw = _star_twinkle(st, ctx)
    lift = _sky_lift(ctx)
    shine = np.clip(st["mag"] * tw * lift, 0.0, 1.0)

    rate = (_CHART_BASE + _CHART_ENERGY * ctx.energy) * ctx.dt
    st["acc"] += rate
    marks = int(st["acc"])
    st["acc"] -= marks
    if ctx.onsets and ctx.onset_strength >= 0.5:
        marks += _CHART_ONSET + int(ctx.onset_strength >= _CHART_ONSET_HARD)
    if marks:
        sy, sx = st["sy"], st["sx"]
        reach = min(dr, dc) * 0.22
        rng = st["rng"]
        for stamp in range(marks):
            t = st["tail"]
            done = st["fig_edges"] >= _CHART_FIGURE_EDGES
            if t is not None and not done:
                dx = sx.astype(np.int32) - sx[t]
                dy = sy.astype(np.int32) - sy[t]
                d2 = dx * dx + dy * dy
                cand = np.flatnonzero(d2 <= reach * reach)
                cand = np.array([c for c in cand if c != t and c not in st["used"]], dtype=np.int64)
                if cand.size:
                    cand = cand[np.argsort(d2[cand])[:_CHART_NEAREST]]
                    k = int(rng.choice(cand))
                    s = max(0.55, float(np.clip(ctx.onset_strength, 0.0, 1.0)))
                    st["edges"].append([
                        float(sx[t]), float(sy[t]), float(sx[k]), float(sy[k]),
                        ctx.t, s, float(st["fresh"]),
                    ])
                    st["used"].add(k)
                    st["tail"] = k
                    st["fresh"] = False
                    st["fig_edges"] += 1
                    continue
            live = st["edges"]
            pick = int(rng.integers(0, sy.size))
            if live:
                ex = np.array([[e[0], e[1]] for e in live] + [[e[2], e[3]] for e in live])
                trial = rng.integers(0, sy.size, 12)
                far = [((ex[:, 0] - sx[i]) ** 2 + (ex[:, 1] - sy[i]) ** 2).min() for i in trial]
                pick = int(trial[int(np.argmax(far))])
            st["tail"] = pick
            st["used"] = {pick}
            st["fig_edges"] = 0
            st["fresh"] = True

    lines = []
    if st["edges"]:
        st["edges"] = [e for e in st["edges"] if ctx.t - e[4] < _EDGE_TAU]
        del st["edges"][:-_EDGE_CAP]
        for x0, y0, x1, y1, born, s, ramp in st["edges"]:
            age = ctx.t - born
            w = s * (1.0 - age / _EDGE_TAU) ** 1.3 * 0.85
            if ramp and age < _CHART_RAMP:
                w *= age / _CHART_RAMP
            lines.append((x0, y0, x1, y1, w))
    return {"shine": shine, "lines": lines}


def _chart_heat(ctx: Ctx, st: dict, now: dict) -> np.ndarray:
    """The light of every dot: the stars, then each line and its two stars a little brighter."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    field = np.zeros((dr, dc), dtype=np.float32)
    field[st["sy"], st["sx"]] = now["shine"]
    for x0, y0, x1, y1, w in now["lines"]:
        steps = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        ts = np.linspace(0.0, 1.0, steps)
        px = np.rint(x0 + (x1 - x0) * ts).astype(np.int32)
        py = np.rint(y0 + (y1 - y0) * ts).astype(np.int32)
        ok = (py >= 0) & (py < dr) & (px >= 0) & (px < dc)
        if ok.any():
            sel = (py[ok], px[ok])
            field[sel] = np.maximum(field[sel], w)
        for vy, vx in ((y0, x0), (y1, x1)):
            if 0 <= vy < dr and 0 <= vx < dc:
                field[int(vy), int(vx)] = max(field[int(vy), int(vx)], min(1.0, w + 0.20))
    return field


#: Floats in a ``constellations_gpu`` frame: the head, _EDGE_CAP lines of eight (two whole vec4s
#: for the shader: reading one float of a vec4 by a computed index is slow on Mali), the colours.
CHART_GPU_FLOATS = 16 + 8 * _EDGE_CAP + 17


def constellations_gpu(ctx: Ctx, thin: float = 1.0) -> np.ndarray | None:
    """Constellations for a GPU (the Android app): the music advanced exactly as for the dot
    picture, then ``CHART_GPU_FLOATS`` float32. The stars are where the lines meet, so they are not
    a hash: ``constellations_gpu_bytes`` sends which star owns each design dot once, and each star's
    light every frame. ``None`` when small.

    Head: design width and height, how many stars, how many lines, ``thin`` (lines that many times
    thinner, stars the root of it smaller: the tablet's GPU_THIN; 1 draws as the terminal does), 0s. A line: its two ends
    (column, row), its weight, three 0s. Then the colour for each sixteenth of light."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 12 or dc < 16:
        return None
    st = ctx.scratch("constellations", lambda: _chart(dr, dc))
    now = st["gpu_now"] = _chart_advance(ctx, st)
    out = np.zeros(CHART_GPU_FLOATS, dtype=np.float64)
    lines = now["lines"][-_EDGE_CAP:]
    out[:5] = (dc, dr, st["sy"].size, len(lines), max(1.0, float(thin)))
    for k, line in enumerate(lines):
        out[16 + 8 * k:21 + 8 * k] = line
    out[16 + 8 * _EDGE_CAP:] = contrast_ramp(ctx.palette, np.arange(17) / 16.0)
    return out.astype(np.float32)


def constellations_gpu_bytes(ctx: Ctx, town: bool) -> bytes:
    """After ``constellations_gpu``: every star's light this frame, a byte each; with ``town``, then
    which star each design dot holds, row by row from the top, 16 bits little end first (0 for
    none, else the star's number plus one; two stars on one dot: the later, as the drawing does)."""
    st = ctx.state.get(("constellations", ctx.w, ctx.h))
    if st is None or "gpu_now" not in st:
        return b""
    shine = np.clip(np.rint(st["gpu_now"]["shine"] * 255.0), 0, 255).astype(np.uint8)
    if not town:
        return shine.tobytes()
    dr, dc = ctx.dot_rows, ctx.dot_cols
    ids = np.zeros(dr * dc, np.uint16)
    ids[st["sy"] * dc + st["sx"]] = np.arange(1, st["sy"].size + 1, dtype=np.uint16)
    return shine.tobytes() + ids.astype("<u2").tobytes()


#: How long a trail lasts, and how many star gaps (along its ring) it may run. 2026-11-07 the
#: user asked for longer trails and a fuller screen: from 3.2 s and 0.95 gaps (trails never met,
#: 11% of dots lit on the acid track) to 7 s and 2.5 gaps (arcs run into each other along a ring,
#: 28%). A packed sky and then a disc of rings were tried the same day and set aside: the user
#: preferred this.
_TRAIL_TAU = 7.0

_TRAIL_FILL = 2.5

_TRAIL_SUBSTEPS = 8

_TRAIL_OMEGA = 0.055
_TRAIL_DRIVE = 0.12

_TRAIL_PULSE = 0.04
_TRAIL_BEAT = 0.02
_TRAIL_BEAT_MAX = 0.12
#: A kick's push to the spin, and its ceiling. Kept small (2026-11-05): at 0.35 a hit, up to 0.5
#: rad/s, the outer stars shot across the sky like meteors on every beat. The beat is shown in
#: light now (flare, and every ring's own band), not in speed.
_TRAIL_KICK = 0.08
_TRAIL_KICK_MAX = 0.12
#: Stars per dot of sky, spread evenly over the area, from close to the pole out past the
#: corners. Was one per ten dots of the outer circumference and leaning inward, which left the
#: middle and the edges empty.
_TRAIL_DENSITY = 1.0 / 190.0
_TRAIL_INNER = 0.04
#: How much a ring's own band moves its stars' brightness: bass at the pole, treble at the edge.
_TRAIL_BAND = 0.55
_TRAIL_BANDS = 12

_TRAIL_BLUR_BASE = 0.0
#: Motion blur on a fast spin. 3.5 with the longer trails smeared the outer rings into bands;
#: 1.2 keeps them lines.
_TRAIL_BLUR_GAIN = 1.2

_TRAIL_STAR_FROM_RADIUS = True


def _angular_gap(r: np.ndarray, th: np.ndarray) -> float:
    """Typical angular spacing between stars that share a radius, radians."""
    dr_ = np.abs(r[:, None] - r[None, :])
    dth = np.abs(th[:, None] - th[None, :])
    dth = np.minimum(dth, 2 * math.pi - dth)
    shell = (dr_ < 2.0) & (dth > 1e-9)
    dth = np.where(shell, dth, np.inf)
    near = dth.min(axis=1)
    near = near[np.isfinite(near)]
    return float(np.median(near)) if near.size else 2 * math.pi


def _exposure(dr: int, dc: int) -> dict:
    rng = np.random.default_rng(73)
    px = dc * 0.5
    py = dr * 0.5
    r_max = max(2.0, math.hypot(max(px, dc - 1 - px), max(py, dr - 1 - py)) * 1.02)
    n = int(np.clip(dr * dc * _TRAIL_DENSITY, 18, 900))
    r = np.sqrt(rng.uniform(_TRAIL_INNER ** 2, 1.0, n)) * r_max
    th = rng.uniform(0.0, 2 * math.pi, n)
    return {
        "r": r,
        "th": th,
        "gap": _angular_gap(r, th),
        "mag": rng.uniform(0.30, 1.0, n) ** 2.5,
        "pole_x": px,
        "pole_y": py,
        "r_max": float(r.max()),
        "band": np.minimum((r / max(float(r.max()), 1e-6) * _TRAIL_BANDS).astype(np.int32), _TRAIL_BANDS - 1),
        "acc": np.zeros((dr, dc), dtype=np.float32),
        "kick": 0.0,
        "flare": 0.0,
        "tau": _TRAIL_TAU,
        "beat": 0.0,
        "rng": rng,
    }


@mode("Star Trails", group="cosmos",
      blurb="a long exposure: the sky turns, and the arcs it leaves are the show")
def star_trails(ctx: Ctx):
    """Astrophotography as a visualiser."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 12 or dc < 16:
        return empty(ctx.w, ctx.h)
    st = ctx.scratch("star_trails", lambda: _exposure(dr, dc))
    acc, dots = _trails_heat(ctx, st, _trails_advance(ctx, st))
    codes = pack_braille(dots)
    cidx = _sky_colour(ctx, acc)
    return codes, cidx


def _trails_advance(ctx: Ctx, st: dict) -> dict:
    """One frame of the music into the sky's turn: the kick, the flare and the beat, the spin, how
    far the sky turns this frame, the blur and the exposure's fade, each star's light. The picture
    (the exposure) is not touched: the terminal's drawing (``_trails_heat``) and the tablet's GPU
    (``star_trails_gpu``) both start from what this returns."""
    if ctx.onsets:
        st["kick"] = min(_TRAIL_KICK_MAX, st["kick"] + _TRAIL_KICK * float(ctx.onset_strength))
        st["flare"] = min(1.0, st["flare"] + float(ctx.onset_strength))
        st["beat"] = min(_TRAIL_BEAT_MAX, st["beat"] + _TRAIL_BEAT * (0.5 + ctx.drive))
    st["flare"] *= math.exp(-ctx.dt / 0.30)
    st["kick"] *= math.exp(-ctx.dt / 1.10)
    st["beat"] *= math.exp(-ctx.dt / 1.60)

    omega = (_TRAIL_OMEGA + _TRAIL_DRIVE * ctx.drive
             + _TRAIL_PULSE * ctx.pulse + st["kick"] + st["beat"])
    dth = omega * ctx.dt
    st["th"] -= dth
    st["turned"] = st.get("turned", 0.0) + dth

    blur = min(1.0, (_TRAIL_BLUR_BASE + _TRAIL_BLUR_GAIN
                     * max(0.0, omega - _TRAIL_OMEGA)) * ctx.dt)
    tau = min(_TRAIL_TAU, _TRAIL_FILL * st["gap"] / max(omega, 1e-6))
    st["tau"] = tau
    lift = _sky_lift(ctx)
    level = ctx.display_bands(_TRAIL_BANDS).astype(np.float32)
    return {"dth": dth, "blur": blur, "tau": tau, "lift": lift, "level": level, "flare": st["flare"]}


def _trails_heat(ctx: Ctx, st: dict, now: dict) -> tuple[np.ndarray, np.ndarray]:
    """The exposure: blurred and faded by this frame, then each star's newest stretch of arc added;
    the pole a fixed light. Returns the exposure and the dots lit."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    acc = _blur_merge(st["acc"], now["blur"])
    acc *= math.exp(-ctx.dt / now["tau"])
    np.clip(acc, 0.0, 1.0, out=acc)
    lift, dth = now["lift"], now["dth"]

    nsub = int(np.clip(math.ceil(dth * st["r_max"]), 1, _TRAIL_SUBSTEPS))
    steps = 1.0 - np.arange(nsub, dtype=np.float32) / nsub
    th = st["th"][None, :] + dth * steps[:, None]
    cx = st["pole_x"] + st["r"][None, :] * np.cos(th)
    cy = st["pole_y"] + st["r"][None, :] * np.sin(th)
    px = np.rint(cx).astype(np.int32).ravel()
    py = np.rint(cy).astype(np.int32).ravel()
    level = now["level"][st["band"]]
    shine = st["mag"] * ((1.0 - _TRAIL_BAND) * (0.60 + 0.40 * lift) + _TRAIL_BAND * (0.35 + 0.65 * level))
    val = np.broadcast_to(
        shine + 0.35 * now["flare"] * st["mag"],
        (nsub, st["mag"].size)).ravel()
    ok = (py >= 0) & (py < dr) & (px >= 0) & (px < dc)
    if ok.any():
        np.maximum.at(acc, (py[ok], px[ok]), np.clip(val[ok], 0.0, 1.0))

    pole_val = 0.75 + 0.25 * lift
    ix, iy = int(st["pole_x"]), int(st["pole_y"])
    dots = acc > 0.07
    if 0 <= iy < dr and 0 <= ix < dc:
        dots[iy, ix] = True
        acc[iy, ix] = max(acc[iy, ix], pole_val)
    return acc, dots


#: Floats in a ``star_trails_gpu`` frame: the head, the bands, the colour table.
TRAILS_GPU_HEAD = 16
TRAILS_GPU_FLOATS = TRAILS_GPU_HEAD + _TRAIL_BANDS + 4 + 17


def star_trails_gpu(ctx: Ctx) -> np.ndarray | None:
    """Star Trails for a GPU (the Android app): the music advanced exactly as for the dot picture,
    then ``TRAILS_GPU_FLOATS`` float32. The GPU keeps the exposure itself, at the screen's own
    detail: each frame it fades and blurs it and draws every star's newest stretch of arc into it.
    The stars go once (``star_trails_gpu_bytes``). ``None`` when small.

    Head: design width and height, the pole's column and row, how far the sky has turned in all,
    how far this frame, the blur, the fade's time, the frame's length, the lift, the flare, how many
    stars, 0s. Then the 12 bands, four 0s, and the colour for each sixteenth of light."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 12 or dc < 16:
        return None
    st = ctx.scratch("star_trails", lambda: _exposure(dr, dc))
    now = st["gpu_now"] = _trails_advance(ctx, st)
    head = [dc, dr, st["pole_x"], st["pole_y"], st["turned"], now["dth"], now["blur"], now["tau"],
            max(ctx.dt, 0.0), now["lift"], now["flare"], st["r"].size, 0.0, 0.0, 0.0, 0.0]
    lut = contrast_ramp(ctx.palette, np.arange(17) / 16.0)
    return np.concatenate([np.asarray(head, dtype=np.float64), now["level"], np.zeros(4), lut]).astype(np.float32)


def star_trails_gpu_bytes(ctx: Ctx, town: bool) -> bytes:
    """After ``star_trails_gpu``, with ``town``: every star as four float32 (its radius in dots, its
    angle before any turn, its magnitude, its band), little end first. Nothing on other frames."""
    st = ctx.state.get(("star_trails", ctx.w, ctx.h))
    if not town or st is None:
        return b""
    th0 = st["th"] + st.get("turned", 0.0)
    stars = np.stack([st["r"], th0, st["mag"], st["band"].astype(np.float64)], axis=1)
    return stars.astype("<f4").tobytes()


_NOVA_DENSITY = 1.0 / 300.0

_NOVA_FLASH_S = 0.30
_NOVA_SHELL_S = 5.5
_NOVA_LIFE_S = 12.0

_NOVA_STRENGTH = 0.66
_NOVA_ODDS = 0.75


def _night(dr: int, dc: int) -> dict:
    rng = np.random.default_rng(101)
    n = int(np.clip(dr * dc * _NOVA_DENSITY, 24, 900))
    ang = rng.uniform(0.0, math.pi)
    cy, cx = dr / 2.0, dc / 2.0
    yy, xx = np.mgrid[0:dr, 0:dc].astype(np.float32)
    dperp = np.abs((xx - cx) * math.sin(ang) - (yy - cy) * math.cos(ang))
    sigma = 0.055 * min(dr, dc) + 1.5
    band = np.exp(-(dperp * dperp) / (2.0 * sigma * sigma))
    grain = noise((dr, dc), 556) < 0.18
    band = np.where(grain, band * (0.35 + 0.65 * noise((dr, dc), 555)), 0.0)
    band = (band * 0.11).astype(np.float32)
    return {
        "sy": rng.integers(0, dr, n),
        "sx": rng.integers(0, dc, n),
        "mag": rng.uniform(0.15, 1.0, n) ** 2.2,
        "tw": np.ones(n, dtype=np.float32),
        "tw_tick": -1,
        "band": band, "band_ang": ang,
        "next": float(rng.uniform(25.0, 40.0)),
        "ev": None,
        "rng": rng,
    }


@mode("Supernova", group="cosmos",
      blurb="a mostly dark sky, waiting for the one hit worth a catastrophe")
def supernova(ctx: Ctx):
    """One event, and everything else waits."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 12 or dc < 16:
        return empty(ctx.w, ctx.h)
    st = ctx.scratch("supernova", lambda: _night(dr, dc))
    field = _nova_heat(ctx, st, _nova_advance(ctx, st))
    dots = field > 0.04
    codes = pack_braille(dots)
    cidx = _sky_colour(ctx, field)
    return codes, cidx


def _nova_advance(ctx: Ctx, st: dict) -> dict:
    """One frame of the music into the night: the stars' twinkle, the sky's lift, and the event, which
    the due time or one hard enough hit starts. The picture is not touched: the terminal's drawing
    (``_nova_heat``) and the tablet's GPU (``supernova_gpu``) both start from what this returns."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    tw = _star_twinkle(st, ctx)
    lift = _sky_lift(ctx)
    ev = st["ev"]
    hard = float(np.clip(ctx.onset_strength, 0.0, 1.0))
    if ev is None:
        due = ctx.t >= st["next"]
        asked = bool(ctx.onsets) and hard >= _NOVA_STRENGTH             and st["rng"].random() < _NOVA_ODDS
        if due or asked:
            cy0 = dr * float(st["rng"].uniform(0.18, 0.82))
            cx0 = dc * float(st["rng"].uniform(0.18, 0.82))
            yy, xx = np.mgrid[0:dr, 0:dc].astype(np.float32)
            dy, dx = yy - cy0, xx - cx0
            ev = {
                "t0": ctx.t,
                "s": max(hard, 0.55 + 0.25 * float(st["rng"].random())),
                "cy": cy0, "cx": cx0,
                "dy": dy, "dx": dx,
                "dist": np.sqrt(dx * dx + dy * dy),
                "gate": noise((dr, dc), int(ctx.t * 1000.0) & 0xFFFF) < 0.72,
            }
            st["ev"] = ev
            st["next"] = ctx.t + st["rng"].uniform(25.0, 45.0)                 * max(0.35, 1.35 - ctx.drive - 0.35 * ctx.pulse)
    if ev is not None and ctx.t - ev["t0"] > _NOVA_LIFE_S:
        st["ev"] = ev = None
    return {"tw": tw, "lift": lift, "ev": ev, "t": ctx.t}


def _nova_heat(ctx: Ctx, st: dict, now: dict) -> np.ndarray:
    """The light of every dot: the faint band of the galaxy, the stars, and the event: a flash with
    four spikes, a shell thrown out, the remnant."""
    field = np.where(st["band"] > 0.04, st["band"], np.float32(0.0))
    field[st["sy"], st["sx"]] = np.clip(st["mag"] * now["tw"] * now["lift"], 0.0, 1.0)
    ev = now["ev"]
    if ev is not None:
        age = now["t"] - ev["t0"]
        s, dist = ev["s"], ev["dist"]
        f = max(0.0, 1.0 - age / _NOVA_FLASH_S) if age < _NOVA_FLASH_S else 0.0
        if f > 0.0:
            core = dist <= 1.5 + 11.0 * (age / _NOVA_FLASH_S)
            field[core] = np.maximum(field[core], min(1.0, (0.85 + 0.15 * s)))
            span = ctx.dot_cols * 0.09 * f
            spike_h = (np.abs(ev["dx"]) < span) & (np.abs(ev["dy"]) < 0.9)
            spike_v = (np.abs(ev["dy"]) < span) & (np.abs(ev["dx"]) < 0.9)
            both = spike_h | spike_v
            field[both] = np.maximum(field[both], 0.70 * f * (0.6 + 0.4 * s))
            np.minimum(field + 0.10 * f, 1.0, out=field)
        if age < _NOVA_SHELL_S:
            frac = age / _NOVA_SHELL_S
            radius = 0.085 * min(ctx.dot_rows, ctx.dot_cols) * age
            width = max(1.1, 2.6 * (1.0 - frac))
            ring = np.abs(dist - radius) <= width
            val = s * (1.0 - frac) ** 1.4 * 0.95
            sel = ring & ev["gate"]
            field[sel] = np.maximum(field[sel], val)
        glow = 0.9 * math.exp(-age / 6.0) * s
        if glow > 0.04:
            remnant = dist <= 2.2
            field[remnant] = np.maximum(field[remnant], glow)
    return field


#: Floats in a ``supernova_gpu`` frame: the head, the colour table.
NOVA_GPU_FLOATS = 16 + 17


def supernova_gpu(ctx: Ctx) -> np.ndarray | None:
    """Supernova for a GPU (the Android app): the music advanced exactly as for the dot picture,
    then ``NOVA_GPU_FLOATS`` float32; the shader draws the galaxy's band, the stars (a hash), the
    flash, the shell and the remnant at the screen's own detail. ``None`` when small.

    Head: design width and height, time, the stars' lift, the drive, the band's angle and width,
    1 while an event runs, its age, strength, column and row, the seed of its shell's gaps, 0s.
    Then the colour for each sixteenth of light."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 12 or dc < 16:
        return None
    st = ctx.scratch("supernova", lambda: _night(dr, dc))
    now = st["gpu_now"] = _nova_advance(ctx, st)
    ev = now["ev"]
    head = [dc, dr, now["t"], now["lift"], float(ctx.drive), st["band_ang"], 0.055 * min(dr, dc) + 1.5,
            0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
    if ev is not None:
        head[7:13] = (1.0, now["t"] - ev["t0"], ev["s"], ev["cx"], ev["cy"], float(int(ev["t0"] * 1000.0) & 0xFFFF))
    lut = contrast_ramp(ctx.palette, np.arange(17) / 16.0)
    return np.concatenate([np.asarray(head, dtype=np.float64), lut]).astype(np.float32)
