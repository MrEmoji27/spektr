"""The swarm morph: half the old picture's dots fly into the new one, which draws in around them."""
from __future__ import annotations

import numpy as np

from spektr_audio import dissolve
from spektr_audio.render import BRAILLE_BASE, SPACE, pack_braille

ROWS, COLS = 24, 60


def _picture(mask: np.ndarray, colour: int) -> tuple:
    codes = pack_braille(np.ascontiguousarray(mask))
    return codes, np.full(codes.shape, colour, dtype=np.int32)


def _blob(cy: float, cx: float, r: float) -> np.ndarray:
    y, x = np.mgrid[0:ROWS * 4, 0:COLS * 2]
    return (y - cy) ** 2 + ((x - cx) * 0.5) ** 2 < r * r


def _dots(frame) -> np.ndarray:
    return dissolve._braille_dots(frame[0])


OLD = _picture(_blob(80, 20, 12), 10)       # low on the left
NEW = _picture(_blob(16, 100, 10), 50)      # high on the right


def test_it_starts_as_the_old_picture_and_ends_as_the_new():
    sw = dissolve.Swarm(OLD)
    start = sw.frame(NEW, 0.0)
    assert (_dots(start) == _dots(OLD)).all()
    end = sw.frame(NEW, 1.0)
    assert end is NEW


def test_the_dots_travel_from_the_old_place_to_the_new():
    sw = dissolve.Swarm(OLD)
    ys, xs = [], []
    for p in (0.0, 0.3, 0.6, 0.85):
        d = _dots(sw.frame(NEW, p))
        y, x = np.nonzero(d)
        ys.append(y.mean())
        xs.append(x.mean())
    assert xs == sorted(xs), xs          # left to right
    assert ys == sorted(ys, reverse=True), ys  # bottom to top


def test_about_half_the_old_dots_fly():
    sw = dissolve.Swarm(OLD)
    share = sw.sx.size / _dots(OLD).sum()
    assert 0.4 < share < 0.6


def test_the_colour_goes_from_old_to_new_on_the_way():
    sw = dissolve.Swarm(OLD)
    mid = sw.frame(NEW, 0.5)
    lit = mid[0] != BRAILLE_BASE
    seen = set(np.unique(mid[1][lit]).tolist())
    assert any(10 < c < 50 for c in seen), seen


def test_only_dot_pictures_swarm():
    text = (np.full((ROWS, COLS), SPACE, dtype=np.int32), np.zeros((ROWS, COLS), dtype=np.int32))
    text[0][3, 4] = ord("A")
    assert dissolve.Swarm.usable(OLD, NEW)
    assert not dissolve.Swarm.usable(text, NEW)
    assert not dissolve.Swarm.usable(OLD, text)
    assert not dissolve.Swarm.usable(None, NEW)


def test_a_silent_new_mode_lets_the_fliers_go():
    empty = (np.full((ROWS, COLS), BRAILLE_BASE, dtype=np.int32), np.zeros((ROWS, COLS), dtype=np.int32))
    sw = dissolve.Swarm(OLD)
    assert _dots(sw.frame(empty, 0.95)).sum() == 0


def test_the_old_mode_is_not_drawn_during_a_swarm(monkeypatch):
    """The point of it: a switch costs one mode's frame. The clean morph draws both."""
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from reactivity import _widget  # the test widget the reactivity harness drives

    now = [0.0]
    viz = _widget(now)
    viz.settings.morph = "swarm"
    drawn = []
    real = viz._outgoing
    monkeypatch.setattr(viz, "_outgoing", lambda *a, **k: drawn.append(1) or real(*a, **k))
    viz.mode_name = "Flame"
    for i in range(10):
        now[0] = i / 60
        viz._tick()
    viz.set_mode("Pulse", dissolve=True)
    for i in range(10, 40):
        now[0] = i / 60
        viz._tick()
    used = getattr(viz, "_swarm", None) is not None
    assert used and not drawn, (used, len(drawn))
