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


def _shader_heat(P, shine, ids, sub=1):
    """GridRenderer.CHART_FS main(), line for line, on arrays: asked at the centre of every design
    dot, or of every one of ``sub`` x ``sub`` pieces of it (what a finer screen asks)."""
    P = np.asarray(P, dtype=np.float64)
    dc, dr, lines = int(P[0]), int(P[1]), int(P[3])
    thin = max(1.0, P[4])
    rs = 0.5 / np.sqrt(thin)
    Y, X = np.mgrid[0:dr * sub, 0:dc * sub].astype(np.float64)
    Y, X = (Y + 0.5) / sub - 0.5, (X + 0.5) / sub - 0.5
    row, col = np.floor(Y + 0.5).astype(int), np.floor(X + 0.5).astype(int)
    idd = ids[np.clip(row, 0, dr - 1), np.clip(col, 0, dc - 1)]
    star = (idd > 0) & (np.hypot(X - col, Y - row) <= rs)
    field = np.where(star, shine[np.maximum(idd - 1, 0)], 0.0)
    for k in range(lines):
        x0, y0, x1, y1, w = P[16 + 8 * k:21 + 8 * k]
        d = np.array([x1 - x0, y1 - y0])
        length = float(np.hypot(*d))
        if length > 0:
            ux, uy = d / length
            mx = max(abs(ux), abs(uy))
            along = (X - x0) * ux + (Y - y0) * uy
            across = (Y - y0) * ux - (X - x0) * uy
            on = (along * mx >= -0.5) & ((along - length) * mx <= 0.5) & (np.abs(across) < 0.5 * mx / thin)
            field = np.where(on, np.maximum(field, w), field)
        ends = (np.hypot(X - x0, Y - y0) <= rs) | (np.hypot(X - x1, Y - y1) <= rs)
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


def test_thin_draws_the_same_chart_finer():
    """The tablet's GPU_THIN 3: the same stars and lines, the lines a third as thick. Asked at
    3 x 3 points a design dot, every lit point lies on what thin 1 lights, and every line and star
    thin 1 draws still shows."""
    st1, st3 = {}, {}
    ids = None
    for k in range(600):
        P1 = CO.constellations_gpu(_ctx(st1, k))
        P3 = CO.constellations_gpu(_ctx(st3, k), thin=3)
        data = CO.constellations_gpu_bytes(_ctx(st1, k), ids is None)
        n, dr, dc = int(P1[2]), int(P1[1]), int(P1[0])
        if ids is None:
            ids = np.frombuffer(data[n:n + dr * dc * 2], "<u2").reshape(dr, dc).astype(np.int64)
        if k % 100 != 99:
            continue
        assert P3[4] == 3.0 and P1[4] == 1.0
        assert np.array_equal(P1[np.r_[0:4, 16:len(P1)]], P3[np.r_[0:4, 16:len(P3)]]), "same chart"
        shine = np.frombuffer(data[:n], np.uint8) / 255.0
        fat = _shader_heat(P1, shine, ids, sub=3) > 0.04
        fine = _shader_heat(P3, shine, ids, sub=3) > 0.04
        assert not (fine & ~fat).any(), "thin lights nothing thin 1 does not"
        assert fine.sum() < 0.75 * fat.sum(), "and lights clearly less"
        pooled = fine.reshape(dr, 3, dc, 3).any(axis=(1, 3))
        sky = _ctx(st1, k).scratch("constellations", lambda: None)
        drawn = CO._chart_heat(_ctx(st1, k), sky, sky["gpu_now"]) > 0.04     # the terminal's dots
        assert (drawn & _grow(pooled)).sum() >= 0.95 * drawn.sum(), "every line and star still shows"
