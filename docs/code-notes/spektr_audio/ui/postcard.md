# ui/postcard.py

The postcard banner's picture: the screen shrunk into the card, in braille.

**Why not draw the mode small?** That was the old way (`widget.mini_frame`): the mode drawn a
second time at 48 x 7 cells. Eleven modes could not draw that small (Keys, Band, Boombox, ASCII Orb,
Tetris, Tetris Wide, Spider Lily, four JP modes) and fell back to the name card. Many more came out
as a flat line or a few specks: a mode's idea needs room. And it cost a second mode draw a frame.

**Why not half blocks?** The first cut (2026-12-03) summed each cell's light into two half-block
pixels. A one dot line became a smear a pixel tall, and a dim stipple a wash. The user, 2026-12-07:
"blurry and all the detail is gone". Braille has eight dots a cell, four times the pixels, and the
modes are drawn in dots anyway.

**How.** `dots` unpacks the picture into its screen dots, 4 x 2 a cell: braille by its own bits,
a glyph in GLYPHS (blocks `▁`..`█`, half and quarter blocks, shades, `·` `•` `─` `│` and the like)
by the dots of its shape, any other glyph lighting its cell evenly at TEXT_LIGHT, a painted
background whole. A glyph's dots are as bright as its colour (`weights`: each palette colour's
luminance against the brightest, square-rooted); braille keeps its dots whole. Why: the JP modes
fill the screen with `·` unlit pads in a dim colour and `▆` LEDs. Counted as TEXT_LIGHT a cell,
every card went solid (the user, 2026-12-07: "in the jp modes the postcard banner is broken").
Only dots at least half lit can start a line (`chained`), so a grid of dim pads never does. `thumbnail`
cuts them into patches, one per card dot (about 7 x 4 screen dots at sixel 2x), and lights a
card dot two ways:

- **Lines.** `chained` finds the screen dots that lie on a line: a lit dot with CHAIN (5) more
  lit dots touching on in one direction, a column (or row) a step, slanting at most a dot a step.
  A patch holding any such dot is lit outright. A drawn line, even a slanted one, always chains;
  blue-noise stipple is spread out and seldom does. A first try lit a patch when one of its rows
  was mostly lit: Night Train's hill stipple came out as rows of dashes.
- **Everything else** by its share of light times GAIN against a blue-noise dither, so a thin
  stipple stays thin dots, neither gone nor solid.

A card cell mostly painted background (SOLID) is a full block, as on screen (Plasma). Each card
cell takes the brightest colour index under its dots, over the same patches as the dots (a first
cut used other edges; a line on a patch edge got no colour) and a brightness, LEVELS steps, mixed
from the card's paper in `to_text`. `thumbnail` returns them packed: `index * LEVELS + level`.

The picture is not as wide for its height as the card: `window` flattens it up to SQUASH (1.5)
and crops the rest; `crop_top` glides the crop toward the rows holding the most light (Bars'
bottom, a scene's horizon). `light` gives that light a cell.

The source is the widget's last picture (`_last_frame`) at whatever detail it was drawn: plain,
double or fine; dots, text or blocks. So it is the same whether the screen is text or sixel. The
animated ramp of a rainbow theme is not in `_last_frame` (it is applied after); the postcard shows
the plain colours.

How many rows the card gets is the banner's call: `banner._postcard_rows`, the screen's own shape
at the card's width, within POSTCARD_ROWS (5, 16) and a quarter of the window. 12 rows at
190 x 50, where the half-block card had 7.

Lyric modes keep `mini_frame`: their words, drawn small, read better than a thumbnail of letters.

Cost: about 15 ms a card from a sixel 2x picture (380 x 100 cells), two thirds of it `chained`.
`widget.postcard` builds at most POSTCARD_FPS (20) a second and keeps the last one between.
Tests: `tests/test_postcard.py`.
