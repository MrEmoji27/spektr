"""Constellations on a GPU (the Android app): GridRenderer.CHART_FS draws the chart from
``constellations_gpu``'s numbers and ``constellations_gpu_bytes``'s stars (which star owns each
design dot once, their light every frame). Here a numpy copy of that shader, fed the very bytes the
app gets and asked at the centre of every design dot, must give the light the Python picture has
(``_chart_heat``)."""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np

from spektr_audio.modes import Ctx
from spektr_audio.modes import cosmos as CO
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN["ember"])
SRC = Path(__file__).resolve().parent.parent / "android/app/src/main/kotlin/dev/spektr/GridRenderer.kt"


def _ctx(st, k, w=113 * 2, h=34 * 2):
    b = np.full(16, 0.5)
    hit = k % 20 == 0
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=k / 60.0, dt=1 / 60, energy=0.5, silent=False, palette=PAL, state=st,
               onsets=1 if hit else 0, onset_seq=k // 20, onset_strength=0.8 if hit else 0.0)


def _grow(a):
    b = a.copy()
    b[1:] |= a[:-1]
    b[:-1] |= a[1:]
    b[:, 1:] |= a[:, :-1]
    b[:, :-1] |= a[:, 1:]
    return b


def _shader_heat(P, shine, ids):
    """GridRenderer.CHART_FS main(), line for line, on arrays."""
    P = np.asarray(P, dtype=np.float64)
    dc, dr, lines = int(P[0]), int(P[1]), int(P[3])
    Y, X = np.mgrid[0:dr, 0:dc].astype(np.float64)
    field = np.where(ids > 0, shine[np.maximum(ids - 1, 0)], 0.0)
    for k in range(lines):
        x0, y0, x1, y1, w = P[16 + 8 * k:21 + 8 * k]
        d = np.array([x1 - x0, y1 - y0])
        length = float(np.hypot(*d))
        if length > 0:
            ux, uy = d / length
            mx = max(abs(ux), abs(uy))
            along = (X - x0) * ux + (Y - y0) * uy
            across = (Y - y0) * ux - (X - x0) * uy
            on = (along * mx >= -0.5) & ((along - length) * mx <= 0.5) & (np.abs(across) < 0.5 * mx)
            field = np.where(on, np.maximum(field, w), field)
        ends = ((Y == y0) & (X == x0)) | ((Y == y1) & (X == x1))
        field = np.where(ends, np.maximum(field, min(1.0, w + 0.2)), field)
    return field


def test_the_shaders_maths_give_the_terminals_light():
    st = {}
    ids = None
    stray = lit = lines = 0
    for k in range(900):
        ctx = _ctx(st, k)
        P = CO.constellations_gpu(ctx)
        data = CO.constellations_gpu_bytes(ctx, ids is None)
        n, dr, dc = int(P[2]), int(P[1]), int(P[0])
        shine = np.frombuffer(data[:n], np.uint8) / 255.0
        if ids is None:
            ids = np.frombuffer(data[n:n + dr * dc * 2], "<u2").reshape(dr, dc).astype(np.int64)
        if k % 30 == 29:
            sky = ctx.scratch("constellations", lambda: None)
            heat = CO._chart_heat(ctx, sky, sky["gpu_now"])
            twin = _shader_heat(P, shine, ids)
            a, b = twin > 0.04, heat > 0.04
            stray += int((a & ~_grow(b)).sum() + (b & ~_grow(a)).sum())
            lit += int(b.sum())
            lines += int(P[3])
            both = a & b
            assert (np.abs(twin - heat)[both] > 0.05).mean() < 0.02
    assert stray < 0.01 * lit, f"{stray} of {lit}"
    assert lines >= 30


def test_the_kotlin_side_agrees_on_the_size_and_slots():
    src = SRC.read_text(encoding="utf-8")
    assert re.search(r"CHART_FLOATS = 321\b", src) and "uniform vec4 uQ[81];" in src
    assert "P(304 + q)" in src and "uQ[4 + 2 * k]" in src and CO.CHART_GPU_FLOATS == 321
