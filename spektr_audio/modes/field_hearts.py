"""Full-field modes: waterfall, plasma, and level meters."""

from __future__ import annotations

import math

import numpy as np

from ..analysis import resample_bands
from ..audio.drums import named
from ..render import (
    cell_max,
    pack_braille,
    pack_octant_bits,
)
from . import Ctx, empty, mode

_VAL_HEARTS = 24


def _val_state(ctx: Ctx) -> dict:
    return ctx.scratch("valentine", lambda: {
        "beat": 0.0, "dub": -1.0, "acc": 0.0,
        "hx": np.zeros(_VAL_HEARTS, dtype=np.float32),
        "hy": np.full(_VAL_HEARTS, 9.0, dtype=np.float32),
        "hs": np.zeros(_VAL_HEARTS, dtype=np.float32),
        "hv": np.zeros(_VAL_HEARTS, dtype=np.float32),
        "rng": np.random.default_rng(214),
    })


def _val_advance(ctx: Ctx, st: dict):
    """One frame of the music into the hearts: the beat's lub and dub, the big heart's scale, small
    hearts born, risen and shrunk. Returns the scale and each small heart still big enough as
    (x, y, size) in the picture's -1..1. The terminal's drawing and the tablet's GPU
    (``valentine_gpu``) both start from this."""
    rng = st["rng"]
    onsets = ctx.onsets

    bass = ctx.range(0.0, 0.22)

    if onsets:
        st["beat"] = min(1.6, st["beat"] + 0.85 + 0.5 * ctx.onset_strength)
        st["dub"] = ctx.t + 0.17
    if st["dub"] > 0.0 and ctx.t >= st["dub"]:
        st["beat"] = min(1.6, st["beat"] + 0.42)
        st["dub"] = -1.0
    st["beat"] *= math.exp(-max(ctx.dt, 0.0) / 0.11)
    beat = st["beat"]

    scale = 0.44 + 0.07 * bass + 0.15 * beat

    st["acc"] += (0.25 + ctx.energy * 1.1) * max(ctx.dt, 0.0)
    want = onsets
    if st["acc"] >= 1.0:
        st["acc"] -= 1.0
        want += 1
    if not want and not (st["hy"] <= 1.6).any():
        want = 1
    if want:
        free = np.flatnonzero(st["hy"] > 1.6)[:want]
        for i in free:
            st["hx"][i] = np.float32(rng.uniform(-0.95, 0.95))
            st["hy"][i] = np.float32(-0.25)
            st["hs"][i] = np.float32(rng.uniform(0.10, 0.19))
            st["hv"][i] = np.float32(rng.uniform(0.30, 0.62))

    alive = st["hy"] <= 1.6
    if alive.any():
        dt = np.float32(max(ctx.dt, 0.0))
        st["hy"][alive] += st["hv"][alive] * dt
        st["hx"][alive] += np.sin(st["hy"][alive] * np.float32(5.0)) * dt * np.float32(0.09)
        st["hs"][alive] *= np.float32(math.exp(-max(ctx.dt, 0.0) / 1.9))

    hearts = []
    for i in np.flatnonzero(alive):
        s = float(st["hs"][i])
        if s < 0.035:
            st["hy"][i] = 9.0
            continue
        hearts.append((float(st["hx"][i]), float(st["hy"][i]), s))
    return scale, hearts


def _valentine(ctx: Ctx, octant: bool):
    """A heart that actually beats, rather than a heart that pulses."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 12 or dc < 12:
        return empty(ctx.w, ctx.h)

    def geo():
        cx, cy = (dc - 1) / 2.0, (dr - 1) / 2.0
        sx = max(cx, 1.0)
        sy = max(cy, 1.0)
        x = (np.arange(dc, dtype=np.float32) - np.float32(cx)) / np.float32(sx)
        y = (np.float32(cy) - np.arange(dr, dtype=np.float32)) / np.float32(sy)
        gx, gy = x[None, :], y[:, None]

        na = 1024
        th = np.linspace(-math.pi, math.pi, na, endpoint=False)
        rs = np.linspace(0.02, 1.60, 640)[:, None]
        u = rs * np.cos(th)[None, :]
        v = rs * np.sin(th)[None, :] * np.float32(1.15)
        q = u * u + v * v - np.float32(1.0)
        ins = (q * q * q - u * u * v * v * v) <= 0.0
        idx = ins.shape[0] - 1 - np.argmax(ins[::-1], axis=0)
        r_h = np.where(ins.any(axis=0), rs[:, 0][idx], 0.02)

        w = gy + np.float32(0.05)
        rad = np.sqrt(gx * gx + w * w)
        ai = ((np.arctan2(w, gx) + math.pi) / (2.0 * math.pi) * na).astype(np.int32) % na
        # Each dot's distance in heart radii: fixed for the size, so gathered once, not a frame.
        rr = (rad / r_h[ai]).astype(np.float32)
        return gx, gy, rr, rr.min(axis=1), rr.min(axis=0), r_h

    gx, gy, rr, row_min, col_min, _r_h = ctx.scratch("valentine_geo", geo)
    st = _val_state(ctx)
    scale, hearts = _val_advance(ctx, st)

    inv = np.float32(1.0) / np.float32(scale)
    # The big heart, inside its own bounding box: no dot outside it can be within the heart.
    field = np.zeros((dr, dc), dtype=np.float32)
    rows = np.flatnonzero(row_min * inv <= np.float32(1.0))
    cols = np.flatnonzero(col_min * inv <= np.float32(1.0))
    if rows.size and cols.size:
        box = (slice(int(rows[0]), int(rows[-1]) + 1), slice(int(cols[0]), int(cols[-1]) + 1))
        t = rr[box] * inv
        depth = np.clip(np.float32(1.0) - t, np.float32(0.0), np.float32(1.0))
        field[box] = np.where(t <= np.float32(1.0), np.float32(0.45) + np.float32(0.55) * depth,
                              np.float32(0.0))

    for px, py, s in hearts:
        r = s * 1.6
        c0 = int(max(0, (px - r + 1.0) * 0.5 * (dc - 1)))
        c1 = int(min(dc, (px + r + 1.0) * 0.5 * (dc - 1) + 2))
        r0 = int(max(0, (1.0 - (py + r)) * 0.5 * (dr - 1)))
        r1 = int(min(dr, (1.0 - (py - r)) * 0.5 * (dr - 1) + 2))
        if c1 <= c0 or r1 <= r0:
            continue
        sx = (gx[:, c0:c1] - np.float32(px)) / np.float32(s)
        sy = (gy[r0:r1, :] - np.float32(py)) / np.float32(s) * np.float32(1.15)
        qq = sx * sx + sy * sy - np.float32(1.0)
        ff = qq * qq * qq - sx * sx * sy * sy * sy
        sub = field[r0:r1, c0:c1]
        np.maximum(sub, np.where(ff <= 0.0, np.float32(0.9), np.float32(0.0)), out=sub)

    lit = field > 0.0
    codes = pack_octant_bits(lit) if octant else pack_braille(lit)
    idx = ctx.ramp(np.clip(cell_max(field), 0.0, 1.0))
    return codes, idx


#: Floats in a ``valentine_gpu`` frame: the head, _VAL_HEARTS small hearts of four, the colours.
VAL_GPU_FLOATS = 16 + 4 * _VAL_HEARTS + 17


def valentine_gpu(ctx: Ctx) -> np.ndarray | None:
    """Valentine for a GPU (the Android app): the music advanced exactly as for the dots, then
    ``VAL_GPU_FLOATS`` float32. ``valentine_gpu_bytes`` sends the big heart's outline once (its
    radius at 1024 angles, float32), which the shader reads between angles. ``None`` when small.

    Head: design width and height, the big heart's scale, how many small hearts, 0s. A small heart:
    x, y (the picture's -1..1, up is +), size, 0. Then the colour for each sixteenth of light."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 12 or dc < 12:
        return None
    st = _val_state(ctx)
    scale, hearts = _val_advance(ctx, st)
    out = np.zeros(VAL_GPU_FLOATS, dtype=np.float64)
    hearts = hearts[:_VAL_HEARTS]
    out[:4] = (dc, dr, scale, len(hearts))
    for k, (px, py, size) in enumerate(hearts):
        out[16 + 4 * k:19 + 4 * k] = (px, py, size)
    out[16 + 4 * _VAL_HEARTS:] = ctx.ramp(np.arange(17, dtype=np.float32) / 16.0)
    return out.astype(np.float32)


def valentine_gpu_bytes(ctx: Ctx, town: bool) -> bytes:
    """After ``valentine_gpu``, with ``town``: the big heart's radius at 1024 angles from -pi."""
    if not town:
        return b""
    return _fine_outline(640, 1.0, 1.15, 0.0).astype("<f4").tobytes()


@mode("Valentine", group="fields",
      blurb="a heart that beats with the track, trailing smaller ones upward")
def valentine(ctx: Ctx):
    return _valentine(ctx, octant=False)


@mode("Valentine (o)", hidden=True, after="Valentine", group="fields",
      blurb="the same heart drawn solid instead of stippled — needs a terminal that draws Unicode 16 octants")
def valentine_fine(ctx: Ctx):
    """Valentine on octant cells."""
    return _valentine(ctx, octant=True)


_LOCKET_RINGS = 12


def _locket_geo(dr: int, dc: int) -> dict:
    """Locket's grid, built once per size."""
    cx, cy = (dc - 1) / 2.0, (dr - 1) / 2.0
    x = (np.arange(dc, dtype=np.float64) - cx) / max(cx, 1.0)
    y = (cy - np.arange(dr, dtype=np.float64)) / max(cy, 1.0)
    gx, gy = x[None, :], y[:, None]
    ang = np.arctan2(gy, gx)
    rad = np.sqrt(gx * gx + gy * gy)

    na = 1024
    th = np.linspace(-math.pi, math.pi, na, endpoint=False)
    rs = np.linspace(0.02, 1.60, 320)[:, None]
    u = (rs * np.cos(th)[None, :]) / 0.92
    v = (rs * np.sin(th)[None, :]) / 0.92 * 1.18 + 0.06
    q = u * u + v * v - 1.0
    ins = (q * q * q - u * u * v * v * v) <= 0.0
    idx = ins.shape[0] - 1 - np.argmax(ins[::-1], axis=0)
    r_h = np.where(ins.any(axis=0), rs[:, 0][idx], 0.02)
    ai = ((ang + math.pi) / (2 * math.pi) * na).astype(np.int32) % na
    turn = ((ang + math.pi * 0.5) / (2 * math.pi)) % 1.0
    nt = 256
    fold = 1.0 - np.abs(turn * 2.0 - 1.0)
    aidx = np.clip((fold * (nt - 1)).astype(np.int32), 0, nt - 1)
    scale = (rad / np.maximum(r_h[ai], 1e-3)).astype(np.float32)
    rmax = float(scale.max())

    nsc = 1024
    sidx = np.clip((scale * np.float32((nsc - 1) / max(rmax, 1e-6))
                    ).astype(np.int32), 0, nsc - 1).astype(np.int16)
    sc_at = np.linspace(0.0, rmax, nsc, dtype=np.float32)

    # Every dot sorted by (angle bin, scale). The rim is a band of scale in each bin, so the dots
    # it lights are one run per bin, found by binary search: a frame touches those, not all.
    flat = scale.ravel()
    ab = aidx.ravel().astype(np.float64)
    span = float(rmax) + 1.0
    by_angle = np.lexsort((flat, ab))
    key = ab[by_angle] * span + flat[by_angle].astype(np.float64)
    return {"scale": scale, "aidx": aidx, "nt": nt, "rmax": rmax,
            "sidx": sidx, "sc_at": sc_at, "nsc": nsc,
            "by_angle": by_angle, "akey": key, "span": span, "bins": np.arange(nt, dtype=np.float64),
            "glow": np.zeros(scale.shape, np.float32)}


def _runs(starts: np.ndarray, stops: np.ndarray) -> np.ndarray:
    """The positions start..stop-1 of every run, end to end."""
    n = np.maximum(stops - starts, 0)
    total = int(n.sum())
    if total == 0:
        return np.empty(0, dtype=np.int64)
    first = np.repeat(starts - np.concatenate(([0], np.cumsum(n)[:-1])), n)
    return first + np.arange(total)



def _band_table(ctx: Ctx, nt: int, bands: int = 8) -> np.ndarray:
    """The spectrum as a table over the heart's angle, ``nt`` entries long."""
    lv = resample_bands(ctx.bands, bands).astype(np.float32)
    top = bands - 1
    tpos = np.linspace(0.0, float(top), nt, dtype=np.float32)
    t0 = tpos.astype(np.int32)
    t1 = np.minimum(t0 + 1, top)
    tf = tpos - t0
    tf = (np.float32(1.0) - np.cos(tf * np.float32(math.pi))) * np.float32(0.5)
    return lv[t0] * (np.float32(1.0) - tf) + lv[t1] * tf


def _locket_rim(ctx: Ctx, _g: dict, core: float, beat: float) -> np.ndarray:
    """The resting heart's outline, swelling where its band is loud."""
    sfield = _g["scale"]
    band_t = _band_table(ctx, _g["nt"])

    rim_r_t = np.float32(core) * (np.float32(0.94) + np.float32(0.16) * band_t)
    rim_w_t = np.float32(0.020 + 0.018 * beat) + np.float32(0.016) * band_t
    val_t = (np.float32(0.45) + np.float32(0.30) * band_t
             + np.float32(0.25) * beat).astype(np.float32)
    # |scale - r| < w, bin by bin: the dots strictly between r - w and r + w in that bin's run.
    span, bins, key = _g["span"], _g["bins"], _g["akey"]
    lo = np.searchsorted(key, bins * span + (rim_r_t - rim_w_t - 1e-4), side="left")
    hi = np.searchsorted(key, bins * span + (rim_r_t + rim_w_t + 1e-4), side="right")
    pos = _runs(lo, hi)
    glow = _g["glow"]
    glow.fill(0.0)
    at = _g["by_angle"][pos]
    near = np.abs(sfield.ravel()[at] - rim_r_t[_g["aidx"].ravel()[at]]) < rim_w_t[_g["aidx"].ravel()[at]]
    at = at[near]
    glow.ravel()[at] = val_t[_g["aidx"].ravel()[at]]
    return glow


def _locket_out(ctx: Ctx, glow: np.ndarray):
    """Dots and colours for a heart field."""
    lit = glow > np.float32(0.10)
    codes = pack_braille(lit)

    cm = np.clip(cell_max(glow), 0.0, 1.0)
    np.multiply(cm, np.float32(10.0), out=cm)
    np.round(cm, 0, out=cm)
    np.multiply(cm, np.float32(1.0 / 10.0), out=cm)
    idx = ctx.ramp(cm)
    return codes, idx


@mode("Locket", group="fields", blurb="an outlined heart, pulsing rings of hearts outward on the beat")
def locket(ctx: Ctx):
    """Nothing but hearts."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 12 or dc < 16:
        return empty(ctx.w, ctx.h)
    _g = ctx.scratch("locket_geo", lambda: _locket_geo(dr, dc))
    core, beat, rings = _locket_advance(ctx, _g)
    glow = _locket_rim(ctx, _g, core, beat)
    return _locket_out(ctx, _locket_rings(_g, glow, rings))


def _locket_advance(ctx: Ctx, _g: dict):
    """One frame of the music into Locket: the beat, the resting heart's size, rings born on a hit
    (or now and then in quiet) and flown outward. Returns (core, beat, rings). The terminal's
    drawing and the tablet's GPU (``locket_gpu``) both start from this."""

    st = ctx.scratch("locket", lambda: {
        "z": np.zeros(_LOCKET_RINGS, dtype=np.float32),
        "r0": np.zeros(_LOCKET_RINGS, dtype=np.float32),
        "amp": np.zeros(_LOCKET_RINGS, dtype=np.float32),
        "spd": np.ones(_LOCKET_RINGS, dtype=np.float32),
        "beat": 0.0, "acc": 0.0, "since": 0.0,
        "rng": np.random.default_rng(214),
    })
    onsets = ctx.onsets
    bass = ctx.range(0.0, 0.22)

    st["beat"] *= math.exp(-max(ctx.dt, 0.0) / 0.14)
    if onsets:
        st["beat"] = min(1.5, st["beat"] + 0.8 + 0.5 * ctx.onset_strength)
    core = float(0.22 + 0.04 * bass + 0.05 * st["beat"])

    st["since"] = 0.0 if onsets else st["since"] + max(ctx.dt, 0.0)
    if onsets:
        st["acc"] = 0.0
    elif st["since"] > 1.2:
        st["acc"] += (0.25 + ctx.energy * 0.75) * max(ctx.dt, 0.0)
    want = onsets
    if st["acc"] >= 1.0:
        st["acc"] -= 1.0
        want += 1
    if not want and not (st["z"] > 0.0).any():
        want = 1
    if want:
        slots = list(np.flatnonzero(st["z"] <= 0.0)[:want])
        short = want - len(slots)
        if short > 0:
            busy = np.flatnonzero(st["z"] > 0.0)
            if busy.size:
                slots.extend(busy[np.argsort(st["z"][busy])][:short])
        born = np.float32(core * 0.80)
        for i in slots:
            st["z"][i] = np.float32(1.0)
            st["r0"][i] = born
            st["amp"][i] = np.float32(0.55 + 0.45 * min(1.0, ctx.onset_strength))
            st["spd"][i] = np.float32(st["rng"].uniform(0.82, 1.22))

    live = st["z"] > 0.0
    if live.any():
        lam = np.float32(0.95 + ctx.energy * 0.90)
        st["z"][live] *= np.exp(-lam * st["spd"][live] * np.float32(max(ctx.dt, 0.0)))
        st["z"][st["z"] <= 0.02] = 0.0
        gone = (st["z"] > 0.0) & (st["r0"] > st["z"] * np.float32(_g["rmax"]))
        st["z"][gone] = np.float32(0.0)
    return core, st["beat"], _locket_ring_list(st)


def _locket_ring_list(st: dict) -> list:
    """Locket's live rings as (scale, width, light, 2): a soft band 1 - (d / width)^2."""
    rings = []
    for i in np.flatnonzero(st["z"] > 0.0):
        z = float(st["z"][i])
        rings.append((float(st["r0"][i]) / z, 0.014 + 0.055 * (1.0 - z),
                      float(st["amp"][i]) * (0.30 + 0.70 * z) * min(1.0, (1.0 - z) / 0.10), 2))
    return rings


def _locket_rings(_g: dict, glow: np.ndarray, rings: list) -> np.ndarray:
    """The rings into the glow, through a table over the heart's scale (1024 steps)."""
    sc_at = _g["sc_at"]
    lut = None
    for sc, w, a, power in rings:
        if power == 2:
            d = np.abs(sc_at - np.float32(sc))
            band = d < np.float32(w)
            if not band.any():
                continue
            dm = d * np.float32(1.0 / w)
            ring = np.where(band, np.float32(a) * (np.float32(1.0) - dm * dm), np.float32(0.0))
        else:
            d = np.abs(sc_at - np.float32(sc)) / np.float32(w)
            ring = np.where(d < 1.0, np.float32(a) * (np.float32(1.0) - d * d * d), np.float32(0.0))
        lut = ring if lut is None else np.maximum(lut, ring)
    if lut is not None:
        np.maximum(glow, lut[_g["sidx"]].astype(np.float32), out=glow)
    return glow










_SHOT_RINGS = 12

_SHOT = {"kick": (1.8, 1.0), "snare": (1.2, 0.9), "hat": (0.6, 0.7)}

_SHOT_BEATS = 2.5

_SHOT_LIFE_RANGE = (0.9, 2.2)
_SHOT_LIFE_S = 1.4

_SHOT_WIDTH = 0.024

#: Where a ring ends, past the farthest corner (in heart radii, times the farthest dot's): until
#: 2026-11-24 it ended at 1.3 heart radii and the rings faded out short of the screen's edge.
_RING_END = 1.08

_ON_BEAT = 0.2

_STREAM_QUIET = 0.06
_STREAM_LOUD = 0.35

_STREAM_FREE_S = 0.28


@mode("Locket Beat", group="fields", after="Locket",
      blurb="the locket heart, sending out a steady stream of rings, bright on every beat")
def locket_beat(ctx: Ctx):
    """``Locket`` sending out a steady stream of rings, in time with the music."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 12 or dc < 16:
        return empty(ctx.w, ctx.h)
    _g = ctx.scratch("locket_geo", lambda: _locket_geo(dr, dc))
    core, beat, rings = _locket_beat_advance(ctx, _g)
    glow = _locket_rim(ctx, _g, core, beat)
    return _locket_out(ctx, _locket_rings(_g, glow, rings))


def _locket_beat_advance(ctx: Ctx, _g: dict):
    """One frame of the music into Locket Beat: rings sent on the beat and streamed between beats,
    a hit's ring by its drum. Returns (core, beat, rings) as ``_locket_advance``."""
    st = ctx.scratch("locket_beat", lambda: {
        "born": np.full(_SHOT_RINGS, -99.0), "r0": np.zeros(_SHOT_RINGS),
        "amp": np.zeros(_SHOT_RINGS), "wide": np.ones(_SHOT_RINGS),
        "life": np.full(_SHOT_RINGS, _SHOT_LIFE_S), "beat": 0.0,
        "phase": 0.0, "sub": 0, "last": -1, "free": 0.0, "level": 0.0,
        "heard": -99.0,
    })

    dt = max(ctx.dt, 0.0)
    st["beat"] *= math.exp(-dt / 0.14)
    bass = ctx.range(0.0, 0.22)
    core = float(0.22 + 0.04 * bass + 0.05 * st["beat"])
    now_level = 0.0 if ctx.silent else float(ctx.energy)
    if not ctx.silent and now_level > 0.0:
        st["heard"] = ctx.t
    st["level"] = max(now_level, st["level"] * math.exp(-dt / 0.6))
    level = st["level"]
    playing = ctx.t - st["heard"] < 1.0
    tempo = float(ctx.tempo_bpm)
    period = 60.0 / tempo if tempo > 0.0 else 0.0
    lo, hi = _SHOT_LIFE_RANGE
    life = min(hi, max(lo, period * _SHOT_BEATS)) if period else _SHOT_LIFE_S

    def send(amp: float, wide: float, pump: float) -> int:
        slot = int(np.argmin(st["born"]))
        st["born"][slot] = ctx.t
        st["r0"][slot] = core
        st["amp"][slot] = amp
        st["wide"][slot] = wide
        st["life"][slot] = life
        st["beat"] = min(1.5, st["beat"] + pump)
        return slot

    def stream_ring() -> None:
        send(0.3 + 0.6 * min(1.0, level * 2.0), 0.7, 0.0)

    def weight(hit: list[str], strength: float) -> tuple[float, float]:
        wide, bright = _SHOT[hit[0]] if hit else (1.0, 0.85)
        return bright * (0.55 + 0.45 * strength), wide

    per_beat = 0 if level < _STREAM_QUIET else (4 if level >= _STREAM_LOUD else 2)

    phase = float(ctx.beat_phase)
    if period:
        if phase < st["phase"] - 0.5:
            if playing or ctx.onsets:
                st["last"] = send(0.75, 1.0, 1.0)
            st["sub"] = 0
        elif per_beat:
            sub = int(phase * per_beat)
            if sub > st["sub"]:
                stream_ring()
            st["sub"] = sub
        st["phase"] = phase
    elif per_beat:
        st["free"] += dt
        every = _STREAM_FREE_S * (0.5 if per_beat == 4 else 1.0)
        if st["free"] >= every:
            st["free"] = 0.0
            stream_ring()

    if ctx.onsets:
        strength = min(1.0, float(ctx.onset_strength))
        amp, wide = weight(named(ctx.drums or {}), strength)
        near = min(phase, 1.0 - phase) if period else 1.0
        newest = st["last"]
        if period and near <= _ON_BEAT and newest >= 0 \
                and ctx.t - st["born"][newest] <= _ON_BEAT * period:
            st["amp"][newest] = max(st["amp"][newest], amp)
            st["wide"][newest] = wide
            st["beat"] = min(1.5, st["beat"] + 0.3 * strength)
        elif not period or near > _ON_BEAT:
            st["last"] = send(amp * (1.0 if not period else 0.8), wide, 0.6 + 0.5 * amp)

    rings = []
    for i in range(_SHOT_RINGS):
        age = ctx.t - st["born"][i]
        span = float(st["life"][i])
        if not (0.0 <= age < span):
            continue
        u = age / span
        start = float(st["r0"][i])
        end = _RING_END * _g["rmax"]
        rings.append((start + (end - start) * (1.0 - (1.0 - u) ** 2.0),
                      _SHOT_WIDTH * float(st["wide"][i]) * (1.0 + 0.5 * u),
                      float(st["amp"][i]) * (1.0 - u) * min(1.0, age / 0.04), 3))
    return core, st["beat"], rings


#: Floats in a Locket frame: the head, the 8 bands, 12 rings of four, the colour table.
LOCKET_GPU_FLOATS = 16 + 8 + 4 * 12 + 17


def _locket_frame(ctx: Ctx, core: float, beat: float, rings: list) -> np.ndarray:
    dr, dc = ctx.dot_rows, ctx.dot_cols
    out = np.zeros(LOCKET_GPU_FLOATS, dtype=np.float64)
    rings = rings[:12]
    out[:5] = (dc, dr, core, beat, len(rings))
    out[16:24] = resample_bands(ctx.bands, 8)
    for k, ring in enumerate(rings):
        out[24 + 4 * k:28 + 4 * k] = ring
    out[24 + 48:] = ctx.ramp(np.arange(17, dtype=np.float32) / 16.0)
    return out.astype(np.float32)


def locket_gpu(ctx: Ctx) -> np.ndarray | None:
    """Locket for a GPU (the Android app): the music advanced exactly as for the dots, then
    ``LOCKET_GPU_FLOATS`` float32; ``locket_gpu_bytes`` sends the heart's outline once (radius at
    1024 angles). The shader measures every pixel in heart radii, draws the rim by its band and the
    rings by their profile. Head: design width and height, the resting heart's size, the beat, how
    many rings, 0s. Then the 8 bands; then each ring as (heart radii, width, light, profile power);
    then the colours."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 12 or dc < 16:
        return None
    _g = ctx.scratch("locket_geo", lambda: _locket_geo(dr, dc))
    return _locket_frame(ctx, *_locket_advance(ctx, _g))


def locket_beat_gpu(ctx: Ctx) -> np.ndarray | None:
    """Locket Beat for a GPU: as ``locket_gpu``, its rings streamed in time."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 12 or dc < 16:
        return None
    _g = ctx.scratch("locket_geo", lambda: _locket_geo(dr, dc))
    return _locket_frame(ctx, *_locket_beat_advance(ctx, _g))


def _fine_outline(rows: int, size: float, stretch: float, lift: float) -> np.ndarray:
    """A heart's radius at 1024 angles from -pi: the terminal's table (``rows`` steps out to 1.6),
    then each angle's edge found by bisection between its last inside step and the next. The
    table's steps, magnified on a big screen, rippled the outer rings."""
    th = np.linspace(-math.pi, math.pi, 1024, endpoint=False)
    rs = np.linspace(0.02, 1.60, rows)

    def inside(r):
        u = r * np.cos(th) / size
        v = r * np.sin(th) / size * stretch + lift
        q = u * u + v * v - 1.0
        return (q * q * q - u * u * v * v * v) <= 0.0

    ins = np.stack([inside(np.full(th.size, r)) for r in rs])
    idx = ins.shape[0] - 1 - np.argmax(ins[::-1], axis=0)
    lo = rs[idx].copy()
    hi = rs[np.minimum(idx + 1, rows - 1)].copy()
    for _ in range(30):
        mid = 0.5 * (lo + hi)
        ok = inside(mid)
        lo = np.where(ok, mid, lo)
        hi = np.where(ok, hi, mid)
    return np.where(ins.any(axis=0), lo, 0.02)


def locket_gpu_bytes(ctx: Ctx, town: bool) -> bytes:
    """With ``town``: the locket heart's radius at 1024 angles from -pi, float32 (fine)."""
    if not town:
        return b""
    return _fine_outline(320, 0.92, 1.18, 0.06).astype("<f4").tobytes()


locket_beat_gpu_bytes = locket_gpu_bytes
