"""Rain on a GPU (the Android app), on the points path: PointsGpu draws every streak as a line
fading behind its drop and every splash as points, over the glows behind the glass, from
``rain_gpu``'s numbers and bytes. Here the bytes must carry exactly the drops and splashes the
Python picture draws, and a numpy copy of PointsGpu.RAIN_BG_FS, asked at every design dot, must
give the glows the Python picture has."""
from __future__ import annotations

import numpy as np

from spektr_audio.modes import Ctx
from spektr_audio.modes import lofi as LO
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN["ember"])


def _ctx(st, k, w=113 * 2, h=34 * 2):
    b = np.random.default_rng(k).random(16)
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=k / 60.0, dt=1 / 60, energy=0.5, silent=False, palette=PAL, state=st)


def _glow_twin(P):
    """PointsGpu.RAIN_BG_FS at the centre of every design dot."""
    dc, dr = int(P[0]), int(P[1])
    Y, X = np.mgrid[0:dr, 0:dc].astype(np.float64)
    v = np.zeros_like(X)
    for k in range(6):
        cx, cy, r, a = P[16 + 4 * k:20 + 4 * k].astype(np.float64)
        box = (np.abs(X - cx) <= 2 * r) & (np.abs(Y - cy) <= 2 * r)
        d2 = ((X - cx) ** 2 + (Y - cy) ** 2) / max(r * r, 1e-6)
        v = np.where(box, np.maximum(v, np.exp(-d2) * a), v)
    return v


def test_the_bytes_carry_the_terminals_rain():
    st = {}
    drops = splashes = 0
    for k in range(900):
        ctx = _ctx(st, k)
        P = LO.rain_gpu(ctx)
        n, m = int(P[2]), int(P[3])
        f = np.frombuffer(LO.rain_gpu_bytes(ctx, False), "<f4").astype(np.float64)
        pts, lines = f[:n * 4].reshape(n, 4), f[n * 4:n * 4 + m * 6].reshape(m, 6)
        sky = ctx.scratch("rain", LO._rain_state)
        live = np.flatnonzero(sky["y"] >= 0.0)
        assert m == live.size and n == 3 * int((sky["sage"] >= 0.0).sum())
        assert np.allclose(lines[:, 0], sky["x"][live], atol=1e-3) and np.allclose(lines[:, 1], sky["y"][live], atol=1e-3)
        drops, splashes = max(drops, m), max(splashes, n)
        if k % 100 == 99:
            dry = dict(sky, y=np.full_like(sky["y"], -1.0), sage=np.full_like(sky["sage"], -1.0))
            heat = LO._rain_heat(ctx, dry, {"bass": 0.0})
            assert (np.abs(_glow_twin(P) - heat) > 0.01).mean() < 0.001
    assert drops > 30 and splashes > 0
