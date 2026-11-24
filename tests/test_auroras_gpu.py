"""Auroras on a GPU (the Android app): GridRenderer.AURORA_FS works the ribbon out per pixel from
``auroras_gpu``'s numbers. Here a numpy copy of that shader, asked at every design dot with the
Python picture's own grain and its sway snapped to whole columns as the terminal snaps it, must
light the dots the Python picture lights."""
from __future__ import annotations

import numpy as np

from spektr_audio.modes import Ctx
from spektr_audio.modes import scenes as SC
from spektr_audio.palette import BUILTIN, Palette
from spektr_audio.render import pack_braille

PAL = Palette(BUILTIN["ember"])


def _ctx(st, k, w=113, h=34):
    b = np.random.default_rng(k // 6).random(16)
    hit = k % 20 == 0
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=k / 60.0, dt=1 / 60, energy=0.5, silent=False, palette=PAL, state=st,
               onsets=1 if hit else 0, onset_seq=k // 20, onset_strength=0.8 if hit else 0.0,
               tempo_bpm=120.0, beat_phase=(k / 30.0) % 1.0, bar_confidence=0.9,
               beat_in_bar=(k // 30) % 4, bar_phase=(k / 120.0) % 1.0)


def _shader_lit(P, grain, snap=False):
    P = np.asarray(P, dtype=np.float64)
    dc, dr, t, n = int(P[0]), int(P[1]), P[2], int(P[3])
    lows, treble, pulse, intensity, kick, ripple, hat, flare = P[4:12]
    Y, X = np.mgrid[0:dr, 0:dc].astype(np.float64)
    y = Y / max(1, dr - 1)
    sway = min((0.03 + 0.10 * treble + 0.12 * ripple) * dc, dc * 0.9)
    shift = np.sin(y * 3.1 + t * 0.9) * sway + np.sin(y * 7.7 - t * 0.55) * sway * 0.4
    if snap:
        shift = np.clip(np.floor(shift + dc), 0, 2 * dc) - dc
    c = np.mod(X + shift, dc)
    spacing = dc / n
    wsum = np.full_like(c, 1e-3)
    gsum, bsum, hsum = np.zeros_like(c), np.zeros_like(c), np.zeros_like(c)
    for i in range(n):
        lv = P[16 + i]
        centre = (i + 0.5) * spacing + np.sin(t * (0.21 + 0.06 * i) + i * 2.1) * spacing * 0.35
        w = np.clip(1 - np.abs(c - centre) / (spacing * 0.9), 0, 1) ** 2 + 0.02
        wsum += w
        gsum += w * (0.18 + 0.82 * lv) * (1 + 0.15 * pulse)
        bsum += w * (0.34 + 0.52 * lv)
        hsum += w * (0.26 + 0.40 * lv)
    bright = gsum / wsum * (0.66 + 0.34 * np.sin(c * (0.8 * (160.0 / dc)) + t * 0.5))
    bright *= (0.6 + 0.55 * intensity) * (1 + 0.25 * flare)
    inv_h = 1 / np.maximum(hsum / wsum, 1e-3)
    u = bsum / wsum * inv_h - y * inv_h
    rim = (np.clip(1 - u * 5, 0, 1) * 0.9 + 0.16 + 0.34 * (1 - u)) * (0.55 + 0.75 * lows + 0.4 * kick)
    heat = np.where((u >= 0) & (u <= 1), bright * rim, 0.0)
    lit = grain < heat * 1.9
    if hat > 0.1:
        lit |= (u >= 0) & (u <= 0.12) & (grain > 1 - 0.06 * hat)
    return lit


def test_the_shaders_maths_give_the_terminals_ribbon():
    a, b = {}, {}
    for k in range(300):
        P = SC.auroras_gpu(_ctx(a, k))
        cb = _ctx(b, k)
        codes, _ = SC.auroras(cb)
        if k % 30 == 29:
            grain = cb.scratch("aurora_grain", lambda: None)
            assert (pack_braille(_shader_lit(P, grain, snap=True)) != codes).mean() < 0.01
