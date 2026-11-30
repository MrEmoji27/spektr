"""A mask grown by a few dots, for the tests that compare two pictures. numpy only: scipy is
not a dependency, and a clean Linux install does not have it (2026-11-30)."""
import numpy as np


def binary_dilation(mask: np.ndarray, iterations: int = 1) -> np.ndarray:
    """``mask`` grown one dot up, down, left and right, ``iterations`` times (scipy's default)."""
    out = np.asarray(mask, dtype=bool).copy()
    for _ in range(iterations):
        grown = out.copy()
        grown[1:] |= out[:-1]
        grown[:-1] |= out[1:]
        grown[:, 1:] |= out[:, :-1]
        grown[:, :-1] |= out[:, 1:]
        out = grown
    return out
