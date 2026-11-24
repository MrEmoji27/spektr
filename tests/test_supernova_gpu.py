"""Supernova on a GPU (the Android app): GridRenderer.NOVA_FS draws the night from
``supernova_gpu``'s numbers at the screen's own detail. Here a numpy copy of that shader, asked at
the centre of every design dot with the Python picture's own band and shell gaps (the shader makes
them from a hash), must give the light the Python picture has (``_nova_heat``). Stars are dark on
both sides."""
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
    hit = k % 120 == 0
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=k / 60.0, dt=1 / 60, energy=0.4, silent=False, palette=PAL, state=st,
               onsets=1 if hit else 0, onset_seq=k // 120, onset_strength=0.95 if hit else 0.0)


def _shader_heat(P, band, gate, stars):
    """GridRenderer.NOVA_FS main(), line for line, on arrays (``band``, ``gate`` for the hash;
    ``stars`` where the stars sit, dark)."""
    P = np.asarray(P, dtype=np.float64)
    dc, dr = P[0], P[1]
    Y, X = np.mgrid[0:int(dr), 0:int(dc)].astype(np.float64)
    field = np.where(band > 0.04, band, 0.0)
    field[stars] = 0.0
    if P[7] > 0.5:
        age, s = P[8], P[9]
        dx, dy = X - P[10], Y - P[11]
        dist = np.sqrt(dx * dx + dy * dy)
        if age < 0.3:
            f = 1.0 - age / 0.3
            field = np.where(dist <= 1.5 + 11.0 * (age / 0.3), np.maximum(field, min(1.0, 0.85 + 0.15 * s)), field)
            span = dc * 0.09 * f
            spike = ((np.abs(dx) < span) & (np.abs(dy) < 0.9)) | ((np.abs(dy) < span) & (np.abs(dx) < 0.9))
            field = np.where(spike, np.maximum(field, 0.7 * f * (0.6 + 0.4 * s)), field)
            field = np.minimum(field + 0.1 * f, 1.0)
        if age < 5.5:
            frac = age / 5.5
            radius = 0.085 * min(dr, dc) * age
            width = max(1.1, 2.6 * (1.0 - frac))
            ring = (np.abs(dist - radius) <= width) & gate
            field = np.where(ring, np.maximum(field, s * (1.0 - frac) ** 1.4 * 0.95), field)
        glow = 0.9 * np.exp(-age / 6.0) * s
        if glow > 0.04:
            field = np.where(dist <= 2.2, np.maximum(field, glow), field)
    return field


def test_the_shaders_maths_give_the_terminals_light():
    st = {}
    events = 0
    for k in range(1500):
        ctx = _ctx(st, k)
        P = CO.supernova_gpu(ctx)
        if k % 11 == 10:
            sky = ctx.scratch("supernova", lambda: None)
            now = sky["gpu_now"]
            heat = CO._nova_heat(ctx, sky, dict(now, lift=0.0))
            stars = np.zeros(heat.shape, bool)
            stars[sky["sy"], sky["sx"]] = True
            gate = now["ev"]["gate"] if now["ev"] is not None else np.zeros(heat.shape, bool)
            twin = _shader_heat(P, sky["band"], gate, stars)
            events += P[7] > 0.5
            assert (np.abs(twin - heat) > 0.02).mean() < 0.0005
    assert events >= 10


def test_the_kotlin_side_agrees_on_the_size_and_slots():
    src = SRC.read_text(encoding="utf-8")
    assert re.search(r"NOVA_FLOATS = 33\b", src) and "uniform float uP[33];" in src
    assert "uP[16 + q]" in src and CO.NOVA_GPU_FLOATS == 33
