"""Dither Storm — a one-bit field that moves, driven band by band."""

from __future__ import annotations

import math

import numpy as np

from ..analysis import resample_bands
from ..render import cell_max, pack_braille
from . import Ctx, empty, mode

LAYERS = 8

STORM = 6

RING_SLOTS = 8

TILE = 64

RAD_BINS = 384
RAD_MAX = 0.80

COLOUR_STEPS = 8

_REST_DENSITY = 0.06
_LOUD_DENSITY = 0.30
_FLASH_DENSITY = 0.14


@mode("Dither Storm", group="fields", after="Dither",
      blurb="Dither's one-bit crosshatch, but the field moves — each band drives its own wave, and beats throw rings through it")
def dither_storm(ctx: Ctx):
    """Dither Storm with its density held."""
    return _dither_storm(ctx, extreme=False)


@mode("Dither Storm Extreme", group="fields", after="Dither Storm",
      blurb="Dither Storm with nothing holding it back — hits pile up and a dense passage blows the field to white")
def dither_storm_extreme(ctx: Ctx):
    """Dither Storm with every governor removed."""
    return _dither_storm(ctx, extreme=True)


def _dither_storm(ctx: Ctx, extreme: bool = False):
    """The spectrum as eight travelling waves, thresholded to one bit."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 8 or dc < 8:
        return empty(ctx.w, ctx.h)

    def build():
        x = (np.arange(dc, dtype=np.float32) - np.float32((dc - 1) / 2.0)) / np.float32(max(dc - 1, 1))
        y = (np.arange(dr, dtype=np.float32) - np.float32((dr - 1) / 2.0)) / np.float32(max(dr - 1, 1))

        ax = np.empty((LAYERS + STORM, dc), dtype=np.float32)
        ay = np.empty((LAYERS + STORM, dr), dtype=np.float32)
        wqx = np.empty(LAYERS + STORM, dtype=np.float32)
        wqy = np.empty(LAYERS + STORM, dtype=np.float32)
        for q in range(LAYERS + STORM):
            if q < LAYERS:
                th = math.pi * q / LAYERS
                k = 2.0 * math.pi * (1.4 + 5.2 * (q / max(LAYERS - 1, 1)))
            else:
                th = math.pi * (2 * (q - LAYERS) + 1) / (2 * LAYERS)
                k = 2.0 * math.pi * (6.5 + 2.5 * ((q - LAYERS) % 3))
            ax[q] = np.float32(math.cos(th) * k) * x
            ay[q] = np.float32(math.sin(th) * k) * y
            wqx[q] = abs(math.cos(th))
            wqy[q] = abs(math.sin(th))

        rad = np.sqrt(x[None, :] ** 2 + y[:, None] ** 2).astype(np.float32)
        ridx = np.clip(rad * np.float32((RAD_BINS - 1) / RAD_MAX),
                       0, RAD_BINS - 1).astype(np.int32)

        ti, tj = _tile_index(dr, dc)
        th0 = _blue_noise(TILE)[ti[:, None], tj[None, :]].astype(np.float32)

        return (ax, ay, wqx, wqy, x, y, ridx, th0,
                np.empty((dr, dc), dtype=np.float32),
                np.empty((dr, dc), dtype=np.float32))

    ax, ay, wqx, wqy, xn, yn, ridx, th0, th_buf, lit_buf = ctx.scratch(
        "dither_storm", build)

    st = ctx.state.setdefault("dither_storm_st", {
        "phase": np.zeros(LAYERS, dtype=np.float32),
        "tp": np.zeros(STORM, dtype=np.float32),
        "tq": np.zeros(STORM, dtype=np.float32),
        "storm_i": 0,
        "r": np.zeros(RING_SLOTS, dtype=np.float32),
        "a": np.zeros(RING_SLOTS, dtype=np.float32),
        "inv": np.float32(0.0),
        "bloom": np.float32(0.0),
        "kick": np.float32(0.0),
        "wp_x": np.float32(0.0),
        "wp_y": np.float32(0.0),
        "bloom_dc": np.float32(0.0),
    })

    amp = resample_bands(ctx.bands, LAYERS).astype(np.float32)
    total = float(amp.sum())
    amp = amp / np.float32(max(total, 1e-3))

    dt = np.float32(max(ctx.dt, 0.0))

    bass = ctx.range(0.0, 0.30)
    st["wp_x"] = (st["wp_x"] + np.float32(0.7 + 5.5 * bass) * dt) % np.float32(2.0 * math.pi)
    st["wp_y"] = (st["wp_y"] + np.float32(0.9 + 7.0 * bass) * dt) % np.float32(2.0 * math.pi)
    wx_off = np.float32(2.2 * bass) * np.sin(np.float32(2.0 * math.pi * 1.5) * xn + st["wp_x"])
    wy_off = np.float32(2.2 * bass) * np.sin(np.float32(2.0 * math.pi * 1.5) * yn + st["wp_y"])

    if ctx.onsets:
        s = np.float32(min(1.0, ctx.onset_strength))
        st["inv"] = max(st["inv"], np.float32(0.5 + 0.5 * s))
        if extreme:
            st["bloom"] = min(np.float32(1.3), st["bloom"] + np.float32(0.45 + 0.55 * s))
            st["kick"] = min(np.float32(1.3), st["kick"] + np.float32(0.4 + 0.6 * s))
        else:
            st["bloom"] = max(st["bloom"], np.float32(0.45 + 0.55 * s))
            st["kick"] = max(st["kick"], np.float32(0.4 + 0.6 * s))

        for _ in range(ctx.onsets):
            i = st["storm_i"]
            if extreme:
                st["tq"][i] = min(np.float32(1.2), st["tq"][i] + np.float32(0.55 + 0.45 * s))
            else:
                st["tq"][i] = max(st["tq"][i], np.float32(0.55 + 0.45 * s))
            st["storm_i"] = (i + 1) % STORM

        need = ctx.onsets
        free = np.flatnonzero(st["r"] <= 0.0)
        if need > free.size:
            drop = np.argsort(st["r"])[-(need - free.size):]
            st["r"][drop] = 0.0
            free = np.flatnonzero(st["r"] <= 0.0)
        for i in free[:need]:
            st["r"][i] = np.float32(1e-3)
            st["a"][i] = np.float32(1.3 * (0.55 + 1.15 * s))

    st["inv"] = max(np.float32(0.0), st["inv"] - np.float32(8.5) * dt)
    st["bloom"] = max(np.float32(0.0),
                      st["bloom"] - np.float32(2.3 if extreme else 3.4) * dt)
    st["kick"] = max(np.float32(0.0), st["kick"] - np.float32(3.5) * dt)

    st["bloom_dc"] += (st["bloom"] - st["bloom_dc"]) * np.float32(
        1.0 - math.exp(-float(dt) / 1.5))

    st["tq"] *= np.exp(-dt / np.float32(0.32))
    st["tp"] = (st["tp"] + (np.float32(16.0) + np.float32(30.0) * st["kick"]) * dt) % np.float32(2.0 * math.pi)

    st["phase"] += (
        np.float32(0.9)
        + amp * np.float32(34.0)
        + np.float32(16.0) * st["kick"]
        + np.float32(11.0) * np.float32(min(1.0, ctx.flux))
    ) * dt
    st["phase"] %= np.float32(2.0 * math.pi)

    live = st["r"] > 0.0
    if live.any():
        st["r"][live] += (np.float32(1.5) + np.float32(1.4) * ctx.energy) * dt
        gone = st["r"] > np.float32(0.78)
        st["r"][gone] = 0.0
        st["a"][gone] = 0.0

    live_t = np.flatnonzero(st["tq"] > np.float32(0.02))
    sel = np.concatenate((np.arange(LAYERS, dtype=np.int32), LAYERS + live_t))
    ph = np.concatenate((st["phase"], st["tp"][live_t]))
    am = np.concatenate((amp, st["tq"][live_t]))
    px = ax[sel] + ph[:, None] + wqx[sel, None] * wx_off[None, :]
    py = ay[sel] + wqy[sel, None] * wy_off[None, :]
    field = _field(px, py, am)

    hot = np.flatnonzero(st["r"] > 0.0)
    if hot.size:
        centres = np.linspace(0.0, RAD_MAX, RAD_BINS, dtype=np.float32)
        profile = np.zeros(RAD_BINS, dtype=np.float32)
        for i in hot:
            r = st["r"][i]
            crest = np.float32(1.0) - np.clip(np.abs(centres - r) * np.float32(5.0), 0.0, 1.0)
            inner = np.float32(1.0) - np.clip(np.abs(centres - (r - np.float32(0.06))) * np.float32(5.0), 0.0, 1.0)
            outer = np.float32(1.0) - np.clip(np.abs(centres - (r + np.float32(0.06))) * np.float32(5.0), 0.0, 1.0)
            profile += crest * st["a"][i]
            profile += inner * st["a"][i] * np.float32(0.5)
            profile -= outer * st["a"][i] * np.float32(0.35)
        field += profile[ridx]

    lvl = np.float32(min(1.0, total / max(LAYERS * 0.55, 1e-3)))
    if ctx.tempo_bpm > 0.0:
        lvl = np.float32(min(1.0, float(lvl) * (1.0 + 0.13 * (1.0 - ctx.beat_phase) ** 2)))
    field *= np.float32(0.40) + np.float32(1.35) * lvl

    target = _REST_DENSITY + _LOUD_DENSITY * lvl

    flash = float(np.clip(st["bloom"] - st["bloom_dc"], 0.0, 1.0))
    target = min(0.50, target + _FLASH_DENSITY * flash)

    if extreme:
        field += np.float32(0.07) + np.float32(0.66) * lvl
    else:
        np.clip(field, 0.0, 1.0, out=lit_buf)
        d = float(lit_buf.mean())
        inside = float(np.count_nonzero((field > 0.0) & (field < 1.0))) / field.size
        field += np.float32(
            (target - d) / max(inside, 0.20) if inside > 0 else (target - d))

    np.multiply(th0, np.float32(1.0) - np.float32(2.0) * st["inv"], out=th_buf)
    if extreme:
        th_buf += st["inv"] - np.float32(0.5) * st["bloom"]
    else:
        th_buf += st["inv"]
    lit = field > th_buf

    codes = pack_braille(lit)

    np.multiply(field, lit, out=lit_buf)
    val = np.clip(cell_max(lit_buf), 0.0, 1.0)
    val = np.floor(val * np.float32(COLOUR_STEPS)) * np.float32(1.0 / COLOUR_STEPS)
    cidx = ctx.ramp(val)
    return codes, cidx


def _field(px: np.ndarray, py: np.ndarray, amp: np.ndarray) -> np.ndarray:
    """Sum the travelling waves as one ``(dr, 2Q) @ (2Q, dc)`` product."""
    a = amp[:, None]
    bs = np.sin(px) * a
    bc = np.cos(px) * a
    left = np.concatenate((np.cos(py), np.sin(py)), axis=0).T
    right = np.concatenate((bs, bc), axis=0)
    return left @ right


def _blue_noise(n: int) -> np.ndarray:
    """A blue-noise threshold tile in [0, 1), built once per grid size."""
    rng = np.random.default_rng(0x5EED)
    w = rng.standard_normal((n, n))

    fy = np.fft.fftfreq(n)[:, None]
    fx = np.fft.fftfreq(n)[None, :]
    r = np.sqrt(fy * fy + fx * fx)
    w = np.real(np.fft.ifft2(np.fft.fft2(w) * r))

    flat = w.ravel()
    order = np.argsort(flat, kind="stable")
    ranks = np.empty(flat.size, dtype=np.float32)
    ranks[order] = (np.arange(flat.size, dtype=np.float32) + 0.5) / flat.size
    return ranks.reshape(n, n)


def _tile_index(dr: int, dc: int) -> tuple[np.ndarray, np.ndarray]:
    """Absolute dot position modulo the tile, precomputed per size."""
    return (np.arange(dr, dtype=np.int32) % TILE,
            np.arange(dc, dtype=np.int32) % TILE)