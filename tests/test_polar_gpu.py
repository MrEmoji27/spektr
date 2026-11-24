"""Radial and Arcs on a GPU (the Android app): GridRenderer.RADIAL_FS and ARCS_FS draw the spokes and
the rings per pixel from ``radial_gpu`` / ``arcs_gpu``. Here numpy copies of those shaders, asked
at every design dot, must light about the dots the Python picture lights (the terminal steps
through 512 angles and a 512-step ring table, the shaders blend; an edge may move a dot)."""
from __future__ import annotations

import numpy as np
import pytest

from spektr_audio.modes import Ctx
from spektr_audio.modes import particles as PA
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN["ember"])
_BITS = ((0, 0, 0x01), (1, 0, 0x02), (2, 0, 0x04), (0, 1, 0x08), (1, 1, 0x10), (2, 1, 0x20),
         (3, 0, 0x40), (3, 1, 0x80))


def _ctx(st, k, w=113, h=34):
    b = np.random.default_rng(k // 6).random(16)
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=k / 60.0, dt=1 / 60, energy=0.5, silent=False, palette=PAL, state=st)


def _unpack(codes):
    h, w = codes.shape
    bits = np.where(codes >= 0x2800, codes - 0x2800, 0)
    dots = np.zeros((h * 4, w * 2), bool)
    for r, c, b in _BITS:
        dots[r::4, c::2] = (bits & b) != 0
    return dots


def _grow(m):
    g = m.copy()
    g[1:] |= m[:-1]
    g[:-1] |= m[1:]
    g[:, 1:] |= m[:, :-1]
    g[:, :-1] |= m[:, 1:]
    return g


def _polar(P):
    dc, dr = int(P[0]), int(P[1])
    Y, X = np.mgrid[0:dr, 0:dc].astype(np.float64)
    cx, cy = dc / 2.0, dr / 2.0
    xs, ys = (X - cx) * (cy / max(cx, 1)), Y - cy
    return np.hypot(xs, ys), np.mod(np.arctan2(ys, xs) / (2 * np.pi), 1.0), max(1.0, cy - 1)


def _band_at(turn, spin, bands):
    n = bands.size
    pos = np.mod(turn + spin, 1.0) * n
    b0 = np.floor(pos).astype(int) % n
    tm = (1 - np.cos((pos - np.floor(pos)) * np.pi)) * 0.5
    return bands[b0] * (1 - tm) + bands[(b0 + 1) % n] * tm


def _radial_lit(P):
    dist, turn, max_r = _polar(P)
    n = int(P[2])
    inner = max_r * 0.18
    span = (max_r - inner) * _band_at(turn, P[3], P[16:16 + n]) * P[4]
    wedge = np.mod(turn * n, 1.0)
    outside = (dist >= inner) & ~((wedge < 0.06) | (wedge > 0.94))
    return ((dist <= inner + span) & outside) | (np.abs(dist - inner) < 0.9)


def _arcs_lit(P):
    dist, turn, max_r = _polar(P)
    u = dist / max_r
    ring = np.zeros_like(u)
    for j in range(int(P[2])):
        r, w, a = P[16 + 3 * j:19 + 3 * j]
        near = np.abs(u - r)
        ring = np.where(near < w, np.maximum(ring, (1 - near / w) * a), ring)
    m = int(P[4])
    heat = np.where(ring > 0.06, ring * (_band_at(turn, P[3], P[52:52 + m]) * 0.45 + 0.55), 0.0)
    return heat > 0.06


@pytest.mark.parametrize("which", ["radial", "arcs"])
def test_the_shaders_maths_give_the_terminals_picture(which):
    gpu, fn, twin = ((PA.radial_gpu, PA.radial, _radial_lit) if which == "radial"
                     else (PA.arcs_gpu, PA.arcs, _arcs_lit))
    a, b = {}, {}
    stray = lit = 0
    for k in range(300):
        P = np.asarray(gpu(_ctx(a, k)), dtype=np.float64)
        codes, _ = fn(_ctx(b, k))
        if k % 30 == 29:
            t, d = twin(P), _unpack(codes)
            stray += int((t & ~_grow(d)).sum() + (d & ~_grow(t)).sum())
            lit += int(d.sum())
    assert stray < 0.02 * lit, (stray, lit)
