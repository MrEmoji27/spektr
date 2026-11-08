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
