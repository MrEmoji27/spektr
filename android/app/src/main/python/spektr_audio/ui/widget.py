"""The visualiser widget."""

from __future__ import annotations

import time
import traceback

import numpy as np
from textual.reactive import reactive
from textual.strip import Strip
from textual.widget import Widget

from .. import crash, dissolve, fontstyles, termcaps, termenv
from .. import display as display_probe
from .. import lyrictext as LT
from .. import modes as mode_registry
from ..analysis import ANALYSES_PER_SEC, N_BANDS, Analyser
from ..capture import Capture
from ..config import (
    ECO_BANDS,
    ECO_FPS,
    FPS_MAX,
    FPS_UNLIMITED,
    MORPH_CHOICES,
    MOTION_CHOICES,
    MOTION_DEFAULT,
    PIXELS_CHOICES,
    REACT_CHOICES,
    Settings,
)
from ..modes import Ctx, family_in, hit_post, wild_slam
from ..motion import (
    PROFILES,
    Peaks,
    Spring,
    Trace,
    spread,
)
from ..palette import AUTO, RAMP_STEPS, Palette, all_themes, theme_from_textual
from ..platform import power as power_probe
from ..plugins import BadModeOutput, Quarantine, validate
from ..react import Plain, Reaction, beat_only
from ..render import SPACE, direct, kitty, make_strips, sixel, textraster
from ..render import stage as text_stage
from ..render.palette import (
    RAINBOW_SECONDS_PER_CYCLE,
    Theme,
    hex_to_rgb,
    rainbow_hues,
    rainbow_index,
    rgb_to_hex,
)
from . import governor as eco_governor
from . import postcard as postcard_view
from .banner import CHROME_THEME, chrome_theme
from .warm import ModeWarmer

#: A theme one mode has to itself: Christmas Tree's own colours (green boughs, red bulbs, a gold
#: star, presents each in its own colour). Listed with the themes only while that mode is on
#: screen; the rest of spektr (the deck, banners, other modes) keeps the theme picked.
XMAS_THEME = "christmas"
XMAS_MODE = "Christmas Tree"
XMAS_NOTE = "christmas — the tree's own colours, this mode only"


def xmas_palette(transparent: bool) -> Palette:
    """The tree's own colours as a palette: its paint table (modes/christmas.py ``paint_table``)."""
    from ..modes.christmas import paint_table

    theme = Theme(XMAS_THEME, "#1f9e4a", "#ff2a2a", "#ffc83d", "#000000", "#ffe9a8", "#ffc83d")
    return Palette.from_hexes(theme, paint_table(), transparent)


#: The lyric modes whose words can be drawn as real text, as on Android (spektr_android.STAGE_MODES).
STAGE_MODES = frozenset({"Lyrics", "Lyric Line", "TTY"})
#: Modes that hand only their native-script lines to real text, in a box of their own (desktop).
APART_MODES = frozenset({"Bootleg", "Lyric Gonio", "Lyric Gonio Hollow"})


def _cells_where(a, mask: np.ndarray) -> np.ndarray:
    """The cells of grid array ``a`` (rows, cols, ...) that ``mask`` (rows, cols) marks."""
    a = np.asarray(a)
    n, m = min(a.shape[0], mask.shape[0]), min(a.shape[1] if a.ndim > 1 else 0, mask.shape[1])
    if a.ndim < 2:
        return a[:n][mask[:n].any(axis=1)]
    return a[:n, :m][mask[:n, :m]]

SLOW_MODE_MS = 11.0
PACE_CLIMB = 0.8        # the pacer steps the rate up when a frame fits this share of the next step's budget
SIXEL_FPS = 30          # pixels (render/sixel.py) this often through a switch, and never fewer
SIXEL_FPS_HELD = 60     # ... up to this often once a mode is held and its picture fits the time
SIXEL_HOLD_S = 1.5      # ... held: this long since the switch, and no morph running
SIXEL_BACKLOG = 1       # ... and not while more than this many writes wait for the terminal
TEXT_BACKLOG = 2        # ... and a direct text frame is not built while more than this many wait
SIXEL_DOUBLE_MS = 30.0  # a paint (mode, image, write) at fine or double detail slower than this, too slow for SIXEL_FPS ...
SIXEL_SLOW_FRAMES = 15  # ... this many frames in a row: that mode steps down for the rest of this visit
# ... unless the machine was busy, not the mode heavy: other programs took SIXEL_BUSY of the machine
# or more over the slow run. Then, once SIXEL_RETRY_S has gone, SIXEL_CALM_FRAMES paints in a row
# were under half of too slow, and the others' load is down to SIXEL_EASED of what it was (or
# SIXEL_QUIET), the detail goes back up one step. Falling again within twice the wait doubles it, to
# SIXEL_RETRY_MAX_S (2026-12-03: Lanterns stayed coarse after one spell of heavy load). Not the
# paint's own CPU time: under load this laptop's cores slow down, and a 20 ms paint took 40 ms on
# the CPU itself, never starved.
SIXEL_BUSY = 0.35
SIXEL_EASED = 0.6
SIXEL_QUIET = 0.2
SIXEL_RETRY_S = 10.0
SIXEL_RETRY_MAX_S = 80.0
SIXEL_CALM_FRAMES = 60
#: Modes held to a frame band whatever the fps setting: (floor, ceiling) pictures a second. The
#: ticks go no faster than the ceiling, so they leave the picture its time; the picture rate never
#: settles under the floor, and a paint too slow for the floor steps the detail down instead (2026-12-01: Night
#: Train, aiming at 60 fps and never under 40; at unlimited it gave 22 at fine detail).
MODE_FPS = {"Night Train": (40, 60)}
# The scenes of lines and shapes go finer: 8 x 16 dots to a cell, about a pixel and a quarter each
# on a 10 x 20 cell, the detail the Android GPU draws them at. Slow at that, a scene steps down to
# double. Not the particle scenes (Snow, Rain, Ember, Static Shooting Star): their flakes, drops,
# sparks and stars are sized in dots and would shrink to specks; the GPU keeps them their size.
SIXEL_FINE = 4
#: How many new postcards a second the banner gets (each costs ~15 ms at sixel 2x; ui/postcard.py).
POSTCARD_FPS = 20

FINE_MODES = frozenset({"Lanterns", "Skyline", "Lighthouse", "Breakers", "Vinyl", "Accelerando", "Spider Lily", "Higanbana", "Christmas Tree"})
OUTGOING_FULL_RATE = 0.5  # a morph draws the outgoing mode every frame while both modes fit in this share of a frame


IDLE_FPS = 15
IDLE_AFTER_S = 1.0


TEMPO_REFERENCE = 120.0


MINI_BUDGET_MS = 3.0
MINI_WARMUP = 5
_BLANKS = (SPACE, 0x2800)
#: Scenes by group that are rides all the same, and field modes that are really meters: what
#: ``_rainbow_style`` adds to and takes from the fields and wild groups.
RAINBOW_RIDES = frozenset({"Tunnel", "Tunnel In", "Crosscurrent", "Warp"})
RAINBOW_READOUTS = frozenset({"Spectro", "VFD"})


class _LoadRun:
    """Other programs' share of the machine over a run of paints: the whole machine's busy share
    (power_probe.MachineLoad) less this process's own CPU time."""

    def __init__(self) -> None:
        self._meter = power_probe.MachineLoad()
        self._meter.sample()
        self._cpu, self._t = time.process_time(), time.perf_counter()

    def others(self) -> float | None:
        busy = self._meter.sample()
        wall = time.perf_counter() - self._t
        if busy is None or wall <= 0.0:
            return None
        own = (time.process_time() - self._cpu) / (wall * power_probe.cores())
        return max(0.0, busy - own)


def rainbow_paint(codes, cidx, bidx, phase: float, style: str):
    """An animated theme's colours onto a picture, ``phase`` loops round, in whole ramp steps, so
    the palette never changes and the screen's own diff repaints only what moved (a palette rebuilt
    and the whole screen repainted every frame, as through 0.7.0, cost every cell's escapes 60+ times
    a second). ``style`` (``AudioVisualizer._rainbow_style``): ``"loop"`` turns each lit cell's
    index round the theme's own loop, spread once across the width; ``"light"`` points it into the
    paint table (palette.py ``rainbow_index``) in its column's hue, at its own brightness. A
    background index of 0 is "none of its own" (a transparent theme leaves it clear): kept."""
    w = codes.shape[1]
    lit = codes != SPACE
    if style == "loop":
        cols = np.arange(w, dtype=np.int64)
        shift = (cols * RAMP_STEPS // max(w, 1) + int(phase * RAMP_STEPS))[None, :]
        cidx = np.where(lit, (cidx.astype(np.int64) + shift) % RAMP_STEPS, cidx).astype(np.int32)
        if bidx is not None:
            bidx = np.where(lit & (bidx > 0), (bidx.astype(np.int64) + shift) % RAMP_STEPS,
                            bidx).astype(np.int32)
        return cidx, bidx
    hue = rainbow_hues(w, phase)[None, :]
    cidx = np.where(lit, rainbow_index(cidx, hue), cidx)
    if bidx is not None:
        bidx = np.where(bidx > 0, rainbow_index(bidx, hue), bidx)
    return cidx, bidx


class AudioVisualizer(Widget):
    DEFAULT_CSS = """
    AudioVisualizer {
        height: 1fr;
        background: #000000;
    }
    """

    # A plain value, not a repainting reactive: the picture is painted every tick either way (directly or through Textual), so Textual's automatic repaint on change would only add a full single-detail frame over the direct (double-detail) one on every switch.
    mode_name: reactive[str] = reactive("Bars", repaint=False)

    def __init__(
        self,
        device=None,
        settings: Settings | None = None,
        allow_mic: bool = False,
        config_dir=None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.settings = settings or Settings()
        self.show_fine = bool(getattr(self.settings, "fine_modes", False))
        self._config_dir = config_dir

        self.capture = Capture(device=device, allow_mic=allow_mic,
                               source=getattr(self.settings, "source", "system"),
                               source_device=getattr(self.settings, "source_device", ""))
        self.analyser = Analyser(self.capture.ring, lambda: self.capture.samplerate)
        self.analyser.voice = getattr(self.settings, "source", "system") == "mic"
        self.analyser.sensitivity = self.settings.sensitivity
        if self.settings.bands:
            self.analyser.set_bands(self.settings.bands)

        self.settings.transparent_background = bool(
            getattr(self.settings, "transparent_background", False)
        )
        self.palette = Palette(transparent=self.settings.transparent_background)
        self._themes = all_themes(self._config_dir)
        self._theme_name = self.settings.theme

        self._motion = (
            self.settings.motion
            if self.settings.motion in MOTION_CHOICES
            else MOTION_DEFAULT
        )
        self.settings.motion = self._motion
        self._spring, self._stereo_l, self._stereo_r = self._new_springs(N_BANDS)
        self._peaks = Peaks(N_BANDS)
        self._trace = Trace(tau=0.028)
        self._painted_nothing = False
        self._still_since: float | None = None
        self._idle_from: int | None = None
        self._reaction = Reaction()
        self._plain = Plain()

        self._mode_state: dict[str, dict] = {}
        # The same, for a mode drawn as pixels (double or fine detail). A mode's scratch holds one size
        # and is rebuilt for another, so one dict for both rebuilt it on every change of detail:
        # after a morph with a text mode the new mode went 1x -> 2x and paid its first frame again
        # (Tunnel: 33-50 ms, 2026-11-16).
        self._mode_state2: dict[str, dict] = {}
        # ... and at fine detail (the scenes). Its own too: a morph into a scene runs at double,
        # then the scene goes fine; one dict for both rebuilt it there, 50-100 ms (2026-11-26).
        self._mode_state4: dict[str, dict] = {}
        self._old_last: tuple | None = None       # the outgoing mode's last drawn picture, (name, picture)
        self._old_rested = False                  # ... and whether the last morph frame reused it
        self._old_fresh = False                   # ... and whether that picture is the one the morph began on
        self._drawn: set[tuple] = set()           # (mode, rows, cols) each mode has drawn at, warm or live
        self._primed: tuple | None = None         # the size the morph's tables were last built for
        self._recent: list[str] = []
        self._upcoming: str | None = None
        self._warmer = ModeWarmer()
        self._strips: list[Strip] | None = None
        self._screen = direct.Screen()
        self._direct = False
        self._frame = 0
        self._mini_states: dict = {}
        self._chrome_was: str | None = None
        self._mini_cache: tuple = (None, None)
        self._mini_skip: set[str] = set()
        self._mini_ms: dict[str, float] = {}
        self._mini_seen: dict[str, int] = {}
        self._mini_onset = 0
        self._last_onset_seq = 0
        self._t0 = time.monotonic()
        self._last = self._t0
        self._timer = None
        self._unlimited = display_probe.unlimited_fps(int(2 * ANALYSES_PER_SEC))
        self._target_fps = self._resolve_fps(self.settings.fps)
        self._fps = self._target_fps
        self._build_ms: float | None = None
        self._last_seq = -1

        self._preview: str | None = None
        #: The tree's own colours while a theme is only being looked at in the picker: True or
        #: False then, None to follow ``settings.christmas_colours``.
        self._xmas_view: bool | None = None
        self._xmas_pal: Palette | None = None
        self._preview_mode: str | None = None
        self._dissolve_from: str | None = None
        self._dissolve_started = 0.0
        self._dissolve_quick = False
        self._dissolve_push = 0.0
        self._eco_bands_were: int | None = None
        self._gov = eco_governor.Governor(power_probe.cores())
        self._load = power_probe.MachineLoad()
        self._gov_at = self._t0
        self._cpu_mark = time.process_time()
        self._last_frame: tuple | None = None
        self._last_frame_mode: str | None = None
        self._last_paint = ""                    # what it was drawn to be painted with (``_own_paint``)
        self._frozen_old: tuple | None = None
        self._sixel_text: set[str] = set()
        self._sixel_single: set[str] = set()
        self._sixel_coarse: set[str] = set()   # scenes too slow at fine detail: double instead
        # A mode stepped down while the machine was busy: name -> {"at", "wait", "busy", "calm", "run", "back"}
        self._sixel_down: dict[str, dict] = {}
        self._slow_run: _LoadRun | None = None   # other programs' load over the running slow paints
        self._lyric_seen: tuple = ()           # the lyric mode, song and state last drawn (_lyrics_view)
        self._sixel_up = False
        self._kitty: kitty.Pictures | None = None    # the pictures of pixels "kitty", once one is drawn
        self._stage_sheet: dict | None = None   # the mode's words for real text (Ctx.stage)
        self._stage = text_stage.Stage()
        self._stage_sent: tuple | None = None   # (where, pixels) of the words on screen
        self._sixel_t = -1.0
        self._pic_fps = SIXEL_FPS          # pictures of pixels a second now: SIXEL_FPS..SIXEL_FPS_HELD
        self._held_from = self._t0         # when the mode on screen came in
        self._sixel_slow_n = 0
        self._dt_owed = 0.0
        self._scale_now = 1

        self.quarantine = Quarantine()
        self.on_mode_disabled = None
        self._mode_ms: dict[str, float] = {}
        self._refresh_mode_window()

    def on_mount(self) -> None:
        self._warmer.prime(lambda: dissolve.bluenoise.mask(dissolve.MASK))
        self.apply_theme(self._theme_name, remember=False)
        self.mode_name = (
            self.settings.mode if mode_registry.get(self.settings.mode) else "Bars"
        )
        try:
            self.watch(self.app, "theme", self._on_app_theme, init=False)
        except Exception:  # noqa: BLE001 — not mounted yet, on_mount will redo it
            pass

        self.call_after_refresh(self._start_capture)
        self.analyser.start()
        self._retime(self.settings.fps, requested=True)
        if self.settings.eco == "on":
            self._apply_eco()

    def _start_capture(self) -> None:
        if not self.capture.stop_asked:
            self.capture.start()

    def on_unmount(self) -> None:
        self._drop_kitty()
        self._warmer.stop()
        self.analyser.stop()
        self.capture.stop()

    def _on_app_theme(self, *_args) -> None:
        if self._theme_name == AUTO:
            self.apply_theme(AUTO, remember=False)

    @property
    def status(self) -> str:
        return self.capture.status

    @property
    def on_mic(self) -> bool:
        return self.capture.on_mic

    @property
    def perf(self) -> str:
        ms = self._build_ms or 0.0
        return f"{self.mode_name} · {ms:.1f} ms/frame · {self._fps} fps"

    @property
    def level(self) -> str:
        """Input level against the gate — the readout for "why is it moving?"."""
        f = self.analyser.frame
        gate = self.analyser.gate
        ratio = f.rms / gate if gate else 0.0
        if f.silent:
            return f"gated · input {f.rms:.2e} is below the gate {gate:.1e}"
        return (
            f"input {f.rms:.2e} · gate {gate:.1e} · {ratio:.1f}x over · "
            f"strength {f.confidence * 100:.0f}%"
        )

    @property
    def level_rows(self) -> list[tuple[str, str]]:
        """``level`` as banner rows."""
        from .banner import level_rows

        f = self.analyser.frame
        return level_rows(f.rms, self.analyser.gate, f.silent, f.confidence)

    @property
    def mode_names(self) -> list[str]:
        """Every mode the picker, the cycle keys and shuffle offer."""
        pool = mode_registry.MODES if self.show_fine else mode_registry.listed()
        names = [m.name for m in pool if not self.quarantine.is_disabled(m.name)]
        chosen = set(self.settings.loadout or ())
        if not chosen:
            return names
        kept = [n for n in names if n in chosen]
        return kept or names

    def _mode_window(self, extra: str | None = None) -> list[str]:
        """The five modes that keep their working memory, likeliest first."""
        names = self.mode_names
        if self.mode_name not in names:
            names = [mode.name for mode in mode_registry.MODES]
        if not names:
            return []
        try:
            start = names.index(self.mode_name)
        except ValueError:
            start = 0
        count = min(5, len(names))
        if extra is None:
            extra = getattr(self, "_dissolve_from", None)
        likely = [self.mode_name, extra, self._upcoming, *self._recent[:1]]
        likely += [names[(start + offset) % len(names)] for offset in range(1, count)]
        window: list[str] = []
        for name in likely:
            if name is None or name in window or mode_registry.get(name) is None:
                continue
            window.append(name)
            if len(window) == count:
                break
        return window

    def held_modes(self) -> list[str]:
        """The modes keeping their working memory now, at most five: the one on screen and the ones likeliest next."""
        return list(self._mode_state)

    def _refresh_mode_window(self, extra: str | None = None) -> None:
        previous = self._mode_state
        window = self._mode_window(extra)
        self._mode_state = {name: previous.get(name) or self._blank_state() for name in window}
        self._mode_state2 = {name: self._mode_state2.get(name) or self._blank_state() for name in window}
        self._mode_state4 = {name: self._mode_state4.get(name) or self._blank_state() for name in window}
        self._drawn = {d for d in self._drawn if d[0] in self._mode_state}
        for name in window:
            mode_registry.ensure_loaded(name)
        size = self.size
        self._warm_window(size.width, size.height)

    def _warm_window(self, w: int, h: int) -> None:
        """Have the warmer draw a first frame for every mode the window holds that has not drawn one at this size."""
        if w < 2 or h < 1:
            return
        busy = (self.mode_name, self._dissolve_from)
        # Pixels draw a mode at double detail: warm it at that size, or the warm frame is for a
        # size it is never shown at and its first real frame pays in full (2026-11-16: 111 ms).
        double = self._direct and self._sixel_wanted()
        k = min(self._sixel_scale(), 2) if double else 1      # the morph's detail
        if self._primed != (h * k, w * k):
            self._primed = (h * k, w * k)
            self._warmer.prime(lambda rows=h * k, cols=w * k: dissolve.prime(rows, cols))
        # Under pixels a mode is drawn at its own detail, in a morph too (``_draw_scale``): warm
        # it there (2026-11-17: Tunnel's cold first frame after Boombox, 46 ms gap live;
        # 2026-11-26: a scene at fine after a double mode, 50-100 ms).
        for name in self._mode_state:
            if name in busy:
                continue
            k = self._pixel_scale(name) if double else 1
            state = self._states(k)[name]
            if (name, h * k, w * k) in self._drawn or any(
                    isinstance(key, tuple) and key[1:] == (w * k, h * k) for key in state):
                continue
            self._warmer.request(name, state, w * k, h * k, self.palette,
                                 self._warmed if k > 1 else self._warmed_plain)

    def _blank_state(self) -> dict:
        """A mode's working memory, new. It names its owner: the copies one widget keeps of a mode
        (a detail each, the banner's picture) can share what must not start over, such as
        Accelerando's clock."""
        return {"_owner": id(self)}

    def _states(self, scale: int) -> dict[str, dict]:
        """The modes' working memory for pictures drawn at ``scale``: plain, double or fine."""
        return self._mode_state4 if scale > 2 else self._mode_state2 if scale > 1 else self._mode_state

    def _plain_only(self, name: str | None) -> bool:
        """Whether pixels show ``name`` at the plain size: it draws text, or is too slow at double."""
        return name is not None and (name in self._sixel_text or name in self._sixel_single)

    def _retry_detail(self, name: str) -> None:
        """A mode stepped down while the machine was busy gets its full detail again on its next visit. The finer copy of its memory is stale by then: it starts over."""
        stale = [k for k, slow in ((SIXEL_FINE, self._sixel_coarse), (2, self._sixel_single)) if name in slow]
        if not stale:
            return
        self._sixel_coarse.discard(name)
        self._sixel_single.discard(name)
        self._sixel_down.pop(name, None)
        self._sixel_slow_n = 0
        for k in stale:
            self._states(k).pop(name, None)
        self._drawn = {d for d in self._drawn if d[0] != name}

    def _warmed(self, name: str, out: tuple) -> None:
        """A mode's warm frame at double detail: if it is not dots it will be shown as text at the plain size, so say so now and the next pass warms that size. Otherwise its first frame on screen is drawn twice."""
        self._warmed_plain(name, out)
        if len(out) != 2 or not sixel.is_dots(out[0]):
            self._sixel_text.add(name)

    def _warmed_plain(self, name: str, out: tuple) -> None:
        """Note the size a warm frame was drawn at (called on the warmer's thread)."""
        shape = getattr(out[0], "shape", None)
        if shape is not None and len(shape) == 2:
            self._drawn.add((name, *shape))

    def expect(self, name: str | None) -> None:
        """Name the mode that is coming next, so its memory is kept and its first frame drawn before it is shown."""
        if name == self.mode_name:
            name = None
        if name is not None and name != self._dissolve_from:
            self._retry_detail(name)
        self._upcoming = name
        self._refresh_mode_window(self._dissolve_from)

    def redraw(self) -> None:
        """Throw away the cached frame and build the next one from scratch."""
        self._invalidate()
        self._refresh_unless_direct()

    def set_mode(
        self,
        name: str,
        *,
        remember: bool = True,
        dissolve: bool = False,
        quick: bool = False,
        from_mode: str | None = None,
    ) -> None:
        """Switch to a mode by name — including a hidden one, deliberately."""
        if mode_registry.get(name) is None or self.quarantine.is_disabled(name):
            return
        previous = self.mode_name
        source = from_mode or previous
        crash.scene(mode=name)
        if name != previous:
            crash.note(f"mode {name}")
            self._retry_detail(name)
            self._pic_fps, self._held_from = self._pic_floor(name), time.monotonic()
            self._recent = [previous, *(n for n in self._recent if n not in (previous, name))][:3]
        if name == self._upcoming:
            self._upcoming = None
        if dissolve and name != source:
            self._start_morph(source, quick=quick)
        else:
            self._dissolve_from = None
        self.mode_name = name
        if name != previous:
            try:
                shown = getattr(self.app, "mode_shown", None)
            except Exception:  # noqa: BLE001 - no app running (a bare widget, as in tests)
                shown = None
            if shown is not None:
                shown(name)
        # Into or out of a mode's frame band; or under pixels, where the pacer drops a slow mode's
        # ticks to the floor at once, and a fast mode after it must not climb back six at a time.
        if ((MODE_FPS.get(name) != MODE_FPS.get(previous) or (self._sixel_up and name != previous))
                and self._timer is not None):
            self._retime(self._target_fps)
        self._refresh_mode_window(self._dissolve_from)
        self._invalidate()
        if remember:
            self._preview_mode = None
            self.settings.mode = name
        self._refresh_unless_direct()

    def _morph_span(self) -> float:
        """How long the morph that is running lasts."""
        if self._dissolve_quick or self._same_family(
            self._dissolve_from or "", self.mode_name
        ):
            return dissolve.FAMILY_SECONDS
        return dissolve.SECONDS

    def _morph_style(self, frame, family: bool) -> dissolve.Style:
        """How this frame of the morph should move."""
        scale = dissolve.SWEEP_FAMILY if family else 1.0
        tempo = float(getattr(frame, "tempo_bpm", 0.0) or 0.0)
        if tempo > 0.0:
            scale *= max(0.7, min(1.4, TEMPO_REFERENCE / tempo))
        if self.settings.morph == "classic":
            return dissolve.Style(
                sweep=dissolve.SWEEP * scale,
                wavefront=dissolve.WAVEFRONT * scale,
                levels=self._spring.x,
                handover=dissolve.CLASSIC_HANDOVER,
            )
        incoming = mode_registry.get(self.mode_name)
        entrance = dissolve.ENTRANCES.get(incoming.group) if incoming else None
        return dissolve.Style(
            sweep=dissolve.SWEEP * scale,
            wavefront=dissolve.WAVEFRONT * scale,
            levels=self._spring.x,
            entrance=entrance or "draw",
            travel=False,
        )

    def _start_morph(self, source: str, *, quick: bool) -> None:
        """Begin morphing out of ``source``'s picture into the current mode; barebones cuts straight over."""
        if self.settings.barebones:
            self._dissolve_from = None
            return
        self._dissolve_from = source
        self._dissolve_started = time.monotonic()
        self._dissolve_quick = quick
        self._dissolve_push = 0.0
        old = self._last_frame if self._last_frame_mode == source else None
        if old is not None and self._last_paint:
            # The tree's 170 colours; a morph is painted with the theme's 64. Handed on as it was,
            # leaving Christmas Tree ended spektr with an IndexError (2026-12-26).
            from ..modes.christmas import in_theme

            old = (old[0], in_theme(old[1], self.palette))
        self._frozen_old = old
        # The old mode's last picture is this morph's first old frame: the switch's first frame
        # draws the new mode only (2026-11-17).
        self._old_last = (source, self._frozen_old) if self._frozen_old is not None else None
        self._old_rested = False
        self._old_fresh = self._old_last is not None
        self._swarm = None

    def preview_mode(self, name: str) -> None:
        """Show a mode without committing to it — for the picker."""
        if self._preview_mode is None:
            self._preview_mode = self.mode_name
        self.set_mode(name, remember=False)

    def commit_mode(self, *, dissolve: bool = False) -> None:
        """Keep the previewed mode."""
        source, self._preview_mode = self._preview_mode, None
        if dissolve and source is not None and source != self.mode_name:
            self._start_morph(source, quick=True)
            self._invalidate()
        self.settings.mode = self.mode_name

    def cancel_mode_preview(self) -> None:
        if self._preview_mode is not None:
            back = self._preview_mode
            self._preview_mode = None
            self.set_mode(back, remember=False, dissolve=True, quick=True)

    def cycle_mode(self, step: int = 1) -> str:
        names = self.mode_names
        if not names:
            return self.mode_name
        try:
            i = (names.index(self.mode_name) + step) % len(names)
        except ValueError:
            i = 0
        self.set_mode(names[i], dissolve=True, quick=True)
        return self.mode_name

    def _quarantine_mode(self, name: str, detail: str) -> None:
        """Disable a mode that keeps failing and move somewhere safe."""
        crash.write("mode", f"the mode {name} kept failing and was switched off:\n\n{detail}",
                    config_dir=self._config_dir)
        first_line = (
            detail.strip().splitlines()[-1] if detail.strip() else "unknown error"
        )
        m = mode_registry.get(name)
        who = f"plugin {m.plugin}" if m and m.plugin else "mode"
        if self.on_mode_disabled is not None:
            try:
                self.on_mode_disabled(name, f"{who} {name} disabled — {first_line}")
            except Exception:
                pass
        if self.mode_name == name:
            fallback = next((n for n in self.mode_names if n != "None"), "None")
            self.set_mode(fallback, remember=False)

    @property
    def theme_names(self) -> list[str]:
        own = [XMAS_THEME] if self.mode_name == XMAS_MODE else []
        return [*own, AUTO, *self._themes.keys()]

    @property
    def theme_name(self) -> str:
        return XMAS_THEME if self.xmas_showing() else self._theme_name

    def xmas_showing(self) -> bool:
        """Whether the tree on screen is in its own colours (``XMAS_THEME``)."""
        if self.mode_name != XMAS_MODE:
            return False
        view = self._xmas_view
        return bool(self.settings.christmas_colours) if view is None else view

    def _own_paint(self, name: str) -> str:
        """What a mode paints with besides the theme's ramp (``Ctx.paint``): the tree its own
        colours, but not through a morph, where both pictures share the theme."""
        if name == XMAS_MODE and self._dissolve_from is None and self.xmas_showing():
            return XMAS_THEME
        return ""

    def apply_theme(self, name: str, *, remember: bool = True, own: bool = True) -> str:
        """``own``: picked for the mode on screen (the picker, the cycle key), so on Christmas Tree
        it also says whether the tree keeps its own colours. Shuffle passes False: the theme
        changes for the others and the tree keeps what it had."""
        crash.scene(theme=name)
        if name == XMAS_THEME:
            if self.mode_name != XMAS_MODE:
                return self.palette.note
            if remember and self._preview is not None and self._preview != self._theme_name:
                self.apply_theme(self._preview, remember=False, own=False)   # the others' theme as it was
            self._xmas_view = None if remember else True
            if remember:
                self.settings.christmas_colours = True
            self._invalidate()
            self._refresh_unless_direct()
            return XMAS_NOTE
        if own and self.mode_name == XMAS_MODE:
            self._xmas_view = None if remember else False
            if remember:
                self.settings.christmas_colours = False
        if name == AUTO:
            derived = theme_from_textual(self.app)
            if derived is not None:
                self.palette.set(derived)
            self._theme_name = AUTO
        else:
            theme = self._themes.get(name)
            if theme is None:
                self._themes = all_themes(self._config_dir)
                theme = self._themes.get(name)
            if theme is None:
                return self.palette.note
            self.palette.set(theme)
            self._theme_name = name

        if remember:
            self._preview = None
            self.settings.theme = self._theme_name
        self._paint_background()
        if self._preview is None:
            self._dress_chrome()
        self._invalidate()
        self._refresh_unless_direct()
        return self.palette.note

    def _paint_background(self) -> None:
        """Fill the terminal with the theme's own background colour, and dress the chrome to match."""
        colour = self.palette.theme.bg or "#000000"
        self.styles.background = colour
        try:
            self.screen.styles.background = colour
            self.app.screen.styles.background = colour
        except Exception:
            pass

    def _dress_chrome(self) -> None:
        """Put the header, footer, panels and banners in this theme, by giving Textual one made from it."""
        try:
            app = self.app
        except Exception:  # noqa: BLE001 — not mounted: Textual raises NoActiveAppError, not AttributeError
            return
        if not hasattr(app, "register_theme"):
            return
        if self._theme_name == AUTO:
            if self._chrome_was is not None and app.theme == CHROME_THEME:
                app.theme = self._chrome_was
            return
        try:
            if self._chrome_was is None and app.theme != CHROME_THEME:
                self._chrome_was = app.theme
            app.register_theme(chrome_theme(self.palette.theme))
            if app.theme == CHROME_THEME:
                app.refresh_css()
            else:
                app.theme = CHROME_THEME
        except Exception:  # noqa: BLE001 — no app yet, or a theme Textual refuses: the chrome keeps its own
            pass

    def preview_theme_object(self, theme) -> None:
        """Show a ``Theme`` that isn't in the registry yet — the editor's draft."""
        if self._preview is None:
            self._preview = self._theme_name
        self.palette.set(theme)
        self._paint_background()
        self._invalidate()
        self._refresh_unless_direct()

    def preview_theme(self, name: str) -> str:
        if self._preview is None:
            self._preview = self._theme_name
        return self.apply_theme(name, remember=False)

    def commit_theme(self) -> None:
        self._preview = None
        self.settings.theme = self._theme_name
        if self.mode_name == XMAS_MODE and self._xmas_view is not None:
            self.settings.christmas_colours = self._xmas_view
        self._xmas_view = None
        self._dress_chrome()

    def cancel_theme_preview(self) -> None:
        if self._preview is not None:
            self.apply_theme(self._preview, remember=False, own=False)
            self._preview = None
        if self._xmas_view is not None:
            self._xmas_view = None
            self._invalidate()
            self._refresh_unless_direct()

    def cycle_theme(self, step: int = 1) -> str:
        names = self.theme_names
        try:
            i = names.index(self.theme_name)
        except ValueError:
            i = 0
        return self.apply_theme(names[(i + step) % len(names)])

    def reload_themes(self) -> int:
        """Re-read user theme files without restarting."""
        self._themes = all_themes(self._config_dir)
        self.apply_theme(self._theme_name, remember=False)
        return len(self._themes)

    def nudge_sensitivity(self, factor: float) -> float:
        v = self.analyser.nudge_sensitivity(factor)
        self.settings.sensitivity = v
        return v

    def nudge_gate(self, factor: float) -> float:
        v = self.analyser.nudge_gate(factor)
        self.settings.gate = v
        return v

    def set_sensitivity(self, value: float) -> float:
        self.analyser.sensitivity = max(0.15, min(8.0, float(value)))
        self.settings.sensitivity = self.analyser.sensitivity
        return self.analyser.sensitivity

    def set_gate(self, value: float) -> float:
        v = self.analyser.set_gate(value)
        self.settings.gate = v
        return v

    def _cell_aspect(self) -> float:
        """The terminal's cell height over width (the app's termcaps probe), 2.0 if unknown."""
        try:
            caps = getattr(self.app, "termcaps", None)
        except Exception:  # noqa: BLE001 — a bare widget in tests has no app
            caps = None
        aspect = getattr(caps, "cell_aspect", 2.0)
        return float(aspect) if 1.0 <= aspect <= 4.0 else 2.0

    def _energy(self) -> float:
        """The loudness for ``ctx.energy``: without the hits' lift when react is "hits"."""
        own = float(self._spring.x.mean())
        return self._plain.energy(own) if self.settings.react == "hits" else own

    def set_react(self, name: str) -> str:
        """What the picture reacts to, live: the settings panel's react row."""
        if name not in REACT_CHOICES:
            return self.settings.react
        self.settings.react = name
        return name

    def set_motion(self, name: str) -> str:
        """Switch the motion profile, live — the settings panel's motion row."""
        name = str(name)
        if name not in PROFILES:
            return self._motion
        self.settings.motion = name
        if name != self._motion:
            self._motion = name
            for spring in (self._spring, self._stereo_l, self._stereo_r):
                spring.retune(**PROFILES[name])
            self._plain.retune(PROFILES[name])
            self._strips = None
            self._refresh_unless_direct()
        return name

    def set_morph(self, name: str) -> str:
        """Choose how a switch between modes is drawn -- the settings panel's morph row."""
        name = str(name)
        if name in MORPH_CHOICES:
            self.settings.morph = name
        return self.settings.morph

    def set_transparent_background(self, on: bool) -> bool:
        """Leave empty cells to the terminal, or paint the theme into them, live."""
        on = bool(on)
        self.settings.transparent_background = on
        self.palette.set_transparent(on)
        self._invalidate()
        self._refresh_unless_direct()
        return on

    def set_source(self, source: str, device: str = "") -> None:
        """Listen to the system or a microphone, now: the settings page's source rows."""
        self.settings.source = source
        self.settings.source_device = device
        self.analyser.voice = source == "mic"
        self.capture.set_source(source, device)

    def restart_capture(self) -> None:
        self.capture.next_source()

    def reset_capture(self) -> None:
        self.capture.reset_source()

    def _new_springs(self, n: int) -> tuple[Spring, Spring, Spring]:
        """Three springs tuned to the current motion profile."""
        params = PROFILES[self._motion]
        return Spring(n, **params), Spring(n, **params), Spring(n, **params)

    def _resize_bands(self, n: int) -> None:
        """Rebuild the smoothing state for a new band count."""
        self._spring, self._stereo_l, self._stereo_r = self._new_springs(n)
        self._peaks = Peaks(n)
        self._mode_state.clear()
        self._mode_state2.clear()
        self._mode_state4.clear()
        self._drawn.clear()
        self._refresh_mode_window(self._dissolve_from)
        self._invalidate()

    def set_bands(self, n: int, *, eco: bool = False) -> int:
        """Change how many bars are drawn, live. A choice by hand ends eco's hold on the count."""
        if not eco:
            self._eco_bands_were = None
            self.settings._bands_kept = None
        n = int(n)
        self.settings.bands = 0 if n <= 0 else max(8, min(64, n))
        self.analyser.set_bands(self.settings.bands or N_BANDS)
        self._mode_state.clear()
        self._mode_state2.clear()
        self._mode_state4.clear()
        self._drawn.clear()
        self._refresh_mode_window(self._dissolve_from)
        self._invalidate()
        self._refresh_unless_direct()
        return self.settings.bands

    def unlimited_info(self) -> tuple[int, int | None]:
        """``(resolved fps, detected Hz or None)`` for the settings row."""
        return self._unlimited

    def _resolve_fps(self, fps: int) -> int:
        """Turn a requested rate — possibly the unlimited sentinel — into Hz."""
        if int(fps) == FPS_UNLIMITED:
            return self._unlimited[0]
        return max(15, min(FPS_MAX, int(fps)))

    def affordable(self, name: str) -> bool:
        """Whether ``name`` has drawn inside the frame budget at this size."""
        cost = self._mode_ms.get(name)
        return cost is None or cost <= 1000.0 / max(1, self._target_fps)

    @staticmethod
    def _same_family(a: str, b: str) -> bool:
        """Whether two modes belong to the same group in the picker."""
        one, two = mode_registry.get(a), mode_registry.get(b)
        return one is not None and two is not None and one.group == two.group

    def eco_active(self) -> bool:
        """Whether eco is in force: chosen, or (in auto) the machine asked for it."""
        eco = self.settings.eco
        return eco == "on" or (eco == "auto" and self._gov.level >= eco_governor.ECO)

    def _ceiling(self, fps: int) -> int:
        """The most frames a second the eco choice allows, given a rate someone asked for."""
        eco = self.settings.eco
        if eco == "on":
            return min(fps, ECO_FPS)
        if eco == "auto":
            return self._gov.fps(fps)
        return fps

    def eco_label(self) -> str:
        """The eco choice for a settings row, with what auto is doing right now."""
        if self.settings.eco != "auto":
            return self.settings.eco
        return f"auto ({eco_governor.NAMES[self._gov.level]})"

    def eco_status(self) -> str:
        """One plain sentence: what eco is doing and why."""
        eco = self.settings.eco
        if eco == "on":
            return f"always on: {ECO_FPS} fps and fewer bars"
        if eco == "off":
            return "off: always as good as your settings allow"
        return f"{self._gov.status}, drawing at up to {self._target_fps} fps"

    def _apply_eco(self) -> None:
        """Put the frame rate and band count where eco wants them."""
        try:
            self._apply_eco_now()
        except RuntimeError:
            pass

    def _apply_eco_now(self) -> None:
        if self._idle_from is not None:
            self._fps, self._idle_from = self._idle_from, None
            self._still_since = None
        if self.eco_active():
            if self.settings.bands > ECO_BANDS:
                self._eco_bands_were = self.settings._bands_kept = self.settings.bands
                self.set_bands(ECO_BANDS, eco=True)
            self._target_fps = self._ceiling(self._resolve_fps(self.settings.fps))
            self._retime(min(self._fps or ECO_FPS, self._target_fps))
        else:
            if self._eco_bands_were is not None:
                self.set_bands(self._eco_bands_were, eco=True)
                self._eco_bands_were = self.settings._bands_kept = None
            self._gov.reset()
            self._gov_at, self._cpu_mark = time.monotonic(), time.process_time()
            self._target_fps = self._resolve_fps(self.settings.fps)
            self._retime(self._target_fps)

    def _pic_floor(self, name: str | None = None) -> int:
        """The fewest pictures of pixels a second for a mode: its band's floor (MODE_FPS) or SIXEL_FPS."""
        band = MODE_FPS.get(name or self.mode_name)
        return max(SIXEL_FPS, band[0]) if band else SIXEL_FPS

    def _retime(self, fps: int, *, requested: bool = False) -> None:
        """Re-pace the render timer."""
        resolved = self._resolve_fps(fps)
        if requested:
            resolved = self._ceiling(resolved)
            self._target_fps = resolved
            self.settings.fps = int(fps)
            self._idle_from = None
            self._still_since = None
        band = MODE_FPS.get(self.mode_name)
        if band:
            resolved = min(resolved, band[1])
        if self._timer is not None and resolved == self._fps:
            return
        fps = self._fps = resolved
        if self._timer is not None:
            self._timer.stop()
        self._timer = self.set_interval(1.0 / fps, self._tick)

    def _tick(self) -> None:
        now = time.monotonic()
        dt = min(0.2, max(1e-4, now - self._last))
        self._last = now
        self._frame += 1

        frame = self.analyser.frame
        if len(frame.bands) != len(self._spring.x):
            self._resize_bands(len(frame.bands))

        punch = {}
        if self._motion == "glide":    # a hot band fattens its neighbours; motion.py does the rest
            bands_t, bands_l_t, bands_r_t = (
                spread(b) for b in (frame.bands, frame.bands_l, frame.bands_r))
        else:
            bands_t, bands_l_t, bands_r_t = frame.bands, frame.bands_l, frame.bands_r

        hits_on = self.settings.react == "hits"
        if hits_on:
            self._plain.step(bands_t, dt, punch, PROFILES[self._motion])
        bands_t, bands_l_t, bands_r_t, punch = self._reaction.step(
            frame, now, bands_t, bands_l_t, bands_r_t, punch, hits_on,
            getattr(self.analyser, "_band_hz", None), mode=self.mode_name)
        self._spring.step(bands_t, dt, **punch)
        self._peaks.step(self._spring.x, dt)
        self._stereo_l.step(bands_l_t, dt, **punch)
        self._stereo_r.step(bands_r_t, dt, **punch)
        if frame.seq != self._last_seq:
            self._trace.step(frame.wave, dt)
            self._last_seq = frame.seq

        self._dt = min(0.2, dt + self._dt_owed)
        self._dt_owed = 0.0
        self._frame_data = frame

        if self._frame % 30 == 0:
            size = self.size
            self._warm_window(size.width, size.height)

        self._pace_idle(frame, now)
        if self.settings.eco == "auto":
            self._govern(now)

        if self._frame % 45 == 0:
            self._pace()

        if self._under_splash():
            return

        # A slow mode paints every other tick. Not under pixels: the picture schedule (_pic_early,
        # _pic_fps, the pacer) rations those already, and halving on top cut the fine scenes to
        # 15 pictures a second at 30 ticks with the main thread two thirds idle (2026-12-03).
        cost = self._mode_ms.get(self.mode_name, 0.0)
        if cost > SLOW_MODE_MS and not self._sixel_up and self._frame % 2:
            if self._painting_directly():
                return
            self.refresh()
            return

        self._paint()

    def _pace(self) -> None:
        """Step the tick rate down when a frame's build is over its budget, up when it fits the next step's.

        Under pixels the picture rate goes first: down to SIXEL_FPS before a tick is cut, and up
        to SIXEL_FPS_HELD once the ticks are back and the mode is held (no morph, SIXEL_HOLD_S
        since the switch)."""
        if self._idle_from is not None or self._build_ms is None:
            return
        if self._build_ms > self._pace_budget(self._fps):
            floor = self._pic_floor()
            if self._sixel_up and self._pic_fps > floor:
                self._pic_fps = max(floor, self._pic_fps - 6)
            elif self._fps > max(30, floor):
                # Under pixels a tick past the picture rate draws nothing, and a tick gap shorter
                # than the paint makes the timer skip slots: Breakers at 48 ticks and a 22 ms paint
                # gave 18 pictures, and six down per 45 slow ticks took seconds (2026-12-03).
                self._retime(max(30, floor) if self._sixel_up else self._fps - 6)
        elif (self._fps < self._target_fps
              and self._build_ms < self._pace_budget(self._fps + 6) * PACE_CLIMB):
            self._retime(min(self._fps + 6, self._target_fps))
        elif (self._sixel_up and self._pic_fps < SIXEL_FPS_HELD and self._dissolve_from is None
              and time.monotonic() - self._held_from >= SIXEL_HOLD_S
              and self._build_ms < self._pace_budget(self._fps, self._pic_fps + 6) * PACE_CLIMB):
            self._pic_fps = min(SIXEL_FPS_HELD, self._pic_fps + 6)

    def _pace_budget(self, fps: int, pics: int | None = None) -> float:
        """Half the time between two pictures at ``fps`` ticks: what a frame's build may take.

        A picture of pixels goes out at most ``pics`` (now: ``_pic_fps``) times a second whatever
        the tick rate, so its build is judged against that gap, not the tick's. Against the tick's
        it never fit at 144 fps: the pacer cut the rate to about 48, and pixels, which only go out
        on a tick, then went out every other one, 24 a second (2026-11-17)."""
        frame = 1000.0 / max(1, fps)
        if self._sixel_up:
            frame = max(frame, 1000.0 / (pics or self._pic_fps))
        return frame * 0.5

    def _govern(self, now: float) -> None:
        """Every couple of seconds, look at the machine and let the governor decide."""
        span = now - self._gov_at
        if span < eco_governor.EVAL_S:
            return
        cpu = time.process_time()
        own = (cpu - self._cpu_mark) / span
        self._gov_at, self._cpu_mark = now, cpu
        late = (
            self._idle_from is None
            and self._build_ms is not None
            and self._build_ms > self._pace_budget(self._fps)
        )
        seen = eco_governor.Reading(own, self._load.sample(), power_probe.power(), late)
        before = self._gov.level
        if self._gov.update(now, seen):
            self._apply_governor(before)

    def _apply_governor(self, before: int) -> None:
        """Carry out a level change: a new ceiling for the frame rate, and a word to the user."""
        self._target_fps = self._gov.fps(self._resolve_fps(self.settings.fps))
        if self._idle_from is not None:
            self._idle_from = min(self._idle_from, self._target_fps)
        else:
            try:
                self._retime(min(self._fps, self._target_fps))
            except RuntimeError:
                pass
        level = self._gov.level
        if max(level, before) >= eco_governor.ECO:
            try:
                if level > before:
                    text = f"easing off to {self._target_fps} fps: {self._gov.reason}"
                else:
                    text = f"back to {eco_governor.NAMES[level]}: {self._gov.reason}"
                self.app.notify(text, timeout=4)
            except Exception:  # noqa: BLE001 — no app yet, or on the way out
                pass

    def _pace_idle(self, frame, now: float) -> None:
        """Slow down while nothing is playing and nothing is moving."""
        still = bool(getattr(frame, "silent", False)) and self._painted_nothing \
            and self._painting_directly()
        if self._idle_from is not None:
            if not still:
                fps, self._idle_from = self._idle_from, None
                self._still_since = None
                self._retime(min(fps, self._target_fps))
            return
        if not still:
            self._still_since = None
            return
        if self._still_since is None:
            self._still_since = now
        elif now - self._still_since >= IDLE_AFTER_S and self._fps > IDLE_FPS:
            self._idle_from = self._fps
            self._retime(IDLE_FPS)

    def render_line(self, y: int) -> Strip:
        strips = self._strips
        if strips is None:
            strips = self._strips = self._build()
        if 0 <= y < len(strips):
            return strips[y]
        return Strip.blank(self.size.width)

    def _rainbow_style(self) -> str:
        """How an animated theme lays its colours on the mode on screen. ``"loop"``: the fields
        and the wild rides, whose look is the hues flowing through the picture, take the loop on
        their own ramp index, as the rainbow always did. ``"light"``: every other mode keeps its
        brightness (the moon brighter than the stars), each column in its own hue (palette.py)."""
        m = mode_registry.get(self.mode_name)
        base = self.mode_name.removesuffix(" (o)").removesuffix(" (q)")
        flows = base in RAINBOW_RIDES or (
            getattr(m, "group", "") in ("fields", "wild") and base not in RAINBOW_READOUTS)
        return "loop" if flows else "light"

    def _animate_ramp(self, codes, cidx, bidx, w: int):
        """An animated theme's colours onto the picture (``rainbow_paint``)."""
        phase = (time.monotonic() - self._t0) / RAINBOW_SECONDS_PER_CYCLE
        return rainbow_paint(codes, cidx, bidx, phase, self._rainbow_style())

    def _paint_palette(self, name: str | None = None) -> Palette:
        """The palette the picture is painted with: the theme's own, or for an animated theme
        laying its light (``_rainbow_style``) the paint table ``_animate_ramp`` points into, or
        the tree's own colours (``XMAS_THEME``). ``name``: a mode drawn off the screen's own
        picture (a banner's), painted as that mode would be."""
        p = self._palette_for(self.mode_name if name is None else name)
        if name is not None:
            return p
        if p is not getattr(self, "_painted_with", p):
            # The same indices mean other colours now: everything is drawn again.
            self._screen.forget()
        self._painted_with = p
        return p

    def _palette_for(self, name: str) -> Palette:
        p = self.palette
        if self._own_paint(name) == XMAS_THEME:
            if self._xmas_pal is None or self._xmas_pal.transparent != p.transparent:
                self._xmas_pal = xmas_palette(p.transparent)
            p = self._xmas_pal
        elif getattr(p.theme, "animated", False) and self._rainbow_style() == "light":
            key = (p.theme, p.transparent)
            if getattr(self, "_table_key", None) != key:
                self._table_pal = Palette(p.theme, p.transparent, table=True)
                self._table_key = key
            p = self._table_pal
        return p

    def _lyrics_view(self, name: str, frame, dt: float):
        """The app's lyrics snapshot, for the one mode that draws words."""
        if name not in mode_registry.LYRIC_MODES:
            return None
        view = getattr(getattr(self, "app", None), "lyrics_view", None)
        if view is None:
            return None
        try:
            got = view(tick=dt, silent=bool(getattr(frame, "silent", False)))
        except Exception:  # noqa: BLE001 — a mode is never taken down by this
            return None
        # A message ("searching") is plain text, the words that follow may be dots: a new song or
        # state asks again whether pixels can draw this mode.
        seen = (name, getattr(got, "track", None), getattr(got, "state", None))
        if seen != self._lyric_seen:
            self._lyric_seen = seen
            self._sixel_text.discard(name)
        return got

    def _render_mode(self, name: str, frame, w: int, h: int, onsets: int) -> tuple:
        m = mode_registry.get(name)
        if m is None:
            from ..modes import empty

            return empty(w, h)
        states = self._states(self._scale_now)
        state = states.get(name)
        if state is None:
            self._refresh_mode_window(self._dissolve_from)
            states = self._states(self._scale_now)
            state = states.get(name) or self._blank_state()
        dt = getattr(self, "_dt", 1.0 / self._fps)
        staged = self._stage_wanted(name)
        # Native script goes to real text in its own face, not to the terminal (Windows Terminal
        # crams Tamil once the sweep rewrites it): Lyric Line and Lyrics in the terminal style
        # (the grid's letters for what they hold), TTY in the terminal style (its native lines in
        # boxes), Bootleg and the Gonios always (a box).
        apart = (not staged and self._stage_possible(name)
                 and (name in APART_MODES
                      or name in ("Lyric Line", "Lyrics", "TTY") and self._style_of(name) == "terminal"))
        ctx = Ctx(
            w=w,
            h=h,
            bands=self._plain.bands_for(m, self._spring.x, self.settings.react == "hits"),
            peaks=self._peaks.value,
            bands_l=self._stereo_l.x,
            bands_r=self._stereo_r.x,
            wave=self._trace.value if self._trace.value is not None else frame.wave,
            stereo=frame.stereo,
            frame=self._frame,
            t=time.monotonic() - self._t0,
            dt=dt,
            energy=self._energy(),
            silent=frame.silent,
            palette=self.palette, paint=self._own_paint(name),
            state=state,
            bars=self.settings.bands,
            onset_seq=self._reaction.onset_seq(frame, m), drops=self._reaction.drops,
            onsets=getattr(self, "_accent_onsets", 0) if beat_only(m) else onsets,
            onset_strength=self._reaction.onset_strength(frame, m),
            flux=self._reaction.flux(frame),
            hits=getattr(frame, "hits", None) if self.settings.react == "hits" else None,
            cell_aspect=self._cell_aspect(),
            tempo_bpm=frame.tempo_bpm,
            beat_phase=frame.beat_phase,
            drums=frame.drums,
            chroma=frame.chroma,
            bar_phase=frame.bar_phase,
            beat_in_bar=frame.beat_in_bar,
            bar_confidence=frame.bar_confidence,
            key=frame.key,
            key_confidence=frame.key_confidence,
            key_uncertain=frame.key_uncertain,
            lyric=self._lyrics_view(name, frame, dt),
            backdrop=self.settings.lyric_line_backdrop,
            lyric_script=self.settings.lyrics_script,
            lyric_align=self.settings.lyrics_align,
            lyric_pop=self.settings.word_pop,
            lyric_reading=self.settings.lyric_reading,
            lyric_line_font=self.settings.lyric_line_font,
            bare=self.settings.barebones,
            overlay=[] if not staged and self._native_wanted(name) else None,
            overlay_big=False,
            stage={} if staged or apart else None,
            stage_apart=apart,
        )

        self._warmer.claim(name)
        t0 = time.perf_counter()
        try:
            family_in(m, ctx)
            out = wild_slam(m, ctx, hit_post(m, ctx, m.fn(ctx)))
            if m.is_plugin:
                out = validate(out, w, h)
            self.quarantine.record_success(m.name)
        except (Exception, BadModeOutput):
            from ..modes import empty

            detail = traceback.format_exc(limit=6)
            if self.quarantine.record_failure(m.name, detail):
                self._quarantine_mode(m.name, detail)
            out = empty(w, h)

        if name == self.mode_name:
            self._native_items = (self._scale_now, ctx.overlay or [])
            self._stage_sheet = ctx.stage or None
        ms = (time.perf_counter() - t0) * 1000.0
        self._drawn.add((name, h, w))
        prev = self._mode_ms.get(m.name)
        self._mode_ms[m.name] = ms if prev is None else prev * 0.7 + ms * 0.3
        if self._scale_now > 1 and (len(out) != 2 or not sixel.is_dots(out[0]) or ctx.overlay):
            self._sixel_text.add(m.name)
        return out

    def _judge_double(self, ms: float, scale: int = 2) -> None:
        """A pixels paint at ``scale`` took ``ms``: ``SIXEL_SLOW_FRAMES`` slow ones running and the mode steps down, fine to double, double to single. For the rest of the visit if the mode is heavy; if other programs had the machine, back up once they let go (``_detail_back``)."""
        if self._dissolve_from is not None:
            return
        name = self.mode_name
        if name != getattr(self, "_sixel_slow_mode", None):
            self._sixel_slow_mode, self._sixel_slow_n = name, 0
        too_slow = min(SIXEL_DOUBLE_MS, 1000.0 / self._pic_floor(name))
        self._detail_back(name, ms, too_slow)
        if scale < 2:
            return
        self._sixel_slow_n = n = self._sixel_slow_n + 1 if ms > too_slow else 0
        if n == 1:
            self._slow_run = _LoadRun()
        if n < SIXEL_SLOW_FRAMES:
            return
        (self._sixel_coarse if scale > 2 else self._sixel_single).add(name)
        self._sixel_slow_n = 0
        # The coarser detail's copy of the mode is stale (a warm frame, or the last time it was
        # shown there): it starts over rather than jump back to then.
        self._states(scale // 2).pop(name, None)
        self._drawn = {d for d in self._drawn if d[0] != name}
        busy = self._slow_run.others() if self._slow_run is not None else None
        self._slow_run = None
        was = self._sixel_down.get(name)
        open_ = was is not None and was["back"] is None       # still down from this same spell
        if busy is None or busy < SIXEL_BUSY:
            if not open_:
                self._sixel_down.pop(name, None)               # heavy on its own: down for the visit
            return
        now = time.monotonic()
        wait = SIXEL_RETRY_S
        if was is not None and was["back"] is not None and now - was["back"] < 2.0 * was["wait"]:
            wait = min(SIXEL_RETRY_MAX_S, was["wait"] * 2.0)  # fell again soon after coming back
        elif open_:
            wait = was["wait"]
        busy = max(busy, was["busy"]) if open_ else busy
        self._sixel_down[name] = {"at": now, "wait": wait, "busy": busy, "calm": 0, "run": None, "back": None}

    def _detail_back(self, name: str, ms: float, too_slow: float) -> None:
        """A mode stepped down while other programs had the machine goes back up a step: its wait is
        over, the last SIXEL_CALM_FRAMES paints were quick, and the others have let go. That step's
        memory is stale: it starts over."""
        down = self._sixel_down.get(name)
        if down is None or down["back"] is not None:
            return
        if ms >= 0.5 * too_slow:
            down["calm"], down["run"] = 0, None
            return
        if down["run"] is None:
            down["run"] = _LoadRun()
        down["calm"] += 1
        if time.monotonic() - down["at"] < down["wait"] or down["calm"] < SIXEL_CALM_FRAMES:
            return
        others = down["run"].others()
        down["calm"], down["run"] = 0, None                   # the next look is over a fresh run
        if others is None or others > max(SIXEL_QUIET, SIXEL_EASED * down["busy"]):
            return
        if name in self._sixel_single:
            self._sixel_single.discard(name)
            back = SIXEL_FINE if name in FINE_MODES and name not in self._sixel_coarse else 2
        elif name in self._sixel_coarse:
            self._sixel_coarse.discard(name)
            back = SIXEL_FINE
        else:
            self._sixel_down.pop(name, None)
            return
        self._states(back).pop(name, None)
        self._drawn = {d for d in self._drawn if d[0] != name}
        self._sixel_slow_n = 0
        now = time.monotonic()
        if name in self._sixel_single or name in self._sixel_coarse:
            down["at"] = now                                  # one more step to go, after another wait
        else:
            down["back"] = now

    def _swarm_for(self, new: tuple):
        """This morph's swarm (dissolve.Swarm), made from the old mode's last picture on its first
        frame; None when the two pictures are not both dots, and the morph goes the clean way."""
        sw = getattr(self, "_swarm", None)
        if sw is not None and sw.shape == new[0].shape:
            return sw
        old = self._frozen_old
        if old is not None and old[0].shape != new[0].shape:
            old = dissolve._refit(old, new[0].shape)
        if not dissolve.Swarm.usable(old, new):
            self._swarm = None
            return None
        self._swarm = dissolve.Swarm(old)
        return self._swarm

    def _outgoing(self, name: str, frame, w: int, h: int, onsets: int, spent: bool = False) -> tuple:
        """The outgoing mode's picture: live if it fits, frozen if it does not.

        Between the two (2026-11-16): a pair that takes over half the frame is drawn live every
        other frame and its last picture shown in between. A tick longer than the timer's interval
        loses the next slot, so a 26 ms morph frame was a 46 ms gap; the old picture is dissolving
        and does not show its half rate. ``spent``: the morph no longer shows the old picture at
        all, so its last one is handed back and nothing is drawn.

        2026-11-17: the morph's first frame shows the old mode's last picture (``_old_fresh``), so
        the switch's first frame draws one mode, not two; and a mode never drawn at this detail is
        warmed off the frame while its last picture stands in."""
        last = self._old_last
        have = (last is not None and last[0] == name
                and getattr(last[1][0], "shape", None) == (h, w))
        if spent and have:
            return last[1]
        if have and self._old_fresh:
            self._old_fresh = False
            self._old_rested = True
            return last[1]
        frozen = self._frozen_old
        shape = getattr(frozen[0], "shape", None) if frozen is not None else None
        ks = self._draw_scale(name, self._scale_now)
        ow, oh = (w, h) if ks == self._scale_now else (self.size.width * ks, self.size.height * ks)
        if shape is not None and shape != (h, w) and (name, oh, ow) not in self._drawn:
            # Never drawn at this detail (a dots mode going into a text one: the morph runs at the
            # plain size). Its first frame there is a cold one (2026-11-17); the warmer pays for
            # it while the last picture, resampled to this size, stands in.
            if not self._warmer.busy(name):
                state = self._states(ks).get(name)
                if state is not None:
                    self._warmer.request(name, state, ow, oh, self.palette, self._warmed_plain)
            return dissolve._refit(frozen, (h, w))
        budget = 1000.0 / max(1, self._fps)
        pair = self._mode_ms.get(name, 0.0) + self._mode_ms.get(self.mode_name, 0.0)
        family = self._same_family(name, self.mode_name)
        if not (family and pair <= budget * 2) and pair > budget and frozen is not None \
                and frozen[0].shape == (h, w):
            return frozen
        if pair > budget * OUTGOING_FULL_RATE and have and not self._old_rested:
            self._old_rested = True
            return last[1]
        self._old_rested = False
        out = self._render_own(name, frame, w, h, onsets)
        self._old_last = (name, out)
        return out

    def _draw_scale(self, name: str, scale: int) -> int:
        """The detail ``name`` is drawn at in a frame at ``scale``: under pixels its own when that
        is finer, so a morph never runs a second copy of a mode. Each detail keeps its own state;
        a morph at double ran a scene's double copy and the picture jumped to the fine copy, a
        different lake, when the morph ended (2026-11-26)."""
        if not getattr(self, "_morph_pixels", False):
            return scale
        own = self._pixel_scale(name)
        return own if own > scale else scale

    def _render_own(self, name: str, frame, w: int, h: int, onsets: int) -> tuple:
        """``name`` drawn at its own detail (``_draw_scale``), brought down to this frame's."""
        scale = self._scale_now
        ks = self._draw_scale(name, scale)
        if ks == scale:
            return self._render_mode(name, frame, w, h, onsets)
        self._scale_now = ks
        try:
            out = self._render_mode(name, frame, self.size.width * ks, self.size.height * ks, onsets)
        finally:
            self._scale_now = scale
        if len(out) != 2 or not sixel.is_dots(out[0]):
            return self._render_mode(name, frame, w, h, onsets)
        codes, cidx = out
        while ks > scale:
            codes, cidx = sixel.halve(codes, cidx)
            ks //= 2
        return codes, cidx

    def _double_lines(self) -> bool:
        """The terminal draws double-size rows (asked once)."""
        got = getattr(self, "_double_cache", None)
        if got is None:
            got = self._double_cache = termcaps.double_lines()
        return got

    def _native_wanted(self, name: str) -> bool:
        """Lines the grid cannot draw well go to the terminal as text (``Ctx.overlay``): in lyrics
        script native the scripts a cell cannot hold, in any script a line no font has the letters
        for (Lyric Line). Only for the mode on screen, not while it morphs, and only while we write
        the screen ourselves (Textual's path cannot place them; there the modes draw in cells)."""
        if name != self.mode_name or self._dissolve_from is not None or name not in mode_registry.LYRIC_MODES:
            return False
        try:
            return self._painting_directly()
        except Exception:  # noqa: BLE001 — a bare widget with no app
            return False

    def _stage_wanted(self, name: str) -> bool:
        """Lyrics, Lyric Line and TTY as real text in pixels (render/stage.py): a style other than
        terminal, sixel on, a system that can draw text, the mode on screen and not mid-morph."""
        return name in STAGE_MODES and self._style_of(name) != "terminal" and self._stage_possible(name)

    def _stage_possible(self, name: str) -> bool:
        """Whether real text can be drawn for ``name`` now, whatever the style."""
        if (name not in STAGE_MODES | APART_MODES or name != self.mode_name
                or self._dissolve_from is not None or not textraster.available()):
            return False
        try:
            return self._painting_directly() and self._sixel_wanted() and not self._kitty_wanted()
        except Exception:  # noqa: BLE001 — a bare widget with no app
            return False

    def fonts_blocked(self) -> str:
        """Why no font style but terminal can show here, in a few words; "" when they can. Real
        text goes out as a sixel picture (``_stage_possible``), so with pixels on text, or in a
        terminal that does not draw sixel, a picked font changed nothing and nothing said so: a
        fresh install starts on text (2026-12-25)."""
        if not textraster.available():
            return "fonts are drawn on Windows only"
        how = self.settings.pixels
        if how == "text":
            return "pixels is on text: fonts need pixels on sixel"
        if how == "kitty":
            return "pixels is on kitty: fonts need pixels on sixel"
        try:
            caps = getattr(self.app, "termcaps", None)
        except Exception:  # noqa: BLE001 — a bare widget with no app
            caps = None
        if not termcaps.takes_pixels(caps, "sixel"):
            return "this terminal does not draw sixel: Windows Terminal 1.22 and later does"
        if self.palette.transparent:
            # Textual paints a see-through picture (``_painting_directly``), and it only has cells.
            return "background is see-through: fonts need it on theme colour"
        return ""

    def _style_of(self, name: str) -> str:
        """The font style ``name`` draws (fontstyles): TTY has its own, the rest share one."""
        chosen = self.settings.tty_style if name == "TTY" else self.settings.lyric_style
        return fontstyles.effective(chosen, name)

    def _stage_takes(self, scale: int) -> bool:
        """Whether this frame's sheet goes out as real text. TTY keeps its terminal in the grid and
        only hands over the sung lines: with a note up, or before the first line, the grid has it all."""
        sheet = self._stage_sheet
        if sheet is None or not self._stage_possible(self.mode_name):
            return False
        if sheet.get("box") or sheet.get("items"):
            return scale == 1                  # the boxes are in the grid's cells
        if sheet["kind"] != "tty":
            return True
        return scale == 1 and not sheet["message"] and sheet["index"] >= 0

    def _stage_grid(self) -> bool:
        """Whether the grid is written as text round the words: TTY's band, Bootleg's box."""
        sheet = self._stage_sheet
        return sheet["kind"] in ("tty", "items") or bool(sheet.get("box"))

    def _stage_words(self) -> dict:
        """The sheet as it is drawn: the reading under a line only with "second line" on."""
        sheet = self._stage_sheet
        if not self.settings.lyric_reading and sheet.get("roman"):
            sheet = {**sheet, "roman": ()}
        return sheet

    def _stage_turn(self, words: dict) -> tuple[dict, Palette]:
        """The sheet and the palette to draw it from. An animated theme turns the words' ramp, as
        on the tablet (spektr_android._stage_levels); the painter's table has other indices."""
        if not getattr(self.palette.theme, "animated", False):
            return words, self._paint_palette()
        n = len(self.palette.hexes)
        turn = (time.monotonic() - self._t0) / RAINBOW_SECONDS_PER_CYCLE
        shift = int(turn * 48) * n // 48 % n                 # 48 steps a turn: fewer repaints
        return {**words, "levels": tuple((v + shift) % n for v in words["levels"])}, self.palette

    def _stage_width(self, region) -> int:
        """The columns the words are laid out in: all of ``region``, or what an open side panel
        on the right leaves, so no word runs under it."""
        panel = getattr(self.app, "_overlay", None)
        if panel is None:
            return region.width
        try:
            inner = panel.query("#panel")
            box = inner.first().region if inner else panel.region
        except Exception:  # noqa: BLE001 — a panel half gone
            return region.width
        free = box.x - region.x
        # Flush with the right edge, or a card floating a few columns off it (the font list).
        beside = box.width and box.x + box.width >= region.x + region.width - 6
        return free if beside and free >= region.width // 3 else region.width

    def _paint_stage(self, region, skip=None, force: tuple | None = None, riding: bool = False,
                     grid: tuple | None = None) -> None:
        """The words as a sixel picture: only the rows of cells that changed, and ``force``
        (first, past the last), which Textual has just painted over. ``riding``: inside Textual's
        own write. ``grid`` (codes, colours, backgrounds, clear): the grid written as text round the
        words: TTY's terminal round its band (``sheet["band"]``, whole rows), Bootleg's frame round
        its box (``sheet["box"]``: row, col, rows, cols in the grid's cells)."""
        cw, ch = self.app.termcaps.cell_px
        at_bottom = region.y + region.height >= self.app.size.height
        fit = at_bottom and termenv.detect().local_wt
        rows = region.height - (1 if grid is None and at_bottom and not fit else 0)
        if rows <= 0:
            return
        words, pal = self._stage_turn(self._stage_words())
        bg = sixel._rgb(getattr(getattr(pal, "theme", None), "bg", None) or "#000000")
        now = time.monotonic()
        dt = min(0.1, max(0.0, now - getattr(self, "_stage_at", now)))
        self._stage_at = now
        box = words.get("box")
        top = region.y - self.content_region.y
        items = [dict(it, row=int(it["row"]) - top) for it in (words.get("items") or ())]
        if items:
            words = {**words, "items": items}
        if box:
            b_row, b_col, b_rows, b_cols = (int(v) for v in box)
            b_row -= top
            b_rows, b_cols = max(1, min(b_rows, rows - b_row)), max(1, min(b_cols, region.width - b_col))
            w_px, h_px = b_cols * cw, b_rows * ch
        else:
            w_px, h_px = self._stage_width(region) * cw, rows * ch
        can = self._stage.draw(words, w_px, h_px, (cw, ch),
                               [sixel._rgb(hx) for hx in pal.hexes], bg, now, dt,
                               self.settings.lyric_sweep, self.settings.word_pop,
                               self.settings.lyric_size, self._style_of(self.mode_name))
        if box:
            whole = np.zeros((rows * ch, region.width * cw), dtype=can.img.dtype)
            whole[b_row * ch:b_row * ch + can.h, b_col * cw:b_col * cw + can.w] = can.img
            can.img = whole
        elif can.w < region.width * cw:
            can.img = np.pad(can.img, ((0, 0), (0, region.width * cw - can.w)))
        table = can.table()
        lut = np.array([(r << 16) | (g << 8) | b for r, g, b in table], dtype=np.int32)
        # Rows of cells with ink only: the rest is the background, and 1900 x 980 lookups cost 5 ms.
        inked = can.img.reshape(rows, -1).any(axis=1)
        packed = np.full(can.img.shape, lut[0], dtype=np.int32)
        for r in np.flatnonzero(inked).tolist():
            packed[r * ch:(r + 1) * ch] = lut[can.img[r * ch:(r + 1) * ch]]
        # Cells that are the grid's, not the picture's.
        outside = np.zeros((rows, region.width), dtype=bool)
        around = b""
        if grid is not None:
            outside[:] = True
            if box:
                outside[max(0, b_row):b_row + b_rows, max(0, b_col):b_col + b_cols] = False
            elif items:
                for it in items:
                    r0, c0 = max(0, it["row"]), max(0, int(it["col"]))
                    outside[r0:max(r0, it["row"] + int(it["rows"])), c0:c0 + int(it["cols"])] = False
            else:
                first, past = (int(round(share * self.size.height)) - top for share in self._stage_sheet["band"])
                outside[max(0, first):max(0, past)] = False
            around = b"".join(_cells_where(a, outside).tobytes() for a in grid if a is not None)
        where = (region.x, region.y, region.width, region.height, None if skip is None else skip.tobytes(),
                 outside.tobytes())
        sent = self._stage_sent
        fresh = sent is None or sent[0] != where or not self._sixel_up
        if fresh:
            changed = np.ones(rows, dtype=bool)
        else:
            changed = (packed != sent[1]).reshape(rows, ch, -1).any(axis=(1, 2))
            if force is not None:
                changed[max(0, force[0]):force[1]] = True
        changed &= ~outside.all(axis=1)
        again = grid is not None and (fresh or force is not None or sent[2] != around)
        self._stage_sent = (where, packed, around)
        if not changed.any() and not again:
            return
        wipe = self._sixel_wipe(region)
        # A banner (or any overlay) went away: its letters are still text in those cells, and
        # Windows Terminal draws text over a picture, so blank them first (2026-12-09: a
        # notice's bar and letters stayed on the lyrics after it closed).
        wipe = wipe or (sent is not None and sent[0][4] != where[4])
        parts = [f"\x1b[0;48;2;{bg[0]};{bg[1]};{bg[2]}m"]
        busy = np.zeros((rows, region.width), dtype=bool) if skip is None else skip[:rows]
        busy = busy | outside
        r = 0
        while r < rows:
            if not changed[r]:
                r += 1
                continue
            end = r + 1
            while end < rows and changed[end] and (busy[end] == busy[r]).all():
                end += 1
            free = ~busy[r]
            edges = np.flatnonzero(np.diff(np.concatenate(([0], free.astype(np.int8), [0]))))
            for c0, c1 in zip(edges[0::2].tolist(), edges[1::2].tolist()):
                last = fit and end == region.height
                # Sixel draws six pixel rows at a time, and with P2=0 the rows past the band are
                # painted background: a 20 px band went out as 24 and wiped the top 4 px of the row
                # under it, so a band sent every frame (the smooth sweep, the break's dots) made the
                # words below flicker (2026-12-09). Send the next rows' own pixels instead.
                pad = 0 if last else (-(end - r) * ch) % 6
                if pad and (end >= rows or busy[end, c0:c1].any()):
                    pad = 0                   # nothing of ours under it to send: as before
                part = can.img[r * ch:end * ch + pad, c0 * cw:c1 * cw]
                if last:                      # whole bands only on the terminal's last row
                    part = part[:part.shape[0] // 6 * 6]
                if not part.size:
                    continue
                picture = sixel.indexed(part, table)
                if last:
                    picture = sixel.on_last_row(picture)
                for k in range(r, end if wipe else r):
                    parts.append(direct.MOVE.format(region.y + k + 1, region.x + c0 + 1) + f"\x1b[{c1 - c0}X")
                parts.append(direct.MOVE.format(region.y + r + 1, region.x + c0 + 1) + picture)
            r = end
        if rows < region.height:
            parts.append(direct.MOVE.format(region.y + region.height, region.x + 1) + f"\x1b[{region.width}X")
        self._screen.forget()
        if again:
            codes, cidx, bidx, clear = grid
            under = np.zeros(np.shape(codes)[:2], dtype=bool)
            n, m = min(under.shape[0], rows), min(under.shape[1], region.width)
            under[:n, :m] = ~outside[:n, :m]
            if skip is not None:
                under |= skip
            parts.append(self._screen.take_undo()
                         + self._screen.frame(codes, cidx, bidx, self._paint_palette(), clear, under))
        payload = "".join(parts)
        app = self.app
        if riding:
            app._driver.write(payload)
            return
        if getattr(app, "_sync_available", False):
            payload = "\x1b[?2026h" + payload + "\x1b[?2026l"
        app._driver.write(payload)
        app._driver.flush()
        self._sixel_up = True
        self._pic_sent(getattr(self, "_pic_tick", now))
        self._painted_nothing = False

    def _native_now(self) -> list:
        """This frame's lines for ``Screen.text_over``: none at double detail (the cells are not
        the screen's) or when the setting is off."""
        scale, items = getattr(self, "_native_items", (1, []))
        if scale != 1 or self.mode_name not in mode_registry.LYRIC_MODES:
            return []
        return items

    def _picture(self, scale: int = 1, pixels: bool = False) -> tuple:
        """This frame's arrays: the mode, the morph, and the animated ramp. ``pixels``: drawn for
        sixel, where each mode is drawn at its own detail (``_draw_scale``)."""
        self._scale_now = scale
        self._morph_pixels = pixels
        w, h = self.size.width * scale, self.size.height * scale
        frame = getattr(self, "_frame_data", None)
        if frame is None:
            from ..analysis import Frame

            frame = Frame()

        seq = self._reaction.onset_seq(frame)
        onsets = max(0, seq - self._last_onset_seq)
        self._last_onset_seq = seq
        acc = frame.accent_seq
        self._accent_onsets = max(0, acc - getattr(self, "_last_accent_only", acc))
        self._last_accent_only = acc

        out = self._render_own(self.mode_name, frame, w, h, onsets)
        if self._dissolve_from is not None:
            family = self._same_family(self._dissolve_from, self.mode_name)
            progress = (time.monotonic() - self._dissolve_started) / self._morph_span()
            if progress >= 1.0:
                self._dissolve_from = None
                self._frozen_old = None
                self._old_last = None
                self._refresh_mode_window()
                if self._own_paint(self.mode_name):
                    # Drawn above for the morph, in the theme's colours: again in its own.
                    out = self._render_own(self.mode_name, frame, w, h, 0)
            else:
                if onsets:
                    self._dissolve_push = min(
                        dissolve.PUSH_MAX,
                        self._dissolve_push + dissolve.PUSH * min(onsets, 2),
                    )
                style = self._morph_style(frame, family)
                eased = dissolve.ease(progress)
                swarm = self._swarm_for(out) if self.settings.morph == "swarm" else None
                # A clean morph has let go of the old picture by FADE_BY: stop drawing it.
                spent = not style.travel and eased >= dissolve.FADE_BY
                if swarm is not None:
                    out = swarm.frame(out, eased)
                else:
                    out = dissolve.blend(
                        self._outgoing(self._dissolve_from, frame, w, h, onsets, spent),
                        out, eased,
                        gather=0.0 if family else dissolve.GATHER,
                        push=self._dissolve_push,
                        style=style,
                    )
        # A wide character cut from its partner cell (the morph moves cells one by one; a plugin
        # may too) would push its row out of line on the terminal and leave letters behind.
        mended = LT.mend_wide(out[0])
        if mended is not out[0]:
            out = (mended, *out[1:])
        self._last_frame = out
        self._last_frame_mode = self.mode_name
        self._last_paint = self._own_paint(self.mode_name)

        if len(out) == 3:
            codes, cidx, bidx = out
        else:
            codes, cidx = out
            bidx = None

        clear = bidx == 0 if bidx is not None and self.palette.transparent else None
        if getattr(self.palette.theme, "animated", False) and not self._own_paint(self.mode_name):
            cidx, bidx = self._animate_ramp(codes, cidx, bidx, w)
        return codes, cidx, bidx, clear

    def _build(self) -> list[Strip]:
        """The frame as strips, for Textual to compose and encode."""
        w, h = self.size.width, self.size.height
        if w < 2 or h < 1:
            return []
        t0 = time.perf_counter()
        codes, cidx, bidx, clear = self._picture()
        strips = make_strips(codes, cidx, self._paint_palette(), bidx, clear)
        self._note_build(t0)
        return strips

    def _note_build(self, started: float) -> None:
        """Fold this frame's build into the running average the pacer reads. Not a morph's: two
        modes for under a second, and folded in they cut the rate for the mode after it."""
        if self._dissolve_from is not None:
            return
        ms = (time.perf_counter() - started) * 1000.0
        self._build_ms = (
            ms if self._build_ms is None else self._build_ms * 0.85 + ms * 0.15
        )

    def _direct_region(self):
        """The part of this widget the chrome is not sitting on."""
        region = self.content_region
        top = bottom = 0
        panel = getattr(self.app, "_overlay", None)
        for other in self.screen.children:
            # A side panel is not chrome along an edge: the picture goes round it (``_skip``).
            if other is self or other is panel or not other.display:
                continue
            r = other.region
            if not r.height or not r.overlaps(region):
                continue
            if r.y <= region.y:
                top = max(top, r.y + r.height - region.y)
            elif r.y + r.height >= region.y + region.height:
                bottom = max(bottom, region.y + region.height - r.y)
        height = max(0, region.height - top - bottom)
        return region.__class__(region.x, region.y + top, region.width, height)

    def banner_feed(self) -> tuple:
        """What a banner needs to play the mode: (group, bands, wave, energy, pulse, palette)."""
        m = mode_registry.get(self.mode_name)
        frame = getattr(getattr(self, "analyser", None), "frame", None)
        tempo = float(getattr(frame, "tempo_bpm", 0.0) or 0.0)
        phase = float(getattr(frame, "beat_phase", 0.0) or 0.0)
        pulse = (1.0 - phase) ** 2 if tempo > 0.0 else 0.0
        wave = self._trace.value if self._trace.value is not None else getattr(frame, "wave", None)
        bands = self._spring.x
        return (m.group if m else "off", bands, wave, float(np.mean(bands)), pulse, self.palette)

    def postcard(self, w: int, h: int, paper: str) -> list | None:
        """The picture on screen shrunk into a ``w`` x ``h`` card (ui/postcard.py): rows of Text, or
        None for a lyric mode (its words read better drawn small: ``mini_frame``) or before a picture."""
        name = self.mode_name
        out = getattr(self, "_last_frame", None)
        if (w < 4 or h < 1 or out is None or name in mode_registry.LYRIC_MODES or self.settings.barebones
                or getattr(self, "_last_frame_mode", None) != name
                or self._last_paint != self._own_paint(name)):
            return None
        codes, cidx = out[0], out[1]
        bidx = out[2] if len(out) == 3 else None
        key = (id(out), w, h, paper, self.palette.name)
        cached = getattr(self, "_post_cache", (None, None, 0.0))
        now = time.monotonic()
        # A card costs ~15 ms to build at sixel 2x: at most POSTCARD_FPS new ones a second.
        if cached[0] == key or (cached[0] is not None and cached[0][1:] == key[1:]
                                and now - cached[2] < 1.0 / POSTCARD_FPS):
            return cached[1]
        if getattr(self, "_post_mode", None) != (name, w, h):
            self._post_mode, self._post_seen, self._post_box = (name, w, h), None, None
        self._post_seen = postcard_view.remember(postcard_view.light(codes, bidx), self._post_seen)
        self._post_box = postcard_view.frame(*codes.shape, w, h, self._post_seen, self._post_box)
        bright, colour = postcard_view.thumbnail(codes, cidx, bidx, w, h, self._post_box)
        rows = postcard_view.to_text(bright, colour, self._palette_for(name).hexes, paper)
        self._post_cache = (key, rows, now)
        return rows

    def mini_frame(self, w: int, h: int) -> list | None:
        """The current mode drawn small in the current theme, for a banner: strips, or None."""
        name = self.mode_name
        m = mode_registry.get(name)
        if m is None or m.group == "off" or w < 4 or h < 1 or name in self._mini_skip or self.settings.barebones:
            return None
        key = (self._frame, w, h, name, self.palette.name)
        if self._mini_cache[0] == key:
            return self._mini_cache[1]
        frame = getattr(self, "_frame_data", None)
        if frame is None:
            from ..analysis import Frame

            frame = Frame()
        if self._mini_states.get("name") != name:
            self._mini_states = {"name": name, "state": self._blank_state()}
        lyric = None
        if name in mode_registry.LYRIC_MODES:
            view = getattr(getattr(self, "app", None), "lyrics_view", None)
            try:
                lyric = view(tick=0.0, silent=bool(frame.silent)) if view else None
            except Exception:  # noqa: BLE001 — a banner never takes anything down
                lyric = None
        seq = self._reaction.onset_seq(frame, m)
        onsets = 1 if seq != self._mini_onset else 0
        self._mini_onset = seq
        ctx = Ctx(
            w=w, h=h, bands=self._plain.bands_for(m, self._spring.x, self.settings.react == "hits"),
            peaks=self._peaks.value,
            bands_l=self._stereo_l.x, bands_r=self._stereo_r.x,
            wave=self._trace.value if self._trace.value is not None else frame.wave,
            stereo=frame.stereo, frame=self._frame, t=time.monotonic() - self._t0,
            dt=getattr(self, "_dt", 1.0 / self._fps), energy=self._energy(),
            silent=frame.silent, palette=self.palette, paint=self._own_paint(name), state=self._mini_states["state"],
            bars=self.settings.bands, onset_seq=self._reaction.onset_seq(frame, m), onsets=onsets,
            drops=self._reaction.drops,
            onset_strength=self._reaction.onset_strength(frame, m), flux=self._reaction.flux(frame), tempo_bpm=frame.tempo_bpm,
            hits=getattr(frame, "hits", None) if self.settings.react == "hits" else None,
            cell_aspect=self._cell_aspect(),
            beat_phase=frame.beat_phase, drums=frame.drums,
            chroma=frame.chroma, bar_phase=frame.bar_phase, beat_in_bar=frame.beat_in_bar,
            bar_confidence=frame.bar_confidence, key=frame.key,
            key_confidence=frame.key_confidence, key_uncertain=frame.key_uncertain,
            lyric=lyric, backdrop=self.settings.lyric_line_backdrop,
            lyric_script=self.settings.lyrics_script,
            lyric_align=self.settings.lyrics_align,
            lyric_pop=self.settings.word_pop,
            lyric_reading=self.settings.lyric_reading,
            lyric_line_font=self.settings.lyric_line_font,
        )
        t0 = time.perf_counter()
        try:
            family_in(m, ctx)
            out = hit_post(m, ctx, m.fn(ctx))
            if m.is_plugin:
                out = validate(out, w, h)
            codes, cidx = out[0], out[1]
            bidx = out[2] if len(out) == 3 else None
            if getattr(self.palette.theme, "animated", False) and not self._own_paint(name):
                cidx, bidx = self._animate_ramp(codes, cidx, bidx, w)
            strips = None if np.isin(codes, _BLANKS).all() else make_strips(codes, cidx, self._paint_palette(name), bidx, None)
        except (Exception, BadModeOutput):  # noqa: BLE001 — a mode too small to draw gets the strip
            self._mini_skip.add(name)
            return None
        ms = (time.perf_counter() - t0) * 1000.0
        seen = self._mini_seen[name] = self._mini_seen.get(name, 0) + 1
        if seen > MINI_WARMUP:
            avg = self._mini_ms.get(name, ms) * 0.8 + ms * 0.2
            self._mini_ms[name] = avg
            if avg > MINI_BUDGET_MS:
                self._mini_skip.add(name)
        self._mini_cache = (key, strips)
        return strips

    def _under_splash(self) -> bool:
        """The splash covers the whole screen; False when there is no app (a bare widget in tests)."""
        try:
            return bool(getattr(self.app, "splash_covers", False))
        except Exception:  # noqa: BLE001 — no active app
            return False

    def _painting_directly(self) -> bool:
        """Whether the picture can go straight to the terminal this frame."""
        app = self.app
        driver = getattr(app, "_driver", None)
        return (
            self._screen is not None
            and driver is not None
            and not getattr(driver, "is_inline", False)
            and not getattr(app, "_notifications", None)
            and not getattr(app, "splash_up", False)
            and not self.palette.transparent
        )

    def _paint(self) -> None:
        """Draw the frame, directly or through Textual."""
        direct = self._painting_directly()
        if direct:
            region = self._direct_region()
            self._screen.place(region.width, region.height, region.x, region.y)
            self._screen.double_ok = self._double_lines() and region.x == 0 and region.width >= self.app.size.width
        if direct != self._direct:
            if not direct:
                undo = self._screen.single_all()     # Textual paints next: no row may stay double
                if undo and getattr(self.app, "_driver", None) is not None:
                    self.app._driver.write(undo)
                self._drop_kitty()
            self._direct = direct
            self._invalidate()
            self.refresh()
        if not direct:
            if self._terminal_busy(TEXT_BACKLOG):
                self._dt_owed = getattr(self, "_dt", 0.0)
                return
            self._painted_nothing = False
            self._invalidate()
            self.refresh()
            return
        pixels = self._sixel_wanted()
        self._pic_tick = time.monotonic()
        if pixels and self._sixel_up and (self._pic_early(self._pic_tick)
                                          or self._terminal_busy(SIXEL_BACKLOG)
                                          or (self._kitty is not None and self._kitty.behind(self._pic_tick))):
            self._dt_owed = getattr(self, "_dt", 0.0)
            return
        if self._terminal_busy(TEXT_BACKLOG):
            self._dt_owed = getattr(self, "_dt", 0.0)
            return
        started = time.perf_counter()
        scale = self._sixel_scale() if pixels else 1
        codes, cidx, bidx, clear = self._rows(region, scale, self._picture(scale, pixels))
        skip = self._skip(region)
        if pixels and (getattr(self._screen, "_tall", None) or getattr(self._screen, "_undo", "")):
            # A picture goes out next, not text: rows a big lyric line made double must go back
            # to single first, or the panel's text on them comes out double (switching lyrics
            # from terminal to smooth with the settings open did it).
            undo = self._screen.single_all()
            if undo:
                self.app._driver.write(undo)
                self._screen.forget()
        if pixels and scale > 1 and ((self._stage_sheet or {}).get("box") or (self._stage_sheet or {}).get("items")):
            # A dot mode (the Gonios) asked for a box of real text: its cells are the plain
            # size's, so the frame is drawn plain, as a native line handed to the terminal was.
            scale = 1
            codes, cidx, bidx, clear = self._rows(region, 1, self._picture(1))
        if pixels and self._stage_takes(scale):
            grid = (codes, cidx, bidx, clear) if self._stage_grid() else None
            self._paint_stage(region, skip, grid=grid)
            self._shown = (region, codes, cidx, bidx, clear, 1, True, self._palette_for(self.mode_name))
            self._note_build(started)
            return
        self._stage_sent = None
        # Lines handed over as text (Ctx.overlay) cannot be written on an image: that frame goes as
        # cells, drawn at the plain size, or the words are not shown at all.
        native = pixels and bool(getattr(self, "_native_items", (1, []))[1])             and self.mode_name in mode_registry.LYRIC_MODES
        if bidx is None and pixels and not native:
            if self._paint_sixel(region, codes, cidx, scale, skip):
                self._shown = (region, codes, cidx, None, None, scale, True, self._palette_for(self.mode_name))
                self._note_build(started)
                self._judge_double((time.perf_counter() - started) * 1000.0, scale)
                return
        if scale > 1:
            if bidx is None and not native and sixel.is_dots(codes):
                codes, cidx = sixel.to_plain(codes, cidx, scale)
                clear = None
            else:
                codes, cidx, bidx, clear = self._rows(region, 1, self._picture(1))
        if self._sixel_up:
            self._screen.forget()
            self._sixel_up = False
            self._drop_kitty()
        moved = self._screen.over_begin(self._native_now(), skip)
        frame = self._screen.take_undo() + self._screen.frame(codes, cidx, bidx, self._paint_palette(), clear, skip)
        if frame or moved:
            frame += self._screen.text_over(self.palette, skip)
        self._shown = (region, codes, cidx, bidx, clear, 1, False, self._palette_for(self.mode_name))
        self._note_build(started)
        self._painted_nothing = not frame
        if not frame:
            return
        app = self.app
        payload = frame
        if getattr(app, "_sync_available", False):
            payload = "\x1b[?2026h" + frame + "\x1b[?2026l"
        app._driver.write(payload)
        app._driver.flush()

    def _sixel_wanted(self) -> bool:
        """Pixels asked for, sixel or kitty, and the terminal can take them that way."""
        how = self.settings.pixels
        return how != "text" and termcaps.takes_pixels(getattr(self.app, "termcaps", None), how)

    def _kitty_wanted(self) -> bool:
        return self.settings.pixels == "kitty" and self._sixel_wanted()

    def _drop_kitty(self) -> None:
        """Take kitty's picture off the screen: it lies under the cells, so text would show it."""
        if self._kitty is None:
            return
        gone = self._kitty.drop()
        driver = getattr(self.app, "_driver", None)
        if gone and driver is not None:
            driver.write(gone)
            driver.flush()

    def _paint_kitty(self, region, codes, cidx, scale: int = 1, skip=None, rows=None) -> bool:
        """The frame by kitty's graphics protocol (render/kitty.py), or False to use text. The picture
        lies under the cells, so they are blanked once and stay blank; with ``rows`` (Textual has just
        painted there) only the blanks go out, inside Textual's own write."""
        if not sixel.is_dots(codes) or region.width <= 0 or region.height <= 0:
            return False
        caps = self.app.termcaps
        if self._kitty is None:
            self._kitty = kitty.Pictures(caps.kitty == "memory")
        pics, riding = self._kitty, rows is not None
        h, w = region.height, region.width
        where = (region.x, region.y, w, h, None if skip is None else skip.tobytes())
        whole = pics.dirty or pics.where != where
        parts = []
        if whole or riding:
            parts.append("\x1b[0m")
            free = np.ones((h, w), dtype=bool) if skip is None else ~skip
            for r in range(*((0, h) if whole else rows)):
                edges = np.flatnonzero(np.diff(np.concatenate(([0], free[r].astype(np.int8), [0]))))
                for c0, c1 in zip(edges[0::2].tolist(), edges[1::2].tolist()):
                    parts.append(direct.MOVE.format(region.y + r + 1, region.x + c0 + 1) + f"\x1b[{c1 - c0}X")
        if not riding or pics.where != where:
            pal = self._paint_palette()
            table = kitty.colours(pal.hexes, getattr(getattr(pal, "theme", None), "bg", None) or "#000000")
            img = kitty.raster(codes, cidx, caps.cell_px, table, scale, skip)
            parts.append(direct.MOVE.format(region.y + 1, region.x + 1) + pics.show(img, w, h, time.monotonic()))
        pics.where, pics.dirty = where, False
        self._screen.forget()
        app = self.app
        payload = "".join(parts)
        if riding:
            app._driver.write(payload)
            return True
        if getattr(app, "_sync_available", False):
            payload = "\x1b[?2026h" + payload + "\x1b[?2026l"
        app._driver.write(payload)
        app._driver.flush()
        self._sixel_up = True
        self._pic_sent(getattr(self, "_pic_tick", time.monotonic()))
        self._painted_nothing = False
        return True

    def _terminal_busy(self, limit: int = SIXEL_BACKLOG) -> bool:
        """Whether writes are still queued for the terminal (Textual's writer thread) past ``limit``: with sixel frames of 20-60 KB, Windows Terminal fell 13 writes behind at 24 a second (2026-11-07)."""
        writer = getattr(getattr(self.app, "_driver", None), "_writer_thread", None)
        queue = getattr(writer, "_queue", None)
        try:
            return queue is not None and queue.qsize() > limit
        except Exception:  # noqa: BLE001
            return False

    def _pixel_scale(self, name: str | None) -> int:
        """The detail pixels draw ``name`` at: fine for a scene whose cell holds that many pixels, double, or plain for text and the too slow."""
        if self._plain_only(name):
            return 1
        if name in FINE_MODES and name not in self._sixel_coarse:
            cell = getattr(getattr(self.app, "termcaps", None), "cell_px", None)
            if cell and cell[0] >= 2 * SIXEL_FINE and cell[1] >= 4 * SIXEL_FINE:
                return SIXEL_FINE
        return 2

    def _sixel_scale(self) -> int:
        """The picture's detail for pixels: the mode's own, and during a morph the coarser of the two, never finer than double. The morph's tables at fine detail cost 30 MB and 90 ms of a warmer holding the GIL (a 74 ms frame live, 2026-11-26), for a second of morph."""
        k = self._pixel_scale(self.mode_name)
        if self._dissolve_from is not None:
            k = min(k, self._pixel_scale(self._dissolve_from), 2)
        return k

    def glass_colour(self, sx: int, sy: int) -> str | None:
        """The picture's colour in screen cell (``sx``, ``sy``) as last drawn: the lit dots' colours
        over the background, by how much of the cell they cover. For a glass banner's letters
        (ui/banner.py): a cell is pixels or a letter, never both, so a letter's cell takes the
        colour the picture had there and the black bars go. None off the picture."""
        shown = getattr(self, "_shown", None)
        if shown is None:
            return None
        region, codes, cidx, bidx = shown[0], shown[1], shown[2], shown[3]
        r, c = sy - region.y, sx - region.x
        if not (0 <= r < region.height and 0 <= c < region.width) or codes is None:
            return None
        s = max(1, int(codes.shape[0]) // max(1, region.height))
        pal = shown[7]
        hexes = pal.hexes
        back = np.array(hex_to_rgb(getattr(pal.theme, "bg", None) or "#000000"), dtype=np.float64)
        total = np.zeros(3)
        n = 0
        for y in range(r * s, min((r + 1) * s, codes.shape[0])):
            for x in range(c * s, min((c + 1) * s, codes.shape[1])):
                code = int(codes[y, x])
                under = back
                if bidx is not None and 0 <= int(bidx[y, x]) < len(hexes):
                    under = np.array(hex_to_rgb(hexes[int(bidx[y, x])]), dtype=np.float64)
                if code in (32, 0x2800) or not 0 <= int(cidx[y, x]) < len(hexes):
                    cover = 0.0
                elif 0x2800 <= code <= 0x28FF:
                    cover = bin(code - 0x2800).count("1") / 8.0
                elif code in (0x2580, 0x2584, 0x258C, 0x2590):      # half blocks
                    cover = 0.5
                else:
                    cover = 1.0
                fg = np.array(hex_to_rgb(hexes[int(cidx[y, x])]), dtype=np.float64) if cover else under
                total += under + (fg - under) * cover
                n += 1
        if not n:
            return None
        return rgb_to_hex(tuple(int(round(v)) for v in total / n))

    def _rows(self, region, scale: int, picture: tuple) -> tuple:
        """The rows of a picture (drawn at ``scale``) that the direct region shows."""
        top = (region.y - self.content_region.y) * scale
        rows = slice(top, top + region.height * scale)
        return tuple(None if a is None else a[rows] for a in picture)

    def _sixel_wipe(self, region) -> bool:
        """Whether the cells are blanked before the image: in Windows Terminal only for the first image over text or in a new region, because a blank sent every frame got shown (the tear with glow on)."""
        if not termenv.detect().local_wt:
            return True
        key = (region.x, region.y, region.width, region.height)
        if self._sixel_up and getattr(self, "_sixel_wiped", None) == key:
            return False
        self._sixel_wiped = key
        return True

    def _paint_sixel(self, region, codes, cidx, scale: int = 1, skip=None, rows=None) -> bool:
        """The frame as sixel (render/sixel.py), if it is made of dots; False to use text. With ``rows`` (first, past the last) only those rows are sent, bare, to ride inside Textual's own write (``ride_along``)."""
        if region.height < 1 or region.width < 1:
            return False        # a window so short that the deck takes every row
        if self._kitty_wanted():
            return self._paint_kitty(region, codes, cidx, scale, skip, rows)
        if not sixel.is_dots(codes):
            return False
        now = time.monotonic()
        h, w = region.height, region.width
        busy = np.zeros((h, w), dtype=bool) if skip is None else skip.copy()
        # The terminal's last row: text, because an image ending there scrolls the screen. Not in
        # Windows Terminal, where an image cut to whole bands (sixel.on_last_row) does not.
        at_bottom = region.y + h >= self.app.size.height
        fit = at_bottom and termenv.detect().local_wt
        bottom = at_bottom and not fit
        if bottom:
            busy[-1] = True
        if busy.all():
            return False
        riding = rows is not None
        top, end = rows if riding else (0, h)
        pal = self._paint_palette()
        key = (pal.name, pal.table, tuple(pal.hexes[:2]))
        if getattr(self, "_sixel_regs_key", None) != key:
            bg = getattr(getattr(pal, "theme", None), "bg", None) or "#000000"
            self._sixel_regs = sixel.registers(pal.hexes, bg)
            r, g, b = (int(bg[i:i + 2], 16) for i in (1, 3, 5))
            self._sixel_bg = f"\x1b[0;48;2;{r};{g};{b}m"
            self._sixel_regs_key = key
        parts = [self._sixel_bg]
        wipe = self._sixel_wipe(region)
        cell_px = self.app.termcaps.cell_px
        if skip is None and not riding:
            r1 = h - 1 if bottom else h
            if r1 <= 0:
                return False
            picture = sixel.image(codes[:r1 * scale], cidx[:r1 * scale],
                                  cell_px, self._sixel_regs, scale)
            if picture is None:
                return False
            if fit:
                picture = sixel.on_last_row(picture)
            for r in range(r1 if wipe else 0):
                parts.append(direct.MOVE.format(region.y + r + 1, region.x + 1)
                             + f"\x1b[{w}X")
            parts.append(direct.MOVE.format(region.y + 1, region.x + 1) + picture)
        else:
            r0 = top
            while r0 < end:
                r1 = r0 + 1
                while r1 < end and (busy[r1] == busy[r0]).all():
                    r1 += 1
                free = ~busy[r0]
                edges = np.flatnonzero(np.diff(np.concatenate(([0], free.astype(np.int8), [0]))))
                for c0, c1 in zip(edges[0::2].tolist(), edges[1::2].tolist()):
                    picture = sixel.image(codes[r0 * scale:r1 * scale, c0 * scale:c1 * scale],
                                          cidx[r0 * scale:r1 * scale, c0 * scale:c1 * scale],
                                          cell_px, self._sixel_regs, scale)
                    if picture is None:
                        return False
                    if fit and r1 == h:
                        picture = sixel.on_last_row(picture)
                    for r in range(r0, r1 if wipe else r0):
                        parts.append(direct.MOVE.format(region.y + r + 1, region.x + c0 + 1)
                                     + f"\x1b[{c1 - c0}X")
                    parts.append(direct.MOVE.format(region.y + r0 + 1, region.x + c0 + 1) + picture)
                r0 = r1
        data = "".join(parts)
        self._screen.forget()
        tail = ""
        if bottom and end == h:
            last, last_i = codes[-scale:], cidx[-scale:]
            if scale > 1:
                last, last_i = sixel.to_plain(last, last_i, scale)
            text = np.full((h, last.shape[1]), SPACE, dtype=codes.dtype)
            text_i = np.zeros(text.shape, dtype=cidx.dtype)
            text[-1], text_i[-1] = last[-1], last_i[-1]
            under = np.ones(text.shape, dtype=bool)
            under[-1] = False if skip is None else skip[-1]
            tail = self._screen.frame(text, text_i, None, self._paint_palette(), None, under)
        app = self.app
        payload = data + tail
        if riding:
            app._driver.write(payload)
            return True
        if getattr(app, "_sync_available", False):
            payload = "\x1b[?2026h" + payload + "\x1b[?2026l"
        app._driver.write(payload)
        app._driver.flush()
        self._sixel_up = True
        self._pic_sent(getattr(self, "_pic_tick", now))
        self._painted_nothing = False
        return True

    def _pic_early(self, tick: float) -> bool:
        """Too soon for the next picture of pixels at this tick.

        Pictures keep a schedule: one every 1/_pic_fps from the last one's slot (``_sixel_t``),
        taken by the first tick within half a tick of it. Timed from the end of the last draw
        instead, a cap of 60 at 144 ticks came out at 48 (2026-11-17)."""
        return tick - self._sixel_t < 1.0 / self._pic_fps - 0.5 / max(1, self._fps)

    def _pic_sent(self, tick: float) -> None:
        """A picture went out on this tick: the next slot, or a new schedule if it fell off it."""
        step = 1.0 / self._pic_fps
        slot = self._sixel_t + step
        self._sixel_t = slot if abs(tick - slot) < step else tick

    def set_pixels(self, name: str) -> str:
        """Text or sixel for the dot modes, live: the settings panel's pixels row."""
        if name not in PIXELS_CHOICES:
            return self.settings.pixels
        self.settings.pixels = name
        self._drop_kitty()
        self._sixel_text.clear()
        self._sixel_single.clear()
        self._sixel_coarse.clear()
        self._sixel_down.clear()
        self._sixel_slow_n = 0
        self._screen.forget()
        self._invalidate()
        return name

    def _skip(self, region):
        """The cells banners cover, which the direct writer leaves to Textual."""
        regions = getattr(self.app, "banner_regions", None)
        boxes = regions() if regions is not None else []
        if not boxes:
            return None
        skip = np.zeros((region.height, region.width), dtype=bool)
        for box in boxes:
            y0, y1 = max(box.y, region.y), min(box.y + box.height, region.y + region.height)
            x0, x1 = max(box.x, region.x), min(box.x + box.width, region.x + region.width)
            if y1 > y0 and x1 > x0:
                skip[y0 - region.y:y1 - region.y, x0 - region.x:x1 - region.x] = True
        return skip

    def note_textual_paint(self, update=None) -> None:
        """Textual has painted: forget the cells it painted, or all of ours when it painted the lot."""
        if self._sixel_up:
            self._sixel_t = -1.0
        if self._kitty is not None:
            self._kitty.dirty = True
        spans = getattr(update, "spans", None)
        if spans is not None and getattr(update, "chops", None) is not None:
            self._screen.forget_spans(spans)
        else:
            self._screen.forget()

    def ride_along(self, update=None) -> None:
        """Textual is about to close its write: put our cells back inside it, so the terminal never shows Textual's paint over the picture without ours on top."""
        sent = self._sixel_t
        self.note_textual_paint(update)
        shown = getattr(self, "_shown", None)
        if shown is None or not self._painting_directly() or self._under_splash():
            return
        region, codes, cidx, bidx, clear, scale, pixels, painted = shown
        if self._direct_region() != region or pixels != self._sixel_up:
            return
        if self._palette_for(self.mode_name) is not painted:
            return      # another theme or mode since: its numbers mean other colours, or none. The next tick draws it all
        h = region.height
        spans = getattr(update, "spans", None)
        if spans is not None and getattr(update, "chops", None) is not None:
            ys = [y - region.y for y, x1, x2 in spans
                  if 0 <= y - region.y < h and x2 >= region.x and x1 < region.x + region.width]
            if not ys:
                self._sixel_t = sent
                return
            rows = (min(ys), max(ys) + 1)
        else:
            rows = (0, h)
        skip = self._skip(region)
        if pixels and self._stage_sent is not None:      # the words as real text
            if self._terminal_busy(SIXEL_BACKLOG):
                self._stage_sent = None          # the next tick sends it all, when there is room
            elif self._stage_takes(scale):
                grid = (codes, cidx, bidx, clear) if self._stage_grid() else None
                self._paint_stage(region, skip, rows, riding=True, grid=grid)
                self._sixel_t = sent
            return
        if pixels:
            if self._paint_sixel(region, codes, cidx, scale, skip, rows):
                self._sixel_t = sent
            return
        self._screen.over_begin(self._native_now(), skip)
        frame = self._screen.take_undo() + self._screen.frame(codes, cidx, bidx, self._paint_palette(), clear, skip)
        if frame:
            self.app._driver.write(frame + self._screen.text_over(self.palette, skip))

    def _refresh_unless_direct(self) -> None:
        """Ask Textual to repaint, unless the direct writer already owns the screen."""
        try:
            if self._painting_directly():
                return
        except Exception:  # noqa: BLE001 — no app (a bare widget): refresh as before
            pass
        self.refresh()

    def _invalidate(self) -> None:
        """Both painters' caches: the strips Textual holds, and our cells."""
        self._strips = None
        self._screen.forget()
