"""Higanbana on the GPU (the points path): the flower's segments cover the dots the terminal lights,
and a beat's wave lights them where it lights the dots."""
from __future__ import annotations

import dataclasses
import math
from pathlib import Path

import numpy as np
from dilate import binary_dilation

from spektr_audio.modes import Ctx
from spektr_audio.modes import lycoris as L
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN["magenta"])
ROOT = Path(__file__).resolve().parent.parent


def _ctx(st, k, w=113, h=34, tempo=100.0):
    t = k / 60.0
    b = np.full(16, 0.6)
    beat = 60.0 / tempo
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=t, dt=1 / 60, energy=0.5, silent=False, palette=PAL, state=st,
               chroma=np.full(12, 0.2, np.float32), tempo_bpm=tempo, beat_phase=(t / beat) % 1.0,
               beat_in_bar=int(t / beat) % 4, bar_confidence=0.9)


def _open(frames=560):
    """Run the GPU path until the flower is open (OPEN_S is 8 s)."""
    st = {}
    vals = ctx = None
    for k in range(frames):
        ctx = _ctx(st, k)
        vals = L.higanbana_gpu(ctx)
    return st, ctx, vals


def _raster(lines, points, dr, dc):
    out = np.zeros((dr, dc), bool)
    for x0, y0, _, x1, y1, _ in lines:
        n = int(max(abs(x1 - x0), abs(y1 - y0)) * 2) + 2
        s = np.linspace(0.0, 1.0, n)
        xs = np.floor(x0 + (x1 - x0) * s + 0.5).astype(int)
        ys = np.floor(y0 + (y1 - y0) * s + 0.5).astype(int)
        ok = (xs >= 0) & (xs < dc) & (ys >= 0) & (ys < dr)
        out[ys[ok], xs[ok]] = True
    for x, y, _, _ in points:
        xi, yi = int(math.floor(x + 0.5)), int(math.floor(y + 0.5))
        if 0 <= xi < dc and 0 <= yi < dr:
            out[yi, xi] = True
    return out


def _parts(st, vals):
    data = np.frombuffer(st["lycoris"]["gpu_bytes"], "<f4").astype(np.float64)
    n, m = int(vals[2]), int(vals[3])
    return data[n * 4:n * 4 + m * 6].reshape(m, 6), data[:n * 4].reshape(n, 4)


def test_the_segments_cover_what_the_terminal_lights():
    st, ctx, vals = _open()
    assert st["lycoris"]["p"] >= 1.0
    dr, dc = ctx.dot_rows, ctx.dot_cols
    lines, points = _parts(st, vals)
    gpu = _raster(lines, points, dr, dc)
    drawn = L._draw(dr, dc, float(ctx.dot_aspect), 1.0, st["lycoris"]["make"])
    y0, y1, x0, x1 = drawn["box"]
    dots = np.zeros((dr, dc), bool)
    dots[y0:y1, x0:x1] = drawn["value"] > 0.0
    assert (gpu & binary_dilation(dots, iterations=2)).sum() / gpu.sum() > 0.95
    assert (dots & binary_dilation(gpu, iterations=2)).sum() / dots.sum() > 0.9
    assert len(lines) < 12000 and len(points) < 800         # light enough to cross every frame


def test_a_beats_wave_climbs_the_flower():
    """Mid-wave, the brightest segments sit near the wave's front on the light's path."""
    st, ctx, vals = _open()
    lyc = st["lycoris"]
    t = float(ctx.t)
    lyc["waves"] = [(t - L.WAVE_S * 0.6, 1.0)]
    vals = L.higanbana_gpu(_ctx(st, int(t * 60) + 1))
    lines, _ = _parts(st, vals)
    seg = lyc["gpu"]["segs"]
    front = 0.6 * 1.45 - 0.45
    bright = lines[:, 2] > np.percentile(lines[:, 2], 95)
    assert np.median(np.abs(seg[bright, 3] - front)) < 0.2


def test_the_kotlin_side_agrees():
    bridge = (ROOT / "android/app/src/main/python/spektr_android.py").read_text(encoding="utf-8")
    assert '"Higanbana": (42, "lycoris", "higanbana_gpu")' in bridge
    grid = (ROOT / "android/app/src/main/kotlin/dev/spektr/GridRenderer.kt").read_text(encoding="utf-8")
    assert "HIGAN_ID = 42" in grid


def test_the_opening_never_redraws_two_frames_running():
    """At fine detail a redraw is the slow part of a picture. Pictures coming 10 a second made every
    one a redraw, and fifteen slow in a row stepped the flower down to coarse pixels for the visit
    (2026-12-09): a frame after a redraw only relights."""
    st: dict = {}
    redrew = []
    for k in range(int(L.OPEN_S * 10) + 20):
        c = dataclasses.replace(_ctx(st, k * 6, 300, 80), dt=0.1)   # 10 frames a second
        L.higanbana(c)
        redrew.append(st["lycoris"]["redrew"])
    assert not any(a and b for a, b in zip(redrew, redrew[1:]))
    assert sum(redrew) >= L.OPEN_S * 10 // 2 - 2      # still redrawn every other frame while it opens
    assert st["lycoris"]["drawn_p"] == 1.0            # and it ends fully open
