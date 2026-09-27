"""The compiled run joiner writes exactly what the Python writer writes."""
import numpy as np
import pytest

from spektr_audio.palette import BUILTIN, Palette
from spektr_audio.render import direct

pytestmark = pytest.mark.skipif(direct._assemble is None, reason="C extension not built")

GLYPHS = np.array([0x20, 0x2580, 0x2588, 0x2847, 0x28FF, 0x41, 0x1FB00], np.int32)


def _frame(rng, w, h, pair):
    codes = rng.choice(GLYPHS, (h, w)).astype(np.int32)
    cidx = rng.integers(0, 64, (h, w)).astype(np.int32)
    bidx = rng.integers(0, 64, (h, w)).astype(np.int32) if pair else None
    return codes, cidx, bidx


def _both(monkeypatch, frames, palette, x=0, y=0):
    outs = []
    for accel in (True, False):
        if not accel:
            monkeypatch.setattr(direct, "_assemble", None)
        screen = direct.Screen(0, 0, x=x, y=y)
        outs.append([screen.frame(c, i, b, palette) for c, i, b in frames])
    monkeypatch.undo()
    return outs


@pytest.mark.parametrize("pair", [False, True])
def test_the_c_writer_matches_the_python_writer(monkeypatch, pair):
    rng = np.random.default_rng(7)
    palette = Palette(BUILTIN["gruvbox"])
    first = _frame(rng, 120, 30, pair)
    changed = tuple(a.copy() if a is not None else None for a in first)
    changed[1][5:9, 10:70] = (changed[1][5:9, 10:70] + 3) % 64
    changed[0][20, :] = 0x2588
    fast, slow = _both(monkeypatch, [first, changed, changed], palette, x=3, y=2)
    assert fast == slow
    assert fast[0] and fast[1] and fast[2] == ""
