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
        codes[r, lit], codes[r, lamp], codes[r, off] = JP._LED, JP._PEAK, JP._OFF
        cidx[r, lit | lamp] = int(P[8 + k])
        cidx[r, off] = int(P[3])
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
        # The tablet draws the ladder the whole height; the terminal prints its scale below it,
        # so the terminal's screen is that much taller for the same ladder.
        tall = ca.h + JP._PANEL_FOOT
        codes, cidx = term(_ctx(b, k, h=tall))
        head = JP.panel_rows(tall)[0]
        rows = int(P[1])
        assert rows == ca.h
        ladder_c, ladder_x = codes[head:head + rows], cidx[head:head + rows]
        gc, gx = _glyphs(P, nbytes(ca, False), ca.w, rows)
        assert (gc == ladder_c).all(), f"frame {k}"
        shown = ladder_c != SPACE
        assert (gx[shown] == ladder_x[shown]).all(), f"frame {k}"
        lamps += int((ladder_c == JP._PEAK).sum())
        lits += int((ladder_c == JP._LED).sum())
    assert lamps > 50 and lits > 1000


def test_the_tablet_keeps_its_full_ladder_and_the_terminal_prints_only_its_scale():
    """The scale is the terminal's: the tablet's shader has none, so its ladder stays the whole
    height. The display strip above (word, clock, L and R meters) went 2026-12-07: no text."""
    st: dict = {}
    ca = _ctx(st, 0, w=113, h=34)
    P = JP.jp_bars_gpu(ca)
    head, rows, foot = JP.panel_rows(ca.h)
    assert head == 0 and foot == 2 and int(P[1]) == ca.h
    codes, _ = JP.jp_bars(_ctx({}, 0, w=113, h=34))
    letters = [chr(int(c)) for c in codes[:-2].ravel() if chr(int(c)).isalpha()]
    assert not letters, "no words over the ladder"
