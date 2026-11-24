"""Star Trails on a GPU (the Android app): TrailsGpu keeps the long exposure itself and draws each
star's newest stretch of arc into it from ``star_trails_gpu``'s numbers and the stars
``star_trails_gpu_bytes`` sends once. Here the vertex shader's maths (TrailsGpu.STAR_VS), fed the
very bytes and numbers the app gets, must put every star where the Python picture has it and give
it the same light."""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np

from spektr_audio.modes import Ctx
from spektr_audio.modes import cosmos as CO
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN["ember"])
SRC = Path(__file__).resolve().parent.parent / "android/app/src/main/kotlin/dev/spektr/TrailsGpu.kt"


def _ctx(st, k, w=113 * 2, h=34 * 2):
    b = np.random.default_rng(k).random(16)
    hit = k % 30 == 0
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=k / 60.0, dt=1 / 60, energy=0.4, silent=False, palette=PAL, state=st,
               onsets=1 if hit else 0, onset_seq=k // 30, onset_strength=0.8 if hit else 0.0)


def _vertex(P, stars, end):
    """TrailsGpu.STAR_VS on arrays: each star's place in design dots and its light."""
    r, th0, mag, band = stars.T.astype(np.float64)
    th = th0 - P[4] + (0.0 if end else P[5])
    x, y = P[2] + r * np.cos(th), P[3] + r * np.sin(th)
    level = P[16:28][band.astype(int)]
    light = np.clip(mag * (0.45 * (0.6 + 0.4 * P[9]) + 0.55 * (0.35 + 0.65 * level)) + 0.35 * P[10] * mag, 0, 1)
    return x, y, light


def test_the_stars_go_where_the_terminal_puts_them():
    st = {}
    stars = None
    for k in range(600):
        ctx = _ctx(st, k)
        P = CO.star_trails_gpu(ctx).astype(np.float64)
        data = CO.star_trails_gpu_bytes(ctx, stars is None)
        if stars is None:
            stars = np.frombuffer(data, "<f4").reshape(-1, 4)
            assert stars.shape[0] == int(P[11])
        else:
            assert data == b""
        if k % 50 == 49:
            sky = ctx.scratch("star_trails", lambda: None)
            x, y, light = _vertex(P, stars, end=True)
            # float32 on the way: a star's place within a hundredth of a dot.
            assert np.abs(x - (sky["pole_x"] + sky["r"] * np.cos(sky["th"]))).max() < 0.02
            assert np.abs(y - (sky["pole_y"] + sky["r"] * np.sin(sky["th"]))).max() < 0.02
            now = sky["gpu_now"]
            level = now["level"][sky["band"]]
            want = np.clip(sky["mag"] * (0.45 * (0.60 + 0.40 * now["lift"]) + 0.55 * (0.35 + 0.65 * level))
                           + 0.35 * now["flare"] * sky["mag"], 0, 1)
            assert np.abs(light - want).max() < 1e-4
            x0, _y0, _ = _vertex(P, stars, end=False)
            back = sky["pole_x"] + sky["r"] * np.cos(sky["th"] + now["dth"])
            assert np.abs(x0 - back).max() < 0.02


def test_the_numbers_are_laid_out_as_the_shaders_read_them():
    P = CO.star_trails_gpu(_ctx({}, 0))
    assert P.size == CO.TRAILS_GPU_FLOATS == 49
    src = SRC.read_text(encoding="utf-8")
    assert "glUniform1fv(loc(starProg, \"uLevel\"), 12, v, 16)" in src
    assert "glUniform1fv(loc(outProg, \"uLut\"), 17, v, 32)" in src
    assert "v[11].toInt()" in src
