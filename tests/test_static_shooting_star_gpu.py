"""Static Shooting Star on a GPU (the Android app): GridRenderer.STAR_FS draws the sky from
``static_shooting_star_gpu``'s numbers at the screen's own detail, each trail as a line whose light
is the time since its head passed. Here a numpy copy of that shader, asked at the centre of every
design dot with the Python picture's own grain, must give the light the Python picture has
(``_shoot_heat``). Stars are off on both sides (the shader places them by a hash)."""
from __future__ import annotations

import math
import re
from pathlib import Path

import numpy as np

from spektr_audio.modes import Ctx
from spektr_audio.modes import cosmos as CO
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN["ember"])
SRC = Path(__file__).resolve().parent.parent / "android/app/src/main/kotlin/dev/spektr/GridRenderer.kt"


def _ctx(st, k, w=113 * 2, h=34 * 2):
    chroma = np.full(12, 0.1, np.float32)
    chroma[(k // 40) * 5 % 12] = 1.0
    b = np.full(16, 0.5)
    bar = (k / 60.0 / 2.0) % 1.0
    hit = k % 30 == 0
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=k / 60.0, dt=1 / 60, energy=0.4, silent=False, palette=PAL, state=st, chroma=chroma,
               beat_in_bar=int(bar * 4), bar_phase=bar, bar_confidence=0.9, tempo_bpm=120.0,
               onsets=1 if hit else 0, onset_seq=k // 30, onset_strength=0.9 if k % 90 == 0 else 0.6)


def _shader_heat(P, grain):
    """GridRenderer.STAR_FS main(), line for line, on arrays (stars left out, ``grain`` for the hash)."""
    P = [float(v) for v in P]
    dc, dr, t, _lift, warm, top = P[0:6]
    n = int(P[6])
    Y, X = np.mgrid[0:int(dr), 0:int(dc)].astype(np.float64)
    row, col = np.floor(Y + 0.5), np.floor(X + 0.5)
    u = X / max(1.0, dc - 1.0)
    ridge = np.minimum(dr * (0.86 - 0.05 * np.sin(u * 5.3 + 0.8) - 0.03 * np.sin(u * 13.0 + 2.1)
                             - 0.012 * np.sin(u * 37.0)), dr - 2.0)
    scene = P[8] > 0.5
    if not scene:
        ridge = np.full_like(X, 1e9)
    land = Y >= ridge
    field = np.zeros_like(X)
    trail = np.zeros_like(X)
    for k in range(n):
        b = 16 + 12 * k
        hy, hx, uy, ux, sp, since, length, bright, fade, hw, flags, last = P[b:b + 12]
        flags = int(flags)
        ry, rx = Y - hy, X - hx
        if length > 0.0:
            mx = max(abs(ux), abs(uy))
            along = -(rx * ux + ry * uy)
            across = ry * ux - rx * uy
            span = (along * mx >= -0.5) & ((along - length) * mx <= 0.5)
            v = bright * np.exp(-(since + np.clip(along, 0.0, length) / sp) / fade)
            if flags & 2:
                v = np.minimum(v, 1.0)
            v = v * hw
            trail = np.where(span & (np.abs(across) < 0.5 * mx), np.maximum(trail, v), trail)
            if flags & 1:
                body = span & (v > 0.62) & (np.abs(across - 1.0) < 0.5 * mx)
                trail = np.where(body, np.maximum(trail, 0.9 * v), trail)
        ky, kx = row - math.floor(hy + 0.5), col - math.floor(hx + 0.5)
        if flags & 4:
            field = np.where((ky == 0) & (kx == 0), np.maximum(field, last), field)
            if flags & 1 and last > 0.5:
                field = np.where(np.abs(ky) + np.abs(kx) == 1, np.maximum(field, 0.5 * last), field)
        if flags & 8:
            full = max(2.0, min(dr, dc) * 0.04)
            r = full * math.sqrt(math.sin(math.pi * last)) * (0.55 + 0.45 * math.cos(last * 2 * math.pi * 3))
            arm = math.floor(r)
            a = np.maximum(np.abs(ky), np.abs(kx))
            tv = 1.0 - 0.7 * a / max(r, 1.0)
            near = a <= arm
            field = np.where(near & ((kx == 0) | (ky == 0)), np.maximum(field, tv), field)
            diag = near & (kx != 0) & (ky != 0) & (np.abs(ky) == np.abs(kx)) & (a <= r * 0.45)
            field = np.where(diag, np.maximum(field, 0.7 * tv), field)
    trail = np.where((trail < 0.55) & (trail < 0.04 + (0.55 - 0.04) * grain), 0.0, trail)
    field = np.maximum(field, trail)
    if scene and warm > 0.02:
        v = np.exp(-np.maximum(ridge - Y, 0.0) / (dr * 0.09)) * 0.75 * warm
        glow = (row >= top) & ~land & (grain < v)
        field = np.where(glow, np.maximum(field, 0.1 + 0.5 * v), field)
    field = np.where(land, 0.0, field)
    if scene:
        field = np.where(np.abs(Y - ridge) < 0.5, 0.2 + 0.35 * warm, field)
    return field


def _frames(n=1800, every=37, key="static_shooting_star"):
    st = {}
    gpu = CO.static_shooting_star_gpu if key == "static_shooting_star" else CO.shooting_star_gpu
    for k in range(n):
        ctx = _ctx(st, k)
        P = gpu(ctx)
        if k % every == every - 1:
            sky = ctx.scratch(key, lambda: None)
            heat = CO._shoot_heat(ctx, sky, dict(sky["gpu_now"], lift=0.0))
            yield P, sky["grain"], heat


def _grow(a):
    """``a`` and every dot next to it (a cross)."""
    b = a.copy()
    b[1:] |= a[:-1]
    b[:-1] |= a[1:]
    b[:, 1:] |= a[:, :-1]
    b[:, :-1] |= a[:, 1:]
    return b


def test_the_shaders_maths_give_the_terminals_light(key="static_shooting_star"):
    """The terminal inks a trail by sampling between its points, so its lines are a little jagged
    where the shader's are straight: a solid dot on one side must have a solid dot at or next to it
    on the other. A trail's dithered tail lights grain dots by its value, so there a hair of
    difference moves single dots: the tails must light about as many dots on both sides. Fading
    1.5x slower, brighter by 1.3, or moving the meteors two dots, breaks these several fold."""
    trails = rare = stray = solid = 0
    tail_t = tail_h = 0
    for P, grain, heat in _frames(key=key):
        twin = _shader_heat(P, grain)
        flags = P[16 + 10:16 + 12 * int(P[6]):12].astype(int)
        trails += int(P[6])
        rare += int(((flags & 8) != 0).sum())
        s_t, s_h = twin >= 0.55, heat >= 0.55
        # Slack: a value right on the solid line may sit above it on one side, below on the other.
        stray += int((s_t & ~_grow(heat >= 0.45)).sum() + (s_h & ~_grow(twin >= 0.45)).sum())
        solid += int(s_h.sum())
        tail_t += int(((twin > 0.04) & ~s_t).sum())
        tail_h += int(((heat > 0.04) & ~s_h).sum())
        lit_t, lit_h = twin > 0.04, heat > 0.04
        both = lit_t & lit_h
        # A head on a half dot rounds one way here and the other there: a dot or two per frame.
        off = int((np.abs(twin - heat)[both] > 0.08).sum())
        assert off <= max(3, 0.02 * both.sum())
    assert stray < 0.02 * solid, f"{stray} of {solid} solid dots on one side only"
    assert 0.85 < tail_t / max(tail_h, 1) < 1.15, (tail_t, tail_h)
    assert trails >= 20 and rare >= 1


def test_the_numbers_are_laid_out_as_the_shader_reads_them():
    st = {}
    P = None
    for k in range(120):
        P = CO.static_shooting_star_gpu(_ctx(st, k))
    assert P.dtype == np.float32 and P.size == CO.GPU_FLOATS == 513
    assert (int(P[0]), int(P[1])) == (113 * 2 * 2, 34 * 2 * 4)
    assert CO.GPU_HEAD + CO.GPU_METEOR * CO._SHOOT_MAX == 496


def test_the_terminal_picture_is_the_split_drawing():
    a, b = {}, {}
    for k in range(240):
        codes, cidx = CO.static_shooting_star(_ctx(a, k))
        cb = _ctx(b, k)
        sky = cb.scratch("static_shooting_star", lambda: CO._sky(cb.dot_rows, cb.dot_cols, True))
        field = CO._shoot_heat(cb, sky, CO._shoot_advance(cb, sky))
    assert np.array_equal(codes, CO.pack_braille(field > CO._SHOOT_LIT))


def test_the_kotlin_side_agrees_on_the_size_and_slots():
    src = SRC.read_text(encoding="utf-8")
    assert re.search(r"STAR_FLOATS = 513\b", src) and "uniform vec4 uQ[129];" in src
    assert "for (int k = 0; k < 40; k++)" in src and "P(496 + q)" in src
    assert "STAR_ID to (STAR_FS to STAR_FLOATS)" in src


def test_a_tall_screen_too(monkeypatch):
    """A phone held upright: sizes go by scene_height, not the height, on both sides."""
    import functools
    import sys

    here = sys.modules[__name__]
    monkeypatch.setattr(here, "_ctx", functools.partial(here._ctx, w=60, h=100))
    test_the_shaders_maths_give_the_terminals_light()


def test_shooting_star_is_the_same_shader_with_no_ridge():
    """Shooting Star (cosmos): the same meteors, the whole sky, no ridge and no glow."""
    test_the_shaders_maths_give_the_terminals_light("shooting_star")
    P = CO.shooting_star_gpu(_ctx({}, 0))
    assert P[8] == 0.0 and CO.static_shooting_star_gpu(_ctx({}, 0))[8] == 1.0
