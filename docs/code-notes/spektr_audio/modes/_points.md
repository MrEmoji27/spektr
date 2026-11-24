# _points.py

One function, `points_frame`: packs a frame for the Android app's points path (`PointsGpu.kt`).

Floats (65): design width and height, how many points, how many lines, how many background
numbers, the lit threshold, the background's id, 0s to 16; the background's own 32 numbers; the
colour table (17). Bytes, float32 little end first: points (column, row, light, kind), lines
(column, row, light at each end), the background's numbers.

Places are floats in design dots: the GPU puts a particle between dots where the terminal rounds
it to one. Kinds: 0 a round dot, 1 a soft flake, 2 a six-armed crystal, 3 a splash, 4 a spark.
Background ids: 0 none, 1 Snow's drifts, 2 Rain's glows, 3 Ember's bed and haze.

Users: Snow, Rain, Ember (`lofi.py`), Warp (`scenes.py`), Twin Storms (`wild.py`). Each keeps
its bytes in its state (`gpu_bytes`) for its `_gpu_bytes` function, which the bridge calls.
