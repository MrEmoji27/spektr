"""Spider Lily on the GPU (the points path): a numpy copy of PointsGpu.LILY_BG_FS held against the
Python background (higanbana._background), and the flowers' strokes held against the dots the
terminal lights for them (higanbana._plants into _Ink).

Stars are left out on both sides (a hash there, numpy's random numbers here). The strokes are
lines between a few samples where the terminal lights every sample, so they are checked for
covering the same places, not dot for dot."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from scipy.ndimage import binary_dilation

from spektr_audio.modes import Ctx
from spektr_audio.modes import higanbana as H
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN["magenta"])
ROOT = Path(__file__).resolve().parent.parent
POINTS = ROOT / "android/app/src/main/kotlin/dev/spektr/PointsGpu.kt"


def _ctx(st, k, w=113, h=34, tempo=96.0):
    t = k / 60.0
    chroma = np.full(12, 0.1, np.float32)
    chroma[(k // 40) % 12] = 1.0
    b = np.full(16, 0.5)
    beat = 60.0 / tempo
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=t, dt=1 / 60, energy=0.4, silent=False, palette=PAL, state=st, chroma=chroma,
               tempo_bpm=tempo, beat_phase=(t / beat) % 1.0, beat_in_bar=int(t / beat) % 4, bar_confidence=0.9)


def background(dc, dr, B, X, Y, hw=0.5):
    """PointsGpu.LILY_BG_FS's light at design coordinates, before the dither; stars left out."""
    sh, asp, yf, yn, mx, my, mr, gw, haw, t, flow = (B[i] for i in range(11))
    rr = np.floor(Y + 0.5)
    heat = np.where(rr < yf, np.exp(-np.maximum(yf - Y, 0.0) / (sh * 0.045)) * gw, 0.0)
    gx, gy = X - mx, (Y - my) * asp
    d = np.sqrt(gx * gx + gy * gy)
    disc = np.clip(mr + 0.5 - d, 0.0, 1.0) * 0.95
    for sx, sy, sr in ((-0.3, -0.25, 0.32), (0.28, 0.2, 0.25), (-0.1, 0.4, 0.18)):
        sea = np.sqrt((gx - sx * mr) ** 2 + (gy - sy * mr) ** 2) < sr * mr
        disc = np.where(sea & (d < mr - 1.0), 0.62, disc)
    halo = np.where(d > mr, np.exp(-np.maximum(d - mr, 0.0) / (mr * 0.32)), 0.0)
    box = (np.abs(gx) <= 3.0 * mr) & (np.abs(gy) <= 3.0 * mr)
    heat = np.where(box, np.maximum(heat, np.maximum(disc, halo * haw)), heat)

    def hill(x):
        u = x / dc
        return yf - sh * (0.035 + 0.025 * np.sin(u * 5.1 + 1.0) + 0.015 * np.sin(u * 13.0 + 2.0)) - 0.5

    top = hill(X)
    lo = np.minimum(top, np.minimum(hill(X - 1.0), hill(X + 1.0)))
    bank = rr <= yf
    heat = np.where(bank & (Y >= top - hw), 0.0, heat)
    heat = np.where(bank & (Y >= lo - hw) & (Y <= top + hw), 0.55, heat)

    river = (rr >= yf + 1) & (rr < yn)
    depth = (rr - yf) / max(1.0, yn - yf)
    cx = mx + np.sin(rr * 0.6 + t * 1.4) * mr * 0.12 + np.sin(rr * 0.21 - t * 0.7) * mr * 0.08
    half = mr * (0.55 + 0.9 * depth)
    c0, c1 = math.floor(max(0.0, mx - mr * 1.8)), math.floor(min(dc, mx + mr * 1.8 + 1))
    keep = np.mod(np.floor(rr * 0.5), 2) == 0
    slice_ = (river & keep & (X >= c0 - 0.5) & (X < c1 - 0.5) & (np.abs(X - cx) < half)
              & (np.cos((X - cx) * 0.35 / (1.0 + depth) + rr * 1.3 + t * 1.8) > -0.35))
    heat = np.where(slice_, np.maximum(heat, 0.75), heat)
    current = river & (np.mod(rr * 7, 11) == 0) & (np.abs(Y - rr) < hw)
    dash = np.mod((X - flow * (0.6 + 0.8 * depth)) * (0.03 / (0.4 + depth)) + rr * 0.37, 1.0) < 0.22
    heat = np.where(current & dash, np.maximum(heat, 0.6), heat)
    return np.where(np.abs(Y - yn) < hw, 0.55, heat)


def _run(frames=420, drop_at=300):
    st = {}
    ctx = vals = None
    for k in range(frames):
        ctx = _ctx(st, k)
        if k == drop_at:
            st["higanbana"]["gust"] = 1.0
        vals = H.spider_lily_gpu(ctx)
    return st, ctx, vals


def test_the_background_shaders_maths_give_the_terminals_light():
    st, ctx, vals = _run()
    dr, dc = ctx.dot_rows, ctx.dot_cols
    heat = H._background(ctx, st["higanbana"], dr, dc)
    y, x = np.mgrid[0:dr, 0:dc].astype(np.float64)
    twin = background(dc, dr, vals[16:48].astype(np.float64), x, y)
    keep = np.ones(heat.size, bool)
    keep[st["higanbana"]["scene"]["stars_at"]] = False
    d = np.abs(twin - heat).reshape(-1)[keep]
    assert (d > 0.05).mean() < 0.02, f"{(d > 0.05).mean():.2%} of dots differ"


def _raster(lines, points, dr, dc):
    """The strokes as dots: every segment sampled finely, every point its dot."""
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


def test_the_strokes_cover_what_the_terminal_lights():
    st, ctx, vals = _run()
    dr, dc = ctx.dot_rows, ctx.dot_cols
    data = np.frombuffer(st["higanbana"]["gpu_bytes"], "<f4").astype(np.float64)
    n, m = int(vals[2]), int(vals[3])
    points = data[:n * 4].reshape(n, 4)
    lines = data[n * 4:n * 4 + m * 6].reshape(m, 6)
    gpu = _raster(lines, points, dr, dc)
    ink = H._Ink(dr, dc)
    H._plants(ctx, st["higanbana"], dr, dc, ink)
    dots = np.zeros(dr * dc, np.float32)
    ink.lay(dots.reshape(dr, dc))
    dots = dots.reshape(dr, dc) > 0.0
    # Each way, nearly every lit place has the other's within two dots.
    assert (gpu & binary_dilation(dots, iterations=2)).sum() / gpu.sum() > 0.95
    assert (dots & binary_dilation(gpu, iterations=2)).sum() / dots.sum() > 0.9
    assert m < 6000 and n < 1500                     # light enough to cross the bridge every frame


def test_the_kotlin_side_agrees():
    src = POINTS.read_text(encoding="utf-8")
    assert "4 to LILY_BG_FS" in src
    bridge = (ROOT / "android/app/src/main/python/spektr_android.py").read_text(encoding="utf-8")
    assert '"Spider Lily": (41, "higanbana", "spider_lily_gpu")' in bridge
    grid = (ROOT / "android/app/src/main/kotlin/dev/spektr/GridRenderer.kt").read_text(encoding="utf-8")
    assert "SPIDER_ID = 41" in grid
