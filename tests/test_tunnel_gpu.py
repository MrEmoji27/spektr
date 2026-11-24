"""The tunnels on a GPU (the Android app): GridRenderer.TUNNEL_FS builds the pipe's spokes and ribs
per pixel from ``tunnel_gpu`` / ``tunnel_in_gpu``'s numbers, at the screen's own detail. Here a
numpy copy of that shader, asked at every design dot, must light the dots the Python picture
lights (its band table has 512 steps where the shader blends continuously, so an edge may differ)."""
from __future__ import annotations

import numpy as np
import pytest

from spektr_audio.modes import Ctx
from spektr_audio.modes import scenes as SC
from spektr_audio.palette import BUILTIN, Palette
from spektr_audio.render import pack_braille

PAL = Palette(BUILTIN["ember"])


def _ctx(st, k, w=113, h=34):
    b = np.random.default_rng(k // 6).random(16)
    hit = k % 30 == 0
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=k / 60.0, dt=1 / 60, energy=0.5, silent=False, palette=PAL, state=st,
               onsets=1 if hit else 0, onset_seq=k // 30, onset_strength=0.8 if hit else 0.0,
               tempo_bpm=120.0, beat_phase=(k / 30.0) % 1.0, bar_confidence=0.9,
               beat_in_bar=(k // 30) % 4, bar_phase=(k / 120.0) % 1.0)


def _shader_lit(P):
    P = np.asarray(P, dtype=np.float64)
    dc, dr, shift, kick = int(P[0]), int(P[1]), P[2], P[3]
    spin, n = P[7], int(P[8])
    Y, X = np.mgrid[0:dr, 0:dc].astype(np.float64)
    cx, cy = dc / 2.0, dr / 2.0
    s = cy / max(cx, 1.0)
    xx, yy = X - cx, Y - cy
    dist = np.sqrt((xx * s) ** 2 + yy ** 2)
    turn = np.mod(np.arctan2(yy, xx * s), 2 * np.pi) / (2 * np.pi)
    max_r = max(1.0, cy - 1.0)
    safe = np.maximum(dist, 0.5)
    near = np.clip(dist / max_r, 0, 1)
    per_dot = 0.55 * max_r * np.sqrt(s * s * (xx * s) ** 2 + yy ** 2) / safe / (safe * safe)
    cut = np.sqrt(1.8 * 0.55 * max_r)
    spoke = np.floor(turn * 16 + 0.5).astype(int) % 16
    k = spoke * 2 * np.pi / 16
    ux, uy = np.cos(k) / s, np.sin(k)
    perp = np.abs(xx * uy - yy * ux) / np.sqrt(ux * ux + uy * uy)
    step = 2 * np.pi / 16
    hole = min(0.25 * max_r, max(0.07 * max_r, 3.0 / step))
    dots = np.sqrt(xx * xx + yy * yy)
    reach_in = np.where(spoke % 4 == 0, 2.5 / (4 * step), np.where(spoke % 2 == 0, 2.5 / (2 * step), 2.5 / step))
    outer = (perp <= 0.55 + 0.45 * near) & (dist > hole)
    inner = (perp <= 0.5) & (dist <= hole) & (dots >= reach_in)
    f = max_r / np.maximum(dist, 0.9) * 0.55 - shift
    centre = np.floor(f + 0.5)
    f = np.abs(f - centre)
    pos = np.mod(turn + spin, 1.0) * n
    b0 = np.floor(pos).astype(int) % n
    tm = (1 - np.cos((pos - np.floor(pos)) * np.pi)) * 0.5
    bands = P[16:16 + n]
    nrg = bands[b0] * (1 - tm) + bands[(b0 + 1) % n] * tm
    reach = np.minimum(per_dot * 1.1 * (nrg + 0.6 * kick) + per_dot * (0.55 + 0.30 * near), 0.14)
    reach = np.where(dist < 3 * cut, np.maximum(reach, per_dot * 0.8), reach)
    rib = (f <= reach) & (centre + shift <= 0.55 * max_r / cut)
    return rib | outer | inner


@pytest.mark.parametrize("inward", [False, True])
def test_the_shaders_maths_give_the_terminals_pipe(inward):
    gpu = SC.tunnel_in_gpu if inward else SC.tunnel_gpu
    fn = SC.tunnel_in if inward else SC.tunnel
    a, b = {}, {}
    for k in range(300):
        P = gpu(_ctx(a, k))
        codes, _cidx = fn(_ctx(b, k))
        if k % 30 == 29:
            assert (pack_braille(_shader_lit(P)) != codes).mean() < 0.02
