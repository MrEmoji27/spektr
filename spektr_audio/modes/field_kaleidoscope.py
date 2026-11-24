"""Full-field modes: waterfall, plasma, and level meters."""

from __future__ import annotations

import math

import numpy as np

from ..render import (
    cell_hilo,
    pack_octant_smooth,
)
from . import Ctx, empty, mode

_UPPER_HALF = ord("▀")


_KAL_NU, _KAL_NR = 512, 128

_KAL_SECTOR_K = 2.0

_KAL_CUTS = 36
_KAL_CHAMBERS = 4

_KAL_LEVELS = 32

_KAL_RIM = 1.45

_KAL_CORE = 0.20

#: Every chamber's fragment codes, sorted: a fragment's number is its code's place in its list.
_KAL_CODE_LIST: list = []

#: Every chamber's cuts as (angle, offset), chamber after chamber, in the order they were made:
#: the first cut is a fragment code's highest bit. The GPU makes the glass from these.
_KAL_CUT_LIST: list = []


def _kal_glass(seed: int) -> tuple[np.ndarray, int]:
    """One chamber of shattered glass, as a fragment index per patch sample."""
    rng = np.random.default_rng(seed)
    u = (np.arange(_KAL_NU, dtype=np.float32) + 0.5) * np.float32(1.0 / _KAL_NU)
    r = (np.arange(_KAL_NR, dtype=np.float32) + 0.5) * np.float32(1.0 / _KAL_NR)
    phi = u * np.float32(2.0 * math.pi)
    px = r[:, None] * np.cos(phi)[None, :]
    py = r[:, None] * np.sin(phi)[None, :]

    code = np.zeros((_KAL_NR, _KAL_NU), dtype=np.int32)
    for _ in range(_KAL_CUTS):
        th = float(rng.uniform(0.0, math.pi))
        d = float(rng.uniform(-0.62, 0.62))
        _KAL_CUT_LIST.append((th, d))
        side = (px * np.float32(math.cos(th))
                + py * np.float32(math.sin(th))) > np.float32(d)
        code = (code << 1) | side

    uniq, flat = np.unique(code.ravel(), return_inverse=True)
    _KAL_CODE_LIST.append(uniq.astype(np.int64))
    return flat.reshape(_KAL_NR, _KAL_NU).astype(np.int32), int(uniq.size)



_KAL_GLASS = [_kal_glass(0x6C1A55 + i) for i in range(_KAL_CHAMBERS)]

_KAL_MAX_CELLS = max(n for _, n in _KAL_GLASS)
_KAL_RNG = np.random.default_rng(0x91A55)
_KAL_FRAG_BAND = _KAL_RNG.integers(0, 8, _KAL_MAX_CELLS).astype(np.int32)
_KAL_FRAG_TONE = _KAL_RNG.uniform(0.30, 1.0, _KAL_MAX_CELLS).astype(np.float32)
_KAL_FRAG_PHASE = _KAL_RNG.uniform(0.0, 2.0 * math.pi, _KAL_MAX_CELLS).astype(np.float32)


def _kal_advance(ctx: Ctx, st: dict):
    """One frame of the music into the tube: the wedge count, the chamber a hit turns to, the spin,
    the shimmer, each fragment's light. Returns (wedges, spin, breathe, each fragment's light, the
    chamber's fragment map). The terminal's drawing and the tablet's GPU (``kaleidoscope_gpu``)
    both start from this."""
    bands8 = ctx.display_bands(8).astype(np.float32)
    total = float(bands8.sum())
    centroid = float((bands8 * np.arange(8)).sum() / total / 7.0) if total > 1e-9 else 0.0
    bass = ctx.range(0.0, 0.18)

    breathe = (1.0 - float(ctx.beat_phase)) ** 2 if ctx.tempo_bpm > 0.0 else 0.0

    onsets = ctx.onsets

    st["kc"] += (8.0 + centroid * 10.0 - st["kc"]) * min(1.0, ctx.dt / 1.2)
    if onsets:
        st["kc"] = float(8.0 + 10.0 * min(1.0, bass * 1.5))
        st["chamber"] = (st["chamber"] + onsets) % _KAL_CHAMBERS
    k = 4 * int(round(st["kc"] / 4.0))
    k = max(8, min(k, 20))

    st["spin"] = (st["spin"] + (0.22 + ctx.energy * 0.8) * max(ctx.dt, 0.0)) % (2 * math.pi)
    if onsets:
        st["spin"] = (st["spin"] + 0.3 * min(onsets, 3)) % (2 * math.pi)
    spin = st["spin"]
    st["shimmer"] = (st["shimmer"] + 1.7 * max(ctx.dt, 0.0)) % (2 * math.pi)

    cell_id, n_cells = _KAL_GLASS[st["chamber"]]
    band = _KAL_FRAG_BAND[:n_cells]
    tone = _KAL_FRAG_TONE[:n_cells]
    shim = 0.80 + 0.20 * np.sin(_KAL_FRAG_PHASE[:n_cells] + np.float32(st["shimmer"]))

    lit = (np.float32(0.35) + np.float32(0.65) * bands8[band] * shim) * tone

    lo = float(lit.min())
    span = max(float(lit.max()) - lo, 1e-4)
    spread = (lit - np.float32(lo)) * np.float32(1.0 / span)

    val = np.float32(0.10) + np.float32(0.90) * spread

    return k, spin, breathe, val, cell_id


def _kaleido(ctx: Ctx, cells: str):
    """A mirrored tube looking at a chamber of broken glass."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 8 or dc < 8:
        return empty(ctx.w, ctx.h)

    from ..render import frac, pack_octant

    def geo():
        cx, cy = (dc - 1) / 2.0, (dr - 1) / 2.0
        hw = dc // 2
        x_scale = cy / max(cx, 1.0)
        ax = np.abs(np.arange(hw, dtype=np.float32) - np.float32(cx)) * np.float32(x_scale)
        ys = np.arange(dr, dtype=np.float32) - np.float32(cy)
        dx = ax[None, :]
        dy = ys[:, None]
        dist = np.sqrt(dx * dx + dy * dy).astype(np.float32)
        ang = np.arctan2(dy, dx).astype(np.float32)
        ang = np.where(ang < 0, ang + np.float32(2 * math.pi), ang).astype(np.float32)
        turn = (ang / np.float32(2 * math.pi)).astype(np.float32)
        r = (dist / max(cy - 1.0, 1.0)).astype(np.float32)
        rr = np.minimum(r * np.float32(1.0 / _KAL_RIM), np.float32(1.0))
        rr = rr * np.float32(1.0 - _KAL_CORE) + np.float32(_KAL_CORE)
        ir = np.minimum((rr * np.float32(_KAL_NR)).astype(np.int32), _KAL_NR - 1)
        return turn, ir, np.empty((dr, dc), dtype=np.float32)

    turn, ir, bright = ctx.scratch("kaleido_geo", geo)
    hw = dc // 2

    st = ctx.scratch("kaleido", lambda: {
        "kc": 8.0, "spin": 0.0, "k": None, "folded": None,
        "chamber": 0, "shimmer": 0.0,
        "lo": 0.10, "hi": 1.0,
    })
    k, spin, breathe, val, cell_id = _kal_advance(ctx, st)
    if st["k"] != k:
        wedge = turn * np.float32(k)
        m = np.floor(wedge).astype(np.int32)
        u = wedge - np.float32(m)
        u = np.where((m & 1) == 0, u, np.float32(1.0) - u)
        st["folded"] = (u * np.float32(min(0.5, _KAL_SECTOR_K / k))).astype(np.float32)
        st["k"] = k
    folded = st["folded"]
    table = val[cell_id]

    src = frac(folded + np.float32(spin / (2 * math.pi)))
    fu = src * np.float32(_KAL_NU)
    iu = fu.astype(np.int32) & (_KAL_NU - 1)
    flat = table.ravel()
    if cells == "ultra":
        t_u = fu - np.floor(fu)
        base = ir * _KAL_NU
        b_half = flat[base + iu]
        edge = b_half * (np.float32(1.0) - t_u) + flat[
            base + ((iu + 1) & (_KAL_NU - 1))
        ] * t_u
        soft = ctx.scratch("kaleido_soft", lambda: np.empty((dr, dc), dtype=np.float32))
        soft[:, :hw] = edge
        soft[:, hw:] = edge[:, ::-1]
    else:
        b_half = flat[ir * _KAL_NU + iu]
        soft = None
    bright[:, :hw] = b_half
    bright[:, hw:] = b_half[:, ::-1]

    oct_codes = None
    if cells == "ultra":
        lo_cell, hi_cell = cell_hilo(bright)
        oct_codes = pack_octant_smooth(soft)
        top, bot = hi_cell, lo_cell
    elif cells == "octant":
        lo_cell, hi_cell = cell_hilo(bright)
        top, bot = hi_cell, lo_cell
    else:
        top = np.maximum(bright[0::4, 0::2], bright[1::4, 0::2])
        top = np.maximum(top, bright[0::4, 1::2])
        top = np.maximum(top, bright[1::4, 1::2])
        bot = np.maximum(bright[2::4, 0::2], bright[3::4, 0::2])
        bot = np.maximum(bot, bright[2::4, 1::2])
        bot = np.maximum(bot, bright[3::4, 1::2])

    field = np.empty((2 * top.shape[0], top.shape[1]), dtype=np.float32)
    field[0::2] = top
    field[1::2] = bot

    flo, fhi = float(field.min()), float(field.max())
    ease = min(1.0, max(ctx.dt, 0.0) * 3.0)
    st["lo"] += (flo - st["lo"]) * ease
    st["hi"] += (fhi - st["hi"]) * ease
    field -= np.float32(st["lo"])
    field *= np.float32(1.0 / max(st["hi"] - st["lo"], 0.05))
    np.clip(field, 0.0, 1.0, out=field)

    field *= np.float32(_KAL_LEVELS)
    np.round(field, 0, out=field)
    field *= np.float32(1.0 / _KAL_LEVELS)

    field *= np.float32(
        (0.34 + 0.66 * min(1.0, ctx.energy * 1.7)) * (1.0 + 0.14 * breathe)
    )

    idx = ctx.ramp(field)
    if oct_codes is not None:
        codes = oct_codes
    elif cells == "octant":
        codes = pack_octant(bright, lo_cell, hi_cell)
    else:
        codes = np.full((ctx.h, ctx.w), _UPPER_HALF, dtype=np.int32)
    return codes, idx[0::2], idx[1::2]


@mode("Kaleidoscope", group="fields",
      blurb="a mirrored tube of stained glass — the wedge count follows the spectrum, beats shake the chamber")
def kaleidoscope(ctx: Ctx):
    return _kaleido(ctx, "half")


@mode("Kaleidoscope (o)", hidden=True, after="Kaleidoscope", group="fields",
      blurb="the same tube at four times the vertical detail — needs a terminal that draws Unicode 16 octants")
def kaleidoscope_fine(ctx: Ctx):
    """Kaleidoscope on octant cells."""
    return _kaleido(ctx, "octant")


@mode("Kaleidoscope Ultra (o)", hidden=True, after="Kaleidoscope (o)", group="fields",
      blurb="the tube with its seams antialiased — the smoothest a terminal gets")
def kaleidoscope_ultra(ctx: Ctx):
    """Kaleidoscope with the staircase taken out of its seams."""
    return _kaleido(ctx, "ultra")


#: Floats in a ``kaleidoscope_gpu`` frame: the head, the colour table.
KAL_GPU_FLOATS = 16 + 17


def kaleidoscope_gpu(ctx: Ctx) -> np.ndarray | None:
    """Kaleidoscope for a GPU (the Android app): the music advanced exactly as for the cells, then
    ``KAL_GPU_FLOATS`` float32; ``kaleidoscope_gpu_bytes`` sends each fragment's light every frame
    and the four chambers of glass once. GridRenderer.KAL_FS folds every pixel into its wedge and
    looks its fragment up at the screen's own detail. ``None`` when small.

    Head: design width and height, the wedge count, the spin, the chamber, how many fragments, the
    picture's low and high (eased toward the lights' own range: the terminal reads them off its
    picture, the GPU path has none), the brightness (energy and the beat's breath), then 0s. Then
    the colour for each sixteenth of light."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    if dr < 8 or dc < 8:
        return None
    st = ctx.scratch("kaleido", lambda: {
        "kc": 8.0, "spin": 0.0, "k": None, "folded": None,
        "chamber": 0, "shimmer": 0.0,
        "lo": 0.10, "hi": 1.0,
    })
    k, spin, breathe, val, _cell_id = _kal_advance(ctx, st)
    ease = min(1.0, max(ctx.dt, 0.0) * 3.0)
    st["lo"] += (float(val.min()) - st["lo"]) * ease
    st["hi"] += (float(val.max()) - st["hi"]) * ease
    st["gpu_val"] = val
    gain = (0.34 + 0.66 * min(1.0, ctx.energy * 1.7)) * (1.0 + 0.14 * breathe)
    head = [dc, dr, k, spin, st["chamber"], val.size, st["lo"], st["hi"], gain, 0, 0, 0, 0, 0, 0, 0]
    lut = np.asarray(ctx.ramp(np.arange(17, dtype=np.float32) / 16.0), dtype=np.float64)
    return np.concatenate([np.asarray(head, dtype=np.float64), lut]).astype(np.float32)


def kaleidoscope_gpu_bytes(ctx: Ctx, town: bool) -> bytes:
    """After ``kaleidoscope_gpu``: each fragment's light, a byte each; with ``town``, then the glass
    the GPU makes itself: every cut as (cos, sin of its angle, offset, 0) float32, 36 a chamber,
    then every chamber's
    sorted fragment codes, int32, 512 slots a chamber (unused slots the largest int32), all little
    end first. A code is a 32-bit int the cuts shift their sides into, the first ones shifted out
    (as the terminal's int32 does), so it is signed and sorts as one."""
    st = ctx.state.get(("kaleido", ctx.w, ctx.h))
    if st is None or "gpu_val" not in st:
        return b""
    out = np.clip(np.rint(st["gpu_val"] * 255.0), 0, 255).astype(np.uint8).tobytes()
    if town:
        th, d = np.asarray(_KAL_CUT_LIST, dtype=np.float64).T
        cuts = np.stack([np.cos(th), np.sin(th), d, np.zeros_like(d)], axis=1).astype("<f4").tobytes()
        codes = np.full((_KAL_CHAMBERS, 512), 2**31 - 1, dtype=np.int64)
        for c, uniq in enumerate(_KAL_CODE_LIST):
            codes[c, :uniq.size] = uniq
        out += cuts + codes.astype("<i4").tobytes()
    return out
