"""Ember on a GPU (the Android app), on the points path: PointsGpu draws every spark as a point over
the coal bed and its haze, from ``ember_gpu``'s numbers and bytes. Here the bytes must carry exactly
the sparks and heat the Python picture draws, and a numpy copy of PointsGpu.EMBER_BG_FS, asked at
every design dot with the Python picture's own grain, must give the bed and haze it has."""
from __future__ import annotations

import numpy as np

from spektr_audio.modes import Ctx
from spektr_audio.modes import lofi as LO
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN["ember"])


def _ctx(st, k, w=113 * 2, h=34 * 2):
    b = np.random.default_rng(k).random(16)
    hit = k % 40 == 0
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=k / 60.0, dt=1 / 60, energy=0.5, silent=False, palette=PAL, state=st,
               onsets=1 if hit else 0, onset_seq=k // 40, onset_strength=0.8 if hit else 0.0)


def _bed_twin(P, lv, grain):
    """PointsGpu.EMBER_BG_FS at the centre of every design dot (``grain`` for the hash)."""
    dc, dr = int(P[0]), int(P[1])
    top, bed_h = float(P[16]), float(P[17])
    Y, X = np.mgrid[0:dr, 0:dc].astype(np.float64)
    c = np.clip(X, 0, lv.size - 1)
    i = np.floor(c).astype(int)
    lvx = lv[i] + (lv[np.minimum(i + 1, lv.size - 1)] - lv[i]) * (c - i)
    bed = (0.18 + 0.8 * lvx) * (0.55 + 0.45 * np.clip((Y - top) / max(bed_h - 1, 1), 0, 1))
    haze = np.clip(1.0 - (top - Y) / np.maximum(lvx * dr * 0.55, 1.0), 0, 1) * lvx
    hz = np.where(grain < haze * 0.7, 0.14 + 0.5 * haze, 0.0)
    return np.where(Y >= top - 0.5, bed, hz)


def test_the_bytes_carry_the_terminals_fire():
    st = {}
    sparks = 0
    for k in range(600):
        ctx = _ctx(st, k)
        P = LO.ember_gpu(ctx)
        n, nb = int(P[2]), int(P[4])
        f = np.frombuffer(LO.ember_gpu_bytes(ctx, False), "<f4").astype(np.float64)
        pts, lv = f[:n * 4].reshape(n, 4), f[n * 4:]
        fire = ctx.scratch("ember", LO._ember_state)
        assert n == int((fire["y"] >= 0.0).sum()) and nb == int(P[0])
        sparks = max(sparks, n)
        if k % 60 == 59:
            now = {"lv": lv.astype(np.float32), "bed_h": int(P[17]), "sx": np.zeros(0), "sy": np.zeros(0),
                   "spark": np.zeros(0)}
            heat = LO._ember_heat(ctx, fire, now)
            twin = _bed_twin(P, lv, ctx.scratch("ember_grain", lambda: None))
            assert (np.abs(twin - heat) > 0.01).mean() < 0.002
    assert sparks > 20
