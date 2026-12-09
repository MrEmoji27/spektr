# `spektr_audio/modes/train.py`

Notes for Night Train (see [the index](../../README.md)).

## Moonlit stipple and a train with parts (2026-12-07)

The user: "needs details on the train (that passes by) and the terrain, which has weird streaks of
lines". The lines were the shading: mountains hatched every ninth row, hills every fifth, and the
ground four rows of dashes. Across a 190 x 50 window that is twenty long stripes.

- **Land.** `_lit_world` makes each layer's moonlight once a size, round its whole loop: a
  blue-noise stipple (`bluenoise.mask(64)`, in speck blocks), densest at the ridge and thinning
  over `FAR_FALL` / `HILL_FALL` down the slope, more on slopes facing the moon (up and to the
  right, from the ridge 3 dots either side). Snow: a thick stipple under the ridge where the far
  range stands over its 70th percentile (`snow_at`). A frame takes the columns it shows
  (`_wear`): the light is part of the land, so it moves with it and does not boil. Built per frame
  it cost 4 ms at 380 x 100 cells; the gather costs 0.7.
- **Ground.** Gravel, the same stipple, drawn out by the speed into dashes, more the nearer the
  row, at most `GRAVEL_SMEAR` specks: a field going by, not a ruled page.
- **The passing train** (`_carriage`, rules in order, later on top): an engine with a sloped nose,
  cab glass and pillar, headlamp, cab door, three louvred grilles and a lit plate, a pantograph;
  then carriages a screen wide with a rounded roof and two boxes on it, nine lit windows between
  pillars with a head in some (`heads`, 64 passengers), a door near each end with its window,
  a belt of two lines, a skirt, two bogies of two wheels, bellows between carriages, a tail lamp.
  The body stops at the ground line; the gravel runs in front. `PASS_S` went from 1.8 s to 3.0:
  at 2.3 screens a second nobody sees a carriage.
- **GPU.** The shader (`blue`, `moonlit`, `carriage` in NIGHT_TRAIN_FS) does the same per pixel.
  The table now carries the 64 x 64 blue noise and the 64 passengers instead of the streak
  lengths; head slot 23 is the snow line. World columns go round the loop (`mod nf`, `mod nh`)
  on both sides so the stipple lines up. `tests/test_night_train_gpu.py`: 1.6 to 2.2 % of dots
  differ, all on edges. Cost on the desktop: 4.2 ms a frame at 380 x 100 cells, 3 ms more while a
  train goes by.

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

## `_firs`

Each fir only touches the columns under it, `at - half` to `at + half` (wrapping round the
loop). Past `half` its side is below zero, so the undergrowth wins there anyway. The old
version did the whole loop (four screens wide) for every fir; same picture, bit for bit,
but it was part of the one-off scene build that lands on the first frame.

## Houses seated, walls drawn (2026-12-09)

The user: "the houses on the terrain are not proper". Two faults, the same in the grid and the
tablet shader. A house stood on the hill's height under its centre only, so on a slope one side
floated and the other sank: each house now keeps `low`, the lowest hill top under its whole
width, taken once when the scene is made, and stands on it (the uphill side is cut into the
slope). The walls were only filled black, which is nothing against the night sky: a house was a
roof and two windows in the air. Both walls are drawn now at the eave's level (0.35), in
`_render` and in the shader (`X < a + 0.5 || X >= b - 1.5`). Checked on the tablet by screencap.
