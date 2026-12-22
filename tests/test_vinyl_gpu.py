"""Vinyl on a GPU (the Android app): GridRenderer.VINYL_FS draws the record from ``vinyl_gpu``'s
numbers at the screen's own detail. Here a numpy copy of that shader, asked at the centre of every
design dot with the Python picture's own dust, must give the light the Python picture has
(``_vinyl_heat``), on a wide screen and on a tall one (where the record is round)."""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pytest

from spektr_audio.modes import Ctx
from spektr_audio.modes import lofi as LO
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN["ember"])
SRC = Path(__file__).resolve().parent.parent / "android/app/src/main/kotlin/dev/spektr/GridRenderer.kt"


def _ctx(st, k, w, h):
    rng = np.random.default_rng(k)
    b = rng.random(16) * 0.9
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=k / 60.0, dt=1 / 60, energy=0.3 + 0.3 * np.sin(k / 40.0) ** 2, silent=False,
               palette=PAL, state=st, onsets=1 if k % 50 == 0 else 0, onset_seq=k // 50, onset_strength=0.7)


def _shader_heat(P, dust):
    """GridRenderer.VINYL_FS main(), line for line, on arrays (``dust`` for the hash)."""
    P = np.asarray(P, dtype=np.float64)
    dc, dr, cx, cy, xs, disc_r, label_r, hole_r, spin, warm = P[0:10]
    Y, X = np.mgrid[0:int(dr), 0:int(dc)].astype(np.float64)
    dx, dy = (X - cx) * xs, Y - cy
    dist = np.sqrt(dx * dx + dy * dy)
    turn = np.mod(np.arctan2(dy, dx), 2 * np.pi) / (2 * np.pi)
    on = dist <= disc_r
    heat = np.zeros_like(X)
    g = np.sin(dist * 0.35 - spin * 3.0) * (warm * 2.2 / 2.6) + dist / 2.6 - label_r / 2.6
    g -= np.floor(g)
    band = np.clip(((dist - label_r) / max(disc_r - label_r, 1e-6) * 14.0).astype(int), 0, 13)
    lv = P[16:30][band]
    grooves = on & (dist > label_r)
    heat = np.where(grooves, np.where(g < 0.16 + 0.34 * lv, 0.12 + 0.8 * lv, 0.0), heat)
    heat = np.where(on & (dist <= label_r) & (dist > hole_r), 0.35 + 0.5 * P[10], heat)
    heat = np.where(on & dust, np.maximum(heat, 0.55), heat)
    lo, hi = P[12], P[13]
    glint = ((turn >= lo) & (turn < hi)) if lo < hi else ((turn >= lo) | (turn < hi))
    heat = np.where(on & (dist > hole_r) & glint, np.maximum(heat, 0.8 + 0.2 * P[11]), heat)
    ad = np.abs(turn - 0.08)
    ad = np.minimum(ad, 1.0 - ad)
    arm = (ad < 0.006) & (dist > label_r * 0.55) & (dist < disc_r * 1.03)
    heat = np.where(arm, np.maximum(heat, 0.45 + 0.4 * warm), heat)
    return np.clip(heat, 0.0, 1.0)


@pytest.mark.parametrize("w,h", [(113 * 2, 34 * 2), (60, 100)])
def test_the_shaders_maths_give_the_terminals_light(w, h):
    a, b = {}, {}
    for k in range(400):
        P = LO.vinyl_gpu(_ctx(a, k, w, h))
        cb = _ctx(b, k, w, h)
        assert LO._vinyl_x_scale(cb) == LO._vinyl_polar(cb)[3]
        sv = LO._vinyl_sv(cb)
        heat = LO._vinyl_heat(cb, sv, LO._vinyl_advance(cb))
        if k % 40 == 39:
            dust = np.zeros((cb.dot_rows, cb.dot_cols), dtype=bool)
            dust.flat[sv["dust_i"]] = True
            twin = _shader_heat(P, dust)
            # A groove's edge sits on a float32 rounding on the terminal's side: a few dots flip.
            assert ((twin > 0.03) != (heat > 0.03)).mean() < 0.003
            assert (np.abs(twin - heat) > 0.02).mean() < 0.004


def test_a_tall_screen_gets_a_round_record():
    st = {}
    P = LO.vinyl_gpu(_ctx(st, 0, 60, 100))
    assert abs(P[4] - 1.0) < 1e-6 and P[5] < P[0] / 2.0
    wide = LO.vinyl_gpu(_ctx({}, 0, 113 * 2, 34 * 2))
    assert wide[4] < 1.0


def test_the_kotlin_side_agrees_on_the_size_and_slots():
    src = SRC.read_text(encoding="utf-8")
    assert re.search(r"VINYL_FLOATS = 49\b", src) and "uniform float uP[49];" in src
    assert "uP[16 + band]" in src and "uP[32 + q]" in src
    assert LO.VINYL_GPU_FLOATS == 49


def test_the_glint_leaves_no_mark_on_the_record():
    """The glint is laid on the kept dots and lifted off again: after any number of frames, turns
    past zero included, the record is the one that was built."""
    st = {}
    first = LO._vinyl_sv(_ctx(st, 0, 80, 40))["step"].copy()
    for k in range(600):
        LO.vinyl(_ctx(st, k, 80, 40))
    assert np.array_equal(LO._vinyl_sv(_ctx(st, 600, 80, 40))["step"], first)
