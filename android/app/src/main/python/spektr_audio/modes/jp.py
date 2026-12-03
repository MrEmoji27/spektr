"""The JP family — one bar graph, three machines around it."""

from __future__ import annotations

import numpy as np

from ..render import SPACE, cell_max, pack_braille
from . import (
    Ctx,
    band_columns,
    bg_contrast,
    empty,
    mode,
)
from . import (
    polar_grid as _polar,
)

_LED = ord("▆")
_PEAK = ord("▂")
_TRAIL = ord("▁")
_OFF = ord("·")

_LIT_FLOOR = 0.22

_QUIET = 0.03

_RECEDE_CONTRAST = 2.2

_KW_WAVES = 2

_RING_SEGS = 12

_FALL_MAX = 512

_FALL_GRAVITY = 26.0

_CAP_MELT = 1.5

_CAP_MAX = 0.12

_CAP_LIFE_S = 0.7

_PEAK_HOLD_S = 0.45
_PEAK_GRAVITY = 3.0

_RING_FLASH_S = 0.12

_DRIFT_FEED = 2.6

_DRIFT_DRAIN_LIN = 0.9
_DRIFT_DRAIN_SQ = 0.3

_DRIFT_SPILL_REST = 0.2

_DRIFT_HOLD = 0.6

_DRIFT_TRIGGER = 0.5
_DRIFT_ARMED_S = 0.3

_DRIFT_POUR_S = 0.18

_DRIFT_SETTLE_S = 0.08

_DRIFT_FLASH_TAU = 0.12

_STACK_FALL_S = 0.6
_STACK_SPAWN_S = 0.08
_STACK_SHED_S = 0.9

#: The printed strips a panel wears: a display row above the ladder (and a clear row under it),
#: and the scale's tick ruler and labels under it.
_PANEL_HEAD = 2
_PANEL_FOOT = 2
_PANEL_MIN_H = 8

#: The scale printed under a graphic equalizer's bars.
_FREQ_LABELS = ("63", "125", "250", "500", "1k", "2k", "4k", "8k", "16k")

#: Bulbs in each of the two channel meters on the display strip.
_CHANNEL_BULBS = 5


def _drift_rest(levels: np.ndarray) -> np.ndarray:
    """The height a Drift pile settles at under a steady level."""
    a, b, f = _DRIFT_DRAIN_LIN, _DRIFT_DRAIN_SQ, _DRIFT_FEED
    lv = np.asarray(levels, dtype=np.float64)
    if b <= 0.0:
        rest = f * lv * lv / a
    else:
        rest = (np.sqrt(a * a + 4.0 * b * f * lv * lv) - a) / (2.0 * b)
    return np.minimum(rest, 0.98)


def recede_index(palette) -> int:
    """The ramp index an unlit element should be drawn in, measured."""
    return int(np.argmin(np.abs(bg_contrast(palette) - _RECEDE_CONTRAST)))


def bulb_rows(rows: int) -> np.ndarray:
    """Which of ``rows`` rows carry bulbs: the bottom one and every other up."""
    return ((rows - 1) - np.arange(rows)) % 2 == 0


def bulb_count(rows: int) -> int:
    """How many bulbs a column of ``rows`` rows holds."""
    return (rows + 1) // 2


def bulb_row_index(rows: int) -> np.ndarray:
    """Screen row of each bulb, counting bulb 0 as the bottom one."""
    return rows - 1 - 2 * np.arange(bulb_count(rows))


def bulb_thresholds(rows: int) -> np.ndarray:
    """The level each bulb lights above, bottom bulb first."""
    return np.maximum(2 * np.arange(bulb_count(rows)) / rows, _QUIET)


def crest_bulb(levels: np.ndarray, rows: int) -> np.ndarray:
    """Index of the topmost lit bulb for each level, or -1 for none."""
    thresh = bulb_thresholds(rows)
    return (np.asarray(levels)[:, None] > thresh[None, :]).sum(axis=1).astype(np.int32) - 1


def zone(up):
    """Where on the ramp a bulb sits, from how far up its ladder it is (0..1)."""
    up = np.asarray(up, dtype=np.float32)
    return np.select(
        [up >= np.float32(0.8), up >= np.float32(0.55)],
        [np.float32(0.9) + (up - np.float32(0.8)) * np.float32(0.5),
         np.float32(0.6) + (up - np.float32(0.55)) * np.float32(0.4)],
        np.float32(_LIT_FLOOR) + up * np.float32(0.3),
    ).astype(np.float32)


def ladder_colours(ctx: Ctx, rows: int) -> np.ndarray:
    """Ramp index of each screen row of a ladder: hot at the top, in zones."""
    return ctx.ramp(zone(np.linspace(1.0, 0.0, rows)))


def panel_rows(h: int) -> tuple[int, int, int]:
    """``(head, rows, foot)``: the display strip above a ladder, the ladder's own rows, and the
    scale under it. A screen too short for printed text is all ladder."""
    if h < _PANEL_MIN_H:
        return 0, h, 0
    return _PANEL_HEAD, h - _PANEL_HEAD - _PANEL_FOOT, _PANEL_FOOT


def stamp(codes, cidx, row: int, col: int, s: str, colour: int) -> None:
    """Write ``s`` into a frame at ``row``, ``col``, clipped to the frame."""
    h, w = codes.shape
    if not 0 <= row < h:
        return
    for i, ch in enumerate(s):
        c = col + i
        if 0 <= c < w and ch != " ":
            codes[row, c] = ord(ch)
            cidx[row, c] = colour


def channel_levels(ctx: Ctx) -> tuple[float, float]:
    """How loud each side is, 0..1: the mean of its own spectrum."""
    if ctx.silent:
        return 0.0, 0.0
    left = float(np.mean(np.asarray(ctx.bands_l, dtype=np.float32)))
    right = float(np.mean(np.asarray(ctx.bands_r, dtype=np.float32)))
    return min(1.0, max(0.0, left * 2.0)), min(1.0, max(0.0, right * 2.0))


def stamp_meter(ctx: Ctx, codes, cidx, row: int, col: int, level: float, n: int) -> None:
    """A horizontal meter of ``n`` bulbs, in the ladder's zones, low at its left end."""
    if not 0 <= row < codes.shape[0]:
        return
    ladder = np.asarray(ladder_colours(ctx, n), dtype=np.int32)[::-1]
    lit = int(round(min(1.0, max(0.0, level)) * n))
    rec = recede_index(ctx.palette)
    for i in range(n):
        c = col + i
        if 0 <= c < codes.shape[1]:
            codes[row, c] = _LED if i < lit else _OFF
            cidx[row, c] = int(ladder[i]) if i < lit else rec


def panel_display(ctx: Ctx, codes, cidx, row: int, word: str) -> None:
    """The deck's display above the ladder: the mode word, a clock, and the channel meters."""
    w = codes.shape[1]
    rec = recede_index(ctx.palette)
    value = int(np.asarray(ctx.ramp(np.float32(0.8))))
    stamp(codes, cidx, row, 0, word, rec)

    left, right = channel_levels(ctx)
    meter = _CHANNEL_BULBS
    block = meter + 1
    span = block * 2 + 1
    if w >= len(word) + span + 3:
        x = w - span
        stamp(codes, cidx, row, x, "L", rec)
        stamp_meter(ctx, codes, cidx, row, x + 1, left, meter)
        stamp(codes, cidx, row, x + block + 1, "R", rec)
        stamp_meter(ctx, codes, cidx, row, x + block + 2, right, meter)
        clock = f"{int(ctx.t) // 60:02d}:{int(ctx.t) % 60:02d}"
        cx = (w - len(clock)) // 2
        if cx > len(word) + 1 and cx + len(clock) < x - 2:
            stamp(codes, cidx, row, cx, clock, value)
    elif w >= len(word) + 4:
        hot_l = int(np.asarray(ctx.ramp(np.float32(0.45 + 0.55 * left))))
        hot_r = int(np.asarray(ctx.ramp(np.float32(0.45 + 0.55 * right))))
        stamp(codes, cidx, row, w - 3, "L", hot_l)
        stamp(codes, cidx, row, w - 1, "R", hot_r)


def panel_scale(ctx: Ctx, codes, cidx, row: int, active: np.ndarray) -> None:
    """The printed frequency scale under the bars: a ruled line with a tick under each label,
    then the labels themselves."""
    cols = np.flatnonzero(active)
    if cols.size < 2 or not 0 <= row < codes.shape[0]:
        return
    w = codes.shape[1]
    lo, hi = int(cols[0]), int(cols[-1])
    span = hi - lo
    if span >= 56:
        names = _FREQ_LABELS
    elif span >= 28:
        names = _FREQ_LABELS[::2]
    else:
        names = _FREQ_LABELS[::4]
    rec = recede_index(ctx.palette)
    ticks = [lo + int(round(span * i / max(1, len(names) - 1))) for i in range(len(names))]
    ruler = row - 1
    if 0 <= ruler < codes.shape[0]:
        codes[ruler, lo:hi + 1] = ord("─")
        cidx[ruler, lo:hi + 1] = rec
        for at in ticks:
            codes[ruler, at] = ord("┴")
            cidx[ruler, at] = rec
    for name, at in zip(names, ticks):
        start = min(max(0, at - (len(name) - 1) // 2), max(0, w - len(name)))
        stamp(codes, cidx, row, start, name, rec)


def bar_panel(ctx: Ctx, rows: int, levels: np.ndarray, active: np.ndarray,
              heat: np.ndarray | None = None, unlit: bool = True):
    """The ladder itself — ``(codes, cidx)`` of shape ``(rows, ctx.w)``."""
    w = ctx.w
    on_row = bulb_rows(rows)
    panel = on_row[:, None] & active[None, :]

    k = np.maximum(rows - 1 - np.arange(rows), 0) // 2
    thresh = bulb_thresholds(rows)[np.minimum(k, bulb_count(rows) - 1)][:, None]
    lit = panel & (levels[None, :] > thresh)

    if heat is None:
        hot = np.repeat(ladder_colours(ctx, rows)[:, None], w, axis=1)
    else:
        up = zone(np.linspace(1.0, 0.0, rows))
        hot = ctx.ramp(up[:, None] * heat[None, :])

    off = _OFF if unlit else SPACE
    codes = np.where(lit, _LED, np.where(panel, off, SPACE)).astype(np.int32)
    cidx = np.where(lit, hot, recede_index(ctx.palette)).astype(np.int32)
    return codes, cidx


def peak_bulbs(ctx: Ctx, codes, cidx, peaks: np.ndarray, levels: np.ndarray,
               rows: int) -> None:
    """Mark the bulb the peak is holding at, one weight under a lit bulb."""
    on_row = bulb_rows(rows)
    r = rows - 1 - np.floor(np.clip(peaks, 0.0, 0.999) * rows).astype(np.int32)
    r = np.where(on_row[r], r, r + 1)
    above = (rows - 1 - r) // 2 > crest_bulb(levels, rows) + 1
    cols = np.flatnonzero((peaks > _QUIET) & above)
    if cols.size == 0:
        return
    rr = r[cols]
    free = codes[rr, cols] == _OFF
    rr, cols = rr[free], cols[free]
    codes[rr, cols] = _PEAK
    cidx[rr, cols] = ladder_colours(ctx, rows)[rr]


def _jp_bars_advance(ctx: Ctx, rows: int | None = None) -> dict:
    """One frame of JP Bars' meter: the levels, the peak lamps held and dropping, the bulbs that
    peel off the bars and rise (the roll). The glyphs and the tablet's GPU both draw from this.
    ``rows``: the ladder's height; the terminal leaves room for its printed strips, the tablet's
    GPU draws the ladder the whole height, as before (its shader has no strips)."""
    rows, w = (ctx.h if rows is None else rows), ctx.w
    n = ctx.n_display
    col_band, active = band_columns(w, n)
    lv = ctx.display_bands(n)
    levels = np.where(active, lv[col_band], 0.0)

    nb = bulb_count(rows)
    st = ctx.scratch("jp_roll", lambda: {
        "roll": np.zeros((nb, n), dtype=np.float32),
        "was": np.full(n, -1, dtype=np.int32),
        "lv": np.zeros(n, dtype=np.float32),
        "acc": 0.0,
        "pk": np.zeros(n, dtype=np.float32),
        "pv": np.zeros(n, dtype=np.float32),
        "hold": np.zeros(n, dtype=np.float32),
    })
    if st["roll"].shape != (nb, n) or st["pk"].shape != (n,):
        st["roll"] = np.zeros((nb, n), dtype=np.float32)
        st["was"] = np.full(n, -1, dtype=np.int32)
        st["lv"] = np.zeros(n, dtype=np.float32)
        st["pk"] = np.zeros(n, dtype=np.float32)
        st["pv"] = np.zeros(n, dtype=np.float32)
        st["hold"] = np.zeros(n, dtype=np.float32)
    roll = st["roll"]

    step = np.float32(max(ctx.dt, 0.0))
    pk, pv, hold = st["pk"], st["pv"], st["hold"]
    lvf = lv.astype(np.float32)
    up = lvf >= pk
    pk[up], pv[up], hold[up] = lvf[up], 0.0, np.float32(_PEAK_HOLD_S)
    hold[~up] -= step
    free = ~up & (hold <= 0.0)
    pv[free] += np.float32(_PEAK_GRAVITY) * step
    pk[free] -= pv[free] * step
    np.maximum(pk, lvf, out=pk)
    peaks = np.where(active, pk[col_band], 0.0)

    st["acc"] += (nb / 2.2) * ctx.dt
    shift = min(int(st["acc"]), nb)
    if shift:
        st["acc"] -= shift
        roll[shift:] = roll[:nb - shift]
        roll[:shift] = 0.0
    roll *= np.float32(np.exp(-max(ctx.dt, 0.0) / 0.9))

    crest = np.clip(crest_bulb(lv, rows), -1, nb - 1)
    kk = np.arange(nb, dtype=np.int32)[:, None]
    released = (kk <= st["was"][None, :]) & (kk > crest[None, :])
    np.maximum(roll, released * st["lv"][None, :], out=roll)
    st["was"] = crest
    st["lv"] = lv.astype(np.float32)

    return {"rows": rows, "n": n, "nb": nb, "col_band": col_band, "active": active, "lv": lv,
            "levels": levels, "peaks": peaks, "roll": roll}


#: The LED panel on a GPU (``jp_bars_gpu``, ``jp_drift_gpu``): what each bulb of each column shows.
LED_OFF, LED_LIT, LED_LAMP, LED_NONE = 0, 1, 2, 255

#: Most bulbs a column may have on the GPU (its colour table's size).
LED_MAX_BULBS = 40

#: Floats in an LED panel frame: the head (8), then a colour a bulb.
LED_GPU_FLOATS = 8 + LED_MAX_BULBS


def _led_frame(ctx: Ctx, m: dict, grid: np.ndarray, key: str):
    """Pack an LED panel for the GPU. ``grid`` is (bulbs, bands) of ``LED_*``; it is spread over
    the columns (gutters ``LED_NONE``) and kept as the frame's bytes, bulb 0 (the bottom) first.
    Floats: grid width, rows, bulbs, the unlit bulb's colour, 0s; then each bulb's lit colour
    (its row's zone on the ramp). ``None`` when the panel is too tall for the table."""
    rows, nb, col_band, active = m["rows"], m["nb"], m["col_band"], m["active"]
    if nb > LED_MAX_BULBS or rows < 2:
        return None
    cells = grid[:, col_band].astype(np.uint8)
    cells[:, ~active] = LED_NONE
    st = ctx.scratch(key, dict)
    st["gpu_bytes"] = np.ascontiguousarray(cells).tobytes()
    out = np.zeros(LED_GPU_FLOATS, dtype=np.float64)
    out[:4] = (ctx.w, rows, nb, recede_index(ctx.palette))
    out[8:8 + nb] = ladder_colours(ctx, rows)[bulb_row_index(rows)]
    return out.astype(np.float32)


def jp_bars_gpu(ctx: Ctx):
    """JP Bars for a GPU (the Android app): the meter advanced exactly as for the glyphs, then each
    bulb's state (``LED_*``) for the shader, which draws real lamps at the screen's own detail. The
    bars lit, the peak lamps, the bulbs rising off: in that order, as the glyphs lay them."""
    m = _jp_bars_advance(ctx)
    rows, lv = m["rows"], m["lv"]
    crest = crest_bulb(lv, rows)
    grid = np.where(lv[None, :] > bulb_thresholds(rows)[:, None], LED_LIT, LED_OFF).astype(np.int32)
    # The peak lamps, where peak_bulbs puts them: snapped to a bulb row, above the crest.
    pk = ctx.scratch("jp_roll", dict)["pk"]
    r = rows - 1 - np.floor(np.clip(pk, 0.0, 0.999) * rows).astype(np.int32)
    r = np.where(bulb_rows(rows)[r], r, r + 1)
    k = (rows - 1 - r) // 2
    show = (pk > _QUIET) & (k > crest + 1)
    bands = np.flatnonzero(show)
    grid[k[bands], bands] = LED_LAMP
    ghost = (m["roll"] > 0.25) & (grid == LED_OFF)
    grid[ghost] = LED_LIT
    return _led_frame(ctx, m, grid, "jp_bars_gpu")


def jp_bars_gpu_bytes(ctx: Ctx, town: bool) -> bytes:
    """After ``jp_bars_gpu``: each column's bulbs, a byte each."""
    st = ctx.state.get(("jp_bars_gpu", ctx.w, ctx.h))
    return b"" if st is None else st.get("gpu_bytes", b"")


def jp_drift_gpu(ctx: Ctx):
    """JP Drift for a GPU: the meter advanced exactly as for the glyphs, then each bulb's state for
    the shader. The bars lit, the caps (lamps) melting on them, the bulbs falling."""
    m = _jp_drift_advance(ctx)
    rows, nb, lv, crest, cap = m["rows"], m["nb"], m["lv"], m["crest"], m["cap"]
    grid = np.where(lv[None, :] > bulb_thresholds(rows)[:, None], LED_LIT, LED_OFF).astype(np.int32)
    kk = np.arange(nb, dtype=np.int32)[:, None]
    base = crest + 1
    depth = np.rint(cap).astype(np.int32)
    capped = (kk >= base[None, :]) & (kk < (base + depth)[None, :]) & (grid == LED_OFF)
    grid[capped] = LED_LAMP
    y, band = m["y"], m["band"]
    flying = np.flatnonzero(y >= 0.0)
    if flying.size:
        rb = np.clip(np.rint(y[flying]).astype(np.int32), 0, nb - 1)
        fb = band[flying]
        hit = grid[rb, fb] == LED_OFF
        grid[rb[hit], fb[hit]] = LED_LIT
    return _led_frame(ctx, m, grid, "jp_drift_gpu")


def jp_drift_gpu_bytes(ctx: Ctx, town: bool) -> bytes:
    """After ``jp_drift_gpu``: each column's bulbs, a byte each."""
    st = ctx.state.get(("jp_drift_gpu", ctx.w, ctx.h))
    return b"" if st is None else st.get("gpu_bytes", b"")


def _panel_frame(ctx: Ctx, head: int, rows: int, sub_c, sub_x):
    """Put a ladder's picture on the screen, with the deck's display above it and its scale under
    it. The strips are left off a screen too short to hold them."""
    rec = recede_index(ctx.palette)
    codes = np.full((ctx.h, ctx.w), SPACE, dtype=np.int32)
    cidx = np.full((ctx.h, ctx.w), rec, dtype=np.int32)
    codes[head:head + rows] = sub_c
    cidx[head:head + rows] = sub_x
    return codes, cidx


@mode("JP Bars", group="jp",
      blurb="a segmented LED meter whose bars peel off and rise, with peak lamps that hold and drop")
def jp_bars(ctx: Ctx):
    """The meter, blended with the note roll out of ``Keys``."""
    m = _jp_bars_advance(ctx, panel_rows(ctx.h)[1])
    rows, col_band, active = m["rows"], m["col_band"], m["active"]
    levels, peaks, roll = m["levels"], m["peaks"], m["roll"]
    head, _, _ = panel_rows(ctx.h)
    codes, cidx = bar_panel(ctx, rows, levels, active)
    peak_bulbs(ctx, codes, cidx, peaks, levels, rows)

    rws = bulb_row_index(rows)
    ghost = np.where(active[None, :], roll[:, col_band], np.float32(0.0))
    sub_c, sub_x = codes[rws], cidx[rws]
    show = (ghost > 0.25) & (sub_c == _OFF)
    sub_c[show] = _LED
    sub_x[show] = np.broadcast_to(ladder_colours(ctx, rows)[rws][:, None], show.shape)[show]
    codes[rws], cidx[rws] = sub_c, sub_x

    codes, cidx = _panel_frame(ctx, head, rows, codes, cidx)
    if head:
        panel_display(ctx, codes, cidx, 0, "SPECTRUM")
    if head + rows < ctx.h:
        panel_scale(ctx, codes, cidx, ctx.h - 1, active)
    return codes, cidx


def _jp_drift_advance(ctx: Ctx, rows: int | None = None) -> dict:
    """One frame of JP Drift's meter: the levels, the bulbs breaking off and falling, the caps
    they land in, melting. The glyphs and the tablet's GPU both draw from this."""
    rows, w = (ctx.h if rows is None else rows), ctx.w
    n = ctx.n_display
    col_band, active = band_columns(w, n)
    lv = ctx.display_bands(n)
    levels = np.where(active, lv[col_band], 0.0)
    nb = bulb_count(rows)

    st = ctx.scratch("jp_fall", lambda: {
        "y": np.full(_FALL_MAX, -1.0, dtype=np.float32),
        "v": np.zeros(_FALL_MAX, dtype=np.float32),
        "band": np.zeros(_FALL_MAX, dtype=np.int32),
        "cap": np.zeros(n, dtype=np.float32),
        "was": np.full(n, -1, dtype=np.int32),
    })
    if st["cap"].shape != (n,):
        st["cap"] = np.zeros(n, dtype=np.float32)
        st["was"] = np.full(n, -1, dtype=np.int32)
        st["y"][:] = -1.0

    dt = max(ctx.dt, 0.0)
    y, v, band, cap = st["y"], st["v"], st["band"], st["cap"]
    crest = np.clip(crest_bulb(lv, rows), -1, nb - 1)

    was = st["was"].copy()
    lost = np.maximum(was - crest, 0)
    st["was"] = crest
    starts = [was[b] - np.arange(k, dtype=np.float32) for b, k in enumerate(lost) if k]
    cols = [np.full(k, b, dtype=np.int32) for b, k in enumerate(lost) if k]
    if ctx.onsets:
        peak = np.clip(crest_bulb(ctx.display_peaks(n), rows), -1, nb - 1)
        knocked = np.flatnonzero(peak > crest + 1)
        if knocked.size:
            starts.append(peak[knocked].astype(np.float32))
            cols.append(knocked.astype(np.int32))
    free = np.flatnonzero(y < 0.0)
    if free.size and starts:
        start = np.concatenate(starts)
        col = np.concatenate(cols)
        take = min(free.size, start.size)
        slot = free[:take]
        y[slot] = start[:take]
        v[slot] = 0.0
        band[slot] = col[:take]

    live = y >= 0.0
    if live.any():
        v[live] -= _FALL_GRAVITY * dt
        y[live] += v[live] * dt
        top = (crest + 1).astype(np.float32) + cap
        landed = live & (y <= top[band])
        if landed.any():
            np.add.at(cap, band[landed], 1.0)
            y[landed] = -1.0
            v[landed] = 0.0

    cap *= np.float32(np.exp(-dt / _CAP_LIFE_S))
    cap -= np.float32(dt * _CAP_MELT)
    np.maximum(cap, 0.0, out=cap)
    np.minimum(cap, max(1.0, nb * _CAP_MAX), out=cap)
    cap[crest < 0] = 0.0

    return {"rows": rows, "n": n, "nb": nb, "col_band": col_band, "active": active, "lv": lv,
            "levels": levels, "crest": crest, "cap": cap, "y": y, "band": band}


@mode("JP Drift", group="jp",
      blurb="the meter shedding bulbs: they break off and fall, landing on the bars in a cap that melts")
def jp_drift(ctx: Ctx):
    """The meter, blended with the rain out of ``Rain``."""
    m = _jp_drift_advance(ctx, panel_rows(ctx.h)[1])
    rows, nb, col_band, active = m["rows"], m["nb"], m["col_band"], m["active"]
    levels, crest, cap, y, band = m["levels"], m["crest"], m["cap"], m["y"], m["band"]
    head, _, _ = panel_rows(ctx.h)
    codes, cidx = bar_panel(ctx, rows, levels, active)
    rws = bulb_row_index(rows)
    sub_c, sub_x = codes[rws], cidx[rws]
    ladder = ladder_colours(ctx, rows)[rws]

    depth = np.rint(cap).astype(np.int32)[col_band]
    base = (crest + 1)[col_band]
    kk = np.arange(nb, dtype=np.int32)[:, None]
    capped = (kk >= base[None, :]) & (kk < (base + depth)[None, :]) \
        & active[None, :] & (sub_c == _OFF)
    sub_c[capped] = _PEAK
    sub_x[capped] = np.broadcast_to(ladder[:, None], capped.shape)[capped]

    flying = np.flatnonzero(y >= 0.0)
    if flying.size:
        rb = np.clip(np.rint(y[flying]).astype(np.int32), 0, nb - 1)
        for b, bulb in zip(band[flying], rb):
            cols_b = np.flatnonzero(col_band == b)
            if cols_b.size:
                hit = sub_c[bulb, cols_b] == _OFF
                sub_c[bulb, cols_b[hit]] = _LED
                sub_x[bulb, cols_b[hit]] = ladder[bulb]

    codes[rws], cidx[rws] = sub_c, sub_x
    codes, cidx = _panel_frame(ctx, head, rows, codes, cidx)
    if head:
        panel_display(ctx, codes, cidx, 0, "LEVEL")
    if head + rows < ctx.h:
        panel_scale(ctx, codes, cidx, ctx.h - 1, active)
    return codes, cidx


@mode("JP Stack", group="jp", after="JP Drift",
      blurb="the meter standing on the floor, its bars built by bulbs that drop in from the top like Tetris")
def jp_stack(ctx: Ctx):
    """The meter, grown a bulb at a time by pieces that fall from the top and stack."""
    rows, w = panel_rows(ctx.h)[1], ctx.w
    n = ctx.n_display
    col_band, active = band_columns(w, n)
    lv = ctx.display_bands(n)
    nb = bulb_count(rows)

    st = ctx.scratch("jp_stack", lambda: {
        "y": np.full(_FALL_MAX, -1.0, dtype=np.float32),
        "v": np.zeros(_FALL_MAX, dtype=np.float32),
        "band": np.zeros(_FALL_MAX, dtype=np.int32),
        "stack": np.zeros(n, dtype=np.int32),
        "cool": np.zeros(n, dtype=np.float32),
        "shed": np.zeros(n, dtype=np.float32),
        "pk": np.zeros(n, dtype=np.float32),
        "pv": np.zeros(n, dtype=np.float32),
        "hold": np.zeros(n, dtype=np.float32),
        "nb": nb,
    })
    if st["stack"].shape != (n,) or st["nb"] != nb:
        st.update(stack=np.zeros(n, dtype=np.int32), cool=np.zeros(n, dtype=np.float32),
                  shed=np.zeros(n, dtype=np.float32), pk=np.zeros(n, dtype=np.float32),
                  pv=np.zeros(n, dtype=np.float32), hold=np.zeros(n, dtype=np.float32), nb=nb)
        st["y"][:] = -1.0

    dt = max(ctx.dt, 0.0)
    y, v, band = st["y"], st["v"], st["band"]
    stack, cool, shed = st["stack"], st["cool"], st["shed"]
    target = np.clip(crest_bulb(lv, rows) + 1, 0, nb)

    step = np.float32(dt)
    pk, pv, hold = st["pk"], st["pv"], st["hold"]
    lvf = lv.astype(np.float32)
    up = lvf >= pk
    pk[up], pv[up], hold[up] = lvf[up], 0.0, np.float32(_PEAK_HOLD_S)
    hold[~up] -= step
    falling = ~up & (hold <= 0.0)
    pv[falling] += np.float32(_PEAK_GRAVITY) * step
    pk[falling] -= pv[falling] * step
    np.maximum(pk, lvf, out=pk)

    live = y >= 0.0
    if live.any():
        v[live] -= np.float32(2.0 * nb / _STACK_FALL_S ** 2) * dt
        y[live] += v[live] * dt
        landed = live & (y <= stack[band])
        if landed.any():
            np.add.at(stack, band[landed], 1)
            y[landed] = -1.0
            v[landed] = 0.0
    inflight = np.bincount(band[y >= 0.0], minlength=n)

    cool -= np.float32(dt)
    want = np.flatnonzero((target > stack + inflight) & (cool <= 0.0))
    free = np.flatnonzero(y < 0.0)
    take = min(want.size, free.size)
    if take:
        slot, col = free[:take], want[:take]
        y[slot] = np.float32(nb)
        v[slot] = 0.0
        band[slot] = col
        cool[col] = _STACK_SPAWN_S

    over = stack > target
    shed[over] += np.float32(nb / _STACK_SHED_S * dt)
    shed[~over] = 0.0
    drop = np.floor(shed).astype(np.int32)
    stack[over] = np.maximum(target, stack - drop)[over]
    shed -= drop

    full = np.ones(w, dtype=np.float32)
    codes, cidx = bar_panel(ctx, rows, full, active)
    panel = bulb_rows(rows)[:, None] & active[None, :]
    k = np.maximum(rows - 1 - np.arange(rows), 0) // 2
    lit = panel & (k[:, None] < stack[col_band][None, :])
    recede = recede_index(ctx.palette)
    codes = np.where(lit, _LED, np.where(panel, _OFF, SPACE)).astype(np.int32)
    cidx = np.where(lit, cidx, recede).astype(np.int32)
    ladder = ladder_colours(ctx, rows)
    rws = bulb_row_index(rows)

    flying = np.flatnonzero(y >= 0.0)
    if flying.size:
        for b, bulb in zip(band[flying], np.clip(np.floor(y[flying]).astype(np.int32), 0, nb - 1)):
            cols_b = np.flatnonzero((col_band == b) & active)
            hit = cols_b[codes[rws[bulb], cols_b] != _LED]
            codes[rws[bulb], hit] = _LED
            cidx[rws[bulb], hit] = ladder[rws[bulb]]

    on_row = bulb_rows(rows)
    r = rows - 1 - np.floor(np.clip(pk, 0.0, 0.999) * rows).astype(np.int32)
    r = np.where(on_row[r], r, r + 1)
    r_col = r[col_band]
    k_col = (rows - 1 - r_col) // 2
    show = active & (pk[col_band] > _QUIET) & (k_col > stack[col_band] + 1) \
        & (codes[r_col, np.arange(w)] == _OFF)
    cols = np.flatnonzero(show)
    codes[r_col[cols], cols] = _PEAK
    cidx[r_col[cols], cols] = ladder[r_col[cols]]

    head, _, _ = panel_rows(ctx.h)
    codes, cidx = _panel_frame(ctx, head, rows, codes, cidx)
    if head:
        panel_display(ctx, codes, cidx, 0, "STACK")
    if head + rows < ctx.h:
        panel_scale(ctx, codes, cidx, ctx.h - 1, active)
    return codes, cidx


def _jp_pulse_advance(ctx: Ctx) -> dict:
    """One frame of JP Pulse: the ring's spin, the beat's flash, the chase running round it, and
    each band's reach and peak in bulbs. The glyphs and the tablet's GPU both draw from this."""
    n = int(min(24, ctx.n_display))

    st = ctx.scratch("jp_pulse", lambda: {
        "spin": 0.0,
        "born": np.full(_KW_WAVES, -99.0),
        "amp": np.zeros(_KW_WAVES),
        "flash": -99.0,
    })
    if ctx.onsets:
        st["flash"] = ctx.t
    st["spin"] = (st["spin"] + (0.04 + ctx.energy * 0.09) * ctx.dt) % 1.0

    if ctx.onsets and (ctx.t - st["born"].max()) > 0.12:
        slot = int(np.argmin(st["born"]))
        st["born"][slot] = ctx.t
        st["amp"][slot] = float(np.clip(0.35 + ctx.onset_strength * 0.9, 0.0, 1.0))

    lap = 0.85
    band_i = np.arange(n, dtype=np.float32)
    chase = np.zeros(n, dtype=np.float32)
    for k in range(_KW_WAVES):
        age = ctx.t - st["born"][k]
        if not (0.0 <= age < lap):
            continue
        at = (age / lap) * n
        d = np.abs(((band_i - at + n * 0.5) % n) - n * 0.5)
        amp = float(st["amp"][k]) * (1.0 - age / lap)
        chase = np.maximum(chase, np.float32(amp) * np.clip(1.0 - d / 1.6, 0.0, 1.0))

    lv = ctx.display_bands(n).astype(np.float32)
    drive = np.clip(lv + chase * np.float32(0.55) + np.float32(ctx.pulse * 0.06), 0.0, 1.0)
    top_b = np.where(drive > _QUIET, np.floor(drive * _RING_SEGS), 0).astype(np.int16)
    pk = ctx.display_peaks(n).astype(np.float32)
    pk_b = np.where(pk > _QUIET,
                    np.floor(np.clip(pk, 0.0, 0.999) * _RING_SEGS), -1).astype(np.int16)

    return {"n": n, "spin": st["spin"], "flash": 0.0 <= ctx.t - st["flash"] < _RING_FLASH_S,
            "top_b": top_b, "pk_b": pk_b}


#: Floats in a ``jp_pulse_gpu`` frame: the head, the bands' reach (24), their peaks (24), the colours.
JP_PULSE_GPU_FLOATS = 16 + 24 + 24 + 17


def jp_pulse_gpu(ctx: Ctx):
    """JP Pulse for a GPU (the Android app): the ring advanced exactly as for the dots, then
    ``JP_PULSE_GPU_FLOATS`` float32; the shader draws every spoke's bulbs as lamps at the screen's
    own detail. Head: design width and height, bands, the spin, the flash (0 or 1), the ring's
    radius, the unlit colour, 0s. Then each band's reach and peak in bulbs (-1 none), the colours."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 16 or dc < 16:
        return None
    m = _jp_pulse_advance(ctx)
    _, _, max_r = _polar(ctx)
    n = m["n"]
    out = np.zeros(JP_PULSE_GPU_FLOATS, dtype=np.float64)
    out[:7] = (dc, dr, n, m["spin"], 1.0 if m["flash"] else 0.0, max_r, recede_index(ctx.palette))
    out[16:16 + n] = m["top_b"]
    out[40:40 + n] = m["pk_b"]
    out[64:] = ctx.ramp(np.arange(17, dtype=np.float32) / 16.0)
    return out.astype(np.float32)


def _jp_pulse_masks(ctx: Ctx, m: dict):
    """The dots JP Pulse lights: (lit, peak, unlit, warmth), from the frame's ``m``."""
    dist, turn, max_r = _polar(ctx)
    n = m["n"]
    steps = 512

    def radial():
        segs = float(_RING_SEGS)
        r0 = max_r * 0.26
        r1 = max_r * 0.94
        pitch = (r1 - r0) / segs
        s = (dist - np.float32(r0)) * np.float32(segs / (r1 - r0))
        floor_s = np.floor(s)
        f = s - floor_s
        inside = (s >= np.float32(0.0)) & (s < np.float32(segs))
        ok = inside & (f < np.float32(0.60))
        thin = inside & (f < np.float32(min(0.6, max(0.22, 1.05 / max(pitch, 1e-6)))))
        yy, xx = np.indices(dist.shape)
        if pitch >= 3.0:
            sparse = (yy + xx) % 2 == 0
        else:
            sparse = (yy % 2 == 0) & (xx % 2 == 0)
        return {
            "bulb": np.where(ok, floor_s, np.float32(-1.0)).astype(np.int16),
            "ok": ok,
            "thin": thin,
            "dotted": thin & sparse,
            "warm": zone(np.clip(s * np.float32(1.0 / segs), 0.0, 1.0)),
            "idx0": (turn * np.float32(steps)).astype(np.int32) & (steps - 1),
        }

    geo = ctx.scratch("jp_dial", radial)

    top_b, pk_b = m["top_b"], m["pk_b"]
    pos = np.arange(steps, dtype=np.float32) * np.float32(n / steps)
    band = pos.astype(np.int32)
    gut = pos - band
    spoke = (gut > np.float32(0.16)) & (gut < np.float32(0.84))
    top_a = np.where(spoke, top_b[band], -1).astype(np.int16)
    pk_a = np.where(spoke & (pk_b[band] > top_b[band]), pk_b[band], -1).astype(np.int16)

    shift = int(m["spin"] * steps) & (steps - 1)
    idx = (geo["idx0"] + shift) & (steps - 1)
    reach = top_a[idx]

    bulb = geo["bulb"]
    lit = geo["ok"] & (bulb < reach)
    if m["flash"]:
        lit |= geo["ok"] & (bulb == _RING_SEGS - 1) & spoke[idx]
    peak = geo["thin"] & (bulb == pk_a[idx])
    centre = (np.abs(gut - np.float32(0.5)) < np.float32(0.06))[idx]
    unlit = geo["dotted"] & centre & (reach >= 0) & ~(bulb < reach)
    return lit, peak, unlit, geo["warm"]


def _pulse_readout(ctx: Ctx, codes, cidx, m: dict) -> None:
    """The dial's little display in the hub: ``PEAK`` over the loudest spoke's reading."""
    _, _, max_r = _polar(ctx)
    if max_r < 30:
        return
    n = m["n"]
    peaks = np.asarray(ctx.display_peaks(n), dtype=np.float32)
    top = float(peaks.max()) if peaks.size else 0.0
    rec = recede_index(ctx.palette)
    if ctx.silent or top <= _QUIET:
        value, colour = "--", rec
    else:
        value = f"{int(round(min(1.0, top) * 99)):02d}"
        colour = int(np.asarray(ctx.ramp(np.float32(1.0))))
    cx, cy = ctx.w // 2, ctx.h // 2
    stamp(codes, cidx, cy - 1, cx - 2, "PEAK", rec)
    stamp(codes, cidx, cy, cx - 1, value, colour)
    if max_r >= 45:
        lv, rv = channel_levels(ctx)
        stamp(codes, cidx, cy + 1, cx - 3, "L", rec)
        stamp_meter(ctx, codes, cidx, cy + 1, cx - 2, lv, 2)
        stamp(codes, cidx, cy + 1, cx + 1, "R", rec)
        stamp_meter(ctx, codes, cidx, cy + 1, cx + 2, rv, 2)


@mode("JP Pulse", group="jp",
      blurb="the meter bent into a ring, a spoke of bulbs per band, flashing and chased on the beat")
def jp_pulse(ctx: Ctx):
    """The same ladder, once round the circle: one spoke of bulbs per band."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 16 or dc < 16:
        return empty(ctx.w, ctx.h)
    m = _jp_pulse_advance(ctx)
    lit, peak, unlit, warm = _jp_pulse_masks(ctx, m)
    codes = pack_braille(lit | peak | unlit)

    heat = np.full(lit.shape, np.float32(-1.0), dtype=np.float32)
    np.copyto(heat, warm, where=lit | peak)
    hot = cell_max(heat)
    cidx = np.where(hot < 0.0, recede_index(ctx.palette), ctx.ramp(hot)).astype(np.int32)
    _pulse_readout(ctx, codes, cidx, m)
    return codes, cidx
