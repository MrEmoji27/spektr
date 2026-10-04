"""Band: a little band on stage, playing what spektr's onset detector hears."""
from __future__ import annotations

import math

import numpy as np

from ..render import SPACE, cell_max, pack_braille
from . import Ctx, empty, mode
from .conductor import conduct

LANES = (("KICK", "kick"), ("SNARE", "snare"), ("HAT", "hat"))
WINDOW_BEATS = 8
FLASH_S = 0.16
HAT_OPEN = 0.9
KEYS = 12
BLACK = (1, 3, 6, 8, 10)
DIM = 0.22


def _ring(yy, xx, cy, cx, ry, rx, width):
    d = np.sqrt(((yy - cy) / max(ry, 1e-6)) ** 2 + ((xx - cx) / max(rx, 1e-6)) ** 2)
    return np.abs(d - 1.0) * min(ry, rx) < width


def _disc(yy, xx, cy, cx, ry, rx):
    return ((yy - cy) / max(ry, 1e-6)) ** 2 + ((xx - cx) / max(rx, 1e-6)) ** 2 <= 1.0


def _line(heat, y0, x0, y1, x1, value):
    n = int(max(abs(y1 - y0), abs(x1 - x0))) + 1
    ys = np.rint(np.linspace(y0, y1, n)).astype(int)
    xs = np.rint(np.linspace(x0, x1, n)).astype(int)
    ok = (ys >= 0) & (ys < heat.shape[0]) & (xs >= 0) & (xs < heat.shape[1])
    np.maximum.at(heat, (ys[ok], xs[ok]), value)


def _state() -> dict:
    return {"kick": 0.0, "snare": 0.0, "hat": 0.0, "crash": 0.0, "hat_gap": HAT_OPEN,
            "hits": [], "beats": [], "sparks": [], "rng": np.random.default_rng(29)}


def _kit(heat, st, cy, cx, r):
    """The drum kit around a kick drum of radius ``r`` centred at (cy, cx), in dot coordinates."""
    dr, dc = heat.shape
    yy, xx = np.mgrid[0:dr, 0:dc]
    kick = st["kick"]
    swell = r * (1.0 + 0.08 * kick)
    heat[_ring(yy, xx, cy, cx, swell, swell, 1.2)] = DIM + 0.75 * kick
    heat[_disc(yy, xx, cy, cx, swell * 0.25, swell * 0.25)] = np.maximum(
        heat[_disc(yy, xx, cy, cx, swell * 0.25, swell * 0.25)], 0.15 + 0.85 * kick)
    if kick > 0.3:
        wave = swell * (1.0 + 0.6 * (1.0 - kick))
        heat[_ring(yy, xx, cy, cx, wave, wave, 0.8)] = np.maximum(
            heat[_ring(yy, xx, cy, cx, wave, wave, 0.8)], 0.5 * kick)

    sy, sx = cy - r * 0.55, cx - r * 1.55
    srx, sry = r * 0.55, r * 0.17
    snare = st["snare"]
    heat[_ring(yy, xx, sy, sx, sry, srx, 0.9)] = np.maximum(
        heat[_ring(yy, xx, sy, sx, sry, srx, 0.9)], DIM + 0.75 * snare)
    _line(heat, sy + sry, sx, cy + r, sx - r * 0.25, DIM)
    _line(heat, sy + sry, sx, cy + r, sx + r * 0.25, DIM)
    for (y0, x0, y1, x1, born) in st["sparks"]:
        _line(heat, y0, x0, y1, x1, 0.6 + 0.4 * snare)

    hy, hx = cy - r * 1.05, cx - r * 2.45
    hrx, hry = r * 0.5, r * 0.08
    gap = st["hat_gap"] * r * 0.35
    hat = st["hat"]
    for dy in (-gap / 2.0, gap / 2.0):
        heat[_ring(yy, xx, hy + dy, hx, hry, hrx, 0.8)] = np.maximum(
            heat[_ring(yy, xx, hy + dy, hx, hry, hrx, 0.8)], DIM + 0.75 * hat)
    _line(heat, hy, hx, cy + r, hx, DIM)

    ty, tx = cy - r * 1.35, cx + r * 1.35
    crash = st["crash"]
    _line(heat, ty - r * 0.25, tx - r * 0.7, ty + r * 0.25, tx + r * 0.7, DIM + 0.75 * crash)
    _line(heat, ty, tx, cy + r, tx + r * 0.3, DIM)

    ry, rx = cy - r * 1.15, cx - r * 0.45
    heat[_ring(yy, xx, ry, rx, r * 0.2, r * 0.38, 0.8)] = np.maximum(
        heat[_ring(yy, xx, ry, rx, r * 0.2, r * 0.38, 0.8)], DIM + 0.3 * kick)


def _keys(heat, ctx, y0, x0, h, w):
    """Twelve keys, one a pitch class, lit as far as that note is sounding."""
    chroma = np.asarray(ctx.chroma, dtype=np.float64) if len(ctx.chroma) == KEYS else np.zeros(KEYS)
    top = chroma.max()
    lit = chroma / top if top > 1e-6 else chroma
    kw = w / KEYS
    for k in range(KEYS):
        a, b = int(x0 + k * kw), int(x0 + (k + 1) * kw) - 1
        if b <= a:
            continue
        tall = h * (0.6 if k in BLACK else 1.0)
        level = DIM + 0.75 * float(lit[k]) if not ctx.silent else DIM
        heat[int(y0 + h - tall):int(y0 + h), a:b] = np.maximum(heat[int(y0 + h - tall):int(y0 + h), a:b], level * (0.85 if k in BLACK else 1.0))


def _amp(heat, ctx, y0, x0, h, w):
    """A bass amp: a cabinet and a speaker that pumps with the low end."""
    dr, dc = heat.shape
    _line(heat, y0, x0, y0, x0 + w, DIM)
    _line(heat, y0 + h, x0, y0 + h, x0 + w, DIM)
    _line(heat, y0, x0, y0 + h, x0, DIM)
    _line(heat, y0, x0 + w, y0 + h, x0 + w, DIM)
    bass = 0.0 if ctx.silent else min(1.0, ctx.range(0.0, 0.12) * 1.6)
    yy, xx = np.mgrid[0:dr, 0:dc]
    cy, cx = y0 + h * 0.58, x0 + w / 2.0
    r = min(h, w) * 0.32 * (1.0 + 0.15 * bass)
    heat[_ring(yy, xx, cy, cx, r, r, 1.0)] = np.maximum(heat[_ring(yy, xx, cy, cx, r, r, 1.0)], DIM + 0.75 * bass)
    heat[_disc(yy, xx, cy, cx, r * 0.3, r * 0.3)] = np.maximum(
        heat[_disc(yy, xx, cy, cx, r * 0.3, r * 0.3)], DIM + 0.6 * bass)
    meter = int(round(bass * (w - 4)))
    if meter > 0:
        _line(heat, y0 + 3, x0 + 2, y0 + 3, x0 + 2 + meter, 0.5 + 0.5 * bass)


def _lanes(codes, cidx, ctx, st, top_row, rows, ramp):
    """What the detector heard: a lane a drum, a dot a hit, scrolling left over the last two bars."""
    h, w = codes.shape
    label_w = 7
    span = max(4, w - label_w - 1)
    beat_s = 60.0 / ctx.tempo_bpm if ctx.tempo_bpm > 0 else 0.5
    window = beat_s * WINDOW_BEATS
    lane_h = max(1, rows // len(LANES))
    for i, (label, drum) in enumerate(LANES):
        row = top_row + i * lane_h + lane_h // 2
        if row >= h:
            break
        text = label.ljust(label_w)
        codes[row, :label_w] = [ord(c) for c in text]
        cidx[row, :label_w] = ramp(0.55)
        codes[row, label_w:label_w + span] = ord("·")
        cidx[row, label_w:label_w + span] = ramp(0.12)
        for bt in st["beats"]:
            x = label_w + span - 1 - int((ctx.t - bt) / window * span)
            if label_w <= x < label_w + span:
                codes[row, x] = ord("┊")
                cidx[row, x] = ramp(0.2)
        for t, which, s in st["hits"]:
            if which != drum:
                continue
            x = label_w + span - 1 - int((ctx.t - t) / window * span)
            if label_w <= x < label_w + span:
                fresh = max(0.0, 1.0 - (ctx.t - t) / 0.3)
                codes[row, x] = ord("●")
                cidx[row, x] = ramp(min(1.0, 0.45 + 0.35 * s + 0.2 * fresh))


@mode("Band", group="scenes", after="Keys",
      blurb="a little band on stage playing what the onset detector hears: every kick, snare and hat lands on the kit")
def band(ctx: Ctx):
    """A drum kit, a keyboard and a bass amp played by the detector, over a lane of every hit it heard."""
    w, h = ctx.w, ctx.h
    if w < 40 or h < 12:
        return empty(w, h)
    st = ctx.scratch("band", _state)
    m = conduct(ctx, st)
    dt = max(ctx.dt, 0.0)
    fade = math.exp(-dt / FLASH_S)
    for drum in ("kick", "snare", "hat", "crash"):
        st[drum] *= fade
    for drum in ("kick", "snare", "hat"):
        s = getattr(m, drum)
        if s:
            st[drum] = max(st[drum], 0.5 + 0.5 * s)
            st["hits"].append((ctx.t, drum, s))
    if (m.down and m.section in ("groove", "peak")) or m.drop:
        st["crash"] = 1.0
    if m.beat:
        st["beats"].append(ctx.t)
    window = (60.0 / ctx.tempo_bpm if ctx.tempo_bpm > 0 else 0.5) * WINDOW_BEATS
    st["hits"] = [x for x in st["hits"] if ctx.t - x[0] < window][-256:]
    st["beats"] = [b for b in st["beats"] if ctx.t - b < window][-32:]
    want = 0.0 if m.hat else HAT_OPEN
    st["hat_gap"] += (want - st["hat_gap"]) * (1.0 if m.hat else 1.0 - math.exp(-dt / 0.12))

    stage_rows = max(6, int(h * 0.66))
    dr, dc = stage_rows * 4, w * 2
    heat = np.zeros((dr, dc), np.float32)
    r = min(dr * 0.24, dc * 0.075)
    cy, cx = dr - r - 2, dc * 0.5
    if m.snare:
        rng = st["rng"]
        sy, sx = cy - r * 0.55, cx - r * 1.55
        st["sparks"] = [(sy, sx + float(rng.uniform(-r * 0.4, r * 0.4)),
                         sy - r * float(rng.uniform(0.4, 0.9)), sx + float(rng.uniform(-r, r)), ctx.t)
                        for _ in range(4)]
    st["sparks"] = [sp for sp in st["sparks"] if ctx.t - sp[4] < 0.12]
    _kit(heat, st, cy, cx, r)
    _keys(heat, ctx, dr * 0.45, dc * 0.03, dr * 0.45, dc * 0.2)
    _amp(heat, ctx, dr * 0.35, dc * 0.78, dr * 0.6, dc * 0.17)

    codes = np.full((h, w), SPACE, dtype=np.int32)
    cidx = np.zeros((h, w), dtype=np.int32)
    lit = heat > 0.05
    codes[:stage_rows] = pack_braille(lit)
    cidx[:stage_rows] = ctx.ramp(cell_max(heat))
    blank = codes[:stage_rows] == 0x2800
    codes[:stage_rows][blank] = SPACE

    def ramp(v):
        return int(ctx.ramp(np.float32(v)))

    _lanes(codes, cidx, ctx, st, stage_rows, h - stage_rows, ramp)
    return codes, cidx
