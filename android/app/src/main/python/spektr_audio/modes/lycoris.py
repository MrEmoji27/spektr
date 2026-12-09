"""Higanbana: one red spider lily, big, drawn in 3D, that opens and lights up with the music.

When the mode comes up a closed bud swells and opens over OPEN_S: seven florets turn out from the
top of the stem, their petals peel back and curl, their stamens unfold, long and sweeping up at
the tips. Then it holds still, and the music is its light: loudness takes it from a dim ember to
full red, and every beat sends a wave of light up the stem, through the petals and out along the
stamens to flash at the anthers. In silence it glows faintly.

Built in flower space (y up, z toward us), turned a little toward us, drawn as lines: a petal's
two rims, its midrib and two veins; a stamen; a crescent anther. The far side is drawn fainter.
Once open the drawing is kept and only the light is worked out each frame."""
from __future__ import annotations

import math

import numpy as np

from ..render import cell_max, pack_braille
from . import Ctx, empty, mode, scene_height
from .conductor import conduct
from .lanterns import _hear

TAU = 2.0 * math.pi
#: Seconds the flower takes to open; its reach, as a share of the scene height.
OPEN_S = 8.0
REACH = 0.37
#: The light: the glow with no sound, how much loudness adds, a beat's wave (how long it takes to
#: run from the foot of the stem to the anthers, how wide it is), and its afterglow.
EMBER = 0.14
LOUD_GAIN = 0.5
WAVE_S = 0.45
WAVE_W = 0.13
AFTER = 0.25
#: Lines are sampled this many dots apart.
STEP = 0.7


def _make(seed: int = 4) -> dict:
    """The flower's own make, in units of its reach: where each floret, petal and stamen points."""
    rng = np.random.default_rng(seed)
    up = np.array([0.0, 1.0, 0.0])
    florets = []
    for i in range(7):
        az = i / 7 * TAU + rng.random() * 0.4
        el = math.radians(-12 + 50 * rng.random())
        d = np.array([math.cos(az) * math.cos(el), math.sin(el), math.sin(az) * math.cos(el)])
        a = np.cross(d, up)
        a /= np.linalg.norm(a)
        b = np.cross(d, a)
        florets.append((d, a, b))
    petals, stamens = [], []
    for fi, (d, a, b) in enumerate(florets):
        for j in range(6):
            ang = j / 6 * TAU + rng.random() * 0.3
            petals.append({"floret": fi, "ang": ang, "len": 0.5 + 0.1 * rng.random(),
                           "curl": 3.4 + 0.9 * rng.random(), "wave": rng.random() * TAU,
                           "crinkle": 18.0 + 8.0 * rng.random()})
        for j in range(7):
            stamens.append({"floret": fi, "ang": j / 7 * TAU + rng.random() * 0.5,
                            "spread": 0.45 + 0.25 * rng.random(),
                            "len": (0.95 + 0.35 * rng.random()) * (1.12 if j == 0 else 1.0),
                            "bend": 0.45 + 0.45 * rng.random(), "pistil": j == 0})
    knot_rng = np.random.default_rng(9)
    knot = _unit(knot_rng.normal(size=(500, 3))) * (knot_rng.random((500, 1)) ** 0.3)
    f32 = np.float32
    arrays = {
        "d": np.array([f[0] for f in florets], f32), "a": np.array([f[1] for f in florets], f32),
        "b": np.array([f[2] for f in florets], f32),
        "p_floret": np.array([q["floret"] for q in petals]), "p_ang": np.array([q["ang"] for q in petals], f32),
        "p_len": np.array([q["len"] for q in petals], f32), "p_curl": np.array([q["curl"] for q in petals], f32),
        "p_wave": np.array([q["wave"] for q in petals], f32), "p_crinkle": np.array([q["crinkle"] for q in petals], f32),
        "s_floret": np.array([q["floret"] for q in stamens]), "s_ang": np.array([q["ang"] for q in stamens], f32),
        "s_spread": np.array([q["spread"] for q in stamens], f32), "s_len": np.array([q["len"] for q in stamens], f32),
        "s_bend": np.array([q["bend"] for q in stamens], f32), "s_pistil": np.array([q["pistil"] for q in stamens]),
        "knot": knot.astype(f32),
    }
    return {"florets": florets, "petals": petals, "stamens": stamens, "arrays": arrays}


def _ease(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3.0 - 2.0 * x)


def _rotate(v: np.ndarray, axis: np.ndarray, ang: np.ndarray) -> np.ndarray:
    """Rodrigues, on arrays: ``v`` (..., 3) turned ``ang`` (...) about unit ``axis`` (..., 3)."""
    c, s = np.cos(ang)[..., None], np.sin(ang)[..., None]
    return v * c + np.cross(axis, v) * s + axis * np.sum(axis * v, axis=-1, keepdims=True) * (1.0 - c)


def _unit(v: np.ndarray) -> np.ndarray:
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def _lines(make: dict, p: float, R: float, keep: list | None = None,
           step: float = STEP) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Every line of the flower at opening ``p`` (0 bud, 1 open): points (N, 3) in dots, each
    point's brightness and its place on the light's path (0 the heart, 1 an anther's tip). All
    petals at once, all stamens at once: a redraw is a few dozen array operations. ``keep``: a
    list that also gets every put as it came (points (..., n, 3) along a line, brightness, path), so
    the GPU can draw lines through the samples (``higanbana_gpu``). ``step``: how far apart the
    samples are; the GPU keeps a petal's ``GPU_SEGS`` segments, so it samples at about that."""
    up = np.array([0.0, 1.0, 0.0], np.float32)
    open_ = _ease(p * 1.15)
    unfold = _ease((p - 0.25) / 0.75)
    xyz, val, path = [], [], []

    def put(points: np.ndarray, v, d, dots: bool = False) -> None:
        if keep is not None:
            keep.append((points, np.broadcast_to(np.asarray(v, np.float32), points.shape[:-1]),
                         np.broadcast_to(np.asarray(d, np.float32), points.shape[:-1]), dots))
        xyz.append(points.reshape(-1, 3))
        val.append(np.broadcast_to(np.asarray(v, np.float32), points.shape[:-1]).reshape(-1))
        path.append(np.broadcast_to(np.asarray(d, np.float32), points.shape[:-1]).reshape(-1))

    ar = make["arrays"]
    # Florets: a bud packs them upward; opening, they turn out to their own directions.
    dd = _unit(up[None, :] * (1.0 - open_) + ar["d"] * open_)
    base = dd * (R * 0.1 * (0.3 + 0.7 * open_))
    k = max(4, int(R * 0.1 / step))
    t = np.linspace(0.0, 1.0, k, dtype=np.float32)
    put(base[:, None, :] * t[None, :, None], 0.7, 0.1 * t[None, :])                 # pedicels

    # Petals: out from the floret, peeling back as it opens, curling hard; crinkled rims, a
    # midrib and veins.
    fi = ar["p_floret"]
    n = max(8, int(R * 0.6 / step))
    t = np.linspace(0.0, 1.0, n, dtype=np.float32)
    out = _unit(ar["a"][fi] * np.cos(ar["p_ang"])[:, None] + ar["b"][fi] * np.sin(ar["p_ang"])[:, None]
                + dd[fi] * (0.55 + 1.5 * (1.0 - open_)))
    hinge = _unit(np.cross(out, dd[fi]))
    ang = (ar["p_curl"] * open_ - 0.25 * (1.0 - open_))[:, None] * t[None, :] ** 1.6
    o3 = np.broadcast_to(out[:, None, :], (out.shape[0], n, 3))
    h3 = np.broadcast_to(hinge[:, None, :], o3.shape)
    dirs = _rotate(o3, h3, ang)
    length = R * ar["p_len"] * (0.35 + 0.65 * open_)
    spine = base[fi][:, None, :] + np.cumsum(dirs, axis=1) * (length / n)[:, None, None]
    side = _unit(np.cross(dirs, h3))
    width = R * 0.026 * np.sin(np.pi * np.minimum(1.0, t * 1.15)) * (0.5 + 0.5 * open_)
    rim = width[None, :] * (1.0 + 0.35 * np.sin(t[None, :] * ar["p_crinkle"][:, None] + ar["p_wave"][:, None]))
    light = 0.1 + 0.4 * t
    for frac, v in ((1.0, 0.95), (-1.0, 0.95), (0.0, 0.85), (0.5, 0.62), (-0.5, 0.62),
                    (0.75, 0.5), (-0.75, 0.5), (0.25, 0.5), (-0.25, 0.5)):
        put(spine + side * (rim * frac)[..., None], v, light[None, :])

    # Stamens: long, out along the floret, sweeping up at the end; an anther or the pistil's knob.
    if unfold > 0.0:
        fs = ar["s_floret"]
        m = max(10, int(R * 1.3 / step))
        t = np.linspace(0.0, 1.0, m, dtype=np.float32)
        spread = (ar["s_spread"] * unfold)[:, None]
        d0 = _unit(dd[fs] + (ar["a"][fs] * np.cos(ar["s_ang"])[:, None] + ar["b"][fs] * np.sin(ar["s_ang"])[:, None]) * spread)
        dirs = _unit(d0[:, None, :] + up[None, None, :] * ((ar["s_bend"] * unfold)[:, None] * t[None, :] ** 2)[..., None])
        length = R * ar["s_len"] * unfold
        pts = base[fs][:, None, :] + np.cumsum(dirs, axis=1) * (length / m)[:, None, None]
        put(pts, 0.68, (0.1 + 0.9 * t)[None, :])
        if unfold > 0.3:
            tip = pts[:, -1, :]
            head = _unit(pts[:, -1, :] - pts[:, -4, :])
            across = _unit(np.cross(head, np.array([0.0, 0.0, 1.0], np.float32)) + 1e-9)
            pis = ar["s_pistil"]
            kk = np.linspace(-2.5, 2.5, 9, dtype=np.float32)
            put(tip[pis][:, None, :] + across[pis][:, None, :] * kk[None, :, None], 0.9, 1.0)
            # A crescent anther, cupped toward the tip, three rows thick.
            kk = np.linspace(-1.0, 1.0, 21, dtype=np.float32)
            half = R * 0.025
            an = ~pis
            for lift in (0.0, 0.9, 1.8):
                cup = (lift - kk * kk * half * 0.35)[None, :, None]
                put(tip[an][:, None, :] + across[an][:, None, :] * (kk * half)[None, :, None] + head[an][:, None, :] * cup,
                    1.0, 1.0)

    # The heart where the pedicels meet: a small knot.
    put(ar["knot"] * (R * 0.05), 0.8, 0.05, dots=True)
    return np.concatenate(xyz), np.concatenate(val), np.concatenate(path)


def _stem(dr: int, cx: float, cy: float, R: float, aspect: float) -> list:
    """The stem, a tube from the heart down off the bottom (two rims and a hatched inside, curving
    a little), and two papery bracts under the head: each line's columns, rows, brightness and
    light-path. The stem's path runs below zero, so a beat's light climbs it."""
    out = []
    n = max(10, int((dr - cy) / 0.6))
    t = np.linspace(0.0, 1.0, n, dtype=np.float32)
    stem_x = cx + R * (0.02 * np.sin(t * 2.0) + 0.1 * t * t)
    stem_y = cy + R * 0.02 / aspect + t * (dr - cy)
    w = np.maximum(2.0, R * 0.024 * (1.0 + 0.3 * t))
    for frac, v in ((-1.0, 0.85), (1.0, 0.85), (-0.6, 0.5), (-0.2, 0.5), (0.2, 0.5), (0.6, 0.5)):
        out.append((stem_x + w * frac, stem_y, np.full(n, v, np.float32), -0.45 * t))
    for side in (-1.0, 1.0):
        bt = np.linspace(0.0, 1.0, max(10, int(R * 0.35 / 0.6)), dtype=np.float32)
        for off, v in ((0.0, 0.8), (0.5, 0.5), (1.0, 0.8)):
            bx = cx + side * R * (0.02 + 0.28 * bt) * (1.0 - 0.3 * off)
            by = cy + R * (0.06 + 0.34 * bt - 0.24 * bt * bt + 0.035 * off) / aspect
            out.append((bx, by, np.full(bt.size, v, np.float32), np.full(bt.size, -0.05, np.float32)))
    return out


def _draw(dr: int, dc: int, aspect: float, p: float, make: dict) -> dict:
    """The flower at opening ``p`` laid out on the screen: brightness and light-path maps over its box."""
    sh = scene_height(dr, dc, aspect)
    R = sh * REACH
    cx, cy = dc * 0.5, dr * 0.5
    xyz, val, path = _lines(make, p, R)
    tilt = math.radians(18)
    y2 = xyz[:, 1] * math.cos(tilt) - xyz[:, 2] * math.sin(tilt)
    z2 = xyz[:, 1] * math.sin(tilt) + xyz[:, 2] * math.cos(tilt)
    depth = (z2 - z2.min()) / max(1e-6, float(z2.max() - z2.min()))
    val = val * (0.6 + 0.4 * depth)                         # the far side fainter
    sx = (cx + xyz[:, 0]).astype(np.int32)
    sy = (cy - y2 / aspect).astype(np.int32)

    # The stem: a tube from the heart down off the bottom, two rims and a hatched inside, curving
    # a little; two papery bracts under the head. Its light-path runs below zero, so a beat's
    # light climbs it.
    xs_l, ys_l, vs_l, ps_l = [sx], [sy], [val], [path]
    for lx, ly, lv, lp in _stem(dr, cx, cy, R, aspect):
        xs_l.append(lx.astype(np.int32))
        ys_l.append(ly.astype(np.int32))
        vs_l.append(lv)
        ps_l.append(lp)
    x = np.concatenate(xs_l)
    y = np.concatenate(ys_l)
    v = np.concatenate(vs_l)
    d = np.concatenate(ps_l)
    ok = (x >= 0) & (x < dc) & (y >= 0) & (y < dr)
    x, y, v, d = x[ok], y[ok], v[ok], d[ok]
    if x.size == 0:
        return {"box": (0, 1, 0, 1), "value": np.zeros((1, 1), np.float32), "path": np.zeros((1, 1), np.float32)}
    y0, y1, x0, x1 = int(y.min()), int(y.max()) + 1, int(x.min()), int(x.max()) + 1
    value = np.zeros((y1 - y0, x1 - x0), np.float32)
    lpath = np.full(value.shape, -9.0, np.float32)
    # Brightest last, so where lines cross the brighter one shows. One flat index, gathered once.
    order = np.argsort(np.round(v * 32.0).astype(np.uint8), kind="stable")
    at = ((y - y0) * (x1 - x0) + (x - x0))[order]
    value.reshape(-1)[at] = v[order]
    lpath.reshape(-1)[at] = d[order]
    return {"box": (y0, y1, x0, x1), "value": value, "path": lpath}


def _state(ctx: Ctx, dr: int, dc: int) -> dict:
    st = ctx.state.get("lycoris")
    if st is None:
        st = ctx.state["lycoris"] = {
            "chroma": np.zeros(12, np.float32), "bed": np.zeros(12, np.float32), "loud": 0.0,
            "p": 0.0, "waves": [], "light": EMBER, "make": _make(), "size": None, "drawn": None,
            "drawn_p": -1.0, "grain": None,
        }
    if st["size"] != (dr, dc):
        st["size"] = (dr, dc)
        st["drawn"], st["drawn_p"] = None, -1.0
        st["grain"] = np.random.default_rng(77).random((dr, dc)).astype(np.float32)
    return st


GPU_SEGS = 16       # a line's segments on the GPU: the petals curl hard, and it is built once


def _thin(a: np.ndarray) -> np.ndarray:
    """A line's samples (along the last axis) cut to GPU_SEGS segments."""
    n = a.shape[-1]
    if n <= GPU_SEGS + 1:
        return a
    return a[..., np.unique(np.linspace(0, n - 1, GPU_SEGS + 1).round().astype(np.int64))]


def _gpu_geometry(dr: int, dc: int, aspect: float, p: float, make: dict) -> dict:
    """The flower at opening ``p`` as the GPU draws it: line segments (ends' columns, rows,
    brightness and light-path) and the heart's dots, laid out on the screen as ``_draw`` lays its
    dots, half a dot back (the terminal truncates a sample to its dot, the GPU puts it where it is)."""
    sh = scene_height(dr, dc, aspect)
    R = sh * REACH
    cx, cy = dc * 0.5, dr * 0.5
    keep: list = []
    xyz, _, _ = _lines(make, p, R, keep, step=R * 0.6 / (GPU_SEGS + 1))
    tilt = math.radians(18)
    c, s = math.cos(tilt), math.sin(tilt)
    z_all = xyz[:, 1] * s + xyz[:, 2] * c
    z0, zs = float(z_all.min()), max(1e-6, float(z_all.max() - z_all.min()))
    segs, dots = [], []

    def line(x, y, v, d) -> None:
        x, y, v, d = _thin(x), _thin(y), _thin(v), _thin(d)
        if x.shape[-1] < 2:
            return
        cut = lambda a, k: a[..., k].reshape(-1)          # noqa: E731
        segs.append(np.stack([cut(x, slice(None, -1)), cut(y, slice(None, -1)), cut(v, slice(None, -1)),
                              cut(d, slice(None, -1)), cut(x, slice(1, None)), cut(y, slice(1, None)),
                              cut(v, slice(1, None)), cut(d, slice(1, None))], 1))

    for pts, v, d, isdots in keep:
        y2 = pts[..., 1] * c - pts[..., 2] * s
        depth = (pts[..., 1] * s + pts[..., 2] * c - z0) / zs
        vv = v * (0.6 + 0.4 * depth)
        x = cx + pts[..., 0] - 0.5
        y = cy - y2 / aspect - 0.5
        if isdots:
            dots.append(np.stack([x.reshape(-1), y.reshape(-1), vv.reshape(-1), d.reshape(-1)], 1))
        else:
            line(x, y, vv, d)
    for lx, ly, lv, lp in _stem(dr, cx, cy, R, aspect):
        line(lx - 0.5, ly - 0.5, lv, lp)
    return {"segs": np.concatenate(segs).astype(np.float32),
            "dots": np.concatenate(dots).astype(np.float32) if dots else np.zeros((0, 4), np.float32)}


def higanbana_gpu(ctx: Ctx) -> np.ndarray | None:
    """Higanbana for a GPU (the Android app), on the points path (``_points``, no background): the
    flower advanced exactly as for the dots; its lines as segments and its heart as dots, each end
    lit as ``_shade`` lights the dot there (the ember, the beat's wave climbing the light-path).
    The geometry is kept once open, as the dots are; only the light is worked out each frame.
    ``higanbana_gpu_bytes`` hands over the bytes. ``None`` when small."""
    from ._points import points_frame

    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 24 or dc < 32:
        return None
    st = _state(ctx, dr, dc)
    _tick(ctx, st)
    g = st.get("gpu")
    if g is None or g["size"] != (dr, dc) or (g["p"] < 1.0 and (st["p"] - g["p"] >= 1.0 / (OPEN_S * 15.0)
                                                                or st["p"] >= 1.0)):
        g = st["gpu"] = _gpu_geometry(dr, dc, float(ctx.dot_aspect), st["p"], st["make"])
        g["size"], g["p"] = (dr, dc), st["p"]
    t = float(ctx.t)
    sg, dt_ = g["segs"], g["dots"]

    def lit(v, d):
        return np.clip(_shade(st, d, t), 0.0, 1.0) * np.minimum(1.0, v / 0.95)

    lines = np.stack([sg[:, 0], sg[:, 1], lit(sg[:, 2], sg[:, 3]), sg[:, 4], sg[:, 5], lit(sg[:, 6], sg[:, 7])], 1)
    points = np.stack([dt_[:, 0], dt_[:, 1], lit(dt_[:, 2], dt_[:, 3]), np.zeros(len(dt_), np.float32)], 1)
    lut = ctx.ramp(0.12 + 0.88 * np.arange(17, dtype=np.float32) / 16.0)
    vals, st["gpu_bytes"] = points_frame(dc, dr, lut, 0.01, 0, (), points=points, lines=lines)
    return vals


def higanbana_gpu_bytes(ctx: Ctx, town: bool) -> bytes:
    """After ``higanbana_gpu``: this frame's segments and dots, lit."""
    st = ctx.state.get("lycoris")
    return b"" if st is None else st.get("gpu_bytes", b"")


def _tick(ctx: Ctx, st: dict) -> None:
    """One frame of the music into the flower: open it (again, after a while away), the beat's
    waves, the light."""
    dt = min(max(ctx.dt, 0.0), 0.1)
    t = float(ctx.t)
    # Away a while (another mode on screen) and back: it opens again from the bud.
    if t - st.get("seen", t) > 1.5:
        st["p"], st["drawn"], st["drawn_p"], st["waves"] = 0.0, None, -1.0, []
        st["gpu"] = None
    st["seen"] = t
    _hear(ctx, st)                                          # keeps st["loud"], the loudness
    m = conduct(ctx, st)
    if st["p"] < 1.0:
        st["p"] = min(1.0, st["p"] + dt / OPEN_S)
    # The light: an ember in silence, fuller with loudness; a wave on each beat.
    if m.beat and not ctx.silent:
        st["waves"].append((t, 0.6 + 0.4 * m.intensity))
        st["waves"] = st["waves"][-3:]
    want = EMBER + (0.0 if ctx.silent else LOUD_GAIN * st["loud"])
    st["light"] += (want - st["light"]) * (1.0 - math.exp(-dt / 0.25))


def _stale(st: dict) -> bool:
    """Whether the drawing is due again. Opening: once, when the mode comes up. Redrawn 15 times a
    second while it opens (it is slow, and a redraw is the costly part), then kept: the dots never
    change again, only their light. Never two frames running: at fine detail a redraw costs a
    picture 30-40 ms, and with pictures coming 10 a second every one was a redraw; 15 slow in a row
    and pixels stepped the flower down to coarse for the visit (2026-12-09)."""
    if st["drawn"] is None:
        return True
    if st.get("redrew"):
        return False
    return st["drawn_p"] < 1.0 and (st["p"] - st["drawn_p"] >= 1.0 / (OPEN_S * 15.0) or st["p"] >= 1.0)


def _shade(st: dict, lpath: np.ndarray, t: float) -> np.ndarray:
    """The light at each place on the light's path: the ember, the beats' waves and afterglow."""
    shade = np.full(lpath.shape, st["light"], np.float32)
    for tb, size in st["waves"]:
        age = t - tb
        if age > WAVE_S * 3:
            continue
        front = age / WAVE_S * 1.45 - 0.45                   # from the stem's foot to the anthers
        near = np.abs(lpath - front) < WAVE_W * 3.0
        shade[near] += np.float32(0.7 * size) * np.exp(-((lpath[near] - front) / WAVE_W) ** 2)
        shade[(lpath < front) & (lpath > -1.0)] += np.float32(AFTER * size * math.exp(-age / (WAVE_S * 1.5)))
    return shade


@mode("Higanbana", group="lofi", after="Spider Lily",
      blurb="one big red spider lily that opens when it comes up, then the music is its light: loud lights it full, every beat runs a wave of light up the stem and out to the anthers")
def higanbana(ctx: Ctx):
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 24 or dc < 32:
        return empty(ctx.w, ctx.h)
    st = _state(ctx, dr, dc)
    _tick(ctx, st)
    stale = _stale(st)
    st["redrew"] = stale
    if stale:
        # Worked in the flower's box only: at fine detail the screen is a million dots, and
        # full-screen arrays here made each redraw 9 ms dearer (the open stepped down, 2026-12-09).
        drawn = _draw(dr, dc, float(ctx.dot_aspect), st["p"], st["make"])
        y0, y1, x0, x1 = drawn["box"]
        value = drawn["value"]
        lit = np.zeros((dr, dc), bool)
        lit[y0:y1, x0:x1] = st["grain"][y0:y1, x0:x1] < value * np.float32(1.7)
        nz = np.flatnonzero(value)
        ry, rx = np.divmod(nz, x1 - x0)
        st["drawn"] = {"codes": pack_braille(lit), "at": (ry + y0) * dc + (rx + x0),
                       "weight": np.minimum(1.0, value.reshape(-1)[nz] / 0.95).astype(np.float32),
                       "path": drawn["path"].reshape(-1)[nz]}
        st["drawn_p"] = st["p"]

    t = float(ctx.t)
    drawn = st["drawn"]
    shade = _shade(st, drawn["path"], t)
    full = np.zeros(dr * dc, np.float32)
    full[drawn["at"]] = np.clip(shade, 0.0, 1.0) * drawn["weight"]
    # The colour is the light: from deep ember to the top of the ramp.
    cidx = ctx.ramp(0.12 + 0.88 * np.round(cell_max(full.reshape(dr, dc)) * 16.0) * (1.0 / 16.0))
    return drawn["codes"], cidx
