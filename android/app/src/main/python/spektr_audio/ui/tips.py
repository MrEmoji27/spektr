"""Tips: now and then a short line of advice drifts through the empty end of the footer.

The first version was a two-row amber LED board over the picture, and the user found it big,
loud and out of place. This one is the opposite: one line, in the space right of the footer's
keys that holds nothing, in the footer's own background and a muted shade of the theme's text,
fading in at the right edge and out at the left. It covers no picture. When the footer is hidden,
or the window is too narrow to leave room, no tip shows at all.

Which tip comes is chosen from what this user has not tried yet ("try the glow" only while it is
off, in a terminal that has one), and a tip is not shown twice until every other has been. Off
in settings (c), tips; on by default.
"""

from __future__ import annotations

import random
import time
from typing import Callable

from rich.color import Color
from rich.style import Style
from rich.text import Text
from textual.widgets import Static

#: Cells a second the text drifts: slow enough to read without following it.
SPEED = 8.0
FIRST_AFTER_S = 90.0
GAP_S = (240.0, 420.0)
#: The narrowest window worth scrolling a tip through; with less room there is no tip.
MIN_WIDTH = 22
MAX_WIDTH = 44
#: Cells at each end of the window over which the text fades in and out.
EDGE = 6
#: How far the text sits from the theme's own text colour toward the background: muted, not loud.
MUTE = 0.45


def _mix(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> str:
    """``a`` moved ``t`` of the way to ``b``, as a hex colour."""
    r, g, bl = (int(round(x + (y - x) * t)) for x, y in zip(a, b))
    return f"#{r:02x}{g:02x}{bl:02x}"


def _rgb(hex_or_color) -> tuple[int, int, int]:
    if hex_or_color is None:
        return (0, 0, 0)
    c = Color.parse(hex_or_color) if isinstance(hex_or_color, str) else hex_or_color
    t = c.get_truecolor()
    return (t.red, t.green, t.blue)


def line(text: str, offset: float, width: int, fg="#ffffff", bg="#000000") -> Text:
    """The window ``width`` cells wide, ``text`` drifted ``offset`` cells in from its right edge.

    Each character is the theme's text colour muted toward ``bg``, and fades the rest of the way
    to ``bg`` near either end of the window, so the line appears and leaves without an edge."""
    fg_rgb, bg_rgb = _rgb(fg), _rgb(bg)
    out = Text()
    start = int(round(width - offset))
    for x in range(width):
        i = x - start
        ch = text[i] if 0 <= i < len(text) else " "
        if ch == " ":
            out.append(" ")
            continue
        near = min(x + 1, width - x) / EDGE
        fade = max(0.0, min(1.0, near))
        out.append(ch, Style(color=_mix(bg_rgb, fg_rgb, fade * (1.0 - MUTE))))
    return out


class TipBoard(Static):
    """The tip's window at the right end of the footer. Hidden until ``run``; hides itself after."""

    DEFAULT_CSS = """
    TipBoard { layer: banners; dock: bottom; height: 1; width: 30; display: none; }
    """

    def __init__(self) -> None:
        super().__init__("")
        self._t0 = 0.0
        self._timer = None
        self._width = 30
        self._fg = "#ffffff"
        self._bg = "#000000"
        self.text = ""
        self.running = False

    @property
    def showing(self) -> bool:
        return self.running

    def run(self, text: str, x: int, width: int, fg, bg) -> None:
        """Drift ``text`` through a window ``width`` cells wide starting at column ``x``."""
        self.text = text
        self._width = width
        self._fg, self._bg = fg, bg
        self.styles.width = width
        self.styles.offset = (x, 0)
        self.styles.background = bg
        self._t0 = time.monotonic()
        self.running = True
        self.display = True
        if self._timer is None:
            self._timer = self.set_interval(1 / 20, self._step)
        self._step()

    def stop(self) -> None:
        self.running = False
        self.display = False
        if self._timer is not None:
            self._timer.stop()
            self._timer = None

    def _step(self) -> None:
        if not self.running:
            return
        moved = (time.monotonic() - self._t0) * SPEED
        if moved > self._width + len(self.text):
            self.stop()
            return
        self.update(line(self.text, moved, self._width, self._fg, self._bg))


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
    ("glide", "Press C and set motion to glide: bars that pop and float down.",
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
