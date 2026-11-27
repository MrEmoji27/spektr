# `spektr_audio/modes/train.py`

Notes for Night Train (see [the index](../../README.md)).

## On the GPU (2026-11-27)

The Android app draws Night Train in a shader (`NIGHT_TRAIN_FS` in GridRenderer.kt, id 39) at
the screen's own detail. Python still runs the journey (`_advance`: speed, the beat's pole, the
jolt, lit windows, the passing train) and sends it as `GPU_FLOATS` (193) a frame:
`night_train_gpu`. The skylines (far, hill and tree height loops) and the ballast's streak lengths
never change for a size, so they go once, as a float table (`night_train_gpu_bytes`, uTown 1024
wide, `uploadTable`). The houses on screen come placed each frame (centre, width, base, wall,
roof, light; 24 at most). Python's share of a frame on the tablet: 0.5 ms; the shader 1.8 ms.

Where the shader differs from the terminal on purpose:

- It reads the skylines between columns and moves them smoothly; the terminal steps them to
  whole dots. Half a dot back on average (`- 0.5`) so the two line up: about 2% of dots differ,
  all on edges (`tests/test_night_train_gpu.py`, a numpy copy of the shader).
- A line is `min(half a design dot, 1.5 screen dots)` thick, not a design dot: on the tablet a
  design dot is about 11 px and every ridge, hatch row and wire read as a band. The wires and
  roofs are continuous curves, not rows.
- Stars and the grain come from a hash, not numpy's random numbers.
