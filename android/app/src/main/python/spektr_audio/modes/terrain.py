"""Modes built for the Android terrain view."""

from __future__ import annotations

import math

import numpy as np

from ..render import cell_max  # noqa: F401 — kept for parity with siblings
from . import Ctx, empty, mode


def _aspect(w: int, h: int) -> float:
    """Field-pixel aspect: a cell is twice as tall as wide, and the field is two rows per cell, so field pixels are square — scale x by width/height."""
    return w / max(1, h)


def _soft(field: np.ndarray, knee: float = 0.18) -> np.ndarray:
    """Fold a field into 0..1 without ever landing flat on either end."""
    k = np.float32(knee)
    out = np.asarray(field, dtype=np.float32)
    out = np.where(out < k, k * np.exp((out - k) / k), out)
    out = np.where(out > 1.0 - k, 1.0 - k * np.exp((1.0 - k - out) / k), out)
    return out.astype(np.float32)


_SWELL_RIPPLES = 6
_SWELL_RIPPLE_LIFE = 2.6


def _swell_state(w: int, fh: int, cell_aspect: float = 2.0) -> dict:
    rng = np.random.default_rng(211)
    # The width in units of the height, so a ripple is round: 2:1 cells unless the terminal said
    # otherwise (ctx.cell_aspect, termcaps.py).
    span = _aspect(w, fh // 2) * (2.0 / cell_aspect)
    xs = np.linspace(-span, span, w, dtype=np.float32)[None, :]
    ys = np.linspace(-1.0, 1.0, fh, dtype=np.float32)[:, None]
    return {
        "xs": np.broadcast_to(xs, (fh, w)).copy(),
        "ys": np.broadcast_to(ys, (fh, w)).copy(),
        "x1": xs[0].astype(np.float64),
        "y1": ys[:, 0].astype(np.float64),
        "u": np.empty((fh, 6), dtype=np.float32),
        "v": np.empty((6, w), dtype=np.float32),
        "field": np.empty((fh, w), dtype=np.float32),
        "tmp": np.empty((fh, w), dtype=np.float32),
        "tmp2": np.empty((fh, w), dtype=np.float32),
        "cx": np.zeros(_SWELL_RIPPLES),
        "cy": np.zeros(_SWELL_RIPPLES),
        "born": np.full(_SWELL_RIPPLES, -1e9),
        "power": np.zeros(_SWELL_RIPPLES),
        "rng": rng,
    }


@mode("Swell", group="terrain",
      blurb="an open sea in half-tones — built for the Android terrain view")
def swell(ctx: Ctx):
    """A sea whose swell is the spectrum and whose splashes are the beat."""
    w, h = ctx.w, ctx.h
    if h < 6 or w < 16:
        return empty(w, h)

    fh = h * 2
    st = ctx.scratch("swell", lambda: _swell_state(w, fh, ctx.cell_aspect))
    rng = st["rng"]
    t = ctx.t

    bass = ctx.range(0.0, 0.2)
    mid = ctx.range(0.15, 0.7)

    # Three travelling waves, sin(a x + b y + c). Each splits into an x part and a y part,
    # sin(a x) cos(b y + c) + cos(a x) sin(b y + c), so the whole sum is one (fh x 6) by (6 x w)
    # product: six short rows of sines instead of three full grids of them.
    x1, y1, u, v = st["x1"], st["y1"], st["u"], st["v"]
    for i, (amp, a, b, c) in enumerate((
            (0.16 + bass * 0.28, 2.1, -1.1, t * 0.9),
            (0.05 + mid * 0.15, 4.7, 2.9, -t * 1.7 + 1.3),
            (0.025 + mid * 0.09, 9.3, -5.1, t * 2.9 + 0.5))):
        ax = a * x1
        by = b * y1 + c
        v[2 * i] = np.sin(ax)
        v[2 * i + 1] = np.cos(ax)
        u[:, 2 * i] = amp * np.cos(by)
        u[:, 2 * i + 1] = amp * np.sin(by)
    field = np.matmul(u, v, out=st["field"])
    field += 0.5

    if ctx.onsets:
        hard = float(np.clip(ctx.onset_strength, 0.0, 1.0))
        slot = int(np.argmin(st["born"]))
        st["cx"][slot] = rng.uniform(-0.8, 0.8)
        st["cy"][slot] = rng.uniform(-0.7, 0.7)
        st["born"][slot] = t
        st["power"][slot] = 0.16 + 0.26 * hard

    # Ripples, one at a time into the field, in float32 and in place.
    a, b = st["tmp"], st["tmp2"]
    xs, ys = st["xs"], st["ys"]
    for slot in np.flatnonzero((t - st["born"]) < _SWELL_RIPPLE_LIFE):
        age = t - float(st["born"][slot])
        front = np.float32(age * 1.4)
        np.subtract(xs, np.float32(st["cx"][slot]), out=a)
        np.multiply(a, a, out=a)
        np.subtract(ys, np.float32(st["cy"][slot]), out=b)
        np.multiply(b, b, out=b)
        a += b
        np.sqrt(a, out=a)
        a -= front                                   # distance from the front
        np.multiply(a, np.float32(14.0), out=b)
        np.sin(b, out=b)                             # the ring
        np.multiply(a, a, out=a)
        a *= np.float32(-1.0 / 0.02)
        np.exp(a, out=a)                             # the band around the front
        a *= b
        a *= np.float32(math.exp(-age * 1.6) * float(st["power"][slot]))
        field += a

    field = _soft(field)

    ramped = ctx.ramp(field)
    codes = np.full((h, w), 0x2580, dtype=np.int32)
    return codes, ramped[0::2].astype(np.int32), ramped[1::2].astype(np.int32)


_TERRA_BUMPS = 5
_TERRA_BUMP_LIFE = 7.0
_TERRA_OCTAVES = ((3.0, 0.55), (6.5, 0.30), (13.0, 0.15))


def _terra_state(w: int, fh: int) -> dict:
    rng = np.random.default_rng(97)
    xs = np.linspace(0.0, _aspect(w, fh // 2), w, dtype=np.float32)[None, :]
    ys = np.linspace(0.0, 1.0, fh, dtype=np.float32)[:, None]
    return {
        "xs": np.broadcast_to(xs, (fh, w)).copy(),
        "ys": np.broadcast_to(ys, (fh, w)).copy(),
        "xs1": xs[0].copy(),
        "ys1": ys[:, 0].copy(),
        "bx": np.zeros(_TERRA_BUMPS),
        "by": np.zeros(_TERRA_BUMPS),
        "born": np.full(_TERRA_BUMPS, -1e9),
        "power": np.zeros(_TERRA_BUMPS),
        "drift": rng.uniform(0.0, 40.0, (2,)),
        "rng": rng,
    }


_HASH_U = 12.9898
_HASH_V = 78.233
_SIN_U, _COS_U = math.sin(_HASH_U), math.cos(_HASH_U)
_SIN_V, _COS_V = math.sin(_HASH_V), math.cos(_HASH_V)
_SIN_UV, _COS_UV = math.sin(_HASH_U + _HASH_V), math.cos(_HASH_U + _HASH_V)


def _sine_noise(u: np.ndarray, v: np.ndarray, freq: float, seed: float) -> np.ndarray:
    """Hash-free value noise: sines of lattice coordinates, smoothed."""
    su = u * freq + seed
    sv = v * freq * 0.62 + seed * 1.7
    iu, iv = np.floor(su), np.floor(sv)
    fu, fv = su - iu, sv - iv
    fu = fu * fu * (3.0 - 2.0 * fu)
    fv = fv * fv * (3.0 - 2.0 * fv)
    base = iu * _HASH_U + iv * _HASH_V + seed
    sb, cb = np.sin(base), np.cos(base)
    n00 = sb
    n10 = sb * _COS_U + cb * _SIN_U
    n01 = sb * _COS_V + cb * _SIN_V
    n11 = sb * _COS_UV + cb * _SIN_UV
    top = n00 * (1 - fu) + n10 * fu
    bot = n01 * (1 - fu) + n11 * fu
    return (top * (1 - fv) + bot * fv).astype(np.float32)
