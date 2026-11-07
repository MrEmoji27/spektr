# `spektr_audio/render/sixel.py`

Real pixels for the dot modes (2026-11-07). `dots_pixels` turns a frame of braille cells into the
lit pixels (y, x, colour register) straight from the lit dots, each a block of the dot's slot on
the measured cell (termcaps.py), its last pixel row and column the gap when the slot has room;
None when any cell is not braille or blank. `encode` writes the sixel: register 0 the theme
background (P2 = 0 fills unset pixels with it, so background is never sent), 1.. the ramp; per
band of six rows, one line per colour, runs as `!n`.

Speed (encode, 100x30 / 200x50 cells on 10x20 px): Gonio 0.9 / 1.6 ms, Scatter 2.5 / 8.0, Flame
5.3 / 19.1, Wave 1.1 / 2.2. It was 16-50 ms with a full-size image and a dense per-band pass; the
sparse version touches only lit pixels (one `np.unique` keyed band, colour, column, and one
`bincount` for the six-row bits). Frames are 4-54 KB.

The widget (`_paint_sixel`) uses it when the pixels setting is sixel, the terminal said sixel and
its cell size, no banner covers the picture and the mode has no background layer; at most
`SIXEL_FPS` (30) a second. When the picture reaches the terminal's last row, that row goes as
text: an image ending there leaves the cursor below it and scrolls the screen. Back to text, the
writer forgets its record and writes every cell over the image.

Live in Windows Terminal (fed the acid track, 120x36): no errors, a sixel frame 4.0 ms to paint at
the median, 26 at worst. Seen side by side with braille in Cascadia Mono at 10x20 cells the two
look close: the font's dots are already crisp there. The real gain would be resolution (a cell
is 10x20 pixels, braille gives 2x4 dots), which needs the modes drawn at twice the size through
the morph and ramp pipeline: not done.
