"""Cosmology modes — the sky, and things crossing it."""

from __future__ import annotations

import math

import numpy as np

from ..render import cell_max, noise, pack_braille
from . import Ctx, contrast_ramp, empty, mode

_STAR_DENSITY = 1.0 / 260.0

_METEOR_CAP = 26

_METEOR_HARD = 0.70
_METEOR_MEDIUM = 0.50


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


def _sky(dr: int, dc: int) -> dict:
    rng = np.random.default_rng(19)
    n = int(np.clip(dr * dc * _STAR_DENSITY, 40, 2200))
    return {
        "sy": rng.integers(0, dr, n),
        "sx": rng.integers(0, dc, n),
        "mag": rng.uniform(0.10, 1.0, n) ** 2.2,
        "tw": np.ones(n, dtype=np.float32),
        "tw_tick": -1,

        "my": np.full(_METEOR_CAP, -1.0),
        "mx": np.zeros(_METEOR_CAP),
        "mvy": np.zeros(_METEOR_CAP),
        "mvx": np.zeros(_METEOR_CAP),
        "mlen": np.zeros(_METEOR_CAP),
        "mbright": np.zeros(_METEOR_CAP),
        "mage": np.zeros(_METEOR_CAP),
        "mlife": np.ones(_METEOR_CAP),
        "mflare": np.zeros(_METEOR_CAP),

        "ay": np.zeros(_METEOR_CAP),
        "ax": np.zeros(_METEOR_CAP),
        "avy": np.zeros(_METEOR_CAP),
        "avx": np.zeros(_METEOR_CAP),
        "alen": np.zeros(_METEOR_CAP),
        "aage": np.full(_METEOR_CAP, -1.0),

        "rad": float(rng.uniform(0, 2 * math.pi)),
        "acc": 0.0,
        "rng": rng,
    }


@mode("Shooting Star", group="cosmos",
      blurb="a night sky, with meteors thrown from a drifting radiant on the beat")
def shooting_star(ctx: Ctx):
    """A sky that is mostly empty, and a beat that puts something across it."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 12 or dc < 16:
        return empty(ctx.w, ctx.h)

    st = ctx.scratch("shooting_star", lambda: _sky(dr, dc))
    rng = st["rng"]
    field = np.zeros((dr, dc), dtype=np.float32)

    tw = _star_twinkle(st, ctx)
    lift = _sky_lift(ctx)
    field[st["sy"], st["sx"]] = np.clip(st["mag"] * tw * lift, 0.0, 1.0)

    st["rad"] = (st["rad"] + ctx.dt * 0.035) % (2 * math.pi)
    rx = dc * (0.5 + 0.42 * math.cos(st["rad"]))
    ry = dr * (0.5 + 0.42 * math.sin(st["rad"] * 0.7))

    st["acc"] += (0.06 + ctx.energy * 0.14) * ctx.dt
    want = int(st["acc"])
    if want:
        st["acc"] -= want
    beat = False
    lone = False
    if ctx.onsets and ctx.t - st.get("thrown", -9.0) >= 0.18:
        hit = float(ctx.onset_strength)
        if hit >= _METEOR_HARD:
            beat = True
        elif hit >= _METEOR_MEDIUM and rng.random() < 0.5:
            lone = True
        if beat or lone:
            st["thrown"] = ctx.t
    if lone:
        want += 1

    if want:
        free = np.flatnonzero(st["my"] < 0.0)[:want]
        if free.size:
            k = free.size
            hard = float(np.clip(ctx.onset_strength, 0.0, 1.0))
            aim = math.atan2(dr * 0.5 - ry, dc * 0.5 - rx)
            ang = aim + rng.uniform(-0.66, 0.66, k)
            sa, ca = np.sin(ang), np.cos(ang)
            ex, ey = _edge_entry(rx, ry, ca, sa, dr, dc)
            st["my"][free] = ey
            st["mx"][free] = ex
            depth = rng.uniform(0.75, 1.35, k)
            speed = (0.45 + 0.55 * hard) * dc * depth
            st["mvy"][free] = sa * speed
            st["mvx"][free] = ca * speed
            st["mlen"][free] = (9.0 + 24.0 * hard) * depth
            st["mbright"][free] = np.clip((0.55 + 0.45 * hard) * depth, 0.0, 1.0)
            st["mage"][free] = 0.0
            st["mlife"][free] = rng.uniform(0.45, 1.1, k)
            bolide = (hard > 0.86) & (rng.random(k) < 0.16)
            st["mflare"][free] = bolide * (0.78 + 0.22 * hard)

    if beat:
        hard = float(np.clip(ctx.onset_strength, 0.0, 1.0))
        fam = min(int(3 + round(hard * 3.0)), _METEOR_CAP)
        free = np.flatnonzero(st["my"] < 0.0)[:fam]
        if free.size:
            k = free.size
            axis = math.atan2(dr * 0.5 - ry, dc * 0.5 - rx) + rng.uniform(-0.24, 0.24)
            ang = axis + rng.uniform(-0.16, 0.16, k)
            sa, ca = np.sin(ang), np.cos(ang)
            depth = rng.uniform(0.75, 1.35)
            speed = (0.45 + 0.55 * hard) * dc * depth * rng.uniform(0.94, 1.06, k)
            away = np.sort(rng.uniform(0.06, 0.40, k) * min(dr, dc))
            ex, ey = _edge_entry(rx, ry, ca, sa, dr, dc)
            trail = away[-1] - away
            st["my"][free] = ey + sa * trail
            st["mx"][free] = ex + ca * trail
            st["mvy"][free] = sa * speed
            st["mvx"][free] = ca * speed
            st["mlen"][free] = (9.0 + 24.0 * hard) * depth * rng.uniform(0.85, 1.15, k)
            fade = np.linspace(0.72, 1.0, k) if k > 1 else np.ones(1)
            st["mbright"][free] = np.clip(
                (0.55 + 0.45 * hard) * depth * fade * rng.uniform(0.90, 1.10, k),
                0.0, 1.0)
            st["mage"][free] = 0.0
            life = rng.uniform(0.35, 0.85)
            st["mlife"][free] = life * rng.uniform(0.93, 1.07, k)
            bolide = np.zeros(k, dtype=bool)
            bolide[-1] = bool(hard > 0.86) and bool(rng.random() < 0.16)
            st["mflare"][free] = bolide * (0.78 + 0.22 * hard)

    alive = st["my"] >= 0.0
    if alive.any():
        st["my"][alive] += st["mvy"][alive] * ctx.dt
        st["mx"][alive] += st["mvx"][alive] * ctx.dt
        st["mage"][alive] += ctx.dt
        dead = alive & (
            (st["mage"] > st["mlife"])
            | ((st["my"] < -4) & (st["mvy"] <= 0)) | ((st["my"] > dr + 4) & (st["mvy"] >= 0))
            | ((st["mx"] < -4) & (st["mvx"] <= 0)) | ((st["mx"] > dc + 4) & (st["mvx"] >= 0))
        )
        if dead.any():
            st["ay"][dead] = st["my"][dead]
            st["ax"][dead] = st["mx"][dead]
            st["avy"][dead] = st["mvy"][dead]
            st["avx"][dead] = st["mvx"][dead]
            st["alen"][dead] = st["mlen"][dead] * 0.72
            st["aage"][dead] = 0.0
        st["my"][dead] = -1.0

    after = st["aage"] >= 0.0
    if after.any():
        st["aage"][after] += ctx.dt
        st["aage"][st["aage"] > 0.38] = -1.0

    live = np.flatnonzero(st["my"] >= 0.0)
    if live.size:
        age = st["mage"][live] / np.maximum(st["mlife"][live], 1e-3)
        glow = st["mbright"][live] * np.clip(1.0 - age, 0.0, 1.0) ** 0.75

        speed = np.hypot(st["mvx"][live], st["mvy"][live])
        ux = st["mvx"][live] / np.maximum(speed, 1e-6)
        uy = st["mvy"][live] / np.maximum(speed, 1e-6)

        steps = int(np.clip(st["mlen"][live].max() + 1.0, 3, 52))

        f = np.linspace(1.0, 0.0, steps)[:, None]
        back = f * st["mlen"][live]
        py = np.rint(st["my"][live] - uy * back).astype(np.int32)
        px = np.rint(st["mx"][live] - ux * back).astype(np.int32)
        ok = (py >= 0) & (py < dr) & (px >= 0) & (px < dc)
        if ok.any():
            w = glow * (1.0 - f) ** 2
            sel = (py[ok], px[ok])
            field[sel] = np.maximum(field[sel], w[ok])

        hy, hx = py[-1], px[-1]
        hok = (hy >= 0) & (hy < dr) & (hx >= 0) & (hx < dc)
        if hok.any():
            hw = np.minimum(1.0, glow[hok] * 1.3)
            sel = (hy[hok], hx[hok])
            field[sel] = np.maximum(field[sel], hw)

        flare = st["mflare"][live]
        if np.any(flare > 0.0):
            head = flare > 0.0
            py = np.rint(st["my"][live][head]).astype(np.int32)
            px = np.rint(st["mx"][live][head]).astype(np.int32)
            val = flare[head] * glow[head] * 0.62
            for oy, ox in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                fy, fx = py + oy, px + ox
                ok = (fy >= 0) & (fy < dr) & (fx >= 0) & (fx < dc)
                if ok.any():
                    sel = (fy[ok], fx[ok])
                    field[sel] = np.maximum(field[sel], val[ok])

    after = np.flatnonzero(st["aage"] >= 0.0)
    if after.size:
        aage = st["aage"][after]
        au = np.hypot(st["avx"][after], st["avy"][after])
        aux = st["avx"][after] / np.maximum(au, 1e-6)
        auy = st["avy"][after] / np.maximum(au, 1e-6)
        after_steps = 2 if dr * dc < 50000 else 4
        for s in range(after_steps):
            f = s / max(after_steps - 1, 1)
            back = f * st["alen"][after]
            py = np.rint(st["ay"][after] - auy * back).astype(np.int32)
            px = np.rint(st["ax"][after] - aux * back).astype(np.int32)
            ok = (py >= 0) & (py < dr) & (px >= 0) & (px < dc)
            if ok.any():
                val = 0.20 * np.clip(1.0 - aage / 0.38, 0.0, 1.0) * (1.0 - f) ** 1.5
                sel = (py[ok], px[ok])
                field[sel] = np.maximum(field[sel], val[ok])


    dots = field > 0.04
    codes = pack_braille(dots)
    cidx = _sky_colour(ctx, field)
    return codes, cidx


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
    field = np.zeros((dr, dc), dtype=np.float32)

    tw = _star_twinkle(st, ctx)
    lift = _sky_lift(ctx)
    field[st["sy"], st["sx"]] = np.clip(st["mag"] * tw * lift, 0.0, 1.0)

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

    if st["edges"]:
        st["edges"] = [e for e in st["edges"] if ctx.t - e[4] < _EDGE_TAU]
        del st["edges"][:-_EDGE_CAP]
        for x0, y0, x1, y1, born, s, ramp in st["edges"]:
            age = ctx.t - born
            w = s * (1.0 - age / _EDGE_TAU) ** 1.3 * 0.85
            if ramp and age < _CHART_RAMP:
                w *= age / _CHART_RAMP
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
                    field[int(vy), int(vx)] = max(
                        field[int(vy), int(vx)], min(1.0, w + 0.20))

    dots = field > 0.04
    codes = pack_braille(dots)
    cidx = _sky_colour(ctx, field)
    return codes, cidx


_TRAIL_TAU = 3.2

_TRAIL_FILL = 0.95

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
_TRAIL_BLUR_GAIN = 3.5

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
    acc = st["acc"]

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

    blur = min(1.0, (_TRAIL_BLUR_BASE + _TRAIL_BLUR_GAIN
                     * max(0.0, omega - _TRAIL_OMEGA)) * ctx.dt)
    acc = _blur_merge(acc, blur)
    tau = min(_TRAIL_TAU, _TRAIL_FILL * st["gap"] / max(omega, 1e-6))
    st["tau"] = tau
    acc *= math.exp(-ctx.dt / tau)
    np.clip(acc, 0.0, 1.0, out=acc)
    lift = _sky_lift(ctx)

    nsub = int(np.clip(math.ceil(dth * st["r_max"]), 1, _TRAIL_SUBSTEPS))
    steps = 1.0 - np.arange(nsub, dtype=np.float32) / nsub
    th = st["th"][None, :] + dth * steps[:, None]
    cx = st["pole_x"] + st["r"][None, :] * np.cos(th)
    cy = st["pole_y"] + st["r"][None, :] * np.sin(th)
    px = np.rint(cx).astype(np.int32).ravel()
    py = np.rint(cy).astype(np.int32).ravel()
    level = ctx.display_bands(_TRAIL_BANDS).astype(np.float32)[st["band"]]
    shine = st["mag"] * ((1.0 - _TRAIL_BAND) * (0.60 + 0.40 * lift) + _TRAIL_BAND * (0.35 + 0.65 * level))
    val = np.broadcast_to(
        shine + 0.35 * st["flare"] * st["mag"],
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

    codes = pack_braille(dots)
    cidx = _sky_colour(ctx, acc)
    return codes, cidx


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
        "band": band,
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
    field = np.where(st["band"] > 0.04, st["band"], np.float32(0.0))

    tw = _star_twinkle(st, ctx)
    lift = _sky_lift(ctx)
    field[st["sy"], st["sx"]] = np.clip(st["mag"] * tw * lift, 0.0, 1.0)

    ev = st["ev"]
    hard = float(np.clip(ctx.onset_strength, 0.0, 1.0))
    if ev is None:
        due = ctx.t >= st["next"]
        asked = bool(ctx.onsets) and hard >= _NOVA_STRENGTH \
            and st["rng"].random() < _NOVA_ODDS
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
            st["next"] = ctx.t + st["rng"].uniform(25.0, 45.0) \
                * max(0.35, 1.35 - ctx.drive - 0.35 * ctx.pulse)

    if ev is not None:
        age = ctx.t - ev["t0"]
        if age > _NOVA_LIFE_S:
            st["ev"] = None
        else:
            s, dist = ev["s"], ev["dist"]

            f = max(0.0, 1.0 - age / _NOVA_FLASH_S) if age < _NOVA_FLASH_S else 0.0
            if f > 0.0:
                core = dist <= 1.5 + 11.0 * (age / _NOVA_FLASH_S)
                field[core] = np.maximum(field[core], min(1.0, (0.85 + 0.15 * s)))
                span = dc * 0.09 * f
                spike_h = (np.abs(ev["dx"]) < span) & (np.abs(ev["dy"]) < 0.9)
                spike_v = (np.abs(ev["dy"]) < span) & (np.abs(ev["dx"]) < 0.9)
                both = spike_h | spike_v
                field[both] = np.maximum(field[both], 0.70 * f * (0.6 + 0.4 * s))
                np.minimum(field + 0.10 * f, 1.0, out=field)

            if age < _NOVA_SHELL_S:
                frac = age / _NOVA_SHELL_S
                radius = 0.085 * min(dr, dc) * age
                width = max(1.1, 2.6 * (1.0 - frac))
                ring = np.abs(dist - radius) <= width
                val = s * (1.0 - frac) ** 1.4 * 0.95
                sel = ring & ev["gate"]
                field[sel] = np.maximum(field[sel], val)

            glow = 0.9 * math.exp(-age / 6.0) * s
            if glow > 0.04:
                remnant = dist <= 2.2
                field[remnant] = np.maximum(field[remnant], glow)

    dots = field > 0.04
    codes = pack_braille(dots)
    cidx = _sky_colour(ctx, field)
    return codes, cidx
