"""Settings that survive a restart."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

BAND_CHOICES = (0, 8, 12, 16, 24, 32, 48, 64)

MOTION_CHOICES = ("snappy", "glide")

MOTION_DEFAULT = "snappy"

MORPH_CHOICES = ("clean", "classic")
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

LYRICS_SCRIPTS = ("original", "english")
LYRICS_SCRIPT_DEFAULT = "original"

NOW_LINE_BACKDROPS = ("black", "spectrum")
NOW_LINE_BACKDROP_DEFAULT = "black"
BANNER_STYLES = ("postcard", "name", "minimal")
BANNER_STYLE_DEFAULT = "postcard"

LYRIC_LINE_FONTS = (
    "pixel", "slant-relief", "terrace", "tmplr", "ansi-compact", "future-smooth", "colossal",
    "cyberlarge", "def-leppard", "kban", "lean", "acidtronics", "adome", "ansi-shadow",
    "delta-corps-priest-1", "dos-rebel", "bloody", "electronic", "the-edge", "shaded-blocky",
    "rubifont", "elite", "calvin-s", "pagga", "graffiti", "sub-zero", "poison", "plain",
)
LYRIC_LINE_FONT_DEFAULT = "pixel"

SHUFFLE_TIMINGS = ("timer", "bar", "track")
SHUFFLE_TIMING_DEFAULT = "timer"

FPS_CHOICES = (24, 30, 36, 48, 56, 60, 72, 90, 120, 144, FPS_UNLIMITED)


@dataclass
class Settings:
    mode: str = "Bars"
    theme: str = "classic"
    sensitivity: float = 1.0
    gate: float = 8e-5
    fps: int = 60
    chrome: bool = True
    bands: int = 16
    motion: str = MOTION_DEFAULT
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
    lyric_line_backdrop: str = NOW_LINE_BACKDROP_DEFAULT
    lyric_line_font: str = LYRIC_LINE_FONT_DEFAULT
    lyrics_script: str = LYRICS_SCRIPT_DEFAULT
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
        self.fine_modes = bool(self.fine_modes)
        self.chrome = bool(self.chrome)
        self.transparent_background = bool(self.transparent_background)
        # The only setting that leaves the machine, so junk must not turn it
        # on: a string, a number or null in a hand-edited file means off.
        self.lyrics_lookup = self.lyrics_lookup is True
        self.barebones = self.barebones is True
        self.splash = self.splash is not False
        if self.banner_style not in BANNER_STYLES:
            self.banner_style = BANNER_STYLE_DEFAULT
        if self.lyrics_script not in LYRICS_SCRIPTS:
            self.lyrics_script = LYRICS_SCRIPT_DEFAULT
        if self.lyric_line_backdrop not in NOW_LINE_BACKDROPS:
            self.lyric_line_backdrop = NOW_LINE_BACKDROP_DEFAULT
        if self.lyric_line_font not in LYRIC_LINE_FONTS:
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


def load(config_dir: Path | None = None) -> Settings:
    """Read the settings file, falling back to defaults on anything unusable."""
    try:
        raw = json.loads(_path(config_dir).read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return Settings()
        known = {f.name for f in fields(Settings)}
        values = {k: v for k, v in raw.items() if k in known}
        if "chrome_mode" not in values and "chrome" in values:
            values["chrome_mode"] = CHROME_DEFAULT if values["chrome"] else "hidden"
        if raw.get("eco_version", 0) < ECO_VERSION and values.get("eco") == "off":
            values["eco"] = ECO_DEFAULT
        settings = Settings(**values).clamp()
        settings._extra = {k: v for k, v in raw.items() if k not in known}
        return settings
    except Exception:
        return Settings()


def save(settings: Settings, config_dir: Path | None = None) -> None:
    try:
        path = _path(config_dir)
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {**getattr(settings, "_extra", {}), **asdict(settings)}
        kept = getattr(settings, "_bands_kept", None)
        if kept is not None:
            data["bands"] = kept        # eco cut the bars for now; the file keeps what the user chose
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception:
        pass
