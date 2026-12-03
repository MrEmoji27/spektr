"""JP LED Wall: a DJ pad grid, every pad lit in step with the beat, in whole-grid shapes."""

from __future__ import annotations

import numpy as np

from . import Ctx, empty, mode
from .jp import channel_levels, recede_index, stamp, stamp_meter

_UPPER, _LOWER, _FULL, _GHOST = ord("▀"), ord("▄"), ord("█"), ord("░")

ROWS, MAX_COLS, MIN_COLS = 8, 16, 4
MIN_W, MIN_H = 16, 6
TOP = 2
GAP = 0.18
LIT = 0.15

SLOW_S, FAST_S, RATE_S, DWELL_S = 8.0, 1.0, 4.0, 3.0
CALM, PEAK, LOUD, RISE, FALL = 0.1, 0.3, 0.16, 1.18, 0.6
RATE_PEAK, RATE_CALM = 1.2, 0.4
NO_TEMPO_BEAT_S = 0.5
BUILD_S = 8.0
BUILD_MAX_S = 12.0
BAR_CONFIDENT = 0.5

HEAT = {"calm": 0.45, "build": 0.65, "groove": 0.78, "peak": 0.95, "break": 0.35}
METER = {"calm": 0.6, "build": 0.7, "groove": 0.75, "peak": 0.75, "break": 0.0}
METER_ROWS = 5 / 8
METER_HEAT = (0.0, 0.3)
STROBE = 0.25
SHAPES = {
    "calm": ("ring", "diamond"),
    "build": ("rise", "frame", "ring", "wipe"),
    "groove": ("ring", "plus", "diamond", "x"),
    "peak": ("ring", "x", "checker", "diamond", "plus", "frame"),
    "break": (),
}
METER_ATTACK_S, METER_DECAY_S = 0.03, 0.18


def _layout(w: int, h: int) -> dict | None:
    """The pad grid on the screen: which pad each cell shows, and each pad's place in the grid.
    The top ``TOP`` cell rows are the deck's display and hold no pads."""
    ph, pw = 2 * (h - TOP), w
    rows = ROWS if ph >= ROWS * 3 + 1 else max(2, (ph - 1) // 3)
    pitch = (ph - 1) // rows
    gap = max(1, int(round(pitch * GAP)))
    size = pitch - gap
    cols = min(MAX_COLS, (pw - gap) // pitch)
    if cols < MIN_COLS or size < 1:
        return None
    oy = (ph - (rows * pitch - gap)) // 2
    ox = (pw - (cols * pitch - gap)) // 2
    pixel = np.full((ph, pw), -1, dtype=np.int32)
    for r in range(rows):
        for c in range(cols):
            y, x = oy + r * pitch, ox + c * pitch
            pixel[y:y + size, x:x + size] = r * cols + c
    top, bottom = pixel[0::2], pixel[1::2]

    def below(a: np.ndarray, empty_value) -> np.ndarray:
        return np.vstack([np.full((TOP, w), empty_value, dtype=a.dtype), a])

    rr, cc = np.mgrid[0:rows, 0:cols].astype(np.float32)
    dr = (rr - (rows - 1) / 2.0) / (rows / 2.0)
    dc = (cc - (cols - 1) / 2.0) / (cols / 2.0)
    return {
        "rows": rows, "cols": cols,
        "pad": below(np.where(top >= 0, top, bottom), -1),
        "full": below((top >= 0) & (bottom >= 0), False),
        "upper": below((top >= 0) & (bottom < 0), False),
        "lower": below((top < 0) & (bottom >= 0), False),
        "r": rr, "c": cc,
        "cheb": np.maximum(np.abs(dr), np.abs(dc)),
        "manh": (np.abs(dr) + np.abs(dc)) / 2.0,
        "diag": np.abs(np.abs(dr) - np.abs(dc)),
        "border": (rr == 0) | (rr == rows - 1) | (cc == 0) | (cc == cols - 1),
        "centre_r": np.abs(rr - (rows - 1) / 2.0) < 1.0,
        "centre_c": np.abs(cc - (cols - 1) / 2.0) < 1.0,
    }


def _band(dist: np.ndarray, steps: int) -> np.ndarray:
    return np.minimum(steps - 1, np.floor(dist * steps)).astype(np.int32)


def shape(kind: str, step: int, steps: int, lay: dict) -> np.ndarray:
    """Which pads a shape lights at this step of the beat: always one clean figure on the whole grid."""
    rows, cols = lay["rows"], lay["cols"]
    reach = lay["cheb"] * steps <= step + 1
    if kind == "ring":
        return _band(lay["cheb"], steps) == step
    if kind == "diamond":
        return _band(lay["manh"], steps) == step
    if kind == "frame":
        return _band(lay["cheb"], steps) == steps - 1 - step
    if kind == "plus":
        return (lay["centre_r"] | lay["centre_c"]) & reach
    if kind == "x":
        return (lay["diag"] <= 1.0 / rows) & reach
    if kind == "checker":
        return ((lay["r"] + lay["c"] + step) % 2) == 0
    if kind == "rise":
        up = rows - 1 - lay["r"]
        return (up >= step * rows / steps) & (up < (step + 1) * rows / steps)
    if kind == "wipe":
        lo, hi = step * cols / steps, (step + 1) * cols / steps
        return (lay["c"] >= lo) & (lay["c"] < hi)
    return np.zeros((rows, cols), dtype=bool)


def _state() -> dict:
    return {"slow": 0.0, "fast": 0.0, "hits": [], "section": "calm", "held": DWELL_S,
            "phase": 0.0, "beats": 0, "since": 1.0, "bar": 0, "last_bar_beat": -1,
            "kick": 0.0, "snare_age": 9.0, "hats": 0, "build_t": 0.0,
            "level": None, "peak": None}


def section_of(ctx: Ctx, st: dict) -> str:
    """Which part of the song the wall is in, from a slow level, a fast level and the onset rate."""
    dt = max(ctx.dt, 0.0)
    heard = 0.0 if ctx.silent else float(ctx.energy)
    st["slow"] += (heard - st["slow"]) * (1.0 - np.exp(-dt / SLOW_S))
    st["fast"] += (heard - st["fast"]) * (1.0 - np.exp(-dt / FAST_S))
    st["hits"] = [t for t in st["hits"] if t > ctx.t - RATE_S]
    if ctx.onsets:
        st["hits"].append(ctx.t)
    rate = len(st["hits"]) / RATE_S
    slow, fast = st["slow"], st["fast"]
    loud = max(slow, fast)
    if st["section"] in ("groove", "peak", "break") and slow > LOUD and fast < slow * FALL:
        want = "break"
    elif loud > CALM and fast > slow * RISE:
        want = "build"
    elif loud > PEAK and rate > RATE_PEAK:
        want = "peak"
    elif loud < CALM and rate < RATE_CALM:
        want = "calm"
    else:
        want = "groove"
    if want == "build" and st["section"] == "build" and st["build_t"] >= BUILD_MAX_S:
        want = "peak" if loud > PEAK else "groove"
        st["held"] = DWELL_S
    st["held"] += dt
    if want != st["section"] and st["held"] >= DWELL_S:
        st["section"], st["held"] = want, 0.0
    st["build_t"] = st["build_t"] + dt if st["section"] == "build" else 0.0
    return st["section"]


def clock(ctx: Ctx, st: dict) -> tuple[float, int, float]:
    """(phase through the beat, beat of the bar, seconds a beat): the beat clock, or the onsets without one."""
    dt = max(ctx.dt, 0.0)
    if ctx.tempo_bpm > 0.0:
        phase = float(ctx.beat_phase) % 1.0
        if phase < st["phase"] - 0.5:
            st["beats"] += 1
        st["phase"] = phase
        beat_s = 60.0 / ctx.tempo_bpm
    else:
        st["since"] += dt
        if ctx.onsets:
            st["beats"] += 1
            st["since"] = 0.0
        phase = min(1.0, st["since"] / NO_TEMPO_BEAT_S)
        beat_s = NO_TEMPO_BEAT_S
    if ctx.beat_in_bar is not None and ctx.bar_confidence >= BAR_CONFIDENT:
        bar_beat = int(ctx.beat_in_bar) % 4
    else:
        bar_beat = st["beats"] % 4
    if bar_beat == 0 and st["last_bar_beat"] != 0:
        st["bar"] += 1
    st["last_bar_beat"] = bar_beat
    return phase, bar_beat, beat_s


def _drums(ctx: Ctx, st: dict, beat_s: float) -> None:
    dt = max(ctx.dt, 0.0)
    st["kick"] *= float(np.exp(-dt / max(0.05, beat_s * 0.5)))
    st["snare_age"] += dt
    if not ctx.onsets:
        return
    drums = ctx.drums or {}
    which = max(("kick", "snare", "hat"), key=lambda k: float(drums.get(k, 0.0)))
    if which == "snare" and float(drums.get("snare", 0.0)) > 0.2:
        st["snare_age"] = 0.0
    elif which == "hat" and float(drums.get("hat", 0.0)) > 0.2:
        st["hats"] += 1
    else:
        st["kick"] = max(st["kick"], min(1.0, 0.5 + float(ctx.onset_strength)))


def _meter(ctx: Ctx, st: dict, lay: dict, scale: float) -> tuple[np.ndarray, np.ndarray]:
    rows, cols = lay["rows"], lay["cols"]
    want = np.clip(ctx.display_bands(cols) * scale, 0.0, 1.0)
    if st["level"] is None or len(st["level"]) != cols:
        st["level"], st["peak"] = want.copy(), want.copy()
    dt = max(ctx.dt, 0.0)
    up = 1.0 - np.exp(-dt / METER_ATTACK_S)
    down = 1.0 - np.exp(-dt / METER_DECAY_S)
    st["level"] += (want - st["level"]) * np.where(want > st["level"], up, down)
    st["peak"] = np.maximum(st["peak"] - dt * 0.6, st["level"])
    top = max(1, int(round(rows * METER_ROWS)))
    height = np.rint(st["level"] * top)
    peak = np.minimum(top - 1, np.rint(st["peak"] * top) - 1)
    up_from_floor = rows - 1 - lay["r"]
    bars = up_from_floor < height[None, :].repeat(rows, axis=0)
    tops = (up_from_floor == peak[None, :].repeat(rows, axis=0)) & (peak[None, :] >= 1)
    return bars, tops


def light(ctx: Ctx, st: dict, lay: dict) -> tuple[np.ndarray, np.ndarray, str]:
    """Every pad's glow and heat for this frame, all from the clock, the section and the drums."""
    rows, cols = lay["rows"], lay["cols"]
    glow = np.zeros((rows, cols), dtype=np.float32)
    heat = np.zeros((rows, cols), dtype=np.float32)

    def put(mask, g, h):
        g = np.broadcast_to(np.asarray(g, dtype=np.float32), glow.shape)
        h = np.broadcast_to(np.asarray(h, dtype=np.float32), glow.shape)
        win = mask & (g > glow)
        glow[win], heat[win] = g[win], h[win]

    section = section_of(ctx, st)
    phase, bar_beat, beat_s = clock(ctx, st)
    _drums(ctx, st, beat_s)
    if ctx.silent or ctx.energy < 0.005:
        lane = int(ctx.t * 4.0) % (rows + cols - 1)
        put((lay["r"] + lay["c"]).astype(np.int32) == lane, 0.6, 0.25)
        return glow, heat, section
    base = HEAT[section]
    if METER[section] > 0.0:
        bars, tops = _meter(ctx, st, lay, METER[section])
        lo, hi = METER_HEAT
        put(bars, 0.5, lo + (hi - lo) * (rows - 1 - lay["r"]) / max(1, rows - 1))
        put(tops, 0.55, hi + 0.1)
    if section == "build":
        grown = min(1.0, st["build_t"] / BUILD_S)
        riser = int(st["build_t"] / max(beat_s, 1e-3)) % rows
        put((rows - 1 - lay["r"]) == riser, 0.6, 0.5 + 0.4 * grown)
    if section == "break":
        put(lay["border"], 0.3 + 0.7 * min(1.0, 3.0 * float(ctx.energy)), base)
    steps = 8 if section == "build" and st["build_t"] > BUILD_S / 2 else 4
    step = min(steps - 1, int(phase * steps))
    pool = SHAPES[section]
    if pool:
        kind = pool[st["bar"] % len(pool)]
        put(shape(kind, step, steps, lay), (0.65 + 0.35 * st["kick"]) * (1.0 - 0.35 * phase), base)
    if st["snare_age"] < beat_s * 0.5 and section != "calm":
        put(shape("plus", 3, 4, lay), 0.95 * (1.0 - st["snare_age"] / (beat_s * 0.5)), min(1.0, base + 0.1))
    if st["hats"] and section != "calm":
        put(lay["border"] & (((lay["r"] + lay["c"]).astype(np.int32) + st["hats"]) % 2 == 0), 0.6, base * 0.85)
    if section == "peak" and bar_beat == 0 and phase < STROBE:
        put(np.ones((rows, cols), dtype=bool), 1.0, 1.0)
    return glow, heat, section


def _display(ctx: Ctx, codes, cidx, section: str) -> None:
    """The deck's display above the pads: the song's section, a clock, and the channel meters."""
    w = codes.shape[1]
    rec = recede_index(ctx.palette)
    hot = int(np.asarray(ctx.ramp(np.float32(0.85))))
    stamp(codes, cidx, 0, 0, section.upper(), hot)
    clock = f"{int(ctx.t) // 60:02d}:{int(ctx.t) % 60:02d}"
    stamp(codes, cidx, 0, w - len(clock), clock, rec)
    if w >= 24:
        lv, rv = channel_levels(ctx)
        stamp(codes, cidx, 1, 0, "L", rec)
        stamp_meter(ctx, codes, cidx, 1, 1, lv, 8)
        stamp(codes, cidx, 1, 10, "R", rec)
        stamp_meter(ctx, codes, cidx, 1, 11, rv, 8)


@mode("JP LED Wall", group="jp", after="JP Sequencer",
      blurb="a DJ pad grid: every pad lit in step with the beat, in whole-grid shapes that change with the song")
def jp_led_wall(ctx: Ctx):
    """A grid of square pads lit together on the beat, like a DJ controller's light show."""
    w, h = ctx.w, ctx.h
    if w < MIN_W or h < MIN_H:
        return empty(w, h)
    lay = ctx.scratch("led_wall_layout", lambda: _layout(w, h))
    if lay is None:
        return empty(w, h)
    st = ctx.scratch("led_wall", _state)
    glow, heat, section = light(ctx, st, lay)
    codes, cidx = empty(w, h)
    pad = lay["pad"]
    has = pad >= 0
    safe = np.where(has, pad, 0)
    g, hh = glow.ravel()[safe], heat.ravel()[safe]
    lit = has & (g >= LIT)
    ghost = has & ~lit & lay["full"]
    codes[lit & lay["full"]] = _FULL
    codes[lit & lay["upper"]] = _UPPER
    codes[lit & lay["lower"]] = _LOWER
    if lit.any():
        cidx[lit] = np.asarray(ctx.ramp(np.clip(hh[lit] * (0.55 + 0.45 * g[lit]), 0.0, 1.0)), dtype=np.int32)
    codes[ghost] = _GHOST
    cidx[ghost] = recede_index(ctx.palette)
    _display(ctx, codes, cidx, section)
    return codes, cidx
