"""Retro on a GPU (the Android app): GridRenderer.RETRO_FS draws the sun, the floor, the skyline and
the stars per pixel from ``retro_gpu``'s numbers and the spectrum ``retro_gpu_bytes`` sends. Here a
numpy copy of that shader, asked at every design dot, must light about the dots the Python picture
lights (the terminal snaps the floor's rows to dots and its lines to one dot a row; the shader
draws both smooth, so a dot near a line may differ)."""
from __future__ import annotations

import numpy as np

from spektr_audio.modes import Ctx
from spektr_audio.modes import scenes as SC
from spektr_audio.palette import BUILTIN, Palette
from spektr_audio.render import pack_braille

PAL = Palette(BUILTIN["ember"])


def _ctx(st, k, w=113, h=34):
    b = np.random.default_rng(k // 6).random(16)
    hit = k % 20 == 0
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=k / 60.0, dt=1 / 60, energy=0.5, silent=False, palette=PAL, state=st,
               onsets=1 if hit else 0, onset_seq=k // 20, onset_strength=0.8 if hit else 0.0,
               tempo_bpm=120.0, beat_phase=(k / 30.0) % 1.0, bar_confidence=0.9,
               beat_in_bar=(k // 30) % 4, bar_phase=(k / 120.0) % 1.0)


_BITS = ((0, 0, 0x01), (1, 0, 0x02), (2, 0, 0x04), (0, 1, 0x08), (1, 1, 0x10), (2, 1, 0x20),
         (3, 0, 0x40), (3, 1, 0x80))


def _unpack(codes):
    """A braille picture's dots (Unicode's bit order; pack_braille round-trips through this)."""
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


def _shader_lit(P, levels):
    P = np.asarray(P, dtype=np.float64)
    dc, dr, h, stripe, scroll = int(P[0]), int(P[1]), P[2], P[3], P[4]
    stars = int(P[7])
    Y, X = np.mgrid[0:dr, 0:dc].astype(np.float64)
    floor_r, cx, sun_r = dr - h, (dc - 1) / 2.0, h * 0.85
    rd = h - Y
    disc = (Y < h) & (rd <= sun_r) & (np.abs(X - cx) <= np.sqrt(np.maximum(sun_r ** 2 - rd ** 2, 0)))
    zone, period = sun_r * 0.62, max(3.0, sun_r * 0.17)
    sink = np.clip(1 - rd / max(zone, 1e-6), 0, 1)
    slit = np.clip(period * (0.22 + sink * 0.28), 0.8, 3.0)
    banded = (rd < zone) & (np.mod(rd + stripe * period, period) < slit)
    lit = disc & ~banded
    line = np.abs(Y - h) < 0.5
    t = (Y - h) / max(1, floor_r - 1)
    for i in range(19):
        bx = i * (dc - 1) / 18.0
        slope = (bx - cx) / max(1, floor_r - 1)
        line |= (Y > h) & (np.abs(X - (cx + (bx - cx) * t)) / np.sqrt(1 + slope * slope) < 0.5)
    for k in range(10):
        z = ((k + scroll) / 10.0) % 1.0
        yk = h + 1 + z * z * max(1, floor_r - 2)
        if yk < dr:
            line |= (Y > h) & (np.abs(Y - yk) < 0.5)
    lit |= line
    lv = lambda c: np.interp(np.clip(c, 0, dc - 1), np.arange(dc), levels)
    w0 = np.clip(h - np.maximum(lv(X - 0.5), 0.03) * h * 0.85, 0, dr - 1)
    w1 = np.clip(h - np.maximum(lv(X + 0.5), 0.03) * h * 0.85, 0, dr - 1)
    lit |= (Y >= np.minimum(w0, w1) - 0.5) & (Y <= np.maximum(w0, w1) + 0.5)
    for k in range(stars):
        sx, sy = P[16 + 4 * k], P[17 + 4 * k]
        lit |= np.hypot(X - sx, Y - sy) <= 0.5
    return lit


def test_the_shaders_maths_give_the_terminals_sunset():
    a, b = {}, {}
    stray = lit = 0
    for k in range(300):
        ctx = _ctx(a, k)
        P = SC.retro_gpu(ctx)
        levels = np.frombuffer(SC.retro_gpu_bytes(ctx, False), "<f4").astype(np.float64)
        cb = _ctx(b, k)
        codes, _ = SC.retro(cb)
        if k % 30 == 29:
            twin = _shader_lit(P, levels)
            dots = _unpack(codes)
            assert np.array_equal(pack_braille(dots), codes)
            stray += int((twin & ~_grow(dots)).sum() + (dots & ~_grow(twin)).sum())
            lit += int(dots.sum())
    assert stray < 0.03 * lit, (stray, lit)
