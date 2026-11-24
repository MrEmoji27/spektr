"""The Chladni plates on a GPU (the Android app): GridRenderer.CHLADNI_FS draws the nodal lines at
the screen's own detail from ``chladni_gpu``, ``chladni_flow_gpu`` and ``chladni_extreme_gpu``.
Here a numpy copy of that shader, asked at the terminal's own samples and rounded to the
terminal's steps, must give the colours the Python picture has."""
from __future__ import annotations

import numpy as np
import pytest

from spektr_audio.modes import Ctx
from spektr_audio.modes import field_chladni as FC
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN["ember"])


def _ctx(st, k, w=113, h=34):
    b = np.random.default_rng(k // 20).random(16)
    hit = k % 17 == 0
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=k / 60.0, dt=1 / 60, energy=0.3 + 0.3 * np.sin(k / 50) ** 2, silent=False, palette=PAL,
               state=st, onsets=1 if hit else 0, onset_seq=k // 17, onset_strength=0.9 if hit else 0.0)


def _plate(m, n, ax, by, cs, sn):
    s = lambda k, u: np.sin(k * np.pi * u + k * np.pi * 0.5)
    u, v = cs * ax - sn * by, sn * ax + cs * by
    return s(m, u) * s(n, v) - s(n, u) * s(m, v)


def _shader_nodal(P):
    P = np.asarray(P, dtype=np.float64)
    dc, dr, variant, m, n, cs, sn, sharp, hm, hn, mix = P[:11]
    Y, X = np.mgrid[0:int(dr), 0:int(dc)].astype(np.float64)
    if variant == 0:
        x, y = (X + 0.5) / dc, (Y + 0.5) / dr
        z = np.sin(m * np.pi * x) * np.sin(n * np.pi * y) - np.sin(n * np.pi * x) * np.sin(m * np.pi * y)
    else:
        ax, by = X / max(1, dc - 1) - 0.5, Y / max(1, dr - 1) - 0.5
        z = _plate(m, n, ax, by, cs, sn)
        if mix > 0:
            z = z * (1 - mix) + _plate(hm, hn, ax, by, cs, sn) * mix
    nodal = np.clip(1 - np.abs(z) * sharp, 0, 1) ** 2
    steps = P[11]
    return np.round(nodal * steps) / steps


@pytest.mark.parametrize("name,gpu,fn", [("chladni", FC.chladni_gpu, FC.chladni),
                                         ("flow", FC.chladni_flow_gpu, FC.chladni_flow),
                                         ("extreme", FC.chladni_extreme_gpu, FC.chladni_extreme)])
def test_the_shaders_maths_give_the_terminals_plate(name, gpu, fn):
    a, b = {}, {}
    mixes = 0
    for k in range(600):
        P = gpu(_ctx(a, k))
        codes, top, bottom = fn(_ctx(b, k))
        mixes += P[10] > 0
        if k % 30 == 29:
            ctx = _ctx({}, k)
            idx = np.empty((ctx.h * 2, ctx.w), dtype=np.int64)
            idx[0::2], idx[1::2] = top, bottom
            twin = np.asarray(ctx.ramp(_shader_nodal(P)))
            assert (twin != idx).mean() < 0.003
    if name == "extreme":
        assert mixes > 0
