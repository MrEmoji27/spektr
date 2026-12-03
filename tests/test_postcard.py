"""The postcard: the picture on screen shrunk into a banner (ui/postcard.py)."""
from __future__ import annotations

import numpy as np
import pytest

from spektr_audio.ui import postcard as P

BLANK = 0x2800


def _dots(rows, cols, lit_rows=(), lit_cols=()):
    codes = np.full((rows, cols), BLANK, dtype=np.int32)
    for r in lit_rows:
        codes[r, lit_cols] = BLANK + 0xFF
    return codes, np.full((rows, cols), 5, dtype=np.int32)


@pytest.mark.parametrize("scale", [1, 2, 4])
def test_a_postcard_always_fits_the_card_whatever_the_detail(scale):
    """Before, a postcard drew the mode again at 48 x 7: eleven modes could not and fell to the name card."""
    codes, cidx = _dots(50 * scale, 190 * scale, lit_rows=range(0, 50 * scale, 3), lit_cols=slice(None))
    bright, colour = P.thumbnail(codes, cidx, None, 48, 7)
    assert bright.shape == colour.shape == (14, 48)
    rows = P.to_text(bright, colour, ["#000000"] * 4 + ["#ff0000"] * 4, "#101010")
    assert len(rows) == 7 and all(r.cell_len == 48 for r in rows)


def test_light_lands_where_it_is_on_screen():
    codes, cidx = _dots(50, 190, lit_rows=range(40, 50), lit_cols=slice(0, 40))     # bottom left block
    bright, _ = P.thumbnail(codes, cidx, None, 48, 7, top=50 - P.window(50, 190, 48, 7))
    assert bright[-3:, :8].mean() > 0.9 and bright[:4, 20:].max() == 0.0


def test_text_and_painted_backgrounds_count_as_light():
    codes = np.full((4, 8), ord(" "), dtype=np.int32)
    codes[0, 0] = ord("█")
    bidx = np.zeros((4, 8), dtype=np.int32)
    bidx[3, 7] = 2
    v = P.light(codes, bidx)
    assert v[0, 0] == P.TEXT_LIGHT and v[3, 7] == 1.0 and v[1, 1] == 0.0


def test_the_crop_glides_to_the_light_and_squashes_no_more_than_it_may():
    take = P.window(50, 190, 48, 7)
    assert take == round(7 * 190 / 48 * P.SQUASH) < 50
    v = np.zeros((50, 190), dtype=np.float32)
    v[44:50] = 1.0                                         # all the light at the bottom (Bars)
    assert P.crop_top(v, take, None) == 50 - take
    assert 0.0 < P.crop_top(v, take, 0.0) < 50 - take, "glides, never jumps"


def test_a_lyric_mode_keeps_its_own_small_drawing():
    from spektr_audio.ui.widget import AudioVisualizer

    viz = AudioVisualizer()
    viz.mode_name = "Lyrics"
    viz._last_frame, viz._last_frame_mode = _dots(10, 40), "Lyrics"
    assert viz.postcard(48, 7, "#101010") is None
    viz.mode_name = viz._last_frame_mode = "Bars"
    viz._paint_palette = lambda: type("P", (), {"hexes": ["#ff0000"] * 32})()
    assert len(viz.postcard(48, 7, "#101010")) == 7
