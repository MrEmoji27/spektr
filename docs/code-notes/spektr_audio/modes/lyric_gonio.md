# `spektr_audio/modes/lyric_gonio.py`

Lyric Gonio. The goniometer writes the words.

## History

- First cut (2026-11-08 morning): Lyric Line's block letters in front, Gonio Beat's trace behind at
  half light, a one-cell ring round the letters. On Android the words went to the real-text stage.
  The user: "what i had in mind was that gonio own effect would form words". Removed.
- Second cut (2026-11-08): the beam is the text. A goniometer is an XY scope; an XY scope can
  write, the way a vector display does. Grid only, on the desktop and on Android alike.

## How the beam writes

- `_strokes(ch)`: Lyric Line's 3x5 pixel font as line segments. Each lit pixel is joined to its
  lit neighbours across and down, and diagonally only where no corner already joins them; a pixel
  with no lit neighbour at all is a dot (the full stop, the colon).
- `_path(text, dc, dr, aspect)`: the whole line as one path of points in dot space, sampled every
  `STEP` (0.55) dots of stroke, wrapped to at most three rows, as big as fits (unit 5 down to 2 dots
  a font pixel, 84% of the width, 66% of the height), centred. Each point knows its letter, for the
  sweep. Cached.
- Each frame the beam runs the path once (`MIN_POINTS` 1200 at least), from a phase that creeps on.
  Each point carries the music's own Lissajous: the stereo sample's (R-L, R+L), times `WOBBLE` +
  `WOBBLE_LOUD` x energy (0.45 + 1.1 dots), times the kick punch. Quiet music writes crisp letters;
  loud music frays them.
- Light: Gonio Beat's phosphor (`TAU_S`, `INK`, the kick's afterglow `GLOW`). The braille threshold
  rises from Gonio's `LIT` to `LIT_WORDS` (0.2) as the words form, so a stroke is the line the beam
  keeps to, not every dot its wobble touched.
- Form: `form` eases to 1 while a line can be written and to 0 when not (a gap, the lead-in, no
  song), with a time constant of `FORM_S`/3. Every point is drawn at the lerp of where Gonio's figure
  would put it and where the path puts it. A new line pulls the figure into the letters; a gap lets
  the letters melt back into the figure; the phosphor makes either a dissolve.
- Sung part: points of letters sung so far at full ink, the rest at `UNSUNG` (0.35), when the
  words have times.
- Kick or a change of section: an echo, a ghost of what is drawn now swelling outward and fading,
  as in Gonio Beat.
- What the beam cannot write (a message, a line in a script the font lacks) goes in plain type at
  the foot, the trace cleared behind it. "II paused" on the bottom row.

## Where it runs

Desktop and Android. In `LYRIC_MODES`; not in `STAGE_MODES` (the beam is the picture, so no real
text), not in `FONT_MODES`. Name card: marquee in alligator2, the family's font. Audit: in
`WAVEFORM_DRIVEN` (it follows the stereo trace, not the bands).

## Tests

`tests/test_lyric_gonio.py`: every font letter has strokes, the lit dots lie on the path, the
figure plays with no line and forms the words over a moment, a kick echoes, another script and the
messages go at the foot, any size draws.

## Lyric Gonio Hollow (2026-11-08)

The user: "invert the gonio effect so the words will be hollow and the gonio effect will be around
them but i also like the current one so keep it". A second mode on the same routine
(`_draw(ctx, hollow=True)`), its own scratch key.

- `_hollow(text, dc, dr, aspect)`: the stroke path's dots grown by `max(1, int(unit * 0.3))` into
  solid letters (thin enough that neighbours keep a gap), their inside (the solid eroded by one
  dot) and their outline (solid minus inside). Each outline dot keeps the letter it grew from, for
  the sweep. Cached.
- The beam traces the outlines, not the strokes, and comes up as the words form.
- Gonio's figure plays all the while, `HOLLOW_SCOPE` (1.45) times Gonio's size, at
  `HOLLOW_FIGURE` (0.55) of the ink: the light around the words.
- The insides are kept dark (`field[inside] *= 1 - form`): the words are holes in the light.
- The braille threshold rises only half as far as in Lyric Gonio, so the figure stays visible.

Tests: `test_hollow_*` in `tests/test_lyric_gonio.py` (outline lit, core dark, figure with no
line). Audit: `SELF_ANIMATING` (the big figure's phosphor settles on steady input) and
`WAVEFORM_DRIVEN`.

## Comments moved 2026-11-09 (fewer-comments sweep)

### (module)

Lyric Gonio: the goniometer's own beam writes the line being sung.

Second cut (2026-11-08). The first put Lyric Line's block letters in front of Gonio Beat's trace;
the user: "what i had in mind was that gonio own effect would form words". A goniometer is an XY
scope, and an XY scope can write: the beam is steered along the letters' strokes, a vector
display. So here the trace IS the text.

- The letters are strokes. Lyric Line's 3x5 pixel font, each lit pixel joined to its lit
neighbours (across, down, and diagonally where no corner joins them), sampled along its length:
one path through the whole line.
- Every frame the beam runs that path once, and each point of it carries the music's own
Lissajous wobble (the stereo sample that drew it, L against R, as in Gonio), so the letters
shimmer the way the trace does: crisp in a quiet passage, frayed when it is loud.
- The phosphor is Gonio Beat's: decay, the afterglow a kick leaves, the kick punch, and the echo,
here a ghost of the words swelling outward.
- The figure forms the words: a new line pulls the points from the Lissajous figure onto the
letters over ``FORM_S``; with no line (a gap, the lead-in) they let go and the figure plays.
- The part sung so far is drawn at full ink, the rest at ``UNSUNG``.

A line the font cannot spell (another script) gets the plain trace and the line in ordinary type
at the foot. Grid only, desktop and Android alike: the beam is the picture.

Lyric Gonio Hollow (2026-11-08, the user: "invert the gonio effect so the words will be hollow and
the gonio effect will be around them"): the letters are thickened into solid shapes
(``_hollow``), the beam runs their outlines instead of their strokes, their insides are kept dark,
and Gonio's figure plays big all around (``HOLLOW_SCOPE``, ``HOLLOW_FIGURE``). Same kicks, echoes
and sweep.

### _strokes

a corner already joins them: no diagonal

a dot on its own: the full stop, the colon

### _path

The line as one path of points in dot space, each point's letter index, and the letter
count; None if it does not fit at any size. Wrapped to at most three rows, as big as fits.

the space the wrap took

### _hollow

The line as thick letters in dot space: the points of their outline (for the beam), each
point's letter, the letter count, and the inside of the letters (kept dark). None if the line
does not fit.

thin enough that neighbours keep a gap

### top

Four fifths down, not on the last rows: Android's control bar sits over the bottom of the screen.

### target

The figure pulls onto the letters while there is a line, and lets go when there is none.

### _draw

Gonio's own figure: where each point is with no words.

The beam runs the path once a frame, from a phase that creeps on, so no point is favoured.

the outline comes up as the words form

Inside the letters stays dark, so the words read as holes cut in the light.

A kick, or a change of section, sends out a ghost of what is drawn now, swelling.

### packed

Gonio's own threshold for the free figure; a higher one as the words form, so a stroke is
the line the beam keeps to and not every dot its wobble ever touched.

## Hollow, reworked (2026-11-14)

What was wrong, seen in renders at 190x50 and at double detail (pixels):

- The letters came from the 3x5 font's strokes, thickened by a dot. Size was fixed in dots
  (5 at most). With pixels on the screen has twice the dots each way, so the words were half
  the size. A long line was two cells tall.
- 3x5 has no room for W or N. W read as H.
- The figure ran straight through the words.
- The figure is `MIN_POINTS` beam points whatever the size. On four times the dots it was a
  dust of points, not a line.

What it does now:

- `_hollow` sets the line in the 5x7 dot font (`dotfont.py`) on 1, 2 or 3 rows, and keeps the
  layout that gives the biggest font pixel (`unit`) inside 90% of the width and 62% of the
  height. `_rows_for` finds the narrowest wrap that keeps every word. Same share of the screen
  at any detail: the test compares 240x136 dots with 480x272.
- The letters are solid blocks with the corners rounded (`dotfont.rounded`: a box blur and a
  threshold of 0.4, low enough that a diagonal's corner joints survive). `inside` is the solid
  shrunk by a quarter of a font pixel; the outline is what is left. Under 3 dots a font pixel
  there is no inside: the letters are plain.
- `halo` is the solid grown by one font pixel. Figure ink that lands there is cut by `HALO`
  (0.9) times the form. The words win.
- `_beam_drawn` fills in the beam's path between samples (linear), one point for every
  `FIGURE_DOTS` (50) dots of screen. A line at any detail.

Cost: 0.7 ms at 190x50, 2.4 ms at 380x100. Lyric Gonio itself is not changed.

## Native lines (2026-11-24)

With lyrics script native, a line in a script the grid cannot hold is not spelt by the beam (it
spelt the `???` its Latin form came out as): the renderer prints it at the foot (`Ctx.overlay`),
the sung clusters lit, the reading under it.

## Native line at the foot, on the desktop (2026-12-08)

With `ctx.stage` and `ctx.stage_apart` (Windows, pixels on sixel) the native line is not handed to
the terminal. Three rows at the foot are cleared and the sheet gets `box` (those rows, full width
less 2 each side); spektr draws the line and its reading there. The Gonios draw at double detail
under pixels; a frame with a box is drawn at the plain size instead (`ui/widget.py`), as a frame
with a line handed to the terminal always was.

## Three rows at the foot (2026-12-08)

`_foot` takes up to three rows, not two. "Lyrics lookup is off..." needs three at 60 columns and
lost its end ("when lrclib has no timed words") in two. Found driving the real app in a pseudo
console.
