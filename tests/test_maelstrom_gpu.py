"""Maelstrom on the tablet's GPU: the app's passes (MaelstromGpu.kt) read the music that
``maelstrom_gpu`` sends and must grow the fluid the terminal's own code grows. Here are the passes
again in numpy, fed only by that frame, beside ``_maelstrom``."""
from __future__ import annotations

import math

import numpy as np

from spektr_audio.modes import Ctx
from spektr_audio.modes import maelstrom as M
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN["gruvbox"])
H, W = 54, 96


def _ctx(state, k, bands, onsets):
    return Ctx(w=80, h=30, bands=bands, peaks=bands, bands_l=bands, bands_r=bands, wave=np.zeros(64),
               stereo=np.zeros((64, 2)), frame=k, t=k / 60.0, dt=1 / 60.0, energy=float(bands.mean()),
               silent=False, palette=PAL, state=state, onsets=onsets, onset_seq=k)


def _at(a):
    """``texelFetch`` clamped at the walls, as a function of an offset (dy, dx)."""
    yy, xx = np.mgrid[:H, :W]
    return lambda dy, dx: a[np.clip(yy + dy, 0, H - 1), np.clip(xx + dx, 0, W - 1)]


def _force(s, v):
    emit, bass, hit, cy, cx, ang = v[0] * 60.0, v[1], v[3], v[4], v[5], v[6]
    bands = v[M.MAELSTROM_GPU_HEAD + M.MAELSTROM_GPU_LUT:].astype(np.float64)
    vy, vx, dye = (s[..., i].copy() for i in range(3))
    vy[49:53, 45:51] -= (2.0 + bass * 14.0) * emit
    dye[49:53, 45:51] = np.clip(dye[49:53, 45:51] + bass * 0.9 * emit, 0.0, 1.0)
    vx[52] += (bands - bands.mean()) * 6.0 * emit
    dye[52] = np.clip(dye[52] + bands * 0.55 * emit, 0.0, 1.0)
    if hit > 0.5:
        yy, xx = np.mgrid[:H, :W]
        burst = np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / 18.0)
        vy += math.sin(ang) * burst * 40.0
        vx += math.cos(ang) * burst * 40.0
        dye = np.clip(dye + burst * 0.8, 0.0, 1.0)
    return np.stack([vy, vx, dye], axis=-1)


def _advect(s, dt):
    yy, xx = np.mgrid[:H, :W]
    y = np.clip(yy - s[..., 0] * dt, 0.0, H - 1.001)
    x = np.clip(xx - s[..., 1] * dt, 0.0, W - 1.001)
    iy, ix = np.floor(y).astype(int), np.floor(x).astype(int)
    fy, fx = (y - iy)[..., None], (x - ix)[..., None]
    top = s[iy, ix] * (1 - fx) + s[iy, ix + 1] * fx
    low = s[iy + 1, ix] * (1 - fx) + s[iy + 1, ix + 1] * fx
    return top * (1 - fy) + low * fy


def _vort(s, dt, strength):
    vy, vx = _at(s[..., 0]), _at(s[..., 1])
    curl = (vy(0, 1) - vy(0, -1)) * 0.5 - (vx(1, 0) - vx(-1, 0)) * 0.5
    c = _at(np.abs(curl))
    gx, gy = (c(0, 1) - c(0, -1)) * 0.5, (c(1, 0) - c(-1, 0)) * 0.5
    norm = np.sqrt(gx * gx + gy * gy) + 1e-5
    out = s.copy()
    out[..., 0] += strength * (-(gx / norm) * curl) * dt
    out[..., 1] += strength * ((gy / norm) * curl) * dt
    return out


def _diffuse(src, dt):
    x = src
    alpha = np.array([0.02, 0.02, 0.05]) * dt
    for k in range(3):
        a = _at(x)
        new = (src + alpha * (a(-1, 0) + a(1, 0) + a(0, -1) + a(0, 1))) / (1.0 + 4.0 * alpha)
        if k >= 2:
            new[..., 2] = x[..., 2]
        x = new
    return x


def _project(s, emit):
    vy, vx = _at(s[..., 0]), _at(s[..., 1])
    div = (vx(0, 1) - vx(0, -1)) * 0.5 + (vy(1, 0) - vy(-1, 0)) * 0.5
    p = np.zeros((H, W))
    for _ in range(16):
        a = _at(p)
        p = (a(-1, 0) + a(1, 0) + a(0, -1) + a(0, 1) - div) * 0.25
    a = _at(p)
    out = s.copy()
    out[..., 0] = (s[..., 0] - (a(1, 0) - a(-1, 0)) * 0.5) * 0.995 ** emit
    out[..., 1] = (s[..., 1] - (a(0, 1) - a(0, -1)) * 0.5) * 0.995 ** emit
    out[..., 2] = np.clip(s[..., 2] * 0.997 ** emit, 0.0, 1.0)
    return out


def test_the_shaders_maths_grow_the_terminals_fluid():
    rng = np.random.default_rng(4)
    cpu, gpu = {}, {}
    s = np.zeros((H, W, 3))
    for k in range(30):
        bands = rng.uniform(0.0, 1.0, 32) * (1.0 if k % 7 else 0.3)
        onsets = int(k % 6 == 3)
        M._maelstrom(_ctx(cpu, k, bands, onsets), octant=False)
        v = M.maelstrom_gpu(_ctx(gpu, k, bands, onsets))
        assert v[7] == (1.0 if k == 0 else 0.0)          # the fluid starts afresh once
        s = _force(s, v)
        s = _advect(s, v[0])
        s = _vort(s, v[0], 0.6 + v[2] * 2.6)
        s = _diffuse(s, v[0])
        s = _project(s, v[0] * 60.0)
    own = _ctx(cpu, 30, bands, 0).scratch("maelstrom", M._state)
    for i, key in enumerate(("vy", "vx", "dye")):
        # the frame goes over as float32, so the two agree to its precision
        assert np.allclose(s[..., i], own[key], rtol=1e-3, atol=1e-3), key
    assert own["dye"].max() > 0.5 and np.abs(own["vy"]).max() > 1.0


def test_the_frame_is_the_size_the_app_reads():
    v = M.maelstrom_gpu(_ctx({}, 0, np.full(32, 0.5), 0))
    assert v.dtype == np.float32
    assert len(v) == M.MAELSTROM_GPU_HEAD + M.MAELSTROM_GPU_LUT + W
    lut = v[M.MAELSTROM_GPU_HEAD:M.MAELSTROM_GPU_HEAD + M.MAELSTROM_GPU_LUT]
    assert lut.min() >= 0 and lut.max() <= 63 and np.all(np.diff(lut) >= 0)
