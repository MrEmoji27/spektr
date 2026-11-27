"""Crosscurrent on the GPU (Android): the numbers it ships, and the shader's dot test against the real dots.

``shader`` is DotRenderer's XC_FS in GridRenderer.kt, line for line in numpy. Change one, change both."""
import copy
import math

import numpy as np

import spektr_audio.modes as M
from spektr_audio.modes import Ctx, scenes
from spektr_audio.palette import BUILTIN, Palette

pal = Palette(BUILTIN["ruby"])
W, H = 113, 34


def shader(P):
    dc, dr, s, maxR, hole, _cut = P[0], P[1], P[2], P[3], P[4], P[5]
    depthCut, corner, cornerI, spin = P[6], P[7], P[8], P[9]
    shiftO, shiftI, kick, _lo = P[11], P[12], P[13], P[16]
    flash, bands = P[24:40], P[40:56]
    fine = max(1.0, P[20])
    n = max(1, int(P[19]))
    r, c = np.mgrid[0:int(dr), 0:int(dc)].astype(np.float64)
    cy, cx = dr * 0.5, dc * 0.5
    xx, yy = c - cx, r - cy
    X = xx * s
    dist = np.sqrt(X * X + yy * yy)
    turn = np.arctan2(yy, X) / (2 * math.pi)
    turn = np.where(turn < 0, turn + 1, turn)
    dots = np.sqrt(xx * xx + yy * yy)
    near = np.clip(dist / maxR, 0, 1)
    safe = np.maximum(dist, 0.5)
    per = 0.55 * maxR * (np.sqrt(s * s * X * X + yy * yy) / safe) / (safe * safe)
    depth055 = maxR / np.maximum(dist, 0.9) * 0.55
    rel = np.mod(np.floor(turn * 4096) - spin * 4096, 4096) / 4096
    kf = np.floor(rel * 16 + 0.5)
    k = kf.astype(int) % 16
    th = (spin + k / 16) * 2 * math.pi
    norm = np.sqrt((np.cos(th) / s) ** 2 + np.sin(th) ** 2)
    toSpoke = np.abs(np.sin(2 * math.pi * (kf / 16 - rel))) / (s * norm)
    face = (spin + (np.floor(rel * 8) + 0.5) / 8) * 2 * math.pi
    phi = (spin + rel) * 2 * math.pi
    octRate = (np.sqrt((s * np.cos(face)) ** 2 + np.sin(face) ** 2) / math.cos(math.pi / 8)) / np.sqrt(
        (s * np.cos(phi)) ** 2 + np.sin(phi) ** 2)
    sector = 2 * math.pi / 8
    oc = np.cos(np.mod(rel * 8, 1) * sector - sector / 2) / math.cos(sector / 2)
    pos = np.mod(turn + P[10], 1) * n
    i = np.floor(pos).astype(int) % n
    tm = (1 - np.cos(np.mod(pos, 1) * math.pi)) * 0.5
    nrg = bands[i] * (1 - tm) + bands[(i + 1) % n] * tm
    half = 0.45 + 0.2 * near + 0.4 * nrg + 0.25 * kick
    cap = 0.11
    pulse = flash[k]
    outer = (dist > hole) & (dist * toSpoke <= 0.55 + 0.45 * near)
    if P[14] > 0.5:
        ux, uy = np.cos(th) / s, np.sin(th)
        with np.errstate(divide="ignore", invalid="ignore"):
            tx = np.where(ux > 1e-5, (dc - 1 - cx) / ux, np.where(ux < -1e-5, cx / -ux, 1e9))
            ty = np.where(uy > 1e-5, (dr - 1 - cy) / uy, np.where(uy < -1e-5, cy / -uy, 1e9))
        end = np.minimum(tx, ty) * np.sqrt(ux * ux + uy * uy)
        lead = dots - dots * hole / np.maximum(dist, 1e-3)
        dl = 14 * fine
        dash = np.mod(dots / dl + P[15], 1)
        piece = np.minimum(0.64 * dl, end - (dots - dash * dl))
        keep = (lead < dl) | ((dash < 0.64) & (piece >= 6 * fine))
        outer = outer & np.where(pulse > 0.2, keep, True)
    step = 2 * math.pi / 16
    reach = fine * np.where(k % 4 == 0, 2.5 / (4 * step), np.where(k % 2 == 0, 2.5 / (2 * step), 2.5 / step))
    inner = (dist <= hole) & (dist * toSpoke <= 0.5) & (dots >= reach)
    fo = depth055 + shiftO
    co = np.floor(fo + 0.5)
    fo = np.abs(fo - co)
    co -= shiftO
    okO = (co <= depthCut) & (co >= corner)
    ringO = okO & (fo <= np.minimum(per * half, cap))
    fi = 0.55 * maxR / np.maximum(dist * oc, 0.9) - shiftI
    ci = np.floor(fi + 0.5)
    fi = np.abs(fi - ci)
    ci += shiftI
    okI = (ci <= depthCut) & (ci >= cornerI)
    beside = np.clip(fo / np.maximum(per, 1e-6) / 3, 0, 1)
    perI = per * octRate / (oc * oc)
    ringI = okI & (fi <= cap) & (fi <= np.minimum(perI * (0.5 + (half - 0.5) * beside), cap))
    return ringO | ringI | outer | inner


def unpack(codes):
    """Braille cells back to a dot grid."""
    bits = ((0, 0), (1, 0), (2, 0), (0, 1), (1, 1), (2, 1), (3, 0), (3, 1))
    h, w = codes.shape
    out = np.zeros((h * 4, w * 2), dtype=bool)
    v = np.where((codes >= 0x2800) & (codes <= 0x28FF), codes - 0x2800, 0)
    for b, (dy, dx) in enumerate(bits):
        out[dy::4, dx::2] = (v >> b) & 1 == 1
    return out



def frames(n=200):
    rng = np.random.default_rng(3)
    for k in range(n):
        t = k / 60
        beat = (t * 2) % 1.0
        bands = np.clip(rng.random(48) * (0.3 + 0.7 * (beat < 0.15)), 0, 1)
        yield dict(w=W, h=H, bands=bands, peaks=bands, bands_l=bands, bands_r=bands, wave=np.zeros(64),
                   stereo=np.zeros((64, 2)), frame=k, t=t, dt=1 / 60, energy=float(bands.mean()), silent=False,
                   palette=pal, onset_seq=k // 30, onsets=1 if k % 30 == 0 else 0, onset_strength=0.8,
                   flux=0.3, tempo_bpm=120.0, beat_phase=beat)


def test_the_shader_lights_the_dots_the_mode_does():
    fn = M.get("Crosscurrent").fn
    state = {}
    worst = 1.0
    for k, kw in enumerate(frames()):
        twin = copy.deepcopy(state)
        codes = fn(Ctx(state=state, **kw))[0]
        P = scenes.crosscurrent_gpu(Ctx(state=twin, **kw))
        if k % 20:
            continue
        a, b = unpack(codes), shader(P.astype(np.float64))
        worst = min(worst, (a & b).sum() / max(1, (a | b).sum()))
    assert worst >= 0.99, worst


def test_the_numbers_have_their_layout_and_follow_the_music():
    state = {}
    seen = [scenes.crosscurrent_gpu(Ctx(state=state, **kw)) for kw in frames(90)]
    assert all(v.dtype == np.float32 and v.shape == (scenes.XC_GPU_FLOATS,) for v in seen)
    assert seen[0][0] == W * 2 and seen[0][1] == H * 4
    assert len({round(float(v[9]), 4) for v in seen}) > 10, "it spins"
    assert max(float(v[24:40].max()) for v in seen) > 0.2, "the spokes flash"


def test_too_small_ships_nothing():
    kw = next(frames(1))
    kw.update(w=3, h=1)
    assert scenes.crosscurrent_gpu(Ctx(state={}, **kw)) is None


def test_fine_keeps_the_shape_with_thinner_lines():
    """GPU_FINE 3 (the tablet): the same tunnel, its lines a third as thick. Pooled back to the
    screen's dots it covers the plain picture's lit dots, and lights fewer dots for its size."""
    state1, state3 = {}, {}
    cover = []
    for k, kw in enumerate(frames(120)):
        P1 = scenes.crosscurrent_gpu(Ctx(state=state1, **kw))
        kw3 = dict(kw, w=W * 3, h=H * 3)
        P3 = scenes.crosscurrent_gpu(Ctx(state=state3, **kw3), 3)
        if k % 30:
            continue
        assert P3[20] == 3.0 and P1[20] == 1.0
        a = shader(P1.astype(np.float64))
        b = shader(P3.astype(np.float64))
        pooled = b.reshape(a.shape[0], 3, a.shape[1], 3).any(axis=(1, 3))
        near = a.copy()                       # the plain picture, a dot wider each way
        near[1:] |= a[:-1]; near[:-1] |= a[1:]; near[:, 1:] |= a[:, :-1]; near[:, :-1] |= a[:, 1:]
        cover.append(((a & pooled).sum() / max(1, a.sum()), (pooled & near).sum() / max(1, pooled.sum())))
        assert b.mean() < 0.6 * a.mean(), "lines are thinner"
    assert min(c for c, _ in cover) >= 0.6, cover
    assert min(i for _, i in cover) >= 0.9, cover
