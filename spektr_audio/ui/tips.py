"""Tips: now and then a line of advice scrolls across the foot of the picture, like the moving
LED boards of 80s and 90s shop windows.

Amber LEDs on a dim grid of unlit ones. Each LED is one braille dot, so the board is two rows of
cells, eight dots tall, and the letters are Lyric Line's 3x5 pixel font. The text enters at the
right edge, runs out at the left, and the board goes. One pass, then nothing for minutes.

Which tip comes is chosen from what this user has not tried yet ("try the glow" only while it is
off, in a terminal that has one), and a tip is not shown twice until every other has been. Off
in settings (c), tips; on by default.
"""

from __future__ import annotations

import random
import time
from typing import Callable

import numpy as np
from rich.style import Style
from rich.text import Text
from textual.widgets import Static

from ..modes.lyric_line import _GLYPHS
from ..render import pack_braille

#: LEDs a second the text moves. 30 is a shop sign: readable at a glance, never a blur.
SPEED = 30.0
FIRST_AFTER_S = 90.0
GAP_S = (240.0, 420.0)
LIT = Style(color="#ffb000", bold=True)
UNLIT = Style(color="#3a2608")
#: The 5-dot letters sit on dot rows 1..5 of the board's 8.
_TOP = 1


def _bitmap(text: str) -> np.ndarray:
    """``text`` as LEDs, (8, n): 3 dots a letter, 1 between letters, 3 for a space."""
    cols: list[np.ndarray] = []
    for ch in text.upper():
        glyph = _GLYPHS.get(ch)
        if glyph is None or ch == " ":
            cols.append(np.zeros((8, 3), bool))
            continue
        g = np.zeros((8, len(glyph[0])), bool)
        for r, row in enumerate(glyph):
            g[_TOP + r] = [c == "#" for c in row]
        cols += [g, np.zeros((8, 1), bool)]
    return np.hstack(cols) if cols else np.zeros((8, 1), bool)


def board(bitmap: np.ndarray, offset: float, width: int) -> Text:
    """The two rows of cells ``width`` wide, the text ``offset`` LEDs in from the right edge."""
    dots = np.zeros((8, width * 2), bool)
    start = int(round(width * 2 - offset))
    a, b = max(0, start), min(width * 2, start + bitmap.shape[1])
    if b > a:
        dots[:, a:b] = bitmap[:, a - start:b - start]
    codes = pack_braille(dots)
    out = Text()
    for i, row in enumerate(codes):
        for code in row:
            if code == 0x2800:
                out.append("⣿", UNLIT)
            else:
                out.append(chr(int(code)), LIT)
        if i == 0:
            out.append("\n")
    return out


class TipBoard(Static):
    """The scrolling board. Hidden until ``run(text)``; hides itself when the text has passed."""

    DEFAULT_CSS = """
    TipBoard { layer: overlay; dock: bottom; height: 2; width: 100%; display: none;
               background: #000000; }
    """

    def __init__(self) -> None:
        super().__init__("")
        self._bits: np.ndarray | None = None
        self._t0 = 0.0
        self._timer = None
        self.text = ""

    @property
    def showing(self) -> bool:
        return self._bits is not None

    def run(self, text: str) -> None:
        self.text = text
        self._bits = _bitmap("   " + text + "   ")
        self._t0 = time.monotonic()
        self.display = True
        if self._timer is None:
            self._timer = self.set_interval(1 / 30, self._step)
        self._step()

    def stop(self) -> None:
        self._bits = None
        self.display = False
        if self._timer is not None:
            self._timer.stop()
            self._timer = None

    def _step(self) -> None:
        if self._bits is None:
            return
        width = max(1, self.size.width or (self.app.size.width if self.app else 80))
        moved = (time.monotonic() - self._t0) * SPEED
        if moved > width * 2 + self._bits.shape[1]:
            self.stop()
            return
        self.update(board(self._bits, moved, width))


# ── which tip ────────────────────────────────────────────────────────────────

#: (key, text, when it is worth saying). The test gets the app; anything it cannot read is no.
Tip = tuple[str, str, Callable[[object], bool]]


def _glow_off(app) -> bool:
    from .. import glow

    return glow.state() == "off"


TIPS: list[Tip] = [
    ("glow", "Try the glow: press C, then glow. The terminal lights the picture.",
     lambda app: not app.settings.glow and _glow_off(app)),
    ("trails", "Star Trails with the glow on looks like a long exposure. Best on an OLED.",
     lambda app: app.viz.mode_name != "Star Trails"),
    ("shuffle", "Press S to shuffle: a new mode now and then, all by itself.",
     lambda app: not app.settings.shuffle),
    ("lyrics", "Lyrics: press C and turn on lyrics lookup, then pick Lyric Line.",
     lambda app: not app.settings.lyrics_lookup),
    ("glide", "Press C and set motion to glide: bars that swell and settle.",
     lambda app: app.settings.motion != "glide"),
    ("eco", "Keep eco on auto: it eases off on battery and you will not see it.",
     lambda app: app.settings.eco == "auto"),
    ("loadout", "Press L to keep only the modes you like.", lambda app: not app.settings.loadout),
    ("themes", "Press T for new colours. Shift T flips to the next one.", lambda app: True),
    ("help", "Press H for the guide: what to try first, every key, what things are.", lambda app: True),
    ("doctor", "Something looks off? Run spektr --doctor in a terminal.", lambda app: True),
]


class TipPicker:
    """The next tip worth saying; each once before any comes round again."""

    def __init__(self, tips: list[Tip] | None = None, rng: random.Random | None = None):
        self.tips = list(TIPS if tips is None else tips)
        self.seen: set[str] = set()
        self.rng = rng or random.Random()

    def next(self, app) -> str | None:
        def worth(tip: Tip) -> bool:
            try:
                return bool(tip[2](app))
            except Exception:  # noqa: BLE001
                return False

        fresh = [t for t in self.tips if t[0] not in self.seen and worth(t)]
        if not fresh:
            self.seen.clear()
            fresh = [t for t in self.tips if worth(t)]
        if not fresh:
            return None
        tip = self.rng.choice(fresh)
        self.seen.add(tip[0])
        return tip[1]
