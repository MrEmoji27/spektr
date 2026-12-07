"""JP Panel, JP Chords and JP Tracker on a GPU (the Android app): each cell goes as its shape, its
colour and, for words, its character. Here the bytes, turned back into glyphs, must be exactly the
terminal's glyphs and colours, every frame."""
from __future__ import annotations

import numpy as np
import pytest

from spektr_audio.modes import Ctx
from spektr_audio.modes import jp_music as JM
from spektr_audio.palette import BUILTIN, Palette
from spektr_audio.render import SPACE

PAL = Palette(BUILTIN["ember"])
GLYPH_OF = {v: k for k, v in JM._CELL_OF.items()}


def _ctx(st, k, w=113, h=34):
    rng = np.random.default_rng(k // 4)
    b = rng.random(16) * (0.6 + 0.4 * np.sin(k / 17.0) ** 2)
    hit = k % 15 == 0
    drums = {"kick": 0.9} if k % 30 == 0 else {"snare": 0.8, "hat": 0.5} if k % 30 == 15 else {}
    c = Ctx(w=w, h=h, bands=b, peaks=np.minimum(1.0, b * 1.3), bands_l=b, bands_r=b, wave=np.zeros(16),
            stereo=np.zeros((16, 2)), frame=k, t=k / 60.0, dt=1 / 60, energy=0.5, silent=False,
            palette=PAL, state=st, onsets=1 if hit else 0, onset_seq=k // 15,
            onset_strength=0.8 if hit else 0.0, tempo_bpm=120.0, beat_phase=(k / 30.0) % 1.0,
            bar_confidence=0.9, beat_in_bar=(k // 30) % 4, bar_phase=(k / 120.0) % 1.0, drums=drums)
    c.chroma = np.roll(np.array([1, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0.0]), k // 60)
    c.key, c.key_confidence = "A minor", 0.9
    return c


@pytest.mark.parametrize("name", ["panel", "chords", "tracker"])
def test_the_styled_cells_are_the_terminals_glyphs(name):
    gpu, term = getattr(JM, f"jp_{name}_gpu"), getattr(JM, f"jp_{name}")
    nbytes = getattr(JM, f"jp_{name}_gpu_bytes")
    a, b = {}, {}
    shapes = set()
    for k in range(360):
        ca = _ctx(a, k)
        P = gpu(ca)
        codes, cidx = term(_ctx(b, k))[:2]
        w, h = int(P[0]), int(P[1])
        raw = nbytes(ca, False)
        pair = np.frombuffer(raw[:2 * w * h], np.uint8).reshape(h, w, 2)
        chars = np.frombuffer(raw[2 * w * h:], "<u2").reshape(h, w)
        shape, colour = pair[..., 0], pair[..., 1]
        back = np.where(shape == JM.CELL_TEXT, chars.astype(np.int32), SPACE)
        for s, glyph in GLYPH_OF.items():
            back[shape == s] = glyph
        assert (back == codes).all(), f"frame {k}"
        shown = codes != SPACE
        assert (colour[shown] == np.clip(cidx, 0, 255)[shown]).all(), f"frame {k}"
        shapes |= set(np.unique(shape).tolist())
    assert JM.CELL_TEXT not in shapes and len(shapes) >= 3, "no text (2026-12-07), but shapes"
