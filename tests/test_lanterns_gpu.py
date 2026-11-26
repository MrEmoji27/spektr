"""Lanterns on a GPU (the Android app): the shader in GridRenderer.LANTERNS_FS draws the lake from
``lanterns_gpu``'s numbers at the screen's own detail. Here a numpy copy of that shader's maths,
asked at the centre of every design dot, must give the light the Python picture has (``_heat``).

Stars are left out on both sides: the shader puts them by a hash, the terminal by numpy's random
numbers, so their places differ by design. Everything else is the same formula."""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np

from spektr_audio.modes import Ctx
from spektr_audio.modes import lanterns as L
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN["magenta"])
ROOT = Path(__file__).resolve().parent.parent
SHADER = ROOT / "android/app/src/main/kotlin/dev/spektr/GridRenderer.kt"


def _ctx(st, k, w=113 * 2, h=34 * 2, hush_from=None):
    t = k / 60.0
    chroma = np.full(12, 0.1, np.float32)
    chroma[(k // 40) % 12] = 1.0                       # a melody note every two thirds of a second
    b = np.full(16, 0.5)
    silent = hush_from is not None and k >= hush_from
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=t, dt=1 / 60, energy=0.3, silent=silent, palette=PAL, state=st, chroma=chroma,
               beat_in_bar=(k // 30) % 4, bar_confidence=0.9)


def _sky(P, X, Y):
    """GridRenderer.LANTERNS_FS sky(), line for line, on arrays."""
    dc, dr, yh, t, asp = P[0], P[1], P[2], P[3], P[7]
    u = X / max(1.0, dc - 1.0)
    sh = min(dr, dc / (asp * 1.5))
    far = yh - sh * (0.13 + 0.07 * np.sin(u * 7.1 + 1.3) + 0.04 * np.sin(u * 17.0 + 0.4) + 0.02 * np.sin(u * 41.0))
    near = yh - sh * np.maximum(0.11 * np.sin(u * 4.3 - 0.9) + 0.03 * np.sin(u * 23.0) - 0.02, 0.0)
    up = np.floor(Y + 0.5) < yh
    bf, bn = Y >= far, Y >= near
    land = (bf | bn) & up
    mx, my, mr = P[9], P[10], P[11]
    dy = (Y - my) * asp
    d = np.sqrt((X - mx) ** 2 + dy * dy)
    moon = np.clip(mr + 0.5 - d, 0.0, 1.0) * 0.95 + np.where(d > mr, np.exp(-np.maximum(d - mr, 0.0) / (mr * 1.6)) * 0.22, 0.0)
    night = np.where(land, 0.0, moon)
    night = np.where(bf & ~bn & up, 0.015, night)
    still = np.zeros_like(night)
    still = np.where((np.abs(Y - far) < 1.0) & ~bn & up, 0.85, still)
    still = np.where((np.abs(Y - near) < 1.0) & (near < yh - 1.0) & up, 0.55, still)
    glow = np.where(up & ~land, np.exp(-np.maximum(yh - Y, 0.0) / (sh * 0.09)), 0.0)
    heat = np.maximum(glow * P[4], np.maximum(still, night * P[12]))
    n = int(P[8])
    for k in range(n):
        cx, cy, r, g = P[16 + 4 * k:20 + 4 * k]
        reach = np.floor(r * 4.0) + 2.0
        gx = X - cx
        near_it = (np.abs(gx) <= reach + 1.0) & (np.abs(Y - cy) <= reach + 1.0) & up
        gy = (Y - cy) * asp * 0.62
        dd = np.sqrt(gx * gx * 1.35 + gy * gy)
        light = (np.clip(r + 0.5 - dd, 0.0, 1.0) + np.where(dd > r, np.exp(-dd / (r * 0.9)) * 0.22, 0.0)) * g
        heat = np.where(near_it, np.maximum(heat, light), heat)
    return heat


def _water(P, X, Y):
    """GridRenderer.LANTERNS_FS water(), line for line, on arrays."""
    dc, dr, yh, t, sw = P[0], P[1], P[2], P[3], P[6]
    row = np.floor(Y + 0.5)
    depth = (row - yh) / max(1.0, dr - yh)
    src = np.clip(2.0 * yh - Y - 1.0, 0.0, yh - 1.0)
    amp = (0.4 + 2.5 * depth) * (1.0 + 2.5 * sw)
    sh = np.trunc(np.sin(row * 0.9 + t * 1.3) * amp + np.sin(row * 0.37 - t * 0.8) * amp * 0.6)
    m = _sky(P, np.mod(X + sh, dc), src)
    m = np.where(m <= 0.3, 0.0, m)
    ph = t * 0.6
    a = X * 0.21 + row * 1.9
    streak = (np.sin(a) * 0.45 * np.cos(ph) + np.cos(a) * 0.45 * np.sin(ph) + 0.55) * 0.5 * (1.0 - 0.6 * depth)
    hh = m * streak
    return np.where(row == yh, np.maximum(hh, P[5]), hh)


def _shader_heat(P):
    dc, dr, yh = int(P[0]), int(P[1]), P[2]
    Y, X = np.mgrid[0:dr, 0:dc].astype(np.float64)
    return np.where(np.floor(Y + 0.5) < yh, _sky(P, X, Y), _water(P, X, Y))


def _frames(n=240):
    """The same music into two states: one for the GPU numbers, one for the terminal's heat."""
    a, b = {}, {}
    for k in range(n):
        ca, cb = _ctx(a, k), _ctx(b, k)
        P = L.lanterns_gpu(ca)
        dr, dc = cb.dot_rows, cb.dot_cols
        st = L._state(cb, dr, dc)
        st["scene"]["star_at"] = np.zeros(0, dtype=np.intp)          # no stars on either side
        st["scene"]["star_phase"] = np.zeros(0, dtype=np.float32)
        shown = L._advance(cb, st, dr, dc)
        if k % 40 == 39:
            yield P, L._heat(cb, st, shown, dr, dc)


def test_the_shaders_maths_give_the_terminals_light():
    seen_lanterns = 0
    for P, heat in _frames():
        twin = _shader_heat(P.astype(np.float64))
        seen_lanterns = max(seen_lanterns, int(P[8]))
        diff = np.abs(twin - heat)
        # The water's shift is a whole dot; float32 here and float64 there can round a row the
        # other way. Everything else agrees to a rounding.
        assert (diff > 0.02).mean() < 0.01, f"{(diff > 0.02).mean():.3%} of dots differ"
        sky = np.arange(heat.shape[0]) < int(P[2])
        assert np.abs(twin[sky] - heat[sky]).max() < 0.02
    assert seen_lanterns >= 3                          # the test drew lanterns, not just the sky


def test_the_numbers_are_laid_out_as_the_shader_reads_them():
    st = {}
    P = None
    for k in range(120):
        P = L.lanterns_gpu(_ctx(st, k))
    assert P.dtype == np.float32 and P.size == L.GPU_FLOATS == 97
    dc, dr = int(P[0]), int(P[1])
    assert (dc, dr) == (113 * 2 * 2, 34 * 2 * 4)
    assert P[2] == int(dr * L.HORIZON)
    lut = P[80:97]
    assert ((lut >= 0) & (lut < 255)).all() and lut[16] >= lut[0]


def test_the_kotlin_side_agrees_on_the_size_and_slots():
    src = SHADER.read_text(encoding="utf-8")
    assert re.search(r"LANTERNS_FLOATS = 97\b", src)
    assert "uniform float uP[97];" in src
    assert "uP[80 + q]" in src and "uP[16 + 4 * k]" in src


def test_the_night_fades_alike_on_both_sides(monkeypatch):
    """Silence from frame 100: the frames checked (139, 179, 219) are mid-fade and out."""
    import functools
    import sys

    here = sys.modules[__name__]
    monkeypatch.setattr(here, "_ctx", functools.partial(here._ctx, hush_from=100))
    test_the_shaders_maths_give_the_terminals_light()


def _night_run(st, frames, hush_from):
    ctx = None
    for k in range(frames):
        ctx = _ctx(st, k, hush_from=hush_from)
        L.lanterns(ctx)
    return ctx


def test_silence_puts_out_the_moon_and_stars_but_not_the_ridges():
    st = {}
    ctx = _night_run(st, 60, hush_from=None)
    lake = st["lanterns"]
    assert lake["night"] > 0.99
    ctx = _night_run(st, 60 + int(60 * (L.HUSH_S - 0.2)), hush_from=60)
    assert lake["night"] > 0.99                        # a short gap is not silence
    ctx = _night_run(st, 60 + int(60 * (L.HUSH_S + 6 * L.NIGHT_OUT_S)), hush_from=60)
    assert lake["night"] == 0.0
    dr, dc = ctx.dot_rows, ctx.dot_cols
    heat = L._heat(ctx, lake, [], dr, dc)
    sc = lake["scene"]
    sky = heat[:sc["yh"]]
    assert np.array_equal(sky > 0.3, sc["ridges"][:sc["yh"]] > 0.3)   # the ridges, nothing else
    P = L.lanterns_gpu(ctx)
    assert P[12] == 0.0
    # Music again: the night comes back quickly.
    for k in range(60):
        L.lanterns(_ctx(st, 1000 + k))
    assert lake["night"] > 0.9


def test_finer_detail_draws_the_same_stars_not_more():
    """At twice the dots a star is a 2x2 block: about as many on screen, each lit whole."""
    dc = 8 * 190
    two = L._scenery(8 * 50, 4 * 190, 1.0)             # 190x50 at double detail
    four = L._scenery(16 * 50, dc, 1.0)                # and at fine
    n2, n4 = two["star_at"].size, four["star_at"].size / 4
    assert four["star_at"].size % 4 == 0 and abs(n4 - n2) < 0.3 * n2
    at = four["star_at"]
    corners = at[((at // dc) % 2 == 0) & ((at % dc) % 2 == 0)]
    assert corners.size == n4
    grain = four["grain"].reshape(-1)
    for i in corners:
        block = grain[[i, i + 1, i + dc, i + dc + 1]]
        assert np.all(block == block[0])               # one grain: the star lights whole


def test_a_tiny_grid_sends_nothing():
    assert L.lanterns_gpu(_ctx({}, 0, w=10, h=3)) is None


def test_a_tall_screen_too(monkeypatch):
    """A phone held upright: sizes go by scene_height, not the height, on both sides."""
    import functools
    import sys

    here = sys.modules[__name__]
    monkeypatch.setattr(here, "_ctx", functools.partial(here._ctx, w=60, h=100))
    test_the_shaders_maths_give_the_terminals_light()
