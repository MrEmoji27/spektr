# `spektr_audio/modes/lyric_line.py`

Written for this project (see [the index](../../README.md)). Added 2026-09-30.
The mode is **Now Line**.

## What it is

One lyric line at a time. Nothing else on the screen. It reads the same `LyricsView`
as the Lyrics mode (`Ctx.lyric`). It never touches the network or the clock. The
lookup, the setting and the media-session clock all belong to `ui/app.py`. This file
only draws.

## What it draws

The line is drawn as big as it can be. It tries three sizes, biggest first.

1. **Block letters.** A 3x5 pixel font (`_GLYPHS`), drawn at 3x, 2x or 1x with half
   blocks (`▀ ▄ █`). Two pixel rows share one cell, so scale 1 is 3 rows tall, scale 2
   is 5, scale 3 is 8. A letter and its gap take `4 * scale` columns. The line wraps
   by words (`_BIG_ROWS`: at most 2 rows, 3 at scale 1). It must fit whole, in width
   and in height, or the next size down is tried.
2. **Plain type.** Ordinary characters, wrapped to at most three rows.

`bigify` decides if block letters are possible. It upper-cases, folds `’ “ ” – — …` to
their plain twins, and drops accents (a mark needs a row the font does not have). If
any character is not in the font, the whole line goes plain. Plain type keeps the
accents. Cyrillic, Greek and the wide scripts (Chinese, Japanese, Korean) always go
plain: the block font only has Latin. Wide characters are drawn through
[`lyrictext`](../lyrictext.md); plain type wraps and centres by cells (`LT.width`).
A song in a script spektr cannot draw gets one sentence, as in Lyrics.

## Motion

- **Rise.** When the line index changes, each letter starts a few pixel rows low and
  dim, then rises into place over `_RISE_S` (0.16 s). Each letter starts
  `_STAGGER_S` (14 ms) after the one before. The very first line the mode ever sees
  is simply there (`_SETTLED_S`). Time is summed from `ctx.dt`, not read from `ctx.t`,
  so a test with a frozen clock still works.
- **Sweep.** Letters up to `progress` are fully lit, the rest at 0.40. Unsynced
  lyrics have no sweep: the whole line is lit.
- **Swell.** `_gain` from `lyrics.py`: the beat pulse and the level of the music.
- **Paused.** Gain drops to 0.55 and a small `II paused` sits on the bottom row.
- **Gaps and intro.** A blank line, or the time before the first line, shows three
  dots that fill as the wait runs out, the same as Lyrics.

## The backdrop (2026-10-03)

The setting `now_line_backdrop` (`config.NOW_LINE_BACKDROPS`: `black`, the default, or
`spectrum`) reaches the mode as `ctx.backdrop`, which the widget fills from the settings.
`_backdrop` runs last, after the words, and fills only cells that are still `SPACE`: so the words
are never overwritten and the bars show through the gaps in block letters and between the words of
plain type. The bars are `░`, two cells apart (three on a window of 90 or more columns), as tall as
the band they stand for (`resample_bands`), and drawn in the dimmest part of the ramp
(`_BACKDROP_LOW` to `_BACKDROP_TOP`, 0.10 to 0.34), a little brighter on the beat and nearer the
floor, so they never fight the words. Messages (`_say`) and the paused tag have no bars.

## Things to know

- Registered in group `scenes`, after Lyrics. Desktop only (`DESKTOP_ONLY`), and in
  `LYRIC_MODES`, which is what makes the app look words up while it is on screen and
  what makes shuffle skip it until the lookup is on.
- The `_pixels` canvas is taller than a glyph so a rising letter has room to start
  below its place. Those extra rows are blank when the letter has arrived.
- `_fit` measures in characters, which is exact: the block font has only narrow Latin
  letters, and a line with a wide or non-Latin character never reaches it (`bigify`
  refuses it, so it goes plain).
- Latin lines in Lyrics (the other mode) are not touched by this file.
