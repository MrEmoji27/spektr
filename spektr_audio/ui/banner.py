"""Banners: spektr's own notices, in the theme's colours, with a strip that plays the mode."""
from __future__ import annotations

import textwrap
import time
import zlib
from functools import lru_cache

import numpy as np
from rich.console import Group
from rich.errors import MarkupError
from rich.style import Style
from rich.text import Text
from textual import events
from textual._easing import EASING
from textual.containers import Container
from textual.message import Message
from textual.widget import Widget

from ..analysis import resample_bands
from ..render.palette import _luminance, contrast_ratio, hex_to_rgb, mix, rgb_to_hex

BODY = 50
TAG_MAX = 10
GUIDE_HINT = "spektr --doctor · docs/debugging.md"


def _safe(text: str) -> str:
    return text.replace("[", r"\[")


def width_for(app) -> int:
    """Text width that fits the toast on this terminal (it is 90% wide at most)."""
    return max(16, min(BODY, int(app.size.width * 0.9) - 6))


def rows(pairs: list[tuple[str, str]], width: int = BODY) -> str:
    """Tag column, then the text, wrapped so a long line hangs under its own column."""
    col = min(TAG_MAX, max((len(tag) for tag, _ in pairs), default=0))
    gap = col + 2 if col else 0
    out: list[str] = []
    for tag, text in pairs:
        parts = textwrap.wrap(text, max(8, width - gap), break_long_words=True) or [""]
        head = f"[b]{_safe(tag[:TAG_MAX])}[/b]" + " " * (col - len(tag[:TAG_MAX]) + 2) if col else ""
        for i, part in enumerate(parts):
            out.append((head if i == 0 else " " * gap) + _safe(part))
    return "\n".join(out)


def compose(pairs: list[tuple[str, str]], hint: str = "", width: int = BODY) -> str:
    text = rows(pairs, width)
    if hint:
        lines = [w for part in hint.split("\n")
                 for w in textwrap.wrap(part, width, break_long_words=True)]
        hint_text = "\n".join(f"[dim]{_safe(line)}[/dim]" for line in lines)
        text += f"\n[dim]{'─' * min(width, 50)}[/dim]\n{hint_text}"
    return text


def show(app, title: str, pairs: list[tuple[str, str]], hint: str = "",
         severity: str = "information", timeout: float | None = None) -> None:
    """A banner with a tag column and a dim hint, staying as long as its kind asks."""
    app.notify(compose(pairs, hint, width_for(app)), title=title, severity=severity,
               timeout=timeout)


def note_rows(notes: list[str]) -> list[tuple[str, str]]:
    """``"terminal: fix it"`` -> ``("terminal", "fix it")``; no tag, no column entry."""
    out = []
    for note in notes:
        tag, sep, text = note.partition(": ")
        out.append((tag, text) if sep else ("", note))
    return out


def status_banner(status: str) -> tuple[str, list[tuple[str, str]]]:
    head, sep, source = status.partition(" — ")
    if sep and head == "listening":
        return "listening", [("source", source)]
    return "audio", [("status", status)]


def level_rows(rms: float, gate: float, silent: bool, confidence: float) -> list[tuple[str, str]]:
    if silent:
        return [("input", f"{rms:.2e}  below the gate"), ("gate", f"{gate:.1e}")]
    ratio = rms / gate if gate else 0.0
    return [("input", f"{rms:.2e}"), ("gate", f"{gate:.1e}"),
            ("over", f"{ratio:.1f}x"), ("strength", f"{confidence * 100:.0f}%")]


LIFE = {"information": 4.0, "warning": 6.0, "error": 10.0}

QUICK_S = 3.0

READ_CHARS = 40

FPS = 20
MINI_ROWS = 3
PICTURE_ROWS = (3, 7)
MOTION_FPS = 60
SLIDE_OUT_S = 0.22
START_CELLS = 60
MAX_SHOWN = 4

ENTRANCE = {"information": (0.28, "out_cubic"), "warning": (0.45, "out_back"), "error": (0.18, "out_expo")}
SHAKE_S, SHAKE_CELLS = 0.45, 2

REVEAL_S, FLASH_S = 0.35, 0.35

BEAT_STEPS = 4

ICON = {"information": "●", "warning": "▲", "error": "■"}
_ALARM = {"warning": "#f0b400", "error": "#ff3b30"}

FAMILY = {
    "spectrum": "bars", "stereo": "bars", "jp": "bars", "terrain": "bars",
    "scope": "wave", "particles": "spark", "cosmos": "spark", "fields": "field",
    "lofi": "field", "scenes": "road", "wild": "bolt", "lyrics": "notes",
}

_EIGHTHS = " ▁▂▃▄▅▆▇█"
_BRAILLE = "⣀⠤⠒⠉"
_SHADES = " ░▒▓█"


def life_for(severity: str, timeout: float | None, text: str) -> float:
    """Seconds a notice stays: its kind's time, or the caller's, never under QUICK_S."""
    base = LIFE.get(severity, LIFE["information"])
    floor = QUICK_S if severity == "information" else base
    life = base if timeout is None else max(float(timeout), floor)
    return life + max(0, len(text) - 160) / READ_CHARS


def key_of(title: str, message: str) -> str:
    """What a notice is about, so a newer one of the same kind replaces it in place."""
    head = title or message.split(" — ", 1)[0]
    words = head.strip().lower().split()
    return words[0] if words else ""


CHROME_THEME = "spektr"


def _lift(a: str, b: str, t: float) -> str:
    x, y = hex_to_rgb(a), hex_to_rgb(b)
    return rgb_to_hex(tuple(p + (q - p) * t for p, q in zip(x, y)))


def chrome_theme(theme):
    """A Textual theme with this spektr theme's colours, for everything around the picture."""
    from textual.theme import Theme as TextualTheme

    bg, fg = theme.bg or "#000000", theme.fg or "#ffffff"
    accent = theme.accent or theme.mid
    return TextualTheme(
        name=CHROME_THEME, primary=accent, secondary=theme.mid, accent=accent,
        foreground=fg, background=bg, surface=_lift(bg, fg, 0.06), panel=_lift(bg, fg, 0.10),
        boost=_lift(bg, fg, 0.03), warning=mix(theme.mid, "#f0b400", 0.5),
        error=mix(theme.high, "#ff3b30", 0.5), success=theme.low, dark=_luminance(bg) < 0.4,
    )


def colours(theme, severity: str) -> dict[str, str]:
    """The card's colours for a spektr theme: the same surface and accents the panels get from it."""
    t = chrome_theme(theme)
    return _card(t.surface, t.foreground, t.accent, t.warning, t.error, severity)


def app_colours(app, severity: str) -> dict[str, str] | None:
    """The card's colours from the theme the app is wearing right now, so a banner always matches the panels."""
    try:
        v = app.get_css_variables()
        return _card(v["surface"], v["foreground"], v["accent"], v["warning"], v["error"], severity)
    except Exception:  # noqa: BLE001 — no app, or a theme without these: the caller falls back
        return None


@lru_cache(maxsize=512)
def _ink(colour: str) -> Style:
    return Style(color=colour)


@lru_cache(maxsize=256)
def _card(paper: str, fg: str, accent: str, warning: str, error: str, severity: str) -> dict[str, str]:
    paper, fg = _hex(paper), _hex(fg)
    edge = _hex({"warning": warning, "error": error}.get(severity, accent))
    for _ in range(4):
        if contrast_ratio(edge, paper) >= 3.0:
            break
        edge = mix(edge, fg, 0.35)
    ink = _lift(paper, fg, 0.87)
    away = "#000000" if contrast_ratio(paper, "#000000") > contrast_ratio(paper, "#ffffff") else "#ffffff"
    for _ in range(8):
        if contrast_ratio(ink, paper) >= 4.5:
            break
        ink = mix(ink, away, 0.3)
    return {"paper": paper, "ink": ink, "dim": _lift(paper, ink, 0.55), "edge": edge}


def _hex(colour: str) -> str:
    return "#" + colour.lstrip("#")[:6]


def strip(group: str, width: int, bands, wave, energy: float, pulse: float,
          t: float, seed: int = 0) -> list[tuple[str, float]]:
    """One row that plays the mode's family: (character, brightness 0..1) per cell."""
    if width <= 0:
        return []
    cells = _strip(group, width, bands, wave, energy, pulse, t + (seed % 997) * 0.731, seed)
    return cells[::-1] if seed & 1 else cells


def _strip(group: str, width: int, bands, wave, energy: float, pulse: float,
           t: float, seed: int) -> list[tuple[str, float]]:
    kind = FAMILY.get(group, "line")
    x = np.arange(width)
    e = float(np.clip(energy * 2.0, 0.0, 1.0))
    if bands is not None and len(bands):
        levels = np.clip(resample_bands(np.asarray(bands, dtype=np.float64), width), 0.0, 1.0)
    else:
        levels = np.zeros(width)
    if kind == "bars":
        return [(_EIGHTHS[int(round(v * 8))], 0.35 + 0.65 * float(v)) for v in levels]
    if kind == "wave":
        w = np.asarray(wave if wave is not None and len(wave) else np.zeros(2), dtype=np.float64)
        w = np.interp(np.linspace(0, len(w) - 1, width), np.arange(len(w)), w)
        peak = float(np.abs(w).max())
        if peak > 1e-6:
            w = w / peak
        return [(_BRAILLE[int(np.clip((v + 1) / 2 * 4, 0, 3))], 0.4 + 0.6 * abs(float(v))) for v in w]
    if kind == "spark":
        rng = np.random.default_rng(int(t * 6) * 7919 + seed)
        roll, glow = rng.random(width), rng.random(width)
        density = 0.05 + 0.45 * e
        return [("•" if r < density * 0.35 else "·" if r < density else " ", 0.4 + 0.6 * float(g))
                for r, g in zip(roll, glow)]
    if kind == "field":
        v = 0.5 + 0.5 * np.sin(x * 0.35 + t * 2.4) * np.cos(x * 0.11 - t * 1.7)
        v = np.clip(v * (0.45 + 0.55 * e + 0.3 * pulse), 0.0, 1.0)
        return [(_SHADES[int(round(float(c) * 4))], float(c)) for c in v]
    if kind == "road":
        phase = (x + t * (6.0 + 30.0 * e)) % 8
        return [("━" if p < 5 else " ", 0.35 + 0.65 * float(v)) for p, v in zip(phase, levels)]
    if kind == "bolt":
        flick = 0.3 + 0.7 * max(pulse, e) * (0.6 + 0.4 * np.sin(x * 0.9 + t * 13.0))
        step = int(t * 10)
        return [("╱" if (int(i) + step) % 2 else "╲", float(f)) for i, f in zip(x, flick)]
    if kind == "notes":
        step = int(t * 3)
        return [("♪♫"[(int(i) // 9 + seed) % 2] if (int(i) * 7 + step + seed) % 9 == 0 else " ",
                 0.4 + 0.6 * pulse)
                for i in x]
    return [("─", 0.3)] * width


class Notice(Message):
    """A notice for the banner rack; posting it is safe from any thread."""

    def __init__(self, message: str, title: str, severity: str, timeout: float | None, markup: bool):
        super().__init__()
        self.message, self.title, self.severity = message, title, severity
        self.timeout, self.markup = timeout, markup


class Banner(Widget):
    """One notice: arrives in its kind's way, types its text, plays the mode, counts down, leaves."""

    DEFAULT_CSS = """
    Banner {
        width: 54;
        max-width: 90%;
        height: auto;
        margin: 1 1 0 0;
        padding: 0 1;
        background: $surface;
        color: $text-muted;
        border: round $accent;
        border-title-color: $text-accent;
        border-title-style: bold;
        border-subtitle-color: $text-muted;
        visibility: visible;
    }
    Banner.-warning { border: round $warning; border-title-color: $text-warning; }
    Banner.-error { border: round $error; border-title-color: $text-error; }
    """

    def __init__(self, message: str, title: str, severity: str, life: float, markup: bool, key: str):
        super().__init__(classes=f"-{severity}")
        self.kind, self.severity = key, severity
        self.seed = zlib.crc32(f"{title}|{message}".encode("utf-8")) & 0xFFFF
        self._take(message, title, life, markup)
        self.held = False
        self.leaving = False
        self._look: tuple | None = None
        self._card: dict[str, str] | None = None
        self._restyled: dict = {}
        self._edge = self._ink = "#ffffff"
        self._beat = -1
        self._last = time.monotonic()
        self.arrived = self._last
        self.left_at = 0.0
        self.flash_until = 0.0
        self._motion = None
        self._place = (START_CELLS, 1.0)
        self._bar = -1

    def _take(self, message: str, title: str, life: float, markup: bool) -> None:
        self.text, self.heading, self.life, self.markup = message, title, life, markup
        self.remaining = life
        self.born = time.monotonic()
        icon = ICON.get(self.severity, ICON["information"])
        self.border_title = f"{icon} {title}" if title else icon

    def _picture_rows(self) -> int:
        lo, hi = PICTURE_ROWS
        return max(lo, min(hi, int(getattr(self.app.size, "height", 30)) // 6))

    def renew(self, message: str, title: str, life: float, markup: bool) -> None:
        """Take a newer notice of the same kind in place: flash, type it again, start the clock again."""
        self._take(message, title, life, markup)
        if self._bare():
            self.born -= REVEAL_S
        else:
            self.flash_until = self.born + FLASH_S
        self.refresh(layout=True)

    def _bare(self) -> bool:
        settings = getattr(self.app, "settings", None)
        return bool(getattr(settings, "barebones", False))

    def on_mount(self) -> None:
        self.arrived = time.monotonic()
        self._dress()
        self.set_interval(1 / FPS, self._tick)
        if self._bare():
            self.born -= REVEAL_S
            return
        self.styles.offset = (START_CELLS, 0)
        self._motion = self.set_interval(1 / MOTION_FPS, self._move)

    def _move(self) -> None:
        """One step of arriving, shaking or leaving; the timer stops once the banner holds still."""
        now = time.monotonic()
        if self.leaving:
            x, alpha, done = leave_at(now - self.left_at, self.size.width)
        else:
            x, alpha, done = arrive_at(self.severity, now - self.arrived)
        if (x, alpha) != self._place:
            self._place = (x, alpha)
            self.styles.offset = (x, 0)
            self.styles.opacity = alpha
        if done:
            if self._motion is not None:
                self._motion.stop()
                self._motion = None
            if self.leaving:
                self.remove()

    def _feed(self):
        viz = getattr(self.app, "viz", None)
        return viz.banner_feed() if viz is not None and hasattr(viz, "banner_feed") else None

    def _colours(self) -> dict[str, str]:
        current = getattr(self.app, "current_theme", None)
        look = (id(current), self.severity)
        if self._look != look or self._card is None:
            feed = self._feed()
            got = app_colours(self.app, self.severity)
            if got is None and feed:
                got = colours(feed[5].theme, self.severity)
            self._card = got or {"paper": "#1e1e1e", "edge": "#ffffff", "dim": "#808080", "ink": "#e0e0e0"}
            self._look, self._restyled, self._beat = look, {}, -1
        return self._card

    def _dress(self, pulse: float = 0.0) -> None:
        c = self._colours()
        self._edge, self._ink = c["edge"], c["ink"]
        beat = int(round(max(0.0, min(1.0, pulse)) * BEAT_STEPS))
        if beat != self._beat:
            self._beat = beat
            self.styles.border = ("round", mix(self._edge, self._ink, 0.45 * beat / BEAT_STEPS))
        viz = getattr(self.app, "viz", None)
        feed_theme = getattr(getattr(viz, "palette", None), "name", "")
        tag = f"{getattr(viz, 'mode_name', '')} · {feed_theme}" if viz is not None else ""
        if self.border_subtitle != tag:
            self.border_subtitle = tag

    def _on_card(self, style, screen_bg: str, paper: str):
        """A mini-view style with the screen's background swapped for the card's, so the view sits on the card."""
        if style is None:
            return None
        got = self._restyled.get(style)
        if got is None:
            bg = style.bgcolor
            same = bg is not None and bg.triplet is not None and bg.triplet.hex.lower() == screen_bg.lower()
            got = style + Style(bgcolor=paper) if same or bg is None else style
            self._restyled[style] = got
        return got

    def _tick(self) -> None:
        now = time.monotonic()
        if not self.held and not self.leaving:
            self.remaining -= now - self._last
        self._last = now
        if self.remaining <= 0:
            self.dismiss()
        if self._bare():
            self._dress()
            bar = int(round(BODY * max(0.0, self.remaining) / max(1e-6, self.life)))
            if bar != self._bar:
                self._bar = bar
                self.refresh()
            return
        feed = self._feed()
        self._dress(feed[4] if feed else 0.0)
        self.refresh()

    def dismiss(self) -> None:
        """Slide out and fade, then go."""
        if self.leaving:
            return
        self.leaving = True
        self.left_at = time.monotonic()
        if self._bare():
            self.remove()
            return
        if self._motion is None and self.is_mounted:
            self._motion = self.set_interval(1 / MOTION_FPS, self._move)

    def on_click(self, event: events.Click) -> None:
        event.stop()
        self.dismiss()

    def on_enter(self, event: events.Enter) -> None:
        self.held = True

    def on_leave(self, event: events.Leave) -> None:
        self.held = False

    def render(self):
        now = time.monotonic()
        feed = self._feed()
        width = max(1, self.content_size.width or BODY)
        c = self._colours()
        lines = []
        viz = getattr(self.app, "viz", None)
        bare = self._bare()
        mini = viz.mini_frame(width, self._picture_rows()) if feed and not bare and hasattr(viz, "mini_frame") else None
        if mini:
            boost = max(0.0, self.flash_until - now) / FLASH_S
            screen_bg = feed[5].theme.bg or "#000000"
            for s in mini:
                row = Text(no_wrap=True, overflow="crop")
                for seg in s:
                    style = self._on_card(seg.style, screen_bg, c["paper"])
                    if boost and style is not None:
                        style = style + Style(bold=True)
                    row.append(seg.text, style)
                lines.append(row)
        elif feed and not bare:
            group, bands, wave, energy, pulse, palette = feed
            boost = 0.6 * max(0.0, self.flash_until - now) / FLASH_S
            row = Text(no_wrap=True, overflow="crop")
            for ch, level in strip(group, width, bands, wave, energy, pulse, now, self.seed):
                pick = palette.index(float(np.clip(level + boost, 0.0, 1.0)))
                row.append(ch, _ink(palette.hexes[pick]))
            lines.append(row)
        lines.append(reveal(_body(self.text, self.markup, c["ink"]), now - self.born))
        full = int(round(width * max(0.0, self.remaining) / max(1e-6, self.life)))
        bar = Text("━" * full, style=Style(color=c["edge"]))
        bar.append("─" * (width - full), style=Style(color=c["dim"]))
        lines.append(bar)
        return Group(*lines)


def reveal(body: Text, age: float) -> Text:
    """The text as typed so far: the rest is blanks, so the banner never changes height."""
    plain = body.plain
    shown = len(plain) if age >= REVEAL_S else int(len(plain) * max(0.0, age) / REVEAL_S)
    if shown >= len(plain):
        return body
    typed = body.copy()
    typed.plain = plain[:shown] + "".join("\n" if ch == "\n" else " " for ch in plain[shown:])
    return typed


def arrive_at(severity: str, age: float) -> tuple[int, float, bool]:
    """Where a banner is this long after it arrived: (cells right of home, opacity, settled)."""
    seconds, easing = ENTRANCE.get(severity, ENTRANCE["information"])
    if age < seconds:
        f = max(0.0, age) / seconds
        return int(round(START_CELLS * (1.0 - EASING[easing](f)))), min(1.0, 0.35 + f), False
    if severity == "error" and age <= seconds + SHAKE_S:
        return shake_at(age), 1.0, False
    return 0, 1.0, True


def leave_at(age: float, width: int) -> tuple[int, float, bool]:
    """Where a leaving banner is: sliding right and fading out; done when gone."""
    f = min(1.0, max(0.0, age) / SLIDE_OUT_S)
    return int(round((width + 4) * EASING["in_cubic"](f))), 1.0 - f, f >= 1.0


def shake_at(age: float) -> int:
    """How far an error banner is knocked sideways, in cells, this long after it arrived."""
    start = ENTRANCE["error"][0]
    if age < start or age > start + SHAKE_S:
        return 0
    fade = 1.0 - (age - start) / SHAKE_S
    return int(round(SHAKE_CELLS * np.sin((age - start) * 42.0) * fade))


def _body(message: str, markup: bool, ink: str) -> Text:
    if markup:
        try:
            return Text.from_markup(message, style=Style(color=ink))
        except MarkupError:
            pass
    return Text(message, style=Style(color=ink))


class BannerRack(Container):
    """Where banners stack, bottom right, above everything else."""

    DEFAULT_CSS = """
    BannerRack {
        layer: banners;
        dock: bottom;
        width: 1fr;
        height: auto;
        align: right bottom;
        layout: vertical;
        margin-bottom: 1;
        visibility: hidden;
        background: transparent;
    }
    """

    def raise_notice(self, notice: Notice) -> Banner:
        """Show a notice: a newer one of the same kind takes the old one's place."""
        key = key_of(notice.title, notice.message)
        life = life_for(notice.severity, notice.timeout, notice.message)
        for banner in self.query(Banner):
            if banner.kind == key and banner.severity == notice.severity and not banner.leaving:
                banner.renew(notice.message, notice.title, life, notice.markup)
                return banner
        live = [b for b in self.query(Banner) if not b.leaving]
        for old in live[: max(0, len(live) - MAX_SHOWN + 1)]:
            old.dismiss()
        banner = Banner(notice.message, notice.title, notice.severity, life, notice.markup, key)
        self.mount(banner)
        return banner

    @property
    def showing(self) -> bool:
        return bool(self.query(Banner))
