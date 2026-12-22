"""The C dot kernels (render/_dots.c) give the numpy versions' values, bit for bit."""
from __future__ import annotations

import numpy as np
import pytest

from spektr_audio.render import render as R

pytestmark = pytest.mark.skipif(R._c is None, reason="C dot kernels not built")


def _numpy(fn, *args, monkeypatch):
    with monkeypatch.context() as m:
        m.setattr(R, "_c", None)
        return fn(*args)


@pytest.mark.parametrize("shape", [(400, 760), (40, 22), (43, 23), (4, 2), (8, 6)])
def test_pack_braille_matches_numpy(shape, monkeypatch):
    rng = np.random.default_rng(sum(shape))
    for p in (0.0, 0.1, 0.5, 1.0):
        dots = rng.random(shape) < p
        got = R.pack_braille(dots)
        want = _numpy(R.pack_braille, dots, monkeypatch=monkeypatch)
        assert got.dtype == want.dtype and np.array_equal(got, want)


@pytest.mark.parametrize("dtype", [np.float32, np.float64])
@pytest.mark.parametrize("shape", [(400, 760), (41, 23), (4, 2)])
def test_cell_max_matches_numpy_nan_included(shape, dtype, monkeypatch):
    rng = np.random.default_rng(7)
    field = (rng.random(shape) * 2 - 0.5).astype(dtype)
    field[rng.random(shape) < 0.01] = np.nan
    field[rng.random(shape) < 0.01] = -0.0
    got = R.cell_max(field)
    want = _numpy(R.cell_max, field, monkeypatch=monkeypatch)
    assert got.dtype == want.dtype
    assert np.array_equal(got, want, equal_nan=True)
    assert np.array_equal(np.signbit(got), np.signbit(want))


@pytest.mark.parametrize("seed", [0, 1, 12345, -7, 2**40 + 3])
@pytest.mark.parametrize("shape", [(400, 760), (1, 1), (17, 3)])
def test_noise_matches_numpy(shape, seed, monkeypatch):
    got = R._noise_bits(shape, seed)
    want = _numpy(R._noise_bits, shape, seed, monkeypatch=monkeypatch)
    assert got.dtype == want.dtype and np.array_equal(got, want)


def test_a_strided_view_takes_the_numpy_path_and_still_agrees(monkeypatch):
    rng = np.random.default_rng(3)
    big = rng.random((80, 40)) < 0.4
    view = big[:, ::2]
    assert np.array_equal(R.pack_braille(view), _numpy(R.pack_braille, view, monkeypatch=monkeypatch))


@pytest.mark.parametrize("shape", [(100, 380), (12, 40), (3, 5)])
def test_zoom_braille_matches_numpy_and_moves_dots_not_cells(shape, monkeypatch):
    """The wild slam's punch: dot for dot, so a one-dot line stays one dot wide."""
    rng = np.random.default_rng(sum(shape))
    h, w = shape
    codes = (0x2800 + rng.integers(0, 256, shape)).astype(np.int32)
    codes[rng.random(shape) < 0.1] = 32
    codes[rng.random(shape) < 0.02] = ord("A")
    for scale, shift in ((1.0, 0.0), (1.13, 0.0), (1.06, 5.3), (1.3, -2.0)):
        c0 = (h * 4 - 1) / 2.0
        rows = np.clip(np.rint(c0 + (np.arange(h * 4) - c0) / scale), 0, h * 4 - 1).astype(np.int64)
        c1 = (w * 2 - 1) / 2.0
        cols = np.clip(np.rint(c1 + (np.arange(w * 2) - c1 - shift) / scale), 0, w * 2 - 1).astype(np.int64)
        got = R.zoom_braille(codes, rows, cols)
        want = _numpy(R.zoom_braille, codes, rows, cols, monkeypatch=monkeypatch)
        assert got.dtype == want.dtype and np.array_equal(got, want)
    # The identity maps give the picture back, spaces and letters as empty braille.
    ident = R.zoom_braille(codes, np.arange(h * 4), np.arange(w * 2))
    blank = (codes == 32) | (codes == ord("A"))
    assert np.array_equal(ident[~blank], codes[~blank]) and (ident[blank] == 0x2800).all()


@pytest.mark.parametrize("shape", [(400, 760), (43, 23), (4, 2)])
def test_table_cells_matches_the_field_it_never_writes(shape, monkeypatch):
    rng = np.random.default_rng(sum(shape))
    numbers = rng.integers(0, 65536, shape).astype(np.uint16)
    numbers.flat[0], numbers.flat[-1] = 0, 65535
    table = np.where(rng.random(65536) < 0.6, 0.0, rng.random(65536)).astype(np.float32)
    table[:3] = np.float32(0.03)                              # on the floor is not above it
    got = R.table_cells(numbers, table, 0.03)
    want = _numpy(R.table_cells, numbers, table, 0.03, monkeypatch=monkeypatch)
    for g, w in zip(got, want):
        assert g.dtype == w.dtype and np.array_equal(g, w)


def test_table_cells_refuses_a_table_a_number_could_read_past():
    codes, light = np.empty((1, 1), dtype=np.int32), np.empty((1, 1), dtype=np.float32)
    with pytest.raises(ValueError):
        R._c.table_cells(np.zeros((4, 2), dtype=np.uint16), np.zeros((1, 100), dtype=np.float32), 0.03, codes, light)
