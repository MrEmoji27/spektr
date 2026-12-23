"""Render mode registry."""

from __future__ import annotations

import importlib
from dataclasses import dataclass, field
from functools import cached_property
from typing import Callable

import numpy as np

from ..analysis import resample_bands
from ..palette import Palette

Codes = np.ndarray
Result = "tuple[np.ndarray, np.ndarray]"

#: How much of each hit band's light the modes see (low, bass, mid, high, air).
HIT_ENV_GAIN = np.array((1.0, 1.0, 1.0, 1.0, 1.0), dtype=np.float32)
#: With a tempo, every band keeps all its light within ``HIT_GRID`` of a beat (a share of a beat)
#: and fades to this share of it over the next ``HIT_GRID_FADE``: beat first, the detail second.
#: Hats and bass notes between the beats flickered the modes off the beat (offline probe, 3 pop
#: songs: beat contrast 1.32 at 0.7.0-dev against 1.40 at 0.6.0).
HIT_OFF_GRID = 0.3
HIT_GRID = 0.15
HIT_GRID_FADE = 0.1


@dataclass
class Ctx:
    """Everything a mode is allowed to know about the current frame."""

    w: int
    h: int
    bands: np.ndarray
    peaks: np.ndarray
    bands_l: np.ndarray
    bands_r: np.ndarray
    wave: np.ndarray
    stereo: np.ndarray
    frame: int
    t: float
    dt: float
    energy: float
    silent: bool
    palette: Palette
    state: dict = field(default_factory=dict)
    #: A mode painting in its own colours, not the theme's ramp: "christmas" (Christmas Tree's
    #: own, ui/widget.py XMAS_THEME), else "". Its colour indices are then its paint table's.
    paint: str = ""
    bars: int = 0

    onset_seq: int = 0
    #: Drops heard so far (react hits; audio/sections.py BassReturn): a mode compares it with the
    #: last it saw. Each one is also an onset at full strength.
    drops: int = 0
    onsets: int = 0
    onset_strength: float = 0.0
    flux: float = 0.0
    tempo_bpm: float = 0.0
    beat_phase: float = 0.0
    drums: dict = field(
        default_factory=lambda: {"kick": 0.0, "snare": 0.0, "hat": 0.0}
    )
    chroma: np.ndarray = field(
        default_factory=lambda: np.zeros(12, dtype=np.float32)
    )
    bar_phase: float = 0.0
    beat_in_bar: int | None = None
    bar_confidence: float = 0.0
    key: str | None = None
    key_confidence: float = 0.0
    key_uncertain: bool = False
    lyric: object | None = None
    backdrop: str = "black"
    lyric_script: str = "original"
    #: Where the Lyrics mode puts its lines in the column: "left", "centre" or "right".
    lyric_align: str = "left"
    #: What the word the sweep reaches does in the Lyrics mode: "glow" or "off".
    lyric_pop: str = "off"
    #: Lyrics mode: under a line in another script, its reading in Latin letters.
    lyric_reading: bool = False
    #: Lines for the renderer to shape and draw itself, over cells the mode left empty: a list the
    #: Android bridge hands in when ``lyric_script`` is "native" (modes/lyrics.py ``_overlay``), else
    #: None, and the modes draw everything into the grid as always.
    overlay: list | None = None
    #: Whether the overlay's renderer sets a line big (Android: a native font at any size) or only
    #: at the cells' own size (the terminal, ``render.direct.Screen.text_over``). Bootleg's band
    #: and which scripts it hands over follow it.
    overlay_big: bool = True
    #: Android bridge hands a dict in when the app draws the lyric modes' words as real text
    #: (modes/lyrics.py ``stage_sheet``); the mode fills it and leaves the words out of the grid.
    stage: dict | None = None
    #: With ``stage``: only the lines the grid cannot hold go to it (Lyric Line in the terminal
    #: style on the desktop: native scripts in the plain face, the rest in the grid's letters).
    stage_apart: bool = False
    lyric_line_font: str = "pixel"
    bare: bool = False
    #: Every hit and change the hit detector hears (audio/hits.py HitReading): ``env`` per band
    #: (low, bass, mid, high, air), ``seq``, ``strength``, ``tone``, ``motion``, ``change_seq``.
    #: None in tests and previews that build a Ctx by hand.
    hits: object | None = None
    #: A text cell's height over its width, as the terminal reports it (termcaps.py); 2.0 when it
    #: does not say, which is what every mode was drawn for.
    cell_aspect: float = 2.0

    @property
    def size(self) -> tuple[int, int]:
        return self.w, self.h

    @property
    def pulse(self) -> float:
        """0..1 beat-locked swell — 1.0 on the beat, decaying through the bar."""
        if self.tempo_bpm <= 0.0:
            return 0.0
        return (1.0 - float(self.beat_phase)) ** 2

    @property
    def drive(self) -> float:
        """0..1 how percussive the signal is right now."""
        return float(min(1.0, max(0.0, self.flux)))

    @property
    def dot_aspect(self) -> float:
        """A braille dot's height over its width: 1.0 on 2:1 cells. Divide vertical offsets in dots
        by it for shapes that must stay round (a circle of r dots across is r / dot_aspect tall)."""
        return self.cell_aspect / 2.0

    @property
    def dot_rows(self) -> int:
        """Braille dot rows — four per text row."""
        return self.h * 4

    @property
    def dot_cols(self) -> int:
        """Braille dot columns — two per text column."""
        return self.w * 2

    @property
    def n_bands(self) -> int:
        """Length of ``bands``."""
        return len(self.bands)

    @property
    def n_display(self) -> int:
        """How many bars to draw."""
        if self.bars:
            return int(max(4, min(self.bars, self.n_bands, max(4, self.w // 2))))
        return int(max(8, min(self.n_bands, self.w // 7)))

    @cached_property
    def flatness(self) -> float:
        """Spectral flatness, 0..1 — how noise-like the spectrum is."""
        b = np.asarray(self.bands, dtype=np.float64) + 1e-6
        return float(np.exp(np.log(b).mean()) / b.mean())

    def range(self, lo: float, hi: float) -> float:
        """Mean level across a slice of the spectrum, given as fractions."""
        n = self.n_bands
        a = int(max(0.0, min(1.0, lo)) * n)
        b = int(max(0.0, min(1.0, hi)) * n)
        if b <= a:
            b = min(n, a + 1)
        return float(self.bands[a:b].mean())

    def display_bands(self, n: int | None = None) -> np.ndarray:
        n = self.n_display if n is None else n
        return resample_bands(self.bands, n)

    def display_peaks(self, n: int | None = None) -> np.ndarray:
        n = self.n_display if n is None else n
        return resample_bands(self.peaks, n)

    def ramp(self, norm) -> np.ndarray:
        return self.palette.indices(np.asarray(norm, dtype=np.float64))

    # -- the hits (audio/hits.py), for modes that react band by band --------------------------
    # All of these give nothing without a hit reading (tests, previews, react "beat" still has
    # one), so a mode that uses them draws exactly as before when there are no hits.

    def hit_env(self) -> np.ndarray:
        """The five band lights, low, bass, mid, high, air: 1 on a hit, dying in 60-160 ms."""
        hits = self.hits
        if hits is None:
            return np.zeros(5, dtype=np.float32)
        env = np.asarray(hits.env, dtype=np.float32) * HIT_ENV_GAIN
        if HIT_OFF_GRID < 1.0 and self.tempo_bpm > 40.0:
            ph = float(self.beat_phase) % 1.0
            off = min(1.0, max(0.0, (min(ph, 1.0 - ph) - HIT_GRID) / HIT_GRID_FADE))
            if off > 0.0:
                env = env * np.float32(1.0 - (1.0 - HIT_OFF_GRID) * off)
        return env

    def fresh_hits(self) -> list[tuple[int, float]]:
        """The bands that hit since this mode last asked: (band 0..4, strength 0..1).

        Kept in the mode's own state, so a mode drawn every other tick still gets every hit."""
        hits = self.hits
        st = self.scratch("_hits", lambda: {"seq": None, "change": None})
        if hits is None:
            # React switched to "beat" (or no reading yet): forget, so switching back to "hits"
            # starts clean instead of replaying every hit missed meanwhile.
            st["seq"] = None
            return []
        seq = np.asarray(hits.band_seq)
        seen = st["seq"]
        st["seq"] = seq.copy()
        if seen is None or seen.shape != seq.shape:
            return []
        env = np.asarray(hits.env)
        return [(int(b), float(env[b])) for b in np.flatnonzero(seq != seen)]

    def changed(self) -> bool:
        """The arrangement changed since this mode last asked (a drop, a breakdown, a new part)."""
        hits = self.hits
        st = self.scratch("_change", lambda: {"seq": None})
        if hits is None:
            st["seq"] = None
            return False
        was, st["seq"] = st["seq"], hits.change_seq
        return was is not None and was != hits.change_seq

    @property
    def tone(self) -> float:
        """How bright the sound is, 0 dark .. 1 bright (0.5 without hits)."""
        return 0.5 if self.hits is None else float(self.hits.tone)

    def scratch(self, key: str, factory):
        """Per-mode persistent state, keyed and invalidated on resize."""
        full = (key, self.w, self.h)
        got = self.state.get(full)
        if got is None:
            # Only scratch of another size goes. A mode's own keys (plain strings) are its to keep:
            # a string's [1:] never equals a size, so they went too, on every new scratch key; a
            # scene's first live frame (hit_post's scratch) threw its whole scene away (2026-11-26).
            for stale in [k for k in self.state if isinstance(k, tuple) and k[1:] != (self.w, self.h)]:
                del self.state[stale]
            got = factory()
            self.state[full] = got
        return got


@dataclass(frozen=True)
class Mode:
    name: str
    fn: Callable[[Ctx], tuple[np.ndarray, np.ndarray]]
    group: str = "spectrum"
    blurb: str = ""
    plugin: str | None = None
    hidden: bool = False

    @property
    def is_plugin(self) -> bool:
        return self.plugin is not None


MODES: list[Mode] = []
_BY_NAME: dict[str, Mode] = {}
_PENDING: set[str] = set()

_LOADING: str | None = None


class ModeNameTaken(Exception):
    """Raised when a plugin tries to shadow an existing mode."""


def mode(name: str, group: str = "spectrum", blurb: str = "",
         after: str | None = None, hidden: bool = False):
    """Register a render mode."""

    def wrap(fn):
        if name in _BY_NAME:
            if name in _PENDING and _LOADING is None:
                pending = _BY_NAME[name]
                object.__setattr__(pending, "fn", fn)
                object.__setattr__(pending, "group", group)
                object.__setattr__(pending, "blurb", blurb)
                object.__setattr__(pending, "hidden", hidden)
                _PENDING.remove(name)
                return fn
            owner = _BY_NAME[name].plugin or "spektr"
            raise ModeNameTaken(f"mode {name!r} is already registered by {owner}")
        m = Mode(name=name, fn=fn, group=group, blurb=blurb, plugin=_LOADING,
                 hidden=hidden)
        end = len(MODES) - 1 if MODES and MODES[-1].name == "None" else len(MODES)
        at = end
        if after is not None and after in _BY_NAME:
            at = min(MODES.index(_BY_NAME[after]) + 1, end)
        MODES.insert(at, m)
        _BY_NAME[name] = m
        return fn

    return wrap


_RENAMED = {
    "Swell": "Breakers",               # removed 2026-11-24: the other night sea
    "Scope Fine": "Scope (o)",
    "ECG Fine": "ECG (o)",
    "Radial Fine": "Radial (o)",
    "Sonar Fine": "Sonar (o)",
    "Plasma Fine": "Plasma (o)",
    "Chladni Fine": "Chladni (o)",
    "Chladni Flow Fine": "Chladni Flow (o)",
    "Chladni Extreme Fine": "Chladni Extreme (o)",
    "Kaleidoscope Fine": "Kaleidoscope (o)",
    "Kaleidoscope Ultra": "Kaleidoscope Ultra (o)",
    "Valentine Fine": "Valentine (o)",
    "Maelstrom Fine": "Maelstrom (o)",
    "Now Line": "Lyric Line",
}

CELL_SUFFIX = {"octant": "(o)", "quadrant": "(q)"}


class _LazyFn:
    """Callable placeholder that imports its catalogue module on first use."""

    def __init__(self, name: str, module: str):
        self.name = name
        self.module = module

    @property
    def __module__(self) -> str:
        return f"spektr_audio.modes.{self.module}"

    def __call__(self, ctx: Ctx):
        loaded = ensure_loaded(self.name)
        if loaded is None or loaded.fn is self:
            raise LookupError(f"mode {self.name!r} did not register from {self.module}")
        return loaded.fn(ctx)


def _seed_catalogue() -> None:
    from ..catalog import CATALOG

    for name, group, blurb, hidden, module in CATALOG:
        lazy = _LazyFn(name, module)
        registered = Mode(name, lazy, group, blurb, None, hidden)
        MODES.append(registered)
        _BY_NAME[name] = registered
        _PENDING.add(name)


def ensure_loaded(name: str) -> Mode | None:
    """Import the built-in implementation for ``name`` and return its mode."""
    registered = _BY_NAME.get(name)
    if registered is None or registered.plugin is not None or name not in _PENDING:
        return registered
    from ..catalog import module_for

    module = module_for(name)
    if module == "modes":
        return registered
    if module is None:
        return None
    importlib.import_module(f"{__name__}.{module}")
    return _BY_NAME.get(name)


def load_all() -> None:
    """Load every built-in implementation for generators and audit tools."""
    for item in tuple(MODES):
        ensure_loaded(item.name)


def get(name: str) -> Mode | None:
    """The mode by name, accepting every name it has ever answered to."""
    resolved = name
    m = _BY_NAME.get(resolved)
    if m is not None:
        return ensure_loaded(resolved)
    alt = _RENAMED.get(name)
    if alt is None and name.endswith(" (q)"):
        alt = name[:-4] + " (o)"
    return ensure_loaded(alt) if alt is not None else None


def label(name: str) -> str:
    """The name as the interface should show it, for the live cell geometry."""
    if not name.endswith(" (o)"):
        return name
    from ..render import CELL_MODE

    return name[:-4] + " " + CELL_SUFFIX.get(CELL_MODE, "(o)")


def names() -> list[str]:
    return [m.name for m in MODES]


def listed() -> list[Mode]:
    """Every mode the interface offers — everything except the hidden ones."""
    return [m for m in MODES if not m.hidden]


#: Modes that flash a large part of the picture more than three times a second on a fast song: the
#: limit WCAG 2.3.1 sets for people whose seizures light can start. Measured, not a medical test.
FLASHES = frozenset({
    "Arcs", "Bars", "Bricks", "Chladni Extreme", "Chladni Extreme (o)", "Chladni Flow", "Chladni Flow (o)",
    "Columns", "Dither Storm", "Dither Storm Extreme", "Flame", "JP LED Wall", "Ladder", "Mirror", "Pulse",
    "Radial", "Radial (o)", "Scatter", "VU",
})

DESKTOP_ONLY = frozenset({"JP Stack", "JP LED Wall", "Falling Bricks", "Falling Bricks Wide", "Band", "Boombox", "ASCII Orb"})

#: The modes that draw the words of the song, and so need the lookup.
LYRIC_MODES = frozenset({"Lyrics", "Lyric Line", "Bootleg", "TTY", "Lyric Gonio", "Lyric Gonio Hollow", "Lyric Rain"})


def android_offered() -> list[Mode]:
    """The listed modes the Android app offers: all but the desktop-only ones."""
    return [m for m in listed() if m.name not in DESKTOP_ONLY]


def unregister_plugin(plugin: str) -> list[str]:
    """Drop every mode a plugin registered."""
    doomed = [m for m in MODES if m.plugin == plugin]
    for m in doomed:
        MODES.remove(m)
        _BY_NAME.pop(m.name, None)
    return [m.name for m in doomed]


_SHARED_NAMES = {
    "angular_bands",
    "angular_lut",
    "band_columns",
    "bg_contrast",
    "contrast_ramp",
    "empty",
    "family_in",
    "hit_band_of",
    "hit_cols",
    "hit_lift",
    "hit_post",
    "polar_grid",
    "scene_height",
    "smooth_columns",
    "speck_block",
    "speck_grid",
    "spread",
    "wild_beat",
    "wild_slam",
}


def __getattr__(name):
    if name in _SHARED_NAMES:
        from . import _shared

        return getattr(_shared, name)
    raise AttributeError(f"module 'spektr_audio.modes' has no attribute {name!r}")


def __dir__():
    return sorted(set(globals()).union(_SHARED_NAMES))


_seed_catalogue()


@mode("None", group="off", blurb="nothing at all")
def _off(ctx: Ctx):
    from ._shared import empty

    return empty(ctx.w, ctx.h)
