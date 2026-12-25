"""Settings that survive a restart."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

BAND_CHOICES = (0, 8, 12, 16, 24, 32, 48, 64)

MOTION_CHOICES = ("snappy", "glide")

MOTION_DEFAULT = "snappy"

from . import fontstyles

#: What the picture reacts to. "hits" (since 2026-11-07): every attack the hit detector hears, in
#: five bands, straight into the bars and the modes' hit effects (audio/hits.py). "beat": one
#: reaction a beat, from the hit that lands by the beat clock (react.py).
REACT_CHOICES = ("hits", "beat")
REACT_DEFAULT = "hits"

#: Where the sound comes from. "system": what the computer plays (the output's loopback), the
#: default. "mic": a microphone, for a podcast or a room; only ever opened when picked here.
SOURCE_CHOICES = ("system", "mic")
SOURCE_DEFAULT = "system"

#: How the dot modes reach the screen. "text": braille characters, drawn by the font. "sixel":
#: real pixels, one crisp square per dot (render/sixel.py), where the terminal can draw sixel.
#: "kitty": the same pixels by kitty's graphics protocol (render/kitty.py): kitty, Ghostty.
PIXELS_CHOICES = ("text", "sixel", "kitty")
PIXELS_DEFAULT = "text"

MORPH_CHOICES = ("clean", "classic", "swarm")
MORPH_DEFAULT = "clean"

FPS_UNLIMITED = 0

FPS_MAX = 240

SHUFFLE_SCOPES = ("modes", "themes", "both")

SHUFFLE_DEFAULT = "both"

CHROME_CHOICES = ("shown", "auto", "hidden")
CHROME_DEFAULT = "shown"

#: "auto" reads the machine (power, load, cores) and eases the frame rate on its
#: own; "on" always runs the light settings; "off" never does.
ECO_CHOICES = ("auto", "on", "off")
ECO_DEFAULT = "auto"

#: Bumped when the meaning of the eco setting changed. Before 1, "off" was the
#: default and got saved into every config, so an old "off" is not a choice.
ECO_VERSION = 1

ECO_FPS = 30
ECO_BANDS = 12

#: "original": each language in its own letters where the grid can draw them (Latin, Cyrillic,
#: Greek, Chinese, Japanese, Korean), the Indian scripts in Latin letters. "native": every script
#: in its own letters, the ones the grid cannot draw printed as real text by the terminal over
#: empty cells (render.direct.Screen.text_over), as the Android app's "native". "english":
#: everything that has a rule romanised.
LYRICS_SCRIPTS = ("original", "native", "english")
LYRICS_SCRIPT_DEFAULT = "original"
#: Where the Lyrics mode puts its lines in the column.
LYRICS_ALIGNS = ("left", "centre", "right")
LYRICS_ALIGN_DEFAULT = "left"
#: How the words light as they are sung: letter by letter, a word whole as soon as it is reached,
#: or the whole line at once. The Android app's "lyric sweep".
LYRIC_SWEEPS = ("smooth", "word", "line")
LYRIC_SWEEP_DEFAULT = "smooth"
#: What the word the sweep reaches does: it burns brighter and cools, or is left alone. The
#: Android app also hops it ("jump"); the desktop dropped that (a gimmick), so a
#: saved "jump" reads as glow.
WORD_POPS = ("glow", "off")
WORD_POP_DEFAULT = "glow"
#: How big real text is in Lyrics and Lyric Line.
LYRIC_SIZES = ("normal", "large", "larger", "huge")
LYRIC_SIZE_DEFAULT = "normal"
#: The words run this far behind the player's clock (ms, either way), in steps: a Bluetooth
#: headset plays 150 to 250 ms late.
LYRICS_DELAY_STEP_MS = 50
LYRICS_DELAY_MAX_MS = 3000

NOW_LINE_BACKDROPS = ("black", "spectrum")
NOW_LINE_BACKDROP_DEFAULT = "black"
BANNER_STYLES = ("postcard", "name", "minimal")
BANNER_STYLE_DEFAULT = "postcard"

LYRIC_LINE_FONTS = (
    "pixel", "geist-pixel", "geist-pixel-large", "geist", "geist-mono", "colossal", "cyberlarge", "def-leppard", "delta-corps-priest-1", "dos-rebel",
    "electronic", "shaded-blocky", "ansi-shadow", "ansi-compact", "slant-relief", "terrace",
    "future-smooth", "acidtronics", "kban", "rubifont", "pagga", "sub-zero", "plain",
)
LYRIC_LINE_FONT_DEFAULT = "pixel"

SHUFFLE_TIMINGS = ("timer", "bar", "track")
SHUFFLE_TIMING_DEFAULT = "timer"

FPS_CHOICES = (24, 30, 36, 48, 56, 60, 72, 90, 120, 144, FPS_UNLIMITED)


@dataclass
class Settings:
    mode: str = "Bars"
    theme: str = "classic"
    #: Christmas Tree in its own colours (the "christmas" theme, that mode only) or the theme's.
    christmas_colours: bool = True
    sensitivity: float = 1.0
    gate: float = 8e-5
    fps: int = 60
    chrome: bool = True
    bands: int = 16
    motion: str = MOTION_DEFAULT
    react: str = REACT_DEFAULT
    source: str = SOURCE_DEFAULT
    source_device: str = ""     # "" = the OS default of that kind; else a device's name
    pixels: str = PIXELS_DEFAULT
    morph: str = MORPH_DEFAULT
    transparent_background: bool = False
    shuffle: bool = False
    shuffle_scope: str = SHUFFLE_DEFAULT
    shuffle_timing: str = SHUFFLE_TIMING_DEFAULT
    chrome_mode: str = CHROME_DEFAULT
    eco: str = ECO_DEFAULT
    eco_version: int = ECO_VERSION
    cells: str = "octant"
    fine_modes: bool = False
    startup_check: bool = True
    lyrics_lookup: bool = False
    barebones: bool = False
    banner_style: str = BANNER_STYLE_DEFAULT
    splash: bool = True
    glow: bool = False          # the terminal's glow shader, held only while spektr runs
    tips: bool = True           # the scrolling LED board of tips, now and then
    lyric_line_backdrop: str = NOW_LINE_BACKDROP_DEFAULT
    lyric_line_font: str = LYRIC_LINE_FONT_DEFAULT
    lyrics_script: str = LYRICS_SCRIPT_DEFAULT
    lyrics_align: str = LYRICS_ALIGN_DEFAULT
    lyric_sweep: str = LYRIC_SWEEP_DEFAULT
    word_pop: str = WORD_POP_DEFAULT
    lyric_style: str = fontstyles.LYRIC_DEFAULT   # Lyrics and Lyric Line (fontstyles.py)
    tty_style: str = fontstyles.TTY_DEFAULT
    lyric_size: str = LYRIC_SIZE_DEFAULT
    lyric_reading: bool = False     # a line in another script gets its reading in Latin letters under it
    native_letters: bool = False    # with lyrics script native: romanised Indian words in their own script
    lyrics_delay_ms: int = 0
    loadout: list[str] = field(default_factory=list)

    def clamp(self) -> "Settings":
        """Force every field back into range, replacing junk with the default."""
        self.sensitivity = _clamp_number(self.sensitivity, 0.15, 8.0, 1.0)
        self.gate = _clamp_number(self.gate, 1e-6, 2e-3, 8e-5)
        raw = self.fps
        if (
            isinstance(raw, (int, float))
            and raw is not True
            and raw is not False
            and raw == FPS_UNLIMITED
        ):
            self.fps = FPS_UNLIMITED
        else:
            self.fps = int(_clamp_number(raw, 15, FPS_MAX, 60))
        bands = int(_clamp_number(self.bands, 0, 64, 16))
        self.bands = bands if bands == 0 else max(8, bands)
        self.mode = self.mode if isinstance(self.mode, str) and self.mode else "Bars"
        self.theme = self.theme if isinstance(self.theme, str) and self.theme else "classic"
        self.cells = self.cells if self.cells in ("octant", "quadrant") else "octant"
        self.motion = self.motion if self.motion in MOTION_CHOICES else MOTION_DEFAULT
        self.morph = self.morph if self.morph in MORPH_CHOICES else MORPH_DEFAULT
        self.react = self.react if self.react in REACT_CHOICES else REACT_DEFAULT
        # The microphone opens only on an exact "mic": junk in a hand-edited file means system.
        self.source = self.source if self.source in SOURCE_CHOICES else SOURCE_DEFAULT
        self.source_device = self.source_device if isinstance(self.source_device, str) else ""
        self.pixels = self.pixels if self.pixels in PIXELS_CHOICES else PIXELS_DEFAULT
        self.fine_modes = bool(self.fine_modes)
        self.christmas_colours = self.christmas_colours is not False
        self.chrome = bool(self.chrome)
        self.transparent_background = bool(self.transparent_background)
        # The only setting that leaves the machine, so junk must not turn it
        # on: a string, a number or null in a hand-edited file means off.
        self.lyrics_lookup = self.lyrics_lookup is True
        self.barebones = self.barebones is True
        self.splash = self.splash is not False
        self.glow = self.glow is True
        self.tips = self.tips is not False
        if self.banner_style not in BANNER_STYLES:
            self.banner_style = BANNER_STYLE_DEFAULT
        self.native_letters = self.native_letters is True
        if self.lyrics_script not in LYRICS_SCRIPTS:
            self.lyrics_script = LYRICS_SCRIPT_DEFAULT
        if self.lyrics_align not in LYRICS_ALIGNS:
            self.lyrics_align = LYRICS_ALIGN_DEFAULT
        if self.lyric_sweep not in LYRIC_SWEEPS:
            self.lyric_sweep = LYRIC_SWEEP_DEFAULT
        if self.word_pop not in WORD_POPS:
            self.word_pop = WORD_POP_DEFAULT       # "jump" too: the desktop has no hop
        # A ``file:`` style is kept when its file is gone: it draws Clean until the file is back.
        own = fontstyles.ownfonts.PREFIX
        if self.lyric_style not in fontstyles.STYLES and not str(self.lyric_style).startswith(own):
            self.lyric_style = fontstyles.LYRIC_DEFAULT
        if str(self.tty_style).startswith(own):
            pass
        elif self.tty_style not in fontstyles.STYLES or fontstyles.refusal(self.tty_style, "TTY"):
            self.tty_style = fontstyles.TTY_DEFAULT
        if self.lyric_size not in LYRIC_SIZES:
            self.lyric_size = LYRIC_SIZE_DEFAULT
        self.lyric_reading = self.lyric_reading is True
        self.startup_check = self.startup_check is not False
        delay = _clamp_number(self.lyrics_delay_ms, -LYRICS_DELAY_MAX_MS, LYRICS_DELAY_MAX_MS, 0)
        self.lyrics_delay_ms = int(round(delay / LYRICS_DELAY_STEP_MS)) * LYRICS_DELAY_STEP_MS
        if self.lyric_line_backdrop not in NOW_LINE_BACKDROPS:
            self.lyric_line_backdrop = NOW_LINE_BACKDROP_DEFAULT
        font = self.lyric_line_font
        if not (font in LYRIC_LINE_FONTS or (isinstance(font, str) and font.startswith("user:") and len(font) > 5)):
            self.lyric_line_font = LYRIC_LINE_FONT_DEFAULT
        raw = self.loadout
        if isinstance(raw, str):
            raw = [raw]
        if not isinstance(raw, (list, tuple)):
            raw = []
        seen: set[str] = set()
        self.loadout = [
            n for n in raw
            if isinstance(n, str) and n and not (n in seen or seen.add(n))
        ]
        raw = self.shuffle
        if isinstance(raw, str):
            self.shuffle = raw != "off"
            if raw in SHUFFLE_SCOPES:
                self.shuffle_scope = raw
        else:
            self.shuffle = bool(raw)
        if self.shuffle_scope not in SHUFFLE_SCOPES:
            self.shuffle_scope = SHUFFLE_DEFAULT
        if self.chrome_mode not in CHROME_CHOICES:
            self.chrome_mode = CHROME_DEFAULT if self.chrome else "hidden"
        elif self.chrome_mode == CHROME_DEFAULT and not self.chrome:
            self.chrome_mode = "hidden"
        self.chrome = self.chrome_mode != "hidden"
        if self.eco not in ECO_CHOICES:
            self.eco = ECO_DEFAULT
        self.eco_version = ECO_VERSION
        if self.shuffle_timing not in SHUFFLE_TIMINGS:
            self.shuffle_timing = SHUFFLE_TIMING_DEFAULT
        return self


def _clamp_number(value, low: float, high: float, default: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return float(default)
    if number != number:
        return float(default)
    return float(min(high, max(low, number)))


def config_dir() -> Path:
    """Where spektr keeps its settings, themes and plugins, on this platform."""
    if os.name == "nt":
        base = os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming"
        return Path(base) / "spektr"
    base = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(base) / "spektr"


def _path(config_dir: Path | None = None):
    if config_dir is None:
        from . import config

        config_dir = config.config_dir()
    return config_dir / "config.json"


MISSING, UNREADABLE = "missing", "unreadable"
KEPT_SUFFIX = ".unreadable"


def read_json(path: Path):
    """A JSON object from ``path``, ``MISSING`` if there is no file, ``UNREADABLE`` if it is not one."""
    try:
        text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return MISSING
    except Exception:
        return UNREADABLE
    try:
        data = json.loads(text)
    except Exception:
        return UNREADABLE
    return data if isinstance(data, dict) else UNREADABLE


def keep_unreadable(path: Path) -> Path | None:
    """Copy a file spektr cannot read aside, once, before anything is written over it."""
    kept = path.with_name(path.name + KEPT_SUFFIX)
    try:
        if not kept.exists():
            kept.write_bytes(path.read_bytes())
        return kept
    except Exception:
        return None


def write_json(path: Path, data) -> None:
    """Write the whole file or nothing: a crash halfway leaves the old file as it was."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _as_saved(settings: Settings) -> dict:
    data = asdict(settings)
    kept = getattr(settings, "_bands_kept", None)
    if kept is not None:
        data["bands"] = kept
    return data


def load(config_dir: Path | None = None) -> Settings:
    """Read the settings file, falling back to defaults on anything unusable, and never losing it."""
    path = _path(config_dir)
    raw = read_json(path)
    settings = None
    if isinstance(raw, dict):
        try:
            known = {f.name for f in fields(Settings)}
            values = {k: v for k, v in raw.items() if k in known}
            if "chrome_mode" not in values and "chrome" in values:
                values["chrome_mode"] = CHROME_DEFAULT if values["chrome"] else "hidden"
            if _clamp_number(raw.get("eco_version", 0), 0, ECO_VERSION, 0) < ECO_VERSION and values.get("eco") == "off":
                values["eco"] = ECO_DEFAULT
            settings = Settings(**values).clamp()
            settings._extra = {k: v for k, v in raw.items() if k not in known}
        except Exception:
            raw, settings = UNREADABLE, None
    first_run = settings is None and raw == MISSING
    if settings is None:
        settings = Settings()
        if raw == UNREADABLE:
            kept = keep_unreadable(path)
            settings._problem = (f"{path} could not be read, so spektr started with its defaults. "
                                 f"Your file is kept as {kept.name if kept else path.name}.")
    settings._baseline = _as_saved(settings)
    if first_run:
        # After the baseline: the pick counts as a change, so the first save keeps it.
        settings.theme = first_theme()
        settings._first_run = True
    return settings


def first_theme(rng=None) -> str:
    """A theme for someone who has never run spektr: any dark built-in one but classic.

    2026-11-07: a new install should not open on classic, but on a random theme. Dark
    ones only: a light theme fills the whole terminal with near-white, a shock for a first look
    on a dark terminal (16 of the 75 are light). Picked once; the first save keeps it."""
    import random

    from .palette import BUILTIN

    def dark(hexcolour: str | None) -> bool:
        if not hexcolour:
            return False
        r, g, b = (int(hexcolour[i:i + 2], 16) / 255 for i in (1, 3, 5))
        return 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.35

    names = sorted(n for n, t in BUILTIN.items()
                   if n != "classic" and not getattr(t, "animated", False) and dark(t.bg))
    return (rng or random).choice(names) if names else "classic"


def save(settings: Settings, config_dir: Path | None = None) -> None:
    """Write only what changed since the file was read, onto the file as it is now."""
    try:
        path = _path(config_dir)
        now = _as_saved(settings)
        baseline = getattr(settings, "_baseline", None)
        on_disk = read_json(path)
        if baseline is None and isinstance(on_disk, dict) and on_disk:
            # These settings were made in code, not read from the file (a test, a bench, a tool
            # that starts the app). They know nothing of what the user set, so they never write
            # over a file that is there: that is how a benchmark wiped a real config, twice.
            return
        if on_disk == UNREADABLE:
            keep_unreadable(path)
        if not isinstance(on_disk, dict) or baseline is None:
            data = {**(on_disk if isinstance(on_disk, dict) else {}),
                    **getattr(settings, "_extra", {}), **now}
        else:
            changed = {k: v for k, v in now.items() if baseline.get(k) != v and k != "eco_version"}
            if not changed:
                return
            if "eco" in changed:
                changed["eco_version"] = ECO_VERSION
            data = {**on_disk, **changed}
        write_json(path, data)
        settings._baseline = now
    except Exception:
        pass
