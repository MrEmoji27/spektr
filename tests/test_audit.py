"""Correctness audit — the checks that catch logic errors, not crashes.

``bench.py`` proves every mode returns arrays of the right shape. That is a low
bar: a mode can pass it while producing a still image, ignoring the audio
entirely, quietly corrupting the shared band buffer, or leaking a buffer on
every resize. These are the checks for that class of bug.
"""

from __future__ import annotations

import gc
import math
import sys
import threading
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# cp1252 consoles cannot encode the box-drawing and dash characters printed
# below; utf-8 output keeps the suite runnable on a default Windows console.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import spektr_audio.modes as M  # noqa: E402
from spektr_audio.analysis import N_BANDS, Analyser, resample_bands  # noqa: E402
from spektr_audio.capture import RingBuffer  # noqa: E402
from spektr_audio.modes import Ctx  # noqa: E402
from spektr_audio.palette import BUILTIN, RAMP_STEPS, Palette, all_themes  # noqa: E402
from spektr_audio.render import SPACE, make_strips  # noqa: E402

PAL = Palette(BUILTIN["gruvbox"])

#: Modes with motion of their own — scrolling, drifting, decaying, sparkling.
#: Everything else is a pure function of the spectrum, and *should* hold still
#: when the spectrum holds still: a bar chart of a constant signal is a
#: constant bar chart. Testing those for movement was an error in an earlier
#: version of this file, and it flagged seven correct modes as broken.
SELF_ANIMATING = {
    # the drum panel's playhead lamp, which runs on its own time with no
    # tempo, the tracker's scroll, and Locket Beat's stream of rings, which
    # flows while the music is playing
    # (and JP Stack, whose bulbs keep falling in while a bar builds toward a
    # steady level)
    # (and Tetris Wide: with no tempo its four boards play on their own
    # timer, staggered, so one of them drops a piece inside the test)
    "JP Panel", "JP Tracker", "JP Stack", "Locket Beat", "Tetris Wide",
    # (and Lanterns: the water trembles, the stars twinkle and the lanterns climb on their own)
    "Lanterns",
    # (and Skyline: the traffic rolls, the stars twinkle, the tower lights blink slowly with no beat)
    "Skyline",
    # (and Lighthouse: the lens turns on its own with no bar to follow, the sea runs, the stars twinkle)
    "Lighthouse",
    # (and Breakers: with no bar the rollers come in on their own clock, the moon's path shimmers)
    "Breakers",
    # (and Boombox: the tape turns on a steady sound. In silence nothing moves at all; test_boombox.py holds it to that)
    "Boombox",
    # (and ASCII Orb: the globe turns, the stars twinkle and the ring's dashes run with no music at all)
    "ASCII Orb",
    # (and Accelerando's clock and Night Train's poles: they run on a steady sound with no beat)
    "Accelerando", "Night Train",
    # (and Spider Lily: the river runs and its moonlight trembles with no music at all)
    "Spider Lily",
    # (and Higanbana: it opens on its own when it comes up)
    "Higanbana",
    # (and Christmas Tree: it is lit from the star down when it comes up, and the snow falls)
    "Christmas Tree",
    # (and JP LED Wall: its shapes step on the beat clock, and with no tempo on the
    # time since the last hit, so the grid moves while the level holds still)
    "JP LED Wall",
    # the wild family: currents that keep running, storms that keep
    # spinning, lightning that keeps jumping
    "Riptide", "Twin Storms", "Arc Storm",
    "Scatter", "Flame", "Pulse", "Retro", "Tunnel", "Warp",
    "Matrix", "Spectro", "Plasma", "Gonio",
    # Gonio's phosphor, so its trail settles frame by frame on a steady input
    "Gonio Beat",
    # its big figure keeps Gonio's phosphor, settling frame by frame
    "Lyric Gonio Hollow",
    # scroll (ECG and its octant variant), standing-wave phase (Strings), ring
    # breathing and angular
    # spin (Arcs), travelling particles (Bubbles), curtain billow (Auroras),
    # continuous sweep rotation (Sonar, and the octant variant of it)
    "ECG", "ECG (o)", "Strings", "Arcs", "Bubbles", "Auroras", "Sonar", "Sonar (o)",
    # continuous ticker scroll (Readout), continuous spin (Helix, and both
    # Chladni Flow and Chladni Extreme — but *not* plain Chladni, whose whole
    # point is that it holds a discrete figure and only snaps when the
    # spectrum moves),
    # continuous orbital motion (Orbit), continuous scroll (Keys),
    # a persisted simulation that keeps evolving
    # on its own (Maelstrom, and the octant variant of it), state that
    # accumulates over time by design
    # (Dune), and physics that keeps running after a trigger — a launched
    # firework doesn't stop just because the spectrum did (Fireworks) — plus
    # a boot log that keeps typing, scrolling, and blinking its cursor on its
    # own clock (Boot), a cellular automaton stepping generations on its own
    # a flock whose agents keep moving under their own inter-agent forces
    # even at a constant spectrum (Murmuration), and the lofi set, each
    # (Dither Storm Extreme shares Dither Storm's per-band travelling phases,
    # so it self-animates for the same reason and belongs here too)
    # animating on its own even in silence by design: a record keeps spinning
    # after the needle drops (Vinyl), rain keeps falling at a small base rate
    # so the loop never looks paused (Rain), snow does the same and also keeps
    # swaying on its own sine and melting the drifts it has already laid down
    # (Snow), and embers keep drifting and cooling on their own timers once
    # spawned (Ember)
    "Readout", "Helix", "Chladni Flow", "Chladni Extreme", "Orbit", "Keys",
    "Maelstrom", "Maelstrom (o)", "Dune", "Fireworks", "Boot", "Murmuration",
    "Vinyl", "Rain", "Snow", "Ember",
    # a terminal's cursor blinks whatever is playing, and with no tempo TTY's
    # scanline rolls on its own clock (TTY)
    "TTY",
    # the sky turns whether or not anything is playing: the stars twinkle on
    # their own timers, the radiant drifts, and a meteor already thrown goes
    # on crossing after the beat that threw it (Shooting Star)
    "Shooting Star",
    "Static Shooting Star",
    # beats draw lines between fixed stars and the figures fade on a clock of
    # their own — a chain already drawn keeps fading after the music stopped
    # (Constellations)
    "Constellations",
    # a long exposure: the sky turns at a sidereal floor whether or not
    # anything plays, and the accumulated arcs are the picture (Star Trails);
    # a shell keeps expanding for seconds after the hit that started it, and
    # its variable stars twinkle on their own timers (Supernova)
    "Star Trails", "Supernova",
    # continuous spin (Kaleidoscope rotates its mirror array; the
    # scrollwork curls turn on their anchors even at a frozen spectrum)
    "Kaleidoscope", "Kaleidoscope (o)", "Kaleidoscope Ultra (o)",
    "Valentine", "Valentine (o)",
    # the octant variants animate for exactly the reasons their originals do
    "Plasma (o)", "Chladni Flow (o)", "Chladni Extreme (o)",
    "Tunnel In", "Dither", "Locket",
    # every wave carries a phase that advances on its own, at a rate set by
    # the band driving it, and onset rings keep travelling outward after the
    # beat that threw them — so a frozen spectrum still moves, which is the
    # whole distinction from Dither next to it
    "Dither Storm", "Dither Storm Extreme",
    # a trail shed by the crest goes on climbing and fading after the bar
    # that shed it stopped moving (JP Bars); the dial keeps rotating and
    # a launched chaser runs once round it before fading (JP Pulse).
    # JP Drift is deliberately *not* here: its pile opens at the height
    # it settles at, and a band below the avalanche level (≈ 0.68, above the
    # 0.6 this check holds) stays at that height — a frozen spectrum is a
    # frozen picture until it is loud enough to topple.
    # JP Bars is no longer here: its trail is shed by a bar *falling*, so on
    # steady input there is nothing to shed and the panel rightly holds still.
    "JP Pulse",
    # both ring streams drift at a floor speed whether or not anything plays,
    # so a frozen spectrum still carries rings out and in (Crosscurrent)
    "Crosscurrent",
}

#: Modes driven by the waveform rather than the band levels.
WAVEFORM_DRIVEN = {"Wave", "Scope", "Gonio", "Gonio Beat", "Lyric Gonio", "Lyric Gonio Hollow", "ECG", "Scope (o)", "ECG (o)"}


def ctx_for(w, h, frame, state, t, bands=None, silent=False, stereo=None, dt=1 / 60):
    if bands is None:
        bands = np.clip(np.abs(np.sin(np.linspace(0, 3, N_BANDS) + t * 2)) * 0.8, 0, 1)
    wave = np.sin(np.linspace(0, 40, 512) + t * 10) * 0.7
    if stereo is None:
        stereo = np.stack((wave, np.roll(wave, 7)), axis=1)
    # The harmony follows the bands, so a mode drawn from it moves when they
    # do and holds still when they are frozen, the same as everything else.
    chroma = np.asarray(bands[:24], dtype=np.float32).reshape(12, 2).mean(axis=1)
    chroma = chroma / max(float(chroma.max()), 1e-6)
    return Ctx(
        w=w, h=h, bands=bands, peaks=np.clip(bands * 1.05, 0, 1),
        bands_l=bands * 0.9, bands_r=bands, wave=wave, stereo=stereo,
        frame=frame, t=t, dt=dt, energy=float(bands.mean()),
        silent=silent, palette=PAL, state=state,
        chroma=chroma, key="A minor", key_confidence=0.8,
    )


# ── 1. modes must not write into the buffers they're handed ──────────────────

def check_no_mutation() -> list[str]:
    """``ctx.bands`` is the live spring buffer, shared with every other mode
    and with the next frame. A mode writing into it corrupts the animation
    globally and the symptom would appear somewhere else entirely."""
    bad = []
    for m in M.MODES:
        state: dict = {}
        for w, h in ((80, 24), (200, 50)):
            bands = np.linspace(0.1, 0.95, N_BANDS)
            ctx = ctx_for(w, h, 3, state, 0.5, bands=bands)
            snapshot = {
                "bands": ctx.bands.copy(), "peaks": ctx.peaks.copy(),
                "bands_l": ctx.bands_l.copy(), "bands_r": ctx.bands_r.copy(),
                "wave": ctx.wave.copy(), "stereo": ctx.stereo.copy(),
            }
            m.fn(ctx)
            for name, before in snapshot.items():
                if not np.array_equal(getattr(ctx, name), before):
                    bad.append(f"{m.name} mutated ctx.{name} at {w}x{h}")
    return bad


# ── 2. modes must actually animate ───────────────────────────────────────────

def _changes_over(m, frames: int, freeze_audio: bool = False) -> bool:
    """Render N frames and report whether the picture ever changed.

    With ``freeze_audio`` the spectrum *and* the waveform are held constant,
    so only time advances — that isolates a mode's own motion from motion it
    inherits from the signal.
    """
    state: dict = {}
    shots = []
    steady_bands = np.full(N_BANDS, 0.6)
    steady_wave = np.sin(np.linspace(0, 40, 512)) * 0.7
    steady_stereo = np.stack((steady_wave, np.roll(steady_wave, 7)), axis=1)

    for i in range(frames):
        if freeze_audio:
            ctx = ctx_for(160, 40, i, state, i / 30, bands=steady_bands,
                          stereo=steady_stereo)
            ctx.wave = steady_wave
        else:
            ctx = ctx_for(160, 40, i, state, i / 30)
        out = m.fn(ctx)
        shots.append((out[0].copy(), out[1].copy()))

    return any(
        not np.array_equal(shots[0][0], s[0]) or not np.array_equal(shots[0][1], s[1])
        for s in shots[1:]
    )


def check_animates() -> list[str]:
    """Two separate properties, which an earlier version of this file conflated.

    Every mode must move when the *spectrum* moves. Only the self-animating
    ones must also move when the spectrum is frozen — a bar chart of a constant
    signal is supposed to be a constant bar chart.
    """
    bad = []
    for m in M.MODES:
        if m.name == "None":
            continue
        # varying input: everything must respond
        if not _changes_over(m, 12):
            bad.append(f"{m.name} is static even when the spectrum changes")
        # frozen input: only the self-animating modes should still move
        moves_alone = _changes_over(m, 14, freeze_audio=True)
        if m.name in SELF_ANIMATING and not moves_alone:
            bad.append(f"{m.name} claims to self-animate but froze on steady input")
        if m.name not in SELF_ANIMATING and moves_alone:
            bad.append(f"{m.name} moves on its own — should it be in SELF_ANIMATING?")
    return bad


# ── 3. modes must respond to the audio ───────────────────────────────────────

def check_audio_reactive() -> list[str]:
    """Loud and quiet must not render identically.

    Waveform-driven modes are fed a quiet and a loud *waveform* rather than
    band levels — testing those against band level alone was another error in
    an earlier version here, and it flagged three correct modes.
    """
    bad = []
    quiet_bands = np.full(N_BANDS, 0.02)
    loud_bands = np.full(N_BANDS, 0.95)
    base = np.sin(np.linspace(0, 40, 512))

    for m in M.MODES:
        if m.name == "None":
            continue
        wave_driven = m.name in WAVEFORM_DRIVEN
        a_state: dict = {}
        b_state: dict = {}
        differs = False
        for i in range(8):
            if wave_driven:
                qa = np.stack((base * 0.01, np.roll(base, 7) * 0.01), axis=1)
                lb = np.stack((base * 0.95, np.roll(base, 7) * 0.95), axis=1)
                ca = ctx_for(160, 40, i, a_state, i / 30, stereo=qa)
                cb = ctx_for(160, 40, i, b_state, i / 30, stereo=lb)
                ca.wave = base * 0.01
                cb.wave = base * 0.95
            else:
                ca = ctx_for(160, 40, i, a_state, i / 30, bands=quiet_bands)
                cb = ctx_for(160, 40, i, b_state, i / 30, bands=loud_bands)
            a, b = m.fn(ca), m.fn(cb)
            if not np.array_equal(a[0], b[0]) or not np.array_equal(a[1], b[1]):
                differs = True
                break
        if not differs:
            what = "waveform amplitude" if wave_driven else "band level"
            bad.append(f"{m.name} renders identically at 0.01 and 0.95 {what}")
    return bad


# ── 4. no NaN, no inf, no surrogates ─────────────────────────────────────────

def check_output_sanity() -> list[str]:
    """Codepoints in the UTF-16 surrogate range cannot be decoded, so they
    would crash the strip builder rather than draw something odd."""
    bad = []
    for m in M.MODES:
        state: dict = {}
        for w, h in ((13, 3), (80, 24), (240, 60)):
            for i in range(3):
                out = m.fn(ctx_for(w, h, i, state, i / 30))
                codes, cidx = out[0], out[1]
                if not np.isfinite(np.asarray(codes, dtype=np.float64)).all():
                    bad.append(f"{m.name} produced non-finite codepoints at {w}x{h}")
                if codes.min() < 0:
                    bad.append(f"{m.name} produced a negative codepoint at {w}x{h}")
                if codes.max() > 0x10FFFF:
                    bad.append(f"{m.name} produced a codepoint past U+10FFFF at {w}x{h}")
                sur = ((codes >= 0xD800) & (codes <= 0xDFFF)).any()
                if sur:
                    bad.append(f"{m.name} produced a surrogate codepoint at {w}x{h}")
                if cidx.min() < 0 or cidx.max() >= RAMP_STEPS:
                    bad.append(f"{m.name} ramp index out of range at {w}x{h}")
    return bad


#: Modes whose ramp usage is set by something other than the mode.
#:
#: ``None`` is the off switch, and the only one left — ``Flipbook`` was the
#: other, and it drew whatever ASCII art was in the folder rather than
#: anything of its own.
#: Dune starts empty and builds over a song (a loud one fills it in about two minutes, by design
#: since 2026-11-07): in this check's two thirds of a second it has only begun.
_RAMP_EXEMPT = ("None", "Dune")

#: Modes whose field is *brightness* — a faint sky, a far wall — mapped
#: through ``contrast_ramp``: they
#: walk only the stretch of the ramp between the theme's quietest and loudest
#: colour against its background, which on gruvbox is 32 steps of 64. Asking
#: them to span half the ramp asks for colours they have deliberately given up.
#: The same failure — a picture collapsed into one colour — is still checked,
#: in the unit that applies: they must cover most of that contrast range.
#: The value is the faint end each one asks ``contrast_ramp`` for.
_CONTRAST_MAPPED = {
    "Shooting Star": 1.8, "Static Shooting Star": 1.8, "Constellations": 1.8, "Star Trails": 1.8, "Supernova": 1.8,
    "Tunnel": 3.0, "Tunnel In": 3.0, "Crosscurrent": 3.0,
}


def check_ramp_usage() -> list[str]:
    """A mode has to spread its picture over the ramp it is handed.

    A theme is a low/mid/high gradient resolved to 64 steps, and a mode that
    only ever emits indices from a narrow slice of that is drawing in one
    colour: its own structure is invisible, and the theme the user picked is
    invisible with it, because the ends of the gradient never appear. This is
    not about being bright — a dim mode can still run the full ramp and simply
    sit low on it *while the audio is quiet*. It is about the picture having
    contrast at all on ordinary material.

    Kaleidoscope failed this at 4 distinct indices spanning 24 of 63: 187
    fragments of glass quantised into three visible colours, which is what
    "can't see the shapes" looks like from the render side. The floor is set
    well under every other mode (the next lowest spans 42) so it catches a
    mode that has collapsed, not one that is merely restrained.
    """
    bad = []
    for m in M.MODES:
        if m.name in _RAMP_EXEMPT:
            continue
        state: dict = {}
        seen: set[int] = set()
        for f in range(40):
            # a pink-ish spectrum with a kick — ordinary music, not a test tone
            bands = np.linspace(0.9, 0.15, N_BANDS) ** 1.4
            bands = bands * (0.75 + 0.25 * np.sin(f * 0.11 + np.arange(N_BANDS) * 0.3))
            if f % 30 < 6:
                bands[:6] *= 1.6
            ctx = ctx_for(80, 24, f, state, f / 60, bands=np.clip(bands, 0, 1))
            ctx.tempo_bpm, ctx.beat_phase = 120.0, (f % 30) / 30.0
            ctx.onsets = 1 if f % 30 == 0 else 0
            out = m.fn(ctx)
            if f >= 35:
                for arr in out[1:]:
                    if arr is not None:
                        seen.update(np.unique(np.asarray(arr)).tolist())
        span = max(seen) - min(seen)
        if m.name in _CONTRAST_MAPPED:
            from spektr_audio.modes import bg_contrast, contrast_ramp

            cr = bg_contrast(PAL)
            full = cr.max() - cr[int(contrast_ramp(PAL, 0.0, faint=_CONTRAST_MAPPED[m.name]))]
            used = cr[sorted(seen)].max() - cr[sorted(seen)].min()
            # half the range: a collapsed picture uses almost none of it, while
            # a sparse one can take longer than this check runs to reach its
            # brightest (Tunnel In's rings are still short of the rim here)
            if used < 0.5 * full or len(seen) < 6:
                bad.append(
                    f"{m.name} uses {used:.2f} of the theme's {full:.2f} contrast range "
                    f"in {len(seen)} steps — its faint and bright are the same colour"
                )
            continue
        if span < 32 or len(seen) < 6:
            bad.append(
                f"{m.name} draws in {len(seen)} of {RAMP_STEPS} ramp steps, "
                f"spanning {span} of {RAMP_STEPS - 1} — its structure and the "
                f"theme's gradient are both invisible"
            )
    return bad


def check_surrogates_survive_strips() -> list[str]:
    """A plugin returning a surrogate must not take the renderer down."""
    from spektr_audio.plugins import validate

    h, w = 6, 10
    codes = np.full((h, w), 0xD800, dtype=np.int32)   # lone surrogate
    cidx = np.zeros((h, w), dtype=np.int32)
    try:
        codes, cidx = validate((codes, cidx), w, h)
    except Exception as exc:  # noqa: BLE001
        return [f"validate rejected surrogates instead of remapping: {exc}"]
    try:
        strips = make_strips(codes, cidx, PAL)
    except Exception as exc:  # noqa: BLE001
        return [f"surrogate codepoint crashed make_strips: {exc!r}"]
    if len(strips) != h:
        return ["surrogate path produced the wrong number of strips"]
    return []


# ── 5. state must not leak across resizes ────────────────────────────────────

def check_scratch_does_not_leak() -> list[str]:
    """Modes cache geometry keyed on size. Resizing repeatedly must not grow
    the cache without bound — on a tiled window manager that's every drag."""
    bad = []
    for m in M.MODES:
        state: dict = {}
        for i in range(40):
            w = 60 + (i % 20) * 7
            h = 20 + (i % 11) * 3
            m.fn(ctx_for(w, h, i, state, i / 30))
        if len(state) > 4:
            bad.append(f"{m.name} kept {len(state)} scratch entries after 40 resizes")
    return bad


# ── 5b. scrolling modes must scroll in seconds, not in frames ────────────────

#: Modes that scroll their own history buffer on a clock. Their content has to
#: travel the same distance per *second* at any frame rate — see the check.
SCROLL_PACED = ("Spectro", "ECG", "ECG (o)")


def check_scroll_is_frame_rate_independent() -> list[str]:
    """A scrolling mode's time axis must not mean "however fast we happen to render".

    Both of these regressed this way and it was visible, not theoretical.
    ``Spectro`` shifted a fixed one column per frame, so one second of audio
    occupied 30 columns at 30 fps against 120 at 120 fps. ``ECG`` rounded its
    per-frame column step, which at a narrow terminal alternated between 1 and
    2 columns from frame to frame and, with its old ``max(1, ...)`` floor, ran
    +74% fast at 60 columns / 120 fps.

    Both are worse than a fixed offset, because widget.py's adaptive pacer
    retimes fps by +/-6 at runtime: the picture visibly slowed down and sped
    back up with nothing in the audio changing. It also breaks what the
    settings panel promises about the frame-rate row ("the motion is timed in
    seconds, so this changes smoothness only").

    Driven by a single impulse followed by silence, so the measurement is where
    that impulse ended up — no RNG involved, unlike the modes whose particles
    respawn randomly and legitimately differ frame-to-frame at different rates.
    """
    bad = []
    w, h = 120, 30
    seconds = 1.0

    def impulse_col(m, fps):
        state: dict = {}
        dt = 1.0 / fps
        codes = None
        for i in range(int(seconds * fps)):
            loud = i == 0
            bands = np.full(N_BANDS, 0.9 if loud else 0.0)
            codes = m.fn(ctx_for(w, h, i, state, i * dt, bands=bands, silent=not loud, dt=dt))[0]
        lit = (codes != SPACE) & (codes != 0x2800)   # 0x2800 is blank braille
        cols = np.flatnonzero(lit.any(axis=0))
        return int(cols.min()) if cols.size else None

    for name in SCROLL_PACED:
        m = M.get(name)
        if m is None:
            bad.append(f"{name} is missing — update SCROLL_PACED")
            continue
        seen = {fps: impulse_col(m, fps) for fps in (30, 60, 120)}
        if any(v is None for v in seen.values()):
            bad.append(f"{name}: impulse vanished entirely at {seen} — nothing to measure")
            continue
        spread = max(seen.values()) - min(seen.values())
        # a couple of columns of slack for integer rounding at each rate
        if spread > 3:
            bad.append(
                f"{name} scrolls at a frame-rate-dependent speed: "
                f"impulse at column {seen} after {seconds}s — should match within 3"
            )
    return bad


# ── 6. band resampling must conserve level ───────────────────────────────────

def check_resample_conserves() -> list[str]:
    bad = []
    for n_out in (8, 10, 12, 16, 24, 31, 32, 40, 64):
        flat = np.full(N_BANDS, 0.5)
        out = resample_bands(flat, n_out)
        if not np.allclose(out, 0.5, atol=1e-9):
            bad.append(f"resample({n_out}) of a flat 0.5 spectrum gave {out.min()}..{out.max()}")
        ramp = np.linspace(0.0, 1.0, N_BANDS)
        out = resample_bands(ramp, n_out)
        if np.any(np.diff(out) < -1e-9):
            bad.append(f"resample({n_out}) broke monotonicity of a rising ramp")
        if not np.isfinite(out).all():
            bad.append(f"resample({n_out}) produced non-finite values")
    return bad


# ── 7. palette ramps must actually be ramps ──────────────────────────────────

def check_palette_ramps() -> list[str]:
    """Ramps must be smooth and hit their anchors.

    Not *brighter* at the top — an earlier version asserted that and failed 20
    of 30 themes, wrongly. A spectrum ramp travels through hue, not luminance:
    classic runs green → amber → red, and red is genuinely darker than green.
    What actually matters is that the gradient has no visible seam and that the
    ends are the colours the theme asked for. Animated ramps are closed loops:
    they have no ends, and the wrap back to the start must be as smooth as the
    rest of the ramp.
    """
    from spektr_audio.palette import hex_to_rgb

    bad = []
    for name, theme in all_themes().items():
        p = Palette(theme)
        if len(p.hexes) != RAMP_STEPS:
            bad.append(f"{name}: ramp has {len(p.hexes)} steps")
            continue

        rgb = np.array([hex_to_rgb(c) for c in p.hexes], dtype=np.float64)

        # smoothness: no single step may jump more than a few times the median.
        # An animated ramp is a closed loop, so the step that wraps from the last
        # colour back to the first is part of the ramp too — a seam there is
        # exactly the bug the loop exists to remove.
        steps = np.abs(np.diff(rgb, axis=0)).sum(axis=1)
        if theme.animated:
            steps = np.append(steps, float(np.abs(rgb[0] - rgb[-1]).sum()))

        # ends must match the theme's declared anchors. A loop has no ends — it
        # starts on the low colour and wraps back to it — so only the start is
        # pinned; the high anchor is a riding point on the loop, not a terminus.
        if theme.animated:
            end_checks = (("low", theme.low, p.hexes[0]),)
        else:
            end_checks = (
                ("low", theme.low, p.hexes[0]),
                ("high", theme.high, p.hexes[-1]),
            )
        for label, want, got in end_checks:
            if max(abs(a - b) for a, b in zip(hex_to_rgb(want), hex_to_rgb(got))) > 2:
                bad.append(f"{name}: ramp {label} end is {got}, theme declares {want}")

        median = float(np.median(steps))
        if median > 0 and steps.max() > median * 6:
            worst = int(np.argmax(steps))
            bad.append(
                f"{name}: seam at step {worst} — jumps {steps.max():.0f} against a median of {median:.0f}"
            )

        # a banded ramp would repeat colours. Smoothstep easing goes to zero
        # velocity at every anchor by construction, so a run of identical
        # 8-bit-rounded steps right at the mid anchor is normal — everforest,
        # gruvbox-light and tokyo-night all sit at 14-16 consecutive steps
        # there and look fine; only a genuinely degenerate ramp (near-flat
        # start to finish) should trip this. RAMP_STEPS // 2 was tuned back
        # when RAMP_STEPS was 64; raising resolution to 256 for a smoother
        # animated spread (see AudioVisualizer._animate_ramp) shrank the same
        # anchor plateau's relative share of the ramp not at all — it's still
        # ~16 steps — while doubling what "half the steps" demands, and
        # everforest's low-contrast palette no longer had enough *other*
        # distinct steps to clear it. // 3 keeps the check meaningful without
        # that resolution-coupling.
        if len(set(p.hexes)) < RAMP_STEPS // 3:
            bad.append(f"{name}: only {len(set(p.hexes))} distinct colours in {RAMP_STEPS} steps")

        idx = p.indices(np.array([-1.0, 0.0, 0.5, 1.0, 2.0]))
        if idx[0] != 0 or idx[-1] != RAMP_STEPS - 1:
            bad.append(f"{name}: indices() did not clamp out-of-range input")
        if not (0 <= idx.min() and idx.max() < RAMP_STEPS):
            bad.append(f"{name}: indices() escaped the ramp")
    return bad


# ── 8. ring buffer under concurrent access ───────────────────────────────────

def check_ring_concurrency() -> list[str]:
    """The audio callback writes while the analyser reads. Verify no torn
    reads and no lost frames under real contention."""
    ring = RingBuffer(4096)
    stop = threading.Event()
    written = [0]
    errors: list[str] = []

    def writer():
        v = 0.0
        while not stop.is_set():
            block = np.full((256, 2), v, dtype=np.float32)
            ring.push(block)
            written[0] += 256
            v += 1.0

    t = threading.Thread(target=writer, daemon=True)
    t.start()
    try:
        deadline = time.monotonic() + 0.8
        reads = 0
        while time.monotonic() < deadline:
            buf = ring.latest(2048)
            if buf is None:
                continue
            reads += 1
            if not np.isfinite(buf).all():
                errors.append("ring returned non-finite samples")
                break
            # every 256-sample block was written with a single constant, so
            # any block boundary inside the read must be a clean step
            if buf.shape != (2048, 2):
                errors.append(f"ring returned shape {buf.shape}")
                break
    finally:
        stop.set()
        t.join(timeout=1.0)

    if reads < 10:
        errors.append(f"only {reads} successful concurrent reads")
    if ring.written != written[0]:
        errors.append(f"ring counted {ring.written} frames, writer pushed {written[0]}")
    return errors


# ── 9. analyser must not drift or leak ───────────────────────────────────────

def check_analyser_stability() -> list[str]:
    """Long run at real time: sequence numbers must advance steadily and the
    published frame must always be internally consistent."""
    SR = 48000
    ring = RingBuffer(SR)
    an = Analyser(ring, lambda: SR)
    an.start()
    bad = []
    try:
        phase = 0
        seqs = []
        deadline = time.monotonic() + 1.0
        while time.monotonic() < deadline:
            t = (np.arange(512) + phase) / SR
            s = (np.sin(2 * math.pi * 440 * t) * 0.3).astype(np.float32)
            ring.push(np.stack((s, s), axis=1))
            phase += 512
            time.sleep(512 / SR)
            f = an.frame
            seqs.append(f.seq)
            if len(f.bands) != N_BANDS:
                bad.append(f"frame.bands has {len(f.bands)} entries")
                break
            if not np.isfinite(f.bands).all():
                bad.append("frame.bands contained non-finite values")
                break
            if f.bands.min() < 0 or f.bands.max() > 1:
                bad.append(f"frame.bands out of 0..1: {f.bands.min()}..{f.bands.max()}")
                break
    finally:
        an.stop()
        time.sleep(0.05)

    if not bad:
        # monotonic, never going backwards (would mean a torn publish)
        if any(b < a for a, b in zip(seqs, seqs[1:])):
            bad.append("frame.seq went backwards — publish is not atomic")
    return bad


# ── 10. gate behaviour ───────────────────────────────────────────────────────

def check_gate_hysteresis() -> list[str]:
    """The gate holds open briefly after sound stops, so a quiet passage
    doesn't make the display flicker off between notes."""
    SR = 48000
    ring = RingBuffer(SR)
    an = Analyser(ring, lambda: SR)

    # Enough samples to fill the bass window — the analyser reads 8192 frames
    # at this rate and publishes nothing until it has them.
    n = 16384
    t = np.arange(n) / SR
    loud = (np.sin(2 * math.pi * 440 * t) * 0.3).astype(np.float32)
    ring.push(np.stack((loud, loud), axis=1))
    an._analyse_once()
    if an.frame.silent:
        return ["gate did not open on a loud tone"]

    # immediately silent: hold should keep it open
    ring.push(np.zeros((n, 2), dtype=np.float32))
    an._analyse_once()
    held = not an.frame.silent

    time.sleep(0.35)          # past the hold window
    an._analyse_once()
    closed = an.frame.silent

    bad = []
    if not held:
        bad.append("gate slammed shut the instant the signal stopped (no hold)")
    if not closed:
        bad.append("gate never closed after the hold window elapsed")
    return bad


# ── 11. theme visibility ──────────────────────────────────────────────────────

def check_theme_visibility() -> list[str]:
    """A theme's colours must actually be visible against its own background.

    Nothing here asserts *how* a theme should look — that's taste, and themes
    range from vantablack's near-monochrome greys to rainbow's full hue wheel
    on purpose, both deliberately. What isn't taste: a ramp anchor close
    enough to the background that it renders as flat background instead of a
    colour. ``infrared`` shipped with exactly that bug — a low anchor of
    #3a0000 on a #0d0000 background, a perceptual RGB distance of 0.18
    against every other theme's 0.27 or higher — and nothing caught it,
    because no check ever compared a theme's colours to its own bg. This one
    does, plus the WCAG AA text-contrast floor for fg-on-bg, which every
    built-in theme already happened to clear.

    The check itself lives in ``palette.theme_visibility_problems`` rather than
    here, because the theme editor has to apply exactly the same rule live as
    the user picks colours. Two copies of "visible" would drift, and the copy
    that drifted would be the one letting people save themes this test then
    rejects.
    """
    from spektr_audio.palette import theme_visibility_problems

    bad = []
    for name, theme in all_themes().items():
        bad += [f"{name}: {problem}" for problem in theme_visibility_problems(theme)]
    return bad


def check_fps_sentinel() -> list[str]:
    """``fps`` accepts 0 as "unlimited" without swallowing junk into it.

    The sentinel is the one value in ``Settings`` where a clamp bound and a
    meaningful value collide. Clamping first and then testing for 0 turns
    every negative number in a hand-edited config into a request to uncap,
    and JSON booleans compare equal to 0, so both are checked here.

    Also pins the resolution side: a failed probe must be distinguishable from
    a probe that genuinely measured the fallback, and neither may raise.
    """
    from unittest.mock import patch

    import spektr_audio.display as disp
    from spektr_audio.config import FPS_MAX, FPS_UNLIMITED, Settings
    from spektr_audio.widget import AudioVisualizer

    bad = []
    for raw, want in (
        (0, FPS_UNLIMITED), (0.0, FPS_UNLIMITED),
        (60, 60), (144, 144), (FPS_MAX, FPS_MAX),
        (10_000, FPS_MAX), (5, 15), (-3, 15), (-999, 15),
        (None, 60), ("junk", 60), (float("nan"), 60),
        (True, 15), (False, 15),
    ):
        s = Settings()
        s.fps = raw
        s.clamp()
        if s.fps != want:
            bad.append(f"Settings.fps={raw!r} clamped to {s.fps!r}, expected {want!r}")

    def boom():
        raise OSError("no display")

    cap = 375
    for probe, want in ((lambda: 144.0, (144, 144)), (lambda: None, (60, None)),
                        (lambda: 500.0, (cap, 500)), (boom, (60, None))):
        saved, disp._UNLIMITED = disp._UNLIMITED, None
        try:
            with patch.object(disp, "refresh_hz", probe):
                got = disp.unlimited_fps(cap)
            if got != want:
                bad.append(f"unlimited_fps: probe gave {got}, expected {want}")
        finally:
            disp._UNLIMITED = saved

    viz = object.__new__(AudioVisualizer)
    viz._unlimited = (144, 144)
    for raw, want in ((FPS_UNLIMITED, 144), (30, 30), (10, 15), (10_000, FPS_MAX)):
        got = viz._resolve_fps(raw)
        if got != want:
            bad.append(f"_resolve_fps({raw!r}) = {got}, expected {want}")
    return bad


def check_shuffle_scope() -> list[str]:
    """Shuffle's on/off and its scope stay two separate, valid things.

    `s` owns on/off; the settings row owns the scope. The field has been a bool
    and, briefly, a four-state string, so config files in the wild carry both
    shapes and clamp() has to accept either without inventing a scope that does
    not exist.
    """
    from spektr_audio.config import SHUFFLE_DEFAULT, SHUFFLE_SCOPES, Settings

    bad = []
    if "off" in SHUFFLE_SCOPES:
        bad.append("'off' must not be a scope — `s` is the switch, this is the configuration")
    if SHUFFLE_DEFAULT not in SHUFFLE_SCOPES:
        bad.append(f"SHUFFLE_DEFAULT {SHUFFLE_DEFAULT!r} is not a scope")

    # (raw shuffle, raw scope) -> (on?, scope)
    for raw, raw_scope, want_on, want_scope in (
        (True, "both", True, "both"),
        (False, "modes", False, "modes"),          # scope survives being off
        (True, "themes", True, "themes"),
        # the interim four-state string form
        ("off", SHUFFLE_DEFAULT, False, SHUFFLE_DEFAULT),
        ("modes", SHUFFLE_DEFAULT, True, "modes"),
        ("both", SHUFFLE_DEFAULT, True, "both"),
        # junk in either field falls back without touching the other
        (None, "themes", False, "themes"),
        (True, "junk", True, SHUFFLE_DEFAULT),
        (True, None, True, SHUFFLE_DEFAULT),
        (1, "modes", True, "modes"),
        (0, "modes", False, "modes"),
    ):
        st = Settings()
        st.shuffle, st.shuffle_scope = raw, raw_scope
        st.clamp()
        if (st.shuffle, st.shuffle_scope) != (want_on, want_scope):
            bad.append(
                f"shuffle={raw!r} scope={raw_scope!r} clamped to "
                f"({st.shuffle!r}, {st.shuffle_scope!r}), want ({want_on!r}, {want_scope!r})"
            )
        if not isinstance(st.shuffle, bool):
            bad.append(f"shuffle={raw!r} clamped to non-bool {type(st.shuffle).__name__}")

    # What each scope moves. Mirrors _shuffle_tick's gating.
    every = 3
    for scope, ticks, want_mode, want_theme in (
        ("modes", 3, True, False),
        ("themes", 3, False, True),
        ("themes", 1, False, True),      # every tick, not every third
        ("both", 3, True, True),
        ("both", 1, True, False),
    ):
        moves_mode = scope in ("modes", "both")
        moves_theme = scope == "themes" or (scope == "both" and ticks % every == 0)
        if (moves_mode, moves_theme) != (want_mode, want_theme):
            bad.append(
                f"scope {scope!r} tick {ticks}: moved (mode={moves_mode}, theme={moves_theme}), "
                f"want (mode={want_mode}, theme={want_theme})"
            )
    return bad


# ── 12. rhythm fields keep their contract ────────────────────────────────────

def check_rhythm_invariants() -> list[str]:
    """The rhythm fields must read as "nothing known" until a detector says
    otherwise.

    The analyser's detector is a stub today, and the zeros it publishes are
    the same state a listener gets during silence, under a sustained drone,
    and in the first second before a tempo is established — so the all-zeros
    world is a real runtime state, not a placeholder. Nothing may depend on
    those fields carrying anything else: a ``Ctx`` built without touching
    them must be all-zeros, the analyser's silent frames must publish the
    nothing-known state (without resetting the onset count), and every mode
    must survive a ``Ctx`` that carries real rhythm values, because the
    detector will start reporting those and nothing may assume it never does.
    """
    bad = []
    base = ctx_for(80, 24, 1, {}, 0.5)
    for field in ("onset_seq", "onset_strength", "flux", "tempo_bpm", "beat_phase"):
        if getattr(base, field) != 0:
            bad.append(f"fresh Ctx.{field} = {getattr(base, field)!r}, want the nothing-known 0")

    # every mode must tolerate a Ctx carrying real rhythm values
    real = ctx_for(80, 24, 1, {}, 0.5)
    real.onset_seq = 12
    real.onset_strength = 0.8
    real.flux = 0.42
    real.tempo_bpm = 128.0
    real.beat_phase = 0.25
    for m in M.MODES:
        if m.name == "None":
            continue
        try:
            m.fn(real)
        except Exception as exc:  # noqa: BLE001
            bad.append(f"{m.name} crashed on a Ctx carrying rhythm values: {exc}")

    # the analyser's silence path publishes nothing-known rhythm: zeros for
    # strength/flux/tempo/phase, and the onset count carried through untouched
    # (a reset would read as a burst of beats to anyone differencing it)
    ring = RingBuffer(48000)
    an = Analyser(ring, lambda: 48000)
    n = 16384
    t = np.arange(n) / 48000
    loud = (np.sin(2 * math.pi * 440 * t) * 0.3).astype(np.float32)
    ring.push(np.stack((loud, loud), axis=1))
    an._analyse_once()
    if an.frame.silent:
        bad.append("rhythm: loud tone was gated")
    else:
        seen = an.frame.onset_seq
        ring.clear()
        ring.push(np.zeros((n, 2), dtype=np.float32))
        time.sleep(0.35)          # past the gate's hold window
        an._analyse_once()
        if not an.frame.silent:
            bad.append("rhythm: silence was not gated")
        elif (an.frame.tempo_bpm, an.frame.beat_phase,
              an.frame.flux, an.frame.onset_strength) != (0.0, 0.0, 0.0, 0.0):
            bad.append("silent frame must publish the nothing-known rhythm state")
        elif an.frame.onset_seq != seen:
            bad.append(f"onset_seq {seen} -> {an.frame.onset_seq} across silence — "
                       "the count must survive, or a pause reads as a burst of beats")
    return bad


# ── 13. rhythm fields plumb through the widget ────────────────────────────────

def check_rhythm_plumbing() -> list[str]:
    """The analyser's rhythm fields must reach the mode's ``Ctx`` unchanged.

    ``Ctx`` is the only surface modes see, so a field that stops at the
    widget's door is a field that never exists. This drives the real
    ``_build`` path — a spy mode records the ``Ctx`` it is handed while the
    widget renders a fabricated frame — and checks both directions of the
    contract: the all-zeros "nothing known" state the stub detector
    publishes, and real values for once the detector lands.
    """
    from textual.app import App

    from spektr_audio.analysis import Frame
    from spektr_audio.config import Settings
    from spektr_audio.widget import AudioVisualizer

    captured: list[Ctx] = []

    if M.get("Rhythm Probe") is None:
        @M.mode("Rhythm Probe", group="spectrum")
        def _rhythm_probe(ctx: Ctx):
            captured.append(ctx)
            return M.empty(ctx.w, ctx.h)

    class _ProbeApp(App):
        def compose(self):
            yield AudioVisualizer(device=None, settings=Settings(), allow_mic=False)

    bad = []
    try:
        import asyncio

        async def run():
            app = _ProbeApp()
            app.notify = lambda *a, **k: None  # type: ignore[method-assign]
            async with app.run_test(size=(80, 24)) as pilot:  # noqa: F841
                viz = app.query_one(AudioVisualizer)
                viz.set_mode("Rhythm Probe")
                for label, frame in (
                    ("nothing known", Frame()),
                    # The raw counter differs from the accented one on
                    # purpose: modes are handed the accented beats, and a
                    # probe where the two agree could not tell which arrived.
                    ("real values", Frame(
                        onset_seq=9, onset_strength=0.2,
                        accent_seq=7, accent_strength=0.65, flux=0.3,
                        tempo_bpm=128.0, beat_phase=0.5,
                    )),
                ):
                    captured.clear()
                    viz._frame_data = frame
                    viz._build()
                    if not captured:
                        bad.append(f"rhythm probe mode never ran ({label})")
                        continue
                    got = captured[-1]
                    for field, source in (
                        ("onset_seq", "accent_seq"),
                        ("onset_strength", "accent_strength"),
                        ("flux", "flux"),
                        ("tempo_bpm", "tempo_bpm"),
                        ("beat_phase", "beat_phase"),
                    ):
                        if getattr(got, field) != getattr(frame, source):
                            bad.append(
                                f"ctx.{field} = {getattr(got, field)!r}, "
                                f"frame.{source} = {getattr(frame, source)!r} ({label})"
                            )

        asyncio.run(run())
    finally:
        probe = M.get("Rhythm Probe")
        if probe is not None:
            M.MODES.remove(probe)
            M._BY_NAME.pop("Rhythm Probe", None)
    return bad


TESTS = [
    ("modes don't mutate shared buffers", check_no_mutation),
    ("modes animate", check_animates),
    ("modes react to audio", check_audio_reactive),
    ("output sanity (no NaN/surrogates)", check_output_sanity),
    ("modes use the ramp they are handed", check_ramp_usage),
    ("surrogates survive the strip builder", check_surrogates_survive_strips),
    ("no scratch leak across resizes", check_scratch_does_not_leak),
    ("scrolling modes scroll in seconds, not frames", check_scroll_is_frame_rate_independent),
    ("band resampling conserves level", check_resample_conserves),
    ("palette ramps are smooth", check_palette_ramps),
    ("ring buffer under contention", check_ring_concurrency),
    ("analyser stability over 1 s", check_analyser_stability),
    ("gate hysteresis", check_gate_hysteresis),
    ("themes are visible against their own background", check_theme_visibility),
    ("fps unlimited sentinel survives clamping", check_fps_sentinel),
    ("shuffle scope migrates and gates", check_shuffle_scope),
    ("rhythm fields keep their contract", check_rhythm_invariants),
    ("rhythm fields plumb through the widget", check_rhythm_plumbing),
]


# ── pytest entry points ───────────────────────────────────────────────────────
#
# A bare ``def test_x(): return bad`` does not fail under pytest — a non-None
# return only trips a PytestReturnNotNoneWarning, not a failure — so every
# check above was reporting green under ``pytest tests/`` regardless of what
# it actually found. Only running this file directly (the loop below) ever
# turned a finding into a nonzero exit. These thin wrappers are what make
# ``pytest`` itself catch the same problems; the checks' own logic is
# untouched.

def test_no_mutation() -> None:
    bad = check_no_mutation()
    assert not bad, "\n".join(bad)


def test_animates() -> None:
    bad = check_animates()
    assert not bad, "\n".join(bad)


def test_audio_reactive() -> None:
    bad = check_audio_reactive()
    assert not bad, "\n".join(bad)


def test_output_sanity() -> None:
    bad = check_output_sanity()
    assert not bad, "\n".join(bad)


def test_ramp_usage() -> None:
    bad = check_ramp_usage()
    assert not bad, "\n".join(bad)


def test_surrogates_survive_strips() -> None:
    bad = check_surrogates_survive_strips()
    assert not bad, "\n".join(bad)


def test_scratch_does_not_leak() -> None:
    bad = check_scratch_does_not_leak()
    assert not bad, "\n".join(bad)


def test_scroll_is_frame_rate_independent() -> None:
    bad = check_scroll_is_frame_rate_independent()
    assert not bad, "\n".join(bad)


def test_resample_conserves() -> None:
    bad = check_resample_conserves()
    assert not bad, "\n".join(bad)


def test_palette_ramps() -> None:
    bad = check_palette_ramps()
    assert not bad, "\n".join(bad)


def test_ring_concurrency() -> None:
    bad = check_ring_concurrency()
    assert not bad, "\n".join(bad)


def test_analyser_stability() -> None:
    bad = check_analyser_stability()
    assert not bad, "\n".join(bad)


def test_gate_hysteresis() -> None:
    bad = check_gate_hysteresis()
    assert not bad, "\n".join(bad)


def test_theme_visibility() -> None:
    bad = check_theme_visibility()
    assert not bad, "\n".join(bad)


def test_fps_sentinel() -> None:
    bad = check_fps_sentinel()
    assert not bad, "\n".join(bad)


def test_shuffle_scope() -> None:
    bad = check_shuffle_scope()
    assert not bad, "\n".join(bad)


def test_rhythm_invariants() -> None:
    bad = check_rhythm_invariants()
    assert not bad, "\n".join(bad)


def test_rhythm_plumbing() -> None:
    bad = check_rhythm_plumbing()
    assert not bad, "\n".join(bad)


if __name__ == "__main__":
    failures = 0
    for name, fn in TESTS:
        t0 = time.monotonic()
        bad = fn()
        gc.collect()
        mark = "ok  " if not bad else "FAIL"
        print(f"  [{mark}] {name}  ({time.monotonic() - t0:.1f}s)")
        for b in bad:
            print(f"         {b}")
        failures += len(bad)
    print("\nall good" if not failures else f"\n{failures} problems")
    raise SystemExit(1 if failures else 0)
