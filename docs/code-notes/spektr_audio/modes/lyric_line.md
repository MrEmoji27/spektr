# `spektr_audio/modes/lyric_line.py`

Written for this project (see [the index](../../README.md)). Added 2026-09-30 as Now Line.
Renamed **Lyric Line** on 2026-10-03, when it got its fonts.

## What it is

One lyric line at a time. Nothing else on the screen. It reads the same `LyricsView`
as the Lyrics mode (`Ctx.lyric`). It never touches the network or the clock. The
lookup, the settings and the media-session clock all belong to `ui/app.py`. This file
only draws.

## What it draws

The line is drawn as big as it can be, in the font the setting asks for
(`ctx.lyric_line_font`, from `config.LYRIC_LINE_FONTS`). There are three kinds.

1. **An art font.** Any key in `fonts.FONTS`: 26 FIGlet and TheDraw fonts from
   patorjk.com, read by [`fonts`](../fonts/__init__.md). `_art_fit` spells the line in
   the font (`fonts.prepare`), then wraps it by words, measuring each row by drawing it,
   because a FIGlet font's letters have no fixed width and smush into each other. A row
   may be as wide as the screen less two columns. Rows stack with one blank row between.
   The whole block must fit in the height less two rows, or the font gives up.
   `_art_fit` is cached on (font, text, width, height): the greedy wrap draws each row
   several times, and a line is on screen for seconds.
2. **Pixel, the default.** spektr's own 3x5 font (`_GLYPHS`), drawn at 3x, 2x or 1x
   with half blocks (`▀ ▄ █`), biggest first. Two pixel rows share one cell, so scale 1
   is 3 rows tall, scale 2 is 5, scale 3 is 8. A letter and its gap take `4 * scale`
   columns. The line wraps by words (`_BIG_ROWS`: at most 2 rows, 3 at scale 1). It must
   fit whole or the next size down is tried.
3. **Plain type.** Ordinary characters, wrapped to at most three rows.

The fall is always downward: an art font that cannot fit or cannot spell the line hands
it to pixel, and pixel hands it to plain. Choosing `plain` skips pixel. So a big font
(Colossal, Def Leppard, Acidtronics) shows on a short line or a big window, and a long
line on a small window comes out in pixel letters. That is on purpose. A font cut in
half is worse than a smaller font.

`bigify` decides if pixel letters are possible. It upper-cases, folds `’ “ ” – — …` to
their plain twins, and drops accents (a mark needs a row the font does not have). If
any character is not in the font, the whole line goes plain. Plain type keeps the
accents. Cyrillic, Greek and the wide scripts (Chinese, Japanese, Korean) always go
plain: neither the pixel font nor the art fonts have them. Wide characters are drawn
through [`lyrictext`](../lyrictext.md); plain type wraps and centres by cells
(`LT.width`). A song in a script spektr cannot draw gets one sentence, as in Lyrics.

## Colour fonts

TheDraw fonts (Acidtronics, Adome) come out of [`fonts`](../fonts/__init__.md) already
flattened to one character and one shade a cell, so the mode draws them like any other art
font and always returns two arrays. It once returned a third, a background per cell, for
the colour behind each letter. That was wrong: spektr's renderer has no "no background"
value outside transparent themes, so a background of 0 painted every other cell in the
ramp's low colour (gruvbox green, say) and not the theme's background. Caught on
2026-10-03 by rendering through `make_strips`; an earlier check had drawn 0 as the
background by hand and hid it.

## Motion

- **Rise.** When the line index changes, each letter starts low and dim, then rises into
  place over `_RISE_S` (0.16 s). Each letter starts `_STAGGER_S` (14 ms) after the one
  before. Pixel letters rise `_RISE_PIXELS` pixel rows per scale step. Art letters rise
  `_ART_RISE` (2) text rows: every column moves with the letter that owns it
  (`Art.owner`), so smushed letters that share a column move as the later one. The very
  first line the mode ever sees is simply there (`_SETTLED_S`). Time is summed from
  `ctx.dt`, not read from `ctx.t`, so a test with a frozen clock still works.
- **Sweep.** Letters up to `progress` are fully lit, the rest at 0.40. The sweep counts
  characters of the spelled row, spaces too, in every kind of font. Unsynced lyrics
  have no sweep: the whole line is lit.
- **Swell.** `_gain` from `lyrics.py`: the beat pulse and the level of the music.
- **Paused.** Gain drops to 0.55 and a small `II paused` sits on the bottom row.
- **Gaps and intro.** A blank line, or the time before the first line, shows three
  dots that fill as the wait runs out, the same as Lyrics.

## The backdrop (2026-10-03)

The setting `lyric_line_backdrop` (`config.NOW_LINE_BACKDROPS`: `black`, the default, or
`spectrum`) reaches the mode as `ctx.backdrop`, which the widget fills from the settings.
`_backdrop` runs last, after the words, and fills only cells that are still `SPACE` with no
background: so the words are never overwritten and the bars show through the gaps in the
letters and between the words of plain type. The bars are `░`, two cells apart (three on a
window of 90 or more columns), as tall as the band they stand for (`resample_bands`), and
drawn in the dimmest part of the ramp (`_BACKDROP_LOW` to `_BACKDROP_TOP`, 0.10 to 0.34), a
little brighter on the beat and nearer the floor, so they never fight the words. Messages
(`_say`) and the paused tag have no bars. With real text on (desktop sixel, a style other than
terminal) the bars are drawn by `render/stage.py` from `ctx.stage["bands"]` (2026-12-01).

## Things to know

- Registered in group `lyrics`, after Lyrics. The group gives both lyric modes their own
  morph entrance (`dissolve.ENTRANCES["lyrics"]`). Desktop only (`DESKTOP_ONLY`), and in
  `LYRIC_MODES`, which is what makes the app look words up while it is on screen and
  what makes shuffle skip it until the lookup is on.
- The `_pixels` canvas is taller than a glyph so a rising letter has room to start
  below its place. Those extra rows are blank when the letter has arrived.
- `_fit` measures in characters, which is exact: the pixel font has only narrow Latin
  letters, and a line with a wide or non-Latin character never reaches it (`bigify`
  refuses it, so it goes plain). `_art_fit` measures by drawing.
- Latin lines in Lyrics (the other mode) are not touched by this file.

## Constants

| Name | What it is |
|---|---|
| `_UPPER`, `_LOWER`, `_FULL` | top half, bottom half, both: two pixel rows in one cell |
| `_SCALES` | the pixel font is 3 wide and 5 tall, drawn at 3x, 2x and 1x, biggest first |
| `_BIG_ROWS` | most rows of words a pixel line may take, by scale |
| `_PLAIN_ROWS` | the plain line wraps to at most this many rows |
| `_RISE_S`, `_STAGGER_S` | a letter takes this long to rise into place, each one starting a little later |
| `_RISE_PIXELS` | how far a rising pixel letter starts below its place, in pixel rows per scale step |
| `_ART_RISE` | how far a rising art-font letter starts below its place, in rows |
| `_SETTLED_S` | the very first line is simply there |
| `_BACKDROP_GLYPH`, `_BACKDROP_LOW`, `_BACKDROP_RANGE`, `_BACKDROP_TOP` | the spectrum backdrop: a light shade in the dimmest part of the ramp, so it never fights the words |
| `_TWINS` | typographic marks that have a plain twin in the pixel font |

## Barebones

With `ctx.bare`, `age` is taken as `_SETTLED_S`: a new line is simply there, no rise, no fade.

## Drawing the next line early (2026-10-09)

`warm_next(st, ctx, key, w, h, latin)`: once the current line has been up `_WARM_AFTER_S` (0.25 s),
ask `_art_fit` for the next line with exactly the arguments the mode will use when it arrives. The
cache then hits on the change frame. Lyric Line, Bootleg and TTY call it with their own font and
size. Measured: the worst frame at a line change went from about 4 ms to about 2.

## `draw_line` (2026-11-08)

`lyric_line` is now one call to `draw_line(ctx, boost=0.0)`. `boost` is added to the words' gain
for a frame; Lyric Gonio passes its kick pulse there. Lyric Line passes nothing; goldens did not move.

## Native and fontless lines (2026-11-24)

`_native_line`: with an overlay (`Ctx.overlay`), a line in a script the grid cannot hold (lyrics
script native), or one no font has letters for (kana, hanzi, hangul: `bigify` is None), goes to
the renderer as one text line, 2 rows tall on the terminal (printed double size) and 40% of the
height on Android. The rows under it stay empty, backdrop too. Native no longer refuses Arabic
or Thai here. The reading goes under it. Without an overlay (Textual's path) the line is drawn in
cells as before.

## `_staged` and `stage_apart` (2026-12-08)

`_staged` is the real-text branch: fill `ctx.stage`, keep only the backdrop in the grid. With
`ctx.stage_apart` (desktop, terminal style, sixel) it is taken only where the line would have gone
to `_native_line` (a native-script line, or one no grid font has the letters for); otherwise the
grid draws and `ctx.stage` stays empty, which the widget reads as "no stage this frame". Reason:
Windows Terminal crams Tamil and other Indian scripts printed at double size.
