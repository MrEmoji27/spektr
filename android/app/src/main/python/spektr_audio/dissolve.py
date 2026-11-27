"""Dissolve one mode's frame into another's."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from . import bluenoise
from .render import BRAILLE_BASE, BRAILLE_BITS, SPACE, pack_braille

SECONDS = 0.9

FAMILY_SECONDS = 0.5

GATHER = 0.22

TRAVEL = 0.80

HANDOVER = (0.22, 0.98)

CLASSIC_HANDOVER = (0.30, 0.90)

PUSH = 0.06
PUSH_MAX = 0.25

SLACK = 0.0025

EDGE = 0.04

MASK = 32

SWEEP = 0.15

SWEEP_FAMILY = 0.35

OVERSHOOT = 0.03

ARRIVE = 0.85

SWAY = 0.02

WAVEFRONT = 0.15

MUSIC = 0.5

ENTRANCES = {
    "spectrum": "rise",
    "jp": "rise",
    "stereo": "rise",
    "lofi": "fall",
    "scope": "draw",
    "lyric": "draw",
    "particles": "burst",
    "cosmos": "burst",
    "fields": "ripple",
    "scenes": "dive",
    "wild": "clash",
}
ENTRANCE_NAMES = ("rise", "fall", "draw", "burst", "ripple", "dive", "clash")

ENTRANCE_FRONT = 0.85

ENTRANCE_PUSH = 0.5

RIPPLE_RINGS = 3.0
RIPPLE_DEPTH = 0.12

CLASH_LEAN = 0.3
CLASH_JAG = 0.1

FADE_BY = 0.75

GROW_HOLD = 0.55

# The swarm morph (settings: morph "swarm"): half the old picture's dots fly to the new one.
SWARM_SHARE = 0.5       # this share of the old picture's dots take off...
SWARM_STAGGER = 0.35    # ...setting off over this much of the morph, left to right
SWARM_LAND = 0.9        # and every one has landed by here
SWARM_ARC = 0.12        # how high they arc on the way, as a share of the frame's height
SWARM_BUILD = (0.3, 1.0)    # the new picture draws in around them, in blue-noise order, over this
SWARM_FADE = 0.6        # the dots that stay behind are gone by here


@dataclass(frozen=True)
class Style:
    """How a morph moves, as opposed to what it changes."""

    sweep: float = SWEEP
    wavefront: float = WAVEFRONT
    overshoot: float = OVERSHOOT
    sway: float = SWAY
    levels: np.ndarray | None = None
    music: float = MUSIC
    entrance: str | None = None
    travel: bool = True
    handover: tuple[float, float] = HANDOVER


def ease(p):
    """Smoothstep: start and finish gently, travel quickly in the middle."""
    p = np.clip(p, 0.0, 1.0)
    return p * p * (3.0 - 2.0 * p)


def _curve(u, over: float = -1.0):
    """Where the travel has got to at ``u``, its own clock from 0 to 1."""
    over = OVERSHOOT if over < 0.0 else over
    if over <= 0.0:
        return ease(u)
    settle = np.clip((u - ARRIVE) / (1.0 - ARRIVE), 0.0, 1.0)
    return ease(np.minimum(u, ARRIVE) / ARRIVE) + over * np.sin(np.pi * settle) ** 2


def _sweep(cols: int, levels: np.ndarray | None = None,
           music: float = MUSIC) -> np.ndarray:
    """Where each column sits in a sweep: 0 leads, 1 trails."""
    q = np.arange(cols, dtype=np.float32) / max(1, cols - 1)
    if levels is None or music <= 0.0 or len(levels) == 0:
        return q
    mean = float(levels.mean())
    if mean <= 1e-6:
        return q
    bands = len(levels)
    band = np.minimum((q * bands).astype(np.intp), bands - 1)
    loud = np.asarray(levels, dtype=np.float32) / mean
    return np.clip(q - music * (loud[band] - 1.0), 0.0, 1.0)


def _travel(progress: float, push: float = 0.0, sweep: float = 0.0,
            delay: np.ndarray | None = None, over: float = -1.0):
    """Progress through the shapes' move: done before the colours are."""
    if delay is None:
        return _curve(min(1.0, progress / TRAVEL + push), over)
    span = TRAVEL - sweep
    return _curve(
        np.clip((progress - sweep * delay) / span + push, 0.0, 1.0), over
    )


def _handover(progress: float, wavefront: float = 0.0,
              delay: np.ndarray | None = None,
              window: tuple[float, float] = HANDOVER):
    """Progress through the swap itself, held back until the ink has moved."""
    lo, hi = window
    if delay is None or wavefront <= 0.0:
        return ease((progress - lo) / (hi - lo))
    return ease((progress + wavefront * (1.0 - delay) - lo) / (hi - lo))


def _order(rows: int, cols: int, entrance: str, aspect: float,
           levels: np.ndarray | None = None, music: float = MUSIC) -> np.ndarray:
    """Where each cell sits in an entrance, 0 first to 1 last."""
    if entrance == "draw":
        return np.broadcast_to(_sweep(cols, levels, music)[None, :],
                               (rows, cols)).astype(np.float32)
    base = _order_base(rows, cols, entrance, aspect)
    if entrance in ("rise", "fall"):
        plain = np.arange(cols, dtype=np.float32) / max(1, cols - 1)
        lead = _sweep(cols, levels, music) - plain
        return np.clip(base + 0.2 * lead[None, :], 0.0, 1.0)
    return base


@lru_cache(maxsize=16)
def _order_base(rows: int, cols: int, entrance: str, aspect: float) -> np.ndarray:
    """The part of an entrance that depends on the frame's size alone."""
    y, x = np.indices((rows, cols), dtype=np.float32)
    if entrance in ("rise", "fall"):
        fy = y / max(1, rows - 1)
        return (1.0 - fy if entrance == "rise" else fy) * np.float32(0.8) + np.float32(0.1)
    dy = (y - (rows - 1) / 2.0) * aspect
    dx = x - (cols - 1) / 2.0
    d = np.hypot(dy, dx)
    d /= max(float(d.max()), 1e-6)
    if entrance == "burst":
        return d
    if entrance == "dive":
        return 1.0 - d
    if entrance == "ripple":
        ring = np.sin(d * np.float32(np.pi * 2.0 * RIPPLE_RINGS)) * np.float32(RIPPLE_DEPTH)
        return np.clip(d * np.float32(1.0 - RIPPLE_DEPTH) + ring
                       + np.float32(RIPPLE_DEPTH / 2), 0.0, 1.0)
    if entrance == "clash":
        fx = x / max(1, cols - 1)
        fy = y / max(1, rows - 1) - np.float32(0.5)
        walk = np.cumsum(np.random.default_rng(0xC1A5).normal(0.0, 1.0, rows))
        walk -= walk.mean()
        walk /= max(float(np.abs(walk).max()), 1e-6)
        jag = (walk.astype(np.float32) * np.float32(CLASH_JAG))[:, None]
        lean = fy * np.float32(CLASH_LEAN)
        left = fx * np.float32(2.0) + lean + jag
        right = (np.float32(1.0) - fx) * np.float32(2.0) + lean - jag
        o = np.minimum(left, right)
        o -= o.min()
        o /= max(float(o.max()), 1e-6)
        return o.astype(np.float32)
    raise ValueError(f"unknown entrance {entrance!r}")


def _arrival(progress: float, style, shape: tuple[int, int], aspect: float,
             push: float = 0.0):
    """Per cell of ``shape``, the rank below which it has handed over."""
    rows, cols = shape
    if style.entrance is None:
        return _handover(progress, style.wavefront,
                         _sweep(cols, style.levels, style.music), style.handover)
    lo, hi = style.handover
    order = _order(rows, cols, style.entrance, aspect, style.levels, style.music)
    span = hi - lo
    t = progress + push * ENTRANCE_PUSH - lo - span * ENTRANCE_FRONT * order
    return ease(t / (span * (1.0 - ENTRANCE_FRONT)))


# The clean morph between two braille pictures, on cells (2026-11-16). A cell's eight dots are the
# eight bits of its code, so "which dots have handed over" is one byte per cell, and the mix is
# three bit operations per cell in place of unpacking both pictures to dots and packing the result.
# Same picture, dot for dot. At double detail (380x100) it was 5.4 ms a frame; see dissolve.md.
_BIT_DY, _BIT_DX = (np.array([int(np.argwhere(BRAILLE_BITS == 1 << i)[0][k]) for i in range(8)]) for k in (0, 1))
_POP = np.array([bin(i).count("1") for i in range(256)], dtype=np.uint8)


def _cells8(grid: np.ndarray) -> np.ndarray:
    """A dot grid as (rows, cols, 8): each cell's dots, in the order of the bits of its braille code."""
    h, w = grid.shape
    return np.ascontiguousarray(grid.reshape(h // 4, 4, w // 2, 2)[:, _BIT_DY, :, _BIT_DX].transpose(1, 2, 0))


def _cols8(per_column: np.ndarray) -> np.ndarray:
    """One value per dot column, as (1, cols, 8)."""
    return per_column.reshape(-1, 2)[:, _BIT_DX][None]


@lru_cache(maxsize=4)
def _rank8(rows: int, cols: int) -> np.ndarray:
    return _cells8(_rank(rows * 4, cols * 2))


@lru_cache(maxsize=16)
def _order_base8(rows: int, cols: int, entrance: str) -> np.ndarray:
    return _cells8(_order_base.__wrapped__(rows * 4, cols * 2, entrance, 1.0))


def prime(rows: int, cols: int) -> None:
    """Build what a clean morph of ``rows`` x ``cols`` cells looks up, ahead of the first one. Its first frame was 3 ms dearer without."""
    _rank8(rows, cols)
    for entrance in ENTRANCE_NAMES:
        if entrance != "draw":
            _order_base8(rows, cols, entrance)


def _arrival8(progress: float, style, rows: int, cols: int, push: float = 0.0) -> np.ndarray:
    """``_arrival`` for the dot grid of ``rows`` x ``cols`` cells, laid out per cell."""
    if style.entrance is None:
        return _cols8(_handover(progress, style.wavefront,
                                _sweep(cols * 2, style.levels, style.music), style.handover))
    lo, hi = style.handover
    span = hi - lo
    if style.entrance == "draw":
        order = _cols8(_sweep(cols * 2, style.levels, style.music))
    else:
        order = _order_base8(rows, cols, style.entrance)
        if style.entrance in ("rise", "fall"):
            plain = np.arange(cols * 2, dtype=np.float32) / max(1, cols * 2 - 1)
            lead = _sweep(cols * 2, style.levels, style.music) - plain
            order = np.clip(order + 0.2 * _cols8(lead), 0.0, 1.0)
    # ease(t / ...) as in _arrival, the same operations in the same order, but in two buffers that
    # are kept: allocating a megabyte five times a frame was most of what this cost.
    p, q = _buffers(order.shape)
    np.multiply(order, span * ENTRANCE_FRONT, out=p)
    np.subtract(progress + push * ENTRANCE_PUSH - lo, p, out=p)
    np.divide(p, span * (1.0 - ENTRANCE_FRONT), out=p)
    np.clip(p, 0.0, 1.0, out=p)
    np.multiply(p, p, out=q)
    np.multiply(p, 2.0, out=p)
    np.subtract(3.0, p, out=p)
    return np.multiply(q, p, out=p)


_SCRATCH: dict = {}


def _buffers(shape: tuple) -> tuple[np.ndarray, np.ndarray]:
    """Two float32 work arrays of ``shape``. One size at a time: the terminal has one."""
    if _SCRATCH.get("shape") != shape:
        _SCRATCH.update(shape=shape, pair=(np.empty(shape, np.float32), np.empty(shape, np.float32)))
    return _SCRATCH["pair"]


_WORK: dict[tuple, tuple] = {}


def _work(shape: tuple, dtype) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Three work arrays of ``shape`` for the classic morph's moves, kept per size and type: it
    moves the dot grid and the cell grid every frame, so one size at a time would thrash."""
    key = (shape, np.dtype(dtype))
    bufs = _WORK.get(key)
    if bufs is None:
        if len(_WORK) >= 6:
            _WORK.clear()
        bufs = _WORK[key] = tuple(np.empty(shape, dtype) for _ in range(3))
    return bufs


def _bytes(dots8: np.ndarray) -> np.ndarray:
    """(rows, cols, 8) booleans as one byte per cell, bit i from dot i."""
    return np.packbits(dots8.reshape(-1), bitorder="little").reshape(dots8.shape[:2])


def _bits(codes: np.ndarray) -> np.ndarray:
    """Each cell's dots as a byte; a cell that is not braille has none."""
    return np.where((codes >= BRAILLE_BASE) & (codes < BRAILLE_BASE + 256), codes - BRAILLE_BASE, 0).astype(np.uint8)


@lru_cache(maxsize=8)
def _rank(rows: int, cols: int) -> np.ndarray:
    """Per cell, its place in the reveal order, in ``[0, 1)``. Cached: read only."""
    rank = bluenoise.tile(bluenoise.mask(MASK), rows, cols)
    rank.flags.writeable = False
    return rank


def _braille_dots(codes: np.ndarray) -> np.ndarray:
    """Unpack braille codepoints into a (rows*4, cols*2) boolean dot grid."""
    h, w = codes.shape
    bits = np.where(
        (codes >= BRAILLE_BASE) & (codes < BRAILLE_BASE + 256),
        codes - BRAILLE_BASE,
        0,
    ).astype(np.int32)
    dots = np.zeros((h * 4, w * 2), dtype=bool)
    for dy in range(4):
        for dx in range(2):
            dots[dy::4, dx::2] = (bits & int(BRAILLE_BITS[dy, dx])) != 0
    return dots


def _braille(codes: np.ndarray) -> bool:
    """Whether every glyph in a frame is a braille codepoint."""
    lit = codes != SPACE
    if not lit.any():
        return False
    in_range = (codes >= BRAILLE_BASE) & (codes < BRAILLE_BASE + 256)
    return bool(np.all(in_range | ~lit))


def _kind(frame: tuple) -> tuple[int, bool]:
    """What two frames have to agree on to be mixed dot for dot."""
    return len(frame), len(frame) == 2 and _braille(frame[0])


def _ink(frame: tuple, dots: bool) -> np.ndarray:
    """A frame's ink, on the grid its picture is moved on."""
    if dots:
        return _braille_dots(frame[0])
    return frame[0] != SPACE


def _ink_onto(frame: tuple, kind: tuple[int, bool], dots: bool) -> np.ndarray:
    """A frame's ink, read on the grid another frame is drawn on."""
    _, braille = kind
    if dots:
        if braille:
            return _braille_dots(frame[0])
        return np.repeat(np.repeat(frame[0] != SPACE, 4, axis=0), 2, axis=1)
    if braille:
        return frame[0] != BRAILLE_BASE
    return frame[0] != SPACE


def _dot_count(dots: np.ndarray) -> np.ndarray:
    """Per cell, how many of its eight dots are set."""
    h, w = dots.shape
    total = np.zeros((h // 4, w // 2), dtype=np.uint8)
    for dy in range(4):
        for dx in range(2):
            total += dots[dy::4, dx::2]
    return total


def _profile(lit: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Where each column's ink sits: how much, its centre, and its spread."""
    rows = lit.shape[0]
    ink = lit.astype(np.float32)
    ys = np.arange(rows, dtype=np.float32)[:, None]
    count = ink.sum(axis=0)
    safe = np.maximum(count, 1.0)
    centre = np.dot(ys.T, ink)[0] / safe
    second = np.dot((ys * ys).T, ink)[0] / safe
    spread = np.sqrt(np.maximum(second - centre * centre, 0.0))
    empty = count < 1.0
    centre = np.where(empty, (rows - 1) * 0.5, centre)
    spread = np.maximum(spread, 1.0)
    return count, centre.astype(np.float32), spread.astype(np.float32)


def _span(count: np.ndarray) -> tuple[float, float, bool]:
    """Where a picture's ink sits across the frame, and whether it has any."""
    total = float(count.sum())
    cols = count.size
    if total < 1.0:
        return (cols - 1) * 0.5, cols * 0.5, False
    xs = np.arange(cols, dtype=np.float64)
    centre = float((count * xs).sum() / total)
    var = float((count * (xs - centre) ** 2).sum() / total)
    return centre, max(float(np.sqrt(max(var, 0.0))), 0.5), True


def _across(cols: int, centre: float, spread: float,
            centre_t: float, spread_t: float) -> np.ndarray | None:
    """Source columns to move a picture's ink to ``centre_t``/``spread_t``."""
    columns = np.arange(cols, dtype=np.float32)
    src = centre + (columns - centre_t) * (spread / spread_t)
    idx = np.rint(np.clip(src, 0.0, cols - 1.0)).astype(np.int32)
    if np.array_equal(idx, columns.astype(np.int32)):
        return None
    if float(np.abs(src - columns).max()) < max(1.0, SLACK * cols):
        return None
    return src[None, :]


def _reached(src_y: np.ndarray, src_x: np.ndarray | None,
             rank: np.ndarray | None, work: tuple | None = None) -> np.ndarray:
    """Which cells of a move land on the frame, and which slide off it. ``work``: two float32
    arrays of ``src_y``'s shape to compute in."""
    rows = src_y.shape[0]
    if work is None:
        work = (np.empty_like(src_y), np.empty_like(src_y))
    over = np.subtract(src_y, rows - 1.0, out=work[0])  # src_y's own type, as before
    np.maximum(over, np.negative(src_y, out=work[1]), out=over)
    over /= max(2.0, EDGE * rows)
    if src_x is not None:
        cols = src_x.shape[1]
        np.maximum(
            over, np.maximum(-src_x, src_x - (cols - 1.0)) / max(2.0, EDGE * cols), out=over
        )
    # A rank is in [0, 1): a cell inside the frame (over <= 0) passes this test too, so one
    # compare does what a scatter over the cells outside did (2026-11-17, same cells).
    return over <= (0.0 if rank is None else rank)


def _warp(arrays: tuple, centre: np.ndarray, spread: np.ndarray,
          centre_t: np.ndarray, spread_t: np.ndarray,
          across: np.ndarray | None = None,
          rank: np.ndarray | None = None) -> tuple:
    """Resample each cell so its column's ink sits at ``centre_t``/``spread_t``."""
    rows, cols = arrays[0].shape
    ys = np.arange(rows, dtype=np.float32)[:, None]
    # The type the old one-line sum came out in: a float64 centre keeps the sum in float64.
    work = _work((rows, cols), np.result_type(ys, centre, centre_t, spread, spread_t))
    src = np.subtract(ys, centre_t, out=work[0])
    src *= spread / spread_t
    src += centre
    keep = _reached(src, across, rank, work[1:])
    # One flat gather per array: row from the column's own move, then the column from the move
    # across. Two take_along_axis passes did the same at three times the cost.
    np.clip(src, 0.0, rows - 1.0, out=src)
    flat = np.rint(src, out=src).astype(np.int32)
    flat *= cols
    flat += np.arange(cols, dtype=np.int32)
    if across is not None:
        near = np.rint(np.clip(across[0], 0.0, cols - 1.0)).astype(np.intp)
        flat = flat[:, near]
    return tuple(a.ravel()[flat] for a in arrays), keep  # indexing, not take(): 3x faster here


def _morph(old: tuple, new: tuple, lit_old: np.ndarray, lit_new: np.ndarray,
           progress: float, gather: float, push: float, rank: np.ndarray,
           style: Style) -> tuple:
    """Both pictures, each moved a share of the way to the other's shape."""
    n_old, c_old, s_old = _profile(lit_old)
    n_new, c_new, s_new = _profile(lit_new)
    lonely = (n_old < 1.0) | (n_new < 1.0)
    c_new = np.where(lonely, c_old, c_new)
    s_new = np.where(lonely, s_old, s_new)
    x_old, w_old, ink_old = _span(n_old)
    x_new, w_new, ink_new = _span(n_new)
    if not ink_old:
        x_old, w_old = x_new, w_new
    elif not ink_new:
        x_new, w_new = x_old, w_old
    cols = n_old.size
    t = _travel(progress, push, style.sweep,
                _sweep(cols, style.levels, style.music), style.overshoot)
    held = np.clip(t, 0.0, 1.0)
    c_t = c_old + (c_new - c_old) * t
    s_t = (s_old + (s_new - s_old) * t) * (
        1.0 - gather * np.sin(np.pi * held)
    )
    mid = float(t.mean())
    in_flight = float(np.sin(np.pi * min(mid, 1.0)))
    x_t = x_old + (x_new - x_old) * mid + style.sway * cols * in_flight
    w_t = w_old + (w_new - w_old) * mid
    return (_warp(old, c_old, s_old, c_t, s_t,
                  _across(cols, x_old, w_old, x_t, w_t), rank),
            _warp(new, c_new, s_new, c_t, s_t,
                  _across(cols, x_new, w_new, x_t, w_t), rank))


def _settle(arrays: tuple, lit_old: np.ndarray, lit_new: np.ndarray,
            progress: float, gather: float, push: float, rank: np.ndarray,
            style: Style) -> tuple:
    """The incoming picture alone, on its way out of the outgoing one's shape."""
    n_old, c_old, s_old = _profile(lit_old)
    n_new, c_new, s_new = _profile(lit_new)
    lonely = (n_old < 1.0) | (n_new < 1.0)
    c_from = np.where(lonely, c_new, c_old)
    s_from = np.where(lonely, s_new, s_old)
    x_old, w_old, ink_old = _span(n_old)
    x_new, w_new, _ = _span(n_new)
    if not ink_old:
        x_old, w_old = x_new, w_new
    cols = n_new.size
    t = _travel(progress, push, style.sweep,
                _sweep(cols, style.levels, style.music), style.overshoot)
    held = np.clip(t, 0.0, 1.0)
    c_t = c_from + (c_new - c_from) * t
    s_t = (s_from + (s_new - s_from) * t) * (
        1.0 - gather * np.sin(np.pi * held)
    )
    mid = float(t.mean())
    in_flight = float(np.sin(np.pi * min(mid, 1.0)))
    x_t = x_old + (x_new - x_old) * mid + style.sway * cols * in_flight
    w_t = w_old + (w_new - w_old) * mid
    return _warp(arrays, c_new, s_new, c_t, s_t,
                 _across(cols, x_new, w_new, x_t, w_t), rank)


def _grow(old: tuple, new: tuple, kind_old: tuple[int, bool],
          kind_new: tuple[int, bool], progress: float, gather: float,
          push: float, style: Style) -> tuple:
    """The incoming picture, starting out in the outgoing picture's shape."""
    rows, cols = new[0].shape
    cells_old = _ink_onto(old, kind_old, False)
    travel = progress * GROW_HOLD if style.entrance is not None else progress
    if kind_new == (2, True):
        dots_new = _ink(new, True)
        (moved,), _ = _settle((dots_new,), _ink_onto(old, kind_old, True),
                              dots_new, travel, gather, push,
                              _rank(*dots_new.shape), style)
        (moved_cidx,), keep = _settle((new[1],), cells_old,
                                      new[0] != BRAILLE_BASE, travel,
                                      gather, push, _rank(rows, cols), style)
        cidx = np.where(keep, moved_cidx, new[1])
        if style.entrance is None:
            return pack_braille(moved), cidx
        rank = _rank(*dots_new.shape)
        arrived = rank < _arrival(progress, style, rank.shape, 1.0, push)
        dots = np.where(arrived, dots_new, moved)
        cidx = np.where(_dot_count(arrived) >= 4, new[1], cidx)
        return pack_braille(dots), cidx
    moved, keep = _settle(new, cells_old, _ink(new, False), travel, gather,
                          push, _rank(rows, cols), style)
    blanks = (SPACE,) + new[1:]
    grown = tuple(np.where(keep, m, f) for m, f in zip(moved, blanks))
    if style.entrance is None:
        return grown
    rank = _rank(rows, cols)
    arrived = rank < _arrival(progress, style, rank.shape, 2.0, push)
    return tuple(np.where(arrived, n, g) for g, n in zip(grown, new))


def _reveal(old: tuple, new: tuple, kind_old: tuple[int, bool],
            kind_new: tuple[int, bool], progress: float, push: float,
            style: Style) -> tuple:
    """The new picture behind the front; ahead of it, the old one fading."""
    fade = float(ease(min(1.0, progress / FADE_BY)))
    if kind_old == kind_new == (2, True):
        rows, cols = new[0].shape
        rank = _rank8(rows, cols)
        arrived = _bytes(rank < _arrival8(progress, style, rows, cols, push))
        kept = _bytes(rank < np.float32(1.0 - fade))
        showing_new = _bits(new[0]) & arrived
        showing_old = _bits(old[0]) & ~arrived & kept
        codes = (showing_new | showing_old).astype(np.int32) + BRAILLE_BASE
        own = _POP[showing_new] >= _POP[showing_old]
        return codes, np.where(own, new[1], old[1])
    rows, cols = new[0].shape
    rank = _rank(rows, cols)
    cells = rank < _arrival(progress, style, rank.shape, 2.0, push)
    kept = ~cells & (rank < np.float32(1.0 - fade))
    gone = ~cells & ~kept
    if len(new) == len(old):
        out = [np.where(cells, n, o) for o, n in zip(old, new)]
        out[0] = np.where(gone, SPACE, out[0])
        for i in range(1, len(out)):
            out[i] = np.where(gone, new[i], out[i])
        return tuple(out)
    codes = np.where(cells, new[0], np.where(kept, old[0], SPACE))
    fg = np.where(cells | gone, new[1], old[1])
    if len(new) == 2:
        return codes, fg
    return codes, fg, new[2]


def _refit(frame: tuple, shape: tuple[int, int]) -> tuple:
    """An old frame resampled onto a new cell shape, after a resize."""
    rows, cols = shape
    h, w = frame[0].shape
    ry = np.minimum((np.arange(rows) * h) // rows, h - 1)
    rx = np.minimum((np.arange(cols) * w) // cols, w - 1)
    return tuple(a[ry][:, rx] for a in frame)


def _dots(old: tuple, new: tuple, progress: float, gather: float,
          push: float, style: Style) -> tuple:
    """Both frames braille, so the dissolve happens inside the cells too."""
    codes_old, codes_new = old[0], new[0]
    rows, cols = codes_old.shape
    dots_old = _braille_dots(codes_old)
    dots_new = _braille_dots(codes_new)
    rank = _rank(rows * 4, cols * 2)
    ((moved_old,), keep_old), ((moved_new,), keep_new) = _morph(
        (dots_old,), (dots_new,), dots_old, dots_new, progress, gather, push,
        rank, style,
    )
    warped_old = moved_old & keep_old
    warped_new = moved_new & keep_new
    arrived = rank < _arrival(progress, style, rank.shape, 1.0, push)
    mixed = np.where(arrived, warped_new, warped_old)
    codes = pack_braille(mixed)
    cells_old = codes_old != BRAILLE_BASE
    cells_new = codes_new != BRAILLE_BASE
    ((moved_cidx_old,), cell_keep_old), ((moved_cidx_new,), cell_keep_new) = _morph(
        (old[1],), (new[1],), cells_old, cells_new, progress, gather, push,
        _rank(rows, cols), style,
    )
    cidx_old = np.where(cell_keep_old, moved_cidx_old, old[1])
    cidx_new = np.where(cell_keep_new, moved_cidx_new, new[1])
    new_share = _dot_count(arrived)
    return codes, np.where(new_share >= 4, cidx_new, cidx_old)


def _cells(old: tuple, new: tuple, progress: float, gather: float,
           push: float, style: Style) -> tuple:
    """Frames of one glyph per cell: columns move, the handover is per cell."""
    codes_old, codes_new = old[0], new[0]
    rows, cols = codes_old.shape
    lit_old = codes_old != SPACE
    lit_new = codes_new != SPACE
    rank = _rank(rows, cols)
    (moved_old, keep_old), (moved_new, keep_new) = _morph(
        old, new, lit_old, lit_new, progress, gather, push, rank, style,
    )
    warped_old = tuple(np.where(keep_old, m, f)
                       for m, f in zip(moved_old, (SPACE,) + old[1:]))
    warped_new = tuple(np.where(keep_new, m, f)
                       for m, f in zip(moved_new, (SPACE,) + new[1:]))
    cells = rank < _arrival(progress, style, rank.shape, 2.0, push)
    return tuple(np.where(cells, n, o) for o, n in zip(warped_old, warped_new))


def blend(old: tuple, new: tuple, progress: float,
          gather: float = GATHER, push: float = 0.0,
          style: Style | None = None) -> tuple:
    """The frame part way from ``old`` to ``new``."""
    if progress <= 0.0:
        return old
    if progress >= 1.0:
        return new

    if style is None:
        style = Style()
    codes_old, codes_new = old[0], new[0]
    if codes_old.shape != codes_new.shape:
        old = _refit(old, codes_new.shape)

    kind_old, kind_new = _kind(old), _kind(new)
    if not style.travel:
        return _reveal(old, new, kind_old, kind_new, progress, push, style)
    if kind_old != kind_new:
        return _grow(old, new, kind_old, kind_new, progress, gather, push, style)
    if kind_new == (2, True):
        return _dots(old, new, progress, gather, push, style)
    return _cells(old, new, progress, gather, push, style)


class Swarm:
    """One swarm morph: the old picture is read once, at the switch, and never drawn again.

    Half its dots (``SWARM_SHARE``, the lowest blue-noise ranks, so an even half) take off and fly
    to dots of the new picture; the other half fade where they are; the new picture draws in
    around the arrivals. The old mode is not drawn during the morph at all, so a switch costs one
    mode's frame, not two. Fliers keep their order across the frame: the leftmost ink of the old
    picture lands on the leftmost ink of the new one, so the shape travels rather than scatters.
    Braille frames only (``usable``); anything else morphs the clean way."""

    def __init__(self, old: tuple) -> None:
        codes, cidx = old[0], old[1]
        self.shape = codes.shape
        dots = _braille_dots(codes)
        self.R, self.C = R, C = dots.shape
        self.rank = rank = _rank(R, C)
        fly = dots & (rank < SWARM_SHARE)
        self.stay = dots & ~fly
        f = np.flatnonzero(fly.T)                     # column by column: x * R + y
        sx, sy = f // R, f % R
        self.sx, self.sy = sx.astype(np.float32), sy.astype(np.float32)
        n = f.size
        self.q = ((np.arange(n, dtype=np.float32) + 0.5) / max(n, 1)).astype(np.float32)
        self.col = cidx[sy // 4, sx // 2].astype(np.float32)
        jitter = (rank[sy, sx] / SWARM_SHARE).astype(np.float32)
        self.start = SWARM_STAGGER * (0.7 * self.sx / max(C - 1, 1) + 0.3 * jitter)
        self.span = SWARM_LAND - self.start
        self.lift = (0.5 + jitter) * np.float32(SWARM_ARC * R)
        self.old_cidx = cidx

    @staticmethod
    def usable(old, new) -> bool:
        return (old is not None and len(old) == 2 and len(new) == 2
                and old[0].shape == new[0].shape and _braille(old[0]) and _braille(new[0]))

    def frame(self, new: tuple, progress: float) -> tuple:
        if progress >= 1.0:
            return new
        codes, cidx = new[0], new[1]
        rows, cols = codes.shape
        R, C = self.R, self.C
        nd = _braille_dots(codes)
        a, b = SWARM_BUILD
        build = min(1.0, max(0.0, (progress - a) / (b - a)))
        show_new = nd & (self.rank < np.float32(build))
        fade = min(1.0, progress / SWARM_FADE)
        show_old = self.stay & (self.rank >= np.float32(SWARM_SHARE + (1.0 - SWARM_SHARE) * fade))
        grid = show_new | show_old
        cnew = pack_braille(show_new) - BRAILLE_BASE
        cold = pack_braille(show_old) - BRAILLE_BASE
        colour = np.where(_POP[cnew] >= _POP[cold], cidx, self.old_cidx).astype(np.int32)
        if self.sx.size:
            t = np.flatnonzero(nd.T)
            local = np.clip((progress - self.start) / self.span, 0.0, 1.0)
            e = local * local * (3.0 - 2.0 * local)
            if t.size:
                ti = t[np.minimum((self.q * t.size).astype(np.int64), t.size - 1)]
                tx, ty = (ti // R).astype(np.float32), (ti % R).astype(np.float32)
                tcol = cidx[(ti % R) // 4, (ti // R) // 2].astype(np.float32)
                live = slice(None)
            else:
                # Nothing to land on (a silent new mode): they rise and go out on the way.
                tx, ty = self.sx, self.sy - np.float32(0.5 * R)
                tcol = self.col
                live = e < 0.6
            x = self.sx + (tx - self.sx) * e
            y = self.sy + (ty - self.sy) * e - self.lift * np.sin(np.float32(np.pi) * e)
            xi = np.clip(np.rint(x), 0, C - 1).astype(np.int64)[live]
            yi = np.clip(np.rint(y), 0, R - 1).astype(np.int64)[live]
            grid[yi, xi] = True
            c = (self.col + (tcol - self.col) * e)[live]
            colour.reshape(-1)[(yi // 4) * cols + xi // 2] = np.rint(c).astype(np.int32)
        return pack_braille(np.ascontiguousarray(grid)), colour
