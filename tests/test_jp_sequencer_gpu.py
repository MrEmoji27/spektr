"""JP Sequencer on a GPU (the Android app): the shader draws each pad from its state and colour.
Here ``jp_sequencer_gpu``'s numbers, laid back out as glyphs the way the terminal lays them, must
be exactly the terminal's glyphs and colours, through hits, light shows and silence."""
from __future__ import annotations

import numpy as np

from spektr_audio.modes import Ctx
from spektr_audio.modes import jp as J
from spektr_audio.modes import jp_music as JM
from spektr_audio.palette import BUILTIN, Palette
from spektr_audio.render import SPACE

PAL = Palette(BUILTIN["ember"])


def _ctx(st, k, w=113, h=34):
    rng = np.random.default_rng(k // 4)
    b = rng.random(16) * (0.6 + 0.4 * np.sin(k / 17.0) ** 2)
    hit = k % 15 == 0
    drums = {"kick": 0.9} if k % 30 == 0 else {"snare": 0.8} if k % 30 == 15 else {}
    return Ctx(w=w, h=h, bands=b, peaks=np.minimum(1.0, b * 1.3), bands_l=b, bands_r=b, wave=np.zeros(16),
               stereo=np.zeros((16, 2)), frame=k, t=k / 60.0, dt=1 / 60, energy=0.5, silent=k > 300,
               palette=PAL, state=st, onsets=1 if hit and k <= 300 else 0, onset_seq=k // 15,
               onset_strength=0.8 if hit else 0.0, tempo_bpm=120.0, beat_phase=(k / 30.0) % 1.0,
               bar_confidence=0.9, beat_in_bar=(k // 30) % 4, bar_phase=(k / 120.0) % 1.0, drums=drums)


def _glyphs(P):
    """The GPU's numbers laid out as the terminal lays its glyphs."""
    w, rows, ph, pw, gr, gc, x0, y0, rec = (int(v) for v in P[:9])
    kind, tint = P[16:80].reshape(8, 8).astype(int), P[80:144].reshape(8, 8).astype(int)
    codes = np.full((rows, w), SPACE, np.int32)
    cidx = np.full((rows, w), rec, np.int32)
    for r in range(8):
        top = y0 + r * (ph + gr)
        for c in range(8):
            left = x0 + c * (pw + gc)
            cells = (slice(top, top + ph), slice(left, left + pw))
            k = kind[r, c]
            if k == JM.PAD_FULL:
                codes[cells] = J._LED
            elif k == JM.PAD_HALF:
                codes[cells] = J._PEAK
            elif k == JM.PAD_FOOT:
                codes[top + ph - 1, left:left + pw] = J._TRAIL
            else:
                codes[top + (ph - 1) // 2, left + pw // 2] = J._OFF
                continue
            cidx[cells] = tint[r, c]
    for c in range(8):
        mid = x0 + c * (pw + gc) + pw // 2
        lamp = int(P[144 + c])
        codes[y0 - 2, mid] = J._LED if lamp == JM.PAD_FULL else J._TRAIL if lamp == JM.PAD_FOOT else J._OFF
        cidx[y0 - 2, mid] = int(P[152 + c])
    return codes, cidx


def test_the_numbers_are_the_terminals_pads():
    a, b = {}, {}
    seen = set()
    for k in range(420):
        P = JM.jp_sequencer_gpu(_ctx(a, k))
        codes, cidx = JM.jp_sequencer(_ctx(b, k))
        gc_, gx = _glyphs(P)
        assert (gc_ == codes).all(), f"frame {k}"
        shown = codes != SPACE
        assert (gx[shown] == cidx[shown]).all(), f"frame {k}"
        seen |= set(P[16:80].astype(int).tolist())
    assert seen == {JM.PAD_DOT, JM.PAD_FOOT, JM.PAD_HALF, JM.PAD_FULL}
