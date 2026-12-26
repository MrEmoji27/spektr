"""A window squeezed to almost nothing (a tiling window manager, a tmux pane) must not end the app."""
import asyncio
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from spektr_audio import config  # noqa: E402


@pytest.mark.parametrize("key", ["l", "c", "h", "v", "t"])
def test_a_panel_open_in_a_window_a_few_columns_wide(tmp_path, key):
    """The list had no columns left: ValueError while it was laid out, KeyError on page up."""
    from spektr_audio.app import Spektr

    async def run() -> None:
        app = Spektr(settings=config.Settings(fps=15, splash=False), config_dir=tmp_path)
        async with app.run_test(size=(100, 34)) as pilot:
            await pilot.pause(0.05)
            await pilot.press(key)
            for size in ((6, 10), (3, 10), (1, 1), (60, 2)):
                await pilot.resize_terminal(*size)
                await pilot.pause(0.05)
                await pilot.press("pagedown", "pageup", "down", "end", "home")
            await pilot.resize_terminal(100, 34)
            await pilot.pause(0.05)
            assert app._overlay is not None

    asyncio.run(run())


@pytest.mark.parametrize("w, h", [(6, 50), (3, 40), (10, 80), (1, 1)])
def test_twin_storms_in_a_tall_narrow_window(w, h):
    from reactivity import _Analyser, _widget
    from textual.geometry import Region, Size

    from spektr_audio.audio.analysis import Frame

    viz = _widget([0.0])
    type(viz).size = property(lambda self: Size(w, h))
    type(viz)._direct_region = lambda self: Region(0, 0, w, h)
    viz.analyser, viz.mode_name = _Analyser(), "Twin Storms"
    viz._refresh_mode_window()
    viz.analyser.frame = Frame(seq=1, silent=False, bands=np.full(len(Frame().bands), 0.6))
    for _ in range(3):
        viz._tick()
    assert not viz.quarantine.errors


@pytest.mark.parametrize("how", ["sixel", "kitty"])
def test_pixels_with_no_row_left_for_the_picture(how):
    from reactivity import _widget
    from textual.geometry import Region

    from spektr_audio.termcaps import TermCaps

    viz = _widget([0.0])
    viz.settings.pixels = how
    viz.app.termcaps = TermCaps(cell_px=(10, 20), sixel=how == "sixel", kitty="text" if how == "kitty" else None)
    empty = np.zeros((0, 40), dtype=np.int32)
    assert viz._paint_sixel(Region(0, 0, 40, 0), empty, empty) is False
