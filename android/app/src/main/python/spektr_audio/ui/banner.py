"""Banners: spektr's own notices, in the theme's colours, as postcards of the mode."""
from __future__ import annotations

import textwrap
import time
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

from ..render.palette import _luminance, contrast_ratio, hex_to_rgb, mix, rgb_to_hex
from . import namecard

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
        text += f"\n\n{hint_text}"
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
#: A postcard's picture: as many rows as the screen's shape asks at the card's width, at least the
#: first, at most the second and never over a quarter of the window (2026-12-07: "use the space").
POSTCARD_ROWS = (5, 16)
MOTION_FPS = 60
FOLD_S = 0.22
FOLDED = 2
MAX_SHOWN = 4

ENTRANCE = {"information": (0.28, "out_cubic"), "warning": (0.45, "out_back"), "error": (0.18, "out_expo")}
BLINK_S, BLINK_HZ = 0.45, 7.0

REVEAL_S, FLASH_S = 0.35, 0.35

BEAT_STEPS = 4

ICON = {"information": "●", "warning": "▲", "error": "■"}
_ALARM = {"warning": "#f0b400", "error": "#ff3b30"}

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
        self._rows = FOLDED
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

    def _screen_card(self) -> bool:
        """Whether this postcard shows the screen shrunk (``viz.postcard``), not a lyric mode's
        own small drawing or a name card."""
        viz = getattr(self.app, "viz", None)
        if not self.crawls() or viz is None or not hasattr(viz, "postcard") or self._bare():
            return False
        from ..modes import LYRIC_MODES

        return getattr(viz, "mode_name", "") not in LYRIC_MODES

    def _postcard_rows(self, width: int) -> int:
        """Rows for the shrunk screen at ``width``: the screen's own shape, within POSTCARD_ROWS
        and a quarter of the window."""
        viz = getattr(self.app, "viz", None)
        sw = max(1, int(getattr(getattr(viz, "size", None), "width", 0) or 0))
        sh = max(1, int(getattr(getattr(viz, "size", None), "height", 0) or 0))
        lo, hi = POSTCARD_ROWS
        cap = max(lo, min(hi, int(getattr(self.app.size, "height", 30)) // 4))
        return max(lo, min(cap, int(round(width * sh / sw)))) if sw > 1 else lo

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

    def _style(self) -> str:
        return getattr(getattr(self.app, "settings", None), "banner_style", "postcard")

    def _pictured(self) -> bool:
        """Only plain notes are postcards; a warning or an error is there to be read."""
        return self.severity == "information" and self._style() != "minimal" and not self._bare()

    def on_mount(self) -> None:
        self.arrived = time.monotonic()
        self._dress()
        self.set_interval(1 / FPS, self._tick)
        if self._bare():
            self.born -= REVEAL_S
            return
        self.styles.max_height = FOLDED
        self._motion = self.set_interval(1 / MOTION_FPS, self._move)

    def _full_rows(self) -> int:
        """About how tall the banner is when open: its edge, the picture, the text, the bar."""
        picture = self._picture_rows() if self._pictured() and self._feed() else 0
        if picture and self._screen_card():
            picture = self._postcard_rows(max(1, (self.size.width or BODY + 4) - 2))
        if self.crawls() and picture:
            words_inside = not self._crawl_label(self.size.width or BODY + 4, picture + 2)[1]
            return picture + 2 + (self.text.count("\n") + 1 if words_inside else 0)
        return FOLDED + picture + self.text.count("\n") + 2

    def _crawl_label(self, width: int, height: int) -> tuple[str, bool]:
        """The words that run round a postcard's edge, and whether they are the whole note: the
        heading and the text, then the mode and theme when the text does not name the mode
        already. A long or many-line note keeps its text inside, under the picture, and only the
        heading and the mode go round."""
        body = _body(self.text, self.markup, "#ffffff").plain.strip()
        viz = getattr(self.app, "viz", None)
        mode = getattr(viz, "mode_name", "") or ""
        theme = getattr(getattr(viz, "palette", None), "name", "") or ""
        tag = " · ".join(t for t in (mode, theme) if t)
        note = f"{self.heading} · {body}" if self.heading and body else (self.heading or body)
        whole = note if mode and mode in note else "  ·  ".join(t for t in (note, tag) if t)
        if "\n" not in body and crawl_fits(whole, width):
            return whole, True
        short = "  ·  ".join(t for t in (self.heading, tag) if t)
        return (short if crawl_fits(short, width) else ""), False

    def _move(self) -> None:
        """One step of unfolding or folding; the timer stops once the banner holds still."""
        now = time.monotonic()
        if self.leaving:
            rows, done = leave_at(now - self.left_at, self._left_rows)
        else:
            rows, done = arrive_at(self.severity, now - self.arrived, self._full_rows())
        if rows != self._rows:
            self._rows = rows
            self.styles.max_height = rows
        if done:
            if self._motion is not None:
                self._motion.stop()
                self._motion = None
            if self.leaving:
                self._gone()
            else:
                self.styles.max_height = None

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

    def glass(self) -> bool:
        """Every note in the minimal style is glass (the user's pick, 2026-12-01, after a subtitle
        strip): no box, no bar, no strip. The words sit on the mode itself; only the cells under
        the letters are dark, so they read, and the picture runs up to every letter and through
        the gaps between the words (``glass_boxes``: the app leaves only those cells to Textual).
        A warning or an error is glass too (2026-12-03: the box broke the minimal look), marked
        by a stripe down its left edge in its colour that shortens as its time runs out
        (``alert_rows``), and a heading with its sign in that colour."""
        return self._style() == "minimal" and not self._bare()

    def glass_boxes(self) -> list:
        """The screen cells this note's letters take, one row run each: what the picture leaves."""
        from textual.geometry import Region

        if not self.is_mounted:
            return []
        at = self.content_region
        return [Region(at.x + x0, at.y + y, x1 - x0, 1) for y, x0, x1 in getattr(self, "_runs", ())
                if y < at.height and x0 < at.width]

    def _screen_bg(self) -> str:
        feed = self._feed()
        return (getattr(getattr(feed[5], "theme", None), "bg", None) if feed else None) or "#000000"

    def crawls(self) -> bool:
        """A postcard draws its own box: the picture fills it and the words run round its edge
        (the user's idea, 2026-12-07), so the picture is not pushed down by a line of text."""
        return self._pictured() and self._style() == "postcard"

    def _dress(self, pulse: float = 0.0) -> None:
        c = self._colours()
        look = "glass" if self.glass() else "crawl" if self.crawls() else "box"
        if look != getattr(self, "_frame_look", None):
            self._frame_look, self._beat = look, -1
            if look != "glass":
                self.styles.width = None             # back to the stylesheet's
                self.styles.background = None
            self.styles.padding = (0, 0) if look == "crawl" else (0, 1)
            if look == "box":                         # glass and crawl took the title off the edge
                icon = ICON.get(self.severity, ICON["information"])
                self.border_title = f"{icon} {self.heading}" if self.heading else icon
        if look == "crawl":
            self._edge, self._ink = c["edge"], c["ink"]
            level = int(round(max(0.0, min(1.0, pulse)) * BEAT_STEPS))
            self._edge_now = mix(self._edge, self._ink, 0.45 * level / BEAT_STEPS)
            if self._beat != "crawl":
                self._beat = "crawl"
                self.styles.border = ("none", "black")
                self.border_title = self.border_subtitle = ""
            return
        if self.glass():
            if self._beat != "glass":
                self._beat = "glass"
                self.styles.border = ("none", "black")
                self.styles.padding = (0, 1)
                self.styles.width = "auto"
                self.styles.background = "transparent"
                self.border_title = self.border_subtitle = ""
            return
        self._edge, self._ink = c["edge"], c["ink"]
        level = int(round(max(0.0, min(1.0, pulse)) * BEAT_STEPS))
        lit = self.severity == "error" and not self._bare() and blink_at(time.monotonic() - self.arrived)
        beat = (level, lit)
        if beat != self._beat:
            self._beat = beat
            self.styles.border = (("heavy", self._ink) if lit
                                  else ("round", mix(self._edge, self._ink, 0.45 * level / BEAT_STEPS)))
        viz = getattr(self.app, "viz", None)
        feed_theme = getattr(getattr(viz, "palette", None), "name", "")
        tag = f"{getattr(viz, 'mode_name', '')} · {feed_theme}" if viz is not None and self._pictured() else ""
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
        if not self._pictured():
            self._dress()
            if self.glass():
                self.refresh()               # the letters' cells follow the picture under them
                return
            width = max(1, self.content_size.width or BODY)
            bar = int(round(width * max(0.0, self.remaining) / max(1e-6, self.life)))
            if bar != self._bar or now - self.born < REVEAL_S + 0.1:
                self._bar = bar
                self.refresh()
            return
        feed = self._feed()
        self._dress(feed[4] if feed and self._pictured() else 0.0)
        self.refresh()

    def dismiss(self) -> None:
        """Fold down, then go."""
        if self.leaving:
            return
        self.leaving = True
        self.left_at = time.monotonic()
        self._left_rows = max(FOLDED, int(self.region.height)) if self.is_mounted else FOLDED
        if self._bare():
            self._gone()
            return
        if self._motion is None and self.is_mounted:
            self._motion = self.set_interval(1 / MOTION_FPS, self._move)

    def _gone(self) -> None:
        """Off the screen, with the lane it stood in."""
        self.gone = True
        lane = self.parent
        (lane if isinstance(lane, _Lane) else self).remove()

    def on_click(self, event: events.Click) -> None:
        event.stop()
        self.dismiss()

    def on_enter(self, event: events.Enter) -> None:
        self.held = True

    def on_leave(self, event: events.Leave) -> None:
        self.held = False

    def render(self):
        now = time.monotonic()
        if self.glass():
            c = self._colours()
            body = _body(self.text, self.markup, c["ink"])
            line = Text(no_wrap=True)
            alert = self.severity in ("warning", "error")
            if self.heading:
                head = f"{ICON[self.severity]} {self.heading}" if alert else self.heading
                flash = self.severity == "error" and blink_at(now - self.arrived)
                line.append(head, Style(color=c["edge"], bold=True, reverse=flash))
                line.append("\n" if "\n" in body.plain or alert else "  ")
            line.append_text(body)
            line = reveal(line, now - self.born)
            if alert:
                line = alert_rows(line, c["edge"], c["dim"], max(0.0, self.remaining) / max(1e-6, self.life))
            # Dark only under the words: a run of letters (single spaces inside a run stay with it,
            # so a word or a short phrase reads as one); two or more spaces let the mode through.
            self._runs = glass_runs(line.plain)
            screen = self._screen_bg()
            viz = getattr(self.app, "viz", None)
            pick = getattr(viz, "glass_colour", None)
            at, box = 0, self.content_region
            for y, row in enumerate(line.plain.split("\n")):
                for yy, x0, x1 in self._runs:
                    if yy != y:
                        continue
                    for x in range(x0, x1):
                        under = pick(box.x + x, box.y + y) if pick is not None else None
                        line.stylize(_glass_style(under or screen, screen, c["ink"]), at + x, at + x + 1)
                at += len(row) + 1
            return line
        feed = self._feed()
        c = self._colours()
        crawling = self.crawls()
        outer = max(3, self.content_size.width or BODY + 4)
        width = max(1, outer - 2 if crawling else (self.content_size.width or BODY))
        lines = []
        viz = getattr(self.app, "viz", None)
        style = self._style()
        bare = not self._pictured()
        live = feed and not bare and style == "postcard" and hasattr(viz, "mini_frame")
        # The same rows _full_rows sized the banner for: the screen card's shape, or the small one.
        rows = self._postcard_rows(width) if crawling and self._screen_card() else self._picture_rows()
        card = viz.postcard(width, rows, c["paper"]) if live and hasattr(viz, "postcard") else None
        mini = None if card or not live else viz.mini_frame(width, rows)
        if card:
            if self.flash_until > now:
                card = [row.copy() for row in card]
                for row in card:
                    row.stylize(Style(bold=True))
            lines.extend(card)
        elif mini:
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
        elif feed and not bare and feed[0] != "off" and viz is not None:
            group, bands, wave, energy, pulse, palette = feed
            boost = 0.4 * max(0.0, self.flash_until - now) / FLASH_S
            lines.extend(namecard.frame(viz.mode_name, group, width, self._picture_rows(), now - self.born,
                                        bands, wave, energy, pulse, palette, c["paper"], boost))
        left = max(0.0, self.remaining) / max(1e-6, self.life)
        if crawling:
            label, whole = self._crawl_label(outer, len(lines) + 2) if lines else ("", False)
            if not whole:
                lines.extend(reveal(_body(self.text, self.markup, c["ink"]), now - self.born)
                             .split("\n", allow_blank=True))
            edge = getattr(self, "_edge_now", c["edge"])
            if self.flash_until > now:
                edge = c["ink"]
            return Group(*crawl(lines, outer, label, now - self.born, edge, c["dim"], c["ink"], left))
        lines.append(reveal(_body(self.text, self.markup, c["ink"]), now - self.born))
        full = int(round(width * left))
        bar = Text("━" * full, style=Style(color=c["edge"]))
        bar.append("─" * (width - full), style=Style(color=c["dim"]))
        lines.append(bar)
        return Group(*lines)


@lru_cache(maxsize=4096)
def _glass_style(under: str, screen: str, ink: str) -> Style:
    """A letter cell's background: the picture's colour there, pulled toward the screen's
    background only as far as the letters need to read (contrast 4.5 with the ink)."""
    for k in (0.0, 0.2, 0.4, 0.55, 0.7, 0.85, 1.0):
        bg = mix(under, screen, k) if k else under
        if contrast_ratio(ink, bg) >= 4.5:
            return Style(bgcolor=bg)
    return Style(bgcolor=screen)


def glass_runs(plain: str) -> list[tuple[int, int, int]]:
    """(row, first column, past the last) of each run of letters in ``plain``; a single space
    joins two runs, two or more part them."""
    runs = []
    for y, row in enumerate(plain.split("\n")):
        x = 0
        n = len(row)
        while x < n:
            if row[x] == " ":
                x += 1
                continue
            start = x
            while x < n and (row[x] != " " or (x + 1 < n and row[x + 1] != " " and x > start)):
                x += 1
            runs.append((y, start, x))
    return runs


STRIPE = "▌ "


def alert_rows(text: Text, edge: str, dim: str, left: float) -> Text:
    """A warning or error in glass: each row starts with a stripe in the alert's colour. The stripe
    is the time left, as the box's bar was: rows from the top go dim as ``left`` (1 to 0) runs down."""
    rows = text.split("\n", allow_blank=True)
    n = len(rows)
    lit_from = n - int(np.ceil(left * n))
    out = Text(no_wrap=True)
    for y, row in enumerate(rows):
        if y:
            out.append("\n")
        out.append(STRIPE[0], Style(color=edge if y >= lit_from else dim, bold=True))
        out.append(STRIPE[1:])
        out.append_text(row)
    return out


CRAWL_CPS = 8.0    # cells a second the postcard's words slide along its top edge
CRAWL_LEAD = 2     # where the words start: where a title would sit
CRAWL_HOLD = 0.8   # seconds the words hold there first, so they read before they move
CRAWL_GAP = 10     # bare edge between the words' tail and their head coming round again
CORNERS = "╭╮╯╰"


def crawl_fits(label: str, width: int) -> bool:
    """Words go on the edge only if they fit it once with room each side, every letter one cell."""
    from rich.cells import cell_len

    return 0 < len(label) and len(label) + 2 * CRAWL_LEAD <= width - 2 and cell_len(label) == len(label)


def ticker(label: str, inside: int, age: float) -> list[str | None]:
    """The top edge's ``inside`` cells: a letter of `` label `` or None (bare line). The words start
    at CRAWL_LEAD, hold CRAWL_HOLD, slide left at CRAWL_CPS, and come back in from the right, lap after lap."""
    token = f" {label} "
    period = max(len(token) + CRAWL_GAP, inside)
    shift = int(max(0.0, age - CRAWL_HOLD) * CRAWL_CPS)
    out: list[str | None] = []
    for x in range(inside):
        i = (x - CRAWL_LEAD + shift) % period
        out.append(token[i] if i < len(token) else None)
    return out


def crawl(inner: list[Text], width: int, label: str, age: float, edge: str, dim: str, ink: str,
          left: float) -> list[Text]:
    """A postcard's box, drawn by hand so its words can move: ``inner`` rows framed in rounded
    lines, ``label`` sliding along the top edge (``ticker``), the bottom edge the time left (lit
    ``━`` shrinking to dim ``─``). A loop round the whole edge was tried first: the words read
    backwards along the bottom, so they keep to the top."""
    inside = max(1, width - 2)
    line, tail, word = Style(color=edge), Style(color=dim), Style(color=ink, bold=True)
    top = Text(CORNERS[0], line, no_wrap=True, overflow="crop")
    for ch in ticker(label, inside, age) if label else [None] * inside:
        if ch is None:
            top.append("─", line)
        else:
            top.append(ch, word if ch != " " else None)
    top.append(CORNERS[1], line)
    out = [top]
    for row in inner:
        body = row.copy()
        body.truncate(inside, pad=True)
        mid = Text("│", line, no_wrap=True, overflow="crop")
        mid.append_text(body)
        mid.append("│", line)
        out.append(mid)
    full = int(round(inside * max(0.0, min(1.0, left))))
    bottom = Text(CORNERS[3], line, no_wrap=True, overflow="crop")
    bottom.append("━" * full, line)
    bottom.append("─" * (inside - full), tail)
    bottom.append(CORNERS[2], line)
    out.append(bottom)
    return out


def reveal(body: Text, age: float) -> Text:
    """The text as typed so far: the rest is blanks, so the banner never changes height."""
    plain = body.plain
    shown = len(plain) if age >= REVEAL_S else int(len(plain) * max(0.0, age) / REVEAL_S)
    if shown >= len(plain):
        return body
    typed = body.copy()
    typed.plain = plain[:shown] + "".join("\n" if ch == "\n" else " " for ch in plain[shown:])
    return typed


def arrive_at(severity: str, age: float, full: int) -> tuple[int, bool]:
    """How many rows of a banner show this long after it arrived, and whether it is open: it unfolds upward from its bottom edge, each kind at its own pace."""
    seconds, easing = ENTRANCE.get(severity, ENTRANCE["information"])
    if age >= seconds:
        return max(FOLDED, full), not (severity == "error" and age <= seconds + BLINK_S)
    f = min(1.0, max(0.0, EASING[easing](max(0.0, age) / seconds)))
    return FOLDED + int(round((max(FOLDED, full) - FOLDED) * f)), False


def leave_at(age: float, full: int) -> tuple[int, bool]:
    """How many rows of a leaving banner still show: it folds down to its edge; done when folded."""
    f = min(1.0, max(0.0, age) / FOLD_S)
    return max(FOLDED, full - int(round((full - FOLDED) * EASING["in_cubic"](f)))), f >= 1.0


def blink_at(age: float) -> bool:
    """Whether an error banner's edge is lit bright, this long after it arrived: it blinks once open, then holds."""
    start = ENTRANCE["error"][0]
    if age < start or age > start + BLINK_S:
        return False
    return int((age - start) * BLINK_HZ * 2) % 2 == 0


def _body(message: str, markup: bool, ink: str) -> Text:
    if markup:
        try:
            return Text.from_markup(message, style=Style(color=ink))
        except MarkupError:
            pass
    return Text(message, style=Style(color=ink))


class _Lane(Container):
    """One note's row in the rack, right-aligned: the rack aligns its rows as one block, so a
    narrow subtitle under a wide note sat at the wide one's left edge, not at the right."""

    DEFAULT_CSS = """
    _Lane {
        width: 1fr;
        height: auto;
        layout: horizontal;
        align: right top;
        background: transparent;
    }
    """

    def __init__(self, banner: "Banner"):
        super().__init__()
        self._banner = banner

    def compose(self):
        yield self._banner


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
        # Its own list: a note is mounted inside its lane a moment later, so a query here missed
        # one raised a moment ago and the same note stacked twice.
        self._notes = [b for b in getattr(self, "_notes", []) if not getattr(b, "gone", False)]
        for banner in self._notes:
            if banner.kind == key and banner.severity == notice.severity and not banner.leaving:
                banner.renew(notice.message, notice.title, life, notice.markup)
                return banner
        live = [b for b in self._notes if not b.leaving]
        for old in live[: max(0, len(live) - MAX_SHOWN + 1)]:
            old.dismiss()
        banner = Banner(notice.message, notice.title, notice.severity, life, notice.markup, key)
        self._notes.append(banner)
        self.mount(_Lane(banner))
        return banner

    @property
    def showing(self) -> bool:
        return any(not getattr(b, "gone", False) for b in getattr(self, "_notes", [])) or bool(self.query(Banner))
