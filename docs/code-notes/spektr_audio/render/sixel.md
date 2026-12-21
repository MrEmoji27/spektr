# `spektr_audio/render/sixel.py`

Real pixels for the dot modes (2026-11-07). One job: a frame of braille cells in, a sixel image
out. `image(codes, cidx, cell_px, regs, scale)` returns the image, or None when any cell holds
something that is not braille or blank. Text and blocks need a font; those frames stay text.

`indexed(img, table)` is the second way in: a picture of register numbers, for real text
(`stage.py`). Same band format, same painted background.

Its bands come from C, `_sixel.index_body` (2026-12-21): 1.6 ms a picture of big letters at
1900x980, where numpy took 19. `_index_body` is the numpy way, kept for a build without C, and the
two are held to the same bytes by `tests/test_sixel.py`. A faster numpy way was tried: quicker on
letters, slower on Lyric Line's bars. Dropped.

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

## Comments moved 2026-11-09 (fewer-comments sweep)

### (module)

Real pixels: the dot modes as a sixel image instead of braille characters.

A braille cell holds 2 x 4 dots drawn by the font: on most fonts they are small, round-ish and set
apart unevenly. Sixel lets spektr paint each dot itself, a crisp square of real pixels on an even
grid, sized from the terminal's own cell size (termcaps.py). Windows Terminal draws sixel since
1.22; so do xterm (with -ti vt340), WezTerm, foot, mlterm, Konsole, iTerm2, mintty and Contour.

Only frames made of braille dots and blanks go out this way (``image`` says None otherwise):
text and block characters (readouts, lyrics, meters) cannot be redrawn as pixels without a font,
so those frames stay on the text writer.

Double detail: a cell is some 10 x 20 real pixels, and braille spends them on 2 x 4 dots. So when
pixels are on, the widget draws a dot mode on a grid twice as wide and twice as tall (``scale`` 2)
and each cell of the screen carries 4 x 8 dots. Where such a frame has to go out as text after all
(a banner over it, the last row), ``halve`` folds it back to one braille cell per cell.

The format, in short: ``ESC P 0;0;0 q``, a raster size, colour registers ``#n;2;r;g;b`` (in
percent), then the image six pixel rows at a time ("bands"). In a band each colour gets a line:
``#n`` and one character per column, ``chr(63 + bits)`` where bit k is pixel row k of the six, with
``!count`` for runs; ``$`` returns to the band's start for the next colour, ``-`` goes to the next
band. ``ESC \`` ends it. Register 0 is the background: with P2 = 0 the terminal fills every pixel
no colour sets with it, so the background is never sent pixel by pixel.

the encoder in C (render/_sixel.c), 10x and more faster; the numpy one below is the fallback

### _DOT

The braille dot each bit lights, as (row, column) in the cell's 4 x 2 grid.

### _spans

Pixel start and end (exclusive) of each of ``n`` dots along one axis, ``per_cell`` dots to a
cell of ``cell`` pixels. The last pixel of a slot is a gap when the slot is 3 pixels or more;
smaller dots touch (a 1-pixel dot and a 1-pixel gap reads as noise, not as a dot).

### _lit_dots

Every lit dot as (dot row, dot column, register); None when a cell holds something other
than braille or a blank.

### _row_bands

For each dot row, the sixel bands its pixels fall in and its bits there: two (n_rows, K)
arrays, K the most bands one dot row spans, bits 0 where a row spans fewer.

### _bytes

Tokens as bytes. A run is ``count`` times ``char``, or ``!count`` and ``char`` past three;
a plain token is ``count`` times ``char``, never shortened; a number is ``#count``.

Every token is first laid down as its last byte repeated to its length (one ``np.repeat``),
then the few with a number get their "!" or "#" and digits written over the front.

### place

The digits, all five places at once; a number's own places are its last ``d``.

### image

The sixel image of a dot frame, or None when it holds anything but braille and blanks
(``image_numpy`` says how; this hands the work to the C encoder when it is built).

### image_numpy

The sixel image of a dot frame, or None when it holds anything but braille and blanks.

``cell_px`` is the terminal's cell in pixels; ``scale`` 2 means the frame is at double detail,
two of its rows and columns to a cell (so both must divide by it). ``regs`` is ``registers``.

The work follows the lit dots, never the window's pixels, and has no Python loop over them.
Within one band every pixel column of a dot is the same, so each lit dot becomes an entry
(band, colour, dot column, bits): one sort gathers the entries, touching dot columns with the
same bits merge into runs, and the runs, the colour headers and the band breaks become one
token stream that ``_bytes`` lays out.

band * n_reg + register, sorted

Each run is up to five tokens: on a new colour line, the band breaks ("-") since the last
line, a "$" if the band already had a line, and "#colour"; then the gap and the run.

### key

The bits ride in the key's low six: a plain sort, no argsort and gather.

### start

A run starts where the group or the bits change, or the pixels do not touch.

### halve

A double-detail dot frame folded to one braille cell per terminal cell, for when it has to
go out as text. A dot is lit when any of the four it stands for is; a cell takes the highest
colour of its lit quarters (the ramp's bright end is the loud end).

## `_filled`: the background is painted in (2026-11-14)

The user's seventh report of "glitching and tearing" with pixels and glow. Six fixes before it
went after timing: sync brackets, the blank before the image, Textual's partial repaint. This
one was not timing. It was in every frame.

**What Windows Terminal does (1.25).** It builds the image only from the first band that has a
pixel, and only as wide as what is drawn. The raster size in the header does not make it paint
the rest. Outside the built part the cells stay text cells. Two things follow:

1. A text mode's last frame stays on screen above the new pixel picture. Plasma's red field
   over the top two thirds, the new mode in the bottom third. The user's screenshot.
2. Even on a clean screen: text cells are the theme's background, (13, 2, 6) in ruby. An unlit
   pixel inside the image is (0, 0, 0). A seam. It sits at the picture's top edge, so it jumps
   on every beat. With glow on it is plain to see.

Before 2026-11-14 every frame sent a blank (ECH) first, which hid number 1 and not number 2.
`_sixel_wipe` then cut the blank to once per region, for the tear the blank itself caused. That
left number 1 bare whenever Textual repainted after the first image.

**The fix.** `_filled` puts `#0!{w}~` at the head of every band: register 0, the background,
the whole width. The picture goes on top. The last band is cut to the rows the image has, or
it would run into the row below. Both encoders go through it, so they still agree byte for
byte. Cost: about nine bytes a band, 164 bands at 190x50.

**Proof.** A probe ran the real `m` key through ten modes on the user's own settings, grabbed
the window 35 times a second, and read the background down three columns. Before: (13, 2, 6)
above the picture's top edge, (0, 0, 0) below. After: (13, 0, 5) top to bottom (sixel colours
are in percent, so it is two levels off the text cells; not visible). Blank-row events 46 before
in 507 grabs, 0 in 875 after. The probe was scratch; `tests/test_sixel.py` holds the bytes.

**Lesson for the next one.** My earlier probes switched modes with `viz.set_mode` and found
nothing in 3,000 grabs. The fault only showed through `app.action_cycle_mode`, text mode to
pixel mode, the way the user does it. Probe the user's path, not a shortcut to it.

## `on_last_row`: pixels on the terminal's last row (2026-11-16)

The last row used to go out as text, because an image that ended there scrolled the screen. With
pixels on, that row was braille dots under a picture of real pixels: a dotted strip along the
bottom. The user sent a screenshot of Ember and asked what it was.

Tested in Windows Terminal 1.25, 190x50, an image over rows 2 to 50 and a mark on row 1:

| image | mark on row 1 | last row |
|---|---|---|
| as encoded: 164 bands for 980 pixel rows, line feed at the end | gone (scrolled) | blank |
| 164 bands, no line feed | gone (scrolled) | blank |
| 163 bands (978 rows), line feed at the end | gone (scrolled) | blank |
| 163 bands, no line feed | there | pixels |

So two things scroll it: a band that hangs past the bottom edge (a band is 6 rows, a cell 20, they
do not divide), and the line feed after the last band. `on_last_row` drops the hanging band, puts
the new height in the header, and ends without the line feed. At most 5 pixel rows at the very
bottom stay background; 2 of 20 on a 10x20 cell.

Only in Windows Terminal (`glow.terminal()`), where it was tested. Every other terminal keeps the
text row. The widget calls it for the image that reaches the last row (`_paint_sixel`, `fit`).
Live after: Ember to the bottom edge, no scroll; `tear_probe.py` 0 bad grabs; `term_stress.py`
PASS (resize storm and zoom included). Tests: the two last-row tests in `tests/test_sixel.py`.
