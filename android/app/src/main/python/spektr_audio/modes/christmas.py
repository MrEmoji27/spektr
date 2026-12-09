"""Christmas Tree: one giant fir, dressed for Christmas, that lights up with the music.

A scene, like Higanbana: built once, then the music is its light. When the mode comes up the tree
is lit from the top down over GROW_S: the star first, then the boughs tier by tier, the strings
winding down after them, the baubles, the presents last; then a wave of light runs up to the star.

The tree is built in 3D and drawn as lines: 28 whorls of drooping boughs around a leader, each
bough a curved spine with side twigs, every spine and twig set with needles (two out to the sides,
a fringe hanging under); the back half is not drawn, the front fades a little toward the sides.
Around it a string of lights and a bead garland swag down in spirals, only their front halves
seen. Baubles hang off the boughs (shaded spheres, a highlight, a cap, some banded). A faceted star
on top. Wrapped presents in the snow at its foot; behind, a far snowy hill with small firs; snow
falling in three depths; now and then a shooting star on a strong downbeat or a drop.

The music, the way Lanterns hears it (``lanterns._hear``):

- The melody: each melody note lights the bulbs of its pitch class. The bulbs go round the
  circle of fifths along the string, so a chord lights neighbours and a tune hops about the tree.
  A lit bulb flares with a glow and fades over about a second.
- The chord (what has sounded a while) and the loudness warm the whole tree and keep every bulb
  softly on while music plays.
- Every beat runs a wave of light up the tree from the presents to the star; when it gets there
  the star flares, the downbeat's wave hardest, and throws out rays. A drop lights every bulb.
- Silence puts the night out over a second and a half. On the terminal the tree goes dark
  (bulbs, star, boughs), and a tree that starts in silence stands dark until the music lights it
  from the star down. The GPU (the app, whose preview runs before capture) keeps an ember and the
  star a faint glow. The snow keeps falling.

The terminal gets the lines as dots, kept once grown; each frame only the light is worked out (per
cell), and the bulbs' glows, the star's rays and the snow are laid over. The tablet's GPU gets the
same geometry as line segments and shaped points (``christmas_tree_gpu``)."""
from __future__ import annotations

import math

import numpy as np

from ..render import cell_max, pack_braille
from . import Ctx, empty, mode, scene_height, speck_block
from .conductor import conduct
from .lanterns import _hear

TAU = 2.0 * math.pi
#: Seconds the tree takes to light from the star down, when the mode comes up.
GROW_S = 6.0
#: The tree, star tip to the snow, as a share of the scene height; the snow line above the bottom.
TREE = 0.9
GROUND = 0.045
#: In tree heights (H): the foliage's foot and apex, its radius at the foot; the star's centre and
#: radius; the boughs' tiers; needle spacing and length.
YB, YA, RB = 0.10, 0.87, 0.35
YS, RS = 0.915, 0.058
TRUNK_TOP = YA - 0.07                               # the trunk runs up to the leader's foot
WHORLS = 28
GAP = 0.0095
NEEDLE = 0.024
#: The fewest dots between needles; a tree shorter than TWIGS_FROM dots has no twigs.
MIN_GAP = 3.2
TWIGS_FROM = 320
#: Looked at from a little above: the near boughs drop a little on the screen.
TILT = math.radians(8.0)
#: The light: the tree's ember in silence, what loudness and the chord add; a beat's wave (time to
#: climb the tree, its width) and the afterglow it leaves under it.
EMBER = 0.30
LOUD_GAIN = 0.25
CHORD_GAIN = 0.22
WAVE_S = 0.6
WAVE_W = 0.07
AFTER = 0.16
#: Bulbs: a melody note's flare fades over BULB_S; unlit glass; how far apart on the string.
BULB_S = 1.1
BULB_DARK = 0.24
BULB_GAP = 0.03
#: A bulb glows round itself only above this light: a note's flare, the wave, not the idle glow.
GLOW_FROM = 0.62
#: Notes no closer than this; a repeat of the same note relights after RELIGHT_S.
NOTE_GAP_S = 0.1
RELIGHT_S = 0.3
#: Silence this long puts the night out, over NIGHT_OUT_S; music brings it back over NIGHT_IN_S.
HUSH_S = 1.5
#: Snow in three depths, far to near: share, speed, sway, light.
SNOW_SHARE = (0.5, 0.32, 0.18)
SNOW_SPEED = (0.55, 1.0, 1.6)
SNOW_SWAY = (0.6, 1.0, 1.6)
SNOW_LIGHT = (0.3, 0.5, 0.75)
#: A shooting star crosses the sky on a strong downbeat or a drop, at most one this often, over
#: METEOR_S; its path is METEOR_LEN of the width, its tail METEOR_TAIL of the path.
METEOR_GAP_S = 7.0
#: The far hill and its firs: this light with no music, this much more with it.
SKY_DARK, SKY_LIT = 0.12, 0.5
METEOR_S = 1.1
METEOR_LEN = 0.34
METEOR_TAIL = 0.3
NIGHT_OUT_S = 0.8
NIGHT_IN_S = 0.4
#: The colour of a light q: ramp(LO + (1 - LO) q). LO keeps the ember a colour on true black.
LO = 0.2
#: Dots apart a line is sampled at.
STEP = 0.7

# Kinds, back to front: a dot of a lower kind under a cover of a higher one is not drawn.
SKY, GROUND_K, TRUNK, TREE_K, BEAD, WIRE, BAUBLE, BULB, STAR, GIFT = range(10)

# ── the tree's own colours (the "christmas" theme, this mode only) ───────────────────────────
#: Colour groups, each a run of PAINT_LEVELS steps in the paint table (``paint_table``): a dot's
#: group is its tint, its step its light.
(T_GREEN, T_BARK, T_RED, T_GOLD, T_SNOW, T_SKY, T_BLUE, T_PURPLE, T_SILVER, T_CRIMSON) = range(10)
PAINT_COLOURS = ("#1f9e4a", "#8a5a33", "#ff2a2a", "#ffc83d", "#e8f1ff",
                 "#9fb8ff", "#3f7bff", "#b04dff", "#c9d3df", "#d0103a")
PAINT_LEVELS = 17
#: The GPU's light-with-tint step (``_gpu_tint``): lights run 0 to under this.
GPU_TINT_STRIDE = 4.0
#: How pale each group's brightest steps go: the reds hardly at all, or a lit bulb reads pink.
PAINT_PALE = (0.26, 0.2, 0.06, 0.2, 0.26, 0.26, 0.24, 0.24, 0.26, 0.08)
#: Each kind's tint unless its builder gave one: the needles and the light string green, the
#: trunk bark, the bulbs red, the star and the bead garland gold, the snow white.
KIND_TINT = (T_SKY, T_SNOW, T_BARK, T_GREEN, T_GOLD, T_GREEN, T_GOLD, T_RED, T_GOLD, T_CRIMSON)
#: The presents left to right, and the baubles in turn.
GIFT_TINTS = (T_CRIMSON, T_BLUE, T_GOLD, T_PURPLE, T_SILVER)
BAUBLE_TINTS = (T_GOLD, T_SILVER, T_BLUE, T_CRIMSON, T_PURPLE)


def paint_table() -> list[str]:
    """The tree's own colours: each group in PAINT_LEVELS steps, dark to its full colour to a
    little paler, as a theme's ramp runs. Entry ``tint * PAINT_LEVELS + level``."""
    t = np.linspace(0.0, 1.0, PAINT_LEVELS)
    light = 0.07 + 0.93 * np.minimum(1.0, t / 0.72) ** 1.25
    rise = np.clip((t - 0.72) / 0.28, 0.0, 1.0)
    out = []
    for h, pale in zip(PAINT_COLOURS, PAINT_PALE):
        white = pale * rise
        c = np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], np.float64) / 255.0
        c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
        lin = c[None, :] * light[:, None]
        lin = lin + (1.0 - lin) * white[:, None]
        rgb = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(lin, 1 / 2.4) - 0.055)
        out += ["#%02x%02x%02x" % tuple(int(v) for v in np.clip(np.rint(q * 255.0), 0, 255)) for q in rgb]
    return out
#: A cell's light comes from the tree's light (these kinds), a bulb, the star or the sky.
_BODY = (GROUND_K, TRUNK, TREE_K, BEAD, WIRE, BAUBLE, GIFT)


# ── geometry ─────────────────────────────────────────────────────────────────────────────────

def _unit(v: np.ndarray) -> np.ndarray:
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


class _Geo:
    """The scene laid out on a grid of ``dc`` x ``dr`` dots: segments, discs, shaded balls and
    single specks, each with its kind, light weight, height on the light's path (0 the snow, 1 the
    star) and when it comes in as the tree grows (0..1); plus the covers (what hides what)."""

    def __init__(self, dr: int, dc: int, aspect: float):
        self.dr, self.dc, self.A = dr, dc, max(aspect, 1e-6)
        sh = scene_height(dr, dc, aspect)
        self.sh = sh
        self.H = sh * TREE * self.A                     # tree height, in column dots
        # Needles GAP apart, but at least MIN_GAP dots: drawn small the tree went solid. A small
        # tree gets fewer twigs for the same reason.
        self.gap = max(GAP * self.H, MIN_GAP)
        self.twigs = self.H >= TWIGS_FROM
        self.cx = dc * 0.5
        self.trunk = None
        self.bare_rng = np.random.default_rng(1226)
        self.gy = dr - 1 - sh * GROUND                  # the snow line's row under the trunk
        self.segs: list = []
        self.discs: list = []
        self.balls: list = []
        self.specks: list = []
        self.covers: list = []                          # (kind, kind of shape, params)
        self.bulbs: dict = {}
        self.star: dict = {}
        self.tint = -1.0                                # the parts' colour group; -1 their kind's

    # Model space: x right, y up from the snow, z toward us, in column dots.
    def proj(self, p: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """(..., 3) -> screen (..., 2) columns and rows, and depth (bigger is nearer)."""
        c, s = math.cos(TILT), math.sin(TILT)
        y2 = p[..., 1] * c - p[..., 2] * s
        z2 = p[..., 1] * s + p[..., 2] * c
        return np.stack([self.cx + p[..., 0], self.gy - y2 / self.A], -1), z2

    def flat(self, x, y) -> np.ndarray:
        """A point on the picture plane (z 0), model x, y -> screen."""
        x, y = np.broadcast_arrays(np.asarray(x, np.float64), np.asarray(y, np.float64))
        return np.stack([self.cx + x, self.gy - y * math.cos(TILT) / self.A], -1)

    def seg(self, a, b, kind, v0, v1, h, birth, owner=-1) -> None:
        """Segments from screen points ``a`` to ``b`` (..., 2); the rest broadcast to them."""
        a = np.asarray(a, np.float64).reshape(-1, 2)
        b = np.asarray(b, np.float64).reshape(-1, 2)
        n = len(a)
        if n == 0:
            return
        cols = [np.broadcast_to(np.asarray(q, np.float64).reshape(-1) if np.ndim(q) else q, (n,))
                for q in (kind, v0, v1, h, birth, owner, self.tint)]
        self.segs.append(np.column_stack([a, b] + cols))

    def line(self, pts, kind, v, h, birth, owner=-1, closed=False) -> None:
        """A polyline through screen points (n, 2); ``v``, ``h``, ``birth`` scalars or per point."""
        pts = np.asarray(pts, np.float64)
        if closed:
            pts = np.concatenate([pts, pts[:1]])
        n = len(pts)
        if n < 2:
            return

        def ends(q):
            q = np.broadcast_to(np.asarray(q, np.float64), (n,)) if np.ndim(q) == 0 else np.asarray(q, np.float64)
            if closed and q.size == n - 1:
                q = np.concatenate([q, q[:1]])
            return q[:-1], q[1:]
        v0, v1 = ends(v)
        h0, h1 = ends(h)
        b0, b1 = ends(birth)
        self.seg(pts[:-1], pts[1:], kind, v0, v1, 0.5 * (h0 + h1), np.maximum(b0, b1), owner)

    def disc(self, at, r, kind, v, h, birth, owner=-1) -> None:
        at = np.asarray(at, np.float64).reshape(-1, 2)
        n = len(at)
        if n == 0:
            return
        cols = [np.broadcast_to(np.asarray(q, np.float64).reshape(-1) if np.ndim(q) else q, (n,))
                for q in (r, kind, v, h, birth, owner, self.tint)]
        self.discs.append(np.column_stack([at] + cols))

    def speck(self, at, kind, v, h, birth, phase) -> None:
        at = np.asarray(at, np.float64).reshape(-1, 2)
        n = len(at)
        if n == 0:
            return
        cols = [np.broadcast_to(np.asarray(q, np.float64).reshape(-1) if np.ndim(q) else q, (n,))
                for q in (kind, v, h, birth, phase, self.tint)]
        self.specks.append(np.column_stack([at] + cols))

    def done(self) -> dict:
        kt = np.array(KIND_TINT, np.float32)

        def cat(parts, width, kind):
            a = np.concatenate(parts).astype(np.float32) if parts else np.zeros((0, width), np.float32)
            if kind is not None:                        # the last column, the tint: by kind if unset
                a[:, -1] = np.where(a[:, -1] < 0, kt[a[:, kind].astype(np.int64)], a[:, -1])
            return a
        return {"segs": cat(self.segs, 11, 4), "discs": cat(self.discs, 9, 3), "balls": cat(self.balls, 8, None),
                "specks": cat(self.specks, 8, 2), "covers": self.covers, "bulbs": self.bulbs,
                "star": self.star, "H": self.H, "A": self.A, "sh": self.sh, "cx": self.cx,
                "trunk": self.trunk}


def _radius(y, H):
    """The cone's radius at height ``y``."""
    u = np.clip((YA * H - np.asarray(y, np.float64)) / ((YA - YB) * H), 0.0, 1.0)
    return RB * H * u ** 0.92


def _path(y, H):
    """Height on the light's path: 0 the snow, 1 the star."""
    return np.clip(np.asarray(y, np.float64) / (YS * H), 0.0, 1.0)


def _needles(g: _Geo, base, fwd, s, length, fade, birth, rng) -> None:
    """Needles from points ``base`` (n, 3) along a spine going ``fwd``: two swept out to the
    sides and down, and every other one a fringe hanging under."""
    up = np.array([0.0, 1.0, 0.0])
    side = _unit(np.stack([-fwd[:, 2], np.zeros(len(fwd)), fwd[:, 0]], 1))
    n = len(base)
    j = rng.normal(size=(n, 3, 3)) * 0.1
    dirs = [_unit(0.55 * fwd + 0.78 * side - 0.38 * up + j[:, 0]),
            _unit(0.55 * fwd - 0.78 * side - 0.38 * up + j[:, 1])]
    fringe = (np.arange(n) % 2 == 0)
    dirs.append(_unit(0.42 * fwd - 0.9 * up + 0.2 * side * np.where(np.arange(n) % 4 == 0, 1.0, -1.0)[:, None] + j[:, 2]))
    for k, d in enumerate(dirs):
        keep = fringe if k == 2 else np.ones(n, bool)
        tip = base + d * (length * (0.8 if k == 2 else 1.0))[:, None]
        a, za = g.proj(base[keep])
        b, _ = g.proj(tip[keep])
        h = _path(base[keep][:, 1], g.H)
        v = 0.5 * fade[keep]
        on = ~_bare(g, a, b)
        g.seg(a[on], b[on], TREE_K, v[on], v[on] * 0.85, h[on], birth[keep][on])


def _foliage(g: _Geo, rng) -> None:
    """The boughs: 28 whorls around the leader, the back half left out."""
    H = g.H
    up = np.array([0.0, 1.0, 0.0])
    yw, th, L, ph, hr = [], [], [], [], []
    for i in range(WHORLS):
        u = (i + 0.5) / WHORLS
        y = (YB + (YA - YB - 0.03) * u ** 1.1) * H
        r = float(_radius(y, H))
        nb = int(5 + round(11 * r / (RB * H)))
        rot = i * 2.39996 + rng.random()
        for j in range(nb):
            a = rot + j / nb * TAU + rng.normal() * 0.12
            if math.cos(a) < -0.25:
                continue
            yw.append(y)
            th.append(a)
            L.append(r * (1.02 + 0.16 * rng.random()) + 0.012 * H)
            ph.append(rng.random() * TAU)
            hr.append(u)
    yw, th, L, ph, hr = (np.array(q) for q in (yw, th, L, ph, hr))
    lift = 0.02 + 0.3 * hr ** 2                        # the top tiers reach up, the low ones hang
    fade_b = 0.62 + 0.38 * (0.5 + 0.5 * np.cos(th))
    born_b = 0.06 + 0.55 * (1.0 - hr)

    def at(bi, s):
        """Points on boughs ``bi`` at fractions ``s`` (same shapes): drooping, a little wavy."""
        rho = L[bi] * s
        y = yw[bi] + L[bi] * (lift[bi] * s - 0.34 * s * s + 0.15 * s ** 3)
        a = th[bi] + 0.07 * np.sin(3.1 * s + ph[bi])
        return np.stack([rho * np.sin(a), y, rho * np.cos(a)], -1)

    nbough = len(yw)
    # Spines.
    s = np.linspace(0.0, 1.0, 12)
    bi = np.repeat(np.arange(nbough), 12).reshape(nbough, 12)
    pts = at(bi, np.broadcast_to(s, bi.shape))
    scr, _ = g.proj(pts)
    a, b = scr[:, :-1].reshape(-1, 2), scr[:, 1:].reshape(-1, 2)
    hh = _path(pts[:, :-1, 1], H).reshape(-1)
    v = np.repeat(fade_b, 11) * 0.55
    g.seg(a, b, TREE_K, v, v * 0.92, hh, (born_b[:, None] + 0.1 * s[None, :-1]).reshape(-1))

    def along(lengths, lo):
        """Needle stations: an owner index and a fraction for each, spaced GAP apart."""
        n = np.maximum(2, (lengths * (1.0 - lo) / g.gap).astype(np.int64))
        own = np.repeat(np.arange(len(lengths)), n)
        k = np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n)
        return own, lo + (1.0 - lo) * (k + 0.5) / np.repeat(n, n)

    # Needles on the spines, from a quarter out.
    own, sf = along(L, 0.22)
    p = at(own, sf)
    fwd = _unit(at(own, np.minimum(sf + 0.01, 1.0)) - at(own, sf - 0.01))
    _needles(g, p, fwd, sf, NEEDLE * H * (1.0 - 0.3 * sf), fade_b[own], born_b[own] + 0.1 * sf, rng)

    # Twigs: three a side, angled forward, each with its needles.
    if not g.twigs:
        _leader(g, rng)
        return
    st = np.array([0.36, 0.56, 0.76])
    tb = np.repeat(np.arange(nbough), 6)
    ts = np.tile(np.repeat(st, 2), nbough)
    sd = np.tile(np.array([1.0, -1.0] * 3), nbough)
    t0 = at(tb, ts)
    f = _unit(at(tb, ts + 0.01) - at(tb, ts - 0.01))
    side = _unit(np.stack([-f[:, 2], np.zeros(len(f)), f[:, 0]], 1))
    d = _unit(0.72 * f + 0.68 * side * sd[:, None] - 0.12 * up)
    tl = L[tb] * 0.3 * (1.15 - ts)
    t1 = t0 + d * tl[:, None]
    a, _ = g.proj(t0)
    b, _ = g.proj(t1)
    on = ~_bare(g, a, b)
    g.seg(a[on], b[on], TREE_K, 0.55 * fade_b[tb][on], 0.5 * fade_b[tb][on], _path(t0[on][:, 1], H),
          (born_b[tb] + 0.1 * ts)[on])
    own, q = along(tl, 0.15)
    p = t0[own] + d[own] * (tl[own] * q)[:, None]
    _needles(g, p, d[own], q, NEEDLE * H * 0.78 * (1.0 - 0.3 * q), fade_b[tb][own],
             born_b[tb][own] + 0.1 * ts[own] + 0.04 * q, rng)

    _leader(g, rng)


def _leader(g: _Geo, rng) -> None:
    """The leader: the top shoot up to the star, needled like a bough."""
    H = g.H
    y0, y1 = (YA - 0.07) * H, (YS - 0.02) * H
    m = max(3, int((y1 - y0) / g.gap))
    yy = np.linspace(y0, y1, m)
    p = np.stack([np.zeros(m), yy, np.zeros(m)], 1)
    scr, _ = g.proj(p)
    g.line(scr, TREE_K, 0.62, _path(yy, H), 0.06)
    for sd in (1.0, -1.0):
        fwd = np.tile(_unit(np.array([sd * 0.6, 0.8, 0.0])), (m, 1))
        _needles(g, p, fwd, np.zeros(m), np.full(m, NEEDLE * H * 0.6), np.ones(m), np.full(m, 0.06), rng)


def _string(g: _Geo, turns: float, top: float, foot: float, swags: int, sag: float, phase: float,
            n: int = 3000):
    """A spiral swagging round the cone from ``top`` down to ``foot`` (tree heights): its points
    (n, 3), how far down it is (0..1), whether each point is on the near side, and its arc length."""
    H = g.H
    u = np.linspace(0.0, 1.0, n)
    phi = phase + u * turns * TAU
    y = (top * (1.0 - u) + foot * u) * H
    rad = _radius(y, H) + 0.01 * H
    k = phi / (TAU / swags)
    y = y - (0.004 * H + sag * H * rad / (RB * H)) * np.sin(math.pi * (k - np.floor(k)))
    rad = _radius(y, H) + 0.012 * H
    p = np.stack([rad * np.sin(phi), y, rad * np.cos(phi)], 1)
    near = np.cos(phi) > -0.06
    arc = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    return p, u, near, arc


def _runs(scr, keep, kind, v, h, birth, g: _Geo) -> None:
    """The near runs of a string as lines."""
    ok = keep[:-1] & keep[1:]
    g.seg(scr[:-1][ok], scr[1:][ok], kind, v, v, 0.5 * (h[:-1] + h[1:])[ok], np.maximum(birth[:-1], birth[1:])[ok])


def _lights(g: _Geo) -> None:
    """The string of lights: a wire swagging round, a bulb every BULB_GAP, hanging a little."""
    H = g.H
    p, u, near, arc = _string(g, 6.0, YA - 0.07, YB + 0.05, 7, 0.022, 0.6)
    scr, _ = g.proj(p)
    h = _path(p[:, 1], H)
    birth = 0.3 + 0.45 * u
    _runs(scr, near, WIRE, 0.42, h, birth, g)
    at = np.searchsorted(arc, np.arange(0.5, arc[-1] / (BULB_GAP * H)) * BULB_GAP * H)
    at = at[at < len(p)]
    idx = np.arange(len(at))
    vis = near[at] & (np.cos(np.arctan2(p[at, 0], p[at, 2])) > 0.05)
    at, idx = at[vis], idx[vis]
    rb = 0.0085 * H
    top = scr[at]
    centre = top + np.array([0.0, 0.012 * H / g.A])
    tip = centre + np.array([0.0, 0.007 * H / g.A])
    w = 0.8 + 0.2 * np.cos(np.arctan2(p[at, 0], p[at, 2]))
    nb = len(at)
    owner = np.arange(nb)
    g.seg(top, centre - np.array([0.0, rb / g.A]), WIRE, 0.55, 0.55, h[at], birth[at])
    g.disc(centre, rb, BULB, w, h[at], birth[at], owner)
    g.disc(tip, rb * 0.62, BULB, w, h[at], birth[at], owner)
    g.covers.append((BULB, "disc", (centre, np.full(nb, rb))))
    g.bulbs = {"at": centre.astype(np.float32), "r": rb, "note": ((idx * 7) % 12).astype(np.int64),
               "h": h[at].astype(np.float32), "birth": birth[at].astype(np.float32),
               "w": w.astype(np.float32), "phase": (idx * 2.399 % TAU).astype(np.float32)}


def _beads(g: _Geo) -> None:
    """A bead garland, deeper swags, round the other way."""
    H = g.H
    p, u, near, arc = _string(g, 4.2, YA - 0.13, YB + 0.08, 5, 0.034, 2.6, 2400)
    scr, _ = g.proj(p)
    at = np.searchsorted(arc, np.arange(0.0, arc[-1], 0.0105 * H))
    at = at[(at < len(p))]
    at = at[near[at]]
    g.disc(scr[at], max(0.55, 0.0034 * H), BEAD, 0.66, _path(p[at, 1], H), 0.35 + 0.45 * u[at])


def _baubles(g: _Geo, rng) -> None:
    """Baubles hanging off the boughs: a shaded sphere with a highlight, a cap and a hook; a third
    banded, a third dotted. None over a bulb or another bauble."""
    H, A = g.H, g.A
    bulbs = g.bulbs["at"].astype(np.float64)
    placed: list = []
    n = 26
    for k in range(n):
        for _ in range(40):
            y = (YB + 0.06 + (YA - 0.22 - YB) * (k + rng.random()) / n) * H
            phi = (rng.random() * 2.0 - 1.0) * 1.2
            rad = float(_radius(y, H)) * 0.93
            p = np.array([rad * math.sin(phi), y - 0.012 * H, rad * math.cos(phi)])
            at, _ = g.proj(p)
            r = H * (0.016 + 0.009 * rng.random()) * (0.6 + 0.4 * rad / (RB * H))
            dx = bulbs[:, 0] - at[0]
            dy = (bulbs[:, 1] - at[1]) * A
            if len(bulbs) and np.min(np.hypot(dx, dy)) < r + 0.014 * H:
                continue
            if any(math.hypot(at[0] - q[0], (at[1] - q[1]) * A) < r + q[2] + 0.012 * H for q in placed):
                continue
            placed.append((at[0], at[1], r, y, rng.integers(3)))
            break
    for k, (x, y_row, r, y, style) in enumerate(placed):
        g.tint = float(BAUBLE_TINTS[k % len(BAUBLE_TINTS)])
        h = float(_path(y, H))
        birth = 0.4 + 0.45 * (1.0 - (y / H - YB) / (YA - YB))
        a = np.linspace(0.0, TAU, 40, endpoint=False)
        g.line(np.stack([x + r * np.cos(a), y_row + r * np.sin(a) / A], 1), BAUBLE, 0.82, h, birth, closed=True)
        g.balls.append(np.array([[x, y_row, r, 0.52, h, birth, style, g.tint]]))
        g.disc([x - 0.36 * r, y_row - 0.36 * r / A], max(0.6, 0.2 * r), BAUBLE, 1.0, h, birth)
        cw, ch = 0.26 * r, 0.2 * r / A
        ctop = y_row - r / A - ch
        tint, g.tint = g.tint, float(T_SILVER)          # the cap and its hook: metal
        g.line([[x - cw, y_row - r / A + 0.05 * ch], [x - cw, ctop], [x + cw, ctop], [x + cw, y_row - r / A + 0.05 * ch]],
               BAUBLE, 0.66, h, birth)
        g.seg([[x, ctop]], [[x, ctop - 0.45 * r / A]], BAUBLE, 0.5, 0.45, h, birth)
        g.tint = tint
        if style == 1:
            for c0 in (-0.12, 0.12):
                t = np.linspace(math.pi * 0.08, math.pi * 0.92, 18)
                bx = x + r * 0.97 * np.cos(t) * np.sqrt(1.0 - c0 * c0)
                by = y_row + (c0 * r + 0.22 * r * np.sin(t)) / A
                g.line(np.stack([bx, by], 1), BAUBLE, 0.72, h, birth)
        elif style == 2:
            for ox, oy in ((-0.15, 0.3), (0.4, 0.05), (0.1, -0.35), (-0.5, -0.05), (0.42, 0.5)):
                g.disc([x + ox * r, y_row + oy * r / A], max(0.55, 0.11 * r), BAUBLE, 0.8, h, birth)
        g.covers.append((BAUBLE, "disc", (np.array([[x, y_row]]), np.array([r * 1.04]))))
        g.covers.append((BAUBLE, "quad", np.array([[x - cw, y_row - r / A], [x - cw, ctop],
                                                  [x + cw, ctop], [x + cw, y_row - r / A]])))
    g.tint = -1.0


def _star(g: _Geo) -> None:
    """The star on top: outlined twice, faceted from the centre, the facets on one side hatched."""
    H, A = g.H, g.A
    c = g.flat(0.0, YS * H)
    R, ri = RS * H, RS * H * 0.42
    ang = -math.pi / 2 + np.arange(10) * math.pi / 5
    rr = np.where(np.arange(10) % 2 == 0, R, ri)
    vx = c[0] + rr * np.cos(ang)
    vy = c[1] + rr * np.sin(ang) / A
    vert = np.stack([vx, vy], 1)
    born = 0.06 * np.arange(10) / 10
    g.line(vert, STAR, 0.95, 1.0, born, closed=True)
    inner = np.stack([c[0] + 0.78 * rr * np.cos(ang), c[1] + 0.78 * rr * np.sin(ang) / A], 1)
    g.line(inner, STAR, 0.6, 1.0, 0.05, closed=True)
    g.seg(np.tile(c, (10, 1)), vert, STAR, 0.85, 0.7, 1.0, 0.05)
    # Each point's left half hatched (the light from the upper left).
    for k in range(0, 10, 2):
        tip, left = vert[k], vert[(k - 1) % 10]
        for f in np.linspace(0.2, 0.85, 4):
            g.seg([c + (left - c) * f], [c + (tip - c) * f + (tip - c) * (1 - f) * 0.15], STAR, 0.55, 0.55, 1.0, 0.06)
    for k in range(10):
        g.covers.append((STAR, "tri", np.stack([c, vert[k], vert[(k + 1) % 10]])))
    g.star = {"at": c.astype(np.float32), "R": R}


def _snow_y(xm, H):
    """The snow's height at model x: small drifts, a mound round the foot of the tree."""
    xm = np.asarray(xm, np.float64)
    return (0.006 * np.sin(xm / H * 9.0) + 0.004 * np.sin(xm / H * 23.0 + 1.0)) * H \
        + 0.026 * H * np.exp(-(xm / (0.36 * H)) ** 2)


def _gifts(g: _Geo) -> None:
    """Presents in the snow at the foot: boxes seen from a little above and toward the middle,
    each wrapped (stripes, dots or plain), a ribbon both ways and a bow on top."""
    H = g.H
    #     centre x, width, height, depth, wrapping
    specs = ((-0.345, 0.13, 0.085, 0.09, 0), (-0.2, 0.085, 0.125, 0.07, 1), (-0.11, 0.075, 0.055, 0.06, 2),
             (0.13, 0.11, 0.075, 0.08, 1), (0.265, 0.09, 0.105, 0.07, 0))
    for i, (xc, w, hgt, dep, wrap) in enumerate(specs):
        g.tint = float(GIFT_TINTS[i % len(GIFT_TINTS)])
        birth = 0.82 + 0.03 * i
        hh = 0.02
        x0, x1 = (xc - w / 2) * H, (xc + w / 2) * H
        y0 = float(_snow_y(xc * H, H)) - 0.006 * H
        y1 = y0 + hgt * H
        sgn = 1.0 if xc < 0 else -1.0                   # the side toward the middle shows
        ox, oy = sgn * 0.42 * dep * H, 0.3 * dep * H
        P = lambda x, y: g.flat(x, y)                   # noqa: E731
        f0, f1, f2, f3 = P(x0, y0), P(x1, y0), P(x1, y1), P(x0, y1)
        b3, b2 = P(x0 + ox, y1 + oy), P(x1 + ox, y1 + oy)
        near_x = x1 if sgn > 0 else x0
        s0, s1 = P(near_x + ox, y0 + oy), P(near_x + ox, y1 + oy)
        g.line([f0, f1, f2, f3], GIFT, 0.72, hh, birth, closed=True)
        g.line([f3, b3, b2, f2], GIFT, 0.68, hh, birth)
        g.line([P(near_x, y0), s0, s1], GIFT, 0.6, hh, birth)
        # Wrapping on the front.
        if wrap == 0:
            step = 0.022 * H
            for k in np.arange(-hgt * H, w * H, step):
                a = np.array([x0 + k, y0])
                b = np.array([x0 + k + hgt * H, y1])
                lo = max(0.0, (x0 - a[0]) / (b[0] - a[0]))
                hi = min(1.0, (x1 - a[0]) / (b[0] - a[0]))
                if hi > lo:
                    pa, pb = a + (b - a) * lo, a + (b - a) * hi
                    g.seg([P(*pa)], [P(*pb)], GIFT, 0.4, 0.4, hh, birth)
        elif wrap == 1:
            sp = 0.024 * H
            for gx in np.arange(x0 + sp * 0.6, x1 - sp * 0.3, sp):
                for k, gy in enumerate(np.arange(y0 + sp * 0.6, y1 - sp * 0.3, sp)):
                    g.disc([P(gx + (sp / 2 if k % 2 else 0.0), gy)], max(0.55, 0.0045 * H), GIFT, 0.5, hh, birth)
        # Shading on the side: hatched.
        for f in np.linspace(0.2, 0.8, 4):
            a = P(near_x + ox * f, y0 + oy * f)
            b = P(near_x + ox * f, y1 + oy * f)
            g.seg([a], [b], GIFT, 0.34, 0.34, hh, birth)
        # The ribbon: up the front, across the top both ways, round the side.
        rw = 0.07 * w * H
        xm = (x0 + x1) / 2
        ym = (y0 + y1) / 2
        for o in (-rw, rw):
            g.seg([P(xm + o, y0)], [P(xm + o, y1)], GIFT, 0.85, 0.85, hh, birth)
            g.seg([P(xm + o, y1)], [P(xm + o + ox, y1 + oy)], GIFT, 0.85, 0.85, hh, birth)
            g.seg([P(x0, ym + o)], [P(x1, ym + o)], GIFT, 0.85, 0.85, hh, birth)
            g.seg([P(x0 + ox / 2, y1 + oy / 2 + o * 0.6)], [P(x1 + ox / 2, y1 + oy / 2 + o * 0.6)], GIFT, 0.85, 0.85, hh, birth)
            g.seg([P(near_x, ym + o)], [P(near_x + ox, ym + o + oy)], GIFT, 0.8, 0.8, hh, birth)
        # The bow: two loops and two tails from the top's middle.
        bc = np.array([xm + ox / 2, y1 + oy / 2])
        lw = max(w * 0.3, 0.035) * H
        t = np.linspace(0.0, TAU, 24)
        for sd in (-1.0, 1.0):
            lx = sd * lw * 0.5 * (1.0 - np.cos(t))
            ly = lw * 0.32 * np.sin(t) + lw * 0.25 * (1.0 - np.cos(t))
            g.line(np.stack([P(bc[0] + lx[k], bc[1] + ly[k]) for k in range(len(t))]), GIFT, 0.92, hh, birth)
            g.seg([P(*bc)], [P(bc[0] + sd * lw * 0.45, bc[1] - lw * 0.55)], GIFT, 0.85, 0.7, hh, birth)
        g.disc([P(*bc)], max(0.6, 0.006 * H), GIFT, 0.95, hh, birth)
        g.covers.append((GIFT, "quad", np.stack([f0, f1, f2, f3])))
        g.covers.append((GIFT, "quad", np.stack([f3, f2, b2, b3])))
        g.covers.append((GIFT, "quad", np.stack([P(near_x, y0), P(near_x, y1), s1, s0])))
        bow = np.stack([P(bc[0] - lw, bc[1] - lw * 0.1), P(bc[0] + lw, bc[1] - lw * 0.1),
                        P(bc[0] + lw, bc[1] + lw * 0.65), P(bc[0] - lw, bc[1] + lw * 0.65)])
        g.covers.append((GIFT, "quad", bow))


def _gifts_done(g: _Geo) -> None:
    g.tint = -1.0


def _trunk_hw(y, H):
    """The trunk's half width at height ``y``: flared into the snow, tapering up to the leader."""
    y = np.asarray(y, np.float64)
    q = np.clip((y - YB * H) / ((TRUNK_TOP - YB) * H), 0.0, 1.0)
    return 0.028 * H * (1.0 - 0.86 * q) + 0.02 * H * np.exp(-np.maximum(y, 0.0) / (0.025 * H))


def _trunk(g: _Geo) -> None:
    """The trunk, from the snow up through the boughs to the leader, barked low down. The needles
    over it are cleared (``_bare``), so it shows up the middle and the boughs come out of it."""
    H = g.H
    y = np.linspace(float(_snow_y(0.0, H)) - 0.004 * H, TRUNK_TOP * H, 64)
    hw = _trunk_hw(y, H)
    h = _path(y, H)
    for sd in (-1.0, 1.0):
        g.line(g.flat(sd * hw, y), TRUNK, 0.65, h, 0.68)
    low = y <= (YB + 0.32 * (TRUNK_TOP - YB)) * H
    for k, f in enumerate(np.linspace(-0.6, 0.6, 4)):
        x = f * hw + 0.004 * H * np.sin(y / H * 70.0 + k * 1.7)
        g.line(g.flat(x[low], y[low]), TRUNK, 0.42, h[low], 0.7)
    for k, f in enumerate((-0.3, 0.3)):
        x = f * hw + 0.002 * H * np.sin(y / H * 55.0 + k * 2.3)
        g.line(g.flat(x, y), TRUNK, 0.36, h, 0.7)
    foot = y <= (YB + 0.05) * H
    yf = y[foot]
    g.covers.append((TRUNK, "quad", np.stack([g.flat(-hw[0], yf[0]), g.flat(hw[0], yf[0]),
                                              g.flat(hw[foot][-1], yf[-1]), g.flat(-hw[foot][-1], yf[-1])])))
    g.trunk = np.stack([g.flat(np.zeros_like(y), y)[:, 1], hw], 1)     # screen row, half width


def _bare(g: _Geo, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Which needle or twig segments (screen ends ``a``, ``b``) are left off over the trunk, so
    it shows up the middle: all of them on it, fewer toward its edges. The boughs' spines stay,
    so the boughs still grow out of it. Its own random draws: the rest of the layout keeps its own."""
    if g.trunk is None:
        return np.zeros(len(a), bool)
    tr = g.trunk[::-1] if g.trunk[0, 0] > g.trunk[-1, 0] else g.trunk
    m = 0.5 * (a + b)
    hw = np.interp(m[:, 1], tr[:, 0], tr[:, 1], left=0.0, right=0.0)
    d = np.abs(m[:, 0] - g.cx) / np.maximum(hw, 1e-6)
    return (hw > 0.0) & ((d < 1.0) | ((d < 1.5) & (g.bare_rng.random(len(a)) < (1.5 - d) / 0.5)))


def _ground(g: _Geo) -> None:
    """The snow in front: its edge across the whole width, then a bank under it stippled by blue
    noise (even, not static): thick at the crest, thinning down, a little thicker round the tree."""
    from ..bluenoise import mask, tile

    H, dc, dr = g.H, g.dc, g.dr
    xs = np.arange(0.0, dc + 2.0, 2.0)
    xm = xs - g.cx
    edge = g.flat(xm, _snow_y(xm, H))
    g.line(edge, GROUND_K, 0.6, 0.0, 0.0)
    s = speck_block(g.sh)
    cols = np.arange(0, dc, s)
    top = np.interp(cols, edge[:, 0], edge[:, 1])
    rows = np.arange(0, dr, s)
    yy, xx = np.meshgrid(rows, cols, indexing="ij")
    under = yy > top[None, :] + 1.0
    d = np.clip((yy - top[None, :]) / max(1.0, dr - float(top.min())), 0.0, 1.0)
    near = np.exp(-((xx - g.cx) / (0.32 * H)) ** 2)
    dense = 0.05 + 0.36 * np.exp(-d * 7.0) + 0.1 * near * (1.0 - d)
    rank = tile(mask(64), len(rows), len(cols))
    pick = under & (rank < dense)
    v = 0.22 + 0.33 * np.exp(-d[pick] * 5.0) + 0.1 * near[pick]
    g.speck(np.stack([xx[pick], yy[pick]], 1), GROUND_K, v, 0.0, 0.0, 0.0)
    g.covers.append((GROUND_K, "under", np.stack([edge[:, 0], edge[:, 1]], 1)))


def _hill_y(xm, H):
    """The far hill's height at model x."""
    xm = np.asarray(xm, np.float64)
    return H * (0.12 + 0.03 * np.sin(xm / H * 3.1 + 0.7) + 0.014 * np.sin(xm / H * 7.3 + 2.0))


def _backdrop(g: _Geo) -> None:
    """Far off behind the tree: a snowy hill, faint, and small firs along it, dark green in the
    tree's own colours. Steady (SKY lights them, no twinkle). The tree hides them: its outline,
    a little wide, covers them."""
    from ..bluenoise import mask, tile

    rng = np.random.default_rng(1231)
    H, dc = g.H, g.dc
    xm = np.arange(0.0, dc + 2.0, 2.0) - g.cx
    g.line(g.flat(xm, _hill_y(xm, H)), SKY, 0.5, 0.0, 0.0)
    # The far snow between the hill and the bank: a light stipple.
    s = speck_block(g.sh)
    cols = np.arange(0, dc, s)
    hill = g.flat(cols - g.cx, _hill_y(cols - g.cx, H))[:, 1]
    bank = g.flat(cols - g.cx, _snow_y(cols - g.cx, H))[:, 1]
    rows = np.arange(0, g.dr, s)
    yy, xx = np.meshgrid(rows, cols, indexing="ij")
    between = (yy > hill[None, :] + 1.0) & (yy < bank[None, :])
    rank = tile(mask(64), len(rows), len(cols))
    pick = between & (rank < 0.016)
    g.speck(np.stack([xx[pick], yy[pick]], 1), SKY, 0.3, 0.0, 0.0, 0.0)
    # Firs along the hill, none near the tree.
    g.tint = float(T_GREEN)
    x = -dc / 2.0 - 0.05 * H
    while x < dc / 2.0 + 0.05 * H:
        x += H * (0.07 + 0.08 * rng.random())
        if abs(x) < 0.4 * H or rng.random() < 0.2:
            continue
        hh = H * (0.06 + 0.06 * rng.random())
        w = 0.62 * hh
        base = float(_hill_y(x, H)) - 0.01 * H
        side = [(0.0, 1.0), (-0.2, 0.72), (-0.1, 0.72), (-0.34, 0.42), (-0.2, 0.42), (-0.5, 0.1)]
        pts = [(x + a * w, base + b * hh) for a, b in side]
        pts += [(x - a * w, base + b * hh) for a, b in side[::-1]]
        pts += [(x + 0.5 * w, base + 0.1 * hh), (x - 0.5 * w, base + 0.1 * hh)]
        P = np.array(pts)
        g.line(g.flat(P[:, 0], P[:, 1]), SKY, 0.6, 0.0, 0.0)
        # Filled, darker than the edge: a line a dot row up the inside.
        ys = np.arange(base + 0.1 * hh, base + 0.95 * hh, g.A / math.cos(TILT))
        hw = 0.5 * w * (1.0 - (ys - base) / hh) * 0.8
        g.seg(g.flat(x - hw, ys), g.flat(x + hw, ys), SKY, 0.32, 0.32, 0.0, 0.0)
    g.tint = -1.0
    # The tree hides them: its outline, a little wide.
    yy = np.linspace(0.0, YS * g.H + RS * g.H, 64)
    r = _radius(yy, g.H) * 1.08 + 0.02 * g.H
    r = np.where(yy > YA * g.H, RS * g.H * 1.1, r)
    left = g.flat(-r, yy)
    right = g.flat(r, yy)
    for k in range(63):
        g.covers.append((GROUND_K, "quad", np.stack([left[k], right[k], right[k + 1], left[k + 1]])))


def _spend(g: _Geo, rng) -> None:
    """The draws the old starry sky and speckled snow took from the tree's rng (until 2026-12-10):
    spent still, so the boughs and baubles stay where they were."""
    s = speck_block(g.sh)
    br, bc = max(1, g.dr // s), max(1, g.dc // s)
    n = int(br * bc * 0.002)
    rng.integers(0, bc, n)
    y = rng.integers(0, br, n) * s
    rng.random(int((y < g.gy - g.sh * 0.12).sum()))
    rng.random((len(np.arange(0, g.dr, s)), len(np.arange(0, g.dc, s))))


def build(dr: int, dc: int, aspect: float) -> dict:
    """The whole scene at this size (the same layout every time)."""
    g = _Geo(dr, dc, aspect)
    rng = np.random.default_rng(1225)
    _spend(g, rng)
    _backdrop(g)
    _ground(g)
    _trunk(g)
    _foliage(g, rng)
    _lights(g)
    _beads(g)
    _baubles(g, rng)
    _star(g)
    _gifts(g)
    _gifts_done(g)
    return g.done()


# ── covers: what hides what ──────────────────────────────────────────────────────────────────

def _cover_map(geo: dict, dr: int, dc: int) -> tuple[np.ndarray, np.ndarray]:
    """Each dot's cover: the kind of the nearest thing over it; a dot of a lower kind is hidden.
    And what is under the snow: only the snow itself and the presents show there."""
    cover = np.zeros((dr, dc), np.int8)
    snow = np.zeros((dr, dc), bool)
    A = geo["A"]
    for kind, shape, q in geo["covers"]:
        if shape == "disc":
            at, r = q
            for (x, y), rr in zip(at, r):
                x0, x1 = max(0, int(x - rr) - 1), min(dc, int(x + rr) + 2)
                y0, y1 = max(0, int(y - rr / A) - 1), min(dr, int(y + rr / A) + 2)
                if x0 >= x1 or y0 >= y1:
                    continue
                gx = np.arange(x0, x1)[None, :] + 0.5 - x
                gy = (np.arange(y0, y1)[:, None] + 0.5 - y) * A
                inside = gx * gx + gy * gy <= rr * rr
                patch = cover[y0:y1, x0:x1]
                patch[inside] = np.maximum(patch[inside], kind)
        elif shape in ("tri", "quad"):
            poly = np.asarray(q, np.float64)
            x0, x1 = max(0, int(poly[:, 0].min()) - 1), min(dc, int(poly[:, 0].max()) + 2)
            y0, y1 = max(0, int(poly[:, 1].min()) - 1), min(dr, int(poly[:, 1].max()) + 2)
            if x0 >= x1 or y0 >= y1:
                continue
            gx = np.arange(x0, x1)[None, :] + 0.5
            gy = np.arange(y0, y1)[:, None] + 0.5
            sign = None
            inside = np.ones((y1 - y0, x1 - x0), bool)
            for k in range(len(poly)):
                ax, ay = poly[k]
                bx, by = poly[(k + 1) % len(poly)]
                cr = (bx - ax) * (gy - ay) - (by - ay) * (gx - ax)
                if sign is None:
                    area = sum((poly[j][0] * poly[(j + 1) % len(poly)][1] - poly[(j + 1) % len(poly)][0] * poly[j][1])
                               for j in range(len(poly)))
                    sign = 1.0 if area >= 0 else -1.0
                inside &= cr * sign >= -0.5 * math.hypot(bx - ax, by - ay)
            patch = cover[y0:y1, x0:x1]
            patch[inside] = np.maximum(patch[inside], kind)
        elif shape == "under":
            top = np.interp(np.arange(dc) + 0.5, q[:, 0], q[:, 1])
            snow |= np.arange(dr)[:, None] > top[None, :] + 0.6
    return cover, snow


# ── the terminal's dots ──────────────────────────────────────────────────────────────────────

def _dots(geo: dict, dr: int, dc: int, grain: np.ndarray) -> dict:
    """Every dot of the scene, uncovered, one a place (the front-most kind wins): flat index,
    kind, weight, path, birth, owner (a bulb) and phase (a star's twinkle), ordered so the
    front-most is last."""
    A = geo["A"]
    xs, ys, ks, vs, hs, bs, os_, ps, ts = [], [], [], [], [], [], [], [], []
    S = geo["segs"]
    if len(S):
        n = np.maximum(1, np.ceil(np.maximum(np.abs(S[:, 2] - S[:, 0]), np.abs(S[:, 3] - S[:, 1])) / STEP)).astype(np.int64) + 1
        own = np.repeat(np.arange(len(S)), n)
        k = np.arange(n.sum(), dtype=np.float32) - np.repeat((np.cumsum(n) - n).astype(np.float32), n)
        f = k / np.repeat((n - 1).astype(np.float32), n)
        xs.append(S[own, 0] + (S[:, 2] - S[:, 0])[own] * f)
        ys.append(S[own, 1] + (S[:, 3] - S[:, 1])[own] * f)
        ks.append(S[own, 4])
        vs.append(S[own, 5] + (S[:, 6] - S[:, 5])[own] * f)
        hs.append(S[own, 7])
        bs.append(S[own, 8])
        os_.append(S[own, 9])
        ps.append(np.zeros(len(own), np.float32))
        ts.append(S[own, 10])
    D = geo["discs"].astype(np.float64)
    if len(D):
        rmax = float(D[:, 2].max())
        ox, oy = np.meshgrid(np.arange(-math.ceil(rmax) - 1, math.ceil(rmax) + 2),
                             np.arange(-math.ceil(rmax / A) - 1, math.ceil(rmax / A) + 2))
        ox, oy = ox.ravel(), oy.ravel()
        px = np.floor(D[:, 0:1]) + ox[None, :]
        py = np.floor(D[:, 1:2]) + oy[None, :]
        inside = (px + 0.5 - D[:, 0:1]) ** 2 + ((py + 0.5 - D[:, 1:2]) * A) ** 2 <= np.maximum(D[:, 2:3], 0.55) ** 2
        own = np.nonzero(inside)[0]
        xs.append(px[inside])
        ys.append(py[inside])
        for out, col in ((ks, 3), (vs, 4), (hs, 5), (bs, 6), (os_, 7), (ts, 8)):
            out.append(D[own, col])
        ps.append(np.zeros(len(own)))
    for x, y, r, v, h, birth, style, tint in geo["balls"].astype(np.float64):
        x0, x1 = int(x - r) - 1, int(x + r) + 2
        y0, y1 = int(y - r / A) - 1, int(y + r / A) + 2
        gx, gy = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1))
        nx = (gx + 0.5 - x) / r
        ny = -(gy + 0.5 - y) * A / r
        d2 = nx * nx + ny * ny
        ok = (d2 < 0.92) & (gx >= 0) & (gx < dc) & (gy >= 0) & (gy < dr)
        nz = np.sqrt(np.maximum(0.0, 1.0 - d2))
        lam = np.maximum(0.0, (-0.5 * nx + 0.6 * ny + 0.62 * nz) / 0.99)
        on = ok & (grain[np.clip(gy, 0, dr - 1), np.clip(gx, 0, dc - 1)] < 0.12 + 0.55 * lam ** 1.4)
        m = int(on.sum())
        xs.append(gx[on].astype(np.float64))
        ys.append(gy[on].astype(np.float64))
        ks.append(np.full(m, BAUBLE, np.float64))
        vs.append(v * (0.75 + 0.45 * lam[on]))
        hs.append(np.full(m, h))
        bs.append(np.full(m, birth))
        os_.append(np.full(m, -1.0))
        ps.append(np.zeros(m))
        ts.append(np.full(m, tint))
    P = geo["specks"].astype(np.float64)
    if len(P):
        s = speck_block(geo["sh"])
        o = np.arange(s)
        bx = (P[:, 0:1, None] + o[None, None, :]).repeat(s, 1).reshape(len(P), -1)
        by = (P[:, 1:2, None] + o[None, :, None]).repeat(s, 2).reshape(len(P), -1)
        xs.append(bx.ravel())
        ys.append(by.ravel())
        rep = s * s
        ks.append(np.repeat(P[:, 2], rep))
        vs.append(np.repeat(P[:, 3], rep))
        hs.append(np.repeat(P[:, 4], rep))
        bs.append(np.repeat(P[:, 5], rep))
        os_.append(np.full(len(P) * rep, -1.0))
        ps.append(np.repeat(P[:, 6], rep))
        ts.append(np.repeat(P[:, 7], rep))
    x = np.floor(np.concatenate(xs)).astype(np.int32)
    y = np.floor(np.concatenate(ys)).astype(np.int32)
    kind = np.concatenate(ks).astype(np.int8)
    ok = (x >= 0) & (x < dc) & (y >= 0) & (y < dr)
    flat = y[ok] * dc + x[ok]
    cover, snow = _cover_map(geo, dr, dc)
    cover, snow = cover.reshape(-1), snow.reshape(-1)
    k = kind[ok]
    ok[ok] = (k >= cover[flat]) & ((k == GROUND_K) | (k == GIFT) | ~snow[flat])
    at = np.flatnonzero(ok)
    flat = y[at] * dc + x[at]
    kind = kind[at]
    # One dot a place: the front-most kind's (a kind's dots written after the kinds behind it).
    win = np.full(dr * dc, -1, np.int64)
    for kk in range(GIFT + 1):
        sel = np.flatnonzero(kind == kk)
        win[flat[sel]] = sel
    w = win[win >= 0]
    # A cell takes one colour: where a bulb is, the needles in its cells would light up with it
    # and the bulb would read as a square. Those cells keep only the bulb (and what is in front).
    fl = flat[w]
    cw = dc // 2
    cell = (fl // dc) // 4 * cw + (fl % dc) // 2
    bulb_cell = np.zeros((dr // 4 + 1) * cw, bool)
    bulb_cell[cell[kind[w] == BULB]] = True
    w = w[~bulb_cell[cell] | (kind[w] >= BULB)]
    pick = at[w]
    kind = kind[w]
    val = np.concatenate(vs)[pick].astype(np.float32)
    # Front-most last, the brighter last within a kind: _draw keeps the last dot in a cell.
    order = np.lexsort((val, kind))
    pick = pick[order]
    return {"flat": flat[w][order], "kind": kind[order], "val": val[order],
            "h": np.concatenate(hs)[pick].astype(np.float32), "birth": np.concatenate(bs)[pick].astype(np.float32),
            "owner": np.concatenate(os_)[pick].astype(np.int32), "phase": np.concatenate(ps)[pick].astype(np.float32),
            "tint": np.concatenate(ts)[pick].astype(np.int8)}


def _glows(geo: dict, dr: int, dc: int, grain: np.ndarray) -> dict:
    """The dots a bulb's glow and the star's glow and rays can light, each with the light it needs
    to (a thinned dither, so a frame only compares). Bulbs own 0..n-1, the star n."""
    H, A = geo["H"], geo["A"]
    bl = geo["bulbs"]
    nb = len(bl["at"]) if bl else 0
    idx, own, need, fall = [], [], [], []

    def ring(cx, cy, R, r_in, o, k):
        x0, x1 = max(0, int(cx - R)), min(dc, int(cx + R) + 1)
        y0, y1 = max(0, int(cy - R / A)), min(dr, int(cy + R / A) + 1)
        if x0 >= x1 or y0 >= y1:
            return
        gx, gy = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1))
        d = np.hypot(gx + 0.5 - cx, (gy + 0.5 - cy) * A)
        f = np.clip(1.0 - d / R, 0.0, 1.0) ** 2
        ok = (d > r_in) & (f > 0.0)
        thr = grain[gy[ok], gx[ok]] / (f[ok] * k)
        keep = thr <= 1.0
        idx.append((gy[ok] * dc + gx[ok])[keep])
        own.append(np.full(int(keep.sum()), o))
        need.append(thr[keep])
        fall.append(f[ok][keep])

    if nb:
        R = 0.034 * H
        for b in range(nb):
            ring(float(bl["at"][b, 0]), float(bl["at"][b, 1]), R, bl["r"] * 0.9, b, 0.8)
    st = geo["star"]
    if st:
        ring(float(st["at"][0]), float(st["at"][1]), st["R"] * 1.9, st["R"] * 0.5, nb, 0.4)
    cat = lambda q, t: np.concatenate(q).astype(t) if q else np.zeros(0, t)   # noqa: E731
    out = {"idx": cat(idx, np.int64), "own": cat(own, np.int64), "need": cat(need, np.float32),
           "fall": cat(fall, np.float32)}
    # The star's rays: eight, long and short by turns, between its points.
    if st:
        cx, cy, R = float(st["at"][0]), float(st["at"][1]), st["R"]
        rays = []
        for k in range(8):
            a = -math.pi / 2 + math.pi / 5 / 2 + k * TAU / 8
            long_ = 1.0 if k % 2 == 0 else 0.6
            t = np.arange(0.0, 1.0, STEP / (R * 3.6 * long_))
            d = R * (0.9 + 3.6 * long_ * t)
            rays.append(np.stack([cx + d * math.cos(a), cy + d * math.sin(a) / A, t, np.full(t.size, long_)], 1))
        r = np.concatenate(rays)
        x, y = np.floor(r[:, 0]).astype(np.int64), np.floor(r[:, 1]).astype(np.int64)
        ok = (x >= 0) & (x < dc) & (y >= 0) & (y < dr)
        out.update(ray_idx=(y * dc + x)[ok], ray_t=r[ok, 2].astype(np.float32))
    else:
        out.update(ray_idx=np.zeros(0, np.int64), ray_t=np.zeros(0, np.float32))
    return out


# ── the music into the light ─────────────────────────────────────────────────────────────────

def _state(ctx: Ctx) -> dict:
    st = ctx.state.get("christmas")
    if st is None:
        st = ctx.state["christmas"] = {
            "chroma": np.zeros(12, np.float32), "bed": np.zeros(12, np.float32), "loud": 0.0,
            "p": 0.0, "waves": [], "glow": 0.0, "flash": np.zeros(12, np.float32), "flare": 0.0,
            "last": -1, "since": 9.0, "night": 0.0 if ctx.silent else 1.0, "hush": HUSH_S if ctx.silent else 0.0,
            "snow": None, "size": None, "drawn": None, "drawn_p": -1.0,
        }
    return st


def _tick(ctx: Ctx, st: dict, wait: bool = False) -> None:
    """One frame of the music into the tree: the growing, the bulbs' notes, the chord's warmth,
    the beat's waves and the star's flare, the night."""
    dt = min(max(ctx.dt, 0.0), 0.1)
    t = float(ctx.t)
    # Away a while (another mode on screen) and back: it is lit again from the star down.
    if t - st.get("seen", t) > 1.5:
        st["p"], st["drawn"], st["drawn_p"], st["waves"], st["gpu"] = 0.0, None, -1.0, [], None
        st["flash"][:] = 0.0
    st["seen"] = t
    note, strength, chord = _hear(ctx, st)
    m = conduct(ctx, st)
    was = st["p"]
    if st["p"] < 1.0 and (not wait or not ctx.silent and st["night"] > 0.5):
        st["p"] = min(1.0, st["p"] + dt / GROW_S)       # ``wait`` (the terminal): only with music
    k = 1.0 - math.exp(-dt / 0.8) if dt > 0 else 1.0
    st["glow"] += (chord * (0.4 + 0.6 * st["loud"]) - st["glow"]) * k
    st["hush"] = st["hush"] + dt if ctx.silent else 0.0
    out = st["hush"] >= HUSH_S
    st["night"] += ((0.0 if out else 1.0) - st["night"]) * (1.0 - math.exp(-dt / (NIGHT_OUT_S if out else NIGHT_IN_S)))
    if out and st["night"] < 0.01:
        st["night"] = 0.0
    # The melody: a note lights its bulbs.
    st["since"] += dt
    st["flash"] *= np.float32(math.exp(-dt / BULB_S))
    if note >= 0 and st["since"] >= NOTE_GAP_S and (note != st["last"] or (ctx.onsets and st["since"] >= RELIGHT_S)):
        st["flash"][note] = max(float(st["flash"][note]), 0.65 + 0.35 * min(1.0, strength * 2.5))
        st["since"] = 0.0
    if note >= 0:
        st["last"] = note
    # The beat: a wave up the tree; the star flares when it gets there. A drop lights every bulb.
    if m.beat and not ctx.silent:
        st["waves"].append([t, 0.55 + 0.45 * m.intensity, bool(m.down), False])
        st["waves"] = st["waves"][-3:]
    if was < 1.0 <= st["p"]:
        st["waves"].append([t, 1.0, True, False])       # grown: a wave of its own
    if m.drop and not ctx.silent:
        st["flash"][:] = 1.0
        st["flare"] = max(st["flare"], 1.2)
    for w in st["waves"]:
        if not w[3] and t - w[0] >= WAVE_S * 0.9:
            w[3] = True
            st["flare"] = max(st["flare"], w[1] * (1.0 if w[2] else 0.6))
    st["waves"] = [w for w in st["waves"] if t - w[0] < WAVE_S * 3.0]
    st["flare"] *= math.exp(-dt / 0.55)
    _meteor_tick(ctx, st, m)


def _wave(st: dict, h: np.ndarray, t: float) -> np.ndarray:
    """The beats' waves at heights ``h``: a band of light climbing, an afterglow under it."""
    out = np.zeros(h.shape, np.float32)
    for tb, size, _, _ in st["waves"]:
        age = t - tb
        front = age / WAVE_S * 1.15 - 0.08
        near = np.abs(h - front) < WAVE_W * 3.0
        out[near] += np.float32(0.55 * size) * np.exp(-((h[near] - front) / WAVE_W) ** 2)
        under = h < min(front, 1.0)
        out[under] += np.float32(AFTER * size * math.exp(-age / (WAVE_S * 1.2)))
    return out


def _base(st: dict) -> float:
    """The tree's own light now: an ember, the loudness and the chord."""
    return EMBER + st["night"] * (LOUD_GAIN * st["loud"] + CHORD_GAIN * st["glow"])


def _bulb_levels(st: dict, bl: dict, t: float, p: float) -> np.ndarray:
    """Every bulb's light: unlit glass, softly on while music plays, a note's flare, the wave."""
    night = st["night"]
    idle = night * (0.2 + 0.2 * st["glow"] + 0.12 * st["loud"])
    tw = 0.06 * night * np.sin(t * 2.1 + bl["phase"])
    lv = BULB_DARK + idle + tw + 0.85 * st["flash"][bl["note"]] + 0.5 * _wave(st, bl["h"], t)
    return np.where(bl["birth"] <= p, np.clip(lv, 0.0, 1.0), 0.0).astype(np.float32)


def _star_level(st: dict) -> float:
    return min(1.0, 0.42 + st["night"] * (0.22 * st["loud"] + 0.2 * st["glow"]) + 0.6 * st["flare"])


# ── the terminal ─────────────────────────────────────────────────────────────────────────────

def _scene(st: dict, dr: int, dc: int, aspect: float) -> dict:
    sc = st.get("scene")
    if sc is None or sc["size"] != (dr, dc, aspect):
        geo = build(dr, dc, aspect)
        grain = np.random.default_rng(77).random((dr, dc)).astype(np.float32)
        sc = st["scene"] = {"size": (dr, dc, aspect), "geo": geo, "dots": _dots(geo, dr, dc, grain),
                            "glows": _glows(geo, dr, dc, grain), "grain": grain.reshape(-1)}
        st["drawn"], st["drawn_p"], st["snow"] = None, -1.0, None
    return sc


def _draw(sc: dict, p: float, dr: int, dc: int) -> dict:
    """The dots grown so far and what each cell is: the front-most dot in it gives its kind,
    weight, path, bulb and twinkle."""
    d = sc["dots"]
    sel = np.flatnonzero(d["birth"] <= p)
    mask = np.zeros(dr * dc, bool)
    mask[d["flat"][sel]] = True
    cw = dc // 2
    cell = (d["flat"][sel] // dc) // 4 * cw + (d["flat"][sel] % dc) // 2
    owner = np.full((dr // 4) * cw, -1, np.int64)
    owner[cell] = sel                                   # front-most last: it stays
    has = np.flatnonzero(owner >= 0)
    o = owner[has]
    kind = d["kind"][o]
    groups = {}
    body = np.isin(kind, _BODY)
    born = d["birth"][o]
    groups["body"] = (has[body], d["val"][o[body]], d["h"][o[body]], kind[body], born[body])
    b = kind == BULB
    groups["bulb"] = (has[b], d["val"][o[b]], d["owner"][o[b]], born[b])
    s = kind == STAR
    groups["star"] = (has[s], d["val"][o[s]], born[s])
    k = kind == SKY
    groups["sky"] = (has[k], d["val"][o[k]])
    sky = d["flat"][sel][d["kind"][sel] == SKY]
    tint = np.zeros((dr // 4) * cw, np.int8)
    tint[has] = d["tint"][o]
    return {"mask": mask.reshape(dr, dc), "groups": groups, "sky": sky, "tint": tint}


def _snow(ctx: Ctx, st: dict, dr: int, dc: int, sh: float) -> np.ndarray:
    """The falling snow, in front of everything: (n, 3) column, row, depth (0 far, 1, 2 near).
    Far flakes small, dim and slow; near ones bigger, brighter, faster, swaying wider."""
    sn = st["snow"]
    if sn is None:
        rng = np.random.default_rng(5)
        n = int(130 * dc / max(1.0, sh * 1.5 * float(ctx.dot_aspect)))
        layer = rng.choice(3, n, p=SNOW_SHARE)
        sn = st["snow"] = {"x": rng.random(n) * dc, "y": rng.random(n) * dr,
                           "v": sh * (0.03 + 0.035 * rng.random(n)) * np.take(SNOW_SPEED, layer),
                           "ph": rng.random(n) * TAU, "sway": sh * 0.012 * np.take(SNOW_SWAY, layer),
                           "layer": layer.astype(np.float64)}
    dt = min(max(ctx.dt, 0.0), 0.1)
    sn["y"] += sn["v"] * dt * (0.8 + 0.4 * st["loud"])
    gone = sn["y"] >= dr
    sn["y"][gone] -= dr
    x = (sn["x"] + np.sin(float(ctx.t) * 0.6 + sn["ph"]) * sn["sway"]) % dc
    return np.stack([x, sn["y"], sn["layer"]], 1)


def _meteor_tick(ctx: Ctx, st: dict, m) -> None:
    """A strong downbeat or a drop, the sky free and the last one long gone: a shooting star.
    It starts near the top, beside the star, and runs down and away to one side."""
    t = float(ctx.t)
    if ctx.silent or st.get("meteor") is not None and t - st["meteor"][0] < METEOR_S:
        return
    if not (m.drop or m.down and m.intensity > 0.45) or t - st.get("meteor_last", -99.0) < METEOR_GAP_S:
        return
    rng = st.setdefault("meteor_rng", np.random.default_rng(1224))
    side = 1.0 if rng.random() < 0.5 else -1.0
    st["meteor"] = (t, 0.5 + side * (0.1 + 0.12 * rng.random()), 0.03 + 0.1 * rng.random(), side,
                    math.radians(14.0 + 16.0 * rng.random()))
    st["meteor_last"] = t


def _meteor(st: dict, t: float, dr: int, dc: int, A: float):
    """The shooting star now, in dots: (head, tail, brightness) or None."""
    mt = st.get("meteor")
    if mt is None:
        return None
    t0, x0, y0, side, ang = mt
    u = (t - t0) / METEOR_S
    if u < 0.0 or u >= 1.0:
        return None
    L = METEOR_LEN * dc
    d = np.array([side * L * math.cos(ang), L * math.sin(ang) / A])
    head = np.array([x0 * dc, y0 * dr]) + d * u
    tail = head - d * min(u, METEOR_TAIL)
    return head, tail, min(1.0, (1.0 - u) / 0.3)


def _paint(ctx: Ctx, st: dict, sc: dict, drawn: dict, dr: int, dc: int, tints: bool = False):
    """This frame's light: each cell's from what it is, the glows, the rays and the snow. ``tints``
    (the tree's own colours): also each cell's tint, from what lights it most."""
    t = float(ctx.t)
    geo, gl = sc["geo"], sc["glows"]
    ch, cw = dr // 4, dc // 2
    light = np.zeros(ch * cw, np.float32)
    gr = drawn["groups"]
    # The whole tree is drawn; it is lit only with music (``night``) and only as far as it has
    # grown (``p``, the light coming down from the star). Without music it stands dark.
    night, p = np.float32(st["night"]), st["p"]
    base = np.float32(_base(st))
    at, w, h, kind, born = gr["body"]
    snow = kind == GROUND_K
    light[at] = w * np.where(snow, base, (base * night + _wave(st, h, t)) * (born <= p))
    bl = geo["bulbs"]
    levels = _bulb_levels(st, bl, t, p) if bl else np.zeros(0, np.float32)
    levels = np.maximum(levels - np.float32(BULB_DARK) * (1 - night), 0.0)   # unlit glass: dark too
    at, w, own, born = gr["bulb"]
    if len(at):
        light[at] = levels[own] * w * (born <= p)
    star = _star_level(st) * float(night) if p > 0.0 else 0.0
    at, w, born = gr["star"]
    light[at] = np.float32(star) * np.maximum(w, 0.55) * (born <= p)
    at, w = gr["sky"]
    light[at] = w * (np.float32(SKY_DARK) + np.float32(SKY_LIT) * night)

    mask = drawn["mask"].copy()
    flat = mask.reshape(-1)
    field = np.zeros(dr * dc, np.float32)
    ftint = np.zeros(dr * dc, np.int8) if tints else None
    # Glows: a bulb's dot is lit when the bulb is bright enough for it.
    lv = np.concatenate([np.maximum(levels - GLOW_FROM, 0.0) / (1.0 - GLOW_FROM), [max(0.0, star - 0.45) * 1.6]]).astype(np.float32)
    if gl["idx"].size:
        have = lv[gl["own"]]
        on = have >= gl["need"]
        i = gl["idx"][on]
        flat[i] = True
        field[i] = np.minimum(1.0, have[on]) * gl["fall"][on] * 0.9 + 0.12
        if tints:
            ftint[i] = np.where(gl["own"][on] >= len(levels), T_GOLD, T_RED)
    # The star's rays, as long as its flare.
    reach = min(1.0, st["flare"] * 0.9)
    if gl["ray_idx"].size and reach > 0.05 and st["p"] > 0.0:
        on = gl["ray_t"] <= reach
        i = gl["ray_idx"][on]
        flat[i] = True
        ray = star * (1.0 - gl["ray_t"][on] / reach) ** 1.2 * 0.9 + 0.1
        if tints:
            ftint[i] = np.where(ray >= field[i], T_GOLD, ftint[i])
        field[i] = np.maximum(field[i], ray)
    # The shooting star: a bright head, its tail fading behind, only over the sky.
    met = _meteor(st, t, dr, dc, float(geo["A"]))
    if met is not None:
        head, tail, bright = met
        n = int(np.hypot(*(head - tail)) * 1.5) + 2
        f = np.linspace(0.0, 1.0, n)
        qx = np.floor(tail[0] + (head[0] - tail[0]) * f).astype(np.int64)
        qy = np.floor(tail[1] + (head[1] - tail[1]) * f).astype(np.int64)
        ok = (qx >= 0) & (qx < dc) & (qy >= 0) & (qy < dr)
        i = qy[ok] * dc + qx[ok]
        sky = ~drawn["mask"].reshape(-1)[i]
        i, fl = i[sky], f[ok][sky]
        v = np.float32(bright) * (0.12 + 0.88 * fl ** 1.6)
        thick = fl > 0.75                                # the head end two dots thick
        i = np.concatenate([i, np.minimum(i[thick] + dc, dr * dc - 1)])
        v = np.concatenate([v, v[thick] * 0.8])
        fl = np.concatenate([fl, fl[thick]])
        flat[i] = True
        if tints:
            ftint[i] = np.where(v >= field[i], np.where(fl > 0.55, T_SNOW, T_SKY), ftint[i])
        field[i] = np.maximum(field[i], v)
    # The snow: far flakes a block, near ones two blocks square.
    sn = _snow(ctx, st, dr, dc, geo["sh"])
    s = speck_block(geo["sh"])
    for layer in range(3):
        on = sn[:, 2] == layer
        xi = np.floor(sn[on, 0]).astype(np.int64)
        yi = np.floor(sn[on, 1]).astype(np.int64)
        size = 2 * s if layer == 2 else s
        v = np.float32(SNOW_LIGHT[layer])
        for a in range(size):
            for b in range(size):
                qx, qy = xi + a, yi + b
                ok = (qx >= 0) & (qx < dc) & (qy >= 0) & (qy < dr)
                i = qy[ok] * dc + qx[ok]
                flat[i] = True
                if tints:
                    ftint[i] = np.where(field[i] <= v, T_SNOW, ftint[i])
                field[i] = np.maximum(field[i], v)
    fc = cell_max(field.reshape(dr, dc)).reshape(-1)
    if not tints:
        return mask, np.maximum(light, fc).reshape(ch, cw), None
    tint = drawn["tint"].copy()
    lit = np.flatnonzero(field)
    if lit.size:
        order = lit[np.argsort(field[lit], kind="stable")]      # the brightest dot of a cell last
        cell = (order // dc) // 4 * cw + (order % dc) // 2
        ct = np.full(ch * cw, -1, np.int16)
        ct[cell] = ftint[order]
        over = (fc > light) & (ct >= 0)
        tint[over] = ct[over]
    return mask, np.maximum(light, fc).reshape(ch, cw), tint.reshape(ch, cw)


# ── the GPU (the Android app) ────────────────────────────────────────────────────────────────

#: Point kinds the points path draws for this scene (PointsGpu.POINT_FS), the reach in design
#: dots added on: a soft glow, a solid disc, a ball shaded from the upper left.
GLOW_KIND, DISC_KIND, BALL_KIND = 10.0, 100.0, 200.0


def _gpu_scene(dr: int, dc: int, aspect: float) -> dict:
    """The scene for the GPU: what the covers leave of the segments, discs and specks, each part
    with its kind, weight, path and birth (``_light`` lights them each frame)."""
    geo = build(dr, dc, aspect)
    cover, snow = _cover_map(geo, dr, dc)

    def shown(x, y, kind):
        xi = np.clip(np.floor(x).astype(np.int64), 0, dc - 1)
        yi = np.clip(np.floor(y).astype(np.int64), 0, dr - 1)
        inside = (x >= 0) & (x < dc) & (y >= 0) & (y < dr)
        k = kind.astype(np.int8)
        return inside & (k >= cover[yi, xi]) & ((k == GROUND_K) | (k == GIFT) | ~snow[yi, xi])

    S = geo["segs"]
    S = S[shown(0.5 * (S[:, 0] + S[:, 2]), 0.5 * (S[:, 1] + S[:, 3]), S[:, 4])]
    D = geo["discs"]
    D = D[shown(D[:, 0], D[:, 1], D[:, 3])]
    P = geo["specks"]
    s = speck_block(geo["sh"])
    P = P[shown(P[:, 0] + 0.5 * s, P[:, 1] + 0.5 * s, P[:, 2])]
    B = geo["balls"]
    return {"geo": geo, "segs": S, "discs": D, "specks": P, "balls": B, "s": s}


def _light(st: dict, kind, w, h, owner, phase, t: float, levels, star: float) -> np.ndarray:
    """The light of parts of the scene: the tree's light for the tree and its dressing, a bulb's
    level, the star's, a sky star's twinkle."""
    out = w * (np.float32(_base(st)) + _wave(st, h, t))
    b = kind == BULB
    if b.any() and len(levels):
        out[b] = np.maximum(levels[owner[b].astype(np.int64)], BULB_DARK) * w[b]
    out[kind == STAR] = star * np.maximum(w[kind == STAR], 0.55)
    k = kind == SKY
    out[k] = w[k] * (SKY_DARK + SKY_LIT * st["night"])  # the far hill and its firs: steady
    return out.astype(np.float32)


def _gpu_tint(light, tint):
    """A light with its tint for the GPU (the tree's own colours): ``tint * 4 + light``, the light
    held under 4. PointsGpu takes them apart again and keeps, a pixel, the brightest step and its
    tint (``level * 10 + tint`` in its R8 picture: 17 x 10 fits)."""
    return np.asarray(tint, np.float32) * np.float32(GPU_TINT_STRIDE) + np.clip(light, 0.0, GPU_TINT_STRIDE - 0.01)


def christmas_tree_gpu(ctx: Ctx) -> np.ndarray | None:
    """Christmas Tree for a GPU (the Android app), on the points path (``_points``, no
    background): the music advanced exactly as for the dots, the scene built once a size and only
    lit each frame. The boughs, needles, strings, star and presents go as line segments lit at both
    ends; bulbs, beads and the presents' dots as solid discs; the baubles as balls the shader
    shades; the bulbs' and the star's glows as soft glows; the star's rays as fading lines; the
    snow as discs and soft flakes. What is not grown yet is left out. ``christmas_tree_gpu_bytes``
    hands over the bytes. ``None`` when small."""
    from ._points import points_frame

    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 24 or dc < 32:
        return None
    st = _state(ctx)
    _tick(ctx, st)
    aspect = float(ctx.dot_aspect)
    g = st.get("gpu")
    if g is None or g["size"] != (dr, dc, aspect):
        g = st["gpu"] = _gpu_scene(dr, dc, aspect)
        g["size"] = (dr, dc, aspect)
        st["snow"] = None
    geo, t, p = g["geo"], float(ctx.t), st["p"]
    H = geo["H"]
    bl = geo["bulbs"]
    levels = _bulb_levels(st, bl, t, p) if bl else np.zeros(0, np.float32)
    star = _star_level(st) if p > 0.0 else 0.0

    S = g["segs"][g["segs"][:, 8] <= p]
    kind = S[:, 4]
    zeros = np.zeros(len(S), np.float32)
    l0 = _light(st, kind, S[:, 5], S[:, 7], S[:, 9], zeros, t, levels, star)
    l1 = _light(st, kind, S[:, 6], S[:, 7], S[:, 9], zeros, t, levels, star)
    own = ctx.paint == "christmas"
    tint = _gpu_tint if own else (lambda light, t: light)
    lines = [np.column_stack([S[:, 0], S[:, 1], tint(l0, S[:, 10]), S[:, 2], S[:, 3], tint(l1, S[:, 10])])]
    D = g["discs"][g["discs"][:, 6] <= p]
    ld = _light(st, D[:, 3], D[:, 4], D[:, 5], D[:, 7], np.zeros(len(D), np.float32), t, levels, star)
    points = [np.column_stack([D[:, 0], D[:, 1], tint(ld, D[:, 8]), DISC_KIND + np.maximum(D[:, 2], 0.6)])]
    P = g["specks"][g["specks"][:, 5] <= p]
    lp = _light(st, P[:, 2], P[:, 3], P[:, 4], np.full(len(P), -1.0, np.float32), P[:, 6], t, levels, star)
    sp = g["s"] * 0.5
    points.append(np.column_stack([P[:, 0] + sp, P[:, 1] + sp, tint(lp, P[:, 7]), np.full(len(P), DISC_KIND + max(0.6, sp))]))
    Bl = g["balls"][g["balls"][:, 5] <= p]
    if len(Bl):
        lb = Bl[:, 3] * (np.float32(_base(st)) + _wave(st, Bl[:, 4], t)) * 1.25
        points.append(np.column_stack([Bl[:, 0], Bl[:, 1], tint(lb, Bl[:, 7]), BALL_KIND + Bl[:, 2] * 0.97]))
    # Glows: a bulb above GLOW_FROM, the star.
    if bl:
        lv = np.maximum(levels - GLOW_FROM, 0.0) / (1.0 - GLOW_FROM)
        on = lv > 0.02
        if on.any():
            points.append(np.column_stack([bl["at"][on, 0], bl["at"][on, 1], tint(np.minimum(1.0, lv[on]) * 0.85, T_RED),
                                           np.full(int(on.sum()), GLOW_KIND + 0.034 * H)]))
    sa = geo["star"]
    if sa and p > 0.0:
        sv = max(0.0, star - 0.45) * 1.6
        if sv > 0.02:
            points.append(np.array([[sa["at"][0], sa["at"][1], float(tint(min(1.0, sv) * 0.8, T_GOLD)),
                                     GLOW_KIND + sa["R"] * 1.9]]))
        reach = min(1.0, st["flare"] * 0.9)
        if reach > 0.05:
            R, A = sa["R"], geo["A"]
            rays = []
            for k in range(8):
                a = -math.pi / 2 + math.pi / 5 / 2 + k * TAU / 8
                long_ = 1.0 if k % 2 == 0 else 0.6
                d0, d1 = R * 0.9, R * (0.9 + 3.6 * long_ * reach)
                rays.append([sa["at"][0] + d0 * math.cos(a), sa["at"][1] + d0 * math.sin(a) / A,
                             float(tint(star * 0.9 + 0.1, T_GOLD)),
                             sa["at"][0] + d1 * math.cos(a), sa["at"][1] + d1 * math.sin(a) / A, float(tint(0.1, T_GOLD))])
            lines.append(np.array(rays))
    # The shooting star: its tail in two halves (pale blue, then white), a small bright head.
    met = _meteor(st, t, dr, dc, float(geo["A"]))
    if met is not None:
        head, tail, b = met
        mid = 0.45 * tail + 0.55 * head
        lines.append(np.array([[tail[0], tail[1], float(tint(0.12 * b, T_SKY)), mid[0], mid[1], float(tint(0.55 * b, T_SKY))],
                               [mid[0], mid[1], float(tint(0.55 * b, T_SNOW)), head[0], head[1], float(tint(b, T_SNOW))]]))
        points.append(np.array([[head[0], head[1], float(tint(b, T_SNOW)), DISC_KIND + max(0.7, 0.003 * H)]]))
    # The snow, in its three depths.
    sn = _snow(ctx, st, dr, dc, geo["sh"])
    layer = sn[:, 2].astype(np.int64)
    points.append(np.column_stack([sn[:, 0], sn[:, 1], tint(np.take(SNOW_LIGHT, layer), T_SNOW),
                                   DISC_KIND + np.where(layer == 2, max(0.9, 0.0055 * H), max(0.6, 0.0025 * H))]))
    lut = ctx.ramp(LO + (1.0 - LO) * np.arange(17, dtype=np.float32) / 16.0)
    vals, st["gpu_bytes"] = points_frame(dc, dr, lut, 0.01, 0, (), points=np.concatenate(points),
                                         lines=np.concatenate(lines))
    vals[7] = 1.0 if own else 0.0                       # the lights carry their tint (PointsGpu uTints)
    return vals


def christmas_tree_gpu_bytes(ctx: Ctx, town: bool) -> bytes:
    """After ``christmas_tree_gpu``: this frame's segments and points, lit."""
    st = ctx.state.get("christmas")
    return b"" if st is None else st.get("gpu_bytes", b"")


@mode("Christmas Tree", group="lofi", after="Higanbana",
      blurb="a giant Christmas tree, dressed and lit from the star down when it comes up: every melody note lights its bulbs, the chord warms the tree, every beat runs a wave of light up to the star")
def christmas_tree(ctx: Ctx):
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 24 or dc < 32:
        return empty(ctx.w, ctx.h)
    st = _state(ctx)
    sc = _scene(st, dr, dc, float(ctx.dot_aspect))
    _tick(ctx, st, wait=True)
    if st["drawn"] is None:
        st["drawn"] = _draw(sc, 1.0, dr, dc)            # the whole tree, once: only its light changes
        st["drawn_p"] = 1.0
    own = ctx.paint == "christmas"
    mask, light, tint = _paint(ctx, st, sc, st["drawn"], dr, dc, own)
    codes = pack_braille(mask)
    if own:
        # The tree's own colours: the widget paints with ``paint_table``, a group a tint.
        level = np.rint(np.clip(light, 0.0, 1.0) * (PAINT_LEVELS - 1)).astype(np.int32)
        return codes, tint.astype(np.int32) * PAINT_LEVELS + level
    q = np.round(np.clip(light, 0.0, 1.0) * 16.0) * (1.0 / 16.0)
    cidx = ctx.ramp(LO + (1.0 - LO) * q)
    return codes, cidx
