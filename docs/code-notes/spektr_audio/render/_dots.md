# `spektr_audio/render/_dots.c`

Written for this project, not moved out of code (see [the index](../../README.md)). Added 2026-11-24.

## Why

Every dot mode ends in `render.pack_braille` and `render.cell_max`, and the sparkle modes call
`render._noise_bits`. In numpy each walks the dot field once per dot position: eight strided
passes, seven, and five whole-array passes. At 190x50 under pixels (380x100 cells, a 400x760 dot
field) that was about a millisecond a frame in Scatter for the hash alone. Here each is one pass.

## What it holds to

The same values as numpy, bit for bit (`tests/test_dots_c.py`, random fields, odd shapes, NaN,
-0.0, negative and huge seeds). `cell_max` takes the maximum in numpy's order with numpy's rule
(`a >= b or a is NaN ? a : b`). The mode goldens did not move.

## When it runs

`render.py` uses it for a C-contiguous bool grid (`pack_braille`), a C-contiguous float32 or
float64 field (`cell_max`), and any 2-d shape (`_noise_bits`); anything else, or
`SPEKTR_NO_ACCEL`, or no compiler at install, takes the numpy path. Android strips the `.c`.

## Numbers (2026-11-24, 380x100, mode build only, medians)

Scatter 5.10 -> 2.68 ms, Radial 2.24 -> 1.50, Orbit 0.99 -> 0.54, Gonio Beat 1.27 -> 0.84,
Fireworks 2.25 -> 1.68, Flame 3.41 -> 2.80.

## `table_cells` (2026-12-22)

For a picture whose dots each look their light up in a table. It reads eight numbers a cell and
writes the cell's braille and its brightest light, with no float field between. The table must hold
65536 floats, one for every uint16, so no number can read past its end and the loop needs no check;
any other size is refused. Same values as `table[numbers]` through `pack_braille` and `cell_max`.
Used by Vinyl.
