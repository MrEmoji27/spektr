"""Twin Storms on a GPU (the Android app), on the points path: every particle a streak back along
its orbit. Here the bytes must carry exactly the particles the Python picture draws, with the light
it gives them, each streak ending where the particle is."""
from __future__ import annotations

import numpy as np

from spektr_audio.modes import Ctx
from spektr_audio.modes import wild as WI
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN["ember"])


def _ctx(st, k, w=113, h=34):
    b = np.random.default_rng(k // 6).random(16)
    hit = k % 30 == 0
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=k / 60.0, dt=1 / 60, energy=0.5, silent=False, palette=PAL, state=st,
               onsets=1 if hit else 0, onset_seq=k // 30, onset_strength=0.8 if hit else 0.0,
               tempo_bpm=120.0, beat_phase=(k / 30.0) % 1.0, bar_confidence=0.9,
               beat_in_bar=(k // 30) % 4, bar_phase=(k / 120.0) % 1.0)


def test_the_bytes_carry_the_terminals_particles():
    a, b = {}, {}
    for k in range(300):
        ca, cb = _ctx(a, k), _ctx(b, k)
        P = WI.twin_storms_gpu(ca)
        WI.twin_storms(cb)
        n, m = int(P[2]), int(P[3])
        f = np.frombuffer(WI.twin_storms_gpu_bytes(ca, False), "<f4").astype(np.float64)
        pts, lines = f[:n * 4].reshape(n, 4), f[n * 4:n * 4 + m * 6].reshape(m, 6)
        st = cb.scratch("twin_storms", lambda: None)
        dr, dc = cb.dot_rows, cb.dot_cols
        eye = WI._TS_EYE * dc / dr
        cx = np.where(st["side"] == 0, -eye, eye)
        px = cx + st["rad"] * np.cos(st["th"])
        assert np.allclose(px, st["px"], atol=1e-5)      # at 120 bpm, the storms as they always were
        assert n == m == WI._TS_N
        assert np.allclose(pts[:, 0], px * (dr / 2) + dc / 2 - 0.5, atol=1e-2)
        assert np.allclose(lines[:, :3], pts[:, :3], atol=1e-5)
