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
MIN_S = 1.15         # shown at least this long after the sweep starts, on the splash's own clock
MAX_S = 2.5          # never longer than this, in real time
BUILD_S = 0.7        # the sweep fills the name with the music
GLINT_AT = 0.72      # then one bright glint runs across it, from here
GLINT_S = 0.35       # for this long
TRAIL = 4.0          # columns of afterglow behind the sweep's head
PULSE_S = 0.12       # a beat lights the letters up, and the light dies this fast
HOLD_MAX_S = 0.8     # the sweep waits for the audio to open, but never longer than this, real time
BLEND_S = 0.3        # the idle wave hands over to the music this smoothly
EXIT_S = 0.08         # the picture draws under the still splash this long, then the cut
STEP_MAX_S = 0.05    # the most the splash's clock moves in one tick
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


@lru_cache(maxsize=4096)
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
        self.clock = 0.0
        self._last = self.born
        self.leaving_at: float | None = None
        self.build_from: float | None = None   # the clock when the sweep started
        self.live_from: float | None = None    # the clock when the music first showed
        self.pulse = 0.0                       # 1 on a beat, dying away
        self._onset_seq: int | None = None
        self.gone = False

    def on_mount(self) -> None:
        self.born = self._last = time.monotonic()
        self.clock = 0.0
        self._timer = self.set_interval(1 / FPS, self._tick)

    @property
    def covers(self) -> bool:
        """The whole screen is behind it: nothing underneath needs drawing yet."""
        return not self.gone and self.leaving_at is None

    def _viz(self):
        try:
            return self.app.viz
        except Exception:  # noqa: BLE001 — the visualiser is not mounted yet
            return None

    def opened(self) -> bool:
        """The audio devices are open: the 0.4 s stall that comes with opening them is over."""
        cap = getattr(self._viz(), "capture", None)
        return bool(getattr(cap, "_running", False) or getattr(cap, "stop_asked", False))

    def ready(self) -> bool:
        viz = self._viz()
        ring = getattr(getattr(viz, "capture", None), "ring", None)
        return bool(getattr(ring, "written", 0))

    def leave(self) -> None:
        """Start the exit; the screen underneath starts drawing now."""
        if self.leaving_at is None:
            self.leaving_at = self.clock

    def _tick(self) -> None:
        now = time.monotonic()
        # The splash runs on its own clock: real time, minus stalls. Opening the audio devices
        # holds this thread for about 0.4 s right after the first frame (COM, on the main thread
        # on purpose: see capture.md); on the wall clock the sweep was over before the second
        # frame. Each tick moves the clock by the real gap, but never more than STEP_MAX_S, so a
        # stall (or startup work between ticks) slows the sweep for a frame instead of jumping it.
        # The cap was 1/30 s once: below 30 ticks a second the sweep went slow motion, a lag.
        step = min(STEP_MAX_S, max(0.0, now - self._last))
        self.clock += step
        self._last = now
        self._hear_beat(step)
        # The sweep starts after the stall, not before it: started first, it ran 0.05 s, froze for
        # the 0.45 s the devices took to open, then went on. That freeze was the stutter.
        # And after the first sound arrives (``ready``, ~0.1 s after the devices open): in between,
        # the analyser catches up on its backlog and the first sweep frames came late (26-55 ms).
        if self.build_from is None and ((self.opened() and self.ready()) or now - self.born >= HOLD_MAX_S):
            self.build_from = self.clock
        built = self.clock - self.build_from if self.build_from is not None else 0.0
        if self.leaving_at is None and (now - self.born >= MAX_S or (built >= MIN_S and self.ready())):
            self.leave()
        if self.leaving_at is not None:
            t = (self.clock - self.leaving_at) / EXIT_S
            if t >= 1.0:
                self._finish()
                return
            # No exit animation: the splash stays still a moment while the picture starts drawing
            # under it, then it is cut away. (A fade blends toward the flat background, not the
            # picture; a swipe was a gimmick.)
            return
        self.refresh()

    def _hear_beat(self, dt: float) -> None:
        self.pulse *= float(np.exp(-dt / PULSE_S))
        frame = getattr(self._viz(), "_frame_data", None)
        seq = getattr(frame, "onset_seq", None)
        if seq is None:
            return
        if self._onset_seq is not None and seq != self._onset_seq:
            self.pulse = 1.0
        self._onset_seq = seq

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
        age = self.clock
        grid = art(max(1, w - 4), max(1, h - 6))
        gh, gw = grid.shape
        levels = 0.35 + 0.3 * np.sin(np.arange(gw) * 0.35 - age * 6.0)
        bands = getattr(getattr(viz, "_spring", None), "x", None)
        if bands is not None and len(bands):
            if self.live_from is None and float(np.max(bands)) > 0.01:
                self.live_from = age
            if self.live_from is not None:
                # Once the music shows it stays, and it takes over from the idle wave smoothly: a
                # hard switch dropped the graph to the springs' first, near-zero frame.
                music = np.clip(resample_bands(np.asarray(bands, dtype=np.float64), gw), 0.0, 1.0)
                k = min(1.0, (age - self.live_from) / BLEND_S)
                levels = levels + (music - levels) * k
        built = age - self.build_from if self.build_from is not None else -1.0
        # The sweep eases in and out (smoothstep): it gathers speed, crosses, and lands soft.
        # Waiting (built < 0) it sits off the left edge: the whole name dim, no head yet.
        sweep = gw * _smooth(built / BUILD_S) if built >= 0 else -2.0 - TRAIL
        # One glint after the build: a slanted bright band runs across the name, left to right.
        g = (built - GLINT_AT) / GLINT_S
        glint_at = -0.3 + 1.6 * _smooth(g) if 0.0 <= g <= 1.0 else None
        dim = mix(bg, fg, 0.45 if _luminance(bg) > 0.4 else 0.3)
        hexes = getattr(palette, "hexes", None)
        hue = palette.hue_now(max(gw, len(levels))) if hexes else None
        # A beat lifts the graph and the colours a little, then it dies in PULSE_S.
        kick = 0.25 * self.pulse if built >= 0 else 0.0
        rows = []
        for y in range(gh):
            row = Text(no_wrap=True, overflow="crop")
            lift = (gh - y) / gh
            slant = (gh - 1 - y) * 0.5
            for x in range(gw):
                ch = int(grid[y, x])
                if ch == 32:
                    row.append(" ")
                    continue
                if x > sweep:
                    # Ahead of the sweep the letters wait in the quiet colour, so the first frame
                    # (on screen through the 0.4 s the audio takes to open) is the whole name.
                    row.append(chr(ch), _style(dim))
                    continue
                behind = sweep - x                       # columns since the head passed
                head = behind < 1.5 and sweep < gw
                lit = levels[x] + kick >= lift - 0.5 / gh
                if hexes and (lit or head):
                    level = 1.0 if head else min(1.0, 0.35 + 0.65 * float(levels[x]) + kick)
                    colour = hexes[int(palette.lit(palette.index(level), float(hue[x])))]
                    if not head and behind < TRAIL and sweep < gw:
                        colour = mix(colour, fg, 0.5 * (1.0 - behind / TRAIL))   # afterglow
                else:
                    colour = dim
                if glint_at is not None:
                    u = (x + slant) / (gw + gh * 0.5)
                    shine = max(0.0, 1.0 - abs(u - glint_at) * 7.0)
                    if shine > 0.0:
                        colour = mix(colour, fg, 0.85 * shine)
                row.append(chr(ch), _style(colour))
            rows.append(row)
        meter = Text(no_wrap=True, overflow="crop")
        if hexes:
            # The meter under the name grows with the sweep; the rest of its width stays blank so
            # the row keeps its place in the centre.
            for x, v in enumerate(levels):
                if x > sweep:
                    meter.append(" ")
                    continue
                v = float(np.clip(v + kick, 0, 1))
                meter.append(LEVELS[int(round(v * 8))], _style(hexes[int(palette.lit(palette.index(0.3 + 0.7 * v), float(hue[x])))]))
        rows.append(meter)
        rows.append(Text(""))
        # The tagline comes up out of the background while the sweep crosses.
        shown = _smooth(built / BUILD_S) if built >= 0 else 0.0
        rows.append(Text(TAGLINE[:w], style=_style(mix(bg, mix(bg, fg, 0.7), 0.25 + 0.75 * shown)),
                         justify="center"))
        cap = getattr(viz, "capture", None)
        source = getattr(cap, "label", "") or getattr(cap, "status", "") or "starting capture…"
        state = "listening" if self.ready() else SPINNER[int(age * 12) % len(SPINNER)] + " " + source
        rows.append(Text(f"v{__version__} · {state}"[:w], style=_style(mix(bg, fg, 0.55)), justify="center"))
        return Group(*[r if r.justify == "center" else _centre(r, w) for r in rows])


def _smooth(u: float) -> float:
    """0 to 1, easing in and out (smoothstep), clamped."""
    u = min(1.0, max(0.0, u))
    return u * u * (3.0 - 2.0 * u)


def _centre(row: Text, width: int) -> Text:
    pad = max(0, (width - row.cell_len) // 2)
    return Text(" " * pad) + row if pad else row
