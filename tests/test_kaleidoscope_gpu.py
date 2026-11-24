"""Kaleidoscope on a GPU (the Android app): GridRenderer.KAL_FS folds every pixel into its wedge
and looks its fragment of glass up, from ``kaleidoscope_gpu``'s numbers and
``kaleidoscope_gpu_bytes``' fragment lights and chambers. Here a numpy copy of that lookup, fed the
very bytes the app gets and asked at every design dot, must give the brightness the Python picture
has before it rounds it into cells."""
from __future__ import annotations

import numpy as np

from spektr_audio.modes import Ctx
from spektr_audio.modes import field_kaleidoscope as FK
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN["ember"])


def _ctx(st, k, w=113, h=34):
    b = np.random.default_rng(k // 10).random(16)
    hit = k % 45 == 0
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=k / 60.0, dt=1 / 60, energy=0.5, silent=False, palette=PAL, state=st,
               onsets=1 if hit else 0, onset_seq=k // 45, onset_strength=0.8 if hit else 0.0,
               tempo_bpm=120.0, beat_phase=(k / 30.0) % 1.0)


def _twin_bright(P, lights, cuts, codes):
    """GridRenderer.KAL_FS on arrays: the wedge, the glass from its cuts, the binary search."""
    dc, dr, k, spin, chamber, n = int(P[0]), int(P[1]), float(P[2]), float(P[3]), int(P[4]), int(P[5])
    Y, X = np.mgrid[0:dr, 0:dc].astype(np.float64)
    cx, cy = (dc - 1) / 2.0, (dr - 1) / 2.0
    dx, dy = np.abs(X - cx) * (cy / max(cx, 1.0)), Y - cy
    turn = np.mod(np.arctan2(dy, dx), 2 * np.pi) / (2 * np.pi)
    r = np.sqrt(dx * dx + dy * dy) / max(cy - 1.0, 1.0)
    rr = np.minimum(r / 1.45, 1.0) * 0.8 + 0.2
    wedge = turn * k
    m = np.floor(wedge)
    u = wedge - m
    u = np.where(np.mod(m, 2) > 0.5, 1 - u, u)
    src = np.mod(u * min(0.5, 2.0 / k) + spin / (2 * np.pi), 1.0)
    gx, gy = rr * np.cos(src * 2 * np.pi), rr * np.sin(src * 2 * np.pi)
    code = np.zeros(gx.shape, dtype=np.int32)
    for c in cuts[chamber]:
        code = (code << np.int32(1)) | (gx * c[0] + gy * c[1] > c[2]).astype(np.int32)
    idx = np.searchsorted(codes[chamber][:n], code)
    return lights[np.minimum(idx, n - 1)]


def test_the_lookup_gives_the_terminals_brightness():
    a, b = {}, {}
    glass = None
    chambers = set()
    for k in range(400):
        ctx = _ctx(a, k)
        P = FK.kaleidoscope_gpu(ctx)
        data = FK.kaleidoscope_gpu_bytes(ctx, glass is None)
        n = int(P[5])
        lights = np.frombuffer(data[:n], np.uint8) / 255.0
        if glass is None:
            cuts = np.frombuffer(data[n:n + 4 * 36 * 16], "<f4").reshape(4, 36, 4).astype(np.float64)
            codes = np.frombuffer(data[n + 4 * 36 * 16:n + 4 * 36 * 16 + 4 * 512 * 4], "<i4").reshape(4, 512)
            glass = (cuts, codes)
        cb = _ctx(b, k)
        FK.kaleidoscope(cb)
        chambers.add(int(P[4]))
        if k % 40 == 39:
            bright = cb.scratch("kaleido_geo", lambda: None)[2]
            twin = _twin_bright(P, lights, *glass)
            # The terminal's glass is binned (512 turns by 128 rings); this one is cut exactly, so
            # dots on a fragment's edge may fall either side (about 4%). Inside a fragment (its
            # 3x3 the same on the terminal's side) they must agree. A spin 0.05 off or the wrong
            # wedge count breaks 40% to 70%.
            off = np.abs(twin - bright) > 0.01
            pad = np.pad(bright, 1, mode="edge")
            inside = np.ones(bright.shape, bool)
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    inside &= np.abs(pad[1 + dy:1 + dy + bright.shape[0], 1 + dx:1 + dx + bright.shape[1]] - bright) < 1e-6
            assert (off & inside).mean() < 0.002 and off.mean() < 0.08
    assert len(chambers) >= 2
