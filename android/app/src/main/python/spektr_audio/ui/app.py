"""spektr — a terminal spectrum analyser for whatever your speakers are doing."""

from __future__ import annotations

import asyncio
import os
import random
import sys
import time

from textual import events
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.widgets import Footer, Header

from .. import __version__, config, fonts, fontstyles, googlefonts, lyrics, nowplaying, ownfonts
from .. import loadouts as loadouts_module
from .. import modes as mode_registry
from .. import palette as palette_mod
from ..render import textraster
from . import banner
from . import tips as tips_mod
from .barcue import BarCue
from .pickers import (
    ColourPicker,
    FontPicker,
    HelpPanel,
    HexPrompt,
    LoadoutPicker,
    NamePrompt,
    Picker,
    key_label,
)
from .settings import Setting, SettingsPanel
from .splash import Splash
from .tips import TipBoard
from .welcome import WelcomePanel
from .widget import XMAS_THEME, AudioVisualizer

SHUFFLE_MODE_SECONDS = 15.0

SHUFFLE_THEME_EVERY = 3

NOWPLAYING_POLL_SECONDS = 5.0

#: While Lyrics is showing, the player's position is read this often.
LYRICS_POLL_SECONDS = 1.0

#: How far ``[`` and ``]`` move the words against the music, in seconds.
LYRICS_NUDGE_S = 0.5
#: The settings rows that live on the lyrics page, in the order it shows them.
LYRIC_ROWS = ("lyrics_lookup", "lyric_style", "tty_style", "lyric_size", "lyrics_script", "native_letters", "lyric_sweep", "word_pop", "lyric_reading",
              "lyrics_delay", "lyrics_align", "lyric_line_backdrop")
#: The settings rows that live on the source page.
SOURCE_ROWS = ("source_input", "source_device", "source_live")
SOURCE_NAMES = {"system": "system audio", "mic": "microphone"}

CHROME_IDLE_S = 4.0


_KEY_HELP = {
    "cycle_mode": "next mode",
    "cycle_mode(-1)": "previous mode",
    "pick_mode": "pick a mode from the list",
    "pick_font": "the font of a lyric mode, previewed live",
    "loadout": "choose which modes are offered",
    "pick_theme": "pick a theme from the list",
    "settings": "settings: motion, morph, eco, shuffle and more",
    "cycle_theme": "next theme",
    "toggle_chrome": "hide or show the header and footer",
    "next_source": "next audio source",
    "default_source": "back to the default output",
    "reload": "reload themes and plugins from disk",
    "toggle_shuffle": "shuffle on or off",
    "shuffle_now": "shuffle right now, on or off (a terminal may keep ctrl+s)",
    "gain(-1)": "less sensitive, or half a second earlier in Lyrics",
    "gain(1)": "more sensitive, or half a second later in Lyrics",
    "gate(-1)": "lower the noise gate",
    "gate(1)": "raise the noise gate",
    "help": "this help",
    "show_perf": "show frame time and frame rate",
    "quit": "quit",
}


#: The help panel's pages: (name, the section headings on it). Left and right turn them.
HELP_PAGES = (
    ("start here", ("start here", "worth trying", "flashing light", "when it goes wrong")),
    ("keys", ("keys", "in a picker: v, t, shift F", "in the font card: shift F", "in the loadout: l",
              "in the settings panel: c")),
    ("what things are", ("what these mean",)),
    ("now", ("now",)),
    ("files", ("files", "your own fonts", "more")),
)


def _about_mode(m) -> str:
    """A mode's blurb as the pickers' box says it: a sentence, capitalised. A mode that flashes
    fast says so."""
    text = (m.blurb or "").strip()
    if text:
        text = text[0].upper() + text[1:]
        text = text if text[-1] in ".!?" else text + "."
    return f"{text} Flashes fast.".strip() if m.name in mode_registry.FLASHES else text


def _flash_rows(width: int = 40) -> list[str]:
    """The fast-flashing modes for the help page, a few to a row. The ``(o)`` twins go unsaid."""
    rows = [""]
    for name in sorted(n for n in mode_registry.FLASHES if not n.endswith(" (o)")):
        joined = f"{rows[-1]}, {name}" if rows[-1] else name
        if len(joined) > width:
            rows.append(name)
        else:
            rows[-1] = joined
    return rows


def _file_size(path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0


def _size(n: int) -> str:
    """Bytes as a person reads them: 92 KB, 1.4 MB."""
    if n < 1024 * 1024:
        return f"{max(1, round(n / 1024)) if n else 0} KB"
    return f"{n / (1024 * 1024):.1f} MB"


def _open_folder(path) -> None:
    """Show a folder in the system's file manager, made first if it is not there yet. Starts it
    and returns: nothing waits on it."""
    import subprocess
    try:
        path.mkdir(parents=True, exist_ok=True)
        if sys.platform == "win32":
            os.startfile(path)  # noqa: S606 - our own folder
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


def _font_label(key: str) -> str:
    """A Lyric Line font as the settings panel names it."""
    if key == "pixel":
        return "Pixel (sized to fit)"
    if key == "plain":
        return "Plain text"
    return fonts.label(key)


def lyric_fonts() -> tuple:
    """Every Lyric Line font on offer: pixel, the built-in ones, the user's own, plain text last."""
    return config.LYRIC_LINE_FONTS[:-1] + tuple(fonts.USER) + config.LYRIC_LINE_FONTS[-1:]


def _safe_filters(app: App) -> None:
    """Textual's ``Monochrome`` filter (on when ``NO_COLOR`` is set, on a truecolor terminal) reads ``style.color`` of every segment, and a segment can have no style: a blank line does."""
    from rich.style import Style
    from textual.filter import Monochrome

    class _Monochrome(Monochrome):
        def apply(self, segments, background):
            null = Style.null()
            return super().apply(
                [seg if seg.style is not None else seg._replace(style=null) for seg in segments],
                background)

    filters = getattr(app, "_filters", None)
    if filters:
        app._filters = [_Monochrome() if type(f) is Monochrome else f for f in filters]


def _coalesce_sync_frames(app: App | None = None) -> None:
    """One Textual frame, one queue entry: hold begin..end together through the writer queue."""
    from textual._ansi_sequences import SYNC_END, SYNC_START
    from textual.drivers._writer_thread import WriterThread

    if getattr(WriterThread, "_spektr_coalesced", False):
        return
    orig_write = WriterThread.write

    def write(self, text: str):
        buf = getattr(self, "_spektr_sync_buf", None)
        if text == SYNC_START:
            if buf is not None:
                orig_write(self, buf)
            self._spektr_sync_buf = text
            return None
        if buf is not None:
            if text == SYNC_END:
                payload = buf + text
                self._spektr_sync_buf = None
                return orig_write(self, payload)
            self._spektr_sync_buf = buf + text
            return None
        return orig_write(self, text)

    WriterThread.write = write
    WriterThread._spektr_coalesced = True


# After a resize, this long with no other one before the cell size is asked again (on_resize).
CELL_ASK_S = 0.3
LYRICS_AGAIN_S = 20.0      # no lyrics site could be reached: ask again after this long

#: The app a cell-size answer belongs to: ``XTermParser`` holds no app, and both
#: Textual drivers (Windows ``win32.EventMonitor`` and Linux
#: ``run_input_thread``) make their own and feed it from an input thread, so the
#: patched parser finds the app here, set by the most recent ``Spektr``.
_late_reply_app = None


def _swallow_late_replies(app: App) -> None:
    """Keep spektr's own terminal answers from becoming key presses, for the whole run."""
    global _late_reply_app
    _late_reply_app = app
    import dataclasses
    import re

    from textual import constants
    from textual._xterm_parser import XTermParser

    if getattr(XTermParser, "_spektr_late_replies", False):
        return
    orig_feed, orig_tick = XTermParser.feed, XTermParser.tick
    cell_re = re.compile(r"\x1b\[6;(\d+);(\d+)t")
    da1_re = re.compile(r"\x1b\[\?[\d;]*c")
    delay = getattr(constants, "ESCAPE_DELAY", 0.1)

    def _note_cell(match) -> None:
        target = _late_reply_app
        if target is None:
            try:
                from textual.app import active_app

                target = active_app.get()
            except Exception:  # noqa: BLE001 — no app to update
                return
        try:
            caps = getattr(target, "termcaps", None)
            if caps is None:
                return
            height, width = int(match.group(1)), int(match.group(2))
            if 2 <= width <= 200 and 2 <= height <= 400:
                target.termcaps = dataclasses.replace(caps, cell_px=(width, height))
        except Exception:  # noqa: BLE001 — a reply never stops spektr
            pass

    def _could_be_target(rest: str) -> bool:
        """Whether ``rest`` (to the end of this feed) could still grow into an answer."""
        if rest in ("\x1b", "\x1b["):
            return True
        if rest.startswith("\x1b[6") or rest.startswith("\x1b[?"):
            return all(c.isdigit() or c == ";" for c in rest[3:])
        return False

    def _feed(self, data: str):
        if not data and not getattr(self, "_spektr_buf", ""):
            return orig_feed(self, data)
        if not data:
            held = self._spektr_buf
            self._spektr_buf, self._spektr_buf_at = "", None
            tokens = list(orig_feed(self, held))
            tokens.extend(orig_feed(self, ""))
            return tokens
        combined = getattr(self, "_spektr_buf", "") + data
        out, i, in_paste = [], 0, bool(getattr(self, "_spektr_in_paste", False))
        while i < len(combined):
            if in_paste:
                end = combined.find("\x1b[201~", i)
                if end == -1:
                    out.append(combined[i:])
                    i = len(combined)
                    break
                out.append(combined[i:end + 6])
                i, in_paste = end + 6, False
                continue
            esc = combined.find("\x1b", i)
            if esc == -1:
                out.append(combined[i:])
                break
            if esc > i:
                out.append(combined[i:esc])
                i = esc
                continue
            rest = combined[i:]
            if rest.startswith("\x1b[200~"):
                out.append("\x1b[200~")
                i, in_paste = i + 6, True
                continue
            if match := cell_re.match(rest):
                _note_cell(match)
                i += match.end()
                continue
            if match := da1_re.match(rest):
                i += match.end()
                continue
            if _could_be_target(rest):
                self._spektr_buf = rest
                self._spektr_buf_at = time.monotonic()
                self._spektr_in_paste = in_paste
                cleaned = "".join(out)
                return list(orig_feed(self, cleaned)) if cleaned else []
            out.append("\x1b")
            i += 1
        self._spektr_buf, self._spektr_buf_at = "", None
        self._spektr_in_paste = in_paste
        cleaned = "".join(out)
        return list(orig_feed(self, cleaned)) if cleaned else []

    def _tick(self):
        tokens = list(orig_tick(self))
        held = getattr(self, "_spektr_buf", "")
        at = getattr(self, "_spektr_buf_at", None)
        if held and at is not None and time.monotonic() - at >= delay:
            self._spektr_buf, self._spektr_buf_at = "", None
            tokens.extend(orig_feed(self, held))
        return tokens

    XTermParser.feed, XTermParser.tick = _feed, _tick
    XTermParser._spektr_late_replies = True


def _render_spans_only(self, console) -> str:
    """Textual's ``ChopsUpdate.render_segments``, cut on the left too: Textual writes a chop from its left edge whatever the span, so one banner cell repainted the picture row from column 1 and wiped the pixels there."""
    from rich.control import Control

    out: list[str] = []
    move_to = Control.move_to
    last_y = self.spans[-1][0]
    for y, x1, x2 in self.spans:
        for end, (x, strip) in zip(self.chop_ends[y], self.chops[y].items()):
            if strip is None or x >= x2 or end <= x1:
                continue
            left = max(x, x1)
            if left > x or end > x2:
                strip = strip.crop(left - x, min(end, x2) - x)
            out.append(move_to(left, y).segment.text)
            out.append(strip.render(console))
        if y != last_y:
            out.append("\n")
    return "".join(out)


try:
    from textual._compositor import ChopsUpdate as _ChopsUpdate

    _ChopsUpdate.render_segments = _render_spans_only
except Exception:  # noqa: BLE001 — a Textual laid out differently: its own repaint stays
    pass


#: The font list's last entry: opens the free fonts (Spektr._pick_google_font).
_MORE = "more:google"

class Spektr(App):
    CSS = """
    Screen { layers: base overlay banners; background: #000000; overflow: hidden hidden; }
    /* The visualiser fills whatever it is given and never scrolls: a
       scrollbar down its right edge covers a column of the picture, and
       there is nothing above or below the frame to scroll to. */
    AudioVisualizer {
        layer: base;
        height: 1fr;
        overflow: hidden hidden;
        scrollbar-size: 0 0;
    }

    Picker, SettingsPanel, NamePrompt, HelpPanel, WelcomePanel {
        layer: overlay;
        dock: right;
        width: auto;
        height: 100%;
        background: transparent;
        max-width: 100%;
    }
    Picker > #panel, SettingsPanel > #panel, NamePrompt > #panel, HelpPanel > #panel,
    WelcomePanel > #panel {
        height: 100%;
        max-width: 100vw;
        background: $surface;
        border-left: tall $accent;
        padding: 0 1;
    }
    /* A panel with a short list ends where its words end: run to the floor, it was a band of
       empty card under the keys. The long pickers keep the full height for their lists. */
    SettingsPanel > #panel, NamePrompt > #panel, HelpPanel > #panel, WelcomePanel > #panel {
        height: auto;
        max-height: 100%;
        border-bottom: tall $accent 30%;
    }
    /* Picker lists fifty mode names; SettingsPanel holds eight rows with short
       notes. Both used to share one 32-wide rule, which was fine for the
       settings notes and far too narrow for what the mode picker showed then —
       a blurb per mode, some past sixty characters, every one of them wrapping
       into a jumbled paragraph. The blurbs are no longer shown here (see
       action_pick_mode), so the width is now set by the longest mode NAME plus
       the current-item marker, with room for the theme picker's swatches. Kept
       separate from SettingsPanel because the two still don't want the same
       number. */
    Picker > #panel {
        width: 48;
    }
    SettingsPanel > #panel {
        width: 48;
    }
    NamePrompt > #panel {
        width: 42;
    }
    /* What the row you are on does: its own box under the list, so a long
       explanation wraps to the box and not to the edge of the panel. */
    /* The list takes what is left, no taller than its rows (set on mount),
       so what a row does sits right under it; on a short terminal the list
       scrolls and the explanation keeps its room. */
    SettingsPanel #about {
        height: auto;
        max-height: 12;
        padding: 0 1;
        border-top: solid $accent 30%;
        color: $text-muted;
    }
    /* The help panel is two columns — a key and what it does — where the
       others are one, so it needs the room. It was in none of these rules
       when it was added, which is not a panel that looks slightly wrong: with
       no `layer: overlay` and no width it mounted into the screen's own
       vertical layout at full size, pushed the Header and Footer off, and
       drew nothing, because its background is transparent and only #panel
       carries a surface. Pressing `h` looked exactly like a key that hides
       the chrome. */
    HelpPanel > #panel {
        width: 58;
    }
    WelcomePanel > #panel {
        width: 52;
    }
    Picker #title, SettingsPanel #title, NamePrompt #title, HelpPanel #title, WelcomePanel #title {
        color: $accent;
        text-style: bold;
        padding: 1 0 0 0;
    }
    Picker Input, SettingsPanel Input, NamePrompt Input {
        border: none;
        background: $surface;
        padding: 0;
        margin: 0 0 1 0;
        /* An Input is three rows tall by default, for its border. With no
           border that was two blank rows under the filter, and three with
           the margin, before the list began. */
        height: 1;
    }
    /* A warning over the whole list, under the title: not every font fits
       TTY or Lyrics. */
    Picker #note {
        height: auto;
        padding: 0 1;
        margin: 0 0 1 0;
        color: $warning;
    }
    /* The box under the list that says what the highlighted item is: the
       same box in every panel, as the settings panel has it. */
    Picker #about, NamePrompt #about, HelpPanel #about {
        height: auto;
        max-height: 8;
        padding: 0 1;
        border-top: solid $accent 30%;
        color: $text-muted;
    }
    /* A window a few columns wide left the list none, and Textual's list ends the app there. */
    OptionList { min-width: 12; }
    Picker OptionList, SettingsPanel OptionList, HelpPanel OptionList {
        background: $surface;
        border: none;
        height: 1fr;
        scrollbar-size-vertical: 1;
    }
    SettingsPanel OptionList, HelpPanel OptionList {
        height: auto;
    }
    /* The keys: their own row, set apart from what the row does, each key a cap (ui/keys.py). */
    Picker #hint, SettingsPanel #hint, NamePrompt #hint, HelpPanel #hint, WelcomePanel #hint {
        color: $text-muted;
        padding: 0 1;
        margin: 1 0;
    }
    WelcomePanel #about {
        height: auto;
        padding: 1 0;
    }
    /* The font list: a card floating at the right, 80 % tall (it holds the font list and the
       fonts' care since 2026-12-09; a fixed height so it does not jump as the filter cuts), so the lyrics
       it previews stay in sight. No dimming
       behind it: the picture is drawn round the card's box (banner_regions), and a dim layer
       would only flicker under it. */
    FontPicker {
        width: auto;
        align: right middle;
    }
    FontPicker > #panel {
        width: 66;
        height: 80%;
        margin: 0 2 0 0;
        padding: 1 3;
        border: round $accent;
    }
    FontPicker #title { text-align: center; width: 100%; padding: 0 0 1 0; }
    FontPicker Input {
        border: round $accent 40%;
        height: 3;
        padding: 0 1;
        margin: 0 0 1 0;
    }
    FontPicker OptionList { height: 1fr; border: none; }
    FontPicker #tabs { width: 100%; content-align: center middle; margin: 0 0 1 0; }
    FontPicker #about {
        border-top: solid $accent 30%;
        padding: 1 1 0 1;
        margin: 1 0 0 0;
        height: auto;
        max-height: 6;
    }
    FontPicker #foot {
        width: 100%;
        content-align: center middle;
        color: $text-muted;
        border-top: solid $accent 30%;
        padding: 1 0 0 0;
        margin: 1 0 0 0;
    }
    FontPicker #hint { margin: 1 0 0 0; width: 100%; content-align: center middle; }
    """

    TITLE = "spektr"
    SUB_TITLE = "system audio, drawn in the terminal"

    ENABLE_COMMAND_PALETTE = False

    BINDINGS = [
        Binding("m,space", "cycle_mode", "Mode"),
        Binding("M", "cycle_mode(-1)", "Prev mode", show=False),
        Binding("v", "pick_mode", "Modes"),
        Binding("l", "loadout", "Loadout"),
        Binding("t", "pick_theme", "Themes"),
        Binding("F", "pick_font", "Font", show=False),
        Binding("c", "settings", "Settings"),
        Binding("T", "cycle_theme", "Next theme", show=False),
        Binding("f", "toggle_chrome", "Full screen", show=False),
        Binding("d", "next_source", "Next source", show=False),
        Binding("D", "default_source", "Default output", show=False),
        Binding("r", "reload", "Reload themes + plugins", show=False),
        Binding("s", "toggle_shuffle", "Shuffle"),
        Binding("ctrl+s", "shuffle_now", "Shuffle now", show=False),
        Binding("left_square_bracket", "gain(-1)", "Sens -", show=False),
        Binding("right_square_bracket", "gain(1)", "Sens +", show=False),
        Binding("g", "gate(-1)", "Gate -", show=False),
        Binding("G", "gate(1)", "Gate +", show=False),
        Binding("h,question_mark", "help", "Help"),
        Binding("p", "show_perf", "Frame time and FPS", show=False),
        Binding("q", "quit", "Quit"),
    ]

    def __init__(
        self,
        device=None,
        settings: config.Settings | None = None,
        allow_mic: bool = False,
        config_dir=None,
        startup_notes: list[str] | None = None,
        last_crash=None,
    ):
        super().__init__()
        _safe_filters(self)
        _swallow_late_replies(self)
        _coalesce_sync_frames(self)
        self._banners: banner.BannerRack | None = None
        self._held_notices: list[banner.Notice] = []
        self._welcoming = False     # the first start's question is coming or up: notices wait for its answer
        self._startup_notes = startup_notes or []
        self._last_crash = last_crash
        self._device = device
        self._allow_mic = allow_mic
        self._config_dir = config_dir
        # Songs that ended with no words, noted next to the settings, on this machine only.
        from pathlib import Path

        lyrics.MISS_LOG = Path(config_dir or config.config_dir()) / "lyrics-misses.txt"
        self._glow_said: str | None = None
        self.settings = (settings or config.load(config_dir)).clamp()
        self._overlay = None
        self._shuffle_timer = None
        self._cue = BarCue()
        self._cue_poll = None
        self._shuffle_count = 0
        self._shuffle_next: str | None = None
        self._np_warned = False
        self._loadouts = loadouts_module.load(config_dir)
        self._capture_status = self.SUB_TITLE
        self._now_playing: str | None = None
        self._shuffle_track: str | None = None
        self._lyric_tasks: set[asyncio.Task] = set()
        self._lyrics_clock = lyrics.LyricsClock()
        self._lyrics_state = "off"
        self._lyrics_again = 0.0           # when to ask again after no site could be reached
        self._lyrics_key: tuple[str, str] | None = None
        self._lyrics_asked = 0.0            # the song's length as the last lookup was given it
        self._lyrics: lyrics.Lyrics | None = None
        self._lyrics_song: nowplaying.Track | None = None

    def compose(self) -> ComposeResult:
        yield Header()
        yield AudioVisualizer(
            device=self._device,
            settings=self.settings,
            allow_mic=self._allow_mic,
            config_dir=self._config_dir,
            id="viz",
        )
        yield Footer()
        self._tip_board = TipBoard()
        yield self._tip_board
        if self._wants_splash():
            self._splash = Splash()
            yield self._splash

    def _wants_splash(self) -> bool:
        if not self.settings.splash or self.settings.barebones:
            return False
        return getattr(self, "splash_headless", False) or not self.is_headless

    @property
    def splash_up(self) -> bool:
        splash = getattr(self, "_splash", None)
        return splash is not None and not splash.gone

    @property
    def splash_covers(self) -> bool:
        """The splash hides the whole screen (up and not yet leaving)."""
        splash = getattr(self, "_splash", None)
        return splash is not None and splash.covers

    @property
    def viz(self) -> AudioVisualizer:
        return self.query_one(AudioVisualizer)

    def _guard(self, callback):
        """A timer's callback that does nothing once the picture is gone."""
        if callback is None:
            return None
        import inspect

        from textual.app import ScreenStackError
        from textual.css.query import NoMatches

        def gone() -> bool:
            try:
                return not self.query(AudioVisualizer)
            except ScreenStackError:
                return True

        if inspect.iscoroutinefunction(callback):
            async def run_async(*a, **k):
                try:
                    return await callback(*a, **k)
                except (NoMatches, ScreenStackError):
                    if gone():
                        return None
                    raise
            return run_async

        def run(*a, **k):
            try:
                return callback(*a, **k)
            except (NoMatches, ScreenStackError):
                if gone():
                    return None
                raise
        return run

    def set_timer(self, delay, callback=None, *args, **kwargs):
        return super().set_timer(delay, self._guard(callback), *args, **kwargs)

    def set_interval(self, interval, callback=None, *args, **kwargs):
        return super().set_interval(interval, self._guard(callback), *args, **kwargs)

    def notify(self, message: str, *, title: str = "", severity: str = "information",
               timeout: float | None = None, markup: bool = True) -> None:
        """Every notice goes to spektr's own banners, not Textual's toasts."""
        self.post_message(banner.Notice(str(message), title, severity, timeout, markup))

    def on_notice(self, notice: banner.Notice) -> None:
        rack = getattr(self, "_banners", None)
        if self._exit:
            return      # closing: a banner can no longer be mounted, and trying ended spektr with an error
        if rack is None or self._welcoming:
            self._held_notices.append(notice)
        else:
            rack.raise_notice(notice)

    def _show_held_notices(self) -> None:
        """What came up before there was a rack, or behind the welcome question: the newest of each kind."""
        held = {banner.key_of(n.title, n.message): n for n in self._held_notices}
        self._held_notices.clear()
        for notice in held.values():
            self._banners.raise_notice(notice)

    @property
    def banners_up(self) -> bool:
        rack = getattr(self, "_banners", None)
        return rack is not None and rack.showing

    @property
    def banners_moving(self) -> bool:
        """A banner unfolding or folding: then Textual paints everything (text), or the picture is sent again at once (pixels)."""
        rack = getattr(self, "_banners", None)
        return rack is not None and any(
            b._motion is not None or b.leaving for b in rack.query(banner.Banner))

    def banner_regions(self) -> list:
        """The boxes Textual draws over the picture: the banners, and an open side panel (a
        picker, settings, help). The picture is written straight to the terminal round them, as
        pixels when pixels are on; Textual draws only inside them. A panel used to hand the whole
        screen back to Textual, so every mode dropped from pixels to text while one was open."""
        rack = getattr(self, "_banners", None)
        boxes = []
        for b in ([] if rack is None else rack.query(banner.Banner)):
            # Glass (minimal): only the letters' cells are Textual's; the picture runs round them.
            boxes.extend(b.glass_boxes() if b.glass() else [b.region])
        panel = self._overlay
        if panel is not None:
            inner = panel.query("#panel")
            box = inner.first().region if inner else panel.region
            if box.width and box.height:
                boxes.append(box)
        return boxes

    def on_mount(self) -> None:
        self.run_worker(lambda: fonts.load_user_fonts(self._config_dir), thread=True,
                        group="fonts", exclusive=True)
        self._banners = banner.BannerRack(id="banners")
        self.screen.mount(self._banners)
        self._welcoming = bool(getattr(self.settings, "_first_run", False))
        if not self._welcoming:
            self._show_held_notices()
        self._ask_for_synchronized_output()
        if not self.settings.chrome:
            self._set_chrome(False)
        self._rearm_chrome()
        self.viz.on_mode_disabled = self._mode_disabled
        self.set_timer(1.5, self._show_status_after_splash)
        if self.settings.shuffle:
            self._start_shuffle()
        self.set_interval(NOWPLAYING_POLL_SECONDS, self._poll_now_playing)
        self.set_interval(LYRICS_POLL_SECONDS, self._poll_lyrics)
        if self._startup_notes:
            self.set_timer(2.0, self._show_startup_notes)
        if self._last_crash is not None:
            self.set_timer(2.5, self._show_last_crash)
        self.call_after_refresh(self._apply_glow_on_start)
        self._tip_at = time.monotonic() + tips_mod.FIRST_AFTER_S
        self._tip_picker = tips_mod.TipPicker()
        self.set_interval(2.0, self._maybe_tip)
        if getattr(self.settings, "_problem", None):
            self.set_timer(2.5, self._show_config_problem)
        if self._welcoming:
            self.set_timer(1.6, self._offer_preset)

    def _offer_preset(self) -> None:
        """First start only: the welcome panel's one question (ui/welcome.py, presets.py)."""
        if self.splash_up or self._overlay is not None:
            self.set_timer(0.2, self._offer_preset)
            return
        self._open_overlay(WelcomePanel(self.settings.theme), self._answer_preset)

    def _answer_preset(self, yes: bool) -> None:
        """Yes: the maker's setup, through the same setters the settings panel uses."""
        self.settings._first_run = False
        if yes:
            self._apply_preset()
        self._save_settings()
        self._end_welcome()
        said = "the maker's setup is on" if yes else "spektr's defaults it is"
        self.notify(f"{said} · theme {self.settings.theme} · c changes anything", timeout=4)

    def _end_welcome(self) -> None:
        """The question is off the screen: the notices that waited behind it come up."""
        self._welcoming = False
        if not self._exit:
            self._show_held_notices()

    def _apply_preset(self) -> None:
        from .. import presets

        viz = self.viz
        setters = {
            "fps": lambda v: viz._retime(v, requested=True),
            "bands": viz.set_bands,
            "motion": viz.set_motion,
            "react": viz.set_react,
            "pixels": viz.set_pixels,
            "morph": viz.set_morph,
            "sensitivity": viz.set_sensitivity,
            "gate": viz.set_gate,
            "shuffle_scope": self._set_shuffle_scope,
            "shuffle_timing": self._set_shuffle_timing,
            "transparent_background": viz.set_transparent_background,
            "chrome_mode": self._set_chrome_mode,
            "splash": self._set_splash,
            "startup_check": self._set_startup_check,
            "tips": self._set_tips,
            "lyrics_lookup": self._set_lyrics_lookup,
            "lyrics_script": self._set_lyrics_script,
            "lyrics_align": self._set_lyrics_align,
            "lyric_line_backdrop": self._set_lyric_line_backdrop,
            "lyric_line_font": self._set_lyric_line_font,
            "fine_modes": self._set_fine_modes,
            "eco": self._set_eco,
            "barebones": self._set_barebones,
            "banner_style": self._set_banner_style,
            "cells": self._set_cells,
        }
        for key, value in presets.differs(self.settings).items():
            fn = setters.get(key)
            if fn is None:
                setattr(self.settings, key, value)
            else:
                fn(value)

    def _show_config_problem(self) -> None:
        banner.show(
            self, "settings file", [("settings", self.settings._problem)],
            hint="docs/debugging.md#settings-file", severity="warning", timeout=15,
        )

    def _maybe_tip(self) -> None:
        """Now and then, one tip through the empty end of the footer: never over a panel, never in barebones."""
        board = getattr(self, "_tip_board", None)
        if board is None or not self.settings.tips or board.showing or self._overlay is not None:
            return
        if getattr(self.settings, "barebones", False) or time.monotonic() < self._tip_at:
            return
        spot = self._tip_spot()
        if spot is None:
            return
        text = self._tip_picker.next(self)
        self._tip_at = time.monotonic() + random.uniform(*tips_mod.GAP_S)
        if text:
            board.run(text, *spot)

    def _tip_spot(self):
        """Where a tip can go: the empty right end of the footer, past its last key, in the footer's own colours."""
        from textual.widgets._footer import FooterKey

        try:
            footer = self.query_one(Footer)
        except Exception:  # noqa: BLE001
            return None
        if not footer.display or footer.region.height == 0:
            return None
        keys = [k.region for k in footer.query(FooterKey) if k.region.width]
        right = max((r.right for r in keys), default=0)
        x = right + 3
        width = min(tips_mod.MAX_WIDTH, footer.region.right - x - 1)
        if width < tips_mod.MIN_WIDTH:
            return None
        colour = footer.styles.color
        back = footer.styles.background
        fg = colour.hex if colour.a > 0 else self.viz.palette.theme.fg
        bg = back.hex if back.a > 0 else (self.viz.palette.theme.bg or "#000000")
        return x, width, fg, bg

    def _set_tips(self, on: bool) -> None:
        self.settings.tips = on is not False
        if not self.settings.tips and getattr(self, "_tip_board", None) is not None:
            self._tip_board.stop()
        self._save_settings()

    def _show_last_crash(self) -> None:
        from ..doctor import _redact

        banner.show(
            self, "spektr crashed last time",
            banner.note_rows([_redact(f"A report is saved at {self._last_crash}"),
                              "spektr --crash-report prints it. Send it to the developer, it says why."]),
            hint="github.com/MrEmoji27/spektr/issues", severity="warning", timeout=12,
        )

    def _handle_exception(self, error: Exception) -> None:
        """An exception that ends the app: write the crash report first, then let Textual go."""
        from .. import crash

        crash.from_exception("crash", error, config_dir=self._config_dir)
        super()._handle_exception(error)

    def _show_startup_notes(self) -> None:
        banner.show(
            self, "this terminal", banner.note_rows(self._startup_notes),
            hint=f"{banner.GUIDE_HINT}\nturn off: settings, check on start",
            severity="warning", timeout=12,
        )

    def _display(self, screen, renderable) -> None:
        """Textual's own paint pass, with one addition: the visualiser puts its cells back inside the same write (``_end_update``)."""
        self._riding = (renderable,)
        try:
            super()._display(screen, renderable)
        finally:
            if self._riding is not None:
                # Textual wrote nothing (headless, a batch, no driver): only forget, as before.
                self._riding = None
                try:
                    self.viz.note_textual_paint(renderable)
                except Exception:  # noqa: BLE001 — not mounted yet, or on the way out
                    pass

    def _end_update(self) -> None:
        """Before Textual's end-of-frame marker: the picture's cells it painted over go back, in the same write."""
        riding, self._riding = getattr(self, "_riding", None), None
        if riding is not None:
            try:
                self.viz.ride_along(riding[0])
            except Exception:  # noqa: BLE001 — not mounted yet, or on the way out
                pass
        super()._end_update()

    def on_resize(self, event) -> None:
        """The cell count changed: maybe the font size did too (zoom, ctrl+scroll), and the cell size in pixels was asked only at start (termcaps.py)."""
        timer = getattr(self, "_cell_ask_timer", None)
        if timer is not None:
            timer.stop()
        self._cell_ask_timer = self.set_timer(CELL_ASK_S, self._ask_cell_size)

    def _ask_cell_size(self) -> None:
        """``CSI 16 t`` again."""
        self._cell_ask_timer = None
        caps = getattr(self, "termcaps", None)
        driver = getattr(self, "_driver", None)
        if getattr(caps, "cell_px", None) is None or driver is None:
            return
        if getattr(driver, "is_inline", False) or getattr(driver, "is_headless", False):
            return
        try:
            driver.write("\x1b[16t")
            driver.flush()
        except Exception:  # noqa: BLE001
            pass

    def _ask_for_synchronized_output(self) -> None:
        """Ask the terminal whether it can present a whole frame at once."""
        if sys.platform != "win32":
            return
        driver = getattr(self, "_driver", None)
        if driver is None or getattr(driver, "is_inline", False) or getattr(driver, "is_headless", False):
            return
        try:
            driver.write("\x1b[?2026$p")
            driver.flush()
        except Exception:
            pass

    def _mode_disabled(self, name: str, message: str) -> None:
        """A mode failed repeatedly and was quarantined."""
        banner.show(self, "mode stopped", [(name, message)], hint="spektr plugins doctor",
                    severity="error")

    def mode_shown(self, name: str) -> None:
        """The visualiser switched mode. A lyric mode gets the tighter glow (glow.tighten), once the
        mode has held for a moment: running the mode list over lyric modes would reload the
        terminal's shader at every step."""
        timer = getattr(self, "_glow_fit_timer", None)
        if timer is not None:
            timer.stop()
        self._glow_fit_timer = self.set_timer(0.6, lambda: self._fit_glow(name))

    def _fit_glow(self, name: str) -> None:
        if not self.settings.glow or self.viz.mode_name != name:
            return
        from .. import glow
        try:
            glow.tighten(name in mode_registry.LYRIC_MODES, self._config_dir)
        except Exception:  # noqa: BLE001 - the glow is a nicety
            pass

    def on_unmount(self) -> None:
        from .. import glow
        try:
            glow.tighten(False, self._config_dir)
            glow.cleanup(self._config_dir)
        except Exception:  # noqa: BLE001
            pass
        self._write_settings()

    def _save_settings(self) -> None:
        """Persist the current settings immediately."""
        self._write_settings()

    def _write_settings(self) -> None:
        """Write the settings file. (``config.save`` keeps the bar count eco has cut.)"""
        config.save(self.settings, config_dir=self._config_dir)

    def _open_overlay(self, widget, on_done) -> None:
        """Mount a Picker/SettingsPanel and route its completion to on_done."""
        self._close_overlay()

        def finished(*args) -> None:
            if self._overlay is widget:
                self._overlay = None
            on_done(*args)
            widget.remove()

        widget._on_done = finished
        self._overlay = widget
        self.mount(widget)
        self.call_after_refresh(self._clear_banners_off, widget)

    def _clear_banners_off(self, panel, looks: int = 40) -> None:
        """Fold away the plain notices lying over a panel that has just opened. A warning stays.
        A busy machine may not have laid the panel out yet: then it looks again a moment later."""
        rack = getattr(self, "_banners", None)
        if rack is None or self._overlay is not panel:
            return
        inner = panel.query("#panel")
        box = inner.first().region if inner else panel.region
        if not box.area and looks:
            self.set_timer(0.05, lambda: self._clear_banners_off(panel, looks - 1))
            return
        for note in rack.query(banner.Banner):
            if note.severity == "information" and note.region.overlaps(box):
                note.dismiss()

    def _close_overlay(self) -> None:
        w = self._overlay
        if w is not None:
            self._overlay = None
            w._on_done = None
            w.remove()
            if isinstance(w, WelcomePanel):
                self._end_welcome()

    def check_action(self, action, parameters) -> bool:
        return self._overlay is None

    def action_cycle_mode(self, step: int = 1) -> None:
        self.notify(f"mode — {self.viz.cycle_mode(step)}", timeout=1)
        self._save_settings()

    def action_pick_mode(self) -> None:
        viz = self.viz
        labels = {
            m.name: (f"·{m.plugin}" if m.is_plugin else m.group)
            for m in mode_registry.listed()
        }
        about = {m.name: _about_mode(m) for m in mode_registry.listed()}
        shown = {m.name: mode_registry.label(m.name) for m in mode_registry.listed()}

        def done(choice: str | None) -> None:
            if choice is None:
                viz.cancel_mode_preview()
            else:
                viz.set_mode(choice)
                viz.commit_mode(dissolve=True)
                self._save_settings()

        self._open_overlay(
            Picker(
                "visualizers",
                viz.mode_names,
                current=viz.mode_name,
                on_preview=viz.preview_mode,
                labels=labels,
                display=shown,
                about=about,
            ),
            done,
        )

    def action_pick_theme(self) -> None:
        viz = self.viz

        def done(choice: str | None) -> None:
            if choice is None:
                viz.cancel_theme_preview()
            else:
                note = viz.apply_theme(choice)
                viz.commit_theme()
                self._save_settings()
                self.notify(f"theme — {note}", timeout=2)

        labels, about = {}, {}
        for name in viz.theme_names:
            theme = viz._themes.get(name)
            if name == XMAS_THEME:
                labels[name] = "this mode"
                about[name] = ("Christmas Tree's own colours: green boughs, red bulbs, a gold star, "
                               "each present its own colour. Only for this mode; the others keep "
                               "the theme you pick.")
                continue
            if theme is None:
                labels[name] = "follows"
                about[name] = ("Follows your terminal's own colours, and changes "
                               "when the terminal's theme does.")
                continue
            light = palette_mod._luminance(theme.bg) > 0.5
            labels[name] = "light" if light else "dark"
            said = ("A light theme: it looks best in a terminal with a light "
                    "background." if light else "A dark theme.")
            if theme.animated:
                said += " Its colours drift slowly across the picture."
            about[name] = said

        self._open_overlay(
            Picker(
                "themes",
                viz.theme_names,
                current=viz.theme_name,
                on_preview=viz.preview_theme,
                labels=labels,
                about=about,
            ),
            done,
        )

    def action_pick_font(self) -> None:
        """The font of the mode on screen, picked from a list that previews as you move, as the
        tablet's font sheet does (2026-12-03). Lyrics and
        Lyric Line take a style (and Lyric Line a grid font too); TTY takes its own. Any other mode
        draws its own letters: a note says so."""
        viz = self.viz
        mode = viz.mode_name
        s = self.settings
        if mode not in fontstyles.REFUSED:
            self.notify(f"font — {mode} draws its own letters. Fonts are for Lyrics, Lyric Line "
                        "and TTY: switch to one and press Shift+F.", timeout=5)
            return
        tty = mode == "TTY"
        ownfonts.scan(fresh=True)                 # a file dropped in since the last look
        styles = list(fontstyles.offered(mode))
        labels, about, display, sections = {}, {}, {}, {}
        # In sections, in this order: the styles, Lyric Line's
        # letters, your fonts (downloaded or your own files, each with its size), the free ones.
        built = [st for st in styles if ownfonts.find(st) is None]
        yours = [st for st in styles if ownfonts.find(st) is not None]
        grid = mode == "Lyric Line"
        letters = ["grid:" + key for key in lyric_fonts()] if grid else []
        items = [*built, *letters, *yours]
        sections.update({st: "styles" for st in built})
        sections.update({k: "letters" for k in letters})
        sections.update({st: "yours" for st in yours})
        for k in letters:
            display[k] = "letters: " + _font_label(k[5:])
            labels[k] = "grid"
            about[k] = ("Drawn in the grid's own cells, in this letter font: Latin "
                        "only. A line in another script is written in real text.")
        for style in styles:
            own = ownfonts.find(style)
            if own is not None:
                display[style] = own.family
                got = googlefonts.is_downloaded(own)
                labels[style] = ("Google · " if got else "your file · ") + _size(_file_size(own.path))
                if got:
                    about[style] = (f"{own.family}, from Google Fonts: real text, drawn by spektr. "
                                    "Delete removes it, as Enter got it.")
                    continue
                about[style] = (f"Your font, {own.path.name}: real text, drawn by spektr. A line in "
                                "a script it has no letters for is written in Clean." + (
                                    " One width a letter, so TTY takes it." if tty else "")
                                + " Ctrl+O opens its folder.")
                continue
            faces = fontstyles.FACES.get(style, {})
            labels[style] = faces.get("latin", ("system",))[0] if style != "terminal" else "grid"
            if style == "terminal":
                about[style] = ("The grid's own letters, drawn by your terminal's font: any script "
                                "your font has." + (" Pick a letter font under it." if grid else ""))
            else:
                by_script = " · ".join(f"{v[0]} ({k})" for k, v in faces.items()) or "the system's face"
                about[style] = f"{by_script}. Other scripts in clean."
        items.append(_MORE)
        sections[_MORE] = "free"
        display[_MORE] = "get more fonts…"
        labels[_MORE] = f"{len(googlefonts.families()):,} · Google Fonts"
        about[_MORE] = (f"{len(googlefonts.families())} free fonts. Stop on one to see it on the lyrics; "
                        "Enter keeps it. Google sees the font's name and your address, nothing else.")
        blocked = viz.fonts_blocked()
        if blocked:
            about[_MORE] = (f"{len(googlefonts.families())} free fonts. Enter keeps one for when fonts can show. "
                            "Google sees the font's name and your address, nothing else.")
        # The list still opens (a pick is kept for when pixels can show it), but says why
        # nothing on screen changes: it said nothing, and a pick looked broken (2026-12-25).
        works = "Only terminal and the letters under it change" if grid else "Only terminal changes"
        note = " ".join(filter(None, (self._blocked_note(f"{works} the words now."), self._font_note(mode))))
        was = (s.lyric_style, s.tty_style, s.lyric_line_font)
        if tty:
            current = s.tty_style
        elif grid and s.lyric_style == "terminal":
            current = "grid:" + s.lyric_line_font
        else:
            current = s.lyric_style

        def put(choice: str) -> None:
            if choice == _MORE:
                return
            if choice.startswith("grid:"):
                s.lyric_line_font, s.lyric_style = choice[5:], "terminal"
            elif tty:
                s.tty_style = choice
            else:
                s.lyric_style = choice
            viz.redraw()

        def let_go(fonts) -> None:
            """Off the screen first, then out of Windows and off the disk: the lyrics move to the
            plain style before the face they draw in is unloaded, never a frame without it."""
            nonlocal was
            gone = {f.style for f in fonts}
            # What Esc goes back to must not be a font that is gone either.
            was = (was[0] if was[0] not in gone else "clean",
                   was[1] if was[1] not in gone else "pixel", was[2])
            if s.lyric_style in gone:
                s.lyric_style = "clean"
            if s.tty_style in gone:
                s.tty_style = "pixel"
            viz.redraw()
            for f in fonts:
                googlefonts.remove(f)
            self._save_settings()

        def remove(choice: str) -> bool:
            own = ownfonts.find(choice)
            if own is None or not googlefonts.is_downloaded(own):
                self.notify("font — only fonts got from Google Fonts are removed here; your own "
                            "files stay in the fonts folder (Ctrl+O opens it)", timeout=4)
                return False
            let_go([own])
            self.notify(f"font — {own.family} removed", timeout=2)
            return True

        def remove_all() -> list:
            got = [f for f in ownfonts.scan() if googlefonts.is_downloaded(f)]
            if not got:
                self.notify("font — no downloaded fonts; your own files stay (Ctrl+O)", timeout=3)
                return []
            let_go(got)
            self.notify(f"font — {len(got)} downloaded font{'s' * (len(got) != 1)} removed", timeout=3)
            return [f.style for f in got]

        def foot() -> str:
            mine = ownfonts.scan()
            room = sum(_file_size(f.path) for f in mine)
            if not mine:
                return "none of yours yet   [b]ctrl+o[/b] folder"
            return (f"{len(mine)} font{'s' * (len(mine) != 1)} · {_size(room)}   [b]ctrl+o[/b] folder"
                    "   [b]ctrl+x[/b] remove all")

        def done(choice: str | None) -> None:
            if choice is None:
                s.lyric_style, s.tty_style, s.lyric_line_font = was
                viz.redraw()
                return
            if choice == _MORE:
                s.lyric_style, s.tty_style, s.lyric_line_font = was
                viz.redraw()
                self.call_later(self._pick_google_font, mode)
                return
            put(choice)
            self._save_settings()
            shown = display.get(choice, choice)
            if blocked and not choice.startswith("grid:") and choice != "terminal":
                self.notify(f"font — {shown} kept, not shown yet: {blocked}", timeout=6)
                return
            self.notify(f"font — {shown}", timeout=2)

        self._open_overlay(
            FontPicker(f"font  {mode}", items, current=current, on_preview=put, labels=labels,
                       about=about, display=display, note=note, on_remove=remove,
                       sections=sections, foot=foot, on_remove_all=remove_all,
                       on_folder=lambda: _open_folder(ownfonts.folder()),
                       hint="↑↓ preview · ⏎ keep · del remove · esc cancel"),
            done,
        )

    def _pick_google_font(self, mode: str) -> None:
        """The free fonts of Google Fonts (googlefonts.py), for the lyric mode on screen. The one
        under the cursor is fetched after a short rest (no download a key press while scrolling)
        and shown at once; Enter keeps it in the fonts folder, Esc drops it and puts the old font
        back, Delete removes one kept before. TTY lists the monospaced ones."""
        viz, s = self.viz, self.settings
        tty = mode == "TTY"
        fams = [f for f in googlefonts.families() if f.mono or not tty]
        kept = {f.family.lower() for f in ownfonts.scan() if googlefonts.is_downloaded(f)}
        names = [f.name for f in fams]
        labels = {f.name: ("downloaded" if f.name.lower() in kept else f.category) for f in fams}
        blocked = self._blocked_note("Enter keeps a font for when they can.")
        does = "Enter keeps it." if blocked else "Stop on it to see it on the lyrics; Enter keeps it."
        about = {f.name: f"{f.category} · {', '.join(f.scripts[:6])} · {f.licence}. {does}" for f in fams}
        was = (s.lyric_style, s.tty_style)
        state = {"want": None, "timer": None, "shown": None}

        def show(name: str, font) -> None:
            if state["want"] != name:
                return
            state["shown"] = font
            if tty:
                s.tty_style = font.style
            else:
                s.lyric_style = font.style
            viz.redraw()

        def failed(name: str, why: str) -> None:
            if state["want"] == name:
                self.notify(f"font — {name}: {why}", severity="warning", timeout=4)

        def fetch(name: str) -> None:
            try:
                font = googlefonts.preview(name)
            except googlefonts.FetchError as exc:
                self.call_from_thread(failed, name, str(exc))
                return
            self.call_from_thread(show, name, font)

        def preview(name: str) -> None:
            state["want"] = name
            if state["timer"] is not None:
                state["timer"].stop()
            state["timer"] = self.set_timer(
                0.45, lambda: self.run_worker(lambda: fetch(name), thread=True, group="gfont"))

        def remove(name: str) -> bool:
            own = ownfonts.find(ownfonts.PREFIX + name)
            if own is None or not googlefonts.is_downloaded(own):
                return False
            googlefonts.remove(own)
            labels[name] = next(f.category for f in fams if f.name == name)
            for k, v in (("lyric_style", s.lyric_style), ("tty_style", s.tty_style)):
                if v == own.style:
                    setattr(s, k, "pixel" if k == "tty_style" else "clean")
            self._save_settings()
            self.notify(f"font — {name} removed", timeout=2)
            picker.relabel(name, labels[name])
            return False                  # it stays in the list, to be got again

        def keep(name: str) -> None:
            try:
                previewed = state["shown"].path if state["shown"] and state["shown"].family.lower() == name.lower() else None
                font = googlefonts.keep(name, previewed)
            except googlefonts.FetchError as exc:
                self.call_from_thread(failed_done, name, str(exc))
                return
            self.call_from_thread(kept_done, font)

        def kept_done(font) -> None:
            googlefonts.clear_previews()
            if tty:
                s.tty_style = font.style
            else:
                s.lyric_style = font.style
            self._save_settings()
            viz.redraw()
            why = viz.fonts_blocked()
            self.notify(f"font — {font.family} kept{', not shown yet: ' + why if why else ''} "
                        "(Shift+F lists it; Delete there removes it)", timeout=6 if why else 3)

        def failed_done(name: str, why: str) -> None:
            googlefonts.clear_previews()
            s.lyric_style, s.tty_style = was
            viz.redraw()
            self.notify(f"font — {name}: {why}", severity="warning", timeout=4)

        def done(name: str | None) -> None:
            state["want"] = None
            if state["timer"] is not None:
                state["timer"].stop()
            if name is None:
                googlefonts.clear_previews()
                s.lyric_style, s.tty_style = was
                viz.redraw()
                return
            self.run_worker(lambda: keep(name), thread=True, group="gfont-keep")

        current = next((n for n in names if n.lower() in kept and ownfonts.PREFIX + n in (was[1] if tty else was[0], )), None)
        picker = FontPicker(f"free fonts  {mode}", names, current=current, on_preview=preview,
                            labels=labels, about=about, on_remove=remove,
                            note=((f"{blocked} " if blocked else "")
                                  + "Google Fonts. Google is asked for a font by name and sees this "
                                  "machine's address, as when a web page loads a font."
                                  + (" TTY: monospaced only." if tty else "")),
                            hint="↑↓ look · ⏎ keep · del remove · esc cancel")
        self._open_overlay(picker, done)

    def _blocked_note(self, then: str) -> str:
        """The warning over a font list where no font can show: why, and ``then``, what still works."""
        blocked = self.viz.fonts_blocked()
        if not blocked:
            return ""
        return (f"⚠ Fonts do not show here: {blocked}. {then}"
                + (" Pixels is in Settings." if blocked.startswith("pixels is on") else "")
                + (" Background is in Settings." if blocked.startswith("background") else ""))

    def _not_shown(self) -> str:
        """What a style row adds when no font can show, in two words; "" when they can."""
        try:
            why = self.viz.fonts_blocked()
        except Exception:  # noqa: BLE001 — no widget yet, or on the way out
            return ""
        if not why:
            return ""
        if not textraster.available():
            return " (not shown: Windows only)"
        # Asked last by ``fonts_blocked``, so with a see-through back the sixel part is in order.
        return f" (not shown: {'see-through' if why.startswith('background') else 'needs sixel'})"

    @staticmethod
    def _font_note(mode: str) -> str:
        """The warning over the font list: which fonts ``mode`` will not take, and why. The list
        leaves them out, and a user's own font dropped in the folder just went missing with no word."""
        left = [s for s in fontstyles.STYLES if fontstyles.refusal(s, mode)]
        mine = [f for f in ownfonts.scan() if fontstyles.refusal(f.style, mode)]
        if not left and not mine:
            return ""
        if mode == "TTY":
            head = "⚠ Not every font fits TTY: it is a terminal, every letter one width."
        else:
            head = f"⚠ Not every font fits {mode}."
        parts = [f"{s} ({fontstyles.refusal(s, mode)})" if mode != "TTY" else s for s in left]
        if mine:
            names = ", ".join(f.family for f in mine[:3]) + (" and more" if len(mine) > 3 else "")
            parts.append(f"your {names} ({'not monospaced' if mode == 'TTY' else 'not taken here'})")
        return f"{head} Left out: {', '.join(parts)}."

    def action_cycle_theme(self) -> None:
        self.notify(f"theme — {self.viz.cycle_theme()}", timeout=2)
        self._save_settings()

    def action_new_theme(self) -> None:
        """Live theme editor, starting from whatever is on screen."""
        viz = self.viz
        draft = palette_mod.ThemeDraft(viz.palette.theme, name=viz.theme_name)
        state = {"slot": 0}

        def apply() -> None:
            viz.preview_theme_object(draft.to_theme("preview"))

        def slot_name() -> str:
            return draft.slots[min(state["slot"], len(draft.slots) - 1)]

        def step_slot(delta: int) -> None:
            state["slot"] = (state["slot"] + delta) % len(draft.slots)
            apply()

        def nudge(which: str, amount: float):
            def go(delta: int) -> None:
                draft.nudge(slot_name(), which, delta * amount)
                apply()

            return go

        def show_slot(_v=None) -> str:
            name = slot_name()
            derived = name in palette_mod.ADVANCED_SLOTS and not draft.advanced
            return f"{name}  {draft.hex_of(name)}" + ("  (derived)" if derived else "")

        def component(which: str):
            def show(_v=None) -> str:
                value = draft.component(slot_name(), which)
                filled = int(round(value * 12))
                return f"{'█' * filled}{'·' * (12 - filled)}  {value:.2f}"

            return show

        def show_warning(_v=None) -> str:
            problems = draft.problems()
            return "looks fine" if not problems else f"[!] {problems[0]}"

        def show_slots(_v=None) -> str:
            return "6 — bg and fg editable" if draft.advanced else "4 — bg and fg derived"

        def step_slots(_delta: int) -> None:
            draft.set_advanced(not draft.advanced)
            state["slot"] = min(state["slot"], len(draft.slots) - 1)
            apply()

        def swatches() -> list[tuple[str, str]]:
            """(hex, label) pairs for the picker: the base theme's own colours first, then the named set, deduped by hex keeping the first label."""
            seen: dict[str, str] = {}
            for slot in draft.slots:
                seen.setdefault(draft.hex_of(slot), f"{draft.name} {slot}")
            for name, colour in palette_mod.NAMED_COLOURS.items():
                seen.setdefault(colour, name)
            return list(seen.items())

        def open_picker() -> None:
            def preview(colour: str) -> None:
                draft.set_slot(slot_name(), colour)
                apply()

            def picked(colour: str | None) -> None:
                if colour is not None:
                    draft.set_slot(slot_name(), colour)
                    apply()
                self.call_after_refresh(show_panel)

            self._open_overlay(
                ColourPicker(
                    f"colour — {slot_name()}",
                    [h for h, _ in swatches()],
                    dict(swatches()),
                    current=draft.hex_of(slot_name()),
                    on_preview=preview,
                ),
                picked,
            )

        def open_hex() -> None:
            def got(colour: str | None) -> None:
                if colour is not None:
                    draft.set_slot(slot_name(), colour)
                    apply()
                self.call_after_refresh(show_panel)

            self._open_overlay(
                HexPrompt(
                    f"hex — {slot_name()}",
                    current=draft.hex_of(slot_name()),
                ),
                got,
            )

        def done() -> None:
            def named(name: str | None) -> None:
                if name is None:
                    viz.cancel_theme_preview()
                    return
                final = palette_mod.available_theme_name(name, config_dir=self._config_dir)
                try:
                    palette_mod.save_user_theme(
                        draft.to_theme(final), config_dir=self._config_dir
                    )
                except OSError as exc:
                    viz.cancel_theme_preview()
                    self.notify(f"could not save theme: {exc}", severity="error", timeout=4)
                    return
                viz.reload_themes()
                viz.apply_theme(final)
                viz.commit_theme()
                self.notify(f"saved theme — {final}", timeout=3)

            self._open_overlay(NamePrompt(
                "name this theme", draft.name,
                about="Give your theme a name. It is saved with your themes, "
                      "and t picks it like any other."), named)

        def rows() -> list[Setting]:
            return [
                Setting(
                    "slot", "colour", [], show_slot, None,
                    "which colour the rows below change",
                    step=step_slot,
                    live=lambda: None,
                ),
                Setting("hue", "hue", [], component("h"), None, "",
                        step=nudge("h", 0.02), live=lambda: None),
                Setting("sat", "saturation", [], component("s"), None, "",
                        step=nudge("s", 0.04), live=lambda: None),
                Setting("lum", "lightness", [], component("l"), None, "",
                        step=nudge("l", 0.03), live=lambda: None),
                Setting(
                    "swatches", "swatches", [], str, None,
                    "named colours for the selected slot — the nudge rows "
                    "above still fine-tune",
                    step=lambda delta: self.call_after_refresh(open_picker) if delta > 0 else None,
                    live=lambda: f"→ pick for {slot_name()}",
                ),
                Setting(
                    "hex", "hex", [], str, None,
                    "#rrggbb, #rgb, or a colour name",
                    step=lambda delta: self.call_after_refresh(open_hex) if delta > 0 else None,
                    live=lambda: "→ type a colour",
                ),
                Setting(
                    "slots", "slots", [], show_slots, None,
                    "four is enough for a working theme; six if you want the "
                    "background and text picked by hand",
                    step=step_slots,
                    live=lambda: None,
                ),
                Setting(
                    "visible", "check", [], show_warning, None,
                    "the same rule the test suite applies to built-in themes",
                    step=lambda _d: None,
                    live=lambda: None,
                ),
            ]

        def show_panel() -> None:
            self._open_overlay(SettingsPanel(rows(), {}), done)

        apply()
        show_panel()

    def _set_shuffle_scope(self, scope: str) -> None:
        """Change what shuffle cycles."""
        if scope in config.SHUFFLE_SCOPES:
            self.settings.shuffle_scope = scope
            self._save_settings()

    def _set_shuffle_timing(self, timing: str) -> None:
        if timing not in config.SHUFFLE_TIMINGS:
            return
        self.settings.shuffle_timing = timing
        self._shuffle_track = self._now_playing
        self._stop_shuffle()
        if self.settings.shuffle:
            self._start_shuffle()
        self._save_settings()

    def action_toggle_shuffle(self) -> None:
        self.settings.shuffle = not self.settings.shuffle
        self._save_settings()
        if self.settings.shuffle:
            self._start_shuffle()
            self.notify(f"shuffle on — {self.settings.shuffle_scope}", timeout=2)
        else:
            self._stop_shuffle()
            self.notify("shuffle off", timeout=2)

    def action_shuffle_now(self) -> None:
        """One shuffle step right now, the way shuffle would take it, whether or not shuffle is on."""
        self._shuffle_now()
        if self.settings.shuffle:
            self._stop_shuffle()
            self._start_shuffle()
        else:
            self._shuffle_next = None
            self.viz.expect(None)

    def _start_shuffle(self) -> None:
        if self.settings.shuffle_scope in ("modes", "both"):
            self._pick_shuffle_next()
        if self.settings.shuffle_timing == "track":
            self._shuffle_track = self._now_playing
        elif self._shuffle_timer is None:
            self._shuffle_count = 0
            self._shuffle_timer = self.set_interval(SHUFFLE_MODE_SECONDS, self._shuffle_tick)

    def _shuffle_candidates(self) -> list[str]:
        viz = self.viz
        others = [n for n in viz.mode_names if n != viz.mode_name]
        if not self.settings.lyrics_lookup:
            others = [n for n in others if n not in mode_registry.LYRIC_MODES]
        if viz.eco_active():
            affordable = [n for n in others if viz.affordable(n)]
            others = affordable or others
        return others

    def _pick_shuffle_next(self) -> None:
        """Choose the next shuffle mode now, and tell the widget, so it is warm by the time the switch comes."""
        others = self._shuffle_candidates()
        self._shuffle_next = random.choice(others) if others else None
        self.viz.expect(self._shuffle_next)

    def _stop_shuffle(self) -> None:
        self._shuffle_next = None
        self.viz.expect(None)
        if self._shuffle_timer is not None:
            self._shuffle_timer.stop()
            self._shuffle_timer = None
        self._stop_cue()

    def _stop_cue(self) -> None:
        if self._cue_poll is not None:
            self._cue_poll.stop()
            self._cue_poll = None

    def _shuffle_tick(self) -> None:
        if self._overlay is not None:
            return
        if self.settings.shuffle_timing == "bar":
            if self._cue_poll is None:
                self._cue.arm(time.monotonic())
                self._cue_poll = self.set_interval(1 / 240, self._shuffle_cue)
            return
        self._shuffle_now()

    def _shuffle_cue(self) -> None:
        if self._overlay is None and self._cue.ready(self.viz.analyser.frame, time.monotonic()):
            self._stop_cue()
            self._shuffle_now()

    def _shuffle_now(self) -> None:
        saved = (self.settings.mode, self.settings.theme)
        try:
            self._shuffle_switch()
        finally:
            self.settings.mode, self.settings.theme = saved

    def _shuffle_switch(self) -> None:
        viz = self.viz
        scope = self.settings.shuffle_scope
        self._shuffle_count += 1

        if scope in ("modes", "both"):
            others = self._shuffle_candidates()
            if others:
                chosen = self._shuffle_next
                if chosen not in others:
                    chosen = random.choice(others)
                viz.set_mode(chosen, dissolve=True)
                viz.commit_mode()
                self._pick_shuffle_next()

        theme_due = scope == "themes" or (
            scope == "both" and self._shuffle_count % SHUFFLE_THEME_EVERY == 0
        )
        if theme_due:
            theme_others = [n for n in viz.theme_names if n not in (viz._theme_name, XMAS_THEME)]
            if theme_others:
                viz.apply_theme(random.choice(theme_others), own=False)
                viz.commit_theme()

        self.notify(f"shuffle — {viz.mode_name} · {viz.palette.name}", timeout=2)

    def action_loadout(self, chosen=None) -> None:
        """The one panel for which modes the interface offers."""
        viz = self.viz
        pool = mode_registry.MODES if viz.show_fine else mode_registry.listed()
        offer = [m.name for m in pool if not viz.quarantine.is_disabled(m.name)]
        labels = {m.name: (f"·{m.plugin}" if m.is_plugin else m.group) for m in pool}
        about = {m.name: _about_mode(m) for m in pool}
        shown = {m.name: mode_registry.label(m.name) for m in pool}

        def forget(name: str) -> None:
            self._loadouts.pop(name, None)
            loadouts_module.save(self._loadouts, config_dir=self._config_dir)

        def done(result) -> None:
            if result is None:
                return
            what, names = result
            if what == "save":
                self._name_loadout(names)
                return
            self.settings.loadout = names
            self._write_settings()
            n = len(viz.mode_names)
            self.notify(
                f"loadout off — all {n} modes" if not names
                else f"loadout — {n} mode{'' if n == 1 else 's'}",
                timeout=2)

        self._open_overlay(
            LoadoutPicker(
                "loadout",
                offer,
                chosen=self.settings.loadout if chosen is None else chosen,
                saved=self._loadouts,
                on_delete=forget,
                current=viz.mode_name,
                labels=labels,
                display=shown,
                about=about,
            ),
            done,
        )

    def _name_loadout(self, names: list[str]) -> None:
        """Ask for a name, then hand the panel back with the picks intact."""
        def named(name: str | None) -> None:
            if name:
                if not names:
                    self.notify("nothing to save — a loadout needs a narrower "
                                "pick than every mode", timeout=3)
                else:
                    self._loadouts[name] = names
                    loadouts_module.save(self._loadouts, config_dir=self._config_dir)
                    self.notify(f"saved — {name}", timeout=2)
            self.action_loadout(chosen=names)

        self._open_overlay(NamePrompt(
            "save loadout as…", placeholder="name",
            about="Name this set of modes. It is listed at the top of the "
                  "loadout panel, and space there ticks its modes again."), named)

    def action_reload(self) -> None:
        """Re-read themes and plugins from disk without restarting."""
        from ..plugins import reload_all

        viz = self.viz
        themes = viz.reload_themes()
        viz.quarantine.clear()
        n_fonts = fonts.load_user_fonts(self._config_dir)

        loaded = reload_all(config_dir=self._config_dir)
        ok = sum(1 for p in loaded if p.loaded)
        stale = [p.name for p in loaded if not p.trusted]
        broken = [p.name for p in loaded if p.error]

        parts = [f"{themes} themes", f"{ok} plugins", f"{n_fonts} of your fonts"]
        if fonts.REJECTED:
            parts.append(f"{len(fonts.REJECTED)} fonts skipped: "
                         + ", ".join(f"{name} ({why})" for name, why in fonts.REJECTED))
        if stale:
            parts.append(f"{len(stale)} need re-approval: {', '.join(stale)}")
        if broken:
            parts.append(f"{len(broken)} failed: {', '.join(broken)}")

        if mode_registry.get(viz.mode_name) is None:
            viz.set_mode("Bars")

        self.notify(
            " · ".join(parts),
            severity="warning" if (stale or broken or fonts.REJECTED) else "information",
            timeout=4,
        )

    def action_gain(self, direction: int) -> None:
        """``[`` and ``]``: sensitivity everywhere, the words in Lyrics."""
        if self._nudge_lyrics(direction):
            return
        v = self.viz.nudge_sensitivity(1.35 if direction > 0 else 1 / 1.35)
        self.notify(f"sensitivity ×{v:.2f}", timeout=1)

    def action_gate(self, direction: int) -> None:
        self.viz.nudge_gate(1.4 if direction > 0 else 1 / 1.4)
        self.notify(
            "gate raised — quieter inputs cut off sooner"
            if direction > 0
            else "gate lowered — picks up quieter audio",
            timeout=1,
        )

    def action_next_source(self) -> None:
        self.viz.restart_capture()
        self.notify("next audio source…", timeout=2)
        self.set_timer(3.5, self.action_show_status)

    def action_default_source(self) -> None:
        """Back to whatever the OS calls the default output."""
        self.viz.reset_capture()
        self.notify("back to the default output…", timeout=2)
        self.set_timer(3.5, self.action_show_status)

    def action_show_status(self) -> None:
        viz = self.viz
        status = viz.status
        self._capture_status = status
        self._update_subtitle()

        if viz.on_mic:
            severity = "error"
        elif status.startswith("listening"):
            severity = "information"
        else:
            severity = "warning"

        title, pairs = banner.status_banner(status)
        banner.show(self, title, pairs + viz.level_rows, severity=severity)

    async def _poll_now_playing(self) -> None:
        track = await nowplaying.current()
        if track is None and nowplaying.stuck() and not self._np_warned:
            self._np_warned = True
            banner.show(
                self, "song titles",
                [("system", "Windows is not answering when spektr asks what song is playing, so there "
                            "is no title for Lyrics or shuffle by song. Restarting the PC usually clears it.")],
                hint="spektr --doctor · docs/debugging.md#now-playing", severity="warning", timeout=14,
            )
        current = str(track) if track else None
        previous = self._shuffle_track
        self._now_playing = current
        if current is not None:
            self._shuffle_track = current
            if (
                previous is not None
                and current != previous
                and self.settings.shuffle
                and self.settings.shuffle_timing == "track"
            ):
                self._shuffle_tick()
        self._follow_song(track)
        self._update_subtitle()

    # ── the Lyrics mode ──────────────────────────────────────────────────── The clock follows the media session's own position when it reports one (Windows and Linux players mostly do), read once a second while Lyrics is on screen, and pauses when the player pauses.

    async def _poll_lyrics(self) -> None:
        """A faster look at the player, only while the words are on screen."""
        if self._lyrics_wanted():
            await self._poll_now_playing()

    def _sync_clock(self, track) -> None:
        """Anchor the clock to the player's position, when it gave one."""
        pos = track.now() if track is not None else None
        if pos is not None:
            self._lyrics_clock.sync(pos, track.playing)

    def _lyrics_wanted(self) -> bool:
        """Whether the Lyrics mode is the one on screen and the setting is on."""
        if not self.settings.lyrics_lookup:
            return False
        try:
            return self.viz.mode_name in mode_registry.LYRIC_MODES
        except Exception:  # noqa: BLE001 — no widget yet, or on the way out
            return False

    def _follow_song(self, track) -> None:
        """A new song resets the clock and starts a lookup for its words."""
        self._lyrics_song = track
        if not self._lyrics_wanted():
            return
        if track is None:
            self._lyrics_state = "waiting"
            self._lyrics_key = None
            self._lyrics = None
            return
        key = (track.artist, track.title)
        if key == self._lyrics_key and self._lyrics_state in ("searching", "ready", "none", "offline"):
            self._sync_clock(track)
            if self._lyrics_state == "offline":
                if time.monotonic() >= self._lyrics_again:
                    self._lyrics_again = float("inf")         # until this try has ended
                    self._look_up_lyrics(track)
                return
            if lyrics.new_length(self._lyrics_asked, track.duration):
                self._look_up_lyrics(track)     # the words in hand stay up until the answer
            return
        self._lyrics_key = key
        self._lyrics = None
        self._lyrics_state = "searching"
        self._lyrics_clock.start(-0.5 * NOWPLAYING_POLL_SECONDS)
        self._sync_clock(track)
        self._look_up_lyrics(track)

    def _look_up_lyrics(self, track) -> None:
        """Look the words up on a thread, so a slow answer cannot stutter a frame."""
        self._lyrics_asked = float(track.duration or 0.0)
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return
        task = asyncio.create_task(self._fetch_lyrics(track))
        self._lyric_tasks.add(task)
        task.add_done_callback(self._lyric_tasks.discard)

    async def _fetch_lyrics(self, track) -> None:
        started = time.monotonic()
        try:
            native = self.settings.lyrics_script == "native"
            asked = (native, self.settings.native_letters)
            got = await asyncio.to_thread(lyrics.fetch, track.title, track.artist,
                                          duration=float(track.duration or 0.0), native=native)
            if native and self.settings.native_letters:
                got = lyrics.convert_native(got)
        except Exception:  # noqa: BLE001 — the fetch never raises itself
            got, asked = None, None
        if (track.artist, track.title) != self._lyrics_key:
            return
        if asked is not None and asked != (self.settings.lyrics_script == "native", self.settings.native_letters):
            return  # the script settings changed while this lookup ran; a newer one is on its way
        if self._lyrics_asked and float(track.duration or 0.0) != self._lyrics_asked:
            return  # a later lookup knows the length better
        if got is None and self._lyrics is not None:
            return
        self._lyrics = got
        self._lyrics_state = "ready" if got is not None else "none"
        if got is None and lyrics.unreachable(started):
            self._lyrics_state, self._lyrics_again = "offline", time.monotonic() + LYRICS_AGAIN_S

    def _lyric_rows(self, found, span: float):
        """The song's words, their times, and both as pairs, built once per song (and length), not once a frame."""
        key = (id(found), span)
        cached = getattr(self, "_lyric_rows_cache", None)
        if cached is not None and cached[0] == key and cached[1] is found:
            return cached[2]
        shown = lyrics.with_breaks(found, span)
        words = tuple(line for _when, line in shown)
        if found.synced:
            times = tuple(when for when, _line in shown)
        else:
            step = span / len(words) if span else lyrics.UNSYNCED_STEP_S
            times = tuple(i * step for i in range(len(words)))
        rows = (words, times, list(zip(times, words)))
        self._lyric_rows_cache = (key, found, rows)
        return rows

    def _lyrics_words(self) -> lyrics.LyricsView:
        """What the mode should draw right now, in one frozen object."""
        song = self._lyrics_song
        track = str(song) if song is not None else None
        if not self._lyrics_wanted():
            return lyrics.LyricsView("off", track)
        state = self._lyrics_state
        if state not in ("searching", "ready", "none", "offline"):
            state = "waiting"
        found = self._lyrics
        if state != "ready" or found is None:
            return lyrics.LyricsView(state, track)
        clock = self._lyrics_clock
        position = clock.position - self.settings.lyrics_delay_ms / 1000.0
        span = song.duration if song is not None and song.duration else 0.0
        words, times, pairs = self._lyric_rows(found, span)
        index, progress = lyrics.line_at(pairs, position)
        progress = lyrics.line_progress(found, pairs, index, progress, position)
        if found.synced and 0 <= index < len(words):
            progress = lyrics.snap_sweep(words[index], progress, self.settings.lyric_sweep)
        return lyrics.LyricsView(
            "ready", track,
            words[index - 1] if index > 0 else "",
            words[index] if index >= 0 else "",
            words[index + 1] if 0 <= index + 1 < len(words) else "",
            progress, found.synced, words, position, index, times,
            song.duration if song is not None else None,
            False if clock.paused else (True if clock.synced else None),
            clock.synced,
        )

    def lyrics_view(self, *, tick: float = 0.0, silent: bool = False) -> lyrics.LyricsView:
        """The snapshot for the mode, with the clock moved on by this frame."""
        self._lyrics_clock.tick(tick, silent)
        return self._lyrics_words()

    def _nudge_lyrics(self, direction: int) -> bool:
        """``[`` lights the words earlier, ``]`` later, for this song; only where there are words."""
        if not self._lyrics_wanted() or self._lyrics_state != "ready":
            return False
        self._lyrics_clock.nudge(-LYRICS_NUDGE_S * direction)     # a clock further on lights them sooner
        self.notify(f"words {LYRICS_NUDGE_S:.1f} s {'later' if direction > 0 else 'earlier'}, this song", timeout=1)
        return True

    def _update_subtitle(self) -> None:
        self.sub_title = self._now_playing or self._capture_status

    def action_help(self) -> None:
        """Every key, and where the files are: generated, never written out."""
        self._open_overlay(HelpPanel(self._help_sections(), pages=HELP_PAGES), lambda *a: None)

    def _help_sections(self) -> list[tuple[str, list[tuple[str, str]]]]:
        """The help panel's contents, split out so a test can parse them."""
        viz = self.viz
        s = self.settings
        listed = len(mode_registry.listed())
        opt_in = len([m for m in mode_registry.MODES if m.hidden])
        cells = mode_registry.CELL_SUFFIX.get(s.cells, "?")
        if s.fps == config.FPS_UNLIMITED:
            rate = f"unlimited, running at {viz._fps}"
        else:
            rate = f"{s.fps} fps" if viz._fps == s.fps else f"{s.fps} fps, running at {viz._fps}"
        if getattr(viz, "_idle_from", None) is not None:
            rate += " (idling in the silence)"

        sections = [
            ("start here", [
                ("listen", "play music; spektr hears this computer"),
                ("m", "next mode. there are many: keep going"),
                ("v", "every mode in a list, previewed live"),
                ("t", "themes. shift T flips to the next one"),
                ("c", "settings. each row says what it does"),
                ("s", "shuffle: a new mode now and then"),
                ("l", "loadout: keep only the modes you like"),
                ("← →", "turn the page: keys, what things are"),
            ]),
            ("worth trying", [
                ("glow", "c, glow: Windows Terminal or Ghostty"),
                ("trails", "Star Trails with glow: a long exposure"),
                ("lyrics", "c, lyrics lookup on, then Lyric Line"),
                ("fonts", "shift F on a lyric mode; or bring your own"),
                ("motion", "c, motion glide: bars swell and settle"),
                ("hits", "Gonio Beat: every hit, band by band"),
                ("eco", "leave it on auto: kind to a battery"),
                ("tips", "a tip scrolls by now and then; c, tips"),
            ]),
            ("flashing light", [
                ("who", "if light can start a seizure for you"),
                ("skip", "these: they flash over 3 times a second"),
                *((" ", row) for row in _flash_rows()),
                ("others", "can flash too. measured, not certified"),
            ]),
            ("when it goes wrong", [
                ("flat", "nothing moves? d tries the next source"),
                ("doctor", "spektr --doctor checks this terminal"),
                ("crash", "spektr --crash-report, ready to send"),
                ("glow", "spektr --glow-off, if a crash left it"),
            ]),
            ("keys", [
                (key_label(b.key), _KEY_HELP.get(b.action, b.description))
                for b in self.BINDINGS
                if b.description
            ]),
            ("in a picker: v, t, shift F", [
                ("↑ ↓", "move, and it previews as you go"),
                ("type", "filter the list"),
                ("enter", "keep it"),
                ("esc", "cancel, and what you had comes back"),
            ]),
            ("in the font card: shift F", [
                ("tab", "next section; shift tab goes back"),
                ("click", "picks the row, as enter does"),
                ("delete", "removes a font you downloaded"),
                ("ctrl o", "opens the fonts folder"),
                ("ctrl x", "twice in 3 s: removes every download"),
            ]),
            ("in the loadout: l", [
                ("↑ ↓", "move"),
                ("space", "picks a mode in or out, or loads a saved ★ set"),
                ("s", "name what is picked, and keep it"),
                ("d", "delete the ★ under the cursor"),
                ("a  n", "pick all, or none"),
                ("/", "filter; enter returns to the list"),
                ("enter", "apply and close"),
                ("esc", "cancel, nothing changes"),
            ]),
            ("in the settings panel: c", [
                ("↑ ↓", "move between rows"),
                ("← →", "change it, and it applies at once"),
                ("esc", "close"),
            ]),
            ("what these mean", [
                ("loadout", "which modes v, m and shuffle offer you."),
                ("", "pick a few and the rest stop turning up."),
                ("", "pick all, and nothing is held back."),
                ("★", "a loadout you named. space loads it."),
                ("shuffle", "swaps mode and/or theme on a timer"),
                ("", "or when the song changes."),
                ("", "s starts it; c chooses what and when."),
                ("motion", "snappy bars jump to the music; glide ones"),
                ("", "pop on a big hit, swell on a small one"),
                ("", "and float down."),
                ("morph", "how one mode becomes the next. clean"),
                ("", "sweeps the new one in its own way;"),
                ("", "classic bends the two into each other."),
                ("react to", "hits: every hit, low to high, as it"),
                ("", "lands. beat: once a beat, calm between."),
                ("eco", "auto watches battery, load and cores and"),
                ("", "eases the frame rate by itself. on always"),
                ("", "runs light: 30 fps, fewer bars. off never."),
                ("memory", "at most five modes are kept in memory: the"),
                ("", "one on screen and the likeliest next. the"),
                ("", "rest are let go and come back when needed."),
                ("idle", "in silence, with nothing moving, spektr"),
                ("", "drops to 15 fps until the music is back."),
                ("subcells", "(o) draws 2x4 dots per character, (q) 2x2."),
                ("", "the extra pairs are opt-in in c, and want"),
                ("", "a font with Unicode 16 octants."),
                ("·name", "that mode came from a plugin, not spektr."),
                ("dropped", "a mode that keeps crashing is switched"),
                ("", "off until restart, rather than taking"),
                ("", "the app down with it."),
            ]),
            ("now", [
                ("mode", mode_registry.label(viz.mode_name)),
                ("theme", viz.theme_name),
                ("source", viz.status),
                ("modes", f"{listed} offered, {opt_in} more with subcell modes on"),
                ("loadout", (f"{len(viz.mode_names)} of them"
                             if s.loadout else "off, so all of them")),
                ("saved", (", ".join(self._loadouts) if self._loadouts
                           else "none yet: pick some modes in l and press s")),
                ("motion", s.motion),
                ("morph", s.morph),
                ("eco", viz.eco_label()),
                ("memory", f"{len(viz.held_modes())} of 5 modes held"),
                ("frame rate", rate),
                ("shuffle", (f"on, {s.shuffle_scope}, by {s.shuffle_timing}"
                             if s.shuffle else "off")),
                ("subcells", f"{s.cells}, shown as {cells}"),
            ]),
            ("files", [
                ("config", str(self._config_dir or palette_mod.config_dir())),
                ("", "config.json and loadouts.json are in there,"),
                ("", "and so are themes/, plugins/ and ascii/."),
            ]),
            ("your own fonts", self._help_fonts()),
            ("more", [
                ("", f"spektr {__version__}. spektr --help for the command line;"),
                ("", "every setting here has a flag there too."),
                ("", "spektr --glyph-test checks this terminal for octants"),
            ]),
        ]
        return sections

    def _help_fonts(self) -> list[tuple[str, str]]:
        """The help's "your own fonts" section: where to drop a font, what takes it, what the
        user has dropped in so far."""
        mine = ownfonts.scan()
        found = (", ".join(f.family for f in mine[:3]) + (f" and {len(mine) - 3} more" if len(mine) > 3 else "")
                 if mine else "none yet")
        free = len(googlefonts.families())
        # The list shows each entry's first line, cut at the panel's width; the rest shows in the
        # box under it. First lines kept short enough to read whole.
        return [
            ("how", "drop a .ttf or .otf in the folder below,"),
            ("", "then press shift F on Lyrics, Lyric Line or"),
            ("", "TTY: it is listed under the styles by its name."),
            ("folder", str(ownfonts.folder())),
            ("TTY", "monospaced only: every letter one width."),
            ("", "its list says what it leaves out, and why."),
            ("scripts", "letters it lacks are written in clean."),
            ("", "a Tamil or Arabic line keeps its own face."),
            ("found", found),
            ("styles", "rounded writes six Indian scripts in Baloo;"),
            ("", "pixel writes Japanese in DotGothic16."),
            ("free", f"shift F, last entry: get more fonts. {free:,}"),
            ("", "from Google Fonts, free; the one under the"),
            ("", "cursor shows on the lyrics, enter keeps it,"),
            ("", "delete in the list removes it again."),
        ]

    def action_settings(self, start: str | None = None) -> None:
        """The live settings panel. ``start``: the row to open on (coming back from a page)."""
        self._glow_said = None
        self._glow_note_text = ""
        rows, values = self._settings_rows(self.viz, self.settings)
        main = [r for r in rows if r.key not in LYRIC_ROWS and r.key not in SOURCE_ROWS]
        door = next((i for i, r in enumerate(rows) if r.key in LYRIC_ROWS), len(main))
        main.insert(door, Setting(
            "lyrics", "lyrics", [],
            live=self._lyrics_door,
            step=lambda delta: self.call_after_refresh(self.action_lyric_settings) if delta > 0 else None,
            note="Everything about the words, on a page of its own: the lookup, the letters, how "
            "the words light as they are sung, their timing against the music, the reading under "
            "a line in another script. Fonts are on Shift+F. Press → to open it.",
        ))
        main.append(Setting(
            "source", "source", [],
            live=lambda: f"{SOURCE_NAMES.get(self.settings.source, 'system audio')}  → open",
            step=lambda delta: self.call_after_refresh(self.action_source_settings) if delta > 0 else None,
            note="Where the sound comes from: what this computer plays, or a microphone, and "
            "which device. Press → to open it.",
        ))
        self._open_overlay(SettingsPanel(main, values, start=start), self._save_settings)

    def action_source_settings(self) -> None:
        """The source page of the settings: esc goes back to the settings, on the source row."""
        rows, values = self._settings_rows(self.viz, self.settings)
        mine = [r for r in rows if r.key in SOURCE_ROWS]
        mine.sort(key=lambda r: SOURCE_ROWS.index(r.key))

        def back() -> None:
            self._save_settings()
            self.call_after_refresh(lambda: self.action_settings(start="source"))

        self._open_overlay(
            SettingsPanel(mine, values, title="settings · source", hint="↑↓ choose · ←→ change · esc back"),
            back,
        )

    def _step_source_input(self, delta: int) -> None:
        """System audio or a microphone, one step along."""
        order = list(config.SOURCE_CHOICES)
        cur = order.index(self.settings.source) if self.settings.source in order else 0
        new = order[max(0, min(len(order) - 1, cur + delta))]
        if new != self.settings.source:
            self.viz.set_source(new, "")
            self._save_settings()

    def _step_source_device(self, delta: int) -> None:
        """The next or previous device of the kind listened to; first is the OS default."""
        from ..audio.capture import device_names

        names = [""] + device_names(self.settings.source)
        cur = names.index(self.settings.source_device) if self.settings.source_device in names else 0
        new = names[max(0, min(len(names) - 1, cur + delta))]
        if new != self.settings.source_device:
            self.viz.set_source(self.settings.source, new)
            self._save_settings()

    def _lyrics_door(self) -> str:
        s = self.settings
        if not s.lyrics_lookup:
            return "off  → open"
        delay = f", {s.lyrics_delay_ms:+d} ms" if s.lyrics_delay_ms else ""
        return f"{s.lyric_sweep}{delay}  → open"

    def action_lyric_settings(self) -> None:
        """The lyrics page of the settings: esc goes back to the settings, on the row it came from."""
        rows, values = self._settings_rows(self.viz, self.settings)
        mine = [r for r in rows if r.key in LYRIC_ROWS]
        mine.sort(key=lambda r: LYRIC_ROWS.index(r.key))

        def back() -> None:
            self._save_settings()
            self.call_after_refresh(lambda: self.action_settings(start="lyrics"))

        self._open_overlay(
            SettingsPanel(mine, values, title="settings · lyrics", hint="↑↓ choose · ←→ change · esc back"),
            back,
        )

    def _set_lyric_sweep(self, choice: str) -> None:
        """Letter by letter, word by word, or the line at once."""
        if choice in config.LYRIC_SWEEPS:
            self.settings.lyric_sweep = choice
            self._save_settings()

    def _style_label(self, style: str) -> str:
        """A lyric style as its row names it: with why the mode on screen will not take it."""
        try:
            mode = self.viz.mode_name
        except Exception:  # noqa: BLE001 — no widget yet, or on the way out
            mode = ""
        name = fontstyles.label(style, mode if mode != "TTY" else "")
        return name if style == "terminal" or "(not in" in name else name + self._not_shown()

    def _set_lyric_style(self, choice: str) -> None:
        """The font style of Lyrics and Lyric Line: a style, or one of the user's own fonts."""
        if choice in fontstyles.STYLES or ownfonts.find(choice) is not None:
            self.settings.lyric_style = choice
            self._save_settings()

    def _set_tty_style(self, choice: str) -> None:
        """TTY's own font style."""
        if choice in fontstyles.offered("TTY"):
            self.settings.tty_style = choice
            self._save_settings()

    def _set_lyric_size(self, choice: str) -> None:
        """How big real text is."""
        if choice in config.LYRIC_SIZES:
            self.settings.lyric_size = choice
            self._save_settings()

    def _set_word_pop(self, choice: str) -> None:
        """What the word the sweep reaches does in the Lyrics mode."""
        if choice in config.WORD_POPS:
            self.settings.word_pop = choice
            self._save_settings()

    def _set_lyric_reading(self, on: bool) -> None:
        """A reading in Latin letters under each line in another script."""
        self.settings.lyric_reading = bool(on)
        self._save_settings()

    def _step_lyrics_delay(self, delta: int) -> None:
        """Earlier or later by one step, kept between runs."""
        top = config.LYRICS_DELAY_MAX_MS
        now = self.settings.lyrics_delay_ms + config.LYRICS_DELAY_STEP_MS * (1 if delta > 0 else -1)
        self.settings.lyrics_delay_ms = max(-top, min(top, now))
        self._save_settings()

    def _set_eco(self, value: str) -> str:
        """Take the eco choice and apply it at once."""
        self.settings.eco = value
        self.viz.settings.eco = value
        self.viz._apply_eco()
        self._save_settings()
        return value

    def _glow_state(self) -> str:
        if self._glow_said is None:
            from .. import glow
            self._glow_said = glow.state()
        return self._glow_said

    def _step_glow(self, delta: int) -> None:
        """Left or right flips it. The terminal's settings change, not spektr's."""
        from .. import glow
        now = self._glow_state()
        if now == "not this terminal":
            self._glow_note_text = glow.NO_SHADER
            return
        if now == "other shader":
            self._glow_note_text = "This terminal already runs another shader; spektr leaves it alone."
            return
        want = now != "on"
        self.settings.glow = want
        self._save_settings()
        if want:
            self._glow_note_text = glow.session_on(config_dir=self._config_dir)
        else:
            self._glow_note_text = glow.cleanup(self._config_dir) or "Glow off."
        self._glow_said = glow.state()

    def _show_status_after_splash(self) -> None:
        """The start-up status, once the splash is gone: drawn during it, its build (about 40 ms) landed on the glint as a late frame, since the splash grew to about 1.8 s."""
        if self.splash_up:
            self.set_timer(0.1, self._show_status_after_splash)
            return
        self.action_show_status()

    def _apply_glow_on_start(self) -> None:
        """Take out a glow a crashed spektr left behind, then put it back if it is wanted."""
        if self.splash_up:
            self.set_timer(0.1, self._apply_glow_on_start)
            return
        from .. import glow
        try:
            glow.cleanup(self._config_dir)
            if self.settings.glow and glow.state() == "off":
                glow.session_on(config_dir=self._config_dir)
        except Exception:  # noqa: BLE001 - the picture comes first; the glow is a nicety
            pass

    def _glow_note(self) -> str:
        base = ("The Android app's glow, drawn by the terminal itself on the graphics chip, so it "
                "costs spektr nothing: the bright colours blurred and laid over the picture. Works "
                "in Windows Terminal (this profile) and Ghostty, on Linux and macOS too; not in "
                "Kitty, Alacritty, WezTerm, GNOME Terminal, Konsole, iTerm2 or Terminal.app, which "
                "cannot load a shader. Only while spektr runs: it goes "
                "into the terminal's settings when spektr starts and comes out when it quits, so "
                "your shell never glows. For dark themes. Try Star Trails with it: best on an OLED, where "
                "the black is true black, and just as good on an IPS or VA screen.")
        said = getattr(self, "_glow_note_text", "")
        return f"{base}\n\n{said}" if said else base

    def _settings_rows(self, viz, s) -> "tuple[list[Setting], dict]":
        """Build the panel's rows and the values they open on."""
        from .. import termcaps

        caps = getattr(self, "termcaps", None)
        pixels_here = [how for how in ("sixel", "kitty") if termcaps.takes_pixels(caps, how)]
        fonts_off = viz.fonts_blocked()

        def show_bands(v):
            return (
                "fit the terminal"
                if v == 0
                else f"{v}" + ("  (resolved)" if v > 32 else "")
            )

        def show_shuffle(v):
            return f"{v}" if s.shuffle else f"{v} (off)"

        def show_shuffle_timing(v):
            every = f"every {int(SHUFFLE_MODE_SECONDS)} s"
            label = {"track": "each new song", "bar": f"{every}, on the bar"}.get(v, every)
            return label if s.shuffle else f"{label} (off)"

        def shuffle_off() -> str:
            return "" if s.shuffle else " Shuffle is off: press s to turn it on."

        def source_now() -> str:
            status = viz.status
            return status.split(" — ", 1)[1] if status.startswith("listening — ") else status

        def about_source() -> str:
            if viz.status.startswith("listening"):
                said = f"Listening to {source_now()}."
            else:
                said = viz.status[:1].upper() + viz.status[1:]
                said += "" if said.endswith((".", "…", "!")) else "."
            said = said.replace(" — ", ", ")
            return said + " Press → for the next device, ← to go back to the default."

        def show_fps(v):
            return f"{v} fps" if v != config.FPS_UNLIMITED else "unlimited"

        def about_fps() -> str:
            text = ("How often the picture is redrawn. Motion is timed in seconds, "
                    "so this only changes how smooth it looks. Some modes keep their own rate "
                    "whatever this says: Night Train holds 40 to 60, and the big scenes draw "
                    "fewer pictures when the machine cannot keep up.")
            if s.fps != config.FPS_UNLIMITED:
                return text + " Unlimited follows your display, if you have power to spare."
            got, detected = viz.unlimited_info()
            if detected is None:
                return text + f" Unlimited is experimental. Your display's rate is unknown, so it runs at {got}."
            return text + f" Unlimited is experimental. It follows your display: {detected} Hz."

        rows = [
            Setting(
                "fps",
                "frame rate",
                config.FPS_CHOICES,
                show_fps,
                lambda v: viz._retime(v, requested=True),
                about_fps,
            ),
            Setting(
                "bands",
                "bands",
                config.BAND_CHOICES,
                show_bands,
                viz.set_bands,
                "How many bars the spectrum is split into. More bars, more detail. "
                "Fit the terminal uses as many as there is room for.",
            ),
            Setting(
                "motion",
                "motion",
                config.MOTION_CHOICES,
                lambda v: v,
                viz.set_motion,
                "How the picture moves. Snappy jumps to every hit; glide pops on "
                "big ones, swells on small ones and floats down.",
            ),
            Setting(
                "react",
                "react to",
                config.REACT_CHOICES,
                lambda v: v,
                viz.set_react,
                "What the picture reacts to. Hits: every attack in the sound, low to high, as it "
                "lands: the kick, each note of a bassline, every hat. Made for dense, fast music "
                "such as acid. Beat: one pop a beat, calm in between.",
            ),
            Setting(
                "pixels",
                "pixels",
                config.PIXELS_CHOICES,
                lambda v: v if v == "text" or v in pixels_here else f"{v} (not in this terminal)",
                viz.set_pixels,
                ("" if pixels_here else "This terminal does not draw sixel or kitty pictures, so the picture stays text. ")
                + "How the dot modes reach the screen. Text: braille characters, drawn by your font. "
                "Sixel: real pixels, one crisp square per dot, at 30 to 60 frames a second; only where "
                "the terminal draws sixel (Windows Terminal 1.22 and later, WezTerm, foot, xterm). Kitty: the "
                "same pixels the way kitty and Ghostty take them. Modes "
                "with text or blocks in them stay text.",
            ),
            Setting(
                "morph",
                "morph",
                config.MORPH_CHOICES,
                lambda v: v,
                viz.set_morph,
                "How one mode turns into the next. Clean sweeps the new mode in "
                "with its own entrance; classic bends the two pictures into each "
                "other, the way 0.5.5 did; swarm flies half the old picture's dots "
                "into the new one while it draws in around them.",
            ),
            Setting(
                "sensitivity",
                "sensitivity",
                (0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0),
                lambda v: f"x{v:g}",
                viz.set_sensitivity,
                "How loud the sound coming in is taken to be. Raise it for quiet "
                "music; lower it if everything sits at the top.",
            ),
            Setting(
                "gate",
                "noise gate",
                (1e-5, 3e-5, 8e-5, 2e-4, 5e-4, 1e-3),
                lambda v: f"{v:.0e}",
                viz.set_gate,
                "Anything quieter than this counts as silence, so the picture "
                "rests between songs instead of drawing the hiss.",
            ),
            Setting(
                "shuffle_scope",
                "shuffle",
                config.SHUFFLE_SCOPES,
                show_shuffle,
                self._set_shuffle_scope,
                lambda: "What shuffle changes: the mode, the theme, or both." + shuffle_off(),
            ),
            Setting(
                "shuffle_timing",
                "shuffle when",
                config.SHUFFLE_TIMINGS,
                show_shuffle_timing,
                self._set_shuffle_timing,
                lambda: (
                    "When shuffle moves on: on a timer, on a timer but waiting for the "
                    "next bar to start, or on each new song. New songs "
                    + ("are read from your system's now-playing service."
                       if nowplaying.available()
                       else "need a now-playing service, which this system does not have.")
                    + shuffle_off()
                ),
            ),
            Setting(
                "transparent_background",
                "background",
                (False, True),
                lambda v: "see-through" if v else "theme colour",
                viz.set_transparent_background,
                "Theme colour fills the back with the theme's own background. "
                "See-through shows your terminal behind the picture, transparency "
                "and all; light themes want a light terminal. Pixels and fonts "
                "need the theme colour: see-through draws in text.",
            ),
            Setting(
                "chrome_mode",
                "header + footer",
                ("shown", "auto", "hidden"),
                lambda v: v,
                self._set_chrome_mode,
                "The title at the top and the keys at the bottom. Auto hides them "
                f"{CHROME_IDLE_S:.0f} seconds after your last key press; f shows or "
                "hides them at any time.",
            ),
            Setting(
                "splash",
                "startup screen",
                (True, False),
                lambda v: "on" if v else "off",
                self._set_splash,
                "spektr's name, filled by the music, for about a second while the audio "
                "opens. It goes as soon as sound flows, or at once on any key, and that "
                "key still does its job. Never shown with barebones on.",
            ),
            Setting(
                "startup_check",
                "check on start",
                (True, False),
                lambda v: "on" if v else "off",
                self._set_startup_check,
                "Before it opens, spektr checks this terminal for things that break the "
                "picture, like a code page or font without its characters, and tells you "
                "how to fix them. spektr --doctor runs the full check.",
            ),
            Setting(
                "tips",
                "tips",
                (True, False),
                lambda v: "on" if v else "off",
                self._set_tips,
                "Now and then a short tip drifts through the empty end of the footer, past its keys, in "
                "the footer's own colours: a setting worth trying, a key worth knowing. It covers no "
                "picture, picks what you have not tried yet and waits minutes between them."),
            Setting(
                "glow",
                "glow",
                [],
                live=self._glow_state,
                step=self._step_glow,
                note=self._glow_note,
            ),
            Setting(
                "lyrics_lookup",
                "lyrics lookup",
                (False, True),
                lambda v: "on" if v else "off",
                self._set_lyrics_lookup,
                "For the lyric modes: it sends the song title and the artist name "
                "to lrclib.net, and nothing else, and only while a lyric mode is on "
                "screen. If lrclib has no timed words, the same two strings go to "
                "Kugou, Kuwo, NetEase (music.163.com) and QQ Music (y.qq.com), and last JioSaavn "
                "for plain words. Answers stay in memory until spektr quits; "
                "nothing is written to disk. Off until you say so.",
            ),
            Setting(
                "lyrics_script",
                "lyrics script",
                config.LYRICS_SCRIPTS,
                lambda v: {"original": "Original letters", "native": "Native script"}.get(v, "English letters"),
                self._set_lyrics_script,
                "How the lyric modes write other languages. Original letters draws each "
                "one in its own letters where the grid can: Latin, Cyrillic, Greek, "
                "Chinese, Japanese and Korean; the Indian scripts come out in Latin letters. "
                "Native script shows every song in its own script, as it is written: Hindi, "
                "Tamil, Malayalam, Bengali, Arabic, Persian, Urdu, Thai, Georgian and the rest, "
                "printed as real text by the terminal, right to left where the language is. "
                "It asks the lyric sites for the song's own script first. Lyrics, Lyric Line, "
                "TTY and Bootleg draw it; how well depends on your terminal's font (Tamil and Malayalam come "
                "out tight in Windows Terminal). English letters writes Russian, Greek, Korean "
                "and Japanese kana in English letters too (romanised, not translated).",
            ),
            Setting(
                "native_letters",
                "native letters",
                (False, True),
                lambda v: "convert" if v else "off",
                self._set_native_letters,
                "Writes romanised Indian lyrics in their own script. Only with lyrics script on "
                "Native script: many songs in every Indian language are only in Latin letters "
                "online, so even in native the words come back in Latin. Convert writes them in "
                "their own script instead, from a word list and letter rules. English words in "
                "the line stay Latin, and a song already in its own script is left alone.",
            ),
            Setting(
                "lyrics_align",
                "lyrics align",
                config.LYRICS_ALIGNS,
                lambda v: v,
                self._set_lyrics_align,
                "Where the Lyrics mode puts its lines: left (as it always has), centre or "
                "right. The sweep still runs the way the words are read.",
            ),
            Setting(
                "lyric_sweep",
                "lyric sweep",
                config.LYRIC_SWEEPS,
                lambda v: v,
                self._set_lyric_sweep,
                "How the words light as they are sung, in every lyric mode. Smooth lights them "
                "letter by letter. Word lights each word whole the moment it is reached. Line "
                "lights the whole line as soon as it starts. A line with no spaces (Japanese, "
                "Chinese) stays smooth under word.",
            ),
            Setting(
                "lyric_style",
                "lyric style",
                fontstyles.STYLES + tuple(f.style for f in ownfonts.scan(fresh=True)),
                self._style_label,
                self._set_lyric_style,
                (f"Fonts do not show here: {fonts_off}. " if fonts_off else "")
                + "The font of Lyrics and Lyric Line. spektr picks the face for the song's language. "
                "Handwritten and pixel are for Lyric Line only; Lyrics shows clean for them. "
                "Terminal is the terminal's own letters. The others need pixels on sixel, on Windows. "
                "Your own .ttf or .otf files in the config folder's fonts folder are listed after them.",
            ),
            Setting(
                "tty_style",
                "tty style",
                fontstyles.offered("TTY"),
                lambda v: fontstyles.label(v) + (self._not_shown() if v != "terminal" else ""),
                self._set_tty_style,
                (f"Fonts do not show here: {fonts_off}. " if fonts_off else "")
                + "TTY's own font: pixel, clean, or the terminal's letters. Not every font fits: "
                "it is a terminal, so bold, rounded, serif and handwritten are left out, and of "
                "your own fonts only the monospaced ones (every letter one width) are listed.",
            ),
            Setting(
                "lyric_size",
                "lyric size",
                config.LYRIC_SIZES,
                lambda v: v,
                self._set_lyric_size,
                "How big the words are in Lyrics and Lyric Line, in any style but terminal.",
            ),
            Setting(
                "word_pop",
                "word pop",
                config.WORD_POPS,
                lambda v: v,
                self._set_word_pop,
                "What the word the sweep reaches does, in every lyric mode. Glow: it burns at full "
                "light in place, lit a little ahead of the sweep, then cools to the rest of the sung "
                "words. Off: the sweep alone. A chorus that comes back is lit brighter each time.",
            ),
            Setting(
                "lyric_reading",
                "second line",
                (False, True),
                lambda v: "reading" if v else "off",
                self._set_lyric_reading,
                "A reading in Latin letters under a line in another script: romaji under Japanese, "
                "Latin under Korean, Russian or Greek. Lyrics shows it under every line; the other "
                "lyric modes under the line being sung. Needs lyrics script on Original letters. "
                "Kanji are read from a word list, so a rare reading can be wrong. Chinese has no "
                "reading here and its lines go without.",
            ),
            Setting(
                "lyrics_delay",
                "lyrics timing",
                [],
                live=lambda: "0 ms" if not s.lyrics_delay_ms else f"{s.lyrics_delay_ms:+d} ms",
                step=self._step_lyrics_delay,
                note="Moves the words against the music, 50 ms a press. → is later, ← is earlier. "
                "0 ms is right for most songs. Some were timed a little early or late: move it until "
                "each line lights as it is sung. It stays for the next song, so put it back to 0 "
                "after. A Bluetooth headset plays late, about 150 to 250 ms: go later and leave it. "
                "The [ and ] keys move one song only, half a second earlier or later.",
            ),
            Setting(
                "lyric_line_backdrop",
                "lyric line backdrop",
                config.NOW_LINE_BACKDROPS,
                lambda v: v,
                self._set_lyric_line_backdrop,
                "Behind the line in the Lyric Line mode. Black is plain black, so the "
                "words are all there is. Spectrum draws faint bars that move with the "
                "music behind them.",
            ),
            Setting(
                "fine_modes",
                "subcell modes",
                (False, True),
                lambda v: "shown" if v else "hidden",
                self._set_fine_modes,
                "Sharper versions of some modes, drawn with smaller blocks. They "
                "need a terminal font that has those blocks.",
            ),
            Setting(
                "eco",
                "eco mode",
                config.ECO_CHOICES,
                lambda v: v,
                self._set_eco,
                note=lambda: (
                    "auto: spektr looks at the battery, how busy the machine is "
                    "and how many cores it has, and eases the frame rate by "
                    "itself, then comes back when things are calm. on: always "
                    "30 fps and fewer bars. off: never. Shuffle keeps away from "
                    "the heaviest modes whenever eco is in force. Right now: "
                    + viz.eco_status() + "."
                ),
                live=lambda: viz.eco_label(),
            ),
            Setting(
                "barebones",
                "barebones",
                (False, True),
                lambda v: "on" if v else "off",
                self._set_barebones,
                "The plain app. On: a mode change cuts instead of morphing, banners are "
                "plain cards (no mini view of the mode, no sliding, typing or pulse), and "
                "the lyric modes put a new line in place instead of easing it in. Separate "
                "from eco, which only eases the frame rate and the bars.",
            ),
            Setting(
                "banner_style",
                "banner style",
                config.BANNER_STYLES,
                lambda v: v,
                self._set_banner_style,
                "How a banner looks. postcard: the mode playing live and small above the "
                "words, or its name, animated, when it cannot draw that small. name: always "
                "the animated name, never the live mode. minimal: glass, the words alone on the "
                "mode, which runs round every letter; a letter's cell takes the picture's colour under it. Warnings and errors "
                "keep their box. Barebones goes plainer still.",
            ),
            Setting(
                "memory",
                "mode memory",
                [],
                live=lambda: f"{len(viz.held_modes())} of 5 held",
                step=lambda _delta: None,
                fixed=True,
                note="spektr keeps at most five modes in memory: the one on "
                "screen and the ones you are likely to pick next. The rest are "
                "let go as you move on, and come back in a moment when you "
                "return to them.",
            ),
            Setting(
                "cells",
                "subcell shape",
                ("octant", "quadrant"),
                lambda v: v,
                self._set_cells,
                "The shape of the small blocks the sharper modes draw with: "
                "octants give rounder edges, quadrants blockier ones.",
            ),
            Setting(
                "theme_editor",
                "theme editor",
                [],
                live=lambda: "press → to start",
                step=lambda delta: (
                    self.call_after_refresh(self.action_new_theme) if delta > 0 else None
                ),
                note="Build a theme of your own from four colours, with the "
                "picture changing as you pick them.",
            ),
            Setting(
                "source_input",
                "listen to",
                [],
                SOURCE_NAMES.get,
                live=lambda: s.source,
                step=self._step_source_input,
                note="System audio: what this computer plays, taken from its output. Microphone: "
                "a voice or a room, for a podcast or a talk. On the microphone the bars span the "
                "voice, the gate learns the room's own hum, and there is no beat clock. The "
                "microphone is only ever opened when you pick it here.",
            ),
            Setting(
                "source_device",
                "device",
                [],
                lambda v: v or ("default output" if s.source == "system" else "default microphone"),
                live=lambda: s.source_device,
                step=self._step_source_device,
                note=lambda: ("Which output to listen to. The default follows Windows: change the "
                              "output there and spektr follows it." if s.source == "system" else
                              "Which microphone. The default is the one Windows calls default."),
            ),
            Setting(
                "source_live",
                "now",
                [],
                live=source_now,
                step=lambda delta: viz.restart_capture() if delta > 0 else viz.reset_capture(),
                note=about_source,
            ),
        ]
        values = {
            "fps": s.fps,
            "bands": s.bands,
            "motion": s.motion,
            "react": s.react,
            "pixels": s.pixels,
            "morph": s.morph,
            "fine_modes": s.fine_modes,
            "startup_check": s.startup_check,
            "tips": s.tips,
            "splash": s.splash,
            "lyrics_lookup": s.lyrics_lookup,
            "lyric_line_backdrop": s.lyric_line_backdrop,
            "lyric_line_font": s.lyric_line_font,
            "lyrics_script": s.lyrics_script,
            "lyrics_align": s.lyrics_align,
            "lyric_sweep": s.lyric_sweep,
            "word_pop": s.word_pop,
            "lyric_style": s.lyric_style,
            "tty_style": s.tty_style,
            "lyric_size": s.lyric_size,
            "lyric_reading": s.lyric_reading,
            "native_letters": s.native_letters,
            "eco": s.eco,
            "barebones": s.barebones,
            "banner_style": s.banner_style,
            "cells": s.cells,
            "sensitivity": s.sensitivity,
            "gate": s.gate,
            "chrome_mode": s.chrome_mode,
            "transparent_background": s.transparent_background,
            "shuffle_scope": s.shuffle_scope,
            "shuffle_timing": s.shuffle_timing,
        }

        return rows, values

    def action_show_perf(self) -> None:
        self.notify(f"{self.viz.perf}\n{self.viz.level}", timeout=4)

    def _set_chrome_mode(self, mode: str) -> str:
        """Take the three-way choice and apply it at once."""
        self.settings.chrome_mode = mode
        self._set_chrome(mode != "hidden")
        self._rearm_chrome()
        return mode

    def _rearm_chrome(self) -> None:
        """Start, restart or stop the idle countdown."""
        timer, self._chrome_timer = getattr(self, "_chrome_timer", None), None
        if timer is not None:
            timer.stop()
        if self.settings.chrome_mode == "auto":
            self._chrome_timer = self.set_timer(CHROME_IDLE_S, self._hide_chrome_idle)

    def _hide_chrome_idle(self) -> None:
        """The countdown ran out: hide the chrome, but remember it is wanted."""
        self._chrome_timer = None
        if self.settings.chrome_mode == "auto":
            for w in (self.query_one(Header), self.query_one(Footer)):
                w.display = False

    def _wake_chrome(self) -> None:
        """A key was pressed: show the chrome again and restart the countdown."""
        if self.settings.chrome_mode != "auto":
            return
        for w in (self.query_one(Header), self.query_one(Footer)):
            w.display = True
        self._rearm_chrome()

    async def on_event(self, event) -> None:
        """Wake the chrome on any key, before bindings get a say."""
        if isinstance(event, events.Key):
            self._wake_chrome()
            if self.splash_up:
                self._splash.leave()
        await super().on_event(event)

    def _set_chrome(self, visible: bool) -> None:
        for w in (self.query_one(Header), self.query_one(Footer)):
            w.display = visible
        self.settings.chrome = visible
        self._save_settings()

    def action_toggle_chrome(self) -> None:
        self._set_chrome(not self.settings.chrome)

    def _set_barebones(self, on: bool) -> None:
        self.settings.barebones = on is True
        self._save_settings()

    def _set_banner_style(self, choice: str) -> None:
        if choice in config.BANNER_STYLES:
            self.settings.banner_style = choice
            self._save_settings()

    def _set_splash(self, on: bool) -> None:
        self.settings.splash = on is not False
        self._save_settings()

    def _set_startup_check(self, on: bool) -> None:
        self.settings.startup_check = on
        self._save_settings()

    def _set_lyrics_lookup(self, on: bool) -> None:
        """Turn the lookup on or off, and follow the song again straight away."""
        self.settings.lyrics_lookup = bool(on)
        self._save_settings()
        self._follow_song(self._lyrics_song)

    def _set_lyrics_script(self, choice: str) -> None:
        """Native script, or Latin letters, for the words of the lyric modes. Going in or out of
        native looks the song up again: native asks for the song's own script first."""
        if choice in config.LYRICS_SCRIPTS:
            was = self.settings.lyrics_script
            self.settings.lyrics_script = choice
            self._save_settings()
            if (was == "native") != (choice == "native"):
                self._look_up_again()

    def _set_native_letters(self, on: bool) -> None:
        """Romanised Indian words in their own script, or left in Latin letters."""
        on = bool(on)
        if on == self.settings.native_letters:
            return
        self.settings.native_letters = on
        self._save_settings()
        if self.settings.lyrics_script == "native":
            self._look_up_again()

    def _look_up_again(self) -> None:
        """Drop the words held for this song and fetch them again under the new script settings."""
        self._lyrics_key = None
        self._follow_song(self._lyrics_song)

    def _set_lyrics_align(self, choice: str) -> None:
        """Left, centre or right: where the Lyrics mode puts its lines."""
        if choice in config.LYRICS_ALIGNS:
            self.settings.lyrics_align = choice
            self._save_settings()

    def _set_lyric_line_backdrop(self, choice: str) -> None:
        """Black or faint spectrum bars behind the Lyric Line words."""
        if choice in config.NOW_LINE_BACKDROPS:
            self.settings.lyric_line_backdrop = choice
            self._save_settings()

    def _set_lyric_line_font(self, choice: str) -> None:
        """The font Lyric Line draws the words in."""
        if choice in lyric_fonts():
            self.settings.lyric_line_font = choice
            # These are the terminal style's letters: picking one that nothing then drew looked
            # like a dead setting (2026-12-01).
            self.settings.lyric_style = "terminal"
            self._save_settings()

    def _set_fine_modes(self, on: bool) -> None:
        """Put the subcell variants on the menu, or take them off again."""
        self.settings.fine_modes = bool(on)
        self.viz.show_fine = bool(on)
        self._save_settings()

    def _set_cells(self, shape: str) -> None:
        """Switch every subcell mode between octant and quadrant geometry."""
        from ..render import set_cell_mode

        set_cell_mode(shape)
        self.settings.cells = shape
        self.viz.redraw()
        self._save_settings()

