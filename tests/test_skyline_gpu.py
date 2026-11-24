"""Skyline on a GPU (the Android app): GridRenderer.SKYLINE_FS draws the city one texel a dot from
``skyline_gpu``'s numbers and ``skyline_gpu_bytes``'s textures (the town once, the windows' light
every frame). Here a numpy copy of that shader, fed the very bytes the app gets, must give the light
the Python picture has (``_heat``). Stars are off on both sides (the shader places them by a hash)."""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np

from spektr_audio.modes import Ctx
from spektr_audio.modes import skyline as SK
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN["ember"])
SRC = Path(__file__).resolve().parent.parent / "android/app/src/main/kotlin/dev/spektr/GridRenderer.kt"


def _ctx(st, k, w=113 * 2, h=34 * 2):
    chroma = np.full(12, 0.1, np.float32)
    chroma[(k // 20) % 12] = 1.0
    b = np.full(16, 0.6)
    bar = (k / 60.0 / 2.0) % 1.0
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=k / 60.0, dt=1 / 60, energy=0.4, silent=False, palette=PAL, state=st, chroma=chroma,
               beat_in_bar=int(bar * 4), bar_phase=bar, bar_confidence=0.9, tempo_bpm=120.0)


def _unpack(P, data, town):
    """The bytes as GridRenderer.uploadSkyline cuts them: lights, then RGBA town, then 16-bit ids."""
    dc, dr, k = int(P[0]), int(P[1]), int(P[11])
    shine = np.frombuffer(data[:k], np.uint8).astype(np.float64) / 255.0
    if town is None:
        rgba = np.frombuffer(data[k:k + dr * dc * 4], np.uint8).reshape(dr, dc, 4).astype(np.float64) / 255.0
        ids = np.frombuffer(data[k + dr * dc * 4:k + dr * dc * 6], "<u2").reshape(dr, dc).astype(np.int64)
        town = (rgba, ids)
    return shine, town


def _shader(P, shine, town):
    """GridRenderer.SKYLINE_FS main(), line for line, on arrays (stars left out). Gives (heat, lit
    for the window dots)."""
    P = [float(v) for v in P]
    dc, dr, unit = P[0], P[1], P[3]
    rgba, ids = town
    Y, X = np.mgrid[0:int(dr), 0:int(dc)].astype(np.float64)
    heat = np.maximum(rgba[..., 1] * P[5], rgba[..., 0])
    win = ids > 0
    lights = np.where(win, shine[np.maximum(ids - 1, 0)], 0.0)
    heat = np.where(win, lights, heat)
    heat = np.maximum(heat, rgba[..., 2] * P[6])
    px, py = P[7], P[8]
    if 0.0 <= px < dc - unit:
        heat = np.where((Y >= py) & (Y < py + unit) & (X >= px) & (X < px + 2 * unit), P[9], heat)
    tail = P[10]
    for k in range(SK.CARS):
        x, r0, right = P[16 + 4 * k], P[17 + 4 * k], P[18 + 4 * k] > 0.5
        on = (Y >= r0) & (Y < r0 + unit)
        a = x - tail if right else x + 1.0
        span = on & (X >= max(0.0, a)) & (X < min(dc, a + tail))
        i = X - a
        f = 0.12 + 0.48 * (i if right else tail - 1.0 - i) / max(1.0, tail - 1.0)
        heat = np.where(span, np.maximum(heat, f), heat)
        if 0.0 <= x < dc:
            heat = np.where(on & (X >= max(0.0, x - unit)) & (X < x + unit), 1.0, heat)
    return heat, win, lights > P[12]


def _frames(n=900):
    a, b = {}, {}
    town = None
    for k in range(n):
        ca = _ctx(a, k)
        P = SK.skyline_gpu(ca)
        data = SK.skyline_gpu_bytes(ca, town is None)
        shine, town = _unpack(P, data, town)
        cb = _ctx(b, k)
        st = SK._state(cb, cb.dot_rows, cb.dot_cols)
        st["scene"]["star_at"] = np.zeros(0, dtype=np.intp)
        st["scene"]["star_phase"] = np.zeros(0, dtype=np.float32)
        now = SK._advance(cb, st)
        if k % 60 == 59:
            yield P, shine, town, SK._heat(cb, st, now), now["shine"]


def test_the_shaders_maths_give_the_terminals_light():
    planes = lit_windows = 0
    for P, shine, town, heat, truth in _frames():
        twin, win, lit = _shader(P, shine, town)
        planes += 0 <= P[7] < P[0] - P[3]
        lit_windows = max(lit_windows, int(lit.sum()))
        diff = np.abs(twin - heat)
        assert (diff > 0.02).mean() < 0.0005,f"{(diff > 0.02).mean():.3%} of dots differ"
        # A window is lit as a whole square on both sides.
        sc_lit = (truth > SK.WINDOW_OUT)[town[1][win] - 1]
        assert (lit[win] != sc_lit).mean() < 0.01
    assert planes >= 1 and lit_windows > 0


def test_the_town_goes_once_and_the_lights_every_frame():
    st = {}
    ctx = _ctx(st, 0)
    P = SK.skyline_gpu(ctx)
    k, dr, dc = int(P[11]), ctx.dot_rows, ctx.dot_cols
    assert len(SK.skyline_gpu_bytes(ctx, True)) == k + dr * dc * 6
    assert len(SK.skyline_gpu_bytes(ctx, False)) == k
    assert 0 < k < 65535


def test_the_numbers_are_laid_out_as_the_shader_reads_them():
    st = {}
    P = None
    for k in range(120):
        P = SK.skyline_gpu(_ctx(st, k))
    assert P.dtype == np.float32 and P.size == SK.GPU_FLOATS == 81
    assert (int(P[0]), int(P[1])) == (113 * 2 * 2, 34 * 2 * 4)
    assert SK.GPU_HEAD + 4 * SK.CARS == 64


def test_the_kotlin_side_agrees_on_the_size_and_slots():
    src = SRC.read_text(encoding="utf-8")
    assert re.search(r"SKYLINE_FLOATS = 81\b", src) and "uniform float uP[81];" in src
    assert "for (int k = 0; k < 12; k++)" in src and "uP[64 + q]" in src
    assert "SKYLINE_ID to (SKYLINE_FS to SKYLINE_FLOATS)" in src


def test_a_tall_screen_too(monkeypatch):
    """A phone held upright: sizes go by scene_height, not the height, on both sides."""
    import functools
    import sys

    here = sys.modules[__name__]
    monkeypatch.setattr(here, "_ctx", functools.partial(here._ctx, w=60, h=100))
    test_the_shaders_maths_give_the_terminals_light()
