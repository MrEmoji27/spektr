"""The wild family: four modes as wild as Crosscurrent, without the tunnel, each playing the drums its own way."""
from __future__ import annotations

import math

import numpy as np

from ..render import cell_max, pack_braille
from . import Ctx, empty, mode
from ._shared import wild_beat
from .conductor import conduct as _conduct


def _plane(ctx: Ctx) -> dict:
    """The dot grid as a flat plane: ``y`` runs -1..1 down the frame, ``x`` the same scale across, so a unit is the same length both ways."""
    dr, dc = ctx.dot_rows, ctx.dot_cols

    def build():
        half = dr / 2
        y = ((np.arange(dr, dtype=np.float32) - half + 0.5) / half)[:, None]
        x = ((np.arange(dc, dtype=np.float32) - dc / 2 + 0.5) / half)[None, :]
        return {"x": np.broadcast_to(x, (dr, dc)).copy(),
                "y": np.broadcast_to(y, (dr, dc)).copy(), "aspect": dc / dr}

    return ctx.scratch("wild_plane", build)


def _decay(value: float, dt: float, tau: float) -> float:
    return value * math.exp(-dt / tau)


_RT_LINES = 7.0

_RT_ANGLE = 0.55

_RT_WIDTH = 0.11

_RT_SHOCK_SPEED = 2.4
_RT_SHOCK_LIFE = 0.7
_RT_SHOCK_BEND = 0.32
_RT_SHOCKS = 6

_RT_SURGE_S = 0.18


def _riptide_advance(ctx: Ctx, p: dict):
    """One frame of the drums into the currents: each current's surge and run, the kick, the hat,
    the downbeat's cross, a snare's shockwave from alternate sides. Returns (state, the conductor's
    reading). The terminal's drawing and the tablet's GPU (``riptide_gpu``) both start from this."""
    x, y = p["x"], p["y"]
    st = ctx.scratch("riptide", lambda: {
        "a": 0.0, "b": 0.0, "va": 0.0, "vb": 0.0, "kick": 0.0, "hat": 0.0, "cross": 0.0,
        "shocks": [], "side": 1.0,
    })
    m = _conduct(ctx, st)
    dt = max(ctx.dt, 0.0)
    flow = dt / m.beat_s * 0.25 * (0.25 + m.intensity) if not ctx.silent else 0.0

    st["va"] += 1.6 * m.kick * (0.5 + m.intensity)
    st["vb"] += 0.7 * m.hat * (0.5 + m.intensity)
    st["a"] += flow + st["va"] * dt
    st["b"] += flow + st["vb"] * dt
    st["va"] = _decay(st["va"], dt, _RT_SURGE_S)
    st["vb"] = _decay(st["vb"], dt, _RT_SURGE_S)
    st["kick"] = max(_decay(st["kick"], dt, 0.15), m.kick)
    st["hat"] = max(_decay(st["hat"], dt, 0.1), m.hat)
    st["cross"] = _decay(st["cross"], dt, 0.2)
    if m.down or m.drop:
        st["cross"] = 1.0
    if m.snare or m.drop:
        st["side"] = -st["side"]
        ox = float(st["side"]) * p["aspect"] * 0.55
        r = np.hypot(x - np.float32(ox), y)
        amp = 1.5 if m.drop else m.snare * (0.6 + 0.6 * m.intensity)
        st["shocks"] = (st["shocks"] + [(r, ctx.t, amp, ox)])[-_RT_SHOCKS:]

    return st, m


#: Floats in a ``riptide_gpu`` frame: the head, _RT_SHOCKS shocks of four, the colour table.
RIPTIDE_GPU_FLOATS = 16 + 4 * _RT_SHOCKS + 17


def riptide_gpu(ctx: Ctx):
    """Riptide for a GPU (the Android app): the drums advanced exactly as for the dots, then
    ``RIPTIDE_GPU_FLOATS`` float32; the shader draws both currents' lines and the shocks' bends per
    pixel at the screen's own detail. Head: design width and height, each current's run, the wave's
    height, the two waves' phases, the lines' width, the cross, the sixteenth, kick, hat, intensity,
    pulse, how many shocks, 0. A shock: its centre's x, its front's radius, its bend, 0."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 8 or dc < 8:
        return None
    p = _plane(ctx)
    st, m = _riptide_advance(ctx, p)
    live = []
    for shock in st["shocks"]:
        age = ctx.t - shock[1]
        if age > _RT_SHOCK_LIFE:
            continue
        live.append((float(shock[3]) if len(shock) > 3 else 0.0, age * _RT_SHOCK_SPEED,
                     shock[2] * _RT_SHOCK_BEND * (1.0 - age / _RT_SHOCK_LIFE)))
    st["shocks"] = [sh for sh in st["shocks"] if ctx.t - sh[1] <= _RT_SHOCK_LIFE]
    out = np.zeros(RIPTIDE_GPU_FLOATS, dtype=np.float64)
    out[:15] = (dc, dr, st["a"], st["b"], 0.04 + 0.3 * m.intensity + 0.05 * m.pulse * m.intensity,
                ctx.t * 1.3, -ctx.t * 1.1, 0.7 * _RT_WIDTH * (0.75 + 0.5 * m.intensity), st["cross"],
                float(m.sixteenth), st["kick"], st["hat"], float(m.intensity), float(m.pulse), len(live))
    for k, sh in enumerate(live[:_RT_SHOCKS]):
        out[16 + 4 * k:19 + 4 * k] = sh
    out[16 + 4 * _RT_SHOCKS:] = ctx.ramp(np.arange(17, dtype=np.float32) / 16.0)
    return out.astype(np.float32)


@mode("Riptide", group="wild", after="Boot",
      blurb="two currents of wave lines sweeping across each other: the kick drives one, the hats the other, the snare bends them all")
def riptide(ctx: Ctx):
    """Two currents of wave lines running against each other, played by the drums."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 8 or dc < 8:
        return empty(ctx.w, ctx.h)
    p = _plane(ctx)
    x, y = p["x"], p["y"]

    def build():
        ca, sa = math.cos(_RT_ANGLE), math.sin(_RT_ANGLE)
        va, vb = -x * sa + y * ca, x * sa + y * ca
        return {"ua": x * ca + y * sa, "ub": x * ca - y * sa, "va": va, "vb": vb,
                "sa": np.sin(va * 3.1), "ca": np.cos(va * 3.1),
                "sb": np.sin(vb * 2.7), "cb": np.cos(vb * 2.7),
                "x1": x[0].copy(), "y1": y[:, 0].copy(),
                "t1": np.empty_like(x), "t2": np.empty_like(x), "t3": np.empty_like(x)}

    geo = ctx.scratch("riptide_geo", build)
    st, m = _riptide_advance(ctx, p)
    wave = np.float32(0.04 + 0.3 * m.intensity + 0.05 * m.pulse * m.intensity)
    bend = np.zeros_like(x)
    live = []
    for shock in st["shocks"]:
        r, born, amp = shock[:3]
        age = ctx.t - born
        if age > _RT_SHOCK_LIFE:
            continue
        live.append(shock)
        front = age * _RT_SHOCK_SPEED
        fade = amp * _RT_SHOCK_BEND * (1.0 - age / _RT_SHOCK_LIFE)
        # The ridge is zero more than 0.2 from the front: work it out in the ring's box only.
        ox = float(shock[3]) if len(shock) > 3 else 0.0
        reach = front + 0.25
        cols = np.flatnonzero(np.abs(geo["x1"] - ox) <= reach)
        rows = np.flatnonzero(np.abs(geo["y1"]) <= reach)
        if not cols.size or not rows.size:
            continue
        box = (slice(int(rows[0]), int(rows[-1]) + 1), slice(int(cols[0]), int(cols[-1]) + 1))
        ridge = np.float32(1.0) - np.abs(r[box] - np.float32(front)) * np.float32(1 / 0.2)
        np.maximum(ridge, 0.0, out=ridge)
        bend[box] += np.float32(fade) * ridge
    st["shocks"] = live

    spacing = _RT_LINES / 2.0
    pa, pb = ctx.t * 1.3, -ctx.t * 1.1
    # The same arithmetic in the same order as before, in buffers kept for the size.
    t1, t2, t3 = geo["t1"], geo["t2"], geo["t3"]
    np.multiply(geo["sa"], np.float32(math.cos(pa)), out=t1)
    np.multiply(geo["ca"], np.float32(math.sin(pa)), out=t2)
    t1 += t2                                     # sin_a
    t1 *= wave
    np.add(geo["ua"], t1, out=t1)
    t1 += bend
    t1 *= np.float32(spacing)
    t1 -= np.float32(st["a"])                    # ua
    np.rint(t1, out=t2)
    np.subtract(t1, t2, out=t1)
    da = np.abs(t1, out=t1)
    np.multiply(geo["sb"], np.float32(math.cos(pb)), out=t2)
    np.multiply(geo["cb"], np.float32(math.sin(pb)), out=t3)
    t2 += t3                                     # sin_b
    t2 *= wave
    np.add(geo["ub"], t2, out=t2)
    t2 -= bend
    t2 *= np.float32(spacing)
    t2 += np.float32(st["b"])                    # ub
    np.rint(t2, out=t3)
    np.subtract(t2, t3, out=t2)
    db = np.abs(t2, out=t2)
    width = 0.7 * _RT_WIDTH * (0.75 + 0.5 * m.intensity)
    on_a, on_b = da < width, db < width
    if st["cross"] > 0.3:
        step = m.sixteenth
        sa = geo["va"] * np.float32(5.0) + np.float32(step * 0.37)
        sb = geo["vb"] * np.float32(5.0) + np.float32(step * 0.61)
        on_a &= sa - np.floor(sa) > 0.3
        on_b &= sb - np.floor(sb) > 0.3
    dots = on_a | on_b
    heat = on_a.astype(np.float32)
    heat *= np.float32(0.12 + 0.3 * m.intensity + 0.35 * st["kick"])
    np.maximum(heat, on_b * np.float32(0.38 + 0.25 * m.intensity + 0.3 * st["hat"] + 0.12 * m.pulse), out=heat)
    heat[on_a & on_b] = np.float32(0.82 + 0.1 * st["cross"] + 0.08 * m.pulse)
    return pack_braille(dots), ctx.ramp(cell_max(heat))


_TS_N = 520

_TS_EYE = 0.55

_TS_TRAIL = 0.09

_TS_BEAT_TRADE = 12
_TS_DOWN_TRADE = 36

_TS_FLING_MAX = 3.5

#: The loop: at this tempo or faster the two storms join into one figure-eight, the infinity sign,
#: and below the second they let go. The gap keeps a song near one tempo from flickering it.
_TS_LOOP_ON_BPM = 124.0
_TS_LOOP_OFF_BPM = 114.0

#: Seconds to join, and the longer, gentler seconds to break apart.
_TS_LOOP_JOIN = 1.2
_TS_LOOP_PART = 2.5

#: The loop's tips reach this many eye distances out; its lobes are fattened by this.
_TS_LOOP_REACH = 1.75
_TS_LOOP_FAT = 1.3


def _ts_lemniscate(t, a: float):
    """The figure-eight at ``t`` (Bernoulli's lemniscate, fattened): the right lobe for cos t > 0,
    the left for cos t < 0, crossing at the middle when t is a right angle. Returns x, y and the
    curve's normal: smooth all the way round, so it points into the right lobe and out of the
    left (a ribbon on a figure-eight has to cross itself)."""
    s, c = np.sin(t), np.cos(t)
    q = 1.0 + s * s
    x = a * c / q
    y = a * s * c / q * (0.9 * _TS_LOOP_FAT)
    # The tangent, by hand: d/dt of each.
    dx = a * (-s * q - c * 2 * s * c) / (q * q)
    dy = a * ((c * c - s * s) * q - s * c * 2 * s * c) / (q * q) * (0.9 * _TS_LOOP_FAT)
    n = np.hypot(dx, dy) + 1e-9
    return x, y, -dy / n, dx / n


def _ts_reach(eye: float) -> float:
    """The loop's half-width: its tips ``_TS_LOOP_REACH`` eye distances out, but never so wide that
    the fattened lobes leave the screen top and bottom (the plane runs -1 to 1 down)."""
    return min(_TS_LOOP_REACH * eye, 0.78 / (0.9 * _TS_LOOP_FAT * 0.354))


def _ts_t_of(th, side):
    """The place on the loop of a particle at angle ``th`` on its storm: on that storm's own lobe.
    The right lobe's half-turn of t is its storm's whole turn, so t is half the storm's angle."""
    th = np.asarray(th, dtype=np.float64)
    wr = np.mod(th + np.pi, 2 * np.pi) - np.pi
    wl = np.mod(th, 2 * np.pi) - np.pi
    return np.where(side == 1, wr / 2, np.pi - wl / 2)


def _ts_place(st: dict, eye: float, back: float = 0.0):
    """Where every particle is, ``back`` seconds ago: on its storm, or, as far as the loop has
    formed, on the figure-eight. Both are worked out from the same state, so the terminal's dots and
    the tablet's streaks agree."""
    side, rad, th = st["side"], st["rad"], st["th"]
    spin = st["spin"][side]
    if back:
        th = th - back * spin * 0.35 / (rad + 0.12)
        rad = np.maximum(rad - st["rv"] * back, 0.02)
    if back:
        cx = np.where(side == 0, -eye, eye)
        px, py = cx + rad * np.cos(th), rad * np.sin(th) * 0.9
    else:
        # The storms as they always were, to the bit: float32, as the terminal's pictures expect.
        cx = np.where(side == 0, -eye, eye).astype(np.float32)
        px, py = cx + rad * np.cos(th), rad * np.sin(th) * np.float32(0.9)
    w = st.get("loop", 0.0)
    if w <= 0.0:
        return px, py
    w = w * w * (3.0 - 2.0 * w)
    # Riding the loop, t runs on its own; joining or letting go it follows the storm, lobe for lobe.
    t = st["lt"] + back * st["lw"] if st.get("riding") else _ts_t_of(th, side)
    lx, ly, nx, ny = _ts_lemniscate(t, _ts_reach(eye))
    # The ribbon keeps its lane along the smooth normal, and a beat's fling throws particles
    # outward from their lobe. Both narrow to nothing at the crossing, like the sign's own waist:
    # there outward turns round, and a particle circling one lobe turns a corner from one arm of
    # the X to the other, which a lane off the middle would make a hop.
    c = np.cos(t)
    waist = np.minimum(1.0, np.abs(c) / 0.35)
    off = (st["band"] + 0.6 * (rad - st["rest"]) * np.where(c > 0, -1.0, 1.0)) * waist
    lx, ly = lx + nx * off, ly + ny * off
    return px + (lx - px) * w, py + (ly - py) * w


def _storm_advance(ctx: Ctx, p: dict):
    """One frame of the beat into the storms: the whirl, each eye's spin, a beat's fling and the
    streams traded across the middle, every particle moved, its light. Returns (state, the
    particles' side, place in the plane, light and spin). The terminal's drawing (into its trail)
    and the tablet's GPU (``twin_storms_gpu``) both start from this."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    aspect = p["aspect"]

    def seed():
        rng = np.random.default_rng(5)
        reach = max(0.12, min(0.95, _TS_EYE * aspect * 0.95))    # a very tall, narrow window: one thin ring
        rest = rng.uniform(0.12, reach, _TS_N).astype(np.float32)
        return {
            "rng": rng, "rest": rest, "rad": rest.copy(),
            "th": rng.uniform(0, 2 * np.pi, _TS_N).astype(np.float32),
            "rv": np.zeros(_TS_N, np.float32),
            "side": (np.arange(_TS_N) % 2).astype(np.int8),
            "spin": np.array([1.0, -1.0]), "trail": np.zeros((dr, dc), np.float32),
            "flash": np.zeros(2), "middle": 0.0, "whirl": 0.0,
            # The loop: how far it has formed (0 two storms, 1 one figure-eight), whether the tempo
            # wants it, each particle's place along it and speed, and its place across the ribbon.
            "loop": 0.0, "looped": False, "riding": False, "lt": np.zeros(_TS_N), "lw": np.zeros(_TS_N),
            "band": ((rest - rest.mean()) * 0.4).astype(np.float64),
        }

    st = ctx.scratch("twin_storms", seed)
    m = _conduct(ctx, st)
    dt = max(ctx.dt, 0.0)
    rng = st["rng"]
    side, rad = st["side"], st["rad"]

    eye = _TS_EYE * aspect
    # The family's beat (``wild_beat``): 1.0 on the bar's first beat, 0.8 on the others.
    hit = 0.0 if ctx.silent else wild_beat(ctx)[0]
    beat = hit > 0.0
    big = 1.6 if hit >= 1.0 else 1.0
    st["whirl"] = max(_decay(st.get("whirl", 0.0), dt, 0.2 * m.beat_s), big if beat else 0.0)
    # The resting spin follows the section, not the tempo: tied to the tempo, a fast song was a
    # blur that looked the same all song (2026-11-28).
    speed = 0.0 if ctx.silent else 0.7 * (0.5 + 0.7 * m.intensity) * (1.0 + 5.0 * st["whirl"])
    target = np.array([speed, -speed])
    if beat:
        st["spin"] = target.copy()
    st["spin"] += (target - st["spin"]) * (1.0 - math.exp(-dt / 0.08))
    st["flash"] *= math.exp(-dt / 0.15)
    st["middle"] = _decay(st["middle"], dt, 0.18)

    if beat:
        room = np.maximum(0.0, _TS_FLING_MAX - st["rv"])
        out = np.clip((rad - st["rest"]) / (0.6 * eye), 0.0, 1.0)
        push = big * rng.uniform(0.5, 1.3, _TS_N) * (1.0 - out)
        st["rv"] += np.minimum(room, push).astype(np.float32)
        st["flash"][:] = 1.0
        facing = np.cos(st["th"]) * np.where(side == 0, 1.0, -1.0) > 0.8
        pool = np.flatnonzero(facing & (rad > eye * 0.4))
        swaps = _TS_DOWN_TRADE if hit >= 1.0 else _TS_BEAT_TRADE
        # Joined, the loop itself carries every particle across the middle: no trading, until
        # the loop has mostly let go (a trade on it would leap the whole figure-eight).
        if pool.size and not st["looped"] and st["loop"] < 0.3:
            pick = rng.choice(pool, min(swaps, pool.size), replace=False)
            side[pick] = 1 - side[pick]
            st["th"][pick] += np.float32(np.pi)
        st["middle"] = big

    spin = st["spin"][side].astype(np.float32)
    st["th"] += np.float32(dt) * spin * np.float32(0.35) / (rad + np.float32(0.12))
    st["rv"] += (st["rest"] - rad) * np.float32(10.0 * dt)
    st["rv"] *= np.float32(math.exp(-dt / 0.3))
    rad += st["rv"] * np.float32(dt)
    np.maximum(rad, 0.02, out=rad)

    _ts_loop(ctx, st, eye, dt)
    px, py = _ts_place(st, eye)
    side = st["side"]
    st["px"], st["py"] = px, py

    flash = st["flash"][side].astype(np.float32)
    loud = 0.0 if ctx.silent else min(1.0, float(ctx.energy) * 1.5)
    # Nearly as bright as each other, a shade apart: at 0.22 against 0.45 the left storm all but
    # vanished on the dimmed home screen (2026-11-25).
    heat = np.where(side == 0, 0.38 + 0.2 * loud, 0.45 + 0.2 * loud).astype(np.float32)
    heat += np.float32(0.4) * flash
    middle = np.abs(px) < 0.12 * aspect
    heat = np.where(middle, np.float32(0.7 + 0.3 * min(1.0, st["middle"])), heat)
    heat += np.float32(0.15) * np.minimum(np.abs(st["rv"]), 1.0)
    return st, {"side": side, "px": px, "py": py, "heat": heat, "spin": spin}


def _ts_loop(ctx: Ctx, st: dict, eye: float, dt: float) -> None:
    """The infinity loop. A fast tempo (``_TS_LOOP_ON_BPM`` or more) pulls the two storms into
    one figure-eight over ``_TS_LOOP_JOIN`` seconds: each particle starts along it from where it is
    on its storm, and rides it at the storm's own spin, so a beat still whips the loop round and a
    fling still throws the ribbon wide. A slower one (under ``_TS_LOOP_OFF_BPM``) lets go over the
    longer ``_TS_LOOP_PART``: the particles keep flowing while the storms take them back."""
    bpm = 0.0 if ctx.silent else float(ctx.tempo_bpm or 0.0)
    side, th = st["side"], st["th"]
    if bpm >= _TS_LOOP_ON_BPM:
        want = True
    elif bpm < _TS_LOOP_OFF_BPM:
        want = False
    else:
        want = st["looped"]
    st["looped"] = want
    if st["loop"] <= 0.0 and not want:
        return
    tau = _TS_LOOP_JOIN if want else _TS_LOOP_PART
    st["loop"] += ((1.0 if want else 0.0) - st["loop"]) * (1.0 - math.exp(-dt / tau))
    if not want and st["loop"] < 0.002:
        st["loop"] = 0.0
        st["riding"] = False
        return
    # Along the loop at the storm's spin. t runs down: the right lobe turns clockwise and the left
    # anticlockwise, the way the storms do, so the join is seamless.
    k = np.arange(_TS_N)
    lw = abs(float(st["spin"][0])) * 0.35 / (0.35 * eye + 0.12) * 0.5 * (0.85 + 0.3 * ((k * 0.618) % 1.0))
    st["lw"] = lw
    # Only a loop fully formed carries particles from lobe to lobe. Joining or letting go, each
    # stays on its own storm's lobe: blended halfway between a lobe and the other storm it would
    # sit in the middle, and a cloud of them did on the tablet (2026-11-25).
    riding = want and st["loop"] > 0.98
    if riding and not st["riding"]:
        st["lt"] = _ts_t_of(th, side)
    st["riding"] = riding
    if riding:
        # The storms follow the loop, so when the tempo drops each particle lets go from where it
        # really is, on the storm of the lobe it was riding.
        st["lt"] = st["lt"] - lw * dt
        t = st["lt"]
        right = np.cos(t) > 0
        side[:] = np.where(right, 1, 0)
        th[:] = np.where(right, 2 * t, 3 * np.pi - 2 * t).astype(np.float32)


def twin_storms_gpu(ctx: Ctx):
    """Twin Storms for a GPU (the Android app), on the points path (``_points``): the beat advanced
    exactly as for the dots, then every particle as a streak back along its orbit (about 0.12 s of
    it, fading to nothing), the terminal's short trail without keeping a picture.
    ``twin_storms_gpu_bytes`` hands over the bytes. ``None`` when small."""
    from ._points import points_frame

    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 8 or dc < 8:
        return None
    p = _plane(ctx)
    st, now = _storm_advance(ctx, p)
    back = 0.12
    px0, py0 = _ts_place(st, _TS_EYE * p["aspect"], back)
    to_col = lambda v: v * (dr / 2) + dc / 2 - 0.5
    to_row = lambda v: v * (dr / 2) + dr / 2 - 0.5
    heat = np.minimum(now["heat"], 1.0)
    lines = np.stack([to_col(now["px"]), to_row(now["py"]), heat, to_col(px0), to_row(py0),
                      np.zeros(heat.size)], axis=1)
    pts = np.stack([to_col(now["px"]), to_row(now["py"]), heat, np.zeros(heat.size)], axis=1)
    lut = ctx.ramp(np.arange(17, dtype=np.float32) / 16.0)
    vals, st["gpu_bytes"] = points_frame(dc, dr, lut, 0.12, 0, (), points=pts, lines=lines)
    return vals


def twin_storms_gpu_bytes(ctx: Ctx, town: bool) -> bytes:
    """After ``twin_storms_gpu``: this frame's particles and streaks."""
    st = ctx.state.get(("twin_storms", ctx.w, ctx.h))
    return b"" if st is None else st.get("gpu_bytes", b"")


@mode("Twin Storms", group="wild", after="Riptide",
      blurb="two whirlpools spinning opposite ways, flung wide and whipped round on every beat, trading streams across the middle; a fast song joins them into one infinity loop")
def twin_storms(ctx: Ctx):
    """Two whirlpools spinning against each other, thrown wide and whipped round on every beat."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 8 or dc < 8:
        return empty(ctx.w, ctx.h)
    p = _plane(ctx)

    st, now = _storm_advance(ctx, p)
    px, py, heat = now["px"], now["py"], now["heat"]
    dt = max(ctx.dt, 0.0)
    st["trail"] *= np.float32(math.exp(-dt / _TS_TRAIL))
    col = np.round(px * (dr / 2) + dc / 2 - 0.5).astype(np.int32)
    row = np.round(py * (dr / 2) + dr / 2 - 0.5).astype(np.int32)
    ok = (row >= 0) & (row < dr) & (col >= 0) & (col < dc)
    np.maximum.at(st["trail"], (row[ok], col[ok]), np.minimum(heat[ok], 1.0))

    trail = st["trail"]
    return pack_braille(trail > 0.12), ctx.ramp(cell_max(trail))


_AS_ARCS = 7

_AS_FLOOR = 0.07

_AS_GLOW = 0.07

_AS_FORK_S = 0.25

_AS_BOLT_S = 0.22

_AS_PARTS = {"kick": (0, 1), "snare": (2, 3, 4), "hat": (5, 6)}
#: An arc's light is mostly its strike's flash; a band's loudness alone leaves a faint arc only
#: when loud (AS_RESIDUAL x level). Unstruck arcs ease toward their next shape over AS_CRAWL_S.
#: Before (2026-12-01): every arc drawn every frame at 0.22 or
#: more, its shape held for half a bar then swapped, so the lightning hung still like neon (71 % of
#: frames unchanged on acid) and jumped.
_AS_RESIDUAL = 0.35
_AS_FLASH = 0.8
_AS_CRAWL_S = 0.15


def _arc_path(rng, dc: int, base: float, reach: float) -> np.ndarray:
    """A jagged path across ``dc`` columns, pinned to ``base`` at both ends."""
    walk = np.cumsum(rng.normal(0.0, 1.0, dc))
    walk -= np.linspace(0.0, walk[-1], dc)
    peak = max(float(np.abs(walk).max()), 1e-6)
    return base + walk / peak * reach


def _raster(path: np.ndarray, dr: int, rows: np.ndarray) -> np.ndarray:
    """The dots of a path drawn as a connected line, one column at a time."""
    y = np.clip(np.round(path), 0, dr - 1)
    nxt = np.concatenate((y[1:], y[-1:]))
    lo, hi = np.minimum(y, nxt), np.maximum(y, nxt)
    return (rows >= lo[None, :]) & (rows <= hi[None, :])


def _fork(rng, path: np.ndarray, dr: int, dc: int, down: float | None, t: float):
    x0 = int(rng.integers(0, dc))
    n = int(rng.integers(dr // 4, dr // 2 + 2))
    xs = x0 + np.cumsum(rng.integers(-2, 3, n) + rng.choice((-1, 1)))
    way = down if down is not None else float(rng.choice((-1.0, 1.0)))
    ys = float(path[x0]) + np.arange(1, n + 1) * way
    return ys, xs, t


@mode("Arc Storm", group="wild", after="Twin Storms",
      blurb="lightning across the screen: the kick strikes the low arcs, the snare the middle, the hats the top, a bolt on every bar")
def arc_storm(ctx: Ctx):
    """Lightning across the screen, an arc for each slice of the spectrum, struck by the drums."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 8 or dc < 8:
        return empty(ctx.w, ctx.h)
    st = ctx.scratch("arc_storm", lambda: {
        "glow": np.zeros((dr, dc), np.float32), "paths": [None] * _AS_ARCS,
        "flare": np.zeros(_AS_ARCS), "forks": [], "bolts": [], "step": -1, "aims": [None] * _AS_ARCS,
        "rng": np.random.default_rng(11),
        "rows": np.arange(dr, dtype=np.float64)[:, None],
    })
    m = _conduct(ctx, st)
    dt = max(ctx.dt, 0.0)
    rng, glow = st["rng"], st["glow"]
    glow *= np.float32(math.exp(-dt / _AS_GLOW))
    st["flare"] *= math.exp(-dt / 0.12)

    struck = set()
    # The family's beat strikes the low arcs (``wild_beat``: 1.0 on the bar's first beat, 0.8 on
    # the others).
    on_beat = 0.0 if ctx.silent else wild_beat(ctx)[0]
    for drum, s in (("kick", max(m.kick, on_beat)), ("snare", m.snare), ("hat", m.hat)):
        if s:
            for k in _AS_PARTS[drum]:
                st["flare"][k] = max(st["flare"][k], s)
                struck.add(k)
    if m.drop:
        st["flare"][:] = 1.0
        struck.update(range(_AS_ARCS))
    # Arcs nobody struck hold their shape for half a bar (a whole bar when calm): on 8ths a fast
    # song reshaped all seven every 190 ms whatever it played, and the strikes drowned (2026-11-28).
    # With no tempo the steps are the clock's eighths of a second, not 16ths: keep jumping there.
    if ctx.tempo_bpm > 0.0:
        grid = 8 if m.intensity > 0.5 else 16
    else:
        grid = 2 if m.intensity > 0.5 else 4
    step = m.sixteenth // grid
    regrid = step != st["step"]
    st["step"] = step

    gap = dr / (_AS_ARCS + 1)
    floor = _AS_FLOOR + 0.04 * (1.0 - m.intensity)
    for k in range(_AS_ARCS):
        lv = 0.0 if ctx.silent else ctx.range(k / _AS_ARCS, (k + 1) / _AS_ARCS)
        flare = float(st["flare"][k])
        if lv < floor and flare < 0.2:
            st["paths"][k] = None
            continue
        if k in struck or regrid or st["paths"][k] is None:
            base = dr - gap * (k + 1)
            reach = gap * (0.25 + 1.0 * lv + 0.8 * flare) * (0.6 + 0.6 * m.intensity)
            st["aims"][k] = _arc_path(rng, dc, base, reach)
            if k in struck or st["paths"][k] is None:
                st["paths"][k] = st["aims"][k].copy()        # a strike snaps to its new shape
        if st["aims"][k] is not None and st["paths"][k] is not None:
            # Unstruck, an arc crawls toward its next shape instead of holding still, then jumping.
            st["paths"][k] += (st["aims"][k] - st["paths"][k]) * (1.0 - math.exp(-dt / _AS_CRAWL_S))
        heat = np.float32(min(1.0, _AS_RESIDUAL * lv + _AS_FLASH * flare))
        line = _raster(st["paths"][k], dr, st["rows"])
        np.maximum(glow, np.where(line, heat, np.float32(0.0)), out=glow)
        if k in struck and rng.random() < 0.4 + 0.6 * flare:
            way = 1.0 if k in _AS_PARTS["kick"] else -1.0 if k in _AS_PARTS["hat"] else None
            st["forks"].append(_fork(rng, st["paths"][k], dr, dc, way, ctx.t))

    if (m.down and m.section in ("groove", "peak")) or m.drop:
        x0 = int(((m.bar * 0.381966) % 1.0) * (dc - 8)) + 4
        n = dr
        xs = x0 + np.cumsum(rng.integers(-2, 3, n))
        st["bolts"].append((np.arange(n, dtype=np.float64), xs, ctx.t))

    live = []
    for ys, xs, born in st["forks"]:
        age = ctx.t - born
        if age > _AS_FORK_S:
            continue
        live.append((ys, xs, born))
        r = np.round(ys).astype(np.int32)
        c = xs.astype(np.int32)
        ok = (r >= 0) & (r < dr) & (c >= 0) & (c < dc)
        glow[r[ok], c[ok]] = np.maximum(glow[r[ok], c[ok]],
                                        np.float32(1.0 - 0.6 * age / _AS_FORK_S))
    st["forks"] = live[-24:]
    bolts = []
    for ys, xs, born in st["bolts"]:
        age = ctx.t - born
        if age > _AS_BOLT_S:
            continue
        bolts.append((ys, xs, born))
        r = ys.astype(np.int32)
        for wide in (0, 1):
            c = np.clip(xs + wide, 0, dc - 1).astype(np.int32)
            glow[r, c] = np.maximum(glow[r, c], np.float32(1.0 - 0.5 * age / _AS_BOLT_S))
    st["bolts"] = bolts[-4:]
    return pack_braille(glow > 0.1), ctx.ramp(cell_max(glow))


_SH_ACROSS, _SH_DOWN = 7, 4

_SH_BLAST = 1.6
_SH_SPRING = 28.0
_SH_DAMP = 5.0

_SH_CRACKS = 7
_SH_CRACK_S = 0.35
_SH_BUILD_HOLD = 4.0


def _pane(dr: int, dc: int) -> dict:
    """The pane cut into shards: each dot's shard, and the dots each draws."""
    rng = np.random.default_rng(17)
    gy, gx = np.mgrid[0:_SH_DOWN, 0:_SH_ACROSS]
    sy = ((gy + 0.5 + rng.uniform(-0.35, 0.35, gy.shape)) * dr / _SH_DOWN).ravel()
    sx = ((gx + 0.5 + rng.uniform(-0.35, 0.35, gx.shape)) * dc / _SH_ACROSS).ravel()
    rows = np.arange(dr, dtype=np.float32)[:, None]
    cols = np.arange(dc, dtype=np.float32)[None, :]
    best = np.full((dr, dc), np.inf, np.float32)
    label = np.zeros((dr, dc), np.int32)
    for i in range(sy.size):
        d = (rows - sy[i]) ** 2 + (cols - sx[i]) ** 2
        closer = d < best
        best[closer] = d[closer]
        label[closer] = i
    edge = np.zeros((dr, dc), bool)
    edge[:, :-1] |= label[:, :-1] != label[:, 1:]
    edge[:-1, :] |= label[:-1, :] != label[1:, :]
    ey, ex = np.nonzero(edge)
    iy, ix = np.nonzero(~edge & ((rows % 2 == 0) & (cols % 2 == 0)))
    return {
        "sy": sy, "sx": sx, "ey": ey, "ex": ex, "el": label[ey, ex],
        "iy": iy, "ix": ix, "il": label[iy, ix],
        "grain": rng.random(iy.size).astype(np.float32),
        "order": np.argsort(np.argsort(sx)),
    }


def _splat(field, ys, xs, value, dr, dc):
    r = np.round(ys).astype(np.int32)
    c = np.round(xs).astype(np.int32)
    ok = (r >= 0) & (r < dr) & (c >= 0) & (c < dc)
    v = value[ok] if np.ndim(value) else value
    field[r[ok], c[ok]] = np.maximum(field[r[ok], c[ok]], v)


def _blast(st: dict, pane: dict, hy: float, hx: float, s: float, dr: int) -> np.ndarray:
    dy, dx = pane["sy"] - hy, pane["sx"] - hx
    d = np.hypot(dy, dx) + 1e-6
    push = s * _SH_BLAST * dr * np.exp(-d / (0.45 * dr))
    st["vel"][:, 0] += push * dy / d * 6.0
    st["vel"][:, 1] += push * dx / d * 6.0
    return d


@mode("Shatter", group="wild", after="Arc Storm",
      blurb="a pane of glass in shards: the kick blows it apart, the snare cracks it, the hats glint, and the drop breaks it")
def shatter(ctx: Ctx):
    """A pane of glass in shards, broken by the kick, cracked by the snare, smashed by the drop."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 8 or dc < 8:
        return empty(ctx.w, ctx.h)
    pane = ctx.scratch("shatter_pane", lambda: _pane(dr, dc))
    k = pane["sy"].size
    st = ctx.scratch("shatter", lambda: {
        "off": np.zeros((k, 2)), "vel": np.zeros((k, 2)), "glow": np.zeros(k),
        "cracks": [], "side": 1.0, "rng": np.random.default_rng(23),
    })
    m = _conduct(ctx, st)
    dt = max(ctx.dt, 0.0)
    rng = st["rng"]
    damp = _SH_DAMP * (2.5 if m.section == "break" else 1.0)
    st["vel"] += (-st["off"] * _SH_SPRING - st["vel"] * damp) * dt
    st["off"] += st["vel"] * dt
    st["glow"] *= math.exp(-dt / 0.2)
    hold = _SH_CRACK_S * (_SH_BUILD_HOLD if m.section == "build" else 1.0)

    def crack(hy, hx, s):
        return [(hy, hx, float(a), ctx.t, s, np.cumsum(rng.normal(0.0, 0.35, dr)).astype(np.float32))
                for a in rng.uniform(0, 2 * np.pi, _SH_CRACKS)]

    if m.drop:
        d = _blast(st, pane, dr * 0.5, dc * 0.5, 2.2, dr)
        st["glow"] = np.maximum(st["glow"], np.exp(-d / (0.8 * dr)))
        st["cracks"] = crack(dr * 0.5, dc * 0.5, 1.0)
    elif m.kick:
        hx = dc * (0.5 + float(rng.uniform(-0.08, 0.08)))
        d = _blast(st, pane, dr * 0.78, hx, m.kick * (0.6 + 0.6 * m.intensity), dr)
        st["glow"] = np.maximum(st["glow"], m.kick * np.exp(-d / (0.35 * dr)))
    if m.snare:
        st["side"] = -st["side"]
        hy, hx = dr * float(rng.uniform(0.3, 0.5)), dc * (0.5 + 0.28 * float(st["side"]))
        d = _blast(st, pane, hy, hx, 0.25 * m.snare, dr)
        st["glow"] = np.maximum(st["glow"], 0.7 * m.snare * np.exp(-d / (0.25 * dr)))
        st["cracks"] = (st["cracks"] + crack(hy, hx, m.snare))[-8 * _SH_CRACKS:]
    if m.hat:
        lit = rng.choice(k, 3, replace=False)
        st["glow"][lit] = np.maximum(st["glow"][lit], 0.6 * m.hat)
        _blast(st, pane, dr * 0.5, dc * float(rng.uniform(0.2, 0.8)), 0.05 * m.hat, dr)
    if m.beat and not (m.kick or m.drop) and not ctx.silent:
        _blast(st, pane, dr * 0.9, dc * 0.5, 0.12 + 0.25 * m.intensity, dr)
    if m.down and m.section == "peak":
        out = np.stack((pane["sy"] - dr / 2, pane["sx"] - dc / 2), axis=1)
        st["vel"] += out * 0.9

    bands = np.asarray(ctx.display_bands(k), np.float32)
    level = np.zeros(k, np.float32) if ctx.silent else bands[pane["order"]] * np.float32(0.5 + 0.7 * m.intensity)
    field = np.zeros((dr, dc), np.float32)
    oy, ox = st["off"][:, 0], st["off"][:, 1]

    il = pane["il"]
    fill = pane["grain"] < level[il] * 1.3
    _splat(field, pane["iy"][fill] + oy[il[fill]], pane["ix"][fill] + ox[il[fill]],
           (0.14 + 0.55 * level[il[fill]] + 0.4 * st["glow"][il[fill]]).astype(np.float32), dr, dc)
    el = pane["el"]
    _splat(field, pane["ey"] + oy[el], pane["ex"] + ox[el],
           (0.42 + 0.18 * m.intensity + 0.45 * st["glow"][el]).astype(np.float32), dr, dc)

    live = []
    for one in st["cracks"]:
        hy, hx, a, born, amp, jag = one
        age = ctx.t - born
        if age > hold:
            continue
        live.append(one)
        n = min(jag.size, int(dr * (0.3 + 0.5 * amp) * min(1.0, age / 0.08)))
        if n < 2:
            continue
        steps = np.arange(n, dtype=np.float32)
        wobble = jag[:n]
        ys = hy + steps * math.sin(a) + wobble * math.cos(a)
        xs = hx + steps * math.cos(a) * 2.0 - wobble * math.sin(a)
        _splat(field, ys, xs, np.float32(1.0 - 0.5 * age / hold), dr, dc)
    st["cracks"] = live
    return pack_braille(field > 0.1), ctx.ramp(cell_max(field))
