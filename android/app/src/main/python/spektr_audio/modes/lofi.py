"""Lofi modes — warm, textured scenes that still move with the music."""

from __future__ import annotations

import math

import numpy as np

from ..render import cell_max, noise, pack_braille, table_cells
from . import Ctx, empty, mode, spread
from . import polar_grid as _polar

_ARM_TURN = 0.08
_VINYL_BANDS = 14
_VINYL_PERIOD = 2.6


#: The record's light goes by radius alone, so a frame works out one table of light by radius and
#: every dot looks its own up. A dot's number is its step (0 dark, 1 the label, the rest the grooves
#: from the label out) plus what lies on it: dust, the arm or the glint, each its own table.
_VINYL_STEPS = 1 << 14
_DUST, _ARM, _GLINT = 1 << 14, 2 << 14, 3 << 14


def _vinyl_static(dist: np.ndarray, turn: np.ndarray, max_r: float, dr: int, dc: int) -> dict:
    """Everything about the disc that depends only on geometry, not time or audio."""
    disc_r = max_r * 0.94
    label_r = max_r * 0.24
    hole_r = max(1.0, max_r * 0.035)
    on_disc = dist <= disc_r

    ang_d = np.abs(turn - _ARM_TURN)
    ang_d = np.minimum(ang_d, 1.0 - ang_d)

    grooves = _VINYL_STEPS - 2
    span = max(disc_r - label_r, 1e-6)
    step = np.clip((dist - label_r) / span * grooves, 0, grooves - 1).astype(np.uint16) + np.uint16(2)
    step[dist <= label_r] = 1
    step[~on_disc | (dist <= hole_r)] = 0
    flat = step.ravel()
    dust = np.flatnonzero(on_disc & (noise((dr, dc), 31) < 0.0035))
    arm = np.flatnonzero((ang_d < 0.006) & (dist > label_r * 0.55) & (dist < disc_r * 1.03))
    flat[dust] |= _DUST
    flat[arm] = (flat[arm] & (_VINYL_STEPS - 1)) | _ARM

    # The dots the glint can light, in order of their turn: a frame's glint is one slice of them.
    lz = np.flatnonzero(on_disc & (dist > hole_r)).astype(np.int32)
    lz_turn = turn.ravel()[lz]
    order = np.argsort(lz_turn, kind="stable")
    radius = (label_r + (np.arange(grooves) + 0.5) / grooves * span).astype(np.float32)
    return {
        "step": step, "dust_i": dust,
        "lz": lz[order], "lz_turn": lz_turn[order],
        "r_sine": radius * np.float32(0.35),
        "r_groove": (radius - np.float32(label_r)) / np.float32(_VINYL_PERIOD),
        "r_band": np.arange(grooves) * _VINYL_BANDS // grooves,
        "disc_r": disc_r, "label_r": label_r, "hole_r": hole_r,
    }


def _vinyl_polar(ctx: Ctx):
    """``(dist, turn, max_r, x_scale)``: the shared polar grid, a record seen at an angle filling the
    screen. On a screen taller than wide that would stand the record on its edge, so there the disc
    is round and as wide as the screen allows."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    cx, cy = dc / 2.0, dr / 2.0
    x_scale = cy / max(cx, 1.0)
    round_ = 1.0 / max(float(ctx.dot_aspect), 1e-6)
    if x_scale <= round_:
        dist, turn, max_r = _polar(ctx)
        return dist, turn, max_r, x_scale

    def build():
        xs = (np.arange(dc, dtype=np.float32) - cx) * round_
        ys = np.arange(dr, dtype=np.float32) - cy
        dx, dy = xs[None, :], ys[:, None]
        dist = np.sqrt(dx * dx + dy * dy).astype(np.float32)
        ang = np.arctan2(dy + np.zeros_like(dx), dx + np.zeros_like(dy))
        ang = np.where(ang < 0, ang + 2 * math.pi, ang).astype(np.float32)
        return dist, (ang / np.float32(2 * math.pi)).astype(np.float32), max(1.0, cx * round_ - 1.0)

    dist, turn, max_r = ctx.scratch("vinyl_polar", build)
    return dist, turn, max_r, round_


def _vinyl_x_scale(ctx: Ctx) -> float:
    """``_vinyl_polar``'s x_scale, without its grids."""
    x_scale = (ctx.dot_rows / 2.0) / max(ctx.dot_cols / 2.0, 1.0)
    round_ = 1.0 / max(float(ctx.dot_aspect), 1e-6)
    return x_scale if x_scale <= round_ else round_


def _vinyl_sv(ctx: Ctx) -> dict:
    """The disc's geometry (``_vinyl_static``), built once a size. The polar grids it is built from
    are let go after: two full grids (9 MB at fine detail) that no frame reads again."""
    def build():
        dist, turn, max_r, _xs = _vinyl_polar(ctx)
        sv = _vinyl_static(dist, turn, max_r, ctx.dot_rows, ctx.dot_cols)
        for key in [k for k in ctx.state if isinstance(k, tuple) and k[0] in ("polar", "vinyl_polar")]:
            del ctx.state[key]
        return sv
    return ctx.scratch("vinyl_static", build)


def _vinyl_advance(ctx: Ctx) -> dict:
    """One frame of the music into the record: its warmth, the bass on the label, a skip on a hit,
    the spin, the bands. The picture is not touched: the terminal's drawing (``_vinyl_heat``) and
    the tablet's GPU (``vinyl_gpu``) both start from what this returns."""
    st = ctx.scratch("vinyl", lambda: {"warm": 0.0, "skip_t": -99.0})
    st["warm"] += (ctx.energy - st["warm"]) * min(1.0, ctx.dt / 0.12)

    bass = ctx.range(0.0, 0.2)
    if ctx.onsets and (ctx.t - st["skip_t"]) > 1.2:
        st["skip_t"] = ctx.t
    skip = (ctx.t - st["skip_t"]) < 0.10

    sp = ctx.scratch("vinyl_spin", lambda: {"v": 0.0})
    sp["v"] += (0.12 + ctx.energy * 0.85) * max(ctx.dt, 0.0)
    if skip:
        sp["v"] += 1.4 * max(ctx.dt, 0.0)
    lv = ctx.display_bands(_VINYL_BANDS).astype(np.float32)
    return {"warm": st["warm"], "bass": bass, "skip": skip, "v": sp["v"], "lv": lv}


def _vinyl_table(sv: dict, now: dict) -> np.ndarray:
    """This frame's light for every number a dot can have (``_VINYL_STEPS`` of each kind)."""
    lv, warm = now["lv"], now["warm"]
    groove = np.sin(sv["r_sine"] - np.float32(now["v"] * 3.0))
    groove *= np.float32(warm * 2.2 / _VINYL_PERIOD)
    groove += sv["r_groove"]
    groove -= np.floor(groove)
    lb = lv[sv["r_band"]]
    table = np.zeros((4, _VINYL_STEPS), dtype=np.float32)
    plain = table[0]
    plain[1] = 0.35 + 0.5 * now["bass"]
    # Lit below the band's line, at its light.
    plain[2:] = (groove < 0.16 + 0.34 * lb) * (0.12 + 0.80 * lb)
    np.maximum(plain, 0.55, out=table[1])
    np.maximum(plain, 0.45 + 0.4 * warm, out=table[2])
    np.maximum(plain, 0.80 + 0.20 * now["skip"], out=table[3])
    return np.clip(table, 0.0, 1.0, out=table).ravel()


def _vinyl_look(sv: dict, now: dict, read):
    """``read(numbers, table)`` with this frame's glint laid on the dots' numbers, then lifted off."""
    lo, hi = (now["v"] + 0.49) % 1.0, (now["v"] + 0.51) % 1.0
    a, b = np.searchsorted(sv["lz_turn"], np.asarray([lo, hi], dtype=np.float32))
    lz = sv["lz"]
    glint = lz[a:b] if lo < hi else np.concatenate([lz[a:], lz[:b]])
    flat = sv["step"].ravel()
    under = flat[glint]
    flat[glint] = under | _GLINT
    try:
        return read(sv["step"], _vinyl_table(sv, now))
    finally:
        flat[glint] = under


def _vinyl_heat(ctx: Ctx, sv: dict, now: dict) -> np.ndarray:
    """The light of every dot, as a field: what the drawing's cells are made from."""
    return _vinyl_look(sv, now, lambda step, table: table[step])


@mode("Vinyl", group="lofi", blurb="a record whose grooves light up as a radial spectrum")
def vinyl(ctx: Ctx):
    """A turntable whose grooves *are* the spectrum, read from the label outward."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 16 or dc < 16:
        return empty(ctx.w, ctx.h)
    sv = _vinyl_sv(ctx)
    codes, light = _vinyl_look(sv, _vinyl_advance(ctx), lambda step, table: table_cells(step, table, 0.03))
    return codes, ctx.ramp(light)


#: Floats in a ``vinyl_gpu`` frame: the head, the bands, the colour table.
VINYL_GPU_HEAD = 16
VINYL_GPU_FLOATS = VINYL_GPU_HEAD + _VINYL_BANDS + 2 + 17


def vinyl_gpu(ctx: Ctx) -> np.ndarray | None:
    """Vinyl for a GPU (the Android app): the music advanced exactly as for the dot picture, then
    the record as ``VINYL_GPU_FLOATS`` float32; the shader works the grooves out at the screen's own
    detail. ``None`` when small.

    Head: design width and height in dots, the centre's column and row, the x scale (how much a
    column counts against a row), the disc's, label's and hole's radius, the spin, the warmth, the
    bass, the skip (0 or 1), the glint's start and end turn, then 0s. Then the 14 bands, two 0s, and
    the colour for each sixteenth of light."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 16 or dc < 16:
        return None
    x_scale = _vinyl_x_scale(ctx)
    sv = _vinyl_sv(ctx)
    now = _vinyl_advance(ctx)
    lo, hi = (now["v"] + 0.49) % 1.0, (now["v"] + 0.51) % 1.0
    head = [dc, dr, dc / 2.0, dr / 2.0, x_scale, sv["disc_r"], sv["label_r"], sv["hole_r"], now["v"],
            now["warm"], now["bass"], 1.0 if now["skip"] else 0.0, lo, hi, 0.0, 0.0]
    lut = np.asarray(ctx.ramp(np.arange(17, dtype=np.float32) / 16.0), dtype=np.float64)
    return np.concatenate([np.asarray(head, dtype=np.float64), now["lv"], [0.0, 0.0], lut]).astype(np.float32)


_RAIN_CAP = 260
_RAIN_GLOWS = 6
_SPLASH_CAP = 40


def _rain_state() -> dict:
    rng = np.random.default_rng(211)
    return {
        "y": np.full(_RAIN_CAP, -1.0), "x": np.zeros(_RAIN_CAP),
        "spd": np.zeros(_RAIN_CAP), "drift": np.zeros(_RAIN_CAP), "len": np.zeros(_RAIN_CAP),
        "acc": 0.0,
        "sx": np.zeros(_SPLASH_CAP), "sage": np.full(_SPLASH_CAP, -1.0),
        "glow_x": rng.uniform(0.08, 0.92, _RAIN_GLOWS),
        "glow_y": rng.uniform(0.05, 0.5, _RAIN_GLOWS),
        "glow_r": rng.uniform(0.05, 0.10, _RAIN_GLOWS),
        "peak": np.zeros(_RAIN_GLOWS),
        "rng": rng,
    }


@mode("Rain", group="lofi", blurb="rain on the glass, falling harder when it's loud")
def rain(ctx: Ctx):
    """Weather that actually tracks the track — density *and* fall speed."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 16 or dc < 20:
        return empty(ctx.w, ctx.h)

    st = ctx.scratch("rain", _rain_state)
    field = _rain_heat(ctx, st, _rain_advance(ctx, st))
    dots = field > 0.05
    codes = pack_braille(dots)
    cidx = ctx.ramp(cell_max(field))
    return codes, cidx


def _rain_advance(ctx: Ctx, st: dict) -> dict:
    """One frame of the music into the rain: new drops, every drop moved, the ones that land
    splashing, the window's glows following their bands. The picture is not touched: the terminal's
    drawing (``_rain_heat``) and the tablet's GPU (``rain_gpu``) both start from what this returns."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    rng = st["rng"]

    mid = ctx.range(0.15, 0.7)
    bass = ctx.range(0.0, 0.2)
    fall = 0.55 + ctx.energy * 2.0 + ctx.drive * 1.0

    st["acc"] += (8.0 + mid * 55.0) * ctx.dt
    want = int(st["acc"])
    if want:
        st["acc"] -= want
        free = np.flatnonzero(st["y"] < 0.0)[:want]
        if free.size:
            k = free.size
            st["y"][free] = rng.uniform(0.0, dr * 0.05, k)
            st["x"][free] = rng.uniform(0.0, dc - 1.0, k)
            st["spd"][free] = rng.uniform(0.35, 0.65, k) * dr
            st["drift"][free] = rng.uniform(0.03, 0.09, k) * dr
            st["len"][free] = rng.uniform(2.5, 5.5, k)

    alive = st["y"] >= 0.0
    st["y"][alive] += st["spd"][alive] * fall * ctx.dt
    st["x"][alive] += st["drift"][alive] * fall * ctx.dt

    landed = alive & (st["y"] > dr - 1)
    if landed.any():
        hit_x = st["x"][landed]
        sfree = np.flatnonzero(st["sage"] < 0.0)[: hit_x.size]
        if sfree.size:
            st["sx"][sfree] = hit_x[: sfree.size]
            st["sage"][sfree] = 0.0
    st["y"][landed | (alive & (st["x"] > dc + 4))] = -1.0

    salive = st["sage"] >= 0.0
    st["sage"][salive] += ctx.dt
    st["sage"][salive & (st["sage"] > 0.35)] = -1.0

    lv = ctx.display_bands(_RAIN_GLOWS)
    st["peak"] = np.maximum(st["peak"] - ctx.dt * 1.5, lv)
    return {"bass": bass}


def _rain_heat(ctx: Ctx, st: dict, now: dict) -> np.ndarray:
    """The light of every dot: the glows behind the glass, each drop's streak, the splashes."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    bass = now["bass"]
    field = np.zeros((dr, dc), dtype=np.float64)

    for i in range(_RAIN_GLOWS):
        cx, cy = st["glow_x"][i] * dc, st["glow_y"][i] * dr
        lvl = float(st["peak"][i])
        r = st["glow_r"][i] * min(dr, dc) * (0.75 + lvl * 0.9)
        y0, y1 = max(0, int(cy - r * 2)), min(dr, int(cy + r * 2) + 1)
        x0, x1 = max(0, int(cx - r * 2)), min(dc, int(cx + r * 2) + 1)
        if y1 <= y0 or x1 <= x0:
            continue
        yy = np.arange(y0, y1)[:, None]
        xx = np.arange(x0, x1)[None, :]
        d2 = ((yy - cy) ** 2 + (xx - cx) ** 2) / max(r * r, 1e-6)
        blob = np.exp(-d2) * (0.14 + 0.55 * lvl)
        np.maximum(field[y0:y1, x0:x1], blob, out=field[y0:y1, x0:x1])

    live = np.flatnonzero(st["y"] >= 0.0)
    if live.size:
        y0 = st["y"][live]
        x0 = st["x"][live]
        length = st["len"][live] * (0.6 + ctx.energy * 1.4)
        steps = 4
        for s in range(steps):
            f = s / (steps - 1)
            drop_y = y0 - length * f
            py = np.clip(np.rint(drop_y).astype(np.int32), 0, dr - 1)
            px = np.clip(np.rint(x0 - length * f * 0.35).astype(np.int32), 0, dc - 1)
            ok = (drop_y >= 0) & (drop_y < dr)
            if ok.any():
                np.maximum.at(field, (py[ok], px[ok]), (1.0 - f) * (0.55 + 0.45 * bass))

    sl = np.flatnonzero(st["sage"] >= 0.0)
    if sl.size:
        age = st["sage"][sl]
        bright = np.clip(1.0 - age / 0.35, 0.0, 1.0) * 0.75
        spread_px = np.rint(age * dc * 0.06).astype(np.int32) + 1
        base_x = np.rint(st["sx"][sl]).astype(np.int32)
        row = dr - 1
        for off in (-1, 0, 1):
            px = np.clip(base_x + off * spread_px, 0, dc - 1)
            np.maximum.at(field, (np.full(px.size, row), px), bright)

    np.clip(field, 0.0, 1.0, out=field)
    return field




def rain_gpu(ctx: Ctx) -> np.ndarray | None:
    """Rain for a GPU (the Android app), on the points path (``_points``): the music advanced exactly
    as for the dot picture, then every drop's streak as a line fading to nothing behind it, every
    splash as three points, the six glows as the background's numbers (centre, radius, light).
    ``rain_gpu_bytes`` hands over the bytes. ``None`` when small."""
    from ._points import points_frame

    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 16 or dc < 20:
        return None
    st = ctx.scratch("rain", _rain_state)
    now = _rain_advance(ctx, st)
    glows = []
    for i in range(_RAIN_GLOWS):
        lvl = float(st["peak"][i])
        r = st["glow_r"][i] * min(dr, dc) * (0.75 + lvl * 0.9)
        glows += [st["glow_x"][i] * dc, st["glow_y"][i] * dr, r, 0.14 + 0.55 * lvl]
    live = np.flatnonzero(st["y"] >= 0.0)
    y0, x0 = st["y"][live], st["x"][live]
    length = st["len"][live] * (0.6 + ctx.energy * 1.4)
    head = 0.55 + 0.45 * now["bass"]
    lines = np.stack([x0, y0, np.full(live.size, head), x0 - length * 0.35, y0 - length, np.zeros(live.size)], axis=1)
    pts = []
    sl = np.flatnonzero(st["sage"] >= 0.0)
    if sl.size:
        age = st["sage"][sl]
        bright = np.clip(1.0 - age / 0.35, 0.0, 1.0) * 0.75
        spread = np.rint(age * dc * 0.06) + 1
        for off in (-1, 0, 1):
            pts.append(np.stack([np.clip(st["sx"][sl] + off * spread, 0, dc - 1), np.full(sl.size, dr - 1.0),
                                 bright, np.full(sl.size, 3.0)], axis=1))
    pts = np.concatenate(pts) if pts else None
    lut = ctx.ramp(np.arange(17, dtype=np.float32) / 16.0)
    vals, st["gpu_bytes"] = points_frame(dc, dr, lut, 0.05, 2, glows, points=pts, lines=lines)
    return vals


def rain_gpu_bytes(ctx: Ctx, town: bool) -> bytes:
    """After ``rain_gpu``: this frame's streaks and splashes (every frame; nothing is kept)."""
    st = ctx.state.get(("rain", ctx.w, ctx.h))
    return b"" if st is None else st.get("gpu_bytes", b"")


_SNOW_CAP = 520

_SNOW_ARMS = (
    ((0, 0),),
    ((0, 0), (-1, 1)),
    ((0, 0), (0, -1), (0, 1), (-1, 0), (1, 0)),
)


def _snow_state() -> dict:
    rng = np.random.default_rng(29)
    return {
        "y": np.full(_SNOW_CAP, -1.0),
        "x": np.zeros(_SNOW_CAP),
        "spd": np.zeros(_SNOW_CAP),
        "amp": np.zeros(_SNOW_CAP),
        "freq": np.zeros(_SNOW_CAP),
        "phase": np.zeros(_SNOW_CAP),
        "plane": np.zeros(_SNOW_CAP, dtype=np.int32),
        "shine": np.zeros(_SNOW_CAP),
        "acc": 0.0,
        "wind": 0.0,
        "settle": None,
        "rng": rng,
    }


@mode("Snow", group="lofi", after="Rain",
      blurb="snowfall in three planes, thickening and gusting with the track")
def snow(ctx: Ctx):
    """Rain's sibling, and deliberately its opposite in how it moves."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 16 or dc < 20:
        return empty(ctx.w, ctx.h)
    st = ctx.scratch("snow", _snow_state)
    field = _snow_heat(ctx, st, _snow_advance(ctx, st))
    dots = field > 0.05
    codes = pack_braille(dots)
    cidx = ctx.ramp(cell_max(field))
    return codes, cidx


def _snow_advance(ctx: Ctx, st: dict) -> dict:
    """One frame of the music into the snowfall: the wind, new flakes, every flake moved, the ones
    that land added to the drifts, the drifts settling. Returns each live flake's place, plane and
    light. The picture is not touched: the terminal's drawing (``_snow_heat``) and the tablet's GPU
    (``snow_gpu``) both start from what this returns."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    rng = st["rng"]
    if st["settle"] is None or st["settle"].size != dc:
        st["settle"] = np.zeros(dc, dtype=np.float64)

    mid = ctx.range(0.15, 0.7)
    bass = ctx.range(0.0, 0.2)
    fall = 0.7 + ctx.energy * 1.1 + ctx.drive * 0.5

    if ctx.onsets:
        side = 1.0 if rng.random() < 0.5 else -1.0
        st["wind"] += side * float(np.clip(ctx.onset_strength, 0.0, 1.0)) * 1.1

    gust = math.sin(ctx.t * 0.23) * 0.35 + (ctx.drive - 0.5) * 1.6
    st["wind"] += (gust - st["wind"]) * min(1.0, ctx.dt * 1.8)

    area = min(1.0, max(0.3, (dr * dc) / (120.0 * 240.0)))
    st["acc"] += (22.0 + mid * 90.0) * area * ctx.dt
    want = int(st["acc"])
    if want:
        st["acc"] -= want
    if ctx.onsets:
        want += int(1 + round(float(np.clip(ctx.onset_strength, 0.0, 1.0)) * 4.0))

    if want:
        free = np.flatnonzero(st["y"] < 0.0)[:want]
        if free.size:
            k = free.size
            plane = rng.integers(0, 3, k)
            st["plane"][free] = plane
            near = plane.astype(np.float64) / 2.0
            st["y"][free] = rng.uniform(0.0, dr * 0.04, k)
            st["x"][free] = rng.uniform(0.0, dc - 1.0, k)
            st["spd"][free] = (0.15 + near * 0.22) * dr * rng.uniform(0.8, 1.25, k)
            st["amp"][free] = (0.02 + near * 0.03) * dc * rng.uniform(0.6, 1.4, k)
            st["freq"][free] = rng.uniform(0.5, 1.4, k)
            st["phase"][free] = rng.uniform(0.0, 2 * math.pi, k)
            st["shine"][free] = rng.uniform(0.45, 1.0, k)

    alive = st["y"] >= 0.0
    if alive.any():
        st["y"][alive] += st["spd"][alive] * fall * ctx.dt
        sway = np.cos(ctx.t * st["freq"][alive] + st["phase"][alive])
        near = st["plane"][alive].astype(np.float64) / 2.0
        st["x"][alive] += (
            sway * st["amp"][alive] + st["wind"] * (0.3 + near) * dc * 0.02
        ) * ctx.dt
        st["x"][alive] %= dc

    landed = alive & (st["y"] > dr - 1)
    if landed.any():
        cols = np.clip(np.rint(st["x"][landed]).astype(np.int32), 0, dc - 1)
        np.add.at(st["settle"], cols, 0.35 + st["plane"][landed] * 0.25)
        st["y"][landed] = -1.0

    st["settle"] *= max(0.0, 1.0 - ctx.dt * 0.22)
    if dc > 2:
        st["settle"][1:-1] += (
            st["settle"][:-2] + st["settle"][2:] - 2.0 * st["settle"][1:-1]
        ) * 0.12

    live = np.flatnonzero(st["y"] >= 0.0)
    centre = np.zeros(0)
    if live.size:
        twinkle = 0.82 + 0.18 * np.sin(ctx.t * st["freq"][live] * 1.7 + st["phase"][live])
        centre = np.clip(
            (0.22 + st["plane"][live] * 0.34) * st["shine"][live] * twinkle
            * (0.60 + ctx.energy * 0.75 + bass * 0.32),
            0.06, 1.0,
        )
    return {"live": live, "centre": centre}


def _snow_heat(ctx: Ctx, st: dict, now: dict) -> np.ndarray:
    """The light of every dot: each flake by its plane (a dot, a pair, a cross), then the drifts."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    field = np.zeros((dr, dc), dtype=np.float64)

    live, centre = now["live"], now["centre"]
    if live.size:
        py = np.rint(st["y"][live]).astype(np.int32)
        px = np.rint(st["x"][live]).astype(np.int32)
        plane = st["plane"][live]
        for arm_pass in (False, True):
            for p in range(3):
                sel = plane == p
                if not sel.any():
                    continue
                vals = centre[sel]
                for oy, ox in _SNOW_ARMS[p]:
                    is_centre = oy == 0 and ox == 0
                    if is_centre != arm_pass:
                        continue
                    yy = py[sel] + oy
                    xx = (px[sel] + ox) % dc
                    ok = (yy >= 0) & (yy < dr)
                    if ok.any():
                        field[yy[ok], xx[ok]] = vals[ok] * (1.0 if is_centre else 0.55)

    lying = st["settle"]
    if lying.max() > 0.02:
        depth = np.clip(lying, 0.0, 6.0)
        rows = np.arange(dr, dtype=np.float64)[:, None]
        mask = rows >= (dr - depth[None, :])
        shade = (0.22 + 0.5 * np.clip(depth / 5.0, 0.0, 1.0))[None, :]
        np.maximum(field, mask * shade, out=field)

    np.clip(field, 0.0, 1.0, out=field)
    return field


def snow_gpu(ctx: Ctx) -> np.ndarray | None:
    """Snow for a GPU (the Android app), on the points path (``_points``): the music advanced exactly
    as for the dot picture, then every live flake as a point (its plane its kind: a dot, a soft
    flake, a crystal) and the drifts as the background's numbers, one depth a column.
    ``snow_gpu_bytes`` hands over the bytes. ``None`` when small."""
    from ._points import points_frame

    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 16 or dc < 20:
        return None
    st = ctx.scratch("snow", _snow_state)
    now = _snow_advance(ctx, st)
    live = now["live"]
    pts = np.stack([st["x"][live], st["y"][live], now["centre"], st["plane"][live].astype(np.float64)], axis=1)
    depth = np.clip(st["settle"], 0.0, 6.0)
    lut = ctx.ramp(np.arange(17, dtype=np.float32) / 16.0)
    vals, st["gpu_bytes"] = points_frame(dc, dr, lut, 0.05, 1, (), points=pts, bg=depth)
    return vals


def snow_gpu_bytes(ctx: Ctx, town: bool) -> bytes:
    """After ``snow_gpu``: this frame's flakes and drifts (every frame; nothing is kept)."""
    st = ctx.state.get(("snow", ctx.w, ctx.h))
    return b"" if st is None else st.get("gpu_bytes", b"")


_EMBER_CAP = 150


def _ember_state() -> dict:
    return {
        "y": np.full(_EMBER_CAP, -1.0), "x": np.zeros(_EMBER_CAP),
        "spd": np.zeros(_EMBER_CAP), "wfreq": np.zeros(_EMBER_CAP), "wph": np.zeros(_EMBER_CAP),
        "wamp": np.zeros(_EMBER_CAP), "age": np.zeros(_EMBER_CAP), "life": np.zeros(_EMBER_CAP),
        "acc": 0.0, "pop_t": -99.0,
        "rng": np.random.default_rng(89),
    }


@mode("Ember", group="lofi", blurb="a coal bed burning by band, sparks rising off the hot spots")
def ember(ctx: Ctx):
    """A coal bed whose heat *is* the spectrum, spanning the width band by band."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 12 or dc < 16:
        return empty(ctx.w, ctx.h)
    st = ctx.scratch("ember", _ember_state)
    field = _ember_heat(ctx, st, _ember_advance(ctx, st))
    dots = field > 0.04
    codes = pack_braille(dots)
    cidx = ctx.ramp(cell_max(field))
    return codes, cidx


def _ember_advance(ctx: Ctx, st: dict) -> dict:
    """One frame of the music into the fire: each column's heat, new sparks off the hot spots (and a
    burst on a hit), every spark risen and aged. Returns the heat, the bed's height and each live
    spark's place and light. The picture is not touched: the terminal's drawing (``_ember_heat``)
    and the tablet's GPU (``ember_gpu``) both start from what this returns."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    rng = st["rng"]
    pop = bool(ctx.onsets) and (ctx.t - st["pop_t"]) > 0.4
    bed_h = max(3, int(dr * 0.20))
    lv_cols = spread(ctx.display_bands(), dc).astype(np.float32)

    st["acc"] += (2.0 + ctx.energy * 55.0) * ctx.dt
    want = int(st["acc"])
    if want:
        st["acc"] -= want
    if pop:
        want += int(rng.integers(6, 14))
        st["pop_t"] = ctx.t
    if want:
        free = np.flatnonzero(st["y"] < 0.0)[:want]
        if free.size:
            k = free.size
            total = lv_cols.sum()
            if total > 1e-6:
                xs = rng.choice(dc, size=k, p=lv_cols / total)
            else:
                xs = rng.integers(0, dc, k)
            st["x"][free] = xs.astype(np.float64)
            st["y"][free] = dr - bed_h - rng.uniform(0.0, 1.5, k)
            st["spd"][free] = rng.uniform(0.10, 0.30, k) * dr * (0.6 + ctx.energy * 1.6)
            st["wfreq"][free] = rng.uniform(0.5, 1.4, k)
            st["wph"][free] = rng.uniform(0.0, 2 * math.pi, k)
            st["wamp"][free] = rng.uniform(0.01, 0.035, k) * dc
            st["age"][free] = 0.0
            st["life"][free] = rng.uniform(1.4, 3.0, k)

    alive = st["y"] >= 0.0
    st["y"][alive] -= st["spd"][alive] * ctx.dt
    st["age"][alive] += ctx.dt
    dead = alive & ((st["age"] > st["life"]) | (st["y"] < -2))
    st["y"][dead] = -1.0

    live = np.flatnonzero(st["y"] >= 0.0)
    wobble = np.sin(ctx.t * st["wfreq"][live] + st["wph"][live]) * st["wamp"][live]
    cool = np.clip(1.0 - st["age"][live] / st["life"][live], 0.0, 1.0) if live.size else np.zeros(0)
    return {"lv": lv_cols, "bed_h": bed_h, "sx": st["x"][live] + wobble, "sy": st["y"][live],
            "spark": 0.35 + 0.60 * cool}


def _ember_heat(ctx: Ctx, st: dict, now: dict) -> np.ndarray:
    """The light of every dot: the bed by its column's heat, the haze over it, the sparks."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    lv_cols, bed_h = now["lv"], now["bed_h"]
    bed_top = dr - bed_h
    field = np.zeros((dr, dc), dtype=np.float32)
    bed_rows = np.arange(bed_top, dr, dtype=np.float32)[:, None]
    depth = np.clip((bed_rows - bed_top) / max(bed_h - 1, 1), 0.0, 1.0)
    field[bed_top:] = (0.18 + 0.80 * lv_cols)[None, :] * (0.55 + 0.45 * depth)

    if bed_top > 0:
        above = (bed_top - np.arange(bed_top, dtype=np.float32))[:, None]
        glow_h = np.maximum(lv_cols * dr * 0.55, 1.0)[None, :]
        haze = np.clip(1.0 - above / glow_h, 0.0, 1.0) * lv_cols[None, :]
        grain = ctx.scratch("ember_grain", lambda: noise((dr, dc), 7))
        lit_haze = grain[:bed_top] < (haze * 0.7)
        np.maximum(field[:bed_top], (0.14 + 0.5 * haze) * lit_haze, out=field[:bed_top])

    if now["sy"].size:
        py = np.clip(np.rint(now["sy"]).astype(np.int32), 0, dr - 1)
        px = np.clip(np.rint(now["sx"]).astype(np.int32), 0, dc - 1)
        np.maximum.at(field, (py, px), now["spark"])
    np.clip(field, 0.0, 1.0, out=field)
    return field


def ember_gpu(ctx: Ctx) -> np.ndarray | None:
    """Ember for a GPU (the Android app), on the points path (``_points``): the music advanced
    exactly as for the dot picture, then every spark as a point of kind 4 (a spark with a halo) and
    each column's heat as the background's numbers, the bed's top row and height its uniforms.
    ``ember_gpu_bytes`` hands over the bytes. ``None`` when small."""
    from ._points import points_frame

    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 12 or dc < 16:
        return None
    st = ctx.scratch("ember", _ember_state)
    now = _ember_advance(ctx, st)
    n = now["sy"].size
    pts = np.stack([np.clip(now["sx"], 0, dc - 1), now["sy"], now["spark"], np.full(n, 4.0)], axis=1)
    lut = ctx.ramp(np.arange(17, dtype=np.float32) / 16.0)
    vals, st["gpu_bytes"] = points_frame(dc, dr, lut, 0.04, 3, (dr - now["bed_h"], now["bed_h"]),
                                         points=pts, bg=now["lv"])
    return vals


def ember_gpu_bytes(ctx: Ctx, town: bool) -> bytes:
    """After ``ember_gpu``: this frame's sparks and heat (every frame; nothing is kept)."""
    st = ctx.state.get(("ember", ctx.w, ctx.h))
    return b"" if st is None else st.get("gpu_bytes", b"")


_LIGHTS_N = 18
_LIGHTS_STRANDS = 3
_LIGHTS_ROWS = ((0.09, 0.13), (0.38, 0.10), (0.66, 0.15))


def _strand_y(dr: int, top_f: float, sag_f: float, xs_norm: np.ndarray) -> np.ndarray:
    t = (xs_norm - 0.5) * 2.0
    return top_f * dr + sag_f * dr * (t * t)


def _lights_state(dr: int, dc: int) -> dict:
    rng = np.random.default_rng(151)
    n = _LIGHTS_N * _LIGHTS_STRANDS
    xs = np.empty(n)
    ys = np.empty(n)
    for s, (top_f, sag_f) in enumerate(_LIGHTS_ROWS):
        off = 0.5 / _LIGHTS_N if s % 2 else 0.0
        xn = np.clip(np.linspace(0.05, 0.95, _LIGHTS_N) + off, 0.02, 0.98)
        sl = slice(s * _LIGHTS_N, (s + 1) * _LIGHTS_N)
        xs[sl] = xn * dc
        ys[sl] = _strand_y(dr, top_f, sag_f, xn)
    return {
        "x": xs, "y": ys,
        "band": np.tile(np.arange(_LIGHTS_N), _LIGHTS_STRANDS),
        "freq": rng.uniform(0.4, 1.1, n),
        "ph": rng.uniform(0.0, 2 * math.pi, n),
        "r0": rng.uniform(0.010, 0.016, n) * min(dr, dc),
        "peak": np.zeros(_LIGHTS_N),
        "rng": rng,
    }


_CASSETTE_BANDS = 8


