"""Christmas Tree's own colours: the "christmas" theme, for that mode only (ui/widget.py XMAS_THEME)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from reactivity import _widget  # noqa: E402  the offline widget the reactivity harness drives

from spektr_audio.modes import christmas as X  # noqa: E402
from spektr_audio.ui.widget import XMAS_MODE, XMAS_THEME  # noqa: E402

TABLE = len(X.PAINT_COLOURS) * X.PAINT_LEVELS


def _viz(mode=XMAS_MODE):
    viz = _widget([0.0])
    viz.apply_theme("gruvbox", own=False)
    viz.commit_theme()
    viz.mode_name = mode
    return viz


def test_it_is_offered_only_on_the_tree():
    viz = _viz("Bars")
    assert XMAS_THEME not in viz.theme_names
    assert viz.theme_name == "gruvbox"
    viz.mode_name = XMAS_MODE
    assert viz.theme_names[0] == XMAS_THEME
    assert viz.theme_name == XMAS_THEME                 # on by default


def test_the_tree_paints_from_its_own_table_and_the_others_from_the_theme():
    viz = _viz()
    pal = viz._paint_palette()
    assert len(pal.hexes) == TABLE
    assert pal.hexes == X.paint_table()
    assert viz._own_paint(XMAS_MODE) == XMAS_THEME
    assert viz._own_paint("Bars") == ""
    assert len(viz._paint_palette("Bars").hexes) != TABLE
    viz.mode_name = "Bars"
    assert len(viz._paint_palette().hexes) != TABLE
    assert viz.palette.name == "gruvbox"                # the deck and banners keep the theme


def test_picking_another_theme_on_the_tree_turns_its_colours_off_and_back():
    viz = _viz()
    viz.apply_theme("ruby")
    viz.commit_theme()
    assert viz.settings.christmas_colours is False and viz.theme_name == "ruby"
    viz.apply_theme(XMAS_THEME)
    viz.commit_theme()
    assert viz.settings.christmas_colours is True and viz.theme_name == XMAS_THEME
    assert viz.settings.theme == "ruby"                  # the others keep the one picked


def test_looking_through_themes_then_cancelling_leaves_both_as_they_were():
    viz = _viz()
    viz.preview_theme("ruby")
    assert viz.theme_name == "ruby" and not viz.xmas_showing()
    viz.cancel_theme_preview()
    assert viz.theme_name == XMAS_THEME and viz.settings.theme == "gruvbox"
    assert viz.palette.name == "gruvbox"


def test_looking_at_another_then_picking_christmas_keeps_the_others_theme():
    viz = _viz()
    viz.preview_theme("ruby")
    viz.apply_theme(XMAS_THEME)
    viz.commit_theme()
    assert viz.theme_name == XMAS_THEME
    assert viz.settings.theme == "gruvbox" and viz.palette.name == "gruvbox"


def test_a_theme_picked_on_another_mode_or_by_shuffle_leaves_the_tree_alone():
    viz = _viz("Bars")
    viz.apply_theme("ruby")
    viz.commit_theme()
    viz.mode_name = XMAS_MODE
    assert viz.theme_name == XMAS_THEME
    viz.apply_theme("nord", own=False)                  # shuffle
    viz.commit_theme()
    assert viz.theme_name == XMAS_THEME and viz.settings.theme == "nord"


def test_christmas_cannot_be_applied_off_the_tree():
    viz = _viz("Bars")
    viz.apply_theme(XMAS_THEME)
    assert viz.theme_name == "gruvbox" and viz.settings.christmas_colours is True


def test_a_frame_of_the_tree_points_into_the_table():
    viz = _viz()
    codes, cidx = viz._picture(1)[:2]
    lit = codes != 0x2800
    lit &= codes != 32
    assert lit.any()
    assert int(cidx[lit].max()) < TABLE


def _gpu_frame(paint):
    from dataclasses import replace

    from test_christmas_tree import _ctx

    st = {}
    vals = None
    for k in range(400):                                # grown, lit by the music
        vals = X.christmas_tree_gpu(replace(_ctx(st, k, w=150, h=50), paint=paint))
    return vals, np.frombuffer(st["christmas"]["gpu_bytes"], "<f4")


def test_the_gpu_frame_carries_each_parts_tint_when_asked():
    vals, data = _gpu_frame("christmas")
    assert vals[7] == 1.0
    n_points, n_lines = int(vals[2]), int(vals[3])
    pts = data[:n_points * 4].reshape(-1, 4)
    lines = data[n_points * 4:n_points * 4 + n_lines * 6].reshape(-1, 6)
    lights = np.concatenate([pts[:, 2], lines[:, 2], lines[:, 5]])
    tint = np.floor(lights / X.GPU_TINT_STRIDE)          # as PointsGpu's shaders take it apart
    assert tint.min() >= 0 and tint.max() < len(X.PAINT_COLOURS)
    assert np.array_equal(np.floor(lines[:, 2] / 4.0), np.floor(lines[:, 5] / 4.0))   # a line is one colour
    seen = set(tint.astype(int).tolist())
    assert {X.T_GREEN, X.T_RED, X.T_GOLD, X.T_SNOW} <= seen
    assert len(seen & set(X.GIFT_TINTS)) == len(set(X.GIFT_TINTS))
    # The R8 code each pixel keeps fits a byte and comes back as the table's index.
    level = np.floor(np.clip(lights - tint * 4.0, 0, 1) * 16 + 0.5)
    code = level * 10 + tint
    assert code.max() <= 255
    index = (code % 10) * 17 + code // 10
    assert index.max() < TABLE


def test_the_gpu_frame_without_the_tree_colours_is_as_before():
    vals, data = _gpu_frame("")
    assert vals[7] == 0.0
    n_points = int(vals[2])
    assert data[:n_points * 4].reshape(-1, 4)[:, 2].max() < X.GPU_TINT_STRIDE
