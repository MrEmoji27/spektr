"""Dot-field modes: sparkle, fire, and polar geometry."""

from __future__ import annotations

import math

import numpy as np

from ..render import cell_hilo, cell_max, frac, noise, pack_braille, pack_octant, pack_octant_bits
from . import (
    Ctx,
    band_columns,
    empty,
    hit_band_of,
    hit_cols,
    mode,
    spread,
)
from . import (
    angular_lut as _angular_lut,
)
from . import (
    polar_grid as _polar,
)

_INV24 = np.float32(1.0 / 0x1000000)


def _noise_at(rows: np.ndarray, cols: np.ndarray, seed: int) -> np.ndarray:
    """``render.noise`` evaluated at explicit (row, col) positions."""
    with np.errstate(over="ignore"):
        h = rows * np.uint32(6271) + cols * np.uint32(3037)
        h = h + np.uint32((int(seed) * 104729) & 0xFFFFFFFF)
        h ^= h >> np.uint32(16)
        h *= np.uint32(0x45D9F3B)
        h ^= h >> np.uint32(16)
    return (h & np.uint32(0xFFFFFF)).astype(np.float32) * _INV24


@mode("Scatter", group="particles", blurb="density sparkle, thicker where it's loud")
def scatter(ctx: Ctx):
    dr, dc = ctx.dot_rows, ctx.dot_cols
    level = spread(ctx.display_bands(), dc)[None, :]
    fade = (0.5 + 0.5 * np.arange(dr) / max(1, dr - 1))[:, None]
    density = level * level * fade
    if ctx.hits is not None:
        # Where a hit lands the sparkle thickens.
        density = np.minimum(density * (1.0 + 0.9 * hit_cols(ctx, dc))[None, :], 1.0)
    dots = noise((dr, dc), ctx.frame) < density
    codes = pack_braille(dots)
    return codes, ctx.ramp(cell_max(density))


@mode("Flame", group="particles", blurb="fire, licking upward from each band")
def flame(ctx: Ctx):
    dr, dc = ctx.dot_rows, ctx.dot_cols
    n = ctx.n_display
    band_of = np.minimum((np.arange(dc) * n) // dc, n - 1)
    lvl = ctx.display_bands(n)[band_of][None, :].astype(np.float32)
    if ctx.hits is not None:
        # A hit makes the flames in its band leap.
        lvl = np.minimum(lvl + 0.22 * hit_cols(ctx, dc)[None, :], 1.0)

    maxlvl = float(lvl.max())
    top = int(math.ceil((dr - 1) * (1.0 - maxlvl)))
    y = ((dr - 1 - np.arange(top, dr)) / max(1, dr - 1)).astype(np.float32)[:, None]
    alive = y <= lvl

    seg = max(1.0, dc / n)
    centre = (band_of * seg + seg / 2.0).astype(np.float32)[None, :]

    a = np.float32(ctx.t * 9.0) + y * np.float32(6.0)
    b = (band_of * np.float32(2.1))[None, :]
    wobble = (np.sin(a) * np.cos(b) + np.cos(a) * np.sin(b)) * np.float32(1.5)
    tip = np.float32(1.0) - y / np.maximum(lvl, np.float32(0.01))
    fw = (np.float32(0.3) + np.float32(0.7) * tip) * np.float32(seg / 2.0)

    edge = np.abs(np.arange(dc, dtype=np.float32)[None, :] - centre + np.float32(0.5) - wobble)
    np.divide(edge, fw, out=edge, where=fw != 0)

    solid = alive & (edge < 0.7)
    flick = alive & (edge >= 0.7) & (edge < 1.0)
    dots = np.zeros((dr, dc), dtype=bool)
    dots[top:] = solid
    fy, fx = np.nonzero(flick)
    if fy.size:
        dots[top + fy, fx] |= _noise_at((fy + top).astype(np.uint32), fx.astype(np.uint32), ctx.frame + 31) < np.float32(0.6)

    codes = pack_braille(dots)
    heat = np.zeros((dr, dc), dtype=np.float32)
    heat[top:] = tip * dots[top:]
    cidx = ctx.ramp(cell_max(heat))
    return codes, cidx


_PULSE_WAVES = 2

_PULSE_LIFE = 0.22

_PULSE_BLAST = 0.4


@mode("Pulse", group="particles", blurb="a radial blob with shockwaves thrown off the beat")
def pulse(ctx: Ctx):
    """A dithered radial blob whose edge is the spectrum, ringing on kicks."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    dist, turn, max_r = _polar(ctx)
    n = min(16, ctx.n_display)

    avg = ctx.energy
    spin = ctx.t * (0.10 + avg * 0.30)
    lut, _ = _angular_lut(ctx, turn[:1, :1], n, spin)
    r_lut = max_r * (0.1 + 0.9 * lut * lut)
    halo_lut = lut * np.float32(0.4)
    if ctx.hits is not None:
        env = ctx.hit_env()
        r_lut = r_lut * np.float32(1.0 + 0.15 * float(env[0]))
        halo_lut = halo_lut * np.float32(1.0 + 1.2 * float(max(env[3], env[4])))

    # Nothing past the blob's widest radius and its halo (hv is 0 four dots out) can light, so
    # the blob is worked out in that radius's bounding box only. Exact: outside it every value
    # is the zero the full grid would have had.
    span = ctx.scratch("pulse_span", lambda: (dist.min(axis=1), dist.min(axis=0)))
    reach_r = float(r_lut.max()) + 5.0
    rows = np.flatnonzero(span[0] <= reach_r)
    cols = np.flatnonzero(span[1] <= reach_r)
    box = (slice(int(rows[0]), int(rows[-1]) + 1), slice(int(cols[0]), int(cols[-1]) + 1))
    _, idx = _angular_lut(ctx, turn[box], n, spin)
    r = r_lut[idx]

    st = ctx.scratch(
        "pulse",
        lambda: {
            "born": np.full(_PULSE_WAVES, -99.0),
            "amp": np.zeros(_PULSE_WAVES),
            "rim": np.zeros(_PULSE_WAVES),
            "acc": 0.0,
        },
    )
    st["acc"] += (0.8 + ctx.energy * 5.0) * ctx.dt
    due = st["acc"] >= 1.0 or st["born"].max() < 0.0
    if due:
        st["acc"] = max(0.0, st["acc"] - 1.0)
    if (ctx.onsets or due) and (ctx.t - st["born"].max()) > 0.12:
        slot = int(np.argmin(st["born"]))
        st["born"][slot] = ctx.t
        strength = ctx.onset_strength if ctx.onsets else min(1.0, ctx.energy * 1.4)
        st["amp"][slot] = float(np.clip(0.35 + strength * 0.9, 0.0, 1.0))
        st["rim"][slot] = float(r_lut[_angular_lut(ctx, turn, n, spin)[1]].mean())

    nz = ctx.scratch(
        "pulse_grain", lambda: np.random.default_rng(419).random((dr, dc)).astype(np.float32)
    )

    d, g = dist[box], nz[box]
    inside = d <= r
    p = np.where(inside, d / r, np.float32(0.0))
    blob = inside & ((p > 0.45) | (g < 0.3 + p * 0.7))
    hv = np.clip(1.0 - (d - r) * 0.25, 0.0, 1.0)
    hv *= halo_lut[idx]
    blob |= (~inside) & (g < hv)
    lit = np.zeros((dr, dc), dtype=bool)
    lit[box] = blob
    prox = np.zeros((dr, dc), dtype=p.dtype)
    prox[box] = p
    core = dist < 1.0

    for k in range(_PULSE_WAVES):
        age = ctx.t - st["born"][k]
        if not (0.0 <= age < _PULSE_LIFE):
            continue
        phase = age / _PULSE_LIFE
        strength = float(st["amp"][k]) * (1.0 - phase)
        if strength <= 0.06:
            continue
        band = 1.0 + strength * 3.0
        radius = st["rim"][k] + (max_r - st["rim"][k]) * (phase ** _PULSE_BLAST)
        reach = radius + band
        r0 = max(0, int(dr * 0.5 - reach))
        r1 = min(dr, int(dr * 0.5 + reach) + 2)
        if r1 <= r0:
            continue
        rows = lit[r0:r1]
        edge = np.abs(dist[r0:r1] - radius)
        wy, wx = np.nonzero(edge < band)
        if wy.size:
            rows[wy, wx] |= nz[r0:r1][wy, wx] < (1.0 - edge[wy, wx] / band) * strength

    lit |= core
    codes = pack_braille(lit)
    heat = prox * lit
    heat[core] = 0.2
    cidx = ctx.ramp(cell_max(heat))
    return codes, cidx


def _arcs_advance(ctx: Ctx):
    """Arcs' rings follow their bands' peaks, which fall 1.5 a second. Returns (rings, peaks)."""
    n = int(min(12, max(4, ctx.n_display // 2)))
    lv = ctx.display_bands(n).astype(np.float32)
    if ctx.hits is not None:
        lv = np.minimum(lv + np.float32(0.25) * ctx.hit_env()[hit_band_of(n)], np.float32(1.0))
    st = ctx.scratch("arcs_peak", lambda: np.zeros(n, dtype=np.float32))
    if st.shape[0] != n:
        st = np.zeros(n, dtype=np.float32)
        ctx.state[("arcs_peak", ctx.w, ctx.h)] = st
    np.maximum(st - np.float32(1.5 * ctx.dt), lv, out=st)
    return n, st


#: Floats in a ``radial_gpu`` / ``arcs_gpu`` frame: the head, 24 slots, the colour table.
POLAR_GPU_FLOATS = 16 + 48 + 17


def radial_gpu(ctx: Ctx):
    """Radial for a GPU (the Android app): ``POLAR_GPU_FLOATS`` float32; the shader draws every spoke
    at the screen's own detail. Head: design width and height, how many bands, the spin, the gain
    (pulse and the lowest hit), 0s. Then the bands (24 slots), 24 0s, the colours."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 8 or dc < 8:
        return None
    n = min(24, max(8, ctx.n_display))
    gain = 1.0 + 0.12 * ctx.pulse + 0.15 * float(ctx.hit_env()[0])
    out = np.zeros(POLAR_GPU_FLOATS, dtype=np.float64)
    out[:5] = (dc, dr, n, (ctx.t * 0.04) % 1.0, gain)
    out[16:16 + n] = ctx.display_bands(n)
    out[64:] = ctx.ramp(np.arange(17, dtype=np.float32) / 16.0)
    return out.astype(np.float32)


def arcs_gpu(ctx: Ctx):
    """Arcs for a GPU: the peaks advanced exactly as for the dots, then ``POLAR_GPU_FLOATS`` float32.
    Head: design width and height, how many rings, the spin, how many angular bands, 0s. Then each
    ring as (radius, width, light) in shares of the radius (up to 12, 36 slots), the angular bands
    (12 slots), the colours."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 8 or dc < 8:
        return None
    n, st = _arcs_advance(ctx)
    out = np.zeros(POLAR_GPU_FLOATS, dtype=np.float64)
    out[:5] = (dc, dr, n, (ctx.t * 0.05) % 1.0, min(12, n))
    for j in range(n):
        level = float(st[j])
        out[16 + 3 * j:19 + 3 * j] = (0.12 + 0.84 * level + 0.012 * math.sin(ctx.t * 1.7 + j * 0.8),
                                      0.010 + 0.028 * level, 0.30 + 0.70 * level)
    out[52:52 + min(12, n)] = ctx.display_bands(min(12, n))
    out[64:] = ctx.ramp(np.arange(17, dtype=np.float32) / 16.0)
    return out.astype(np.float32)


@mode("Arcs", group="particles", blurb="hollow rings, one per band, pushed out by level")
def arcs(ctx: Ctx):
    """Concentric rings whose radius is a band's level."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 8 or dc < 8:
        return empty(ctx.w, ctx.h)

    dist, turn, max_r = _polar(ctx)
    n, st = _arcs_advance(ctx)

    steps = 512
    u = np.linspace(0.0, 1.0, steps, endpoint=False, dtype=np.float32)
    lut = np.zeros(steps, dtype=np.float32)
    for j in range(n):
        level = float(st[j])
        breath = 0.012 * math.sin(ctx.t * 1.7 + j * 0.8)
        r = 0.12 + 0.84 * level + breath
        width = 0.010 + 0.028 * level
        near = np.abs(u - r)
        np.maximum(
            lut,
            np.where(near < width, (1.0 - near / width) * (0.30 + 0.70 * level), 0.0),
            out=lut,
        )

    ridx = ctx.scratch(
        "arcs_ridx",
        lambda: np.clip(
            (dist * np.float32(steps / max_r)).astype(np.int32), 0, steps - 1
        ),
    )
    ring = lut[ridx]

    # The angular scale is 0.55..1, so a dot the rings leave at 0.06 or under can never light:
    # the angle is looked up only for the dots that can.
    cand = np.flatnonzero(ring > 0.06)
    alut, aidx = _angular_lut(ctx, turn.ravel()[cand], min(12, n), ctx.t * 0.05)
    mod = alut[aidx] * np.float32(0.45) + np.float32(0.55)
    heat = np.zeros_like(ring)
    heat.ravel()[cand] = ring.ravel()[cand] * mod

    lit = heat > 0.06
    codes = pack_braille(lit)
    shade = cell_max(heat * lit)
    shade *= np.float32(12.0)
    np.round(shade, 0, out=shade)
    shade *= np.float32(1.0 / 12.0)
    return codes, ctx.ramp(shade)


def _ring_offsets(radius: int) -> tuple[np.ndarray, np.ndarray]:
    ys = np.arange(-radius, radius + 1)
    xs = np.arange(-2 * radius, 2 * radius + 1)
    dy, dx = np.meshgrid(ys, xs, indexing="ij")
    d = np.sqrt(dy * dy + (dx * 0.5) ** 2)
    ring = (np.abs(d - radius) < 0.55) if radius > 1 else (d <= radius)
    return dy[ring].astype(np.int32), dx[ring].astype(np.int32)


_BUBBLE_RINGS = {r: _ring_offsets(r) for r in (1, 2, 3, 4)}


@mode("Bubbles", group="particles", blurb="bubbles from the low end, popping at the top")
def bubbles(ctx: Ctx):
    """Rising outlines that burst at the surface, fed by the bass."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 12 or dc < 12:
        return empty(ctx.w, ctx.h)

    cap = int(np.clip(dc // 6, 12, 140))

    def spawn_state():
        return {
            "y": np.full(cap, -1.0),
            "x": np.zeros(cap),
            "r": np.zeros(cap),
            "spd": np.zeros(cap),
            "pop": np.zeros(cap),
            "wfreq": np.zeros(cap),
            "wph": np.zeros(cap),
            "acc": 0.0,
            "rng": np.random.default_rng(23),
        }

    st = ctx.scratch("bubbles", spawn_state)
    rng = st["rng"]
    alive = st["y"] >= 0.0

    rising = alive & (st["pop"] <= 0.0)
    st["y"][rising] -= st["spd"][rising] * ctx.dt

    burst = rising & (st["y"] <= st["r"] + 1.0)
    st["pop"][burst] = 0.16
    popping = alive & (st["pop"] > 0.0)
    st["pop"][popping] -= ctx.dt
    st["y"][alive & (st["pop"] <= 0.0) & ~rising] = -1.0

    lows = ctx.range(0.0, 0.18)
    st["acc"] += lows * lows * 90.0 * ctx.dt
    for band, strength in ctx.fresh_hits():
        if band == 0:
            st["acc"] += 2.0 + 3.0 * strength
        elif band >= 3:
            up = np.flatnonzero((st["y"] >= 0.0) & (st["pop"] <= 0.0))
            if up.size:
                st["pop"][up[np.argsort(st["y"][up])[:2]]] = 0.16
    want = int(st["acc"])
    if want:
        st["acc"] -= want
        free = np.flatnonzero(st["y"] < 0.0)[:want]
        if free.size:
            k = free.size
            st["y"][free] = dr - 1.0 - rng.uniform(0.0, dr * 0.05, k)
            st["x"][free] = rng.uniform(0.0, dc - 1.0, k)
            st["r"][free] = rng.integers(1, 5, k)
            st["spd"][free] = rng.uniform(0.18, 0.42, k) * dr * (0.6 + lows)
            st["wfreq"][free] = rng.uniform(1.4, 3.2, k)
            st["wph"][free] = rng.uniform(0.0, 2 * math.pi, k)

    field = np.zeros((dr, dc), dtype=np.float64)
    live = np.flatnonzero(st["y"] >= 0.0)
    if live.size:
        ys = np.rint(st["y"][live]).astype(np.int32)
        radii = st["r"][live].astype(np.int32)
        wobble_amp = (dr * 0.018) / np.maximum(radii.astype(np.float64), 1.0)
        wobble = np.sin(ctx.t * st["wfreq"][live] + st["wph"][live]) * wobble_amp
        xs = np.rint(st["x"][live] + wobble).astype(np.int32)
        grow = np.where(st["pop"][live] > 0.0, 1.0 + (0.16 - st["pop"][live]) * 9.0, 1.0)
        bright = np.where(
            st["pop"][live] > 0.0,
            st["pop"][live] / 0.16,
            0.35 + 0.65 * (1.0 - st["y"][live] / max(1.0, dr - 1.0)),
        )
        drawn = np.clip(np.rint(radii * grow).astype(np.int32), 1, 4)

        for size, (dy, dx) in _BUBBLE_RINGS.items():
            sel = drawn == size
            if not sel.any():
                continue
            py = ys[sel][:, None] + dy[None, :]
            px = xs[sel][:, None] + dx[None, :]
            ok = (py >= 0) & (py < dr) & (px >= 0) & (px < dc)
            vals = np.repeat(bright[sel][:, None], dy.size, axis=1)
            np.maximum.at(field, (py[ok], px[ok]), vals[ok])

    mids = ctx.range(0.25, 0.60)
    sx = np.arange(0, dc, 2)
    ripple = np.sin(sx * (14.0 / max(dc, 1)) + ctx.t * 1.4) * min(0.95, 0.4 + mids * 1.1)
    srow = np.clip(np.rint(1.5 + ripple).astype(np.int32), 0, dr - 1)
    field[srow, sx] = np.maximum(field[srow, sx], 0.34 + 0.46 * mids)

    np.clip(field, 0.0, 1.0, out=field)
    dots = field > 0.05
    codes = pack_braille(dots)
    cidx = ctx.ramp(cell_max(field))
    return codes, cidx


def _radial(ctx: Ctx, octant: bool):
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 8 or dc < 8:
        return empty(ctx.w, ctx.h)

    dist, turn, max_r = _polar(ctx)
    n = min(24, max(8, ctx.n_display))
    lut, _ = _angular_lut(ctx, turn[:1, :1], n, ctx.t * 0.04)

    inner = max_r * 0.18
    def build():
        wedge = frac(turn * n)
        return {
            "n": n,
            "outside": (dist >= inner) & ~((wedge < 0.06) | (wedge > 0.94)),
            "ring": np.abs(dist - inner) < 0.9,
            "from_inner": dist - inner,
        }

    key = "radial_geo" if not octant else "radial_geo_fine"
    geo = ctx.scratch(key, build)
    if geo["n"] != n:
        geo = build()
        ctx.state[(key, ctx.w, ctx.h)] = geo

    span_lut = (max_r - inner) * lut * np.float32(1.0 + 0.12 * ctx.pulse
                                                  + 0.15 * float(ctx.hit_env()[0]))

    # Nothing past the longest spoke (or the inner ring) lights: work in that radius's box.
    rim = ctx.scratch("radial_span", lambda: (dist.min(axis=1), dist.min(axis=0)))
    reach = max(inner + float(span_lut.max()), inner + 0.9) + 1.0
    rows = np.flatnonzero(rim[0] <= reach)
    cols = np.flatnonzero(rim[1] <= reach)
    box = (slice(int(rows[0]), int(rows[-1]) + 1), slice(int(cols[0]), int(cols[-1]) + 1))
    _, idx = _angular_lut(ctx, turn[box], n, ctx.t * 0.04)
    outer = inner + span_lut[idx]

    lit_b = (dist[box] <= outer) & geo["outside"][box]
    lit_b |= geo["ring"][box]
    heat_b = np.where(lit_b, np.clip(geo["from_inner"][box] / np.maximum(span_lut, 1e-6)[idx], 0, 1), 0.0)
    lit = np.zeros((dr, dc), dtype=bool)
    lit[box] = lit_b
    heat = np.zeros((dr, dc), dtype=heat_b.dtype)
    heat[box] = heat_b
    if octant:
        lo_cell, hi_cell = cell_hilo(heat)
        codes = pack_octant(heat, lo_cell, hi_cell)
        return codes, ctx.ramp(hi_cell), ctx.ramp(lo_cell)
    codes = pack_braille(lit)
    cidx = ctx.ramp(cell_max(heat))
    return codes, cidx


@mode("Radial", group="particles", blurb="the spectrum wrapped into a circle")
def radial(ctx: Ctx):
    return _radial(ctx, octant=False)


@mode("Radial (o)", hidden=True, after="Radial", group="particles",
      blurb="the same ring as a solid field at two colours a cell — needs a terminal that draws Unicode 16 octants")
def radial_fine(ctx: Ctx):
    """Radial on octant cells."""
    return _radial(ctx, octant=True)


_BEAM_DOTS = 1.7

_SWEEP_GLOW = 0.07


def _sonar_circ(ctx: Ctx, dist: np.ndarray) -> np.ndarray:
    """Arc length per turn of angular offset — cached, it only depends on radius."""
    return ctx.scratch(
        "sonar_circ",
        lambda: (np.float32(2.0 * math.pi) * np.maximum(dist, np.float32(1.0))).astype(
            np.float32
        ),
    )


_SONAR_NEAR = 10.0
#: The widest the beam gets past _SONAR_NEAR, in turns: _BEAM_DOTS of arc over the circumference
#: there (0.0271), and some margin.
_SONAR_SLICE = 0.03


def _sonar_sort(dist: np.ndarray, turn: np.ndarray):
    """Dots near the centre, and the rest sorted by angle with their angles."""
    flat_d, flat_t = dist.ravel(), turn.ravel()
    near = np.flatnonzero(flat_d < _SONAR_NEAR)
    far = np.flatnonzero(flat_d >= _SONAR_NEAR)
    order = far[np.argsort(flat_t[far], kind="stable")]
    return near, order, flat_t[order]


def _sonar(ctx: Ctx, octant: bool):
    """A ship's sonar scope, not another way to draw a spectrum."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 8 or dc < 8:
        return empty(ctx.w, ctx.h)

    dist, turn, max_r = _polar(ctx)
    n = min(24, max(8, ctx.n_display))

    buf = ctx.scratch(
        "sonar_buf" if not octant else "sonar_buf_fine",
        lambda: np.zeros((dr, dc), dtype=np.float32),
    )

    sweep = frac(ctx.t * 0.15)
    # A kick makes the echoes linger.
    decay = float(np.exp(-max(ctx.dt, 0.0) / (0.9 + 0.5 * ctx.pulse + 0.6 * float(ctx.hit_env()[0]))))
    buf *= decay

    # The beam is a thin wedge: only dots whose angle is near the sweep can be in it. Dots are
    # sorted by angle once per size; past _SONAR_NEAR dots out the wedge is under _SONAR_SLICE
    # of a turn wide, so a binary search finds them. The few dots nearer the centre, where it
    # is wider, are always tested. The same test as before decides, on far fewer dots.
    near, order, sorted_turn = ctx.scratch("sonar_sort", lambda: _sonar_sort(dist, turn))
    lo, hi = sweep - _SONAR_SLICE, sweep + _SONAR_SLICE
    spans = [(lo, hi)] if 0.0 <= lo and hi <= 1.0 else (
        [(0.0, hi), (lo + 1.0, 1.0)] if lo < 0.0 else [(lo, 1.0), (0.0, hi - 1.0)])
    parts = [near]
    for a0, a1 in spans:
        parts.append(order[np.searchsorted(sorted_turn, a0, "left"):np.searchsorted(sorted_turn, a1, "right")])
    cand = np.concatenate(parts)
    tc = turn.ravel()[cand]
    dc_ = dist.ravel()[cand]
    dtheta = np.abs(frac(tc - sweep + 0.5) - 0.5)
    arc = dtheta * _sonar_circ(ctx, dist).ravel()[cand]
    sel = (arc < _BEAM_DOTS) & (dc_ <= max_r)
    if sel.any():
        at = cand[sel]
        a = arc[sel]
        d = dc_[sel]
        lut, idx = _angular_lut(ctx, tc[sel], n, 0.0)
        e = lut[idx]

        beam = 1.0 - a * np.float32(1.0 / _BEAM_DOTS)

        blip = np.clip(
            1.0 - np.abs(d - e * np.float32(max_r)) * np.float32(1.0 / 2.6), 0.0, 1.0
        )
        live = np.clip((e - np.float32(0.05)) * np.float32(12.0), 0.0, 1.0)

        vals = beam * np.maximum(
            np.float32(_SWEEP_GLOW), blip * live * (np.float32(0.45) + np.float32(0.55) * e)
        )
        flat = buf.ravel()
        flat[at] = np.maximum(flat[at], vals)

    dots = buf > 0.05
    codes = pack_octant_bits(dots) if octant else pack_braille(dots)
    cidx = ctx.ramp(cell_max(buf * dots))
    return codes, cidx


@mode("Sonar", group="particles",
      blurb="one sweep, not the whole spectrum — returns fade like CRT phosphor")
def sonar(ctx: Ctx):
    return _sonar(ctx, octant=False)


@mode("Sonar (o)", hidden=True, after="Sonar", group="particles",
      blurb="the same sweep drawn solid instead of stippled — needs a terminal that draws Unicode 16 octants")
def sonar_fine(ctx: Ctx):
    """Sonar on octant cells."""
    return _sonar(ctx, octant=True)


@mode("Orbit", group="particles", blurb="bodies on real elliptical orbits; loud bands swing out")
def orbit(ctx: Ctx):
    """Kepler, not a wheel of dots."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 10 or dc < 10:
        return empty(ctx.w, ctx.h)

    n = int(min(18, max(6, ctx.n_display + 4)))
    lv = ctx.display_bands(n).astype(np.float64)

    cx, cy = dc / 2.0, dr / 2.0
    wide = max(1.0, (dc / max(dr, 1)) * 0.82)
    max_r = max(2.0, cy - 1.0)

    def spawn():
        rng = np.random.default_rng(41)
        return {
            "a": max_r * (0.32 + 0.66 * (np.arange(n) / max(n - 1, 1)) ** 0.85),
            "f": rng.uniform(0.0, 2 * math.pi, n),
            "w": rng.uniform(0.0, 2 * math.pi, n),
            "prec": rng.uniform(0.10, 0.42, n) * rng.choice((-1.0, 1.0), n),
            "e": np.zeros(n),
        }

    st = ctx.scratch("orbit", spawn)
    if len(st["f"]) != n:
        st = spawn()
        ctx.state[("orbit", ctx.w, ctx.h)] = st

    target_e = np.clip(0.06 + lv * 0.78, 0.0, 0.86)
    st["e"] += (target_e - st["e"]) * min(1.0, ctx.dt / 0.18)
    e = st["e"]
    a = st["a"]

    grav = 0.63 * max_r ** 1.5
    semi_latus = a * (1.0 - e * e)
    r = semi_latus / (1.0 + e * np.cos(st["f"]))
    rate = (np.sqrt(np.maximum(semi_latus, 1e-6)) * grav) / np.maximum(r * r, 1e-6)
    st["f"] = (st["f"] + rate * ctx.dt) % (2 * math.pi)
    # A bassline whirls the orbits on.
    st["w"] = (st["w"] + st["prec"] * (0.35 + ctx.energy * 1.6 + 1.5 * float(ctx.hit_env()[1]))
               * ctx.dt) % (2 * math.pi)

    r = semi_latus / (1.0 + e * np.cos(st["f"]))
    ang = st["f"] + st["w"]
    fx = cx + np.cos(ang) * r * wide
    fy = cy + np.sin(ang) * r

    buf = ctx.scratch("orbit_buf", lambda: np.zeros((dr, dc), dtype=np.float32))
    buf *= float(np.exp(-max(ctx.dt, 0.0) / 0.16))

    mean_rate = (np.sqrt(np.maximum(semi_latus, 1e-6)) * grav) / np.maximum(a * a, 1e-6)
    hot = np.clip(rate / np.maximum(mean_rate, 1e-6), 0.35, 2.2)
    vals = np.clip(0.30 + 0.34 * hot + 0.30 * lv, 0.0, 1.0)

    prev = st.get("prev")
    if prev is None or len(prev[0]) != n:
        prev = (fx.copy(), fy.copy())
    ox, oy = prev
    span = float(np.max(np.hypot(fx - ox, fy - oy))) if n else 0.0
    steps = int(min(28, max(1, math.ceil(span))))
    tt = np.linspace(0.0, 1.0, steps, dtype=np.float64)[None, :]
    lx = np.rint(ox[:, None] + (fx - ox)[:, None] * tt).astype(np.int32)
    ly = np.rint(oy[:, None] + (fy - oy)[:, None] * tt).astype(np.int32)
    ok = (ly >= 0) & (ly < dr) & (lx >= 0) & (lx < dc)
    np.maximum.at(
        buf,
        (ly[ok], lx[ok]),
        np.broadcast_to(vals[:, None], lx.shape)[ok].astype(np.float32),
    )
    st["prev"] = (fx.copy(), fy.copy())

    px = np.clip(np.rint(fx).astype(np.int32), 0, dc - 1)
    py = np.clip(np.rint(fy).astype(np.int32), 0, dr - 1)
    dy_off, dx_off = _BUBBLE_RINGS[1]
    hy = py[:, None] + dy_off[None, :]
    hx = px[:, None] + dx_off[None, :]
    ok = (hy >= 0) & (hy < dr) & (hx >= 0) & (hx < dc)
    np.maximum.at(
        buf,
        (hy[ok], hx[ok]),
        np.broadcast_to(np.minimum(vals + 0.25, 1.0)[:, None], hy.shape)[ok].astype(np.float32),
    )

    dots = buf > 0.07
    codes = pack_braille(dots)
    cidx = ctx.ramp(cell_max(buf))
    return codes, cidx


_FW_SHELL, _FW_WILLOW, _FW_CRACKLE = 0, 1, 2
_FW_KIND_PARAMS = {
    _FW_SHELL:   ((34, 52), (0.28, 0.80), 1.6, (1.1, 1.5)),
    _FW_WILLOW:  ((26, 40), (0.14, 0.34), 0.9, (1.8, 2.4)),
    _FW_CRACKLE: ((48, 72), (0.35, 0.95), 1.9, (0.45, 0.75)),
}

_FW_BEAT_FLIGHT = 0.5
_FW_BEAT_SHARE = 0.9

_FW_BEAT_FLASH = (0.02, 0.10)

_FW_GLOW = ((0, 0, 1.0), (-1, 0, 0.5), (1, 0, 0.5), (0, -1, 0.5), (0, 1, 0.5))


@mode("Fireworks", group="particles", blurb="beat-triggered launches, bursts, and fall")
def fireworks(ctx: Ctx):
    """Discrete triggered events, not a continuous field."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 12 or dc < 12:
        return empty(ctx.w, ctx.h)

    r_cap, s_cap = 16, 900

    def spawn_state():
        return {
            "ry": np.full(r_cap, -1.0), "rx": np.zeros(r_cap),
            "rvy": np.zeros(r_cap), "rtarget": np.zeros(r_cap),
            "rkind": np.zeros(r_cap, dtype=np.int32),
            "rtimed": np.zeros(r_cap, dtype=bool), "ry0": np.zeros(r_cap),
            "rt0": np.zeros(r_cap), "rflight": np.ones(r_cap),
            "beats": 0, "last_phase": 0.0, "armed": -1,
            "sy": np.full(s_cap, -1.0), "sx": np.zeros(s_cap),
            "svy": np.zeros(s_cap), "svx": np.zeros(s_cap), "sage": np.zeros(s_cap),
            "sgrav": np.zeros(s_cap), "slife": np.full(s_cap, 1.1),
            "skind": np.zeros(s_cap, dtype=np.int32),
            "launch_acc": 0.0, "launched": 0,
            "rng": np.random.default_rng(41),
        }

    st = ctx.scratch("fireworks", spawn_state)
    rng = st["rng"]

    hit = bool(ctx.onsets)

    b8 = ctx.display_bands(8).astype(np.float64)
    tot = float(b8.sum())
    centroid = float((b8 * np.arange(8)).sum() / tot / 7.0) if tot > 1e-9 else 0.0

    def pick_kind() -> int:
        r = float(rng.random()) * 0.5 + centroid * 0.75
        if r < 0.42:
            return _FW_WILLOW
        return _FW_SHELL if r < 0.82 else _FW_CRACKLE

    st["launch_acc"] += (0.25 + ctx.energy * 2.2) * ctx.dt
    if st["launched"] == 0 and st["launch_acc"] < 1.0:
        st["launch_acc"] = 1.0
    want = int(st["launch_acc"])
    if want:
        st["launch_acc"] -= want
        st["launched"] += want

    tempo = float(ctx.tempo_bpm)
    playing = tempo > 0.0 and not ctx.silent and ctx.energy > 0.04
    salvo = 0
    flight = 0.0
    if tempo > 0.0:
        period = 60.0 / tempo
        phase = float(ctx.beat_phase)
        if phase < st["last_phase"] - 0.5:
            st["beats"] += 1
        st["last_phase"] = phase
        flight = min(_FW_BEAT_FLIGHT, _FW_BEAT_SHARE * period)
        until = (1.0 - phase) * period
        upcoming = st["beats"] + 1
        if playing and until <= flight and st["armed"] != upcoming:
            st["armed"] = upcoming
            salvo = 3 if ctx.energy > 0.35 else 2
            flight = max(until, 1e-3)
    if hit and not playing:
        extra = ctx.onsets + int(min(2, ctx.onset_strength * 2.5))
        want += extra
        st["launched"] += extra

    ralive = st["ry"] >= 0.0
    free_run = ralive & ~st["rtimed"]
    dist = st["ry"][free_run] - st["rtarget"][free_run]
    ease = np.clip(dist / (dr * 0.3), 0.3, 1.0)
    st["ry"][free_run] -= st["rvy"][free_run] * ease * ctx.dt
    timed = ralive & st["rtimed"]
    if timed.any():
        u = np.clip((ctx.t - st["rt0"][timed]) / st["rflight"][timed], 0.0, 1.0)
        y0, y1 = st["ry0"][timed], st["rtarget"][timed]
        st["ry"][timed] = np.where(u >= 1.0, y1, y0 + (y1 - y0) * (1.0 - (1.0 - u) ** 2))

    if want:
        for i in np.flatnonzero(~ralive)[:want]:
            st["ry"][i] = dr - 1.0
            st["rx"][i] = rng.uniform(dc * 0.10, dc * 0.90)
            lift = 0.55 + ctx.energy * 0.75
            st["rvy"][i] = dr * rng.uniform(1.1, 1.5) * lift
            top = dr * (0.42 - 0.30 * min(1.0, ctx.energy * 2.2))
            st["rtarget"][i] = rng.uniform(max(dr * 0.06, top * 0.7), max(top, dr * 0.10))
            st["rkind"][i] = pick_kind()
            st["rtimed"][i] = False
    if salvo:
        slots = np.flatnonzero(st["ry"] < 0.0)[:salvo]
        for j, i in enumerate(slots):
            st["ry"][i] = st["ry0"][i] = dr - 1.0
            st["rx"][i] = dc * (0.12 + 0.76 * (j + rng.uniform(0.25, 0.75)) / len(slots))
            top = dr * (0.42 - 0.30 * min(1.0, ctx.energy * 2.2))
            st["rtarget"][i] = rng.uniform(max(dr * 0.06, top * 0.7), max(top, dr * 0.10))
            st["rkind"][i] = _FW_CRACKLE if j % 2 else _FW_SHELL
            st["rtimed"][i] = True
            st["rt0"][i] = ctx.t
            st["rflight"][i] = flight
    ralive = st["ry"] >= 0.0
    burst = ralive & (st["ry"] <= st["rtarget"])

    for i in np.flatnonzero(burst):
        kind = int(st["rkind"][i])
        (k_lo, k_hi), (spd_lo, spd_hi), grav_mul, (life_lo, life_hi) = _FW_KIND_PARAMS[kind]
        free = np.flatnonzero(st["sy"] < 0.0)
        k = int(min(free.size, rng.integers(k_lo, k_hi)))
        if k:
            slots = free[:k]
            ang = rng.uniform(0.0, 2 * math.pi, k)
            spd = rng.uniform(dr * spd_lo, dr * spd_hi, k)
            r0 = rng.uniform(dr * _FW_BEAT_FLASH[0], dr * _FW_BEAT_FLASH[1], k) \
                if st["rtimed"][i] else 0.0
            st["sy"][slots] = st["ry"][i] - np.sin(ang) * r0
            st["sx"][slots] = st["rx"][i] + np.cos(ang) * r0
            st["svy"][slots] = -np.sin(ang) * spd
            st["svx"][slots] = np.cos(ang) * spd
            st["sage"][slots] = 0.0
            st["sgrav"][slots] = dr * grav_mul
            st["slife"][slots] = rng.uniform(life_lo, life_hi, k)
            st["skind"][slots] = kind
        st["ry"][i] = -1.0
        st["rtimed"][i] = False

    salive = st["sy"] >= 0.0
    st["svy"][salive] += st["sgrav"][salive] * ctx.dt
    st["sy"][salive] += st["svy"][salive] * ctx.dt
    st["sx"][salive] += st["svx"][salive] * ctx.dt
    st["sage"][salive] += ctx.dt
    dead = salive & ((st["sage"] > st["slife"]) | (st["sy"] < -2) | (st["sy"] > dr + 2))
    st["sy"][dead] = -1.0

    field = np.zeros((dr, dc), dtype=np.float64)

    rl = np.flatnonzero(st["ry"] >= 0.0)
    if rl.size:
        py = np.clip(np.rint(st["ry"][rl]).astype(np.int32), 0, dr - 1)
        px = np.clip(np.rint(st["rx"][rl]).astype(np.int32), 0, dc - 1)
        field[py, px] = 1.0
        for k in range(1, 5):
            ty = np.clip(py + k, 0, dr - 1)
            np.maximum.at(field, (ty, px), np.float64(0.55) / k)

    sl = np.flatnonzero(st["sy"] >= 0.0)
    if sl.size:
        fy = st["sy"][sl]
        fx = st["sx"][sl]
        life = np.maximum(st["slife"][sl], 1e-3)
        bright = np.clip(1.0 - st["sage"][sl] / life, 0.0, 1.0) ** 1.3

        crackle = st["skind"][sl] == _FW_CRACKLE
        if crackle.any():
            flick = rng.random(sl.size)
            bright = np.where(crackle, bright * np.where(flick < 0.65, 1.0, 0.2), bright)

        for oy, ox, w_off in _FW_GLOW:
            py = np.rint(fy).astype(np.int32) + oy
            px = np.rint(fx).astype(np.int32) + ox
            ok = (py >= 0) & (py < dr) & (px >= 0) & (px < dc)
            if ok.any():
                np.maximum.at(field, (py[ok], px[ok]), bright[ok] * w_off)

        speed = np.hypot(st["svx"][sl], st["svy"][sl])
        moving = speed > dr * 0.10
        if moving.any():
            inv = 1.0 / np.maximum(speed, 1e-6)
            for k in (1.0, 2.0, 3.0):
                tx = np.rint(fx - st["svx"][sl] * inv * k).astype(np.int32)
                ty = np.rint(fy - st["svy"][sl] * inv * k).astype(np.int32)
                ok = moving & (ty >= 0) & (ty < dr) & (tx >= 0) & (tx < dc)
                if ok.any():
                    np.maximum.at(field, (ty[ok], tx[ok]), bright[ok] * (0.55 / k))

    dots = field > 0.04
    codes = pack_braille(dots)
    cidx = ctx.ramp(cell_max(field))
    return codes, cidx


#: Sand a band at full level drops onto its pile per second: slow, so the dunes build over a song.
_DUNE_RAIN = 0.04


@mode("Dune", group="particles", blurb="sand piles up by band, avalanching past a threshold")
def dune(ctx: Ctx):
    """Height that accumulates, not a level that's redrawn."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 12 or dc < 16:
        return empty(ctx.w, ctx.h)

    n = int(np.clip(ctx.n_display, 6, 40))
    lv = ctx.display_bands(n)

    def spawn_state():
        return {"h": np.zeros(n, dtype=np.float64), "rng": np.random.default_rng(53)}

    st = ctx.scratch("dune", spawn_state)
    if len(st["h"]) != n:
        st["h"] = np.zeros(n, dtype=np.float64)
    h = st["h"]
    rng = st["rng"]

    # Dune grows with the song: a loud one fills the piles in about two minutes (_DUNE_RAIN), and a
    # collapse is an event, not the texture. At 0.55 (until 2026-11-07) a loud track filled them in
    # 20 s and they avalanched ~4 times a second from then on; sand per hit doubled that. No sand
    # per hit: the hits reach Dune through the bands alone (react lifts them).
    h += lv * lv * _DUNE_RAIN * ctx.dt
    np.clip(h, 0.0, 1.3, out=h)

    spill = h > 1.0
    if spill.any():
        idx = np.flatnonzero(spill)
        excess = h[idx] - 0.55
        h[idx] = 0.55 + rng.uniform(-0.03, 0.03, idx.size)
        left = np.clip(idx - 1, 0, n - 1)
        right = np.clip(idx + 1, 0, n - 1)
        np.add.at(h, left, excess * 0.35)
        np.add.at(h, right, excess * 0.35)
        np.clip(h, 0.0, 1.3, out=h)

    col_band, active = band_columns(dc, n)
    level = np.where(active, h[col_band], 0.0)
    tops = dr - 1 - np.rint(np.clip(level, 0.0, 1.0) * (dr - 1)).astype(np.int32)

    rows = np.arange(dr)[:, None]
    body = active[None, :] & (rows >= tops[None, :])

    depth = (rows - tops[None, :]).astype(np.float32)
    sand = ctx.scratch("dune_grain", lambda: noise((dr, dc), 0))
    grain = sand < np.clip(0.35 + depth * 0.05, 0.35, 0.97)
    dots = body & grain

    heat = np.clip((0.35 + 0.65 * (1.0 - depth / max(1, dr))) * dots, 0.0, 1.0)
    codes = pack_braille(dots)
    cidx = ctx.ramp(cell_max(heat))
    return codes, cidx


_MURM_CAP = 240


def _blob_offsets(r: float) -> tuple:
    """A soft round stamp, as (dy, dx, weight)."""
    k = int(math.ceil(r))
    dy, dx = np.mgrid[-k:k + 1, -k:k + 1]
    d2 = (dy * dy + dx * dx).astype(np.float64)
    keep = d2 <= r * r
    w = np.exp(-d2 / (2.0 * (r * 0.55) ** 2))
    return dy[keep].astype(np.int32), dx[keep].astype(np.int32), w[keep]


_MURM_BLOB = _blob_offsets(2.5)


def _murmuration_state(dr: int, dc: int) -> dict:
    rng = np.random.default_rng(211)
    n = int(np.clip(dc * 0.55, 150, _MURM_CAP))
    cx, cy = dc * 0.5, dr * 0.5
    r0 = min(dr, dc) * 0.2
    ang = rng.uniform(0.0, 2 * math.pi, n)
    rad = rng.uniform(0.3, 1.0, n) * r0
    speed0 = min(dr, dc) * 0.22
    vang = rng.uniform(0.0, 2 * math.pi, n)
    return {
        "n": n,
        "x": cx + np.cos(ang) * rad, "y": cy + np.sin(ang) * rad,
        "vx": np.cos(vang) * speed0, "vy": np.sin(vang) * speed0,
        "wind_dir": float(rng.uniform(0.0, 2 * math.pi)),
        "scatter_t": -99.0,
        "box": (0, dr, 0, dc),
        "rng": rng,
    }


@mode("Murmuration", group="particles", blurb="a flock wheeling and scattering with the beat")
def murmuration(ctx: Ctx):
    """Real boid flocking — separation, alignment, cohesion — not a projectile system."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 20 or dc < 30:
        return empty(ctx.w, ctx.h)

    st = ctx.scratch("murmuration", lambda: _murmuration_state(dr, dc))
    n = st["n"]
    rng = st["rng"]
    x, y, vx, vy = st["x"], st["y"], st["vx"], st["vy"]

    bass = ctx.range(0.0, 0.2)
    treble = ctx.range(0.6, 1.0)
    hit = (
        ctx.onsets
        and ctx.onset_strength > 0.35
        and (ctx.t - st["scatter_t"]) > 1.4
    )

    x_scale = dr / dc
    raw_dx = x[:, None] - x[None, :]
    raw_dy = y[:, None] - y[None, :]
    ddx = raw_dx * x_scale
    dist2 = ddx * ddx + raw_dy * raw_dy

    r_perc = min(dr, dc) * 0.22
    r_sep = r_perc * (0.34 - 0.12 * bass)
    neigh = (dist2 < r_perc * r_perc) & (dist2 > 1e-9)
    sep_m = neigh & (dist2 < r_sep * r_sep)

    nf = neigh.astype(np.float64)
    cnt = nf.sum(axis=1)
    cnt_safe = np.maximum(cnt, 1.0)

    avg_vx = (nf @ vx) / cnt_safe
    avg_vy = (nf @ vy) / cnt_safe
    coh_x = -(nf * raw_dx).sum(axis=1) / cnt_safe
    coh_y = -(nf * raw_dy).sum(axis=1) / cnt_safe

    sf = sep_m.astype(np.float64)
    d = np.sqrt(np.maximum(dist2, 1e-9))
    push = sf * np.clip(r_sep / d - 1.0, 0.0, 4.0) / d
    sep_ax = (push * raw_dx).sum(axis=1)
    sep_ay = (push * raw_dy).sum(axis=1)

    scale = float(min(dr, dc))
    inv_perc = 1.0 / max(r_perc, 1e-6)
    coh_gain = (0.25 + bass * 0.40) * scale
    sep_gain = (0.80 + treble * 0.60) * scale
    ax = sep_ax * sep_gain + (avg_vx - vx) * 2.0 + coh_x * inv_perc * coh_gain
    ay = sep_ay * sep_gain + (avg_vy - vy) * 2.0 + coh_y * inv_perc * coh_gain

    gcx, gcy = float(x.mean()), float(y.mean())
    pull = 1.00 + 1.30 * bass
    ax += (gcx - x) * pull
    ay += (gcy - y) * pull

    wind_ang = st["wind_dir"] + ctx.t * 0.32
    wind_mag = bass * scale * 0.55
    ax += math.cos(wind_ang) * wind_mag
    ay += math.sin(wind_ang) * wind_mag

    ax += ((dc - 1) * 0.5 - x) * 0.35
    ay += ((dr - 1) * 0.5 - y) * 0.35

    jitter_mag = treble * scale * 0.30
    ax += rng.normal(0.0, 1.0, n) * jitter_mag
    ay += rng.normal(0.0, 1.0, n) * jitter_mag

    margin = min(dr, dc) * 0.16
    wall = scale * 2.0
    ax += np.clip((margin - x) / margin, 0.0, 1.0) * wall
    ax -= np.clip((x - (dc - 1 - margin)) / margin, 0.0, 1.0) * wall
    ay += np.clip((margin - y) / margin, 0.0, 1.0) * wall
    ay -= np.clip((y - (dr - 1 - margin)) / margin, 0.0, 1.0) * wall

    vx = vx + ax * ctx.dt
    vy = vy + ay * ctx.dt

    if hit:
        st["scatter_t"] = ctx.t
        ox, oy = x - x.mean(), y - y.mean()
        od = np.hypot(ox, oy) + 1e-6
        kick = scale * 0.85
        vx = vx + (ox / od) * kick
        vy = vy + (oy / od) * kick

    speed = np.hypot(vx, vy)
    max_speed = scale * (0.50 + bass * 0.35 + treble * 0.45)
    min_speed = scale * (0.12 + treble * 0.18)
    safe_speed = np.maximum(speed, 1e-6)
    too_fast = speed > max_speed
    vx = np.where(too_fast, vx / safe_speed * max_speed, vx)
    vy = np.where(too_fast, vy / safe_speed * max_speed, vy)
    too_slow = speed < min_speed
    vx = np.where(too_slow, vx / safe_speed * min_speed, vx)
    vy = np.where(too_slow, vy / safe_speed * min_speed, vy)

    x = np.clip(x + vx * ctx.dt, 0.0, dc - 1.0)
    y = np.clip(y + vy * ctx.dt, 0.0, dr - 1.0)
    st["x"], st["y"], st["vx"], st["vy"] = x, y, vx, vy

    px = np.clip(np.rint(x).astype(np.int32), 0, dc - 1)
    py = np.clip(np.rint(y).astype(np.int32), 0, dr - 1)

    field = ctx.scratch("murm_field", lambda: np.zeros((dr, dc), dtype=np.float32))
    py0, py1, px0, px1 = st["box"]
    field[py0:py1, px0:px1] = 0.0

    y0, y1 = max(0, int(py.min()) - 3), min(dr, int(py.max()) + 4)
    x0, x1 = max(0, int(px.min()) - 3), min(dc, int(px.max()) + 4)
    st["box"] = (y0, y1, x0, x1)

    by, bx, bw = _MURM_BLOB
    ys = py[:, None] + by[None, :]
    xs = px[:, None] + bx[None, :]
    ok = (ys >= 0) & (ys < dr) & (xs >= 0) & (xs < dc)
    np.add.at(field, (ys[ok], xs[ok]), np.broadcast_to(bw[None, :], ys.shape)[ok])

    box = field[y0:y1, x0:x1]
    vis = np.zeros((dr, dc), dtype=np.float32)
    vis[y0:y1, x0:x1] = 1.0 - np.exp(-box * np.float32(0.60 + 1.70 * ctx.energy))

    thr = ctx.scratch(
        "murm_grain",
        lambda: (np.random.default_rng(77).random((dr, dc)) * 0.80 + 0.06).astype(np.float32),
    )
    dots = np.zeros((dr, dc), dtype=bool)
    dots[y0:y1, x0:x1] = box_vis = vis[y0:y1, x0:x1] > thr[y0:y1, x0:x1]
    np.multiply(vis[y0:y1, x0:x1], box_vis, out=vis[y0:y1, x0:x1])

    codes = pack_braille(dots)
    cidx = ctx.ramp(cell_max(vis))
    return codes, cidx

