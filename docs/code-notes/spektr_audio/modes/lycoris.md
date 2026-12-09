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

## Extra detail on the tablet (2026-11-27)

The user: go for extra detail, since all it does is glow with the music. It is built once and only
lit after, so it can afford it: the bridge builds it on 5x the tablet's dots (`GPU_FINE`, the other
new scenes 3x), and `GPU_SEGS` went 10 -> 16, so a petal's rims and veins and a stamen are fine
separate curves. About 9,100 segments, 221 KB a frame. The opening redrew 15 times a second at
5x with hundreds of samples a curve, only to cut them to 16 (40-55 fps while it opened): the GPU
build now samples at about the segments it keeps (`_lines(step=...)`). Opening 58-60 fps, open 60,
Python 2.5 ms a frame on the tablet. The terminal's dots are unchanged (golden).

## Pixels stepped it down while it opened (2026-12-09)

The user: Higanbana "kept switching back to text" with sixel on. Live in Windows Terminal (temp
config, 190x50): at fine detail every picture during the open cost 40-60 ms. Pictures came about
10 a second, so the flower moved more than 1/120 of its open between them and every one was a
redraw. Fifteen slow in a row and the widget stepped it to double for the visit, on an idle machine
too. Each visit opens it again, so it happened every time.

Two changes. The redraw works in the flower's box, not across the million dots of the screen, and
gathers one flat index (p90 32 -> 21 ms a frame while opening, output identical, all frames
checked). And `_stale` never redraws two frames running (`st["redrew"]`): the light still moves
every frame, the shape every other one. Live after: fine for the whole run, longest slow run 5.
