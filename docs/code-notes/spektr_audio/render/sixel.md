# `spektr_audio/render/sixel.py`

Real pixels for the dot modes (2026-11-07). One job: a frame of braille cells in, a sixel image
out. `image(codes, cidx, cell_px, regs, scale)` returns the image, or None when any cell holds
something that is not braille or blank. Text and blocks need a font; those frames stay text.

## The format

`ESC P 0;0;0 q`, a raster size, the colour registers, then the picture six pixel rows at a time.
A six-row strip is a band. Each colour in a band gets a line: `#n`, then one byte per pixel column,
`chr(63 + bits)`, bit k lighting row k of the six. `!count` repeats a byte. `$` goes back to the
start of the band for the next colour, `-` goes to the next band, `ESC \` ends it. Register 0 is
the theme background; with P2 = 0 the terminal fills every pixel no colour sets with it, so the
background is never sent.

## Double detail

A cell is about 10 x 20 real pixels. Braille spends them on 2 x 4 dots. So with pixels on, the
widget draws a dot mode on a grid twice as wide and twice as tall (`scale` 2): each terminal cell
carries 4 x 8 dots. The mode does not know. It is handed a bigger `ctx.w` and `ctx.h` and draws
more, finer dots.

Dot slots come from `_spans`: integer pixel edges, `k * cell // dots_per_cell`. On a 10 x 20 cell
that is 5 px slots at single detail (4 px dot, 1 px gap) and 2-3 px slots at double. A slot under
3 px gets no gap: a 1 px dot beside a 1 px gap is noise, not a dot.

`halve` folds a double-detail frame back to one braille cell per cell, for rows that must go out
as text (a banner on them, the last row). A dot is lit when any of the four it stands for is; a
cell takes the highest colour of its lit quarters, which is the loud end of the ramp.

## How it is fast

The work follows the lit dots, never the window's pixels, and there is no Python loop over dots
or runs.

1. `_lit_dots`: every lit dot as (dot row, dot column, register), from one `np.unpackbits`.
2. In one band every pixel column of a dot is the same. So a dot becomes one entry per band it
   touches (`_row_bands`, cached): (band, colour, dot column, its bits in that band).
3. One `np.sort` gathers the entries. The bits ride in the key's low six, so there is no argsort.
4. Dot columns whose pixels touch and whose bits match merge into one run.
5. Runs, the band breaks, `$` and `#colour` become one token stream. `_bytes` lays it all down
   with one `np.repeat` and writes the `!` and `#` numbers over the front of the few that have one.

Output is byte for byte what the old per-pixel encoder made. The tests decode every image with a
plain reader and hold it to a slow reference painter, pixel for pixel, at both scales and six
cell sizes.

Speed, encode only, 200 x 50 cells on 10 x 20 px:

| mode | single | double |
|---|---|---|
| Gonio | 0.8 ms | 1.9 ms |
| Tunnel | 3.1 | 4.7 |
| Rain | 5.5 | 11.9 |
| Flame | 7.7 | 15.5 |
| Dither Storm | 8.5 | 19.1 |
| Scatter, dense | 10.7 | 24.7 |

The first version (per pixel, a Python loop over runs) took 38 ms for that Scatter frame at
single detail and 72 ms at double. A dense double-detail frame is about 90 000 tokens. Every numpy
pass over that costs about a millisecond on this machine, and that is the floor. The widget's slow
guard handles the rest.

Then the floor moved. `render/_sixel.c` does the same encode in one C loop, byte for byte the
same: 3.5 ms for a dense Scatter frame at 190 x 50 double detail, was 32. `image` uses it when it
is built and falls back to `image_numpy` when not. See [`_sixel.c`](_sixel.md).

Live in Windows Terminal, 120 x 36, fed the acid track: about 24 images a second, a paint (mode,
image and write) 3 ms at the median for Gonio and 8-12 ms for the rest, 22 ms at the 95th
percentile, no errors.

Live at the benchmark (190 x 50 maximized, double detail, glow, unlimited fps, C encoder,
2026-11-07): 23-30 images a second per mode; paint median 4-14 ms, p95 5-17 ms; Textual never
took over the picture. Each paint is one write (sync markers inside), so one queue entry.
