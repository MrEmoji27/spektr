"""The wild family: four modes as wild as Crosscurrent, without the tunnel, each playing the drums its own way."""
from __future__ import annotations

import math
from types import SimpleNamespace

import numpy as np

from ..render import cell_max, pack_braille
from . import Ctx, empty, led_wall, mode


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


_INTENSITY = {"calm": 0.2, "build": 0.4, "groove": 0.65, "peak": 1.0, "break": 0.12}
_INTENSITY_S = 0.6
_DRUM = 0.2


def _conduct(ctx: Ctx, st: dict) -> SimpleNamespace:
    """What the music is doing this frame: which drum hit, the beat and the bar, and how far into the song it is."""
    c = st.get("conductor")
    if c is None:
        c = st["conductor"] = {**led_wall._state(), "beat_n": 0, "intensity": None,
                               "was": "calm", "since_hit": 9.0}
        heard = 0.0 if ctx.silent else float(ctx.energy)
        c["slow"] = c["fast"] = heard
    dt = max(ctx.dt, 0.0)
    phase, bar_beat, beat_s = led_wall.clock(ctx, c)
    beat = c["beats"] != c["beat_n"]
    c["beat_n"] = c["beats"]
    section = led_wall.section_of(ctx, c)
    drop = c["was"] == "build" and section in ("groove", "peak")
    c["was"] = section
    target = _INTENSITY[section]
    if section == "build":
        target += 0.45 * min(1.0, c["build_t"] / led_wall.BUILD_S)
    if ctx.silent:
        target = 0.0
    else:
        target = 0.7 * target + 0.3 * min(1.0, float(ctx.energy) * 1.6)
    if c["intensity"] is None:
        c["intensity"] = target
    c["intensity"] += (target - c["intensity"]) * (1.0 - math.exp(-dt / _INTENSITY_S))
    kick = snare = hat = 0.0
    c["since_hit"] += dt
    if ctx.onsets and not ctx.silent:
        strength = min(1.0, max(0.3, float(ctx.onset_strength)))
        drums = ctx.drums or {}
        which = max(("kick", "snare", "hat"), key=lambda k: float(drums.get(k, 0.0)))
        if which == "snare" and float(drums.get("snare", 0.0)) > _DRUM:
            snare = strength
        elif which == "hat" and float(drums.get("hat", 0.0)) > _DRUM:
            hat = strength
        else:
            kick = strength
        c["since_hit"] = 0.0
    if ctx.tempo_bpm > 0.0:
        pulse = (1.0 - phase) ** 2
    else:
        pulse = math.exp(-c["since_hit"] / 0.25)
    return SimpleNamespace(kick=kick, snare=snare, hat=hat, beat=beat, down=beat and bar_beat == 0,
                           phase=phase, bar_beat=bar_beat, beat_s=beat_s, pulse=pulse,
                           intensity=c["intensity"], section=section, drop=drop, bar=c["bar"],
                           sixteenth=c["beats"] * 4 + int(phase * 4) if ctx.tempo_bpm > 0.0 else int(ctx.t * 8))


_RT_LINES = 7.0

_RT_ANGLE = 0.55

_RT_WIDTH = 0.11

_RT_SHOCK_SPEED = 2.4
_RT_SHOCK_LIFE = 0.7
_RT_SHOCK_BEND = 0.32
_RT_SHOCKS = 6

_RT_SURGE_S = 0.18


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
                "sb": np.sin(vb * 2.7), "cb": np.cos(vb * 2.7)}

    geo = ctx.scratch("riptide_geo", build)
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
        st["shocks"] = (st["shocks"] + [(r, ctx.t, amp)])[-_RT_SHOCKS:]

    wave = np.float32(0.04 + 0.3 * m.intensity + 0.05 * m.pulse * m.intensity)
    bend = np.zeros_like(x)
    live = []
    for shock in st["shocks"]:
        r, born, amp = shock
        age = ctx.t - born
        if age > _RT_SHOCK_LIFE:
            continue
        live.append(shock)
        front = age * _RT_SHOCK_SPEED
        fade = amp * _RT_SHOCK_BEND * (1.0 - age / _RT_SHOCK_LIFE)
        ridge = np.float32(1.0) - np.abs(r - np.float32(front)) * np.float32(1 / 0.2)
        np.maximum(ridge, 0.0, out=ridge)
        bend += np.float32(fade) * ridge
    st["shocks"] = live

    spacing = _RT_LINES / 2.0
    pa, pb = ctx.t * 1.3, -ctx.t * 1.1
    sin_a = geo["sa"] * np.float32(math.cos(pa)) + geo["ca"] * np.float32(math.sin(pa))
    sin_b = geo["sb"] * np.float32(math.cos(pb)) + geo["cb"] * np.float32(math.sin(pb))
    ua = (geo["ua"] + wave * sin_a + bend) * np.float32(spacing) - np.float32(st["a"])
    ub = (geo["ub"] + wave * sin_b - bend) * np.float32(spacing) + np.float32(st["b"])
    da = ua - np.rint(ua)
    np.abs(da, out=da)
    db = ub - np.rint(ub)
    np.abs(db, out=db)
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
_TS_CLOSE = 0.42

_TS_TRAIL = 0.09

_TS_HAT_TRADE = 8
_TS_DOWN_TRADE = 40

_TS_FLING_MAX = 3.5
_TS_SPIN_MAX = 1.8


@mode("Twin Storms", group="wild", after="Riptide",
      blurb="two whirlpools spinning opposite ways: the kick throws one, the snare the other, the hats send sparks between them")
def twin_storms(ctx: Ctx):
    """Two whirlpools spinning against each other, drawing closer as the song builds."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 8 or dc < 8:
        return empty(ctx.w, ctx.h)
    p = _plane(ctx)
    aspect = p["aspect"]

    def seed():
        rng = np.random.default_rng(5)
        reach = min(0.95, _TS_EYE * aspect * 0.95)
        rest = rng.uniform(0.12, reach, _TS_N).astype(np.float32)
        return {
            "rng": rng, "rest": rest, "rad": rest.copy(),
            "th": rng.uniform(0, 2 * np.pi, _TS_N).astype(np.float32),
            "rv": np.zeros(_TS_N, np.float32),
            "side": (np.arange(_TS_N) % 2).astype(np.int8),
            "spin": np.array([1.0, -1.0]), "trail": np.zeros((dr, dc), np.float32),
            "flash": np.zeros(2), "middle": 0.0, "eye": _TS_EYE,
        }

    st = ctx.scratch("twin_storms", seed)
    m = _conduct(ctx, st)
    dt = max(ctx.dt, 0.0)
    rng = st["rng"]
    side, rad = st["side"], st["rad"]

    tempo = 0.5 / m.beat_s
    speed = 0.0 if ctx.silent else (1.0 + 7.0 * m.intensity) * tempo
    target = np.array([speed, -speed])
    st["spin"] += (target - st["spin"]) * (1.0 - math.exp(-dt / 0.3))
    st["flash"] *= math.exp(-dt / 0.12)
    st["middle"] = _decay(st["middle"], dt, 0.15)
    want_eye = _TS_EYE - (_TS_EYE - _TS_CLOSE) * m.intensity
    st["eye"] += (want_eye - st["eye"]) * (1.0 - math.exp(-dt / 1.5))
    eye = st["eye"] * aspect

    for which, s in ((0, m.kick + (1.0 if m.drop else 0.0)), (1, m.snare + (1.0 if m.drop else 0.0))):
        if s:
            mine = side == which
            room = np.maximum(0.0, _TS_FLING_MAX - st["rv"][mine])
            out = np.clip((rad[mine] - st["rest"][mine]) / (0.6 * eye), 0.0, 1.0)
            push = min(1.5, s) * rng.uniform(2.0, 4.5, int(mine.sum())) * (1.0 - out)
            st["rv"][mine] += np.minimum(room, push).astype(np.float32)
            st["spin"][which] = float(np.clip(st["spin"][which] * (1.0 + 0.4 * min(1.0, s)),
                                              -_TS_SPIN_MAX * (abs(speed) + 1.0), _TS_SPIN_MAX * (abs(speed) + 1.0)))
            st["flash"][which] = 1.0

    facing = np.cos(st["th"]) * np.where(side == 0, 1.0, -1.0) > 0.85
    swaps = (_TS_HAT_TRADE if m.hat else 0) + (_TS_DOWN_TRADE if m.down or m.drop else 0)
    if swaps:
        pool = np.flatnonzero(facing & (rad > eye * 0.5))
        if pool.size:
            pick = rng.choice(pool, min(swaps, pool.size), replace=False)
            side[pick] = 1 - side[pick]
            st["th"][pick] += np.float32(np.pi)
            st["middle"] = max(st["middle"], 1.0 if swaps >= _TS_DOWN_TRADE else 0.6)

    spin = st["spin"][side].astype(np.float32)
    st["th"] += np.float32(dt) * spin * np.float32(0.35) / (rad + np.float32(0.12))
    st["rv"] += (st["rest"] - rad) * np.float32(10.0 * dt)
    st["rv"] *= np.float32(math.exp(-dt / 0.3))
    rad += st["rv"] * np.float32(dt)
    np.maximum(rad, 0.02, out=rad)

    cx = np.where(side == 0, -eye, eye).astype(np.float32)
    px = cx + rad * np.cos(st["th"])
    py = rad * np.sin(st["th"]) * np.float32(0.9)

    st["trail"] *= np.float32(math.exp(-dt / _TS_TRAIL))
    col = np.round(px * (dr / 2) + dc / 2 - 0.5).astype(np.int32)
    row = np.round(py * (dr / 2) + dr / 2 - 0.5).astype(np.int32)
    ok = (row >= 0) & (row < dr) & (col >= 0) & (col < dc)
    flash = st["flash"][side].astype(np.float32)
    heat = np.where(side == 0, 0.28 + 0.3 * m.intensity, 0.5 + 0.25 * m.intensity).astype(np.float32)
    heat += np.float32(0.4) * flash
    middle = np.abs(px) < 0.12 * aspect
    heat = np.where(middle, np.float32(0.7 + 0.3 * st["middle"]), heat)
    heat += np.float32(0.15) * np.minimum(np.abs(st["rv"]), 1.0)
    np.maximum.at(st["trail"], (row[ok], col[ok]), np.minimum(heat[ok], 1.0))

    trail = st["trail"]
    return pack_braille(trail > 0.12), ctx.ramp(cell_max(trail))


_AS_ARCS = 7

_AS_FLOOR = 0.07

_AS_GLOW = 0.07

_AS_FORK_S = 0.25

_AS_BOLT_S = 0.22

_AS_PARTS = {"kick": (0, 1), "snare": (2, 3, 4), "hat": (5, 6)}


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
        "flare": np.zeros(_AS_ARCS), "forks": [], "bolts": [], "step": -1,
        "rng": np.random.default_rng(11),
        "rows": np.arange(dr, dtype=np.float64)[:, None],
    })
    m = _conduct(ctx, st)
    dt = max(ctx.dt, 0.0)
    rng, glow = st["rng"], st["glow"]
    glow *= np.float32(math.exp(-dt / _AS_GLOW))
    st["flare"] *= math.exp(-dt / 0.12)

    struck = set()
    for drum, s in (("kick", m.kick), ("snare", m.snare), ("hat", m.hat)):
        if s:
            for k in _AS_PARTS[drum]:
                st["flare"][k] = max(st["flare"][k], s)
                struck.add(k)
    if m.drop:
        st["flare"][:] = 1.0
        struck.update(range(_AS_ARCS))
    grid = 1 if m.intensity > 0.5 else 2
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
            st["paths"][k] = _arc_path(rng, dc, base, reach)
        heat = np.float32(min(1.0, 0.22 + 0.6 * lv + 0.45 * flare))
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
