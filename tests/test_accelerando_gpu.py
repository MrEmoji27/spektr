"""Accelerando on the GPU: a numpy copy of ACCELERANDO_FS (android GridRenderer.kt), held against
the Python picture (accelerando._heat) at the design dots.

Everything but the stars is the same formula on both sides. The stars: the terminal snaps each
to a block and samples its trail at up to 48 points; the shader draws each exactly where it is,
its trail whole. So the stars are checked for being near each other, not dot for dot."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from spektr_audio.modes import Ctx
from spektr_audio.modes import accelerando as A
from spektr_audio.palette import BUILTIN, Palette

TAU = 2.0 * math.pi
PAL = Palette(BUILTIN["magenta"])
ROOT = Path(__file__).resolve().parent.parent
SHADER = ROOT / "android/app/src/main/kotlin/dev/spektr/GridRenderer.kt"


def _ctx(st, k, w=180 * 2, h=30 * 2, tempo=124.0):
    t = k / 60.0
    chroma = np.full(12, 0.1, np.float32)
    chroma[(k // 40) % 12] = 1.0
    b = np.full(16, 0.5)
    beat = 60.0 / tempo
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=t, dt=1 / 60, energy=0.4, silent=False, palette=PAL, state=st, chroma=chroma,
               tempo_bpm=tempo, beat_phase=(t / beat) % 1.0, beat_in_bar=int(t / beat) % 4, bar_confidence=0.9)


def _pillar(P, X, Y):
    """The pillar's half width at each row, and whether a dot is in it."""
    cx, yb, wb, top, cap = P[5], P[14], P[15], P[16], P[17]
    tall = yb - top
    climb = np.clip((yb - Y) / max(1.0, tall), 0.0, 1.0)
    half = np.where(Y < top + cap, 0.62 * wb * np.clip((Y - top) / cap, 0.0, 1.0), wb * (1.0 - 0.38 * climb))
    dx = np.abs(X - cx)
    return half, (Y >= top) & (Y < yb) & (dx <= half)


def _in_stretch(phi, lo, hi):
    if hi - lo >= TAU:
        return np.ones_like(phi, dtype=bool)
    return np.mod(phi - lo, TAU) <= hi - lo


def _body(P, X, Y, head, radius, light):
    """GridRenderer.ACCELERANDO_FS body(): a sun or a moon and its streak, in the sky."""
    asp, yh, cx, a, b, span, slow, rs = P[3], P[4], P[5], P[6], P[7], P[10], P[25], P[8]
    x = X - cx
    y = (yh - Y) * asp
    phi = np.arctan2(y / b, -x / a)
    rho = np.sqrt((x / a) ** 2 + (y / b) ** 2)
    speed = np.sqrt((a * np.sin(phi)) ** 2 + (b * np.cos(phi)) ** 2)
    off = (rho - 1.0) * a * b / np.maximum(speed, 1e-6)
    out = np.zeros_like(X)
    thin = radius * 0.35
    if span * slow > 0.5:
        lane = (np.abs(off) < rs * 0.35 + 2.0) & _in_stretch(phi, head - span - thin / slow, head)
        behind = np.mod(head - phi, TAU)
        along = np.where(behind <= span, 0.0, np.minimum(behind - span, TAU - behind) * speed)
        streak = np.clip(thin + 0.5 - np.sqrt(off * off + along * along), 0.0, 1.0) * 0.7 * light
        out = np.where(lane, np.maximum(out, streak), out)
    margin = 2.6 * radius / slow
    lane = (np.abs(off) < rs * 2.2 + 2.0) & _in_stretch(phi, head - margin, head + margin)
    hx, hy = -a * math.cos(head), b * math.sin(head)
    disc = np.sqrt((x - hx) ** 2 + (y - hy) ** 2)
    core = np.clip(radius + 0.5 - disc, 0.0, 1.0) * 0.95
    halo = np.where(disc > radius, np.exp(-np.maximum(disc - radius, 0.0) / (radius * 0.6)) * 0.12, 0.0)
    out = np.where(lane, np.maximum(out, np.maximum(core, halo) * light), out)
    return np.where(Y < yh, out, 0.0)


def shade(P, X, Y, hw=0.5):
    """The shader's heat at design coordinates X, Y (float arrays), stars left out."""
    dr, sh, asp, yh, cx = P[1], P[2], P[3], P[4], P[5]
    rs, head, span, dl, ml, gw = P[8], P[9], P[10], P[11], P[12], P[13]
    yb, rx, ry, g0 = P[14], P[18], P[19], P[28]
    rr = np.floor(Y + 0.5)
    half, pillar = _pillar(P, X, Y)
    glow = np.where((Y < yh) & (Y >= g0 - 0.5), np.exp(-np.maximum(yh - Y, 0.0) / (sh * 0.045)) * gw, 0.0)
    heat = np.where(pillar, 0.0, glow)
    heat = np.maximum(heat, _body(P, X, Y, head + math.pi, rs * 0.75, 0.8))
    heat = np.maximum(heat, _body(P, X, Y, head, rs, 1.0))
    heat = np.where(pillar, 0.0, heat)
    edge = pillar & (np.abs(X - cx) > half - 2 * hw)
    lit_edge = 0.35 + 0.55 * dl
    sun_left = math.cos(head) > 0.0
    heat = np.where(edge & (X < cx), lit_edge if sun_left else 0.3, heat)
    heat = np.where(edge & (X >= cx), 0.3 if sun_left else lit_edge, heat)
    heat = np.where(np.abs(Y - yh) < hw, np.maximum(heat, 0.25 + 0.2 * dl), heat)
    # The ground: the dial's rim and hour marks, the furrows, the hatched plate.
    e = np.sqrt(((X - cx) / rx) ** 2 + ((Y - yb) / ry) ** 2)
    m = min(rx, ry * asp)
    rim = np.abs(e - 1.0) * m < 1.4 * hw
    ang = np.arctan2((Y - yb) / ry, (X - cx) / rx)
    marks = (e > 0.82) & (e < 1.0) & (np.abs(np.mod(ang / (TAU / 12) + 0.5, 1.0) - 0.5) * (TAU / 12) * e * m < 1.2 * hw)
    furrow = np.zeros_like(X, dtype=bool)
    for j in range(1, 5):
        ystar = yh - 0.5 + (dr - yh) * 0.9 / j
        furrow |= np.abs(Y - (ystar - 0.5)) < hw
    furrow &= (e > 1.08) & (rr >= yh + 1) & (rr < dr - 1)
    val = np.where((rim | marks) & ~pillar, 1.6, np.where(furrow & ~pillar, 0.8, 0.0))
    val = np.where(rr <= yh, 0.0, val)
    ground = val > 0.0
    heat = np.where(ground, val * (0.14 + 0.4 * dl + 0.06 * ml), heat)
    if dl > 0.0:
        plate = (e < 1.0) & (np.abs(Y - 2.0 * np.round(Y / 2.0)) < hw) & ~pillar & ~ground & (Y > yh)
        heat = np.where(plate, 0.62 * dl, heat)
        heat = heat * _shadow(P, X, Y, head, span)
    return heat


def _shadow(P, X, Y, head, span):
    """How much of the dial's light the pillar's shadow (a fan of them, in a rush) leaves."""
    dr, dc, asp, yh, cx, yb, wb, rx, ry = P[1], P[0], P[3], P[4], P[5], P[14], P[15], P[18], P[19]
    n = 1 if span < 0.15 else min(6, int(math.ceil(span / 0.15)))
    box = np.zeros_like(X)
    for i in range(n):
        p = head - span * (i / max(1, n - 1)) if n > 1 else head
        alt = math.sin(p)
        if alt < 0.06:
            continue
        reach = min(1.0, 0.35 + 0.65 * (1.0 - alt))
        sx, sy = rx * reach * math.cos(p), ry * reach * alt
        ln2 = sx * sx + sy * sy
        if ln2 < 1.0:
            continue
        u = np.clip(((X - cx) * sx + (Y - yb) * sy) / ln2, 0.0, 1.0)
        width = wb * (0.9 - 0.4 * u)
        box += ((X - cx - u * sx) ** 2 + ((Y - yb - u * sy) * asp) ** 2 < width * width)
    inbox = ((Y >= max(yh, math.floor(yb - 1)) - 0.5) & (Y < min(dr, math.floor(yb + ry + 2)) - 0.5)
             & (X >= max(0, math.floor(cx - rx - 2)) - 0.5) & (X < min(dc, math.floor(cx + rx + 3)) - 0.5))
    return np.where(inbox, np.clip(1.0 - (0.95 / n) * box, 0.0, 1.0), 1.0)


def stars(P, table, X, Y, hw=0.5):
    """The stars' light: each turning round the pole, its trail drawn back over the exposure."""
    yh, px, py, s, turn, night, span, asp = P[4], P[20], P[21], P[22], P[23], P[24], P[10], P[3]
    nb = int(P[27])
    first = table[:nb + 1].astype(np.int64)
    rs_, as_ = table[nb + 1::2], table[nb + 2::2]
    dx, dy = X - px, (Y - py) * asp
    r = np.sqrt(dx * dx + dy * dy)
    th = np.arctan2(dy, dx)
    out = np.zeros_like(X)
    for b in range(nb):
        for i in range(first[b], first[b + 1]):
            near = np.abs(r - rs_[i]) <= max(hw * s, 0.5 * s)
            d = np.mod(th - (as_[i] + turn), TAU)
            arc = np.minimum(d, TAU - d) * rs_[i]
            headed = near & (arc <= 0.5 * s)
            trail = near & (d <= span) & ~headed
            out = np.where(headed, np.maximum(out, 0.6 * night), out)
            out = np.where(trail, np.maximum(out, 0.45 * night), out)
    return np.where((Y < yh - 2) & (X >= 0), out, 0.0)


def _frames(steps=(60, 300, 580, 620, 860), drop_at=500, tempo=124.0):
    st = {}
    out = []
    for k in range(max(steps) + 1):
        ctx = _ctx(st, k, tempo=tempo)
        if k == drop_at:
            st["accelerando"]["rush"] = 1.0
        P = A.accelerando_gpu(ctx)
        if k in steps:
            acc = st["accelerando"]
            # _heat needs the exposure's reach in days; the floats carry it as the span.
            back = float(P[10]) / TAU
            heat, star = A._heat(ctx, acc, back)
            table = np.frombuffer(A.accelerando_gpu_bytes(ctx, True), "<f4").astype(np.float64)
            out.append((P.astype(np.float64), table, heat, star))
    return out


def test_the_shaders_maths_give_the_terminals_light():
    spans, days = [], []
    for P, table, heat, _ in _frames(tempo=175.0):          # fast: the sky turns through day and night
        dr, dc = heat.shape
        y, x = np.mgrid[0:dr, 0:dc].astype(np.float64)
        twin = shade(P, x, y)
        d = np.abs(twin - heat)
        assert (d > 0.05).mean() < 0.02, f"{(d > 0.05).mean():.2%} of dots differ"
        assert abs(twin.mean() - heat.mean()) < 0.003
        spans.append(P[10])
        days.append(P[11])
    assert max(spans) > 1.0 and min(spans) < 0.3          # a tick and a rush were both drawn
    assert max(days) > 0.9 and min(days) < 0.1             # day and night


def test_the_stars_are_where_the_terminals_are():
    for P, table, heat, star in _frames(steps=(240,), drop_at=None):
        if star is None:
            continue
        dr, dc = heat.shape
        y, x = np.mgrid[0:dr, 0:dc].astype(np.float64)
        mine = stars(P, table, x, y) > 0.0
        theirs = np.zeros(dr * dc, bool)
        theirs[star[0]] = True
        theirs = theirs.reshape(dr, dc)
        assert mine.sum() > 0 and theirs.sum() > 0
        # Each of the shader's star dots is within two dots of one of the terminal's.
        from dilate import binary_dilation
        near = binary_dilation(theirs, iterations=2)
        assert (mine & near).sum() / mine.sum() > 0.9
        assert 0.5 < mine.sum() / theirs.sum() < 2.0


def test_the_kotlin_side_agrees_on_the_size_and_slots():
    src = SHADER.read_text(encoding="utf-8")
    assert "ACCEL_FLOATS = 49" in src and "uniform float uP[49];" in src
    assert "uP[32 + q]" in src
    assert "ACCEL_ID to (ACCELERANDO_FS to ACCEL_FLOATS)" in src
    bridge = (ROOT / "android/app/src/main/python/spektr_android.py").read_text(encoding="utf-8")
    assert '"Accelerando": (40, "accelerando", "accelerando_gpu")' in bridge
