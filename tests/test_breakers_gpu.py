"""Breakers on a GPU (the Android app): GridRenderer.BREAKERS_FS draws the beach from
``breakers_gpu``'s numbers at the screen's own detail. Here a numpy copy of that shader's maths,
asked at the centre of every design dot, must give the light the Python picture has (``_heat``).

The shader draws foam, sand grains and stars by a hash; here the copy is handed the Python
picture's own foam and sand, and stars are off on both sides. Everything else is the formula."""
from __future__ import annotations

import math
import re
from pathlib import Path

import numpy as np

from spektr_audio.modes import Ctx
from spektr_audio.modes import breakers as B
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN["deep-sea"])
SRC = Path(__file__).resolve().parent.parent / "android/app/src/main/kotlin/dev/spektr/GridRenderer.kt"
TAU = 2.0 * math.pi


def _ctx(st, k, w=113 * 2, h=34 * 2):
    chroma = np.full(12, 0.1, np.float32)
    chroma[(k // 30) % 12] = 1.0
    b = np.full(16, 0.5)
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=k / 60.0, dt=1 / 60, energy=0.3, silent=False, palette=PAL, state=st, chroma=chroma,
               beat_in_bar=(k // 20) % 4, bar_confidence=0.9, tempo_bpm=180.0)


def _shader_heat(P, foam, sand):
    """GridRenderer.BREAKERS_FS main(), line for line, on arrays, at the centre of every dot."""
    dc, dr, yh, ys, t, lift = (float(v) for v in P[:6])
    asp, mx, mr, unit = float(P[8]), float(P[9]), float(P[10]), float(P[11])
    Y, X = np.mgrid[0:int(dr), 0:int(dc)].astype(np.float64)
    row, col = np.floor(Y + 0.5), np.floor(X + 0.5)
    u = X / dc
    heat = np.zeros_like(X)

    sky = row < yh
    d = np.sqrt(((X - mx) / asp) ** 2 + (Y - yh) ** 2)
    still = np.clip(mr + 0.5 - d, 0.0, 1.0) * 0.95
    halo = np.where(d > mr, np.exp(-np.maximum(d - mr, 0.0) / (mr * 1.5)), 0.0)
    heat = np.where(sky, np.maximum(halo * P[6], still), heat)

    water = (row >= yh) & (row < ys)
    depth = (Y - yh) / max(1.0, ys - yh)
    wide = dc * (0.02 + 0.2 * depth)
    path = np.exp(-(((X - mx) / wide) ** 2)) * (0.9 - 0.45 * depth)
    a = X / dc * 300.0 / (0.25 + 1.6 * depth) + Y * 1.9
    ph = t * 0.7
    streak = np.sin(a) * 0.5 * math.cos(ph) + np.cos(a) * 0.5 * math.sin(ph) + 0.5
    w_heat = path * streak * P[7]
    w_heat = np.where(row == yh, np.maximum(w_heat, 0.1), w_heat)
    heat = np.where(water, w_heat, heat)
    heat = np.where(row >= ys, sand, heat)

    for k in range(int(P[12])):
        dist, phase, amp = (float(v) for v in P[16 + 4 * k:19 + 4 * k])
        if dist < 1.0:
            e = min(1.0, dist)
            base = yh + (ys - yh) * e ** 1.7
            tall = min(dr, dc / (asp * 1.5)) * (0.004 + 0.085 * e * e) * amp * lift
            shape = 0.72 + 0.2 * np.sin(u * TAU * 1.5 + phase + t * 0.35) + 0.08 * np.sin(u * TAU * 5.0 - phase * 2.0)
            top = base - tall * shape
            rel = Y - top
            span = np.maximum(base - top, 1.0)
            body = (rel >= 0.0) & (rel < span) & (row >= yh) & (row < ys + 1.0)
            edge = max(1.0, tall * 0.16)
            value = np.where(rel < edge, 0.4 + 0.55 * e, np.clip(1.0 - rel / span, 0.0, 1.0) ** 1.6 * (0.1 + 0.3 * e))
            breaking = (e - 0.76) / 0.24
            if breaking > 0.0:
                value = np.where((rel < span * (0.35 + 0.65 * breaking)) & (foam < 0.75 * breaking), 0.85, value)
            heat = np.where(body, value, heat)
        else:
            w = min(1.0, (dist - 1.0) / 0.25)
            run = math.sin(math.pi * min(1.0, w * 1.15)) ** 0.8 if w < 1.0 / 1.15 else 0.0
            front = ys + (dr - ys) * 0.8 * run * amp + unit * 2.0 * np.sin(u * TAU * 3.0 + phase)
            rel = Y - front
            fade = 1.0 - w
            sheet = np.where((rel < 0.0) & (foam < 0.25 + 0.6 * fade), 0.12 + 0.3 * fade, 0.0)
            line = np.where(np.abs(rel) < 1.0 + unit, 0.35 + 0.55 * fade, 0.0)
            heat = np.where(row >= ys, np.maximum(heat, np.maximum(sheet, line)), heat)

    thin = max(1.0, math.floor(unit / 2.0))
    for k in range(int(P[13])):
        cx, cy, across, up, v = (float(x) for x in P[48 + 5 * k:53 + 5 * k])
        arm = (row >= max(yh, cy)) & (row < min(ys, cy + thin)) & (col >= max(0.0, cx - across)) & (col < min(dc, cx + across + 1.0))
        stem = (row >= max(yh, cy - up)) & (row < min(ys, cy + up + 1.0)) & (col >= max(0.0, cx)) & (col < min(dc, cx + thin))
        heat = np.where(arm | stem, np.maximum(heat, v), heat)
    return heat


def _frames(n=900):
    a, b = {}, {}
    for k in range(n):
        P = B.breakers_gpu(_ctx(a, k))
        cb = _ctx(b, k)
        st = B._state(cb, cb.dot_rows, cb.dot_cols)
        st["scene"]["star_at"] = np.zeros(0, dtype=np.intp)
        st["scene"]["star_phase"] = np.zeros(0, dtype=np.float32)
        lift, rollers, glints = B._advance(cb, st)
        if k % 60 == 59:
            sc = st["scene"]
            sand = np.zeros((cb.dot_rows, cb.dot_cols))
            sand[sc["ys"]:] = sc["sand"]
            yield P, B._heat(cb, st, lift, rollers, glints), sc["foam"], sand


def test_the_shaders_maths_give_the_terminals_light():
    rollers = glints = washes = 0
    for P, heat, foam, sand in _frames():
        twin = _shader_heat(P.astype(np.float64), foam, sand)
        rollers = max(rollers, int(P[12]))
        glints = max(glints, int(P[13]))
        washes += any(P[16 + 4 * k] >= 1.0 for k in range(int(P[12])))
        diff = np.abs(twin - heat)
        assert (diff > 0.02).mean() < 0.005, f"{(diff > 0.02).mean():.3%} of dots differ"
    assert rollers >= 3 and glints >= 1 and washes >= 1     # the test saw the whole beach at work


def test_the_numbers_are_laid_out_as_the_shader_reads_them():
    st = {}
    P = None
    for k in range(200):
        P = B.breakers_gpu(_ctx(st, k))
    assert P.dtype == np.float32 and P.size == B.GPU_FLOATS == 135
    assert (int(P[0]), int(P[1])) == (113 * 2 * 2, 34 * 2 * 4)
    assert P[2] == int(P[1] * B.HORIZON) and P[3] == int(P[1] * B.SHORE)
    rolled = [P[16 + 4 * k] for k in range(int(P[12]))]
    assert rolled == sorted(rolled)                    # far to near, as the shader paints them


def test_the_kotlin_side_agrees_on_the_size_and_slots():
    src = SRC.read_text(encoding="utf-8")
    assert re.search(r"BREAKERS_FLOATS = 135\b", src)
    assert "uniform float uP[135];" in src
    assert "uP[118 + q]" in src and "uP[48 + 5 * k]" in src and "2 to (BREAKERS_FS" in src


def test_a_tall_screen_too(monkeypatch):
    """A phone held upright: sizes go by scene_height, not the height, on both sides."""
    import functools
    import sys

    here = sys.modules[__name__]
    monkeypatch.setattr(here, "_ctx", functools.partial(here._ctx, w=60, h=100))
    test_the_shaders_maths_give_the_terminals_light()
