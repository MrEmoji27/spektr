"""The points path: a scene the Android app's GPU draws as particles over a background.

A frame is ``POINTS_FLOATS`` float32 and some bytes (``PointsGpu.kt`` reads both):

- floats: design width and height in dots, how many points, how many lines, how many background
  numbers in the bytes, the lit threshold, the background's id, then 0s to 16; the background's
  own 32 numbers; the colour for each sixteenth of light;
- bytes, float32 little end first: each point (column, row, light, kind), each line (column, row,
  light at its start, then the same at its end), the background's numbers (one row of a texture).

Places are in design dots, as floats: the GPU puts a particle between dots where the terminal
rounds it to one. Kinds (``PointsGpu.POINT_FS``): 0 a round dot, 1 a soft flake, 2 a six-armed
crystal, 3 a splash, 4 a spark.
"""
from __future__ import annotations

import numpy as np

POINTS_HEAD = 16
POINTS_BG = 32
POINTS_FLOATS = POINTS_HEAD + POINTS_BG + 17


def points_frame(dc: int, dr: int, lut, threshold: float, bg_id: int, bg_uniforms=(),
                 points=None, lines=None, bg=None) -> tuple[np.ndarray, bytes]:
    """The floats and the bytes of one points frame. ``points`` is (n, 4), ``lines`` (n, 6),
    ``bg`` a 1-D array, ``bg_uniforms`` up to 32 numbers."""
    points = np.zeros((0, 4)) if points is None else np.asarray(points, dtype=np.float64).reshape(-1, 4)
    lines = np.zeros((0, 6)) if lines is None else np.asarray(lines, dtype=np.float64).reshape(-1, 6)
    bg = np.zeros(0) if bg is None else np.asarray(bg, dtype=np.float64).ravel()
    out = np.zeros(POINTS_FLOATS, dtype=np.float64)
    out[:7] = (dc, dr, points.shape[0], lines.shape[0], bg.size, threshold, bg_id)
    u = np.asarray(bg_uniforms, dtype=np.float64).ravel()[:POINTS_BG]
    out[POINTS_HEAD:POINTS_HEAD + u.size] = u
    out[POINTS_HEAD + POINTS_BG:] = np.asarray(lut, dtype=np.float64)
    data = b"".join((points.astype("<f4").tobytes(), lines.astype("<f4").tobytes(), bg.astype("<f4").tobytes()))
    return out.astype(np.float32), data
