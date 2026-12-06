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


def _lit(card):
    """A braille card's dots, (4 h, 2 w), as booleans."""
    bits = np.clip(np.asarray(card) - BLANK, 0, 255)
    return P._BITS[bits].transpose(0, 2, 1, 3).reshape(card.shape[0] * 4, card.shape[1] * 2) > 0


@pytest.mark.parametrize("scale", [1, 2, 4])
def test_a_postcard_always_fits_the_card_whatever_the_detail(scale):
    """Before, a postcard drew the mode again at 48 x 7: eleven modes could not and fell to the name card."""
    codes, cidx = _dots(50 * scale, 190 * scale, lit_rows=range(0, 50 * scale, 3), lit_cols=slice(None))
    card, colour = P.thumbnail(codes, cidx, None, 48, 7)
    assert card.shape == colour.shape == (7, 48)
    rows = P.to_text(card, colour, ["#000000"] * 4 + ["#ff0000"] * 4, "#101010")
    assert len(rows) == 7 and all(r.cell_len == 48 for r in rows)


def test_light_lands_where_it_is_on_screen():
    codes, cidx = _dots(50, 190, lit_rows=range(40, 50), lit_cols=slice(0, 40))     # bottom left block
    seen = P.remember(P.light(codes))
    card, _ = P.thumbnail(codes, cidx, None, 48, 7, P.frame(50, 190, 48, 7, seen))
    dots = _lit(card)
    assert dots[-6:, :12].mean() > 0.9 and not dots[:4, :].any()


def test_a_thin_line_stays_a_thin_unbroken_line():
    """2026-12-07, the user: "blurry and all the detail is gone". Half blocks summed a one dot line
    into a smear two pixels tall, or lost it; braille keeps it one card dot thin, end to end."""
    codes = np.full((50, 190), BLANK, dtype=np.int32)
    codes[20, :] = BLANK + 0x01                            # one row of dots, the cell's top left
    codes[20, :] |= 0x08                                   # and top right: an unbroken line
    card, _ = P.thumbnail(codes, np.full_like(codes, 5), None, 52, 13, (0, 0, 50, 190))
    dots = _lit(card)
    hit = np.flatnonzero(dots.any(axis=1))
    assert len(hit) == 1, "one card dot thin"
    assert dots[hit[0]].all(), "unbroken end to end"


def test_thin_stipple_stays_thin_dots_not_dashes():
    """A blue-noise stipple (Night Train's hills) must not turn into rows of dashes, nor go solid."""
    from spektr_audio.bluenoise import mask

    rank = mask(64)
    field = np.tile(rank, (4, 12))[:200, :380] < 0.12                     # 12 % of the dots lit
    bits = np.zeros((50, 190), dtype=np.int32)
    for bit, (r, c) in enumerate(((0, 0), (1, 0), (2, 0), (0, 1), (1, 1), (2, 1), (3, 0), (3, 1))):
        bits |= field[r::4, c::2].astype(np.int32) << bit
    card, _ = P.thumbnail(BLANK + bits, np.full_like(bits, 5), None, 52, 13, (0, 0, 50, 190))
    dots = _lit(card)
    assert 0.08 < dots.mean() < 0.5, "neither gone nor solid"
    runs = dots[:, 3:] & dots[:, 2:-1] & dots[:, 1:-2] & dots[:, :-3]
    assert runs.mean() < 0.02, "no dashes"


def test_a_painted_background_stays_solid():
    codes = np.full((50, 190), ord(" "), dtype=np.int32)
    bidx = np.full((50, 190), 7, dtype=np.int32)
    card, colour = P.thumbnail(codes, np.zeros_like(codes), bidx, 52, 13)
    assert (card == P.BLOCK).all() and (colour // P.LEVELS == 7).all()


def test_text_and_painted_backgrounds_count_as_light():
    codes = np.full((4, 8), ord(" "), dtype=np.int32)
    codes[0, 0] = ord("█")
    bidx = np.zeros((4, 8), dtype=np.int32)
    bidx[3, 7] = 2
    v = P.light(codes, bidx)
    assert v[0, 0] == P.TEXT_LIGHT and v[3, 7] == 1.0 and v[1, 1] == 0.0


def test_the_frame_glides_to_the_light_and_squashes_no_more_than_it_may():
    top, left, ry, rx = P.frame(50, 190, 48, 7)
    assert rx == 190 and ry == pytest.approx(7 * 190 / 48 * P.SQUASH) and ry < 50 and top == 0
    v = np.zeros((50, 190), dtype=np.float32)
    v[44:50] = 1.0                                         # all the light at the bottom (Bars)
    seen = P.remember(v)
    box = P.frame(50, 190, 48, 7, seen)
    assert box[0] + box[2] == pytest.approx(50)
    glided = P.frame(50, 190, 48, 7, seen, (0.0, 0.0, 50.0, 190.0))
    assert 0.0 < glided[0] < box[0], "glides, never jumps"


def test_a_small_face_is_closed_in_on_and_a_corner_label_does_not_stop_it():
    """JP Panel draws one strip of boxes across the middle: the card closes in on it, up to ZOOM."""
    v = np.zeros((50, 190), dtype=np.float32)
    v[22:30, 60:130] = 1.0
    v[0, 0:8] = P.TEXT_LIGHT                               # a label in the corner
    top, left, ry, rx = P.frame(50, 190, 52, 12, P.remember(v))
    assert rx == pytest.approx(190 / P.ZOOM) and 50 < left + rx / 2 < 140 and top < 22 and top + ry > 30


def test_the_frame_remembers_where_the_picture_was():
    v = np.zeros((50, 190), dtype=np.float32)
    v[:, :] = 1.0
    seen = P.remember(v)
    quiet = np.zeros_like(v)
    quiet[20:30, 80:110] = 1.0                             # a quiet frame: only the middle lit
    seen = P.remember(quiet, seen)
    assert P.frame(50, 190, 52, 12, seen)[3] == 190, "one quiet frame does not zoom in"


def test_a_lyric_mode_keeps_its_own_small_drawing():
    from spektr_audio.ui.widget import AudioVisualizer

    viz = AudioVisualizer()
    viz.mode_name = "Lyrics"
    viz._last_frame, viz._last_frame_mode = _dots(10, 40), "Lyrics"
    assert viz.postcard(48, 7, "#101010") is None
    viz.mode_name = viz._last_frame_mode = "Bars"
    viz._paint_palette = lambda: type("P", (), {"hexes": ["#ff0000"] * 32})()
    assert len(viz.postcard(48, 7, "#101010")) == 7


def test_the_postcard_takes_the_rows_the_screen_shape_asks():
    """2026-12-07: "use the available space". At 190 x 50 a 52 wide card gets 12 rows, not 7: the
    screen's shape asks 14, a quarter of the window is 12."""
    from spektr_audio.ui import banner

    lo, hi = banner.POSTCARD_ROWS
    b = banner.Banner.__new__(banner.Banner)
    size = type("S", (), {"width": 190, "height": 50})()
    app = type("A", (), {"size": size, "viz": type("V", (), {"size": size})()})()
    type(b).app = property(lambda self: app)
    try:
        assert b._postcard_rows(52) == 50 // 4                    # never past a quarter of the window
        assert b._postcard_rows(30) == round(30 * 50 / 190)       # the screen's own shape
        size.width, size.height = 190, 4
        assert b._postcard_rows(52) == lo
    finally:
        del type(b).app


def test_a_screen_of_unlit_pads_is_not_a_solid_card():
    """2026-12-07, the user: the JP postcards were broken. JP Bars fills the screen with `·` unlit
    pads and `▆` LEDs; each glyph counted as a cell 60 % lit, so the card went solid. Glyphs now
    light the dots of their own shape; pads, which shrunk turn to noise, are a faint even grid."""
    codes = np.full((50, 190), ord("·"), dtype=np.int32)
    cidx = np.full((50, 190), 0, dtype=np.int32)              # the dim end of the ramp
    codes[10:50, 90:100] = ord("▆")                           # one lit LED ladder
    cidx[10:50, 90:100] = 7
    card, _ = P.thumbnail(codes, cidx, None, 52, 13, (0, 0, 50, 190))
    dots = _lit(card)
    assert (card[:, :20] == BLANK + 0x04).all(), "the unlit pads: one faint dot a cell, no more"
    col = slice(round(90 / 190 * 104), round(100 / 190 * 104))
    assert dots[4 * 4:, col].mean() > 0.8, "the ladder is there, solid"


def test_pads_are_a_faint_even_grid_not_noise():
    """LED Wall's unlit `░` squares: one dim dot a card cell, in the same spot, nothing else."""
    codes = np.full((50, 190), ord("░"), dtype=np.int32)
    card, colour = P.thumbnail(codes, np.full_like(codes, 3), None, 52, 12, (0, 0, 50, 190))
    assert (card == BLANK + 0x04).all(), "the same single dot in every cell"
    assert (colour % P.LEVELS == 1).all(), "at the dimmest level"
