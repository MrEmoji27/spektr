"""Waveform modes, drawn with braille sub-cells."""

from __future__ import annotations

import math

import numpy as np

from ..render import cell_max, pack_braille, pack_octant_bits
from . import Ctx, empty, hit_band_of, mode

_WAVE_SPAN_S = 0.085


def _stereo_mix(stereo: np.ndarray) -> np.ndarray | None:
    """Mono mix of a stereo buffer; ``None`` when the buffer is empty."""
    if stereo.ndim == 1:
        return stereo if stereo.size else None
    if stereo.size:
        return stereo.mean(axis=1)
    return None


def _stereo_channels(stereo: np.ndarray) -> tuple[np.ndarray, np.ndarray] | None:
    """The two channels of a stereo buffer; ``None`` when the buffer is empty."""
    if stereo.ndim == 1:
        return (stereo, stereo) if stereo.size else None
    if stereo.size:
        return stereo[:, 0], stereo[:, 1]
    return None


def _trace_dots(values: np.ndarray, dot_rows: int, dot_cols: int, gain: float = 1.0):
    """Sample a signal across the width and fill between consecutive points."""
    n = len(values)
    if n == 0:
        return np.zeros((dot_rows, dot_cols), dtype=bool), None

    pick = np.clip((np.arange(dot_cols) * n) // max(1, dot_cols), 0, n - 1)
    s = np.clip(values[pick] * gain, -1.0, 1.0)

    centre = (dot_rows - 1) / 2.0
    y = np.clip(np.rint(centre - s * centre).astype(np.int32), 0, dot_rows - 1)
    prev = np.empty_like(y)
    prev[0] = y[0]
    prev[1:] = y[:-1]

    lo = np.minimum(y, prev)[None, :]
    hi = np.maximum(y, prev)[None, :]
    rows = np.arange(dot_rows, dtype=np.int32)[:, None]
    dots = (rows >= lo) & (rows <= hi)

    heat = np.abs(rows - centre) / max(centre, 1.0)
    return dots, heat * dots


def _trace_hits(ctx: Ctx) -> tuple[float, float]:
    """For a trace: how much wider the kick throws it, and how much brighter snares, hats and a
    change make it. (1.0, 1.0) without hits, so the trace is the old one."""
    if ctx.hits is None:
        return 1.0, 1.0
    env = ctx.hit_env()
    st = ctx.scratch("trace_hits", lambda: {"change": -1e9})
    if ctx.changed():
        st["change"] = ctx.t
    flash = max(0.0, 1.0 - (ctx.t - st["change"]) / 0.25)
    return 1.0 + 0.35 * float(env[0]), 1.0 + 0.5 * float(max(env[3], env[4])) + flash


@mode("Wave", group="scope", blurb="smoothed waveform")
def wave(ctx: Ctx):
    gain, glow = _trace_hits(ctx)
    dots, heat = _trace_dots(ctx.wave, ctx.dot_rows, ctx.dot_cols, gain)
    codes = pack_braille(dots)
    if heat is not None and glow != 1.0:
        heat = np.minimum(heat * glow, 1.0)
    cidx = ctx.ramp(cell_max(heat)) if heat is not None else np.zeros_like(codes)
    return codes, cidx


def _scope(ctx: Ctx, octant: bool):
    """A real oscilloscope, with edge triggering."""
    mix = _stereo_mix(ctx.stereo)
    raw = mix if mix is not None else ctx.wave
    n = len(raw)
    if n < 8:
        return empty(ctx.w, ctx.h)

    span = n // 2
    search = raw[:span]
    rising = np.flatnonzero((search[:-1] <= 0.0) & (search[1:] > 0.0))
    if rising.size:
        start = int(rising[np.argmin(np.abs(rising - span // 2))])
    else:
        start = 0

    window = raw[start : start + span]
    gain, glow = _trace_hits(ctx)
    dots, heat = _trace_dots(window, ctx.dot_rows, ctx.dot_cols, gain)
    codes = pack_octant_bits(dots) if octant else pack_braille(dots)
    if glow != 1.0:
        heat = np.minimum(heat * glow, 1.0)
    cidx = ctx.ramp(cell_max(heat))
    return codes, cidx


@mode("Scope", group="scope",
      blurb="trigger-synced oscilloscope — the trace holds still")
def scope(ctx: Ctx):
    return _scope(ctx, octant=False)


@mode("Scope (o)", hidden=True, after="Scope", group="scope",
      blurb="the same trace as a continuous stroke — needs a terminal that draws Unicode 16 octants")
def scope_fine(ctx: Ctx):
    """Scope on octant cells."""
    return _scope(ctx, octant=True)


def _ecg(ctx: Ctx, octant: bool):
    """The waveform as history rather than as a snapshot."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 8 or dc < 8:
        return empty(ctx.w, ctx.h)

    hist = ctx.scratch(
        "ecg" if not octant else "ecg_fine", lambda: np.zeros((2, dc), dtype=np.float32)
    )

    mix = _stereo_mix(ctx.stereo)
    src = mix if mix is not None else ctx.wave
    src = np.asarray(src, dtype=np.float32)

    acc = ctx.scratch(
        "ecg_acc" if not octant else "ecg_acc_fine",
        lambda: {"v": 0.0, "elapsed": 0.0, "filled": 0},
    )
    acc["v"] += dc * 0.55 * max(ctx.dt, 0.0)
    acc["elapsed"] += max(ctx.dt, 0.0)
    step = int(min(dc, acc["v"]))
    acc["v"] -= step

    if step:
        span = acc["elapsed"]
        acc["elapsed"] = 0.0
        take = int(np.clip(src.size * (span / _WAVE_SPAN_S), 8, src.size)) if src.size else 0
        seg = src[-take:] if take else src

        if seg.size >= step * 2:
            starts = (np.arange(step, dtype=np.int64) * seg.size) // step
            hi = np.maximum.reduceat(seg, starts)
            lo = np.minimum.reduceat(seg, starts)
        else:
            v = float(seg[-1]) if seg.size else 0.0
            hi = np.full(step, v, dtype=np.float32)
            lo = hi

        hist[:, :-step] = hist[:, step:]
        hist[0, -step:] = hi
        hist[1, -step:] = lo
        acc["filled"] = min(dc, acc["filled"] + step)
        if ctx.hits is not None:
            # The kicks, written into the history as it scrolls: they run across the screen as
            # bright ticks, the way a heart monitor shows each beat. Only the kick, and only where it
            # lands: marking the bass band too, or the whole kick, lit nearly every column.
            marks = ctx.scratch("ecg_marks" if not octant else "ecg_marks_fine",
                                lambda: np.zeros(dc, dtype=np.float32))
            marks[:-step] = marks[step:]
            marks[-step:] = 0.0
            # The big hits, the ones every mode's effects fire on (react.py BIG_HIT): a bassline
            # lands in the low band too, so the low band alone marked a quarter of the history.
            if ctx.onsets:
                marks[-2:] = 0.5 + 0.5 * min(1.0, float(ctx.onset_strength))

    centre = (dr - 1) / 2.0
    top = np.clip(np.rint(centre - np.clip(hist[0] * 0.95, -1, 1) * centre), 0, dr - 1)
    bot = np.clip(np.rint(centre - np.clip(hist[1] * 0.95, -1, 1) * centre), 0, dr - 1)
    rows = np.arange(dr, dtype=np.float64)[:, None]
    dots = (rows >= top[None, :]) & (rows <= bot[None, :])

    filled = int(acc["filled"])
    if filled < dc:
        dots[:, : dc - filled] = False

    age = (np.arange(dc, dtype=np.float64) / max(1, dc - 1)) ** 2
    heat = (0.18 + 0.82 * age)[None, :] * dots
    if ctx.hits is not None:
        marks = ctx.scratch("ecg_marks" if not octant else "ecg_marks_fine",
                            lambda: np.zeros(dc, dtype=np.float32))
        heat = np.minimum(heat + (0.7 * marks)[None, :] * dots, 1.0)
    codes = pack_octant_bits(dots) if octant else pack_braille(dots)
    cidx = ctx.ramp(cell_max(heat))
    return codes, cidx


@mode("ECG", group="scope",
      blurb="scrolling trace, like a heart monitor")
def ecg(ctx: Ctx):
    return _ecg(ctx, octant=False)


@mode("ECG (o)", hidden=True, after="ECG", group="scope",
      blurb="the same scrolling trace, drawn solid — needs a terminal that draws Unicode 16 octants")
def ecg_fine(ctx: Ctx):
    """ECG on octant cells."""
    return _ecg(ctx, octant=True)


@mode("Strings", group="scope", blurb="plucked strings, bowed by their own band")
def strings(ctx: Ctx):
    """One vertical string per band, standing-wave bowed from its rest line."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 8 or dc < 12:
        return empty(ctx.w, ctx.h)

    n = int(min(16, max(3, ctx.w // 10)))
    lv = ctx.display_bands(n).astype(np.float64)

    y = np.arange(dr, dtype=np.float64) / max(1, dr - 1)
    harmonic = np.where(np.arange(n) % 2 == 1, 2.0, 1.0)
    shape = np.sin(np.pi * y[:, None] * harmonic[None, :])

    spacing = dc / n
    rest = (np.arange(n) + 0.5) * spacing
    swing = np.sin(ctx.t * (7.0 + np.arange(n) * 1.7) + np.arange(n) * 0.9)
    if ctx.hits is not None:
        # Each string is plucked by its own band's hits: the kick plucks the low strings, the hats
        # the high ones, and the pluck rings out over a quarter second.
        st = ctx.scratch("strings_pluck", lambda: np.zeros(n))
        st *= float(np.exp(-max(ctx.dt, 0.0) / 0.25))
        which = hit_band_of(n)
        for band, strength in ctx.fresh_hits():
            np.maximum(st, np.where(which == band, 0.4 + 0.6 * strength, 0.0), out=st)
        lv = np.minimum(1.0, lv + 0.6 * st)
    amp = lv * spacing * 0.42 * swing

    disp = shape * amp[None, :]
    x = np.clip(np.rint(rest[None, :] + disp), 0, dc - 1).astype(np.int32)

    rows = np.repeat(np.arange(dr, dtype=np.int32)[:, None], n, axis=1)
    dots = np.zeros((dr, dc), dtype=bool)
    heat = np.zeros((dr, dc), dtype=np.float64)
    dots[rows, x] = True
    heat[rows, x] = np.clip(np.abs(disp) / max(spacing * 0.42, 1e-6), 0.06, 1.0)

    fat = np.abs(disp) > spacing * 0.16
    if fat.any():
        x2 = np.clip(x + np.sign(disp).astype(np.int32), 0, dc - 1)
        dots[rows[fat], x2[fat]] = True
        heat[rows[fat], x2[fat]] = np.maximum(
            heat[rows[fat], x2[fat]], np.abs(disp[fat]) / max(spacing * 0.42, 1e-6) * 0.7
        )

    codes = pack_braille(dots)
    cidx = ctx.ramp(cell_max(np.clip(heat, 0.0, 1.0)))
    return codes, cidx


@mode("Helix", group="stereo", blurb="two strands rotating around a shared axis, split by true L/R phase")
def helix(ctx: Ctx):
    """A corkscrew, not a flat trace."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 10 or dc < 20:
        return empty(ctx.w, ctx.h)

    ch = _stereo_channels(ctx.stereo)
    if ch is not None:
        left = np.clip(ch[0], -1.0, 1.0).astype(np.float64)
        right = np.clip(ch[1], -1.0, 1.0).astype(np.float64)
        energy = float((left * left + right * right).mean()) * 0.5
        corr = float((left * right).mean())
        c = 0.0 if energy < 1e-8 else float(np.clip(corr / energy, -1.0, 1.0))
        measured = math.acos(c)
    else:
        measured = 0.0

    st = ctx.scratch("helix", lambda: {"phase": 0.0, "surge": 0.0})
    st["phase"] += (measured - st["phase"]) * min(1.0, ctx.dt / 0.25)

    # The hits (none in tests and with react "beat": then this is the old helix exactly). A kick
    # throws the strands wide, a bass note pushes the spin on, a change jumps half a turn.
    env = ctx.hit_env()
    kick = 0.30 * float(env[0])
    st["surge"] += 3.5 * float(env[1]) * ctx.dt
    if ctx.changed():
        st["surge"] += math.pi

    amp_l = 0.15 + 0.75 * float(ctx.bands_l.mean()) + kick
    amp_r = 0.15 + 0.75 * float(ctx.bands_r.mean()) + kick

    treble = ctx.range(0.6, 1.0)
    pitch = (2.6 + treble * 1.4) * 2 * math.pi / dc
    spin = ctx.t * 2.1 + st["surge"]

    cols = np.arange(dc, dtype=np.float64)
    theta = cols * pitch + spin
    centre = (dr - 1) / 2.0
    max_amp = centre * 0.92

    field = np.zeros((dr, dc), dtype=np.float64)
    rows = np.arange(dr, dtype=np.int32)[:, None]

    for theta_off, amp, base_bright in ((0.0, amp_l, 1.0), (st["phase"], amp_r, 0.85)):
        t = theta + theta_off
        depth = (np.cos(t) + 1.0) * 0.5
        y = centre - np.sin(t) * amp * max_amp
        yi = np.clip(np.rint(y).astype(np.int32), 0, dr - 1)
        prev = np.empty_like(yi)
        prev[0] = yi[0]
        prev[1:] = yi[:-1]
        lo = np.minimum(yi, prev)[None, :]
        hi = np.maximum(yi, prev)[None, :]
        on = (rows >= lo) & (rows <= hi)
        bright = (0.25 + 0.75 * depth) * base_bright
        np.maximum(field, np.where(on, bright[None, :], 0.0), out=field)

    sparkle = float(max(env[3], env[4]))
    if sparkle > 0.05:
        # Snares and hats: the near side of the strands glints.
        np.minimum(field * (1.0 + 0.5 * sparkle), 1.0, out=field)

    dots = field > 0.05
    codes = pack_braille(dots)
    cidx = ctx.ramp(cell_max(field))
    return codes, cidx


@mode("Gonio", group="stereo", blurb="stereo phase scope with phosphor trail")
def goniometer(ctx: Ctx):
    """Lissajous of L against R, rotated 45° so mono collapses to a vertical line and out-of-phase content spreads horizontally."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    field = ctx.scratch("gonio", lambda: np.zeros((dr, dc), dtype=np.float32))

    field *= float(np.exp(-ctx.dt / 0.14))

    ch = _stereo_channels(ctx.stereo)
    if ch is not None and not ctx.silent:
        left = np.clip(ch[0], -1.0, 1.0)
        right = np.clip(ch[1], -1.0, 1.0)
        x = (right - left) * 0.7071
        y = (right + left) * 0.7071

        cx, cy = (dc - 1) / 2.0, (dr - 1) / 2.0
        env = ctx.hit_env()
        # Round on any cell shape: a dot is dot_aspect times as tall as wide, so vertical offsets
        # shrink by it, and the radius fits both ways. At 2:1 cells (dot_aspect 1) as before.
        da = ctx.dot_aspect
        r = min(cx, cy * da) * 0.95 * (1.0 + 0.15 * float(env[0]))
        px = np.clip(np.rint(cx + x * r).astype(np.int32), 0, dc - 1)
        py = np.clip(np.rint(cy - y * (r / da)).astype(np.int32), 0, dr - 1)
        # Ink per second, not per frame: the decay above is dt-correct, so a fixed 0.6 a frame
        # gave the trail twice the ink at 120 fps and half when eco drops to 30. (The brightness
        # moved less than that, the trail saturates: see the code note.)
        # At 60 fps the factor is exactly 1.0 and the picture is the 0.6.0 one, bit for bit.
        np.add.at(field, (py, px), 0.6 * min(3.0, ctx.dt * 60.0) * (1.0 + 0.2 * float(env.sum())))
        # Decay keeps the field in [0, 1]; only the dots just inked can pass 1.
        field[py, px] = np.minimum(field[py, px], 1.0)

    dots = field > 0.06
    codes = pack_braille(dots)
    cidx = ctx.ramp(np.sqrt(cell_max(field)))
    return codes, cidx


