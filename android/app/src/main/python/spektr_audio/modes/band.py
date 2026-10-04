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
WHITE = (0, 2, 4, 5, 7, 9, 11)
BLACK = {1: 0, 3: 1, 6: 3, 8: 4, 10: 5}
SHELL, LINE = 0.18, 0.3


class _Stage:
    """A dot canvas with the few strokes a drum kit needs, each worked out only in its own box."""

    def __init__(self, heat: np.ndarray, grid: tuple):
        self.heat = heat
        self.yy, self.xx = grid
        self.dr, self.dc = heat.shape

    def _box(self, cy, cx, ry, rx, pad=2.0):
        y0, y1 = max(0, int(cy - ry - pad)), min(self.dr, int(cy + ry + pad) + 1)
        x0, x1 = max(0, int(cx - rx - pad)), min(self.dc, int(cx + rx + pad) + 1)
        return (slice(y0, y1), slice(x0, x1)) if y1 > y0 and x1 > x0 else None

    def _put(self, box, mask, value):
        np.maximum(self.heat[box], np.where(mask, np.float32(value), np.float32(0.0)), out=self.heat[box])

    def ring(self, cy, cx, ry, rx, value, width=0.9, below=None):
        box = self._box(cy, cx, ry, rx)
        if box is None:
            return
        yy, xx = self.yy[box], self.xx[box]
        d = np.sqrt(((yy - cy) / max(ry, 1e-6)) ** 2 + ((xx - cx) / max(rx, 1e-6)) ** 2)
        mask = np.abs(d - 1.0) * min(ry, rx) < width
        if below is not None:
            mask &= yy > below
        self._put(box, mask, value)

    def disc(self, cy, cx, ry, rx, value):
        box = self._box(cy, cx, ry, rx, 1.0)
        if box is None:
            return
        yy, xx = self.yy[box], self.xx[box]
        self._put(box, ((yy - cy) / max(ry, 1e-6)) ** 2 + ((xx - cx) / max(rx, 1e-6)) ** 2 <= 1.0, value)

    def stipple_disc(self, cy, cx, ry, rx, value, hole=0.0, every=3, top=None, bottom=None):
        box = self._box(cy, cx, ry, rx, 1.0)
        if box is None:
            return
        yy, xx = self.yy[box], self.xx[box]
        d = ((yy - cy) / max(ry, 1e-6)) ** 2 + ((xx - cx) / max(rx, 1e-6)) ** 2
        mask = (d <= 1.0) & (d > hole * hole) & (((yy + xx) % every) == 0)
        if top is not None:
            mask &= (yy > top) & (yy < bottom)
        self._put(box, mask, value)

    def line(self, y0, x0, y1, x1, value):
        n = int(max(abs(y1 - y0), abs(x1 - x0))) + 1
        ys = np.rint(np.linspace(y0, y1, n)).astype(int)
        xs = np.rint(np.linspace(x0, x1, n)).astype(int)
        ok = (ys >= 0) & (ys < self.dr) & (xs >= 0) & (xs < self.dc)
        np.maximum.at(self.heat, (ys[ok], xs[ok]), np.float32(value))

    def drum(self, cy, cx, ry, rx, depth, hit, head=True):
        """A drum seen from a little above: its head, its shell and the bottom rim."""
        self.ring(cy + depth, cx, ry, rx, SHELL + 0.25 * hit, below=cy + depth)
        self.line(cy, cx - rx, cy + depth, cx - rx, SHELL + 0.3 * hit)
        self.line(cy, cx + rx, cy + depth, cx + rx, SHELL + 0.3 * hit)
        self.ring(cy, cx, ry, rx, LINE + 0.65 * hit)
        if head and hit > 0.05:
            self.ring(cy, cx, ry * 0.55, rx * 0.55, 0.3 + 0.7 * hit, 0.6)

    def cymbal(self, cy, cx, ry, rx, hit, tilt=0.0):
        self.line(cy - tilt * ry * 3, cx - rx, cy + tilt * ry * 3, cx + rx, LINE + 0.65 * hit)
        self.line(cy - tilt * ry * 3 + 1, cx - rx * 0.8, cy + tilt * ry * 3 + 1, cx + rx * 0.8, SHELL + 0.4 * hit)
        self.disc(cy, cx, ry * 0.9, rx * 0.15, LINE + 0.7 * hit)


def _state() -> dict:
    return {"kick": 0.0, "snare": 0.0, "hat": 0.0, "crash": 0.0, "hat_gap": HAT_OPEN,
            "hits": [], "beats": [], "sparks": [], "rng": np.random.default_rng(29)}


def _kit(s: _Stage, st, floor, cx, r):
    """The drum kit standing on the floor, built around a kick drum of radius ``r``."""
    kick, snare, hat, crash = st["kick"], st["snare"], st["hat"], st["crash"]
    cy = floor - r - 1
    swell = r * (1.0 + 0.07 * kick)
    s.ring(cy, cx, swell, swell, LINE + 0.6 * kick, 1.3)
    s.ring(cy, cx, swell * 0.86, swell * 0.86, SHELL + 0.3 * kick, 0.7)
    if kick > 0.05:
        s.ring(cy, cx, swell * 0.6, swell * 0.6, 0.3 + 0.7 * kick, 0.7)
    for k in range(10):
        a = k * 2 * math.pi / 10
        s.disc(cy + math.sin(a) * swell * 0.93, cx + math.cos(a) * swell * 0.93, 1.2, 1.2, 0.45 + 0.4 * kick)
    s.disc(cy, cx, swell * 0.22, swell * 0.22, 0.2 + 0.8 * kick)
    if kick > 0.35:
        wave = swell * (1.05 + 0.6 * (1.0 - kick))
        s.ring(cy, cx, wave, wave, 0.45 * kick, 0.7)

    for side in (-1, 1):
        tx = cx + side * r * 0.65
        s.drum(cy - r * 1.55, tx, r * 0.1, r * 0.28, r * 0.22, 0.6 * kick if side < 0 else 0.6 * snare)
        s.line(cy - r * 1.33, tx, cy - r * 1.02, cx + side * r * 0.2, SHELL)

    sy, sx = cy - r * 0.45, cx - r * 1.6
    s.drum(sy, sx, r * 0.13, r * 0.45, r * 0.28, snare)
    for leg in (-0.3, 0.3):
        s.line(sy + r * 0.3, sx, floor, sx + leg * r, SHELL)
    for (y0, x0, y1, x1, born) in st["sparks"]:
        s.line(y0, x0, y1, x1, 0.6 + 0.4 * snare)

    hy, hx = cy - r * 1.3, cx - r * 2.75
    gap = st["hat_gap"] * r * 0.32
    for dy in (-gap / 2.0, gap / 2.0):
        s.ring(hy + dy, hx, r * 0.07, r * 0.45, LINE + 0.65 * hat, 0.8)
    s.disc(hy - gap / 2.0, hx, r * 0.06, r * 0.1, LINE + 0.6 * hat)
    s.line(hy, hx, floor, hx, SHELL)
    for leg in (-0.35, 0.35):
        s.line(floor - r * 0.4, hx, floor, hx + leg * r, SHELL)

    s.cymbal(cy - r * 1.55, cx + r * 1.5, r * 0.09, r * 0.7, crash, tilt=0.35)
    s.line(cy - r * 1.55, cx + r * 1.5, floor, cx + r * 1.75, SHELL)
    s.line(floor, 0, floor, s.dc - 1, LINE)


def _keys(s: _Stage, ctx, top, left, height, width, floor):
    """A keyboard on a stand: seven white keys, five black ones, lit by the notes being played."""
    chroma = np.asarray(ctx.chroma, dtype=np.float64) if len(ctx.chroma) == KEYS else np.zeros(KEYS)
    peak = chroma.max()
    lit = chroma / peak if peak > 1e-6 and not ctx.silent else np.zeros(KEYS)
    kw = width / len(WHITE)
    for i, note in enumerate(WHITE):
        a, b = int(left + i * kw) + 1, int(left + (i + 1) * kw) - 1
        if b > a:
            s.heat[int(top):int(top + height), a:b] = np.maximum(
                s.heat[int(top):int(top + height), a:b], np.float32(0.3 + 0.7 * lit[note]))
    for note, after in BLACK.items():
        mid = left + (after + 1) * kw
        a, b = int(mid - kw * 0.3), int(mid + kw * 0.3)
        s.heat[int(top):int(top + height * 0.6), a:b] = np.float32(0.05 + 0.55 * lit[note])
    s.line(top - 1, left, top - 1, left + width, LINE)
    s.line(top + height + 1, left, top + height + 1, left + width, LINE)
    for x in (left + width * 0.15, left + width * 0.85):
        s.line(top + height + 1, x, floor, x - width * 0.08, SHELL)
        s.line(top + height + 1, x, floor, x + width * 0.08, SHELL)


def _amp(s: _Stage, ctx, top, left, height, width, floor):
    """A bass cabinet on the floor: a grille, a speaker cone that pumps with the low end, a level line."""
    bass = 0.0 if ctx.silent else min(1.0, ctx.range(0.0, 0.12) * 1.6)
    bottom = min(floor, top + height)
    for y in (top, bottom):
        s.line(y, left, y, left + width, LINE)
    for x in (left, left + width):
        s.line(top, x, bottom, x, LINE)
    cy, cx = top + (bottom - top) * 0.58, left + width / 2.0
    r = min(bottom - top, width) * 0.33 * (1.0 + 0.12 * bass)
    for k, frac in enumerate((1.0, 0.7, 0.4)):
        s.ring(cy, cx, r * frac, r * frac, (LINE if k == 0 else SHELL) + 0.6 * bass, 0.8)
    s.disc(cy, cx, r * 0.2, r * 0.2, 0.3 + 0.7 * bass)
    s.stipple_disc(cy, cx, r * 1.25, r * 1.25, SHELL, hole=1.05 / 1.25, every=3, top=top, bottom=bottom)
    meter = int(round(bass * (width - 4)))
    s.line(top + 3, left + 2, top + 3, left + width - 2, SHELL)
    if meter > 0:
        s.line(top + 3, left + 2, top + 3, left + 2 + meter, 0.55 + 0.45 * bass)


def _lanes(codes, cidx, ctx, st, top_row, rows, ramp):
    """What the detector heard: a lane a drum, a mark a hit, scrolling left to a playhead over two bars."""
    h, w = codes.shape
    label_w = 7
    span = max(4, w - label_w - 2)
    beat_s = 60.0 / ctx.tempo_bpm if ctx.tempo_bpm > 0 else 0.5
    window = beat_s * WINDOW_BEATS
    lane_h = max(1, rows // len(LANES))
    head = label_w + span
    marks = {"kick": "●", "snare": "◆", "hat": "▲"}
    for i, (label, drum) in enumerate(LANES):
        row = top_row + i * lane_h + lane_h // 2
        if row >= h:
            break
        fresh = st[drum]
        codes[row, :label_w] = [ord(c) for c in label.ljust(label_w)]
        cidx[row, :label_w] = ramp(0.45 + 0.5 * fresh)
        codes[row, label_w:head] = ord("─")
        cidx[row, label_w:head] = ramp(0.1)
        for n, bt in enumerate(st["beats"]):
            x = head - 1 - int((ctx.t - bt) / window * span)
            if label_w <= x < head:
                codes[row, x] = ord("┼") if i == 0 or i == len(LANES) - 1 else ord("┊")
                cidx[row, x] = ramp(0.22)
        for t, which, strength in st["hits"]:
            if which != drum:
                continue
            age = ctx.t - t
            x = head - 1 - int(age / window * span)
            if label_w <= x < head:
                glow = max(0.0, 1.0 - age / 0.35)
                codes[row, x] = ord(marks[drum])
                cidx[row, x] = ramp(min(1.0, 0.45 + 0.3 * strength + 0.25 * glow))
                if glow > 0.3 and x + 1 < head:
                    codes[row, x + 1] = ord("━")
                    cidx[row, x + 1] = ramp(0.3 + 0.4 * glow)
        codes[row, head] = ord("▐")
        cidx[row, head] = ramp(0.35 + 0.65 * fresh)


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
    grid = ctx.scratch("band_grid", lambda: np.mgrid[0:dr, 0:dc].astype(np.float32))
    stage = _Stage(np.zeros((dr, dc), np.float32), (grid[0], grid[1]))
    floor = dr - 3
    r = min(dr * 0.22, dc * 0.07)
    cx = dc * 0.5
    if m.snare:
        rng = st["rng"]
        sy, sx = floor - r - 1 - r * 0.45, cx - r * 1.6
        st["sparks"] = [(sy, sx + float(rng.uniform(-r * 0.4, r * 0.4)),
                         sy - r * float(rng.uniform(0.5, 1.0)), sx + float(rng.uniform(-r, r)), ctx.t)
                        for _ in range(5)]
    st["sparks"] = [sp for sp in st["sparks"] if ctx.t - sp[4] < 0.12]
    _kit(stage, st, floor, cx, r)
    _keys(stage, ctx, dr * 0.5, dc * 0.03, dr * 0.22, dc * 0.2, floor)
    _amp(stage, ctx, dr * 0.32, dc * 0.79, dr * 0.66, dc * 0.16, floor)

    codes = np.full((h, w), SPACE, dtype=np.int32)
    cidx = np.zeros((h, w), dtype=np.int32)
    heat = stage.heat
    braille = pack_braille(heat > 0.05)
    codes[:stage_rows] = np.where(braille == 0x2800, SPACE, braille)
    cidx[:stage_rows] = ctx.ramp(cell_max(heat))

    def ramp(v):
        return int(ctx.ramp(np.float32(v)))

    _lanes(codes, cidx, ctx, st, stage_rows, h - stage_rows, ramp)
    return codes, cidx
