"""Lighthouse on a GPU (the Android app): GridRenderer.LIGHTHOUSE_FS draws the headland from
``lighthouse_gpu``'s numbers at the screen's own detail. Here a numpy copy of that shader's maths,
asked at the centre of every design dot, must give the light the Python picture has (``_heat``).
Stars are off on both sides (the shader places them by a hash)."""
from __future__ import annotations

import math
import re
from pathlib import Path

import numpy as np

from spektr_audio.modes import Ctx
from spektr_audio.modes import lighthouse as LH
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN["ember"])
SRC = Path(__file__).resolve().parent.parent / "android/app/src/main/kotlin/dev/spektr/GridRenderer.kt"


def _ctx(st, k, w=113 * 2, h=34 * 2):
    chroma = np.full(12, 0.1, np.float32)
    chroma[(k // 30) % 12] = 1.0
    b = np.full(16, 0.5)
    bar = (k / 60.0 / 2.0) % 1.0
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=k / 60.0, dt=1 / 60, energy=0.3, silent=False, palette=PAL, state=st, chroma=chroma,
               beat_in_bar=int(bar * 4), bar_phase=bar, bar_confidence=0.9, tempo_bpm=120.0)


def _shader_heat(P):
    """GridRenderer.LIGHTHOUSE_FS main(), line for line, on arrays."""
    P = [float(v) for v in P]
    dc, dr, yh, unit, t, asp = P[0:6]
    Y, X = np.mgrid[0:int(dr), 0:int(dc)].astype(np.float64)
    row, col = np.floor(Y + 0.5), np.floor(X + 0.5)

    uu = np.clip((X / dc - 0.66) / (1.0 - 0.66), 0.0, 1.0)
    rise = uu * uu * (3.0 - 2.0 * uu)
    crag = np.where(uu > 0.02, 0.012 * np.sin(uu * 31.0) + 0.008 * np.sin(uu * 77.0 + 1.0), 0.0)
    sh = min(dr, dc / (asp * 1.5))
    top = yh - sh * (0.2 * np.clip(rise * 1.6, 0.0, 1.0) + crag)
    foot = yh + dr * (0.03 + 0.3 * uu + 0.012 * np.sin(uu * 53.0))
    on = X / dc >= 0.66
    land = on & (Y >= top) & (Y < foot)
    still = np.zeros_like(X)
    still = np.where(on & (np.abs(Y - top) < 1.0), 0.4, still)
    still = np.where(on & (np.abs(Y - foot) < 1.0), 0.22, still)

    cx, base, tall, ty, room, cap_y, cap_h, ly = P[16:24]
    climb = np.clip((base - Y) / tall, 0.0, 1.0)
    half = (0.105 - 0.045 * climb) * tall * asp
    off = np.abs(X - cx)
    tower = (Y >= ty) & (Y < base) & (off <= half)
    band_v = np.where(np.mod(np.floor((base - Y) * 3.0 / max(1.0, tall)), 2.0) == 0.0, 0.6, 0.0)
    still = np.where(tower, np.where(off >= half - 1.0, 0.6, band_v), still)
    gallery = (Y >= ty - unit) & (Y < ty) & (off <= 0.1 * tall * asp)
    lamp_room = (Y >= ty - unit - room) & (Y < ty - unit) & (off <= 0.045 * tall * asp)
    cap = (Y < cap_y) & (Y >= cap_y - cap_h) & (off <= 0.06 * tall * asp * (1.0 - (cap_y - Y) / cap_h))
    still = np.where(gallery | cap, 0.55, still)
    still = np.where(lamp_room, np.where(off >= 0.045 * tall * asp - 1.0, 0.45, 0.0), still)
    land = land | tower | gallery | lamp_room | cap

    glow = np.where((row < yh) & ~land, np.exp(-np.maximum(yh - Y, 0.0) / (sh * 0.08)), 0.0)
    heat = np.maximum(glow * P[6], still)

    sea = row >= yh
    depth = (Y - yh) / max(1.0, dr - yh)
    band = np.floor(np.sqrt(np.maximum(depth, 0.0)) * 40.0).astype(np.int64).clip(0, 63)
    lanes = np.asarray(P[72:200])
    a = (X / dc * 380.0) * (0.5 / (0.3 + 1.7 * depth)) + lanes[band]
    b = a * 0.19 + lanes[64 + band]
    gain = np.where((band % 2 == 0) & ~land, 0.35 + 0.5 * depth, 0.0)
    ph, slow = P[8], 0.35 * t
    crest = np.sin(a) * math.cos(ph) - np.cos(a) * math.sin(ph) + 0.6 * np.sin(b) * math.cos(slow) + 0.6 * np.cos(b) * math.sin(slow) - P[9]
    heat = np.where(sea, np.maximum(heat, np.maximum(crest, 0.0) * gain * 3.0), heat)
    heat = np.where(row == yh, np.maximum(heat, P[7]), heat)

    swell = P[10]
    for k in range(int(P[28])):
        x, light, n, phase = P[32 + 4 * k:36 + 4 * k]
        lamp = (row >= yh - 2 * unit) & (row < yh) & (col >= max(0.0, x - unit)) & (col < x + unit + 1)
        heat = np.where(lamp, light, heat)
        mast = (row >= max(0.0, yh - 4 * unit)) & (row < yh - 2 * unit) & (col >= x) & (col < x + max(1.0, math.floor(unit / 2)))
        heat = np.where(mast, 0.5 * light, heat)
        kk = row - (yh + 1)
        sway = np.sin(kk * 0.9 / unit + t * 2.1 + phase) * (0.5 + kk * 0.05) * (1.0 + 1.5 * swell)
        c0 = np.clip(x + np.trunc(sway), 0.0, dc - unit - 1)
        glint = light * (1.0 - kk / n) * (0.5 + 0.5 * np.sin(kk * 1.7 / unit - t * 3.0 + phase))
        on_line = (row >= yh + 1) & (row < min(dr, yh + 1 + n)) & (col >= c0 - unit) & (col < c0 + unit)
        heat = np.where(on_line, np.maximum(heat, glint), heat)

    turn = P[11]
    in_band = (row >= P[14]) & (row < P[15]) & ~land
    side, facing = math.sin(turn), math.cos(turn)
    for way in (1.0, -1.0):
        length = P[13] * abs(side)
        if length < 2.0:
            continue
        along = (X - cx) * (way if side >= 0 else -way)
        wide = 1.0 + 0.7 * way * facing
        hw = unit + along * 0.07 * wide
        power = np.where(along > 0.0, np.clip(1.0 - along / length, 0.0, 1.0) * (0.3 + 0.22 * wide), 0.0)
        dy = np.abs(Y - ly) * asp
        heat = np.where(in_band, np.maximum(heat, np.clip((hw - dy) / (0.4 * hw + 0.5), 0.0, 1.0) * power), heat)

    rl = P[27]
    near_lamp = (np.abs(Y - ly) <= rl) & (np.abs(X - cx) <= rl)
    flare = abs(math.cos(turn)) ** 8
    d = np.sqrt((X - cx) ** 2 + ((Y - ly) * asp) ** 2)
    radius = rl * (0.3 + 0.7 * flare)
    heat = np.where(near_lamp, np.maximum(heat, np.clip(1.0 - d / radius, 0.0, 1.0) * (0.7 + 0.9 * flare)), heat)

    crash = P[12]
    sx, sy, rs = P[24], P[25], P[26]
    if crash > 0.02:
        box = (row >= sy - rs) & (row < sy + math.floor(rs / 3.0)) & (col >= sx - rs) & (col < sx + rs)
        d = np.sqrt((X - sx) ** 2 + ((Y - sy) * asp) ** 2)
        opened = rs * (1.0 - 0.75 * crash)
        heat = np.where(box, np.maximum(heat, np.clip(1.0 - d / opened, 0.0, 1.0) * 0.75 * crash), heat)
    return heat


def _frames(n=600):
    a, b = {}, {}
    for k in range(n):
        P = LH.lighthouse_gpu(_ctx(a, k))
        cb = _ctx(b, k)
        st = LH._state(cb, cb.dot_rows, cb.dot_cols)
        st["scene"]["star_at"] = np.zeros(0, dtype=np.intp)
        st["scene"]["star_phase"] = np.zeros(0, dtype=np.float32)
        now = LH._advance(cb, st)
        if k % 50 == 49:
            yield P, LH._heat(cb, st, now)


def test_the_shaders_maths_give_the_terminals_light():
    ships = sprays = 0
    for P, heat in _frames():
        twin = _shader_heat(P)
        ships = max(ships, int(P[28]))
        sprays += P[12] > 0.02
        diff = np.abs(twin - heat)
        assert (diff > 0.02).mean() < 0.005, f"{(diff > 0.02).mean():.3%} of dots differ"
    assert ships >= 2 and sprays >= 1


def test_the_numbers_are_laid_out_as_the_shader_reads_them():
    st = {}
    P = None
    for k in range(120):
        P = LH.lighthouse_gpu(_ctx(st, k))
    assert P.dtype == np.float32 and P.size == LH.GPU_FLOATS == 217
    assert (int(P[0]), int(P[1])) == (113 * 2 * 2, 34 * 2 * 4)
    assert P[2] == int(P[1] * LH.HORIZON)


def test_the_kotlin_side_agrees_on_the_size_and_slots():
    src = SRC.read_text(encoding="utf-8")
    assert re.search(r"LIGHTHOUSE_FLOATS = 217\b", src)
    assert "uniform vec4 uQ[55];" in src and "3 to (LIGHTHOUSE_FS" in src
    assert "P(200 + q)" in src and "P(72 + band)" in src and "P(136 + band)" in src


def test_a_tall_screen_too(monkeypatch):
    """A phone held upright: sizes go by scene_height, not the height, on both sides."""
    import functools
    import sys

    here = sys.modules[__name__]
    monkeypatch.setattr(here, "_ctx", functools.partial(here._ctx, w=60, h=100))
    test_the_shaders_maths_give_the_terminals_light()
