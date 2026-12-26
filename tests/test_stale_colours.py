"""A drawn picture is numbers into one colour table. Painted with another table it is the wrong colours, or an
IndexError that ends the app: Christmas Tree's table has 170 colours, an animated theme's more than 64, a theme's 64."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from reactivity import _Analyser, _widget  # noqa: E402

from spektr_audio.audio.analysis import Frame  # noqa: E402
from spektr_audio.modes import christmas  # noqa: E402
from spektr_audio.ui import widget as W  # noqa: E402


@pytest.fixture
def rig(monkeypatch):
    clock = [0.0]
    monkeypatch.setattr(W.time, "monotonic", lambda: clock[0])
    viz = _widget(clock)
    viz.analyser = _Analyser()
    viz._fps = 60
    viz.settings.pixels = "text"

    def tick(n=1):
        for _ in range(n):
            clock[0] += 1 / 30
            f = Frame(seq=int(clock[0] * 1000), silent=False)
            f.bands = f.bands_l = f.bands_r = np.full(len(f.bands), 0.7)
            f.onset_seq = f.accent_seq = int(clock[0] * 2)
            viz.analyser.frame = f
            viz._tick()

    def settle(mode, theme="nord"):
        viz.apply_theme(theme, own=False)
        viz.mode_name = mode
        viz._refresh_mode_window()
        tick(40)

    return viz, tick, settle


@pytest.mark.parametrize("morph", ["clean", "classic", "swarm"])
@pytest.mark.parametrize("step", [1, -1])
def test_leaving_the_tree_once_it_has_settled(rig, morph, step):
    """Open Christmas Tree, wait a second, press m: spektr ended."""
    viz, tick, settle = rig
    viz.settings.morph = morph
    settle(W.XMAS_MODE)
    assert viz._last_paint == W.XMAS_THEME and int(viz._last_frame[1].max()) >= 64, "the test needs its own colours"
    viz.cycle_mode(step)
    if viz._frozen_old is not None:
        assert int(viz._frozen_old[1].max()) < len(viz.palette.hexes)
    tick(30)


def test_the_tree_handed_to_a_morph_is_the_tree_in_the_theme(rig):
    viz, _tick, settle = rig
    settle(W.XMAS_MODE)
    level = np.arange(christmas.PAINT_LEVELS)
    for tint in range(len(christmas.PAINT_COLOURS)):
        got = christmas.in_theme(tint * christmas.PAINT_LEVELS + level, viz.palette)
        assert (np.diff(got) >= 0).all() and got[-1] == len(viz.palette.hexes) - 1


def test_the_first_settled_frame_of_the_tree_is_in_its_own_table(rig):
    """The morph's last frame was drawn with the theme's numbers and painted with the tree's table: a flash."""
    viz, tick, settle = rig
    settle("Bars")
    viz.set_mode(W.XMAS_MODE, dissolve=True)
    for _ in range(60):
        tick()
        if viz._dissolve_from is None:
            break
    assert viz._dissolve_from is None and int(viz._last_frame[1].max()) >= 64


@pytest.mark.parametrize("mode, theme, change", [
    (W.XMAS_MODE, "nord", lambda v: v.cycle_mode(1)),
    (W.XMAS_MODE, "nord", lambda v: v.apply_theme("ruby")),
    ("Matrix", "rainbow", lambda v: v.apply_theme("nord")),
    ("Supernova", "rainbow", lambda v: v.apply_theme("nord")),
])
def test_a_repaint_between_the_key_and_the_next_frame(rig, mode, theme, change):
    """Textual paints in that gap (a banner comes up) and the last picture goes back over it."""
    viz, tick, settle = rig
    settle(mode, theme)
    change(viz)
    viz.postcard(48, 9, "#101010")          # the banner's small copy of the picture: must not vouch for it
    viz.ride_along(None)
    viz.postcard(48, 9, "#101010")
    viz.ride_along(None)
    tick(3)
    viz.ride_along(None)
