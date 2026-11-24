"""The Lockets on a GPU (the Android app): GridRenderer.LOCKET_FS measures every pixel in heart radii
and draws the rim by its band and the rings by their profile, from ``locket_gpu`` /
``locket_beat_gpu`` and the outline ``locket_gpu_bytes`` sends. Here a numpy copy of that shader,
asked at every design dot, must light the dots the Python picture lights (the terminal reads the
rings through a 1024-step table and the band through 256 angles, so a dot on an edge may differ)."""
from __future__ import annotations

import numpy as np
import pytest

from spektr_audio.modes import Ctx
from spektr_audio.modes import field_hearts as FH
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN["ember"])


def _ctx(st, k, w=113, h=34):
    b = np.random.default_rng(k // 4).random(16)
    hit = k % 24 == 0
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=k / 60.0, dt=1 / 60, energy=0.5, silent=False, palette=PAL, state=st,
               onsets=1 if hit else 0, onset_seq=k // 24, onset_strength=0.8 if hit else 0.0,
               tempo_bpm=120.0, beat_phase=(k / 30.0) % 1.0)


def _shader_glow(P, r_h, even_width=False):
    P = np.asarray(P, dtype=np.float64)
    dc, dr, core, beat, n = int(P[0]), int(P[1]), P[2], P[3], int(P[4])
    Y, X = np.mgrid[0:dr, 0:dc].astype(np.float64)
    cx, cy = (dc - 1) / 2.0, (dr - 1) / 2.0
    gx, gy = (X - cx) / max(cx, 1), (cy - Y) / max(cy, 1)
    ang = np.arctan2(gy, gx)
    ai = ((ang + np.pi) / (2 * np.pi) * 1024).astype(int) % 1024
    scale = np.sqrt(gx * gx + gy * gy) / np.maximum(r_h[ai], 1e-3)
    turn = np.mod((ang + np.pi / 2) / (2 * np.pi), 1.0)
    tpos = (1 - np.abs(turn * 2 - 1)) * 7
    t0 = np.floor(tpos).astype(int)
    t1 = np.minimum(t0 + 1, 7)
    tf = (1 - np.cos((tpos - t0) * np.pi)) * 0.5
    lv = P[16:24]
    band = lv[t0] * (1 - tf) + lv[t1] * tf
    even = np.ones_like(scale)
    if even_width:
        side = r_h[512]
        g0 = 1.0 / (max(cx, 1.0) * side)
        gy_, gx_ = np.gradient(scale)
        even = np.clip(g0 / np.maximum(np.hypot(gx_, gy_), 1e-6), 0.35, 3.0)
    glow = np.where(np.abs(scale - core * (0.94 + 0.16 * band)) * even < 0.020 + 0.018 * beat + 0.016 * band,
                    0.45 + 0.30 * band + 0.25 * beat, 0.0)
    for k in range(n):
        sc, w, a, pw = P[24 + 4 * k:28 + 4 * k]
        d = np.abs(scale - sc) * even / w
        glow = np.where(d < 1, np.maximum(glow, a * (1 - d ** (3 if pw > 2.5 else 2))), glow)
    return glow


def _grow(m):
    g = m.copy()
    g[1:] |= m[:-1]
    g[:-1] |= m[1:]
    g[:, 1:] |= m[:, :-1]
    g[:, :-1] |= m[:, 1:]
    return g


@pytest.mark.parametrize("beat_mode", [False, True])
def test_the_shaders_maths_give_the_terminals_hearts(beat_mode):
    gpu = FH.locket_beat_gpu if beat_mode else FH.locket_gpu
    a, b = {}, {}
    r_h = np.frombuffer(FH.locket_gpu_bytes(None, True), "<f4").astype(np.float64)
    rings = stray = lit = 0
    for k in range(600):
        P = gpu(_ctx(a, k))
        cb = _ctx(b, k)
        g = cb.scratch("locket_geo", lambda: FH._locket_geo(cb.dot_rows, cb.dot_cols))
        core, beat, rl = FH._locket_beat_advance(cb, g) if beat_mode else FH._locket_advance(cb, g)
        glow = FH._locket_rings(g, FH._locket_rim(cb, g, core, beat), rl)
        rings = max(rings, int(P[4]))
        if k % 40 == 39:
            t, h = _shader_glow(P, r_h) > 0.10, glow > 0.10
            stray += int((t & ~_grow(h)).sum() + (h & ~_grow(t)).sum())
            lit += int(h.sum())
    assert stray < 0.01 * lit, (stray, lit)
    assert rings >= 2

