"""JP Pulse on a GPU (the Android app): GridRenderer.JP_PULSE_FS draws the ring of spokes from
``jp_pulse_gpu``'s numbers. Here a numpy copy of that shader, asked at every dot, must light the
bulbs the terminal lights: the bars, the flash, the peaks."""
from __future__ import annotations

import numpy as np

from spektr_audio.modes import Ctx
from spektr_audio.modes import jp as JP
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN["ember"])


def _ctx(st, k, w=113, h=34):
    rng = np.random.default_rng(k // 4)
    b = rng.random(16) * (0.6 + 0.4 * np.sin(k / 17.0) ** 2)
    hit = k % 15 == 0
    return Ctx(w=w, h=h, bands=b, peaks=np.minimum(1.0, b * 1.3), bands_l=b, bands_r=b, wave=np.zeros(16),
               stereo=np.zeros((16, 2)), frame=k, t=k / 60.0, dt=1 / 60, energy=0.5, silent=False, palette=PAL,
               state=st, onsets=1 if hit else 0, onset_seq=k // 15, onset_strength=0.8 if hit else 0.0,
               tempo_bpm=120.0, beat_phase=(k / 30.0) % 1.0, bar_confidence=0.9,
               beat_in_bar=(k // 30) % 4, bar_phase=(k / 120.0) % 1.0)


def _shader_lit(P):
    """JP_PULSE_FS at every dot centre: (lit bulbs and flash, peaks)."""
    P = np.asarray(P, dtype=np.float64)
    dc, dr, n, spin, flash, maxr = int(P[0]), int(P[1]), int(P[2]), P[3], P[4], P[5]
    Y, X = np.mgrid[0:dr, 0:dc].astype(np.float64)
    cx, cy = dc / 2, dr / 2
    qx, qy = (X - cx) * (cy / max(cx, 1.0)), Y - cy
    dist = np.hypot(qx, qy)
    turn = np.arctan2(qy, qx) / (2 * np.pi)
    turn[turn < 0] += 1
    pos = ((turn + spin) % 1.0) * n
    band = np.minimum(np.floor(pos).astype(int), n - 1)
    gut = pos - band
    spoke = (gut > 0.16) & (gut < 0.84)
    r0, r1, segs = maxr * 0.26, maxr * 0.94, 12.0
    pitch = (r1 - r0) / segs
    s = (dist - r0) * segs / (r1 - r0)
    b = np.floor(s)
    f = s - b
    inside = (s >= 0) & (s < segs)
    top, pk = P[16 + band], P[40 + band]
    lit = spoke & inside & (f < 0.6) & ((b < top) | ((flash > 0.5) & (b == segs - 1)))
    peak = spoke & inside & (pk > top) & (b == pk) & (f < min(0.6, max(0.22, 1.05 / pitch)))
    return lit, peak


def _grow(m):
    """``m`` widened by one dot every way."""
    g = m.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            g |= np.roll(np.roll(m, dy, 0), dx, 1)
    return g


def test_the_shaders_ring_lights_the_terminals_bulbs():
    a, b = {}, {}
    total = bad = pk_total = pk_bad = 0
    flashes = 0
    for k in range(300):
        ca, cb = _ctx(a, k), _ctx(b, k)
        P = JP.jp_pulse_gpu(ca)
        m = JP._jp_pulse_advance(cb)
        lit_t, peak_t, _, _ = JP._jp_pulse_masks(cb, m)
        assert np.allclose(P[16:16 + m["n"]], m["top_b"]) and bool(P[4]) == m["flash"]
        flashes += int(m["flash"])
        lit_g, peak_g = _shader_lit(P)
        total += int(lit_t.sum()) + int(lit_g.sum())
        bad += int((lit_t & ~_grow(lit_g)).sum()) + int((lit_g & ~_grow(lit_t)).sum())
        pk_total += int(peak_t.sum())
        pk_bad += int((peak_t & ~peak_g).sum())
    # The terminal turns the angle into 512 steps; the shader does not: they differ only on the
    # spokes' edges, so a dot of slack each way.
    assert bad / total < 0.01
    assert pk_bad / max(1, pk_total) < 0.1 and pk_total > 100
    assert flashes > 0
