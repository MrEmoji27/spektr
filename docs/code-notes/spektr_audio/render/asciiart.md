# `render/asciiart.py`: pictures as ASCII, by shape

Asked for on 2026-11-14: "an ascii art mode". The user sent a Claude skill for ASCII art
(OmniJeff/claude-skills). It is figlet banners and borders: no use here. The find was Alex
Harri's article, "ASCII characters are not pixels" (alexharri.com/blog/ascii-rendering). This
file is that method.

## The idea

The old way: one brightness a cell, one character from a ramp like ` .:-=+*#%@`. Every edge
turns to mush, because a character is not a pixel. It has a shape. `_` is ink at the bottom.
`'` is ink at the top. `/` runs corner to corner.

So a cell is cut in six parts, two across and three down. The picture gives six numbers a
cell. Every character has six numbers of its own. The nearest character wins. A slope gets a
slash. A floor gets an underscore.

## `SHAPES`

95 rows, space to tilde. Six numbers each: top left, top right, middle left, middle right,
bottom left, bottom right. Ink in the part, divided by the most any character has in that part.
Without that division everything sits near zero and the lookup collapses onto a few characters.

Measured by `tools/build_ascii_shapes.py` from Cascadia Mono, the Windows Terminal default.
The tool needs Pillow and a font file. spektr does not. Only the table ships. Squares where
Harri uses circles; simpler, and at six parts it makes no difference you can see.

## `to_ascii(light)`

`light` is brightness 0..1, shape `(3 * h, 2 * w)`: the six parts of every cell, laid out as a
picture. Out comes `(h, w)` code points.

1. **Contrast by direction.** A part next to a brighter part of the NEXT cell is pulled down:
   `v * v / top`, where `top` is the brighter of the two. So an edge that crosses a cell
   boundary stays an edge, and a filled shape does not grow a fuzzy rim. Four slice maximums,
   no padding.
2. **Contrast inside the cell.** The same, against the cell's own brightest part.
3. **Round and look up.** Each number to 7 steps (`LEVELS`). Six base-7 digits make an index
   into a table of 7^6 = 117,649 bytes. The table is built once, on first use, 16 ms: for every
   index, the nearest shape by squared distance.

Letters and digits are left out (`_ART`). They read as words, not as shading.

`CONTRAST` is 2. At exactly 2 the power is a multiply. Change it and the general power runs.

Cost: 1.1 ms at 190x50.
