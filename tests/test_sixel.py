"""Pixels: the dot modes as sixel images, and everything else left to the text writer."""
from __future__ import annotations

import re

import numpy as np
import pytest

from spektr_audio import config
from spektr_audio import modes as M
from spektr_audio.modes import Ctx
from spektr_audio.palette import BUILTIN, Palette
from spektr_audio.render import sixel

PAL = Palette(BUILTIN["gruvbox"])
REGS = sixel.registers(PAL.hexes, "#101010")


def _frame(name, w=40, h=12, k=3):
    a = np.sin(np.linspace(0, 40, 512) + k) * 0.6
    b = np.abs(np.sin(np.linspace(0, 3, 32) + k)) * 0.8
    ctx = Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=a,
              stereo=np.stack((a, np.roll(a, 9)), axis=1), frame=k, t=k / 60, dt=1 / 60, energy=0.5,
              silent=False, palette=PAL, state={})
    return M.get(name).fn(ctx)[:2]


def _decode_size(data: str):
    m = re.match(r'\x1bP0;0;0q"1;1;(\d+);(\d+)', data)
    return (int(m.group(1)), int(m.group(2))) if m else None


@pytest.mark.parametrize("cell", [(10, 20), (9, 19), (11, 23), (8, 16)])
def test_a_dot_frame_becomes_a_well_formed_sixel_image(cell):
    codes, cidx = _frame("Scatter")
    pixels = sixel.dots_pixels(codes, cidx, cell)
    assert pixels is not None
    ys, xs, reg, h, w = pixels
    assert (h, w) == (12 * cell[1], 40 * cell[0])
    assert ys.size and int(ys.max()) < h and int(xs.max()) < w and int(reg.min()) >= 1
    data = sixel.encode(pixels, REGS)
    assert data.startswith("\x1bP0;0;0q") and data.endswith("\x1b\\")
    assert _decode_size(data) == (w, h)
    assert data.count("-") >= (h + 5) // 6                      # one "-" per band of six rows
    body = data[data.index(REGS) + len(REGS):-2]
    assert re.fullmatch(r"[#0-9!$\-?-~;]*", body), "only sixel characters in the image body"


def test_text_and_block_frames_stay_text():
    for name in ("Bars", "Readout", "VU"):
        codes, cidx = _frame(name)
        assert sixel.dots_pixels(codes, cidx, (10, 20)) is None, name


def test_an_empty_frame_is_all_background():
    codes = np.full((5, 8), 0x2800, dtype=np.int32)
    cidx = np.zeros((5, 8), dtype=np.int32)
    data = sixel.encode(sixel.dots_pixels(codes, cidx, (10, 20)), REGS)
    assert "#1" not in data[len(REGS):] and data.endswith("\x1b\\")


def test_one_dot_lands_where_it_belongs():
    """The top-left dot of cell (1, 2) on 10x20 cells: x 20..23, y 20..23 (a 4-pixel square, then the
    gap), so band 3 (rows 18-23) carries it in bits 2..5."""
    codes = np.full((3, 4), 0x2800, dtype=np.int32)
    codes[1, 2] = 0x2801
    cidx = np.zeros((3, 4), dtype=np.int32)
    ys, xs, reg, h, w = sixel.dots_pixels(codes, cidx, (10, 20))
    assert set(ys.tolist()) == {20, 21, 22, 23} and set(xs.tolist()) == {20, 21, 22, 23}
    data = sixel.encode((ys, xs, reg, h, w), REGS)
    bands = data[data.index(REGS) + len(REGS):-2].split("-")
    assert bands[3] == "#1!20?!4" + chr(63 + 0b111100)


def test_the_setting_has_text_by_default_and_junk_falls_back():
    s = config.Settings()
    assert s.pixels == "text"
    s.pixels = "junk"
    s.clamp()
    assert s.pixels == "text"
