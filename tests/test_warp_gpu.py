"""Warp on a GPU (the Android app), on the points path: every shown star a point where it really
is, every fast one a streak back toward the middle. Here the bytes must carry exactly the stars the
Python picture draws (rounded to dots there), with their light."""
from __future__ import annotations

import numpy as np

from spektr_audio.modes import Ctx
from spektr_audio.modes import scenes as SC
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN["ember"])


def _ctx(st, k, w=113, h=34):
    b = np.random.default_rng(k // 6).random(16)
    hit = k % 15 == 0
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=k / 60.0, dt=1 / 60, energy=0.5, silent=False, palette=PAL, state=st,
               onsets=1 if hit else 0, onset_seq=k // 15, onset_strength=0.8 if hit else 0.0,
               tempo_bpm=120.0, beat_phase=(k / 30.0) % 1.0, bar_confidence=0.9,
               beat_in_bar=(k // 30) % 4, bar_phase=(k / 120.0) % 1.0)


def test_the_bytes_carry_the_terminals_stars():
    a, b = {}, {}
    streaks = 0
    for k in range(400):
        P = SC.warp_gpu(_ctx(a, k))
        cb = _ctx(b, k)
        SC.warp(cb)
        n, m = int(P[2]), int(P[3])
        f = np.frombuffer(SC.warp_gpu_bytes(_ctx(a, k), False), "<f4").astype(np.float64)
        pts = f[:n * 4].reshape(n, 4)
        st = cb.scratch("warp", lambda: None)
        dr, dc = cb.dot_rows, cb.dot_cols
        r = st["rad"][:n] * min(dr, dc) / 2.0
        assert np.allclose(pts[:, 0], dc / 2.0 + np.cos(st["ang"][:n]) * r * 2.0, atol=1e-2)
        assert np.allclose(pts[:, 1], dr / 2.0 + np.sin(st["ang"][:n]) * r, atol=1e-2)
        streaks = max(streaks, m)
    assert streaks > 5
