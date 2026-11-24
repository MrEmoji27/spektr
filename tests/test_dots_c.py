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
