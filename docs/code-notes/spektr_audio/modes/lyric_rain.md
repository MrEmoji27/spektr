# `spektr_audio/modes/lyric_rain.py`

Written for this project (see [the index](../../README.md)). Added after Lyric Gonio.

## What it draws

Matrix + Rain + Lyrics in one picture. The song's lyric lines travel
vertically in streams: even lyric lines fall, odd ones rise (direction
alternates **by line** — each lyric line is a stream, so the brightest stream
is the line being sung). Behind the words, dim glyph columns fall like
Matrix's rain (digits + katakana + symbols, no Latin letters, so a word cell
is never confused with the rain). The rain is cleared behind each line, a cell
either side, so the words read on dark.

- **The current line stands out**: brightest stream, swept as it is sung
  (`progress`, `synced`) like Lyric Line — sung characters lit, the rest
  behind at 0.40. Past lines dim as they leave (`_lit` by distance, past
  ×0.85, like Lyrics), the next lines fade in. Unsynced lyrics are lit
  whole. The block fades at the screen's top and bottom edges.
- **Motion is seconds-based**: a single `off` accumulator (seconds) advances
  by `ctx.dt`, never per frame. Word positions are
  `(phase + off * _WORD_SPEED * direction)` modulo the screen period, so
  the same seconds at 30 and 120 fps land in the same place. Sub-cell
  smoothness rides on the glyph heads' fractional brightness (the head and
  tail cells fade by fraction) and on each line's lead-in: the row a line is
  mostly in draws at full light (no pulsing), and the row it is moving into
  lights faintly once the line is past `_CROSS_MIN` (0.3) of the way, up to
  `_LEAD` (0.45) at half way, so a line glides into its next row rather than
  stepping. (The worker's first cut drew a dim copy of the line one row behind
  it; at a glance it read as every line written twice. Replaced on merge,
  2026-11-08.)
- **Paused** (`playing is False`): `off` does not advance — words and rain
  freeze in place — and everything dims to `_PAUSED_DIM`.
- **Beat**: a kick (`gonio_beat._kicks`, onsets without a hits reading,
  hits otherwise) flashes the glyph heads and lifts the word gain for
  `_GLOW_TAU` (0.12 s), then fades. Beat first, detail second: no speed
  nudge, just light. Frozen while paused.
- **No song / searching / no lyrics**: the sentence the other lyric modes
  show (`lyrics._MESSAGES`), centred, with the glyph rain still falling
  behind it. With no view object at all the rain holds still, as Lyrics'
  off message does.
- Scripts go through `lyrics.safe_text(text, _latin(ctx))`; wide characters
  take two cells (`lyrictext`). Every progress, position and `dt` goes
  through `_finite`, so a NaN from the player never reaches the ramp.

## Constants

| Name | What it is |
|---|---|
| `_WORD_SPEED` | rows a second the words travel, constant |
| `_SLOT` | rows per stream slot; phases are spaced this far |
| `_COL_MAX` | widest lyric column, centred on screen |
| `_ROWS` | a line wraps to at most this many rows in its stream |
| `_HALF` | lyric lines shown either side of the sung one |
| `_BG_DIM` | glyph rain brightness against the words |
| `_PAUSED_DIM` | how far everything dims while paused |
| `_CROSS_MIN` | how far into the next row a line is before that row shows a lead-in |
| `_LEAD` | the lead-in's brightness at half way |
| `_GLOW_TAU` | a kick flash's fade time |

## Why it is shaped this way

One seconds accumulator instead of per-column accumulation keeps 30 vs
120 fps bit-identical at the same total seconds (no per-frame random churn,
no per-frame increments): spawning glyph columns once per size in scratch,
advancing them all from `off`, means a glyph column's head is a pure
function of elapsed seconds. The glyph pool carries no Latin letters, so
the words draw on top of the rain without a collision to avoid. A line's
phase comes from its absolute index, so changing the sung line brightens a
new stream without moving the others.
