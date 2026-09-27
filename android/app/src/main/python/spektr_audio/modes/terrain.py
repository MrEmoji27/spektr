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


def _swell_state(w: int, fh: int) -> dict:
    rng = np.random.default_rng(211)
    xs = np.linspace(-_aspect(w, fh // 2), _aspect(w, fh // 2), w, dtype=np.float32)[None, :]
    ys = np.linspace(-1.0, 1.0, fh, dtype=np.float32)[:, None]
    return {
        "xs": np.broadcast_to(xs, (fh, w)).copy(),
        "ys": np.broadcast_to(ys, (fh, w)).copy(),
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
    st = ctx.scratch("swell", lambda: _swell_state(w, fh))
    rng = st["rng"]
    t = ctx.t

    bass = ctx.range(0.0, 0.2)
    mid = ctx.range(0.15, 0.7)

    swell_long = (0.16 + bass * 0.28) * np.sin(
        st["xs"] * 2.1 - st["ys"] * 1.1 + t * 0.9)
    swell_mid = (0.05 + mid * 0.15) * np.sin(
        st["xs"] * 4.7 + st["ys"] * 2.9 - t * 1.7 + 1.3)
    chop = (0.025 + mid * 0.09) * np.sin(
        st["xs"] * 9.3 - st["ys"] * 5.1 + t * 2.9 + 0.5)
    field = 0.5 + swell_long + swell_mid + chop

    if ctx.onsets:
        hard = float(np.clip(ctx.onset_strength, 0.0, 1.0))
        slot = int(np.argmin(st["born"]))
        st["cx"][slot] = rng.uniform(-0.8, 0.8)
        st["cy"][slot] = rng.uniform(-0.7, 0.7)
        st["born"][slot] = t
        st["power"][slot] = 0.16 + 0.26 * hard

    alive = (t - st["born"]) < _SWELL_RIPPLE_LIFE
    if alive.any():
        age = (t - st["born"])[alive]
        dx = st["xs"] - st["cx"][alive][:, None, None]
        dy = st["ys"] - st["cy"][alive][:, None, None]
        dist = np.sqrt(dx * dx + dy * dy)
        front = age[:, None, None] * 1.4
        band = np.exp(-((dist - front) ** 2) / 0.02)
        ring = np.sin((dist - front) * 14.0)
        fade = np.exp(-age[:, None, None] * 1.6) * st["power"][alive][:, None, None]
        field += np.sum(band * ring * fade, axis=0)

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
