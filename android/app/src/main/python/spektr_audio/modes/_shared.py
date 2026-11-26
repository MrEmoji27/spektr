"""Shared geometry and layout helpers for render modes."""

from __future__ import annotations

import math
from functools import lru_cache

import numpy as np

from ..palette import Palette, _to_linear, hex_to_rgb
from ..render import SPACE
from . import Ctx


def band_columns(w: int, n: int) -> tuple:
    """Map each terminal column to a band index, with gutters that fit."""
    def layout(gutters_after: int) -> tuple | None:
        """Spread n bands over w columns, gutters after every k-th band."""
        gaps = (n - 1) // gutters_after
        usable = w - gaps
        if usable < 2 * n:
            return None
        base, extra = divmod(usable, n)

        col_band = np.zeros(w, dtype=np.int32)
        active = np.zeros(w, dtype=bool)
        x = 0
        for b in range(n):
            width = base + (1 if b < extra else 0)
            end = min(w, x + width)
            col_band[x:end] = b
            active[x:end] = True
            x = end
            if b < n - 1 and (b + 1) % gutters_after == 0:
                x += 1
            if x >= w:
                break
        return col_band, active

    for step in (1, 2, n):
        got = layout(step)
        if got is not None:
            return got

    if w > 1:
        col_band = np.rint(np.arange(w) * ((n - 1) / (w - 1))).astype(np.int32)
    else:
        col_band = np.zeros(w, dtype=np.int32)
    return col_band, np.ones(w, dtype=bool)


@lru_cache(maxsize=64)
def smooth_columns(w: int, n: int) -> tuple:
    """Continuous column -> band position, for gapless interpolated modes."""
    pos = np.linspace(0.0, n - 1, w)
    idx = np.floor(pos).astype(np.int32)
    idx = np.clip(idx, 0, n - 1)
    nxt = np.clip(idx + 1, 0, n - 1)
    frac = pos - idx
    frac = (1.0 - np.cos(frac * np.pi)) * 0.5
    return idx, nxt, frac


def spread(levels: np.ndarray, w: int) -> np.ndarray:
    """Band levels -> one interpolated level per terminal column."""
    n = len(levels)
    idx, nxt, frac = smooth_columns(w, n)
    return levels[idx] * (1.0 - frac) + levels[nxt] * frac


#: A scene is laid out for a screen at least this wide for its height (3:2).
SCENE_WIDE = 1.5


def scene_height(dr: int, dc: int, aspect: float) -> float:
    """The height, in dots, a landscape scene sizes its things by (a tower, a moon, a hill, a
    building). On a screen 3:2 or wider it is the screen's own height. On a taller one (a phone held
    upright, a narrow pane) it is what the height would be at 3:2 for this width, so a tower stays
    a tower and does not grow out of the side of the picture; where things stand still goes by the
    real height, so the scene gets more sky. ``aspect`` is a dot's height over its width."""
    return min(float(dr), dc / (max(aspect, 1e-6) * SCENE_WIDE))


#: A scene's specks (a star, a grain of sand) are one block of dots per this much scene height.
SPECK_SCENE = 400


def speck_block(sh: float) -> int:
    """How many dots a side a scene's speck is: 1 up to double detail on a maximized terminal, 2 at
    fine. Specks picked a dot each would multiply with the detail (four times the stars, each a
    quarter the size); picked a block each they stay the same sky."""
    return max(1, round(sh / SPECK_SCENE))


def speck_grid(dr: int, dc: int, s: int):
    """The block grid's rows and columns, and a function spreading a block array over the dots."""
    br, bc = -(-dr // s), -(-dc // s)

    def spread_blocks(a: np.ndarray) -> np.ndarray:
        return a if s == 1 else np.repeat(np.repeat(a, s, 0), s, 1)[:dr, :dc]

    return br, bc, spread_blocks


def empty(w: int, h: int) -> tuple[np.ndarray, np.ndarray]:
    return (
        np.full((h, w), SPACE, dtype=np.int32),
        np.zeros((h, w), dtype=np.int32),
    )


_LUMA = np.array([0.2126, 0.7152, 0.0722])


def bg_contrast(palette: Palette) -> np.ndarray:
    """WCAG contrast of every ramp entry against the theme's own background."""
    lum = _to_linear(np.asarray(palette.rgb, dtype=np.float64)) @ _LUMA
    bg = hex_to_rgb(palette.theme.bg or "#000000")
    lb = float(_to_linear(np.array(bg, dtype=np.float64)) @ _LUMA)
    return (np.maximum(lum, lb) + 0.05) / (np.minimum(lum, lb) + 0.05)


def contrast_ramp(palette: Palette, values, faint: float = 1.8) -> np.ndarray:
    """Ramp indices for 0..1 *brightness*, measured against the background."""
    cr = bg_contrast(palette)
    lo = int(np.argmin(np.abs(cr - faint)))
    hi = int(np.argmax(cr))
    v = np.clip(np.asarray(values, dtype=np.float32), 0.0, 1.0)
    return np.rint(lo + (hi - lo) * v).astype(np.int32)


def polar_grid(ctx: Ctx):
    """``(dist, turn, max_r)`` over the dot grid, cached per size."""
    dr, dc = ctx.dot_rows, ctx.dot_cols

    def build():
        cx, cy = dc / 2.0, dr / 2.0
        x_scale = cy / max(cx, 1.0)
        xs = (np.arange(dc, dtype=np.float32) - cx) * x_scale
        ys = np.arange(dr, dtype=np.float32) - cy
        dx = xs[None, :]
        dy = ys[:, None]
        dist = np.sqrt(dx * dx + dy * dy).astype(np.float32)
        ang = np.arctan2(dy + np.zeros_like(dx), dx + np.zeros_like(dy))
        ang = np.where(ang < 0, ang + 2 * math.pi, ang).astype(np.float32)
        turn = (ang / np.float32(2 * math.pi)).astype(np.float32)
        return dist, turn, max(1.0, cy - 1.0)

    return ctx.scratch("polar", build)


def angular_lut(ctx: Ctx, turn: np.ndarray, n: int, spin: float):
    """The pieces behind :func:`angular_bands`: ``(lut, idx)``."""
    steps = 512
    bands = ctx.display_bands(n).astype(np.float32)
    pos = np.linspace(0.0, n, steps, endpoint=False, dtype=np.float32)
    bi = pos.astype(np.int32) % n
    f = pos - np.floor(pos)
    tm = (1.0 - np.cos(f * np.float32(math.pi))) * np.float32(0.5)
    lut = bands[bi] * (1.0 - tm) + bands[(bi + 1) % n] * tm

    offset = np.float32(float(spin) % 1.0)
    idx = ((turn + offset) * np.float32(steps)).astype(np.int32) & (steps - 1)
    return lut, idx


def angular_bands(ctx: Ctx, turn: np.ndarray, n: int, spin: float) -> np.ndarray:
    """Map every dot's angle onto the band set, blended between neighbours."""
    lut, idx = angular_lut(ctx, turn, n, spin)
    return lut[idx]


# The hit bands' edges (audio/hits.py GROUPS), and where the display bands sit: log-spaced from
# about 40 Hz to 14 kHz, as BandPlan lays them out at the default range.
_HIT_EDGES_HZ = (150.0, 500.0, 2500.0, 7000.0)


@lru_cache(maxsize=64)
def hit_band_of(n: int) -> np.ndarray:
    """For each of ``n`` display bands, the hit band it sits in: 0 low .. 4 air."""
    hz = 40.0 * (14000.0 / 40.0) ** (np.arange(n) / max(1, n - 1))
    return np.searchsorted(_HIT_EDGES_HZ, hz).astype(np.int64)


def hit_lift(cidx: np.ndarray, lit: np.ndarray, lift) -> None:
    """Shift lit cells' colours toward the hot end by ``lift`` (0..1, broadcast to ``cidx``).

    The shift scales with how hot a cell already is, plus a quarter of its room to the top: the hot
    parts flare and the cool parts keep the theme's colour. (A flat lift turned whole bars one
    colour.) In place."""
    from ..palette import RAMP_STEPS

    lift = np.broadcast_to(np.asarray(lift, dtype=np.float64), cidx.shape)
    if float(lift.max()) <= 0.004:
        return
    top = RAMP_STEPS - 1
    c = cidx.astype(np.float64)
    steps = np.rint(lift * c + lift * 0.25 * (top - c)).astype(np.int32)
    np.copyto(cidx, np.minimum(cidx + steps, top).astype(cidx.dtype), where=lit)


def hit_cols(ctx, n_cols: int) -> np.ndarray:
    """Each of ``n_cols`` columns of a left-to-right spectrum: its hit band's light, 0..1, softened
    across a sixteenth of the width so neighbouring bands blend. Zeros without hits."""
    if ctx.hits is None or n_cols <= 0:
        return np.zeros(max(0, n_cols), dtype=np.float32)
    env = ctx.hit_env()
    n = 32
    per = env[hit_band_of(n)][np.minimum((np.arange(n_cols) * n) // n_cols, n - 1)]
    k = max(1, n_cols // 16)
    if n_cols > k:
        per = np.convolve(np.pad(per, k, mode="edge"), np.ones(2 * k + 1) / (2 * k + 1), "valid")
    return per.astype(np.float32)


#: Families whose reaction to the hits is laid over the finished picture (``hit_post``), so the
#: modes' own code, and their 0.6 motion, stay as they were (the Chladni lesson, 2026-11-04).
#: (kick pump, hat glitter, how bright a cell must be to glitter) per family: stars twinkle (any
#: star, they are sparse and dim), storms hit hard, scenes stay calm; on dense fields only the bright
#: half glitters, or it reads as noise. Lyric modes are left out on purpose: words must stay readable.
POST_MIX = {
    "fields": (0.25, 0.05, 0.5),
    "scenes": (0.20, 0.03, 0.5),
    "cosmos": (0.15, 0.30, 0.0),
    "lofi": (0.20, 0.05, 0.4),
    "wild": (0.30, 0.05, 0.5),
    "jp": (0.25, 0.0, 1.0),      # beat-first: the kick only, nothing between the beats
}
POST_GROUPS = frozenset(POST_MIX)
_BLANK = (32, 0x2800)


def hit_post(m, ctx, out):
    """The kick pumps the picture's colours, snares and hats glitter a sprinkle of its lit cells,
    a change lifts it a moment. Only for ``POST_GROUPS`` and with a hit reading; works on copies,
    as some modes hand back arrays they keep."""
    if ctx.hits is None or getattr(m, "group", None) not in POST_GROUPS or getattr(m, "is_plugin", False):
        return out
    from ..palette import RAMP_STEPS
    from ..render import noise

    codes, cidx = out[0], out[1]
    env = ctx.hit_env().astype(np.float64)
    st = ctx.scratch("_post", lambda: {"change": -1e9, "avg": np.zeros(5)})
    if ctx.changed():
        st["change"] = ctx.t
    # By the pop over each band's last half second, not its light: on dense music the light
    # barely goes dark and the pump became a steady tint (Plasma lost its theme to orange).
    st["avg"] += (env - st["avg"]) * (1.0 - np.exp(-max(ctx.dt, 0.0) / 0.5))
    pop = np.clip(env - 0.6 * st["avg"], 0.0, 1.0)
    flash = max(0.0, 1.0 - (ctx.t - st["change"]) / 0.3) * 0.4
    pump, sprinkle, bright = POST_MIX[m.group]
    lift = pump * float(pop[0]) + flash
    shine = float(max(pop[3], pop[4]))
    if lift <= 0.004 and shine <= 0.05:
        return out
    lit = (codes != _BLANK[0]) & (codes != _BLANK[1])
    cidx = cidx.copy()
    hit_lift(cidx, lit, lift)
    if shine > 0.05:
        # A sprinkle of the already bright cells, not any lit cell: on a field where everything
        # is lit, glitter anywhere reads as noise.
        top = RAMP_STEPS - 1
        glitter = lit & (cidx >= int(top * bright)) & (noise(codes.shape, ctx.frame + 977) < sprinkle * shine)
        cidx[glitter] = top
    return (codes, cidx) + tuple(out[2:])
