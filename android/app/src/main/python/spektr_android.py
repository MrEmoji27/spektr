"""The Python half of the Android port: one object Kotlin talks to."""

from __future__ import annotations

import dataclasses
import math
import os
import struct
import sys  # noqa: E402
import threading
import time

import numpy as np

import spektr_audio.audio.analysis as _analysis_mod  # noqa: E402

import spektr_audio.audio.rates as _rates  # noqa: E402

ANDROID_HOP = 512


def _tune_for_android() -> None:
    """The hop and the GIL interval above."""
    sys.setswitchinterval(float(os.environ.get("SPEKTR_SWITCH_S", "0.001")))
    _rates.HOP = _analysis_mod.HOP = ANDROID_HOP
    _analysis_mod.ANALYSES_PER_SEC = _rates.analyses_per_sec()

from spektr_audio.analysis import N_BANDS, Analyser  # noqa: E402


def _check_fast_fft() -> str:
    """The analyser's direct pocketfft call must give rfft's bits exactly, or it is switched off."""
    if _analysis_mod._pfi is None:
        return "numpy 2: plain rfft"
    probe = np.random.default_rng(7).standard_normal((2, 8192))
    if np.array_equal(_analysis_mod._rfft_rows(probe), np.fft.rfft(probe, axis=-1)):
        return "direct pocketfft: identical to rfft"
    _analysis_mod._pfi = None
    return "direct pocketfft DIFFERS from rfft: switched off"


FAST_FFT = _check_fast_fft()

_BIG: set[int] | None = None


def _big_cores() -> set[int]:
    """The cores with the highest top clock, read once from sysfs; empty if the chip is uniform."""
    global _BIG
    if _BIG is None:
        _BIG = set()
        if os.environ.get("SPEKTR_PIN", "1") != "0":
            top: dict[int, int] = {}
            for c in range(os.cpu_count() or 0):
                try:
                    with open(f"/sys/devices/system/cpu/cpu{c}/cpufreq/cpuinfo_max_freq") as f:
                        top[c] = int(f.read())
                except (OSError, ValueError):
                    pass
            if top and len(set(top.values())) > 1:
                peak = max(top.values())
                _BIG = {c for c, f in top.items() if f == peak}
    return _BIG


#: The clock floor for the Python threads, out of 1024 (a core at its top clock). See _uclamp.
UCLAMP_MIN = int(os.environ.get("SPEKTR_UCLAMP", "600"))
UCLAMP_STATE = "not tried"


def _uclamp(tid: int, floor: int) -> None:
    """Ask the kernel to clock this thread's core as if it were at least ``floor``/1024 busy."""
    global UCLAMP_STATE
    if floor <= 0:
        UCLAMP_STATE = "off"
        return
    try:
        import ctypes
        import platform

        nr = {"aarch64": 274, "x86_64": 314}.get(platform.machine())
        if nr is None:
            UCLAMP_STATE = "no syscall number for " + platform.machine()
            return

        class _Attr(ctypes.Structure):
            _fields_ = [
                ("size", ctypes.c_uint32), ("policy", ctypes.c_uint32), ("flags", ctypes.c_uint64),
                ("nice", ctypes.c_int32), ("priority", ctypes.c_uint32),
                ("runtime", ctypes.c_uint64), ("deadline", ctypes.c_uint64), ("period", ctypes.c_uint64),
                ("util_min", ctypes.c_uint32), ("util_max", ctypes.c_uint32),
            ]

        attr = _Attr(size=ctypes.sizeof(_Attr), flags=0x08 | 0x10 | 0x20, util_min=min(1024, floor))
        libc = ctypes.CDLL(None, use_errno=True)
        if libc.syscall(nr, int(tid), ctypes.byref(attr), 0) == 0:
            UCLAMP_STATE = f"floor {floor}/1024"
        else:
            UCLAMP_STATE = f"refused, errno {ctypes.get_errno()}"
    except Exception as exc:
        UCLAMP_STATE = f"failed: {exc}"


from spektr_audio.capture import RingBuffer

#: Modes the GPU grid view can draw from numbers (``planes == 6``). Only
#: while Kotlin says that view is up: the Canvas fallback needs the glyphs.
#: The scene-family module is not imported for this at start: that would
#: load every one of its modes for a mode the user may never pick, so it
#: comes in on first use (``_gpu_dots_fn``) and stays only while needed.
GPU_DOT_NAMES = {"Crosscurrent"}
#: Modes the GPU draws whole at the screen's own detail from their numbers (``planes == 7``):
#: the mode's music is advanced here, the scene drawn by GridRenderer's shader. Under an animated
#: theme the shader turns the colours too (``_gpu_turn``).
GPU_FIELD_NAMES = {"Lanterns": (1, "lanterns", "lanterns_gpu"), "Breakers": (2, "breakers", "breakers_gpu"),
                   "Lighthouse": (3, "lighthouse", "lighthouse_gpu"), "Skyline": (4, "skyline", "skyline_gpu"),
                   "Static Shooting Star": (5, "cosmos", "static_shooting_star_gpu"),
                   "Vinyl": (6, "lofi", "vinyl_gpu"), "Shooting Star": (7, "cosmos", "shooting_star_gpu"),
                   "Supernova": (8, "cosmos", "supernova_gpu"),
                   "Constellations": (9, "cosmos", "constellations_gpu"),
                   "Star Trails": (10, "cosmos", "star_trails_gpu"),
                   "Snow": (11, "lofi", "snow_gpu"), "Rain": (12, "lofi", "rain_gpu"),
                   "Ember": (13, "lofi", "ember_gpu"), "Plasma": (14, "field_spectral", "plasma_gpu"),
                   "Chladni": (15, "field_chladni", "chladni_gpu"),
                   "Chladni Flow": (16, "field_chladni", "chladni_flow_gpu"),
                   "Chladni Extreme": (17, "field_chladni", "chladni_extreme_gpu"),
                   "Kaleidoscope": (18, "field_kaleidoscope", "kaleidoscope_gpu"),
                   "Valentine": (19, "field_hearts", "valentine_gpu"),
                   "Locket": (20, "field_hearts", "locket_gpu"),
                   "Locket Beat": (21, "field_hearts", "locket_beat_gpu"),
                   "Tunnel": (22, "scenes", "tunnel_gpu"), "Tunnel In": (23, "scenes", "tunnel_in_gpu"),
                   "Warp": (24, "scenes", "warp_gpu"), "Auroras": (25, "scenes", "auroras_gpu"),
                   "Retro": (26, "scenes", "retro_gpu"), "Radial": (27, "particles", "radial_gpu"),
                   "Arcs": (28, "particles", "arcs_gpu"), "Riptide": (29, "wild", "riptide_gpu"),
                   "Twin Storms": (30, "wild", "twin_storms_gpu"),
                   "Needle": (31, "field_meters", "needle_gpu"),
                   "JP Bars": (32, "jp", "jp_bars_gpu"), "JP Drift": (33, "jp", "jp_drift_gpu"),
                   "JP Pulse": (34, "jp", "jp_pulse_gpu"),
                   "JP Sequencer": (35, "jp_music", "jp_sequencer_gpu"),
                   "JP Chords": (37, "jp_music", "jp_chords_gpu"),
                   "JP Tracker": (38, "jp_music", "jp_tracker_gpu"),
                   "Night Train": (39, "train", "night_train_gpu"),
                   "Accelerando": (40, "accelerando", "accelerando_gpu"),
                   "Spider Lily": (41, "higanbana", "spider_lily_gpu"),
                   "Higanbana": (42, "lycoris", "higanbana_gpu"),
                   "Christmas Tree": (44, "christmas", "christmas_tree_gpu"),
                   "Maelstrom": (43, "maelstrom", "maelstrom_gpu")}
#: GPU scenes built on a finer grid than the tablet's cells: this many times the dots each way.
#: Built on the tablet's own dots (226 x 136) a design dot is 11 px: every line a dot thick, the
#: hatching five dots apart, a flower's heart one bead: big and coarse
#: (2026-11-27). At 3x they have about the detail the terminal draws them at (sixel 2x).
GPU_FINE = {"Night Train": 3, "Accelerando": 3, "Spider Lily": 3,
            # Higanbana only glows with the music; its lines are built once: it can afford more.
            "Higanbana": 5,
            # Christmas Tree: built once and lit after, like Higanbana; its needles want the detail.
            "Christmas Tree": 4,
            # A dot mode (GPU_DOT_NAMES): its shader decides each dot, drawn as braille discs; at the
            # tablet's own dots the tunnel was big beads and thick rings (2026-11-28).
            "Crosscurrent": 3}
#: GPU modes drawn thinner without a finer grid: their layout scales with the grid (star counts
#: by area), so a finer grid would be a different sky. The mode's ``thin`` makes its lines that
#: many times thinner at the same layout (Constellations: lines a design dot thick, 11 px on the
#: tablet; 2026-11-28). Star Trails needs none: its exposure is already at screen detail.
GPU_THIN = {"Constellations": 3}

#: Scenes that send bytes after their floats: ``fn(ctx, town)``, the town (their textures) when
#: the size is new or the GPU lost its textures (``resend_gpu_static``).
GPU_FIELD_BYTES = {"Skyline": "skyline_gpu_bytes", "Night Train": "night_train_gpu_bytes",
                   "Accelerando": "accelerando_gpu_bytes",
                   "Spider Lily": "spider_lily_gpu_bytes",
                   "Higanbana": "higanbana_gpu_bytes", "Christmas Tree": "christmas_tree_gpu_bytes",
                   "Constellations": "constellations_gpu_bytes",
                   "Star Trails": "star_trails_gpu_bytes", "Snow": "snow_gpu_bytes",
                   "Rain": "rain_gpu_bytes", "Ember": "ember_gpu_bytes",
                   "Kaleidoscope": "kaleidoscope_gpu_bytes", "Valentine": "valentine_gpu_bytes",
                   "Locket": "locket_gpu_bytes", "Locket Beat": "locket_beat_gpu_bytes",
                   "Warp": "warp_gpu_bytes", "Retro": "retro_gpu_bytes",
                   "Twin Storms": "twin_storms_gpu_bytes",
                   "JP Bars": "jp_bars_gpu_bytes", "JP Drift": "jp_drift_gpu_bytes",
                   "JP Chords": "jp_chords_gpu_bytes",
                   "JP Tracker": "jp_tracker_gpu_bytes"}
_gpu_dots_fn_cache = None


def _gpu_dots_fn():
    """The function that makes a GPU dot mode's numbers, loaded on first use."""
    global _gpu_dots_fn_cache
    if _gpu_dots_fn_cache is None:
        from spektr_audio.modes import scenes

        _gpu_dots_fn_cache = scenes.crosscurrent_gpu
    return _gpu_dots_fn_cache
from spektr_audio import dissolve as _dissolve
from spektr_audio import romantonative as _native
from spektr_audio import lyrics as _lyrics
from spektr_audio import lyrictext as LT
from spektr_audio.modes import LYRIC_MODES, MODES, Ctx, android_offered, family_in, hit_post
from spektr_audio.motion import (
    PROFILES,
    Peaks,
    Spring,
    Trace,
    spread,
)
from spektr_audio.palette import BUILTIN, RAMP_STEPS, Palette
from spektr_audio.platform.nowplaying import Track
from spektr_audio.react import Plain, Reaction, beat_only
from spektr_audio.render import SPACE as _SPACE

WIRE_VERSION = 3

#: The lyric modes whose words the app can draw as real text (Kotlin LyricStage), setting "lyric text".
STAGE_MODES = frozenset({"Lyrics", "Lyric Line", "TTY"})

#: The modes that lie flat on silence and breathe a little on the home screen, before capture
#: (spektr_idle). The rest have their own quiet, alive already (the scenes drift, the fields turn),
#: or show it badly: Maelstrom rose into a full plume even on the faint drift, and Arc Storm's
#: faint arc vanished under the home screen's dimming.
IDLE_MODES = frozenset({
    "Bars", "Bricks", "Columns", "Ladder", "Mirror", "VFD", "VU", "Needle", "Gonio", "Gonio Beat",
    "Warp", "Twin Storms", "JP Bars", "JP Drift",
})

SCENES = ("Metaball", "Wormhole", "Monolith", "Lattice")
SCENE_INDEX = {name: i for i, name in enumerate(SCENES)}

SCENE_HEAD = 16
SCENE_BANDS = 24
SCENE_FLOATS = SCENE_HEAD + SCENE_BANDS

_PULSE_TAU = 0.28

_OLED_KNEE = 0.35


def _to_linear(c: np.ndarray) -> np.ndarray:
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _to_srgb(c: np.ndarray) -> np.ndarray:
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.clip(c, 0, None) ** (1 / 2.4) - 0.055)


def _oled_fg(theme) -> str:
    """The chrome's text on a true-black background."""
    from spektr_audio.render.palette import contrast_ratio, derive_fg

    if contrast_ratio(theme.fg, "#000000") >= 7.0:
        return theme.fg
    if contrast_ratio(theme.bg, "#000000") >= 7.0:
        return theme.bg
    return derive_fg(theme.high, "#000000")


#: Two themes this close over the visible ramp read as the same theme on screen (crimson and ruby
#: measured 0.105 and looked like one, 2026-11-07).
LOOK_ALIKE = 0.12


def _oklab(hexes: list[str]) -> np.ndarray:
    rgb = np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in hexes], dtype=np.float64) / 255.0
    lin = _to_linear(rgb)
    m1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566],
                   [0.0883024619, 0.2817188376, 0.6299787005]])
    m2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099],
                   [0.0259040371, 0.7827717662, -0.8086757660]])
    return np.cbrt(lin @ m1.T) @ m2.T


def _visible(theme, oled: bool) -> np.ndarray:
    """Eight colours from the part of a theme's ramp that shows, in OKLab, true black applied."""
    hexes = list(Palette(theme).hexes)
    if oled:
        hexes = _blacken(hexes)
    idx = np.linspace(len(hexes) * 0.25, len(hexes) - 1, 8).astype(int)
    return _oklab([hexes[i] for i in idx])


def _look_alike(theme, themes: dict, oled: bool) -> str:
    """The name of the theme ``theme`` looks like, or "" when none is within LOOK_ALIKE."""
    mine = _visible(theme, oled)
    best, best_d = "", LOOK_ALIKE
    for name, other in themes.items():
        if getattr(other, "animated", False):
            continue
        d = float(np.mean(np.linalg.norm(_visible(other, oled) - mine, axis=1)))
        if d < best_d:
            best, best_d = name, d
    return best


def _blacken(hexes: list[str]) -> list[str]:
    """Fade the bottom of a ramp to true black, in linear light."""
    rgb = np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in hexes], dtype=np.float64)
    lin = _to_linear(rgb / 255.0)
    n = len(hexes)
    fade = np.clip(np.arange(n) / max(1.0, n * _OLED_KNEE), 0.0, 1.0)
    out = np.clip(np.rint(_to_srgb(lin * fade[:, None]) * 255.0), 0, 255).astype(int)
    return [f"#{r:02x}{g:02x}{b:02x}" for r, g, b in out]


_HEADER = struct.Struct("<4sHHHH")
_MAGIC = b"SPKT"


def _clamp_bars(n: int) -> int:
    """The desktop widget's rule for a band-count setting: 0 fits, else 8..64."""
    n = int(n)
    return 0 if n <= 0 else max(8, min(64, n))


#: Fonts the lyric modes may be drawn in, picked on the tablet per mode. Every one renders a line;
#: one too tall for the screen falls back to the mode's own smaller type, as on the desktop.
LYRIC_FONTS = (
    "plain", "geist-pixel", "geist-pixel-large", "geist", "geist-mono",
    "alphabet", "standard", "slant", "small", "smslant", "mini",
    "terminus", "mono9", "digital", "thin", "contessa", "cybersmall", "straight", "basic", "rounded",
    "bulbhead", "smallcaps", "lean",
    "smshadow", "shadow", "big", "doom",
    "ogre", "elite", "speed", "pagga", "rectangles", "rubifont", "cybermedium", "cyberlarge",
    "future-smooth", "ansi-compact", "ansi-shadow", "kban", "sub-zero", "graffiti", "starwars",
    "jazmine", "colossal", "3d", "larry3d", "banner3", "bloody", "dos-rebel", "terrace",
    "shaded-blocky", "delta-corps-priest-1", "electronic", "slant-relief", "def-leppard", "acidtronics",
)

#: Made-up lines of the lengths songs have, for testing whether a font fits the screen.
_FIT_LINES = ("Static on the line tonight", "Every window hums a different tune",
              "We count the beats between the trains", "Hold the signal steady", "Remembering everything")
#: TTY draws a whole line big, and real lines run long: a font is offered only if this fits too.
#: Tested on short lines alone, the picker offered fonts most lines could not use, and TTY drew those
#: lines as plain type, so the font looked as if it never loaded.
_FIT_LONG = "Every window hums a different tune when the city sleeps"

#: Bootleg and TTY read their font from these each frame (the desktop's try-a-font hook).
_FONT_ENV = {"Bootleg": "SPEKTR_BOOTLEG_FONT", "TTY": "SPEKTR_TTY_FONT"}


#: How far the lyric clock may drift from the player's reported position before it is set again.
LYRIC_JITTER_S = 0.06
#: The furthest the words can be moved against the music by hand, either way.
LYRIC_DELAY_MAX_MS = 1500


class _Words:
    """The song the tablet is playing and its words: the desktop app's lyrics plumbing, without Textual."""

    def __init__(self) -> None:
        self.clock = _lyrics.LyricsClock(jitter=LYRIC_JITTER_S)
        self.native = False
        self.native_letters = False
        self.delay = 0.0
        self.song: Track | None = None
        self.key: tuple[str, str, bool, bool] | None = None
        self.state = "waiting"
        self.found = None
        self.asked = 0.0                    # the length the last lookup was given
        self._rows = None

    @property
    def hindi_letters(self) -> bool:
        return self.native_letters

    @hindi_letters.setter
    def hindi_letters(self, on: bool) -> None:
        self.native_letters = bool(on)

    def set_track(self, title: str, artist: str, duration: float, position: float, playing: bool,
                  age: float) -> None:
        title, artist = (title or "").strip(), (artist or "").strip()
        if not title:
            self.song, self.key, self.found, self.state = None, None, None, "waiting"
            return
        at = time.monotonic() - max(0.0, float(age))
        pos = float(position) if position is not None and position >= 0 else None
        song = Track(title, artist, pos, float(duration) if duration and duration > 0 else None,
                     bool(playing), at)
        self.song = song
        key = (song.artist, song.title, self.native, self.native_letters)
        if key != self.key:
            self.key, self.found, self.state = key, None, "searching"
            self.clock.start(0.0)
            self._look_up(song)
        elif _lyrics.new_length(self.asked, song.duration):
            self._look_up(song)             # the words in hand stay up until the answer
        if pos is not None:
            self.clock.sync(pos, bool(playing), when=at)

    def _look_up(self, song: Track) -> None:
        self.asked = float(song.duration or 0.0)
        threading.Thread(target=self._fetch, args=(song,), daemon=True, name="spektr-lyrics").start()

    def _fetch(self, song: Track) -> None:
        try:
            got = _lyrics.fetch(song.title, song.artist, duration=float(song.duration or 0.0),
                                native=self.native)
        except Exception:  # noqa: BLE001 — fetch never raises, but a thread must not die loudly
            got = None
        sung = [t for t, line in got.lines if line.strip()] if got is not None else []
        print(f"lyrics: length {float(song.duration or 0.0):.0f} s, "
              + (f"{len(sung)} lines, {sung[0]:.1f} to {sung[-1]:.1f} s" if sung else "no words"))
        if (song.artist, song.title, self.native, self.native_letters) != self.key:
            return
        if self.asked and float(song.duration or 0.0) != self.asked:
            return                          # a later lookup knows the length better
        if got is None and self.found is not None:
            return
        got = self._convert_native(got)
        self.found = got
        self.state = "ready" if got is not None else "none"

    def _convert_native(self, got):
        """Romanised words in their own script, when the setting asks for it."""
        if not self.native_letters or not self.native:
            return got
        return _lyrics.convert_native(got)

    # The old name, kept working for callers that still use it.
    def _convert_hindi(self, got):
        return self._convert_native(got)

    def _lines(self, found, span: float):
        key = (id(found), span)
        if self._rows is not None and self._rows[0] == key:
            return self._rows[1]
        shown = _lyrics.with_breaks(found, span)
        words = tuple(line for _when, line in shown)
        if found.synced:
            times = tuple(when for when, _line in shown)
        else:
            step = span / len(words) if span else _lyrics.UNSYNCED_STEP_S
            times = tuple(i * step for i in range(len(words)))
        rows = (words, times, list(zip(times, words)))
        self._rows = (key, rows)
        return rows

    def set_native(self, on: bool) -> None:
        """Words in the song's own script, or romanised: a change looks the song up again."""
        on = bool(on)
        if on == self.native:
            return
        self.native = on
        song = self.song
        if song is not None:
            self.key, self.found, self.state = (
                song.artist, song.title, on, self.native_letters), None, "searching"
            self._look_up(song)

    def set_native_letters(self, on: bool) -> None:
        """Romanised words in their own script or not: a change looks the song up again."""
        on = bool(on)
        if on == self.native_letters:
            return
        self.native_letters = on
        song = self.song
        if song is not None:
            self.key, self.found, self.state = (
                song.artist, song.title, self.native, on), None, "searching"
            self._look_up(song)

    # The old name, kept working for callers that still use it.
    def set_hindi_letters(self, on: bool) -> None:
        self.set_native_letters(on)

    def track_name(self) -> str | None:
        return str(self.song) if self.song is not None else None

    def view(self, dt: float, silent: bool):
        self.clock.tick(dt, silent)
        song = self.song
        track = str(song) if song is not None else None
        found = self.found
        if self.state != "ready" or found is None:
            return _lyrics.LyricsView(self.state, track)
        clock = self.clock
        position = clock.position - self.delay
        span = song.duration if song is not None and song.duration else 0.0
        words, times, pairs = self._lines(found, span)
        index, progress = _lyrics.line_at(pairs, position)
        progress = _lyrics.line_progress(found, pairs, index, progress, position)
        if found.synced and 0 <= index < len(words):
            progress = _lyrics.snap_sweep(words[index], progress, getattr(self, "sweep", "smooth"))
        return _lyrics.LyricsView(
            "ready", track,
            words[index - 1] if index > 0 else "",
            words[index] if index >= 0 else "",
            words[index + 1] if 0 <= index + 1 < len(words) else "",
            progress, found.synced, words, position, index, times,
            song.duration if song is not None else None,
            False if clock.paused else (True if clock.synced else None),
            clock.synced,
        )


class Engine:
    """One per app."""

    def __init__(self, samplerate: int = 48000, bars: int = 16) -> None:
        _tune_for_android()
        self._ring = RingBuffer(samplerate * 2)
        self._sr = samplerate
        self._analyser = Analyser(self._ring, lambda: self._sr)
        self._bars_wanted = _clamp_bars(bars)
        resolved = self._analyser.set_bands(self._bars_wanted or N_BANDS)
        self._analyser.start()
        self._boost(getattr(self._analyser._thread, "native_id", None))

        self._t0 = time.monotonic()
        self._last_t = self._t0
        self._frame = 0
        self._state: dict = {}
        self._mode_name: str | None = None
        self._modes = {m.name: m for m in MODES}
        self._theme = BUILTIN["gruvbox"]
        self._palette = Palette(self._theme)
        self._swatches: list[list[str]] | None = None
        self._oled = False
        self._tree_colours = True
        self._field_mode = False

        self._pulse = 0.0
        self._hardest = 0.0
        self._hits = 0

        self._stats_t0 = self._t0
        self._stats_frames = 0
        self._stats_dt = 0.0
        self._stats_energy = 0.0
        self._stats_onsets = 0
        self._stats_band_peak = 0.0
        self._stats_sample_peak = 0.0
        self._stats_render = 0.0
        self._stats_render_max = 0.0

        self._last_push = self._t0
        self._last_real = 0.0
        self._words = _Words()
        # Songs that ended with no words, noted in the app's own files (HOME under Chaquopy), never sent.
        _lyrics.MISS_LOG = os.path.join(os.environ.get("HOME") or ".", "lyrics-misses.txt")
        self._lyric_script = "original"
        self._native_letters = "off"
        self._lyric_align = "left"
        self._overlay: list | None = None
        self._stage: dict | None = None
        self._exit: tuple[float, float] | None = None
        self._enter: tuple[float, float] | None = None
        self._lyric_text = "real"
        self._stats_ana = 0.0
        self._stats_hops = 0
        self._stats_mode = 0.0
        self._replay = None
        real = self._analyser._analyse_once

        self._prof = None

        def timed(*a, **k):
            # CPU time of this thread, not wall time: wall time also counts the waits for the GIL.
            began = time.thread_time()
            prof = self._prof
            try:
                if prof is not None and prof[1] == 0:
                    prof[0].enable()   # once: on 3.13 it sees every thread, the render's too
                return real(*a, **k)
            finally:
                if prof is not None:
                    prof[1] += 1
                    if prof[1] >= prof[2]:
                        prof[0].disable()
                        self._prof = None
                        self._dump(prof[0], "everything")
                self._stats_ana += time.thread_time() - began
                self._stats_hops += 1

        self._analyser._analyse_once = timed
        self._fonts: dict[str, str] = {}
        self._font_fit: dict = {}

        self._motion = "snappy"
        params = PROFILES[self._motion]
        self._spring = Spring(resolved, **params)
        self._peaks = Peaks(resolved)
        self._stereo_l = Spring(resolved, **params)
        self._stereo_r = Spring(resolved, **params)
        self._trace = Trace(tau=0.028)
        self._last_seq = -1
        self._last_onset_seq = 0
        self._last_accent_seq = 0
        self._reaction = Reaction()
        self._plain = Plain()
        self.react_hits = True

    #: Android's display priority (nice -8, as Process.THREAD_PRIORITY_URGENT_DISPLAY). At nice 0
    #: the scheduler parked the analyser on the 2.0 GHz cores next to idle 2.6 GHz ones.
    BOOST_NICE = -8

    @classmethod
    def _boost(cls, tid) -> None:
        """Raise one thread to display priority; a refusal is fine, it only costs speed."""
        if not tid or not hasattr(os, "setpriority"):
            return
        try:
            os.setpriority(os.PRIO_PROCESS, int(tid), cls.BOOST_NICE)
        except OSError:
            pass
        if hasattr(sys, "getandroidapilevel"):
            _uclamp(int(tid), UCLAMP_MIN)
        big = _big_cores()
        if big and hasattr(os, "sched_setaffinity"):
            try:
                os.sched_setaffinity(int(tid), big)
            except OSError:
                pass

    def uclamp_state(self) -> str:
        return UCLAMP_STATE

    def analyser_tid(self) -> int:
        """The analyser thread's kernel id, for Android's performance hint session."""
        return int(getattr(self._analyser._thread, "native_id", 0) or 0)

    _pinned_at = 0.0

    def _repin(self, now: float) -> None:
        """Boost and pin the render thread (this one) and the analyser again, once a second."""
        self._pinned_at = now
        self._boost(threading.get_native_id())
        self._boost(getattr(self._analyser._thread, "native_id", None))

    def boost_me(self) -> None:
        """Called on the render thread, to raise it too."""
        self._boost(threading.get_native_id())

    def stats(self) -> list[float]:
        """Counters since the last call, for the debug build's log line."""
        now = time.monotonic()
        span = max(1e-6, now - self._stats_t0)
        n = max(1, self._stats_frames)
        out = [
            self._stats_frames / span,
            self._stats_dt / n * 1000.0,
            self._stats_energy / n,
            self._stats_onsets / span,
            self._stats_band_peak,
            self._stats_sample_peak,
            self._stats_render / n * 1000.0,
            self._stats_render_max * 1000.0,
            self._stats_ana / span * 1000.0,
            self._stats_hops / span,
            self._stats_mode / n * 1000.0,
        ]
        self._stats_ana = 0.0
        self._stats_hops = 0
        self._stats_mode = 0.0
        self._stats_t0 = now
        self._stats_frames = 0
        self._stats_dt = 0.0
        self._stats_energy = 0.0
        self._stats_onsets = 0
        self._stats_band_peak = 0.0
        self._stats_sample_peak = 0.0
        self._stats_render = 0.0
        self._stats_render_max = 0.0
        return [float(v) for v in out]

    _SILENCE_AFTER = 0.25

    _idle_since = None

    def _idle_drift(self, ctx: Ctx, now: float) -> None:
        """Home screen, before capture, one of ``IDLE_MODES``: silence would leave it flat, so it
        gets spektr_idle's faint slow drift instead, faded up. No beats, no tempo: it breathes."""
        import spektr_idle

        if self._idle_since is None:
            self._idle_since = now
        f = min(1.0, (now - self._idle_since) / spektr_idle.FADE)
        f = np.float32(f * f * (3.0 - 2.0 * f))
        t = now - self._t0
        b = spektr_idle.bands(len(ctx.bands), t) * f
        ctx.bands = b
        ctx.peaks = b * np.float32(1.1)
        ctx.bands_l = spektr_idle.bands(len(ctx.bands_l), t + 0.7) * f
        ctx.bands_r = spektr_idle.bands(len(ctx.bands_r), t - 0.7) * f
        if ctx.wave is not None:
            ctx.wave = spektr_idle.wave(len(ctx.wave), t) * f
        if ctx.stereo is not None:
            ctx.stereo = spektr_idle.stereo(len(ctx.stereo), t) * f
        ctx.energy = float(b.mean())
        ctx.silent = False

    def _feed_silence(self, now: float) -> None:
        """Write silence when nothing is arriving, so the picture can settle."""
        gap = now - self._last_push
        if gap < self._SILENCE_AFTER:
            return
        n = max(1, int(self._sr * min(gap, 0.05)))
        self._last_push = now
        self._ring.push(np.zeros((n, 2), dtype=np.float32))

    def push(self, pcm: bytes, channels: int = 2) -> None:
        """Hand one AudioRecord buffer to the analyser."""
        buf = np.frombuffer(pcm, dtype="<f4")
        if channels == 1:
            buf = np.repeat(buf[:, None], 2, axis=1)
        else:
            buf = buf.reshape(-1, 2)
        if buf.size:
            self._stats_sample_peak = max(
                self._stats_sample_peak, float(np.abs(buf).max())
            )
        now = time.monotonic()
        wind = getattr(self, "_wind", None)
        if wind is not None:
            p = (now - wind[0]) / wind[1]
            gain = 0.0 if p >= 1.0 else 10.0 ** (-WIND_DB * (p * p * (3.0 - 2.0 * p)) / 20.0)
            buf = buf * np.float32(gain)
        self._last_push = self._last_real = now
        self._ring.push(buf)

    def doctor(self, w: int, h: int, mode: str, fps: int) -> list[list[str]]:
        """The doctor's rows, as [area, name, value, status, advice] strings."""
        from spektr_audio import checkup
        from spektr_audio.doctor import INFO, OK, WARN, Check

        rows = checkup.engine_checks(int(w) or 120, int(h) or 40, mode or "Bars", int(fps) or 60)
        if self._gpu_dots:
            # A mode the GPU draws here is timed on its CPU path, which this app does not use.
            for c in rows:
                base = c.name.replace(" (yours)", "")
                if c.area == "speed" and base in GPU_DOT_NAMES:
                    c.name += " (CPU path)"
                    c.value += "; the GPU draws it here"
                    c.status = INFO if c.status != OK else c.status
        big = sorted(_big_cores())
        tid = getattr(self._analyser._thread, "native_id", None)
        try:
            now_on = sorted(os.sched_getaffinity(int(tid))) if tid and hasattr(os, "sched_getaffinity") else []
        except OSError:
            now_on = []
        pinned = bool(big) and bool(now_on) and set(now_on) <= set(big)
        rows.append(Check("engine", "fast cores", f"{big or 'unknown'}, analysis on {now_on or 'unknown'}",
                          OK if pinned or not big else INFO,
                          "" if pinned or not big else "Android moved the analysis off the fast cores; "
                          "spektr moves it back within a second."))
        rows.append(Check("engine", "clock floor", UCLAMP_STATE, INFO))
        rows.append(Check("engine", "analysis hop", f"{_rates.HOP} samples, {self._sr} Hz", INFO))
        if not self._listening:
            rows.append(Check("audio", "hears", "capture is off", INFO,
                              "Start capture and play something, then run the check again."))
        else:
            ago = time.monotonic() - self._last_real if self._last_real else None
            recent = self._ring.latest(min(self._sr, self._ring.written)) if self._ring.written else None
            peak = float(np.abs(recent).max()) if recent is not None and recent.size else 0.0
            if ago is None or ago > 1.0:
                rows.append(Check("audio", "hears", "no audio arriving" if ago is None else
                                  f"no audio for {ago:.0f} s", WARN,
                                  "Capture is on but nothing arrives. Fix: stop and start capture; some "
                                  "players (and calls) refuse to be captured."))
            elif peak <= 1e-6:
                rows.append(Check("audio", "hears", "digital silence", INFO,
                                  "Audio arrives, all zeros: nothing is playing, or the player refuses capture."))
            else:
                rows.append(Check("audio", "hears", f"sound, peak {round(20 * math.log10(peak)) + 0:d} dB", OK))
        rows.append(Check("audio", "song titles", self._words.state, INFO))
        return [[c.area, c.name, str(c.value), c.status, c.advice] for c in rows]

    def _user_dir(self):
        """Where the user's own themes live: ``themes/`` in the app's files (HOME under Chaquopy)."""
        from pathlib import Path

        return Path(os.environ.get("HOME") or ".")

    def _themes(self) -> dict:
        """Built-in themes and the user's, theirs winning a shared name (palette.all_themes)."""
        from spektr_audio.render.palette import all_themes

        try:
            return all_themes(self._user_dir())
        except Exception:  # noqa: BLE001 - a bad theme file must not cost the built-ins
            return dict(BUILTIN)

    def set_theme(self, name: str) -> bool:
        spec = self._themes().get(name)
        if spec is None:
            return False
        self._theme = spec
        self._palette = Palette(spec)
        return True

    def ramp_hexes(self) -> list[str]:
        """The ramp, in index order — what a cell's colour index selects."""
        return list(self._palette.hexes)

    def chrome_hexes(self) -> list[str]:
        """``[background, foreground]`` for the app's own chrome."""
        return [self._theme.bg, self._theme.fg]

    def colours(self) -> list[str]:
        """``[bg, fg, *ramp]`` as Kotlin should draw them, OLED applied."""
        if not self._oled:
            return [self._theme.bg, self._theme.fg, *self._palette.hexes]
        ramp = list(self._palette.hexes)
        return ["#000000", _oled_fg(self._theme), *(ramp if _animated(self._theme) else _blacken(ramp))]

    def use_theme(self, name: str, oled: bool = False) -> list[str] | None:
        """Switch theme and hand back every colour Kotlin needs, in one call."""
        if not self.set_theme(name):
            return None
        self._oled = bool(oled)
        return self.colours()

    def set_tree_colours(self, on: bool) -> bool:
        """Christmas Tree in its own colours (the "christmas" theme, only that mode's; desktop
        ``christmas_colours``) or in the theme's."""
        self._tree_colours = bool(on)
        return self._tree_colours

    def tree_hexes(self) -> list[str]:
        """The tree's own colours, in the order its frames index them (modes/christmas.py
        ``paint_table``): the palette Kotlin paints a frame with when it says it carries tints."""
        from spektr_audio.modes.christmas import paint_table

        return paint_table()

    def set_oled(self, on: bool) -> list[str]:
        """Toggle true black and return the colours that follow from it."""
        if bool(on) != self._oled:
            self._swatches = None
        self._oled = bool(on)
        return self.colours()

    def set_bands(self, n: int) -> int:
        """Change how many bars are drawn, live — desktop's band-count setting."""
        self._bars_wanted = _clamp_bars(n)
        self._analyser.set_bands(self._bars_wanted or N_BANDS)
        return self._bars_wanted

    def set_sensitivity(self, value: float) -> float:
        """Manual trim on top of the analyser's autosens — desktop's ``[``/``]``."""
        v = max(0.15, min(8.0, float(value)))
        self._analyser.sensitivity = v
        return v

    def set_lyric_script(self, name: str) -> str:
        """"original" (the Indian scripts in Latin letters, as on the desktop) or "native" (their own letters, shaped by the app over the grid: ``overlay``)."""
        if name in ("original", "native"):
            self._lyric_script = name
            self._words.set_native(name == "native")
        return self._lyric_script

    def set_native_letters(self, name: str) -> str:
        """"off" (romanised words stay in Latin letters) or "convert" (they are written in their own script, in the native script only: ``_Words._convert_native``)."""
        current = getattr(self, "_native_letters", getattr(self, "_hindi_letters", "off"))
        if name in ("off", "convert"):
            self._native_letters = name
            self._hindi_letters = name
            self._words.set_native_letters(name == "convert")
            if name == "off":
                _native.release_lexicons()
            return self._native_letters
        self._native_letters = current
        self._hindi_letters = current
        return current

    # The old name, kept working for callers that still use it.
    def set_hindi_letters(self, name: str) -> str:
        return self.set_native_letters(name)

    def set_lyric_align(self, name: str) -> str:
        """Where the Lyrics mode puts its lines: "left", "centre" or "right"."""
        if name in ("left", "centre", "right"):
            self._lyric_align = name
        return self._lyric_align

    def set_lyric_delay(self, ms: int) -> int:
        """How far the words run behind the player's position, in ms (the headset's own delay)."""
        ms = int(max(-LYRIC_DELAY_MAX_MS, min(LYRIC_DELAY_MAX_MS, int(ms))))
        self._words.delay = ms / 1000.0
        return ms

    def wind_down(self, seconds: float) -> None:
        """Stop, the glide way: from now the music the analyser hears is turned down to silence over ``seconds``, evenly in decibels, so the mode settles as if the song faded out."""
        self._wind = (time.monotonic(), max(0.1, float(seconds)))

    def wind_clear(self) -> None:
        """The music at full volume again: capture started (or a glide was called off)."""
        self._wind = None

    def stop_morph(self, seconds: float) -> None:
        """Stop, the morph way: from now the picture dissolves into nothing over ``seconds``, the mode running and hearing the music all the while, in its family's morph entrance played out."""
        self._exit = (time.monotonic(), max(0.1, float(seconds)))
        self._enter = None

    def home_entrance(self, seconds: float = _dissolve.SECONDS) -> None:
        """After a stop: the mode morphs back in from nothing, as on a mode change. Ends any exit."""
        self._exit = None
        self._enter = (time.monotonic(), max(0.1, float(seconds)))

    def _transit(self, mode, out: tuple) -> tuple:
        """The frame through a stop morph or the home entrance, if one is running."""
        if self._exit is None and self._enter is None:
            return out
        codes = out[0]
        blank = (np.full_like(codes, _SPACE), np.zeros_like(out[1]))
        if len(out) == 3:
            blank += (np.full_like(out[2], 255),)
        style = _dissolve.Style(entrance=_dissolve.ENTRANCES.get(mode.group) or "draw", travel=False)
        now = time.monotonic()
        if self._exit is not None:
            t0, length = self._exit
            p = (now - t0) / length
            return blank if p >= 1.0 else _dissolve.blend(out, blank, _dissolve.ease(p), style=style)
        t0, length = self._enter
        p = (now - t0) / length
        if p >= 1.0:
            self._enter = None
            return out
        return _dissolve.blend(blank, out, _dissolve.ease(p), style=style)

    def set_lyric_text(self, name: str) -> str:
        """"real" (Lyrics and Lyric Line drawn by the app as real text: ``lyric_stage``) or "grid" (the engine draws them in the grid, as on the desktop)."""
        if name in ("real", "grid"):
            self._lyric_text = name
        return self._lyric_text

    def set_lyric_sweep(self, name: str) -> str:
        """How the sweep lights a line: "smooth" (letter by letter), "word" (a word whole as soon as it is reached) or "line" (the whole line at once)."""
        if name in _lyrics.SWEEPS:
            self._words.sweep = name
        return getattr(self._words, "sweep", "smooth")

    def set_second_line(self, on: bool) -> bool:
        """Under each native line, its reading in Latin letters (the stage's ``roman``), or not."""
        self._second_line = bool(on)
        return self._second_line

    def _stage_levels(self, levels) -> list[int]:
        """The stage's brightness steps as ramp indices, turned with an animated theme's loop."""
        if not _animated(getattr(self, "_theme", None)):
            return list(levels)
        k = self._rainbow_shift()
        return [(int(v) + k) % RAMP_STEPS for v in levels]

    def _rainbow_shift(self) -> int:
        """How far round its loop an animated theme has turned, in ramp steps: one turn every RAINBOW_SECONDS_PER_CYCLE, as on the desktop (ui/widget.py)."""
        t0 = getattr(self, "_rainbow_t0", None)
        if t0 is None:
            t0 = self._rainbow_t0 = time.monotonic()
        return int(round((time.monotonic() - t0) / RAINBOW_SECONDS_PER_CYCLE * RAMP_STEPS)) % RAMP_STEPS

    def lyric_stage(self, known: str = "") -> str:
        """The last frame's words for the app to draw as real text, or "" when the grid has them."""
        st = self._stage
        if not st:
            return ""
        second = getattr(self, "_second_line", False)
        sid = st["id"] + ("r" if second else "")
        same = sid == known
        roman = "\x1e".join(st.get("roman", ())) if second else ""
        band = st.get("band")
        fields = ("s4", st["kind"], sid, st["message"], st["track"], str(st["index"]),
                  f"{st['progress']:.4f}", str(int(st["synced"])), str(int(st["exact"])),
                  str(st["playing"]), f"{st['position']:.3f}", f"{st['duration']:.3f}",
                  f"{st['lead']:.3f}", st["align"][:1], f"{st['gain']:.3f}",
                  ",".join(map(str, self._stage_levels(st["levels"]))), f"{st.get('kick', 0.0):.3f}",
                  "=" if same else ",".join(map(str, st.get("repeats", ()))),
                  "=" if same else roman,
                  f"{band[0]:.4f},{band[1]:.4f}" if band else "",
                  str(st.get("scroll", st["index"])),
                  "=" if same else "\x1e".join(st["lines"]))
        return "\x1f".join(f.replace("\x1f", " ") for f in fields)

    def overlay(self) -> str:
        """The last frame's lines of native text, for the app to shape and draw over the grid."""
        items = self._overlay or ()
        return "".join("".join((str(it[0]), str(it[1]), str(it[2]), str(it[4]), str(it[5]),
                                          str(it[6]), it[7][:1], it[3]) + ((str(it[8]),) if len(it) > 8 else ()))
                            for it in items)

    def set_motion(self, name: str) -> str:
        """Switch the motion profile, live — desktop settings' motion row."""
        if name not in PROFILES:
            return self._motion
        if name != self._motion:
            self._motion = name
            for spring in (self._spring, self._stereo_l, self._stereo_r):
                spring.retune(**PROFILES[name])
            self._plain.retune(PROFILES[name])
        return name

    def mode_names(self) -> list[str]:
        """The modes the picker offers — everything except the hidden ones."""
        return [*SCENES, *(m.name for m in android_offered())]

    def set_track(self, title: str, artist: str, duration: float, position: float, playing: bool,
                  age: float) -> None:
        """What the tablet is playing: from the media session, ``age`` seconds after the position was read."""
        self._words.set_track(title, artist, duration, position, playing, age)

    def profile(self, hops: int = 600) -> None:
        """Debug builds: profile the next ``hops`` analyser steps and print the top functions."""
        import cProfile
        self._prof = [cProfile.Profile(), 0, int(hops)]

    @staticmethod
    def _dump(prof, what: str) -> None:
        import io
        import pstats
        out = io.StringIO()
        pstats.Stats(prof, stream=out).sort_stats("tottime").print_stats(30)
        print(f"PROFILE {what}\n" + out.getvalue())

    def replay(self, path: str) -> bool:
        """Debug builds: feed a 16-bit wav into the analyser at real speed, looping, as capture would."""
        import wave
        try:
            w = wave.open(path)
            sr, ch = w.getframerate(), w.getnchannels()
            x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").reshape(-1, ch).astype(np.float32) / 32768.0
        except Exception:  # noqa: BLE001
            return False
        if ch == 1:
            x = np.repeat(x, 2, axis=1)
        self._sr = sr
        self._replay = True

        def pump() -> None:
            hop = 480
            while self._replay:
                t0 = time.perf_counter()
                for i in range(0, len(x) - hop, hop):
                    if not self._replay:
                        return
                    block = np.ascontiguousarray(x[i:i + hop])
                    self._ring.push(block)
                    self._last_push = time.monotonic()
                    lag = t0 + (i + hop) / sr - time.perf_counter()
                    if lag > 0:
                        time.sleep(lag)

        threading.Thread(target=pump, daemon=True, name="spektr-replay").start()
        return True

    def lyric_fonts(self, mode: str = "", w: int = 0, h: int = 0) -> list[str]:
        """The fonts that draw every test line big in ``mode`` at ``w`` x ``h``; all of them with no size."""
        if not mode or w <= 0 or h <= 0:
            return list(LYRIC_FONTS)
        key = (mode, int(w), int(h))
        cached = self._font_fit.get(key)
        if cached is not None:
            return cached
        from spektr_audio.modes import bootleg as _bl
        from spektr_audio.modes import lyric_line as _ll
        if mode == "Bootleg":
            lay = _bl._layout(int(w), int(h))["lyric"]
            aw, ah = lay["aw"], lay["ah"]
        else:
            aw, ah = int(w) - 1, max(3, int(h) - 4)
        tests = _FIT_LINES + ((_FIT_LONG,) if mode == "TTY" else ())
        out = [f for f in LYRIC_FONTS if f == "plain" or all(_ll._art_fit(f, t, aw, ah) for t in tests)]
        self._font_fit[key] = out
        return out

    def font_preview(self, key: str, text: str = "words") -> str:
        """``text`` in the grid font ``key`` as the grid draws it, rows between newlines, for the font picker's tiles; "" when the font cannot draw it."""
        from spektr_audio import fonts as _fonts
        if key == "plain":
            return text
        font = _fonts.load(key)
        if font is None:
            return ""
        prepared = _fonts.prepare(text, font)
        art = _fonts.render(key, prepared) if prepared else None
        if art is None:
            return ""
        rows = ("".join(chr(c) if c else " " for c in row).rstrip() for row in art.chars.tolist())
        return "\n".join(rows).strip("\n")

    def set_mode_font(self, mode: str, key: str) -> str:
        """The font ``mode`` draws its words in; "" puts back the mode's own. Returns what it took."""
        key = (key or "").strip().lower()
        if key and key not in LYRIC_FONTS:
            key = ""
        self._fonts[mode] = key
        env = _FONT_ENV.get(mode)
        if env is not None:
            if key:
                os.environ[env] = key
            else:
                os.environ.pop(env, None)
        return key

    def song_language(self) -> str:
        """The playing song's language by its letters ("ja", "hi", "ml", "ru"...), "" for Latin: the words found, else the title (``lyrictext.language``)."""
        words = self._words
        found = words.found
        key = (id(found), words.song.title if words.song is not None else "")
        if getattr(self, "_lang_key", None) != key:
            lines = [line for _w, line in found.lines] if found is not None else []
            self._lang_key = key
            self._lang = LT.language(lines, key[1])
        return self._lang

    def lyrics_state(self) -> str:
        """``waiting``, ``searching``, ``ready`` or ``none``, for the app to say why there are no words."""
        return self._words.state

    def mode_groups(self) -> list[str]:
        """The group of each name in [mode_names], in the same order, for the picker's sections."""
        return [*("scenes" for _ in SCENES), *(m.group for m in android_offered())]

    def scene_names(self) -> list[str]:
        """The subset of [mode_names] the GLES view draws, for Kotlin's switch."""
        return list(SCENES)

    def theme_names(self) -> list[str]:
        return sorted(self._themes())

    def user_theme_names(self) -> list[str]:
        from spektr_audio.render.palette import load_user_themes

        try:
            return sorted(load_user_themes(self._user_dir()))
        except Exception:  # noqa: BLE001
            return []

    # -- the theme editor (Android's ThemeEditor.kt) --------------------------------------------

    def theme_spec(self) -> list[str]:
        """The current theme's six colours: ``[low, mid, high, accent, bg, fg]``."""
        t = self._theme
        return [t.low, t.mid, t.high, t.accent or t.mid, t.bg, t.fg]

    @staticmethod
    def _draft(low: str, mid: str, high: str, accent: str, bg: str, fg: str, name: str = "preview"):
        """A theme from the editor's six colours; ``bg`` and ``fg`` empty follow the ramp."""
        from spektr_audio.render.palette import Theme, derive_bg, derive_fg

        bg = bg or derive_bg(low, mid, high)
        fg = fg or derive_fg(high, bg)
        return Theme(name, low, mid, high, bg, fg, accent or mid)

    def preview_theme(self, low: str, mid: str, high: str, accent: str, bg: str, fg: str) -> list[str]:
        """Draw with these colours, unsaved, and hand back the colours Kotlin paints with."""
        self._theme = self._draft(low, mid, high, accent, bg, fg)
        self._palette = Palette(self._theme)
        return self.colours()

    def look_alike(self, low: str, mid: str, high: str, accent: str, bg: str, fg: str) -> str:
        """The theme these colours look like on screen, or "": compared over the ramp's visible part, with true black applied when it is on (it hides the dark end, so more themes meet there)."""
        return _look_alike(self._draft(low, mid, high, accent, bg, fg), self._themes(), self._oled)

    def save_theme(self, name: str, low: str, mid: str, high: str, accent: str, bg: str, fg: str) -> str:
        """Save as a user theme (``themes/<name>.toml``, as the desktop's editor writes) and use it."""
        from spektr_audio.render.palette import available_theme_name, save_user_theme

        final = available_theme_name(name or "mine", self._user_dir())
        save_user_theme(self._draft(low, mid, high, accent, bg, fg, final), self._user_dir())
        self._swatches = None
        self.set_theme(final)
        return final

    def delete_theme(self, name: str) -> bool:
        """Delete one of the user's themes (never a built-in one)."""
        path = self._user_dir() / "themes" / f"{name}.toml"
        if name in BUILTIN and not path.exists():
            return False
        try:
            path.unlink()
        except OSError:
            return False
        self._swatches = None
        return True

    def theme_swatches(self, n: int = 6) -> list[list[str]]:
        """``[name, bg, fg, *n ramp colours]`` per theme, for painting the picker."""
        if self._swatches is None:
            rows = []
            themes = self._themes()
            for name in sorted(themes):
                spec = themes[name]
                hexes = list(Palette(spec).hexes)
                bg, fg = spec.bg, spec.fg
                if self._oled:
                    bg, fg = "#000000", _oled_fg(spec)
                    if not _animated(spec):
                        hexes = _blacken(hexes)
                step = max(1, len(hexes) // n)
                picked = list(hexes[::step][:n])
                while len(picked) < n:
                    picked.append(hexes[-1])
                rows.append([name, bg, fg, *picked])
            self._swatches = rows
        return self._swatches

    def render(self, name: str, w: int, h: int) -> bytes:
        """Run one mode at this grid size and return the packed grid."""
        began = time.monotonic()
        self._feed_silence(began)
        if began - self._pinned_at > 1.0:
            self._repin(began)
        scene = SCENE_INDEX.get(name)
        mode = None if scene is not None else self._modes.get(name)
        if mode is None and scene is None:
            raise KeyError(f"no mode named {name!r}")

        if name != self._mode_name:
            self._state = {}
            self._mode_name = name

        now = time.monotonic()
        dt = min(0.2, max(1e-4, now - self._last_t))
        self._last_t = now
        self._frame += 1

        f = self._analyser.frame
        if len(f.bands) != len(self._spring.x):
            n = len(f.bands)
            params = PROFILES[self._motion]
            self._spring = Spring(n, **params)
            self._peaks = Peaks(n)
            self._stereo_l = Spring(n, **params)
            self._stereo_r = Spring(n, **params)
            self._state = {}

        punch = {}
        if self._motion == "glide":
            bands_t, bands_l_t, bands_r_t = (spread(b) for b in (f.bands, f.bands_l, f.bands_r))
        else:
            bands_t, bands_l_t, bands_r_t = f.bands, f.bands_l, f.bands_r

        if self.react_hits:
            self._plain.step(bands_t, dt, punch, PROFILES[self._motion])
        bands_t, bands_l_t, bands_r_t, punch = self._reaction.step(
            f, now, bands_t, bands_l_t, bands_r_t, punch, self.react_hits,
            getattr(self._analyser, "_band_hz", None), mode=name)
        self._spring.step(bands_t, dt, **punch)
        self._peaks.step(self._spring.x, dt)
        self._stereo_l.step(bands_l_t, dt, **punch)
        self._stereo_r.step(bands_r_t, dt, **punch)
        if f.seq != self._last_seq:
            self._trace.step(f.wave, dt)
            self._last_seq = f.seq

        onsets = max(0, f.onset_seq - self._last_onset_seq)
        self._last_onset_seq = f.onset_seq
        seq = self._reaction.onset_seq(f)
        accents = max(0, seq - self._last_accent_seq)
        self._last_accent_seq = seq
        acc = f.accent_seq
        accent_only = max(0, acc - getattr(self, "_last_accent_only", acc))
        self._last_accent_only = acc
        if beat_only(mode):
            accents = accent_only

        own = float(self._spring.x.mean())
        energy = self._plain.energy(own) if self.react_hits else own
        self._stats_frames += 1
        self._stats_dt += dt
        self._stats_energy += energy
        self._stats_onsets += onsets
        self._stats_band_peak = max(self._stats_band_peak, float(self._spring.x.max()))

        self._pulse *= math.exp(-dt / _PULSE_TAU)
        if onsets:
            hard = min(1.0, max(0.0, float(f.onset_strength)))
            self._pulse = 1.0
            self._hardest = hard
            self._hits += onsets

        if scene is not None:
            out_bytes = self._pack_scene(scene, f, energy, now - self._t0)
            spent = time.monotonic() - began
            self._stats_render += spent
            self._stats_render_max = max(self._stats_render_max, spent)
            return out_bytes

        ctx = Ctx(
            w=w, h=h,
            bands=self._plain.bands_for(mode, self._spring.x, self.react_hits),
            peaks=self._peaks.value,
            bands_l=self._stereo_l.x, bands_r=self._stereo_r.x,
            wave=self._trace.value if self._trace.value is not None else f.wave,
            stereo=f.stereo,
            frame=self._frame,
            t=now - self._t0,
            dt=dt,
            energy=energy, silent=f.silent,
            palette=self._palette, state=self._state,
            # The tree's own colours on its GPU path only: cells index the theme's ramp.
            paint="christmas" if (name == "Christmas Tree" and self._tree_colours and self._gpu_dots
                                  and name not in self._gpu_off) else "",
            bars=self._bars_wanted,
            onset_seq=self._reaction.onset_seq(f, mode), onsets=accents, drops=self._reaction.drops,
            onset_strength=self._reaction.onset_strength(f, mode),
            flux=self._reaction.flux(f), tempo_bpm=f.tempo_bpm, beat_phase=f.beat_phase,
            hits=getattr(f, "hits", None) if self.react_hits else None,
            drums=f.drums, chroma=f.chroma,
            bar_phase=f.bar_phase, beat_in_bar=f.beat_in_bar, bar_confidence=f.bar_confidence,
            key=f.key, key_confidence=f.key_confidence, key_uncertain=f.key_uncertain,
            lyric=(self._words.view(dt, bool(f.silent)) if self._listening
                   else _lyrics.LyricsView("idle", self._words.track_name())) if name in LYRIC_MODES else None,
            lyric_line_font=self._fonts.get("Lyric Line") or "pixel",
            lyric_script=self._lyric_script,
            lyric_align=self._lyric_align,
            overlay=[] if (name in LYRIC_MODES and self._lyric_script == "native") else None,
            stage={} if (name in STAGE_MODES and self._lyric_text == "real") else None,
        )
        if name in IDLE_MODES and not self._listening and not self._replay:
            self._idle_drift(ctx, began)
        else:
            self._idle_since = None
        self._overlay = ctx.overlay
        self._stage = ctx.stage

        if self._gpu_dots and name in GPU_FIELD_NAMES and name not in self._gpu_off:
            import importlib

            shader_id, module, fn = GPU_FIELD_NAMES[name]
            mod = importlib.import_module(f"spektr_audio.modes.{module}")
            if mode is not None:
                family_in(mode, ctx)          # the scenic swell reaches the GPU scenes too
            m0 = time.thread_time()
            fine = GPU_FINE.get(name, 1)
            gctx = dataclasses.replace(ctx, w=ctx.w * fine, h=ctx.h * fine) if fine > 1 else ctx
            if name in GPU_THIN:
                vals = getattr(mod, fn)(gctx, thin=GPU_THIN[name])
            else:
                vals = getattr(mod, fn)(gctx)
            extra = b""
            if vals is not None and name in GPU_FIELD_BYTES:
                key = (name, gctx.dot_cols, gctx.dot_rows)
                town = key != self._gpu_town
                extra = getattr(mod, GPU_FIELD_BYTES[name])(gctx, town)
                self._gpu_town = key
            self._stats_mode += time.thread_time() - m0
            if vals is not None:
                out_bytes = b"".join((
                    _HEADER.pack(_MAGIC, WIRE_VERSION, 7, len(vals),
                                 shader_id | (0 if ctx.paint else self._gpu_turn())),
                    np.ascontiguousarray(vals, dtype="<f4").tobytes(),
                    extra,
                ))
                spent = time.monotonic() - began
                self._stats_render += spent
                self._stats_render_max = max(self._stats_render_max, spent)
                return out_bytes

        if self._gpu_dots and name in GPU_DOT_NAMES:
            m0 = time.thread_time()
            fine = GPU_FINE.get(name, 1)
            gctx = dataclasses.replace(ctx, w=ctx.w * fine, h=ctx.h * fine) if fine > 1 else ctx
            vals = _gpu_dots_fn()(gctx, fine)
            self._stats_mode += time.thread_time() - m0
            if vals is not None:
                out_bytes = b"".join((
                    _HEADER.pack(_MAGIC, WIRE_VERSION, 6, len(vals), 1 | self._gpu_turn()),
                    np.ascontiguousarray(vals, dtype="<f4").tobytes(),
                ))
                spent = time.monotonic() - began
                self._stats_render += spent
                self._stats_render_max = max(self._stats_render_max, spent)
                return out_bytes

        m0 = time.thread_time()
        family_in(mode, ctx)
        out = self._transit(mode, hit_post(mode, ctx, mode.fn(ctx)))
        self._stats_mode += time.thread_time() - m0
        codes, cidx = out[0], out[1]
        bidx = out[2] if len(out) == 3 else None
        if _animated(self._theme):
            cidx, bidx = _rainbow(codes, cidx, bidx, self._rainbow_shift())
        if self._field_mode:
            plane, fw, fh = _field(codes, cidx, bidx)
            out_bytes = b"".join((
                _HEADER.pack(_MAGIC, WIRE_VERSION, 1, fw, fh),
                np.ascontiguousarray(plane, dtype=np.uint8).tobytes(),
            ))
        else:
            out_bytes = _pack(codes, cidx, bidx)
        spent = time.monotonic() - began
        self._stats_render += spent
        self._stats_render_max = max(self._stats_render_max, spent)
        return out_bytes

    def _gpu_turn(self) -> int:
        """An animated theme's turn for a GPU frame, in the header's high byte: 0 for a still
        theme, else 1 + ``_rainbow_shift``. The shader that colours the frame turns the loop and
        spreads it across the width, as ``_rainbow`` does to a grid."""
        return (1 + self._rainbow_shift()) << 8 if _animated(self._theme) else 0

    def _pack_scene(self, scene: int, f, energy: float, t: float) -> bytes:
        """One scene frame: ``planes == 5``, a flat block of float32."""
        bands = self._spring.x
        if len(bands) != SCENE_BANDS:
            bands = np.interp(
                np.linspace(0.0, 1.0, SCENE_BANDS),
                np.linspace(0.0, 1.0, len(bands)),
                bands,
            )
        left = float(self._stereo_l.x.mean())
        right = float(self._stereo_r.x.mean())
        head = [
            float(scene),
            float(t % 3600.0),
            float(np.clip(energy, 0.0, 1.0)),
            float(np.clip(bands[:SCENE_BANDS // 6].mean() * 1.4, 0.0, 1.0)),
            float(np.clip(bands[SCENE_BANDS // 6:SCENE_BANDS // 2].mean() * 1.6, 0.0, 1.0)),
            float(np.clip(bands[SCENE_BANDS // 2:].mean() * 2.0, 0.0, 1.0)),
            float(self._pulse),
            float(self._hardest),
            float(f.beat_phase),
            float(np.clip(f.tempo_bpm / 200.0, 0.0, 1.5)),
            float(np.clip(f.flux, 0.0, 1.0)),
            float(np.clip(bands.max(), 0.0, 1.0)),
            float(np.clip((right - left) * 4.0, -1.0, 1.0)),
            float(self._hits % 1024),
            1.0 if f.silent else 0.0,
            0.0,
        ]
        assert len(head) == SCENE_HEAD
        block = np.asarray(head + list(np.clip(bands, 0.0, 1.0)), dtype="<f4")
        return b"".join((
            _HEADER.pack(_MAGIC, WIRE_VERSION, 5, SCENE_FLOATS, 1),
            block.tobytes(),
        ))

    _gpu_dots = False
    _listening = True

    def set_listening(self, on: bool) -> None:
        """Whether capture is on."""
        self._listening = bool(on)

    def set_gpu_dots(self, on: bool) -> None:
        """Whether GPU dot modes may send numbers instead of glyphs: the GPU grid view is up."""
        if bool(on) != self._gpu_dots:
            self._gpu_dots = bool(on)
            self._state = {}
            self._gpu_town = None

    #: The scene whose textures the GPU holds, as (mode, width, height) in dots.
    _gpu_town = None

    #: GPU scenes this GPU cannot draw (a shader its driver refused; Star Trails without a float
    #: picture): drawn here, in cells, instead.
    _gpu_off: frozenset = frozenset()

    def set_gpu_off(self, ids) -> None:
        """The GPU scenes this device's GPU cannot draw, by shader id (names work too); the engine
        draws them itself."""
        by_id = {v[0]: k for k, v in GPU_FIELD_NAMES.items()}
        self._gpu_off = frozenset(n if isinstance(n, str) else by_id.get(int(n), "") for n in ids)

    def resend_gpu_static(self) -> None:
        """The GPU's surface is new and holds no textures: send a scene's town with its next frame."""
        self._gpu_town = None

    def set_field_mode(self, on: bool) -> None:
        """Draw as a picture rather than as glyphs."""
        self._field_mode = bool(on)


FIELD_EMPTY = 255

_BRAILLE_BITS = ((0, 0), (1, 0), (2, 0), (0, 1), (1, 1), (2, 1), (3, 0), (3, 1))


#: How far down the glide stop turns the music, in decibels, before it cuts to silence.
WIND_DB = 60.0

#: One turn of an animated theme's colour loop, in seconds: the desktop's (ui/widget.py).
RAINBOW_SECONDS_PER_CYCLE = 10.7


def _animated(theme) -> bool:
    return bool(getattr(theme, "animated", False))


def _rainbow(codes: np.ndarray, cidx: np.ndarray, bidx, shift: int):
    """An animated theme on Android as on the desktop (``widget._animate_ramp``): the loop turned by ``shift`` steps and one full turn spread across the width, on drawn cells only."""
    h, w = codes.shape
    cols = np.rint(np.arange(w, dtype=np.float64) * RAMP_STEPS / max(w, 1)).astype(np.int32) + shift
    lit = (codes != _SPACE) & (codes != 0)
    cidx = np.where(lit, (cidx.astype(np.int32) + cols[None, :]) % RAMP_STEPS, cidx)
    if bidx is not None:
        bidx = np.where(lit, (bidx.astype(np.int32) + cols[None, :]) % RAMP_STEPS, bidx)
    return cidx, bidx


def _field(codes: np.ndarray, cidx: np.ndarray, bidx: np.ndarray | None) -> tuple[np.ndarray, int, int]:
    """Unpack a glyph grid into the picture those glyphs would have drawn."""
    h, w = codes.shape
    fg = cidx.astype(np.uint8)
    bg = bidx.astype(np.uint8) if bidx is not None else None

    braille = (codes >= 0x2800) & (codes <= 0x28FF)
    if braille.any():
        sr, sc = 4, 2
        out = np.full((h * sr, w * sc), FIELD_EMPTY, dtype=np.uint8)
        bits = np.where(braille, codes - 0x2800, 0)
        for bit, (dr, dc) in enumerate(_BRAILLE_BITS):
            on = (bits >> bit) & 1
            sub = out[dr::sr, dc::sc]
            np.copyto(sub, fg, where=on.astype(bool))
        solid = ~braille & (codes != 0) & (codes != 0x20)
        if solid.any():
            for dr in range(sr):
                for dc in range(sc):
                    sub = out[dr::sr, dc::sc]
                    np.copyto(sub, fg, where=solid)
        return out, w * sc, h * sr

    upper = codes == 0x2580
    full = codes == 0x2588
    lower = codes == 0x2584
    if upper.any() or full.any() or lower.any():
        top = np.where(full | upper, fg, bg if bg is not None else FIELD_EMPTY)
        bot = np.where(full | lower, fg, bg if bg is not None else FIELD_EMPTY)
        blank = (codes == 0) | (codes == 0x20)
        if bg is None:
            top = np.where(blank, FIELD_EMPTY, top)
            bot = np.where(blank, FIELD_EMPTY, bot)
        other = ~(upper | full | lower | blank)
        top = np.where(other, fg, top)
        bot = np.where(other, fg, bot)
        out = np.empty((h * 2, w), dtype=np.uint8)
        out[0::2] = top
        out[1::2] = bot
        return out, w, h * 2

    solid = (codes != 0) & (codes != 0x20)
    base = bg if bg is not None else np.full_like(fg, FIELD_EMPTY)
    return np.where(solid, fg, base).astype(np.uint8), w, h


def _pack(codes: np.ndarray, cidx: np.ndarray, bidx: np.ndarray | None) -> bytes:
    """Header then planes, each C-contiguous, no padding between them."""
    h, w = codes.shape
    planes = 3 if bidx is not None else 2
    parts = [
        _HEADER.pack(_MAGIC, WIRE_VERSION, planes, w, h),
        np.ascontiguousarray(codes, dtype="<i4").tobytes(),
        np.ascontiguousarray(cidx, dtype=np.uint8).tobytes(),
    ]
    if bidx is not None:
        parts.append(np.ascontiguousarray(bidx, dtype=np.uint8).tobytes())
    return b"".join(parts)
