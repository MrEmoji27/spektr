"""Needle on a GPU (the Android app): GridRenderer.NEEDLE_FS draws the meter at the screen's own
detail from ``needle_gpu``'s numbers. Here a numpy copy of that shader, asked four times a cell each
way, must put the needle, the arc and the red zone where the glyph meter puts them."""
from __future__ import annotations

import numpy as np

from spektr_audio.modes import Ctx
from spektr_audio.modes import field_meters as FM
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN["ember"])
FULL, DOT, BOLD = ord("█"), ord("·"), ord("•")


def _ctx(st, k, w=113, h=34):
    lvl = 0.5 + 0.45 * np.sin(k / 23.0)
    b = np.full(16, lvl * 0.66)
    hit = k % 30 == 0
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b * 0.9, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=k / 60.0, dt=1 / 60, energy=float(lvl), silent=False, palette=PAL, state=st,
               onsets=1 if hit else 0, onset_seq=k // 30, onset_strength=0.8 if hit else 0.0,
               tempo_bpm=120.0, beat_phase=(k / 30.0) % 1.0, bar_confidence=0.9,
               beat_in_bar=(k // 30) % 4, bar_phase=(k / 120.0) % 1.0)


ARC, RED, NEEDLE, FLAG, PIVOT = 1, 4, 5, 6, 7


def _shader(P, ss=4):
    """NEEDLE_FS at ``ss`` samples a cell each way: the palette index at each (-1 for none), and
    which part drew it (the needle and the red share a colour at full swing)."""
    P = np.asarray(P, dtype=np.float64)
    w, h, ca, r, sweep, pk, red_from, lo, hi = P[:9]
    W, H = int(w) * ss, int(h) * ss
    py, pxs = np.mgrid[0:H, 0:W].astype(np.float64)
    X = (pxs + 0.5) / W * w - 0.5
    Y = (py + 0.5) / H * h - 0.5
    px = h / H
    qx, qy = (X - (w - 1) * 0.5) / ca, (h - 1) - Y
    d = np.hypot(qx, qy)
    a = np.arctan2(qy, qx)
    idx = np.full(d.shape, -1.0)
    part = np.zeros(d.shape, int)

    def put(mask, value, which):
        idx[mask] = value if np.ndim(value) == 0 else value
        part[mask] = which

    ring = np.abs(d - r)
    on = (a <= lo) & (a >= hi)
    put(on & (ring < max(0.09, 0.9 * px)), P[9], ARC)
    f = (a - lo) / (hi - lo)
    ok = (f >= -0.01) & (f <= 1.01)
    span = abs(hi - lo)
    m = f * 20
    put(ok & (d * np.abs(m - np.floor(m + 0.5)) / 20 * span < max(0.06, 0.7 * px)) & (d > r * 0.93) & (d < r), P[9], 2)
    M = f * 5
    k = np.floor(M + 0.5)
    major = ok & (d * np.abs(M - k) / 5 * span < max(0.13, 1.2 * px)) & (d > r * 0.80) & (d < r * 0.92)
    idx[major] = P[14 + np.clip(k[major], 0, 5).astype(int)]
    part[major] = 3
    put((a <= red_from) & (a >= hi) & (ring < max(0.22, 1.8 * px)), P[10], RED)
    tx, ty = np.cos(sweep) * r * 0.92, np.sin(sweep) * r * 0.92
    t = np.clip((qx * tx + qy * ty) / (tx * tx + ty * ty), 0, 1)
    put(np.hypot(qx - tx * t, qy - ty * t) < np.maximum(0.24 + (0.05 - 0.24) * t, 0.8 * px), P[11], NEEDLE)
    pdx, pdy = np.cos(pk), np.sin(pk)
    u = (qx * pdx + qy * pdy - r * 1.015) / (r * 0.10)
    put((u >= 0) & (u <= 1) & (np.abs(-qx * pdy + qy * pdx) < 0.45 * u + 0.02), P[12], FLAG)
    put(d < 1.3, P[13], PIVOT)
    put(d < 0.45, P[11], PIVOT)
    return idx, part


def _cells(mask, ss=4):
    h, w = mask.shape[0] // ss, mask.shape[1] // ss
    return mask.reshape(h, ss, w, ss).any(axis=(1, 3))


def _near(a, b):
    """How much of ``a`` lies within one cell of ``b``."""
    grown = b.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            grown |= np.roll(np.roll(b, dy, 0), dx, 1)
    return (a & grown).sum() / max(1, a.sum())


def test_the_shaders_meter_is_the_glyph_meter():
    a, b = {}, {}
    checked = 0
    for k in range(240):
        P = FM.needle_gpu(_ctx(a, k))
        codes, _ = FM.needle(_ctx(b, k))
        if k % 20 != 19:
            continue
        checked += 1
        idx, part = _shader(P)
        h, w = codes.shape
        cx, cy = (w - 1) / 2, h - 1
        dist = np.hypot((np.arange(w)[None, :] - cx) / 2.0, cy - np.arange(h)[:, None])
        shaft_t = (codes == FULL) & (dist >= 1.6)
        shaft_g = _cells(part == NEEDLE) & (dist >= 1.6)
        assert _near(shaft_t, shaft_g) > 0.9 and _near(shaft_g, shaft_t) > 0.9
        arc_t = (codes == DOT) | (codes == BOLD)
        arc_g = _cells((part == ARC) | (part == RED))
        assert _near(arc_t, arc_g) > 0.85
        red_t = codes == BOLD
        red_g = _cells(part == RED)
        assert _near(red_t, red_g) > 0.9
    assert checked == 12


def test_the_tablet_and_the_terminal_read_the_same_needle():
    a, b = {}, {}
    for k in range(200):
        P = FM.needle_gpu(_ctx(a, k))
        FM.needle(_ctx(b, k))
    ka = [k for k in a if "needle_peak" in str(k)][0]
    kb = [k for k in b if "needle_peak" in str(k)][0]
    assert np.allclose(a[ka]["peak"], b[kb]["peak"])
    assert P[11] >= 0 and P[10] == FM.RAMP_STEPS - 1
