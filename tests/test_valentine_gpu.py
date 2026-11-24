"""Valentine on a GPU (the Android app): GridRenderer.VAL_FS draws the big heart from its outline
(``valentine_gpu_bytes``) and the small hearts from ``valentine_gpu``'s numbers at the screen's own
detail. Here a numpy copy of that shader, asked at every design dot (reading the outline at the
nearest angle, as the terminal does), must light the dots the Python picture lights."""
from __future__ import annotations

import numpy as np

from spektr_audio.modes import Ctx
from spektr_audio.modes import field_hearts as FH
from spektr_audio.palette import BUILTIN, Palette
from spektr_audio.render import pack_braille

PAL = Palette(BUILTIN["ember"])


def _ctx(st, k, w=113, h=34):
    b = np.random.default_rng(k).random(16)
    hit = k % 30 == 0
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=k / 60.0, dt=1 / 60, energy=0.5, silent=False, palette=PAL, state=st,
               onsets=1 if hit else 0, onset_seq=k // 30, onset_strength=0.8 if hit else 0.0)


def _shader_field(P, r_h):
    P = np.asarray(P, dtype=np.float64)
    dc, dr, scale, n = int(P[0]), int(P[1]), P[2], int(P[3])
    Y, X = np.mgrid[0:dr, 0:dc].astype(np.float64)
    cx, cy = (dc - 1) / 2.0, (dr - 1) / 2.0
    gx, gy = (X - cx) / max(cx, 1), (cy - Y) / max(cy, 1)
    w = gy + 0.05
    ai = ((np.arctan2(w, gx) + np.pi) / (2 * np.pi) * 1024).astype(int) % 1024
    t = np.sqrt(gx * gx + w * w) / r_h[ai] / scale
    field = np.where(t <= 1, 0.45 + 0.55 * (1 - t), 0.0)
    for k in range(n):
        hx, hy, hs = P[16 + 4 * k:19 + 4 * k]
        sx, sy = (gx - hx) / hs, (gy - hy) / hs * 1.15
        q = sx * sx + sy * sy - 1
        field = np.where(q ** 3 - sx * sx * sy ** 3 <= 0, np.maximum(field, 0.9), field)
    return field


def test_the_shaders_maths_give_the_terminals_hearts():
    a, b = {}, {}
    r_h = None
    seen = 0
    for k in range(600):
        ctx = _ctx(a, k)
        P = FH.valentine_gpu(ctx)
        data = FH.valentine_gpu_bytes(ctx, r_h is None)
        if r_h is None:
            r_h = np.frombuffer(data, "<f4").astype(np.float64)
        codes, _idx = FH.valentine(_ctx(b, k))
        seen = max(seen, int(P[3]))
        if k % 50 == 49:
            assert (pack_braille(_shader_field(P, r_h) > 0) != codes).mean() < 0.01
    assert seen >= 3
