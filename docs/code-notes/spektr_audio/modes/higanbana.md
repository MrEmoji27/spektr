# `spektr_audio/modes/higanbana.py`

Notes for Spider Lily (see [the index](../../README.md)).

## On the GPU (2026-11-27)

The Android app draws Spider Lily on the points path (`_points`, PointsGpu id 41). The riverbank
(sky glow, stars, moon, far hills, the river's slices and current, the near bank) is a background
shader, `LILY_BG_FS`, from 12 numbers: `_background`'s formulas, dithered by a hash. The flowers are
strokes: `_plants` draws into a `_Strokes` instead of an `_Ink`, so a curve becomes line segments
and a blob (a heart, pollen, a knot) one round point. `_heat` is now `_background` plus `_plants`
into `_Ink`: the terminal's picture is the same dot for dot (the golden test).

The first cut took 19 ms a frame on the tablet (24 fps): `_flower` called a dozen small numpy
operations for each of 16 flowers, and every curve was sampled each 0.6 dots. `_Strokes` now
queues the flowers and draws them all at once in `finish` (`_flower`'s curves at `SEGS` = 6
segments, a petal's two edge curves left out: a GPU line is already a dot wide). 0.9 ms here,
4 ms on the tablet, 60 fps; about 4,400 segments and 600 points, 113 KB a frame.

`tests/test_spider_lily_gpu.py`: the background's numpy copy against `_background`, and the strokes
against the dots the terminal lights for them (each within two dots of the other).
