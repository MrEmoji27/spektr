# `spektr_audio/modes/lyrics.py`

Written for this project, not moved out of code (see [the index](../README.md)).

## The mode

**Lyrics** (scenes family, desktop only) draws the words of the song: the
line being sung in the middle, the one before it dim above, the one after it
dim below, and the whole lot answered by the music.

It is the only mode that does not read the audio for its subject. What it is
about comes from `Ctx.lyric`, a frozen `LyricsView` the app builds every
frame (`ui/app.py`). Everything the mode needs it reads with `getattr` and a
default, so a `Ctx` with no view at all is the "the setting is off" picture
and nothing raises.

| state | what it draws |
|---|---|
| `off` | the lookup setting is off, and says what turning it on sends |
| `waiting` | no title from the system yet, so there is nothing to look up |
| `searching` | asked lrclib.net, waiting for the answer |
| `none` | lrclib.net has no match for this song |
| `ready` | the words |

## Reading the picture

Text is characters in cells, so the geometry is the layout: `_place` finds
the rows for the three lines, the gap closes from two to one when the terminal
is too short for it, and the current line wraps to at most `_ROWS` (3) rows
through `wrap`. Under 20x6 there is nowhere to put a sentence and the mode
draws nothing at all.

**The sweep** is the karaoke cursor. `_sweep` gives every character of the
current line its own ramp position: the words sung so far are at the top of
the ramp, the ones still to come sit at 0.40, and the character the cursor is
crossing is part of the way up. It moves because `progress` moves, which is
because the app's clock moves.

**The light** is a bell across the row (`_pool`, a `sin(pi x)` to the 1.4) so
the words are brightest in the middle and fall away at the ends, scaled by
`_gain` = the beat swell (`ctx.pulse`, which is `beat_phase` squared) and the
level (`ctx.energy`). The same bell at a lower ceiling draws the neighbouring
lines, which is what makes them read as behind the current one.

That bell is also how the mode answers the audit's ramp check honestly: a
gradient across the width of the text rather than one flat colour, so the
picture has contrast and the theme's gradient is visible in it.

**Wide characters** (`unicodedata.east_asian_width` in `WF`) become `?` in
`safe_text`, and anything unprintable becomes a space. A fullwidth character
occupies two cells and would slide every row after it out of place, which is
the whole reason this exists. `W` (plain wide, which is most CJK) is not
covered, because the rule as written says `WF`; adding it is a one-character
change if it turns out to matter.

## Plain words

With no timings there is nothing to sweep, so the mode steps: one line every
four beats, taken from `ctx.tempo_bpm`, or one every four seconds when there
is no tempo. The index comes from the app's clock (`LyricsView.position`),
not from `bar_phase`, because a bar boundary the tracker is unsure about
would jump the words. The word "unsynced" sits in the bottom row, which is
what `_place` reserves a row for.

## Costs and audit

No per-mode state and no `ctx.scratch`, so there is nothing to leak on a
resize. It does not move on its own: with a frozen spectrum the energy is
constant, the beat swell is zero and the sweep is wherever the clock put it,
so it is not in `SELF_ANIMATING` in `tests/test_audit.py`. It still moves
when the spectrum moves, because the words brighten with it.

One frame is a few hundred `ord` calls and a handful of small numpy arrays:
well under a millisecond at 400x100, which is why the fetch, not the drawing,
is the part that had to be thought about.
