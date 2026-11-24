"""Snow on a GPU (the Android app), on the points path: PointsGpu draws every flake as a point (its
plane its shape) over the drifts, from ``snow_gpu``'s numbers and bytes. Here the bytes must carry
exactly the flakes and drifts the Python picture draws, and a numpy copy of PointsGpu.SNOW_BG_FS,
asked at every design dot, must give the drifts the Python picture has."""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np

from spektr_audio.modes import Ctx
from spektr_audio.modes import _points as PT
from spektr_audio.modes import lofi as LO
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN["ember"])
SRC = Path(__file__).resolve().parent.parent / "android/app/src/main/kotlin/dev/spektr/PointsGpu.kt"


def _ctx(st, k, w=113 * 2, h=34 * 2):
    b = np.random.default_rng(k).random(16)
    hit = k % 25 == 0
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=k / 60.0, dt=1 / 60, energy=0.5, silent=False, palette=PAL, state=st,
               onsets=1 if hit else 0, onset_seq=k // 25, onset_strength=0.8 if hit else 0.0)


def _unpack(P, data):
    n, m, nb = int(P[2]), int(P[3]), int(P[4])
    f = np.frombuffer(data, "<f4").astype(np.float64)
    assert f.size == n * 4 + m * 6 + nb
    return f[:n * 4].reshape(n, 4), f[n * 4:n * 4 + m * 6].reshape(m, 6), f[n * 4 + m * 6:]


def _drift_twin(P, depth):
    """PointsGpu.SNOW_BG_FS at the centre of every design dot."""
    dc, dr = int(P[0]), int(P[1])
    Y, X = np.mgrid[0:dr, 0:dc].astype(np.float64)
    c = np.clip(X, 0, depth.size - 1)
    i = np.floor(c).astype(int)
    d = depth[i] + (depth[np.minimum(i + 1, depth.size - 1)] - depth[i]) * (c - i)
    return np.where((d > 0.02) & (Y >= dr - d), 0.22 + 0.5 * np.clip(d / 5.0, 0, 1), 0.0)


def test_the_bytes_carry_the_terminals_flakes_and_drifts():
    st = {}
    flakes = 0
    for k in range(900):
        ctx = _ctx(st, k)
        P = LO.snow_gpu(ctx)
        pts, lines, depth = _unpack(P, LO.snow_gpu_bytes(ctx, False))
        sky = ctx.scratch("snow", LO._snow_state)
        live = np.flatnonzero(sky["y"] >= 0.0)
        assert lines.size == 0 and pts.shape[0] == live.size
        assert np.allclose(pts[:, 0], sky["x"][live], atol=1e-3) and np.allclose(pts[:, 1], sky["y"][live], atol=1e-3)
        assert np.array_equal(pts[:, 3].astype(int), sky["plane"][live])
        assert np.allclose(depth, np.clip(sky["settle"], 0, 6), atol=1e-5)
        flakes = max(flakes, live.size)
        if k % 100 == 99:
            # The drifts: the terminal's rows at whole columns are the shader's at the dots' centres.
            heat = LO._snow_heat(ctx, sky, dict(live=np.zeros(0, int), centre=np.zeros(0)))
            twin = _drift_twin(P, depth)
            assert (np.abs(twin - heat) > 0.01).mean() < 0.001
    assert flakes > 100


def test_the_frame_is_laid_out_as_the_points_path_reads_it():
    src = SRC.read_text(encoding="utf-8")
    assert PT.POINTS_FLOATS == 65 and re.search(r"POINTS_FLOATS = 65\b", src)
    assert "glUniform1fv(loc(bg, \"uB\"), 32, v, 16)" in src and "glUniform1fv(loc(outProg, \"uLut\"), 17, v, 48)" in src
    assert "1 to SNOW_BG_FS" in src
