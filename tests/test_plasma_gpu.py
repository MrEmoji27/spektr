"""Plasma on a GPU (the Android app): GridRenderer.PLASMA_FS works the four waves out at the screen's
own detail from ``plasma_gpu``'s numbers. Here a numpy copy of that shader, asked at the terminal's
own samples, must give the field the Python picture has (its colours, before the shader's noise
blends one step into the next)."""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np

from spektr_audio.modes import Ctx
from spektr_audio.modes import field_spectral as FS
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN["ember"])
SRC = Path(__file__).resolve().parent.parent / "android/app/src/main/kotlin/dev/spektr/GridRenderer.kt"


def _ctx(k, w=113, h=34):
    b = np.random.default_rng(k).random(16)
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=k / 7.0, dt=1 / 60, energy=0.2 + 0.4 * (k % 5) / 4, silent=False, palette=PAL, state={})


def _shader_field(P):
    P = np.asarray(P, dtype=np.float64)
    dc, dr, t, lows, mids, highs, energy = P[:7]
    Y, X = np.mgrid[0:int(dr), 0:int(dc)].astype(np.float64)
    x, y = X / max(1, dc - 1), Y / max(1, dr - 1)
    r = np.sqrt((x - 0.5) ** 2 * 2.2 + (y - 0.5) ** 2) * 7.0
    v = np.sin(r - t * 2.2 * (0.4 + highs * 2.0)) + np.sin(2 * x + 2 * y + t * 0.9)
    v += np.sin((x * 3.0 + t * 0.7) * (1.0 + lows * 1.4)) + np.sin((y * 2.5 - t * 0.5) * (1.0 + mids * 1.2))
    return np.clip((v + 4.0) * 0.125 * (0.35 + energy * 1.5), 0, 1)


def test_the_shaders_maths_give_the_terminals_field():
    for k in range(40):
        ctx = _ctx(k)
        P = FS.plasma_gpu(ctx)
        codes, top, bottom = FS.plasma(_ctx(k))
        idx = np.empty((ctx.h * 2, ctx.w), dtype=np.int64)
        idx[0::2], idx[1::2] = top, bottom
        twin = np.asarray(ctx.ramp(_shader_field(P)))
        assert (twin != idx).mean() < 0.002


def test_the_kotlin_side_agrees():
    src = SRC.read_text(encoding="utf-8")
    assert "PLASMA_FLOATS = 33" in src and "uniform float uP[33];" in src and FS.PLASMA_GPU_FLOATS == 33
    assert re.search(r"IntArray\(\(GPU_FIELD_SHADERS\.keys\.maxOrNull\(\) \?: 0\) \+ 1\)", src)
