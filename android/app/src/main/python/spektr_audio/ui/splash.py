"""The startup screen: spektr's name in the theme, filled by the music, while the audio opens."""
from __future__ import annotations

import time
from functools import lru_cache

import numpy as np
from rich.console import Group
from rich.style import Style
from rich.text import Text
from textual import events
from textual.widget import Widget

from .. import __version__, fonts
from ..analysis import resample_bands
from ..render.palette import _luminance, mix

FONTS = ("ansi-shadow", "elite", "rubifont", "pagga")
TAGLINE = "system audio, drawn in the terminal"
MIN_S = 0.9
MAX_S = 2.5
BUILD_S = 0.45
FADE_S = 0.25
FPS = 60
SPINNER = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
LEVELS = " ▁▂▃▄▅▆▇█"


@lru_cache(maxsize=16)
def art(max_w: int, max_h: int) -> np.ndarray:
    """``spektr`` in the biggest font that fits, as a grid of code points."""
    for key in FONTS:
        font = fonts.load(key)
        line = fonts.prepare("spektr", font) if font is not None else None
        got = fonts.render(key, line) if line else None
        if got is not None and got.width <= max_w and got.height <= max_h:
            return got.chars.astype(np.int64)
    word = "s p e k t r" if max_w >= 11 else "spektr"[:max(1, max_w)]
    return np.array([[ord(c) for c in word]], dtype=np.int64)


@lru_cache(maxsize=256)
def _style(colour: str) -> Style:
    return Style(color=colour)


class Splash(Widget):
    """Covers the screen for about a second at start; goes when the audio flows, or on any key."""

    DEFAULT_CSS = """
    Splash {
        layer: overlay;
        width: 100%;
        height: 100%;
        background: $background;
        content-align: center middle;
    }
    """

    def __init__(self) -> None:
        super().__init__(id="splash")
        self.born = time.monotonic()
        self.leaving_at: float | None = None
        self.gone = False

    def on_mount(self) -> None:
        self.born = time.monotonic()
        self._timer = self.set_interval(1 / FPS, self._tick)

    def _viz(self):
        try:
            return self.app.viz
        except Exception:  # noqa: BLE001 — the visualiser is not mounted yet
            return None

    def ready(self) -> bool:
        viz = self._viz()
        ring = getattr(getattr(viz, "capture", None), "ring", None)
        return bool(getattr(ring, "written", 0))

    def leave(self) -> None:
        """Start the fade; the screen underneath is already live."""
        if self.leaving_at is None:
            self.leaving_at = time.monotonic()

    def _tick(self) -> None:
        now = time.monotonic()
        age = now - self.born
        if self.leaving_at is None and (age >= MAX_S or (age >= MIN_S and self.ready())):
            self.leave()
        if self.leaving_at is not None:
            fade = (now - self.leaving_at) / FADE_S
            if fade >= 1.0:
                self._finish()
                return
            self.styles.opacity = 1.0 - fade
        self.refresh()

    def _finish(self) -> None:
        if self.gone:
            return
        self.gone = True
        self._timer.stop()
        self.remove()

    def on_click(self, event: events.Click) -> None:
        event.stop()
        self.leave()

    def render(self):
        w, h = max(1, self.size.width), max(1, self.size.height)
        viz = self._viz()
        palette = getattr(viz, "palette", None)
        theme = getattr(palette, "theme", None)
        bg = getattr(theme, "bg", None) or "#000000"
        fg = getattr(theme, "fg", None) or "#e0e0e0"
        age = time.monotonic() - self.born
        grid = art(max(1, w - 4), max(1, h - 6))
        gh, gw = grid.shape
        bands = getattr(getattr(viz, "_spring", None), "x", None)
        if bands is not None and len(bands) and float(np.max(bands)) > 0.01:
            levels = np.clip(resample_bands(np.asarray(bands, dtype=np.float64), gw), 0.0, 1.0)
        else:
            x = np.arange(gw)
            levels = 0.35 + 0.3 * np.sin(x * 0.35 - age * 6.0)
        sweep = gw * min(1.0, age / BUILD_S)
        dim = mix(bg, fg, 0.45 if _luminance(bg) > 0.4 else 0.3)
        hexes = getattr(palette, "hexes", None)
        rows = []
        for y in range(gh):
            row = Text(no_wrap=True, overflow="crop")
            lift = (gh - y) / gh
            for x in range(gw):
                ch = int(grid[y, x])
                if ch == 32 or x > sweep:
                    row.append(" ")
                    continue
                head = abs(x - sweep) < 1.5 and sweep < gw
                lit = levels[x] >= lift - 0.5 / gh
                if hexes and (lit or head):
                    level = 1.0 if head else 0.35 + 0.65 * float(levels[x])
                    colour = hexes[palette.index(level)]
                else:
                    colour = dim
                row.append(chr(ch), _style(colour))
            rows.append(row)
        meter = Text(no_wrap=True, overflow="crop")
        if hexes:
            for v in levels:
                meter.append(LEVELS[int(round(float(np.clip(v, 0, 1)) * 8))], _style(hexes[palette.index(0.3 + 0.7 * float(v))]))
        rows.append(meter)
        rows.append(Text(""))
        rows.append(Text(TAGLINE[:w], style=_style(mix(bg, fg, 0.7)), justify="center"))
        cap = getattr(viz, "capture", None)
        source = getattr(cap, "label", "") or getattr(cap, "status", "") or "starting capture…"
        state = "listening" if self.ready() else SPINNER[int(age * 12) % len(SPINNER)] + " " + source
        rows.append(Text(f"v{__version__} · {state}"[:w], style=_style(mix(bg, fg, 0.55)), justify="center"))
        return Group(*[r if r.justify == "center" else _centre(r, w) for r in rows])


def _centre(row: Text, width: int) -> Text:
    pad = max(0, (width - row.cell_len) // 2)
    return Text(" " * pad) + row if pad else row
