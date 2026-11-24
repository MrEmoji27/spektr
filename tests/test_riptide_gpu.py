"""Riptide on a GPU (the Android app): GridRenderer.RIPTIDE_FS draws both currents' lines and the
shockwaves' bends per pixel from ``riptide_gpu``'s numbers. Here a numpy copy of that shader, asked
at every design dot, must light the dots the Python picture lights."""
from __future__ import annotations

import numpy as np

from spektr_audio.modes import Ctx
from spektr_audio.modes import wild as WI
from spektr_audio.palette import BUILTIN, Palette
from spektr_audio.render import pack_braille

PAL = Palette(BUILTIN["ember"])


def _ctx(st, k, w=113, h=34):
    b = np.random.default_rng(k // 6).random(16)
    hit = k % 15 == 0
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=k / 60.0, dt=1 / 60, energy=0.5, silent=False, palette=PAL, state=st,
               onsets=1 if hit else 0, onset_seq=k // 15, onset_strength=0.9 if hit else 0.0,
               tempo_bpm=120.0, beat_phase=(k / 30.0) % 1.0, bar_confidence=0.9,
               beat_in_bar=(k // 30) % 4, bar_phase=(k / 120.0) % 1.0,
               drums={"snare": 0.9} if k % 45 == 0 else {"kick": 0.9})


def _shader_lit(P):
    P = np.asarray(P, dtype=np.float64)
    dc, dr = int(P[0]), int(P[1])
    a, b, wave, pa, pb, width, cross, six = P[2:10]
    Y, X = np.mgrid[0:dr, 0:dc].astype(np.float64)
    half = dr / 2.0
    y, x = (Y - half + 0.5) / half, (X - dc / 2 + 0.5) / half
    ca, sa = np.cos(0.55), np.sin(0.55)
    ua, ub, va, vb = x * ca + y * sa, x * ca - y * sa, -x * sa + y * ca, x * sa + y * ca
    bend = np.zeros_like(x)
    for k in range(int(P[14])):
        ox, front, fade = P[16 + 4 * k:19 + 4 * k]
        bend += fade * np.maximum(0, 1 - np.abs(np.hypot(x - ox, y) - front) / 0.2)
    ta = (ua + wave * np.sin(va * 3.1 + pa) + bend) * 3.5 - a
    tb = (ub + wave * np.sin(vb * 2.7 + pb) - bend) * 3.5 + b
    on_a = np.abs(ta - np.floor(ta + 0.5)) < width
    on_b = np.abs(tb - np.floor(tb + 0.5)) < width
    if cross > 0.3:
        on_a &= np.mod(va * 5 + six * 0.37, 1) > 0.3
        on_b &= np.mod(vb * 5 + six * 0.61, 1) > 0.3
    return on_a | on_b


def test_the_shaders_maths_give_the_terminals_currents():
    a, b = {}, {}
    shocks = 0
    for k in range(300):
        P = WI.riptide_gpu(_ctx(a, k))
        codes, _ = WI.riptide(_ctx(b, k))
        shocks = max(shocks, int(P[14]))
        if k % 20 == 19:
            assert (pack_braille(_shader_lit(P)) != codes).mean() < 0.01
    assert shocks >= 1
