# ui/postcard.py

The postcard banner's picture: the screen shrunk into the card.

**Why not draw the mode small?** That was the old way (`widget.mini_frame`): the mode drawn a
second time at 48 x 7 cells. Eleven modes could not draw that small (Keys, Band, Boombox, ASCII Orb,
Tetris, Tetris Wide, Spider Lily, four JP modes) and fell back to the name card. Many more came out
as a flat line or a few specks: a mode's idea needs room. And it cost a second mode draw a frame.

**How.** `light` turns the picture's cells into light, 0..1: braille by its lit dots (a popcount
table), any other glyph as TEXT_LIGHT, a painted background as 1. `thumbnail` sums the light into
pixels, two to a card cell, square on screen (a cell is twice as tall as wide), with GAIN so a
sparse mode still shows; each pixel takes the brightest colour index under it. The picture is not
as wide for its height as the card: `window` flattens it up to SQUASH (1.5) and crops the rest;
`crop_top` glides the crop toward the rows holding the most light (Bars' bottom, a scene's
horizon). `to_text` writes half blocks, upper pixel as the glyph's colour, lower as its background,
each mixed from the card's paper by brightness (LEVELS steps, cached).

The source is the widget's last picture (`_last_frame`) at whatever detail it was drawn: plain,
double or fine; dots, text or blocks. So it is the same whether the screen is text or sixel. The
animated ramp of a rainbow theme is not in `_last_frame` (it is applied after); the postcard shows
the plain colours.

Lyric modes keep `mini_frame`: their words, drawn small, read better than a thumbnail of letters.

Cost: about 1.3 ms a frame at 48 x 7 from a 190 x 50 picture (all 104 modes measured). Tests:
`tests/test_postcard.py`.
