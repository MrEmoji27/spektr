"""JP Bars and JP Drift on a GPU (the Android app): the LED shader draws each bulb from one byte,
off, lit, a lamp, or no bulb. Here those bytes, turned back into glyphs, must be exactly the
glyphs the terminal draws: same bulbs lit, same lamps, same colours."""
from __future__ import annotations

import numpy as np
import pytest

from spektr_audio.modes import Ctx
from spektr_audio.modes import jp as JP
from spektr_audio.palette import BUILTIN, Palette
from spektr_audio.render import SPACE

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


def _glyphs(P, cells, w, rows):
    """The LED bytes back into the terminal's glyphs and colours."""
    nb = int(P[2])
    grid = np.frombuffer(cells, np.uint8).reshape(nb, w)
    codes = np.full((rows, w), SPACE, np.int32)
    cidx = np.full((rows, w), -1, np.int32)
    for k in range(nb):
        r = rows - 1 - 2 * k
        g = grid[k]
        lit, lamp, off = g == JP.LED_LIT, g == JP.LED_LAMP, g == JP.LED_OFF
        # off: the tablet draws nothing there, the terminal a faint dot (2026-12-09)
        codes[r, lit], codes[r, lamp], codes[r, off] = JP._LED, JP._PEAK, JP._OFF
        cidx[r, lit | lamp] = int(P[8 + k])
    return codes, cidx


@pytest.mark.parametrize("name", ["bars", "drift"])
def test_the_bytes_are_the_terminals_bulbs(name):
    gpu, term = getattr(JP, f"jp_{name}_gpu"), getattr(JP, f"jp_{name}")
    nbytes = getattr(JP, f"jp_{name}_gpu_bytes")
    a, b = {}, {}
    lamps = lits = 0
    for k in range(360):
        ca = _ctx(a, k)
        P = gpu(ca)
        # Both draw the ladder the whole height (the terminal's printed strips went 2026-12-07).
        ladder_c, ladder_x = term(_ctx(b, k))
        rows = int(P[1])
        assert rows == ca.h
        gc, gx = _glyphs(P, nbytes(ca, False), ca.w, rows)
        assert (gc == ladder_c).all(), f"frame {k}"
        shown = (ladder_c != SPACE) & (ladder_c != JP._OFF)   # colours of what the tablet draws
        assert (gx[shown] == ladder_x[shown]).all(), f"frame {k}"
        lamps += int((ladder_c == JP._PEAK).sum())
        lits += int((ladder_c == JP._LED).sum())
    # Drift has no lamps since 2026-12-09: its top bulb is a lit bulb, held then falling.
    assert (lamps > 50 or name == "drift") and lits > 1000


def test_the_terminal_and_the_tablet_both_draw_the_whole_height_and_no_text():
    """The terminal printed a display strip over the ladder and a frequency scale under it; the
    tablet never had them. Both went 2026-12-07 (the user: no text), so the two ladders match."""
    st: dict = {}
    ca = _ctx(st, 0, w=113, h=34)
    assert int(JP.jp_bars_gpu(ca)[1]) == ca.h
    codes, _ = JP.jp_bars(_ctx({}, 0, w=113, h=34))
    assert codes.shape == (34, 113)
    assert not [c for c in codes.ravel() if chr(int(c)).isascii() and chr(int(c)).isalnum()]
