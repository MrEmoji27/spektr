"""A blue-noise rank mask, for dissolving one picture into another."""
from __future__ import annotations

import base64
import threading
from functools import lru_cache

import numpy as np

from ._bluenoise_table import TABLE

SIGMA = 1.5


def _energy(binary: np.ndarray, sigma: float = SIGMA) -> np.ndarray:
    """How crowded each cell is, wrapping at the edges."""
    n = binary.shape[0]
    half = n // 2
    offsets = np.arange(-half, n - half)
    kernel = np.exp(-(offsets ** 2) / (2.0 * sigma * sigma))
    kernel = np.roll(kernel, -half)
    spectrum = np.fft.rfft2(binary)
    blur = np.outer(kernel, kernel)
    return np.fft.irfft2(spectrum * np.fft.rfft2(blur), s=binary.shape)


def _tightest_cluster(energy: np.ndarray, binary: np.ndarray) -> tuple[int, int]:
    masked = np.where(binary == 1, energy, -np.inf)
    return np.unravel_index(int(np.argmax(masked)), energy.shape)


def _largest_void(energy: np.ndarray, binary: np.ndarray) -> tuple[int, int]:
    masked = np.where(binary == 0, energy, np.inf)
    return np.unravel_index(int(np.argmin(masked)), energy.shape)


def _initial_pattern(n: int, seed: int) -> np.ndarray:
    """A scattered starting set, made even by swapping clusters into voids."""
    rng = np.random.default_rng(seed)
    binary = np.zeros((n, n), dtype=np.int8)
    flat = rng.choice(n * n, size=max(1, (n * n) // 10), replace=False)
    binary.flat[flat] = 1
    while True:
        energy = _energy(binary)
        cy, cx = _tightest_cluster(energy, binary)
        binary[cy, cx] = 0
        energy = _energy(binary)
        vy, vx = _largest_void(energy, binary)
        if (vy, vx) == (cy, cx):
            binary[cy, cx] = 1
            return binary
        binary[vy, vx] = 1


_BUILDING = threading.Lock()
SEED = 0x5EED


def mask(n: int = 64, seed: int = SEED) -> np.ndarray:
    """An ``n`` x ``n`` rank mask of floats in ``[0, 1)``, each value once. The sizes the app
    uses come from ``_bluenoise_table`` (made by tools/build_bluenoise.py): making one here
    takes about a second, and at start-up that froze the first frame."""
    with _BUILDING:
        return _mask(n, seed)


@lru_cache(maxsize=8)
def _mask(n: int, seed: int) -> np.ndarray:
    if n < 2 or n & (n - 1):
        raise ValueError("mask size must be a power of two, 2 or larger")
    text = TABLE.get((n, seed))
    if text is None:
        return _make(n, seed)
    rank = np.frombuffer(base64.b64decode("".join(text)), dtype="<u2").reshape(n, n)
    out = rank.astype(np.float64) / float(n * n)
    out.setflags(write=False)
    return out


def _make(n: int, seed: int) -> np.ndarray:
    """Make the mask by void-and-cluster: slow (thousands of small FFTs)."""
    binary = _initial_pattern(n, seed)
    rank = np.zeros((n, n), dtype=np.int32)
    total = n * n

    working = binary.copy()
    for r in range(int(working.sum()) - 1, -1, -1):
        cy, cx = _tightest_cluster(_energy(working), working)
        working[cy, cx] = 0
        rank[cy, cx] = r

    working = binary.copy()
    for r in range(int(binary.sum()), total):
        vy, vx = _largest_void(_energy(working), working)
        working[vy, vx] = 1
        rank[vy, vx] = r

    out = rank.astype(np.float64) / float(total)
    out.setflags(write=False)
    return out


def tile(m: np.ndarray, rows: int, cols: int) -> np.ndarray:
    """The mask repeated to cover a ``rows`` x ``cols`` dot grid."""
    n = m.shape[0]
    return m[np.arange(rows) % n][:, np.arange(cols) % n]
