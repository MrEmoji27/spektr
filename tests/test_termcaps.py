"""The terminal probe: cell size and sixel, read from the replies, never a stray key."""
from __future__ import annotations

import numpy as np
import pytest

from spektr_audio import modes as M
from spektr_audio import termcaps as T
from spektr_audio.modes import Ctx
from spektr_audio.palette import BUILTIN, Palette


def test_windows_terminals_reply_reads_as_2_to_1_cells_with_sixel():
    caps = T.parse("\x1b[6;20;10t\x1b[?61;4;6;7;14;21;22;23;24;28;32;42;52c")
    assert caps.cell_px == (10, 20) and caps.cell_aspect == 2.0 and caps.sixel


def test_replies_in_any_order_with_noise_around_them():
    caps = T.parse("x\x1b[?62;4c junk \x1b[6;24;11t")
    assert caps.cell_px == (11, 24) and caps.sixel
    assert abs(caps.cell_aspect - 24 / 11) < 1e-9


@pytest.mark.parametrize("reply", ["", "\x1b[?62;22c", "\x1b[?1;2c", "\x1b[6;0;0t\x1b[?62c"])
def test_no_cell_size_or_no_sixel_means_the_old_assumptions(reply):
    caps = T.parse(reply)
    assert caps.cell_aspect == 2.0 and not caps.sixel


def test_a_4_inside_another_number_is_not_sixel():
    assert not T.parse("\x1b[?64;42c").sixel


def test_no_terminal_no_question(monkeypatch):
    monkeypatch.setattr("sys.stdin.isatty", lambda: False, raising=False)
    assert T.probe() == T.UNKNOWN
    monkeypatch.setenv("SPEKTR_NO_PROBE", "1")
    assert T.probe() == T.UNKNOWN


@pytest.mark.parametrize("name", ["Gonio", "Gonio Beat", "Needle", "Swell"])
@pytest.mark.parametrize("aspect", [1.6, 2.0, 2.5])
def test_round_modes_draw_on_any_cell_shape(name, aspect):
    a = np.sin(np.linspace(0, 40, 512)) * 0.6
    b = np.full(16, 0.4)
    ctx = Ctx(w=60, h=20, bands=b, peaks=b, bands_l=b, bands_r=b, wave=a,
              stereo=np.stack((a, np.roll(a, 9)), axis=1), frame=0, t=0.5, dt=1 / 60, energy=0.4,
              silent=False, palette=Palette(BUILTIN["gruvbox"]), state={}, cell_aspect=aspect)
    codes, cidx = M.get(name).fn(ctx)[:2]
    assert codes.shape == cidx.shape == (20, 60)


def test_gonio_is_rounder_on_tall_cells_when_told():
    """On 2.5:1 cells each dot is taller, so a round figure needs more dots across than down. A
    circle (L and R a quarter turn apart) is bound by the window's height, so told the cells are
    taller, it gets wider (in columns)."""
    def rim_cols(aspect):
        b = np.full(16, 0.4)
        ph = np.linspace(0, 2 * np.pi, 512)
        circle = np.stack((np.sin(ph), np.cos(ph)), axis=1) * 0.95
        ctx = Ctx(w=80, h=24, bands=b, peaks=b, bands_l=b, bands_r=b, wave=circle[:, 0],
                  stereo=circle, frame=0, t=0.0, dt=1 / 60, energy=0.4, silent=False,
                  palette=Palette(BUILTIN["gruvbox"]), state={}, cell_aspect=aspect)
        codes = M.get("Gonio Beat").fn(ctx)[0]
        lit = np.flatnonzero(((codes != 0x2800) & (codes != 32)).any(axis=0))
        return lit.max() - lit.min()
    assert rim_cols(2.5) > rim_cols(2.0)
