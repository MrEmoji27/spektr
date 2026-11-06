"""Block-character spectrum modes."""

from __future__ import annotations

import numpy as np

from ..palette import RAMP_STEPS
from ..render import SPACE, blocks_from_levels
from . import Ctx, band_columns, empty, hit_band_of, hit_lift, mode, spread

_PEAK_CHAR = ord("─")
_FULL = ord("█")
_HALF_DOWN = ord("▄")
_LED = ord("▆")
_TICK = ord("│")


def _vgrad(ctx: Ctx, top_hot: bool = True) -> np.ndarray:
    """Vertical colour ramp broadcast across the width."""
    v = np.linspace(1.0, 0.0, ctx.h) if top_hot else np.linspace(0.0, 1.0, ctx.h)
    return np.repeat(ctx.ramp(v)[:, None], ctx.w, axis=1)


def _draw_peaks(ctx: Ctx, codes, cidx, levels_per_col, peaks_per_col) -> None:
    """Stamp peak markers wherever the cell underneath is empty."""
    h = ctx.h
    rows = h - 1 - np.floor(np.clip(peaks_per_col, 0.0, 0.999) * h).astype(np.int32)
    valid = (peaks_per_col > 0.02) & (rows >= 0) & (rows < h)
    cols = np.flatnonzero(valid)
    if cols.size == 0:
        return
    rws = rows[cols]
    free = codes[rws, cols] == SPACE
    rws, cols = rws[free], cols[free]
    codes[rws, cols] = _PEAK_CHAR
    cidx[rws, cols] = RAMP_STEPS - 1


_CAP_HIT = ord("━")
HEAT = 0.30       # a hit lifts its bars' colour up to this share of their own heat
PUMP = 0.10       # a kick lifts every lit cell this much, on the same scale
CHANGE_S = 0.25   # a change of arrangement lifts the whole picture this long


def _react(ctx: Ctx, codes, cidx, band_of_col, active=None) -> None:
    """Every hit, on the spectrum: hot where it lands, a pump on the kick, caps on the hats.

    ``band_of_col`` gives each column its display band (out of ``ctx.n_display``). Does nothing
    without a hit reading, so the picture is the old one in tests and previews."""
    if ctx.hits is None:
        return
    env = ctx.hit_env()
    st = ctx.scratch("spectrum_react", lambda: {"change": -1e9})
    if ctx.changed():
        st["change"] = ctx.t
    n = ctx.n_display
    which = hit_band_of(n)[np.clip(band_of_col, 0, n - 1)]
    heat = env[which].astype(np.float64) * HEAT                     # per column
    # Soften the edges between hit bands, so a gapless spectrum shows no seams.
    k = max(1, ctx.w // 16)
    if heat.size > k:
        heat = np.convolve(np.pad(heat, k, mode="edge"), np.ones(2 * k + 1) / (2 * k + 1), "valid")
    if active is not None:
        heat = np.where(active, heat, 0.0)
    flash = max(0.0, 1.0 - (ctx.t - st["change"]) / CHANGE_S) * 0.5
    lift = heat[None, :] + PUMP * float(env[0]) + flash
    hit_lift(cidx, codes != SPACE, lift)
    # The hats and snares: the peak caps in their range turn thick while the hit lasts.
    caps = (codes == _PEAK_CHAR) & ((env[which] > 0.5) & (which >= 3))[None, :]
    codes[caps] = _CAP_HIT


def _cols_band(ctx: Ctx, w: int) -> np.ndarray:
    """For an interpolated (gapless) spectrum: each column's nearest display band."""
    n = ctx.n_display
    return np.minimum((np.arange(w) * n) // max(1, w), n - 1)


@mode("Bars", blurb="the classic — ten-ish bars with peak markers")
def bars(ctx: Ctx):
    n = ctx.n_display
    col_band, active = band_columns(ctx.w, n)
    lv = ctx.display_bands(n)
    pk = ctx.display_peaks(n)

    levels = np.where(active, lv[col_band], 0.0)
    codes = blocks_from_levels(levels, ctx.h)
    cidx = _vgrad(ctx)
    _draw_peaks(ctx, codes, cidx, levels, np.where(active, pk[col_band], 0.0))
    _react(ctx, codes, cidx, col_band, active)
    return codes, cidx


@mode("Bricks", blurb="chunky, no partial cells")
def bricks(ctx: Ctx):
    n = ctx.n_display
    col_band, active = band_columns(ctx.w, n)
    lv = ctx.display_bands(n)
    levels = np.where(active, lv[col_band], 0.0)

    thresh = (np.arange(ctx.h - 1, -1, -1, dtype=np.float64) / ctx.h)[:, None]
    lit = levels[None, :] > thresh
    codes = np.where(lit, _HALF_DOWN, SPACE).astype(np.int32)
    cidx = _vgrad(ctx)
    _draw_peaks(ctx, codes, cidx, levels, np.where(active, ctx.display_peaks(n)[col_band], 0.0))
    _react(ctx, codes, cidx, col_band, active)
    return codes, cidx


@mode("Columns", blurb="gapless, interpolated across the full width")
def columns(ctx: Ctx):
    n = ctx.n_display
    levels = spread(ctx.display_bands(n), ctx.w)
    codes = blocks_from_levels(levels, ctx.h)
    cidx = _vgrad(ctx)
    _react(ctx, codes, cidx, _cols_band(ctx, ctx.w))
    return codes, cidx


@mode("Ladder", blurb="segmented LED stack")
def ladder(ctx: Ctx):
    n = ctx.n_display
    col_band, active = band_columns(ctx.w, n)
    lv = ctx.display_bands(n)
    levels = np.where(active, lv[col_band], 0.0)

    thresh = (np.arange(ctx.h - 1, -1, -1, dtype=np.float64) / ctx.h)[:, None]
    lit = levels[None, :] > thresh
    codes = np.where(lit, _LED, SPACE).astype(np.int32)
    cidx = _vgrad(ctx)
    _draw_peaks(ctx, codes, cidx, levels, np.where(active, ctx.display_peaks(n)[col_band], 0.0))
    _react(ctx, codes, cidx, col_band, active)
    return codes, cidx


@mode("Mirror", blurb="grows out from the centre line")
def mirror(ctx: Ctx):
    h, w = ctx.h, ctx.w
    if h < 2:
        return empty(w, h)

    half = h // 2
    levels = spread(ctx.display_bands(), w)

    top = blocks_from_levels(levels, half)
    bottom = blocks_from_levels(levels, h - half)
    bottom = bottom[::-1]

    codes = np.concatenate((top, bottom), axis=0)

    dist = np.abs(np.arange(h) - (h - 1) / 2.0) / max(1.0, (h - 1) / 2.0)
    cidx = np.repeat(ctx.ramp(1.0 - dist)[:, None], w, axis=1)
    _react(ctx, codes, cidx, _cols_band(ctx, w))
    return codes, cidx


@mode("Readout", blurb="scrolling numeric ticker, band levels as plain digits")
def readout(ctx: Ctx):
    """Every level as text, not as a shape."""
    w, h = ctx.w, ctx.h
    if w < 20 or h < 2:
        return empty(w, h)

    n = min(24, max(4, ctx.n_display))
    lv = ctx.display_bands(n)

    fields = [f"{i:02d}:{min(99, int(round(float(l) * 99))):02d} " for i, l in enumerate(lv)]
    unit = "".join(fields)
    unit_len = len(unit)
    if unit_len == 0:
        return empty(w, h)
    band_of_char = np.concatenate(
        [np.full(len(f), i, dtype=np.int32) for i, f in enumerate(fields)]
    )

    reps = w // unit_len + 4
    tape = unit * reps
    tape_band = np.tile(band_of_char, reps)
    tape_len = len(tape)

    acc = ctx.scratch("readout", lambda: {"v": 0.0})
    env = ctx.hit_env()
    # A kick shoves the tape on, half a field's width at full strength.
    speed = unit_len * (0.55 + ctx.energy * 1.1) + 12.0 * float(env[0])
    acc["v"] = (acc["v"] + speed * ctx.dt) % tape_len
    base = int(acc["v"])

    lut = np.array([ord(c) for c in tape], dtype=np.int32)
    heat_lut = ctx.ramp(lv[tape_band])

    rows = np.arange(h)[:, None]
    cols = np.arange(w)[None, :]
    idx = (base + rows * 7 + cols) % tape_len

    codes = lut[idx]
    cidx = heat_lut[idx]
    if ctx.hits is not None:
        # Each band's digits go hot when its hit band hits.
        heat = env[hit_band_of(n)[tape_band[idx]]] * HEAT
        cidx = np.minimum(cidx + np.rint(heat * (RAMP_STEPS - 1)).astype(cidx.dtype), RAMP_STEPS - 1)
    return codes, cidx


@mode("Stereo", group="stereo", blurb="per-band L/R meters, mirrored from centre")
def stereo(ctx: Ctx):
    """cliamp's stereo meters, done as a mirrored pair."""
    h, w = ctx.h, ctx.w
    if w < 8 or h < 2:
        return empty(w, h)

    from ..analysis import resample_bands

    n = min(h, 24)
    left = resample_bands(ctx.bands_l, n)[::-1]
    right = resample_bands(ctx.bands_r, n)[::-1]

    codes, cidx = empty(w, h)
    mid = w // 2
    span_l = mid
    span_r = w - mid - 1

    top_pad = max(0, (h - n) // 2)
    rows = min(n, h - top_pad)
    xs = np.arange(w)
    gutter = (np.abs(xs - mid) % 3) == 2

    heat = ctx.ramp(np.abs(xs - mid) / max(1.0, max(span_l, span_r)))
    cidx[top_pad : top_pad + rows] = heat

    lit_l = (np.rint(left[:rows] * span_l).astype(np.int32))[:, None]
    lit_r = (np.rint(right[:rows] * span_r).astype(np.int32))[:, None]
    left_side = (xs[None, :] >= mid - lit_l) & (xs[None, :] < mid)
    right_side = (xs[None, :] > mid) & (xs[None, :] <= mid + lit_r)
    block = (left_side | right_side) & ~gutter[None, :]

    target = codes[top_pad : top_pad + rows]
    np.copyto(target, _FULL, where=block)

    codes[:, mid] = _TICK
    cidx[:, mid] = RAMP_STEPS // 3
    if ctx.hits is not None:
        # Each band's row heats on its hit band's hit (rows run high to low, top to bottom); a kick
        # pumps them all; a change lifts everything a moment.
        env = ctx.hit_env()
        st = ctx.scratch("stereo_react", lambda: {"change": -1e9})
        if ctx.changed():
            st["change"] = ctx.t
        flash = max(0.0, 1.0 - (ctx.t - st["change"]) / CHANGE_S) * 0.5
        heat = np.zeros(h)
        heat[top_pad:top_pad + rows] = env[hit_band_of(n)[::-1][:rows]] * HEAT
        lift = heat[:, None] + PUMP * float(env[0]) + flash
        body = codes == _FULL
        hit_lift(cidx, body, lift)
    return codes, cidx
