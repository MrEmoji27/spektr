# `spektr_audio/modes/lyrics.py`

Written for this project, not moved out of code (see [the index](../../README.md)).
Rebuilt 2026-09-29 to look like the lyric views of Spotify, Apple Music and YouTube
Music: a list that scrolls, not three lines.

## What it draws

The mode gets one `LyricsView` (`Ctx.lyric`, built by `app.lyrics_view`) and never
touches the network or the clock. In the `ready` state:

- **A scrolling list.** Every line is word-wrapped to a column (up to 72 wide,
  centred on the screen, text left-aligned like the apps) with one blank row
  between lines. The line being sung sits at 40% of the height. The lines around
  it fade with their distance (`_lit`: 1.0, then 0.4, then a floor of 0.2) and
  the ones already sung are a shade dimmer than the ones to come.
- **A smooth scroll.** The display index chases the real one with a
  `_SCROLL_TAU` (0.16 s) ease, so a new line glides up instead of jumping. A jump
  of more than `_SNAP` (6) lines is a seek and snaps. Rows are whole cells, so the
  glide is a few row steps, not a pixel slide; a terminal cannot do better.
- **The sweep.** The current line's characters up to `progress` are fully lit,
  the rest lit less (the karaoke fill), and the whole line breathes with the beat
  and the level (`_gain`).
- **Gaps.** A timed blank line in the lyric is an instrumental break. While it is
  current the mode draws three dots `● ● ●` that fill as it passes, like the apps
  do; the intro before the first line is the same dots, filling toward the first
  line, with that line dim below.
- **A header and a footer** when the terminal is 8 rows or more: the song at the
  top, `II paused` at its right when the player is paused; at the bottom a thin
  bar (`▬`) and `m:ss / m:ss` when the position comes from the player
  (`exact`), else a dim note (`timing estimated: [ and ] to adjust`), and for plain
  lyrics `plain lyrics, scrolled by the song's length`.

Plain (untimed) lyrics use the same list. The app spreads the lines evenly over
the song's length when it is known (else one line every 4 seconds), so they
scroll roughly with the song and are labelled as plain.

## The other states

`off`, `waiting`, `searching` and `none` draw one short sentence, centred
(`_MESSAGES`), with the song name on the top row when there is room. Unknown
states read as `off`; a view of `None` reads as `off`. A terminal under 20x6 draws
nothing. Wide characters (CJK) are drawn: see [`lyrictext`](../lyrictext.md). A song in
a script spektr cannot draw gets one sentence (`_undrawable`, worked out once per song).

## Cost and audit

The wrapped lines are cached in the mode's scratch by (words, width). A frame is
mostly `numpy` ramp lookups per visible row. The audit's "moves on steady input"
check passes because the sweep and the glide never settle in its window; the mode
is desktop only (`modes.DESKTOP_ONLY`) because it needs the media session, which
Android does not have.

## Lyrics script (2026-10-03)

`ctx.lyric_script` (`original` or `english`, from `settings.lyrics_script`, handed over by the widget) is
read by `_latin(ctx)` and passed to `safe_text` for every line, the song title and the messages.
`_wrapped` keys its cache on it too, so flipping the setting redraws at once. Both lyric modes
share this. See [`lyrictext`](../lyrictext.md), [`indic`](../indic.md) and [`romanise`](../romanise.md).

## Barebones

With `ctx.bare`, the display jumps to the new line instead of gliding (`_SCROLL_TAU`).
