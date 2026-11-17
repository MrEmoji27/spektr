"""The classic morph, sped up 2026-11-17, draws the same picture as before.

`_warp` moved each picture with two take_along_axis passes and `_reached` scattered a compare over
the cells pushed off the frame: 27 ms a frame at double detail (380x96 cells). Now one flat gather
and one compare, in kept buffers: 13 ms. The old two are kept here as the reference.
"""
from __future__ import annotations

import numpy as np
import pytest

from spektr_audio import dissolve


def _reached_before(src_y, src_x, rank, work=None):
    rows = src_y.shape[0]
    over = np.maximum(-src_y, src_y - (rows - 1.0)) / max(2.0, dissolve.EDGE * rows)
    if src_x is not None:
        cols = src_x.shape[1]
        over = np.maximum(
            over, np.maximum(-src_x, src_x - (cols - 1.0)) / max(2.0, dissolve.EDGE * cols)
        )
    if rank is None:
        return over <= 0.0
    outside = np.flatnonzero((over > 0.0).ravel())
    keep = np.ones(src_y.shape, dtype=bool)
    keep.ravel()[outside] = over.ravel()[outside] <= rank.ravel()[outside]
    return keep


def _warp_before(arrays, centre, spread, centre_t, spread_t, across=None, rank=None):
    rows = arrays[0].shape[0]
    ys = np.arange(rows, dtype=np.float32)[:, None]
    src = centre + (ys - centre_t) * (spread / spread_t)
    idx = np.rint(np.clip(src, 0.0, rows - 1.0)).astype(np.int32)
    near = None
    if across is not None:
        near = np.rint(np.clip(across, 0.0, arrays[0].shape[1] - 1.0)).astype(np.int32)
    keep = _reached_before(src, across, rank)
    moved = []
    for a in arrays:
        out = np.take_along_axis(a, idx, axis=0)
        if near is not None:
            out = np.take_along_axis(out, near, axis=1)
        moved.append(out)
    return tuple(moved), keep


def _picture(rng, rows, cols, kind):
    """Ink in a box somewhere, so the columns and the frame both have moving to do."""
    top, left = rng.random() * 0.6, rng.random() * 0.6
    width = 0.05 + rng.random() * 0.9
    lit = rng.random((rows, cols)) < 0.6
    lit[: int(rows * top)] = False
    lit[:, : int(cols * left)] = False
    lit[:, int(cols * min(1.0, left + width)):] = False
    if kind == "braille":
        codes = np.where(lit, 0x2800 + rng.integers(1, 256, (rows, cols)), 0x2800)
    else:
        codes = np.where(lit, ord("#"), ord(" "))
    out = (codes.astype(np.int32), rng.integers(0, 32, (rows, cols)).astype(np.int32))
    if kind == "triple":
        out += (rng.integers(0, 32, (rows, cols)).astype(np.int32),)
    return out


PAIRS = [("braille", "braille"), ("cells", "cells"), ("triple", "triple"),
         ("braille", "triple"), ("cells", "braille")]


@pytest.mark.parametrize("old_kind,new_kind", PAIRS)
def test_the_classic_morph_draws_what_it_drew_before(monkeypatch, old_kind, new_kind):
    rng = np.random.default_rng(len(old_kind) * 7 + len(new_kind))
    cases = []
    for rows, cols in ((24, 80), (7, 13), (48, 190)):
        for _ in range(3):
            old = _picture(rng, rows, cols, old_kind)
            new = _picture(rng, rows, cols, new_kind)
            cases.append((old, new, rng.random(64)))
    cases.append((cases[0][0], (np.full_like(cases[0][1][0], cases[0][1][0].min()),) + cases[0][1][1:],
                  rng.random(64)))                   # a blank picture on one side
    style_of = lambda levels: dissolve.Style(sweep=dissolve.SWEEP, wavefront=dissolve.WAVEFRONT,
                                            levels=levels, handover=dissolve.CLASSIC_HANDOVER)
    blends = [(old, new, dissolve.ease(p), gather, push, style_of(levels))
              for old, new, levels in cases
              for p in (0.02, 0.2, 0.45, 0.7, 0.97)
              for gather in (0.0, dissolve.GATHER)
              for push in (0.0, 0.2)]
    now = [dissolve.blend(o, n, p, gather=g, push=u, style=s) for o, n, p, g, u, s in blends]
    monkeypatch.setattr(dissolve, "_warp", _warp_before)
    for (o, n, p, g, u, s), got in zip(blends, now):
        want = dissolve.blend(o, n, p, gather=g, push=u, style=s)
        assert len(got) == len(want)
        for a, b in zip(got, want):
            assert np.array_equal(a, b), (o[0].shape, p, g, u)


def test_the_rank_is_cached_and_cannot_be_written():
    a = dissolve._rank(40, 60)
    assert dissolve._rank(40, 60) is a
    with pytest.raises(ValueError):
        a[0, 0] = 0.5
