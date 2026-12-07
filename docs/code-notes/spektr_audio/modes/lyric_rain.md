# `spektr_audio/modes/lyric_rain.py`

Written for this project (see [the index](../../README.md)). Added after Lyric Gonio; rebuilt
2026-11-08.

## Why it was rebuilt

The first version (a worker's, merged 2026-11-08) was Matrix glyph rain with the lyric lines riding
in it, even lines falling and odd ones rising. The user called it Matrix rain mashed with lyrics:
they wanted the text itself to travel, lines moving in constant smooth motion. So the glyphs went,
and the lines became the rain.

## What it draws

One column: every line of the song, top to bottom in reverse order of singing, falling at
`_speed(h)` rows a second (a fourteenth of the screen, at least 2). A line's place in the stream is
its start time times that speed, so a line crosses the now row (`_NOW`, 0.58 down) as it is sung.
Lines sung close together would crowd: each keeps its rows plus `_GAP` (2) empty rows after the one
before it, and only there the stream runs faster (`_layout`, `_offset`: linear between the lines'
(time, place) knots, the plain speed outside them).

- **The line being sung** is swept as in Lyric Line (sung letters lit, the rest at 0.40); untimed,
  lit whole. Others dim with distance from the now row, past ones a little more. Rows near the top
  and bottom edge dim, so lines come out of and go back into the dark.
- **The clock** is the mode's own, on `ctx.dt`, pulled toward the song time from the view (the line
  being sung plus its sweep) at rate `1 + 0.8 * error`, solved exactly over each `dt` so 30 and
  120 fps agree, and clamped to within `_NUDGE` (15%) of real time: the fall never stops or lurches
  between the player's coarse updates. More than `_JUMP_S` (3 s) off, it jumps (a seek).
- **Between rows**: the row a line is mostly in draws at full light; the row it is moving into
  shows a faint lead-in past `_CROSS_MIN` (0.3), up to `_LEAD` (0.45). No trail: a dim copy of the
  line above it read as the line written three times.
- **Beat**: a kick lifts the words' light for `_GLOW_TAU` (0.12 s). Paused: the clock stops and the
  light dims to `_PAUSED_DIM`.
- **Untimed words, or times that say nothing** (all equal): spaced as if each line took `_STEP_S`
  (3 s), the clock driven by the line index and sweep.
- **No song / searching / no lyrics / a script it cannot draw**: Lyrics' own sentence (`_say`),
  lit across the row and swelling on the beat, so the audit's "moves with the music" and ramp
  checks hold without the old glyph rain.

Cost: about 0.45 ms a frame at 190x50.

## The words as dots (2026-11-14)

Type moves a row or it does not move. The old stream stepped, with a faint lead-in row to hide
it. Dots move one dot: a quarter of a row, an eighth with pixels on.

- `_dot_text`: the line in the dot font's capitals. Accents are dropped, curly quotes
  straightened, a letter the font lacks becomes a space. If more than a fifth of a line's
  letters would go, the answer is None and the whole song stays type (`_dot_layout` returns
  None; the old code below it runs unchanged). So does a screen under 8 letters wide.
- `_dot_layout`: a font pixel is `dr // 100` dots (2 at 50 rows, 4 at double detail: the same
  size on screen), less if a row would hold under 16 letters. Lines wrap to two rows. A
  line's place is in dot rows: its sung time times the speed, never closer to the line before
  than that line's height plus one row of leading.
- `_rain_dots`: every line on screen is stamped into a float field at its place, rounded to a
  dot. The line being sung is lit letter by letter (`who` from `dotfont.raster` names each
  dot's letter). The rest dim with distance and at the edges, as before. Then
  `pack_braille`, and the colour from `cell_max`.

The clock, the times and the kick's glow are the old ones. Nothing but dots comes out, so the
widget sends it as pixels.

## Native script (2026-11-24)

The rain spells in Latin dot letters only. With lyrics script native, a song it cannot spell
gets `_RAIN_LATIN`, which names the modes that do show the script, not "cannot draw yet".

## The wait, and native script (2026-12-08)

User: "doesn't support native scripts and also the lyric rain goes too fast and doesn't wait
until the whole lyric is covered". Two causes. The stream ran at one constant speed, so a line
fell about seven rows while it was sung. And the song time came from the sweep's progress times
the gap to the next line; the sweep ends when the singing does, so the clock was pushed ahead.

Now: `_song_time` reads the view's position for timed songs. `_place` stacks lines by height
(the upper line's height, which the old spacing got wrong). `_knots` gives each line a wait,
centred on the now row from its time until `sweep_span` says it is sung, then an eased glide of at
least `_MOVE_S` to the next. Untimed songs: linear, centre to centre.

Native: `_native_song` (any line `LT.has_native`) plus lyrics script native plus
`textraster.available()` gives `_native_layout`: a `stage.Block` per line in the script's face
(`stage.styled`), at `_NATIVE_TALL` dot-font letters tall, two rows at most. `_native_raster`
makes a line's dots the first time it shows: the mask at `_NATIVE_INK` coverage, each dot owned by
its cluster (prefix widths) for the sweep, rows squeezed by the dot aspect. `_rain_dots` draws
both kinds. First frame of a 60-line song: ~60 ms once; frames after ~1 ms.

Tuned the same day side by side: the user picked drift 1.0 (the whole line height while sung)
and a glide of at least 0.7 s, over 0.5 and 0.45 s.

## Native needs only the setting (2026-12-08)

`_rain_native`: lyrics script native is enough. Rain used the lyric modes' `_native`, which also
wants `Ctx.overlay`, the list of lines handed to the terminal. The widget hands none while a
notice shows or the theme is see-through (Textual paints then), so Rain romanised the song for as
long as a notice stayed up. Rain draws its own dots; it never used the overlay.
Correction, same day: notices are spektr's banners (`app.notify`) and do not stop the direct
paint; the gap the screenshot caught was the morph (`_native_wanted` gives no overlay while
`_dissolve_from` is set). The fix is the same: Rain no longer asks for the overlay. Checked in
the real app in a pseudo console: the notice shows whole, survives a mode switch, leaves clean.
