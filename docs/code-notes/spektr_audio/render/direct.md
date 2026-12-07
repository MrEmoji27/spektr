# `spektr_audio/render/direct.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

Writing the picture straight to the terminal.

Textual is a widget framework: every frame it composes the screen, pushes each
line of our strips through the styles cache, and re-encodes the result for the
terminal. Measured at 200x50 on ``Bars``, that is about a fifth of a core for a
picture that changes every frame — ``Compositor.render_update`` 19% of the wall
and the styles cache inside it 11% — against well under one percent for
encoding the same cells ourselves. The visualiser is one full-screen widget
whose every line is dirty every frame, so none of that machinery has anything
to reuse; it is pure overhead on the way to the same bytes.

This is the encoder that replaces it while the picture is the only thing on
screen. It keeps the cells the strips would have held, diffs them against the
last frame, and writes only the runs that changed, in a synchronized-output
bracket. What it draws is the same picture ``make_strips`` would have handed
Textual — the same packed colour key, the same glyphs, the same rule for a
cleared background (see :func:`_pack`) — which a test pins cell for cell.

It is deliberately not a terminal abstraction: no cursor bookkeeping, no
scrolling, no input, nothing but "these cells, please". Anything else on screen
— a picker, a settings panel, a notification — is Textual's, and the widget
hands the screen back for as long as one is up.

*Line 31, above `GLYPH = 0x110000`:*

Every codepoint a mode can draw is below this, so a cell's glyph rides in
the low bits of its key without ever colliding with another cell's colour.

*Line 35, above `UNSET = object()`:*

Nothing is a real background, and None is a background of the terminal's:
the two have to be told apart in a cache that outlives a frame.

*Line 39, above `FG = "\x1b[0;38;2;{};{};{}m"`:*

Reset, then name the foreground; the pair form names the background too. A
cleared cell names no background of its own — the terminal's own shows
through — so it resets that instead of leaving the last one in place.

*Line 45, above `MOVE = "\x1b[{};{}H"`:*

Cursor to a cell, 1-based: rows first, as every terminal wants it.

## `_pack`

The per-cell colour key, and the glyphs, exactly as ``make_strips``.

Returns ``(key, base, pair, glyphs)``: ``key`` is the packed colour index —
``fg * base + bg``, or just ``fg`` when a frame carries one colour — and
``pair`` says whether a background was packed in at all.

## `Screen`

One widget's worth of cells, diffed frame to frame.

``frame`` returns the escapes for the cells that changed since the last
call, or ``""`` when nothing did.

## `Screen.place`

Where the widget's cells are, in screen coordinates.

A move or a resize invalidates the buffer: the cells that were on
screen are not the cells this widget is about to draw.

## `Screen.forget`

Draw everything next frame.

For anything that puts something else over these cells — a resize, a
panel, Textual repainting for its own reasons — and for a palette whose
colours moved, which the keys alone cannot see.

## `Screen.frame`

*Line 122, above `self._sgr.clear()`:*

A different packing (a frame that carries a background meeting
one that does not): the cached escapes are keyed the old way.

*Line 130, above `self.forget()`:*

Not one glyph a cell, so there is no column mapping to trust.

*Line 148, above `k = key[ys]`:*

Every run in every changed row, found in one pass rather than a
Python loop per row: a run starts at the first changed cell of its
row and wherever the colour changes after it, and ends where the
next one starts or at the row's last changed cell. Per-row work was
most of the frame on a many-coloured mode -- Ember spent four times
as long here as drawing itself.

## `Screen._theme_bg`

The background a style with no colour of its own carries.

The palette hands its foreground styles the theme's own background, so
that a cell which names no colour still lands on the theme rather than
on whatever the terminal is set to. With a transparent theme it names
none, and then so does this.

## Going round a banner (2026-10-03)

Measured: a banner on screen tripled the app's CPU (Bars at 160x45, 12% of a core to 38%;
Plasma 11% to 42%), and the banner's own picture was not the reason: the minimal style, with
no picture, cost 37%. While any banner was up the direct writer stood down and Textual's
compositor redrew every line of the screen every frame (`_render_chops`, about 7 ms a frame).

Now the writer keeps going and leaves the banners' cells alone.

- `frame(..., skip=mask)`: cells under `skip` are never written. Their keys are stored as -1,
  which matches no real cell, so the frame after the banner leaves draws them again. With a
  mask the runs come from `_runs_around`, which cuts a run at every edge of the free cells and
  moves the cursor across a gap; without one, the old run builder runs unchanged, byte for byte.
- `forget_spans(spans)`: Textual's partial updates (`ChopsUpdate`) say which `(y, x1, x2)`
  spans they painted. Only those cells are drawn again next frame, not the whole screen. A full
  update (`LayoutUpdate`, or anything without spans) still forgets everything.

After: Bars with a banner 14%, Plasma with a postcard 24% (its live mini view is the rest),
Plasma with a minimal banner 18%. Tests: `test_direct_writer.py`, the three at the end.

## Text over the cells: `over_begin`, `text_over` (2026-11-24)

Lyrics script Native script on the desktop. A cell holds one code point; Hindi, Tamil, Arabic and
the rest need a cluster shaped as a whole. The Android app solved it with an overlay: the mode
leaves the cells empty and hands the line over as text (`Ctx.overlay`). The terminal can do the
same job, since it shapes text it is given. So: `frame` writes the cells, then `text_over` prints
each overlay line with a cursor move and two colours (sung part bright, rest dim).

- Width: the terminal's, guessed as one cell a cluster (`lyrictext.clusters`), two for a wide
  one. Checked by eye in Windows Terminal 2026-11-24: Hindi, Bengali, Thai, Georgian sit right;
  Tamil and Malayalam are drawn tight. Placing each cluster by hand lost vowel signs, so a line
  goes out whole.
- A line is cut at a cluster to its cells, so it cannot spill over a neighbour's cells.
- Right to left: printed turned (`rtl.visual`), coloured from the right by the sung share.
- `over_begin` runs before `frame`: when the lines change, the cells under the old ones are set
  to -2, so `frame` writes them again, blank. Nothing old stays. `forget` drops the lines too,
  so a full redraw prints them again.
- A line over a Textual cell (`skip`) is left out.

## Double-size rows (2026-11-24)

A text-over line two or more rows tall prints at double size (DECDHL: `ESC # 3` top half,
`ESC # 4` bottom half) where `double_ok`: the terminal does it (`termcaps.double_lines`, Windows
Terminal only) and the cells span the whole width, since the size belongs to the row. A double
row has half the columns. `_tall` holds the rows made double; when a line goes, `over_begin`
queues `ESC # 5` for its rows (`take_undo`, sent before the frame) and marks the whole row to be
written again. `single_all` resets every one at once when Textual takes the screen.

**A row stays double only while its line prints (2026-12-01).** The size belongs to the whole
row, so anything else written on it comes out double too. Two ways a row stayed double with no
line on it: a panel opened over the line (`text_over` skipped it, the items had not changed, so
`over_begin` undid nothing), and the frame went out as pixels (stage or sixel) after a text frame
(only the text path sent `take_undo`). The settings panel's own rows came out double and shoved
left. Now `over_begin(items, skip)` drops rows whose line crosses a Textual cell even when the
items are the same (`_unwant`), and the widget sends `single_all` before any picture frame.

## Colour splits between words only (2026-12-08)

`text_over` prints a native line in two colour runs, sung and not yet. The terminal shapes each run
on its own; a split inside a word broke the word's shaping and Windows Terminal crammed Tamil
(fine paused, one run; crammed playing, two). The split now moves back to the last space, so with
pixels off the sweep goes word by word. With pixels on these lines never come here: spektr draws
them itself.
