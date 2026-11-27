# `spektr_audio/modes/lycoris.py`

Notes for Higanbana (see [the index](../../README.md)).

## On the GPU (2026-11-27)

The Android app draws Higanbana on the points path (PointsGpu id 42, no background). The flower is
3D lines; once open its dots never change, only their light. So the GPU gets the same: `_lines`
also hands back each put as it came (`keep`), `_gpu_geometry` projects those lines as `_draw` does
(18 degrees tilt, the far side fainter), cut to `GPU_SEGS` (10) segments a line since the petals
curl hard, plus the stem and bracts (`_stem`, shared with `_draw`) and the heart's dots. Kept once
open, like the dots. Each frame every end is lit by `_shade`, the same light the dots get: the
ember, loudness, a beat's wave climbing the light-path. `_tick` (the opening, the waves, the light)
and `_stale` are shared by the dot mode and the GPU, so both run alike; the dot picture is the same
(golden). Tablet: 60 fps, Python 2 ms a frame. `tests/test_higanbana_gpu.py`.
