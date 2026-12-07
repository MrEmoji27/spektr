# `spektr_audio/modes/jp_music.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

The JP family's music machines: five pieces of hardware the song plays.

Where :mod:`spektr_audio.modes.jp` is the level meter on a head unit's faceplate,
these are the boxes on a producer's desk, each driven by what the 0.6.0
analysis hears rather than by the spectrum alone:

- ``JP Sequencer``, a clip launcher's pad grid, every drum playing its own
  light show across it;
- ``JP Chords``, a synth's chord display, naming the chord it hears;
- ``JP Panel``, a drum machine's front panel, the drums lighting the step
  they landed on;
- ``JP Tracker``, the song scrolling past as notes and drum lanes;
- (the LED wall that once lived here is now its own file: [`led_wall`](led_wall.md)).

They keep the family's ink weights -- a lit bulb, a peak, a trail, an unlit
dot -- and its honesty about what it does not know: no step one is claimed
without a bar, no chord is named that does not fit, and without a beat the
lamps run dim on their own time.

*Line 28, above `_STEPS = 16`:*

Steps across a bar: sixteenths of four beats.

*Line 31, above `_ROWS = (("hat", 0.95), ("snare", 0.65), ("kick", 0.35))`:*

The rows, top to bottom, and where each sits on the theme's ramp: the hats
hot at the top, the kick deep at the bottom, the way a mixer strip reads.

*Line 35, above `_LEVEL_FLOOR = 0.08`:*

Below this a row's level draws nothing under the playhead.

*Line 38, above `_SURE = 0.4`:*

How sure the bar tracker has to be before step one is called one.

*Line 41, above `_IDLE_BAR_S = 2.0`:*

One bar of the playhead when there is no tempo at all, in seconds.

*Line 44, above `_FLASH_S = 0.06`:*

How long a pad flashes after it is written, in seconds. A hard on and off
rather than a fade: a fade smeared the hit across the frames after it, and
the grid changed as much between the beats as on them.

## `_playhead`

Where the playhead is across the bar, 0..1; whether that is the bar
(step one is known); and whether there is a beat at all.

*Line 56, above `if ctx.beat_phase < st["last_beat"] - 0.5:`:*

A beat but no bar: count four beats from wherever the count began,
and do not call any of them one.

## `(module)`

*Line 66, end of block:*

── shared by the modes below ────────────────────────────────────────────────

*Line 68, above `_PITCHES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")`:*

Pitch classes, C first, as ``ctx.chroma`` orders them.

*Line 71, above `_NOTE_SHARE = 0.6`:*

A pitch class counts as a note when it is at least this share of the
loudest one, and a frame gives at most this many: the chord's notes, not
the haze of overtones round them.

*Line 77, above `_KEY_SURE = 0.5`:*

How sure the key has to be before a panel names it.

*Line 118, end of block:*

── JP Sequencer: a grid of light-up pads ────────────────────────────────────

*Line 120, above `_PADS = 8`:*

Pads a side, the way a clip launcher's grid is.

*Line 123, above `_PAD_TAU = 0.12`:*

How fast a lit pad fades back, in seconds (to about a third). Long enough
that a show drags a short tail behind its front, short enough that the
grid is dark again before the next beat.

*Line 128, above `_SHOW_SPEED = 12.0`:*

How fast a light show travels across the grid, in pads a second.

*Line 131, above `_SHOWS = 16`:*

Light shows in flight at once. A new one with no free slot takes the oldest's.

*Line 134, above `_SHOW_REACH = {"ring": 5.5, "square": 4.5, "cross": 8.0, "x": 8.0, "wipe": 15.0}`:*

How far each show travels before it is done, in pads.

*Line 137, above `_DOUBLE_AT = 0.85`:*

A hit at least this hard sends its show twice, the second this far behind.

*Line 146, above `_CORNERS = ((0, 0), (0, _PADS - 1), (_PADS - 1, _PADS - 1), (_PADS - 1, 0))`:*

The four corners a wipe can start from, taken in turn.

*Line 149, above `_RING_OF = np.minimum(_FROM_CENTRE.astype(int), 3)`:*

Between the shows, the unlit pads glow faintly in rings from the centre,
the bass in the middle and the top end at the edge: the grid still shows
the music when nothing is hitting. Each pad's ring, and the level a ring
has to reach to glow.

## `_show_front`

*Line 168, above `return np.abs((dr + dc) - reach) < 0.75`:*

a wipe: a diagonal front from the corner at (r, c)

## `_pad_gaps`, `_pad_size`

The Sequencer's gutters between its pads, in text cells, and the pad itself in
text cells: about square on a terminal's tall cells, as wide as there is room
for. The wall used to ask how big a pad was and make a tile plainly bigger;
it does not any more, but these two are still the grid's only description of
its own size, and they are in one place so the gutters and the pad cannot drift
apart.

*Line 112, above `return 1 if rows >= 2 + _PADS * 2 + (_PADS - 1) else 0, 2 if w >= 60 else 1`:*

A row gutter only where the grid is tall enough to want one, and a two-cell
column gutter once there is width for it.

## `jp_sequencer`

Eight by eight pads, and a light show for every hit.

A clip launcher's pad grid, played by the drums it hears. Every hit sends
a show across the grid, its front flashing hot and a short tail of the
drum's colour behind it. A kick rings out from the centre, a snare
throws a cross through a pad and the next one an X, a hat blinks a few
pads, and a hit the drums cannot name wipes the grid from each corner in
turn. A hard hit sends its show twice, and the first beat of every bar
opens a square out from the middle. Lit pads fade fast, so a busy beat
keeps the grid moving and a quiet one lets it go dark, the unlit pads
glowing faintly with the spectrum.

A row of lamps along the top runs across the bar in eighths.

*Line 194, above `pad_w = min(avail // _PADS, 2 * pad_h + 2)`:*

about square on a terminal's tall cells, as wide as there is room for

*Line 248, above `launch("square", 0, 0, 1.0, 1.0)`:*

the first beat of the bar

*Line 266, above `colour = np.asarray(ctx.ramp((heat * (0.35 + 0.65 * glow)).astype(np.float32)))`:*

a tail cools down the ramp as it fades, from the drum's colour

*Line 293, above `cidx[cells] = hot if front[r, c] else int(colour[r, c])`:*

the show's front flashes hot; its tail is the drum's colour

*Line 296, above `eighth = int(phase * _PADS) % _PADS`:*

the lamps across the top: a light running across the bar in eighths

## `(module)`

*Line 307, end of block:*

── JP Chords: a synth's chord display ───────────────────────────────────────

*Line 309, above `_QUALITIES = (`:*

The chords it can name, simplest first so a tie goes to the plainer name:
the suffix and the notes above the root, in semitones.

*Line 331, above `_CHORD_FIT = 0.75`:*

How well the notes have to fit a chord before it is named, as the cosine
between what is heard and the chord's notes. Below it the display says
no chord, which is what a chord display says over a drum break.

*Line 336, above `_CHORD_HOLD_S = 0.35`:*

A new chord has to win for this long, in seconds, before the display
changes: a passing note is not a chord change.

*Line 340, above `_CHROMA_TAU = 0.2`:*

How quickly the heard notes are smoothed, in seconds.

*Line 343, above `_CHORD_MARGIN = 0.03`:*

How much better a new chord has to fit than the one showing before it can
take over, so two near-equal readings do not trade places.

*Line 347, above `_CHORD_NEW_S = 0.25`:*

How long a new chord shows hot before it settles into its colour, in seconds.

*Line 350, above `_HISTORY = 4`:*

Chords kept in the line at the foot.

*Line 353, above `_FONT = {`:*

The display's letters: a small pixel font, drawn in half blocks. Widths
vary; every glyph is five pixels tall.

*Line 378, above `_WIDEST = "C#maj7"`:*

The widest name the display has to fit, so the letters keep one size
whatever chord is showing.

*Line 382, above `_WHITE = (0, 2, 4, 5, 7, 9, 11)`:*

The keyboard: which pitch classes are white keys, and which white key
each black key sits after.

## `jp_chords`

The chord the music is playing, the way a synth's display shows it.

The notes heard (``ctx.chroma``) are matched against the chords it knows
-- major, minor, sevenths, power chords, diminished and suspended -- and
the best fit is named in big letters, in the colour of its root. A chord
has to hold for a moment, and fit clearly better than the one showing,
before the display changes, so a passing note is not a chord change; over
a drum break or anything without a clear chord it says N.C., no chord. A
new chord arrives lit hot and settles into its colour.

The name sits on a line that breathes with how loud the music is and
brightens on every hit. Under it, a keyboard lights the chord's notes, the
root hottest, and under that the last few chords and the key.

*Line 461, on `best = now`:*

not clearly better than what is showing

*Line 489, above `chord = st["chord"]`:*

── the chord's name, in big letters ─────────────────────────────────────

*Line 502, above `level = 0.0 if ctx.silent else min(1.0, float(ctx.range(0.0, 1.0)) * 1.6)`:*

── the line under it: as wide as the music is loud, bright on a hit ─────

*Line 508, above `out = np.abs(np.arange(-half, half) + 0.5) / (kb_w / 2)`:*

a meter spreading from the middle, cool at the centre and hot at
its ends, all of it hot for a moment on a hit

*Line 515, above `tones = set()`:*

── the keyboard ─────────────────────────────────────────────────────────

*Line 543, above `for p in sorted(tones, key=lambda p: centres[p]):`:*

the chord's notes by name, under their keys

## `(module)`

*Line 560, end of block:*

── JP Panel: a drum machine's front panel ───────────────────────────────────

*Line 562, above `_GROUP_HEAT = (0.3, 0.5, 0.7, 0.95)`:*

Where each group of four pads' colour tab sits on the ramp, the way a
drum machine's pads come in coloured groups of four.

*Line 566, above `_DRUM_LETTER = ("H", "S", "K")`:*

The drums' letters, same order as :data:`_ROWS`.

## `jp_panel`

One row of sixteen big pads, a light chasing across them once a bar.

Each pad lights in the colour of the drum that landed on its step -- a
kick deep, a snare in the middle, a hat hot -- and a step two drums share
is split between them. The bar before stays as a line at the foot of its
pads until the new bar writes over it. (It had a display above the pads,
tempo, key and four beat lamps, and the drum letters and step numbers
under them; all went 2026-12-07: no text.)

*Line 588, above `pad_h = min(12, rows - 8) if rows >= 11 else rows - 6`:*

tall enough to read as a button, not so tall it reads as a bar

*Line 646, above `codes[lamp, mid] = (_LED if beating else _TRAIL) if here else _OFF`:*

the step's lamp

*Line 650, above `foot = pad_top + pad_h - 1`:*

the pad: a frame, its group's colour along the foot

*Line 668, above `flash = (ctx.t - st["flash"][s]) < _FLASH_S * 2`:*

split the pad between the drums that share its step, top to
bottom as the rows read: hat, snare, kick

*Line 683, above `up = max(1, round(level * (r1 - r0)))`:*

the pad under the light fills with how loud it is: the panel
breathes with the music between the hits

*Line 690, above `letters = "".join(_DRUM_LETTER[r] for r in written)[:pad_w]`:*

under the pad: its drums by letter, then its number

## `(module)`

*Line 701, end of block:*

── JP Tracker: the song scrolling past ──────────────────────────────────────

*Line 703, above `_COLS_PER_BEAT = 8`:*

Screen columns a beat takes as the timeline scrolls; the pace follows the
tempo, so a bar is always the same width, and runs at 120 BPM's with none.

*Line 708, above `_LANE_NAMES = ("HAT", "SNR", "KCK")`:*

The drum lanes' labels, same order as :data:`_ROWS`.

## `jp_tracker`

A timeline running right to left, the present at the right edge.

Top: a note roll of the pitch classes heard, C at the bottom and B at the
top, so a held chord is a stack of lines and a melody steps up and down.
Below it: a lane each for hat, snare and kick, a block wherever that drum
hit. Dots mark the beats and a line marks each bar when the bar is known,
and the pace follows the tempo, so a bar is always the same width and a
steady beat draws a steady pattern.

*Line 747, above `level = min(1.0, 0.45 + 1.5 * float(ctx.energy))`:*

the present column

*Line 772, above `tonic = _tonic(ctx)`:*

── the note roll ────────────────────────────────────────────────────────

*Line 775, above `line = round((11 - p) * (roll - 1) / 11)`:*

the twelve lines spread down the whole roll, B at the top

*Line 786, above `for r, (_, heat) in enumerate(_ROWS):`:*

── the drum lanes ───────────────────────────────────────────────────────

*Line 791, above `shown = np.maximum(v, np.concatenate((v[1:], [0.0]))) > 0.0`:*

a hit is a block two columns wide, so a single one reads at a glance

*Line 799, above `body_c[(body_c == SPACE) & bar_cols[None, :]] = ord("│")`:*

bar lines through the whole height, under anything written

## Pad engine reactivity layers (2026-09-27)

The pads used to light only when the onset detector fired a hit. On real
music it misses a lot (30 s of RWC r012, about 100 beats: 14 hits), so the
Sequencer sat completely still for 15-42% of frames. `_pads_step` now adds
three layers, for the Sequencer:

1. **Beat backstop.** On every tracked beat (`ctx.beat_phase` wraps) with no
   detected hit in the last `_BACKSTOP_GAP` (0.15 s), a softer show plays
   (`_BACKSTOP_AMP` + loudness): a ring on odd beats, a cross on even ones
   (`beat_in_bar` when known, else a running count). A detected hit within
   `_BACKSTOP_MERGE` (0.12 s) after a backstop show is the same beat, so it
   does not launch a second show.
2. **Flux hits.** A sharp rise in `ctx.flux` (above `_FLUX_HIT`, 1.4x the last
   frame) the detector did not count sparkles one to three pads, at most once
   per `_FLUX_GAP` (0.09 s).
3. **Breathing.** Each pad's glow is raised to its spectrum ring's level times
   `_BREATH` (0.5), cool-coloured, so pads rise and fall with the music between
   shows. Skipped when the input is silent.

Measured on 30 s of three RWC songs, frames where nothing moves: Sequencer
15-42% -> 2-4%, and the LED wall was 0.6-1% on the same material.

The wall's share of it is the beat, the breathing and the playhead, which it
keeps, and none of the rest. It has its own show vocabulary and its own
director, and reads the drums for a show's shape now that a show is a shape;
see [`led_wall`](led_wall.md).

## The old LED walls (removed 2026-10-03)

Two LED walls lived here and were withheld. Both, and their tests, are gone; the wall
that ships is [`led_wall`](led_wall.md), a DJ pad grid.

## JP Sequencer on the GPU (2026-11-25)

`_jp_sequencer_state` runs the pads (`_pads_step`) and decides each pad's state as the glyphs
show it: `PAD_FULL` (front or glow over 0.55, the ▆ cells), `PAD_HALF` (over 0.25, ▂),
`PAD_FOOT` (over 0.08, or the room's own sound in the unlit colour, ▁ along the foot), `PAD_DOT`
(the · in the middle), with its colour, and the playhead's eight lamps. `jp_sequencer` lays the
glyphs from it (pictures unchanged); `jp_sequencer_gpu` sends it, 160 floats as vec4s.
`GridRenderer.JP_SEQ_FS` (id 35) draws rounded pads: full with a core three steps brighter, half
filled from the foot, a bar along the foot, a dim dot. `tests/test_jp_sequencer_gpu.py` lays the
numbers back out as glyphs and asserts they are the terminal's, every frame, hits and silence.

## JP Chords, JP Tracker: styled cells (2026-11-25)

JP Panel was tried this way and taken back (user: it looked worse and lost its details): it stays
in cells. `jp_panel_gpu` remains but nothing calls it.


They print words, so they are not rewritten for the GPU: `styled_cells` takes the frame the
glyph function draws and sends each cell as its shape (`CELL_*`, from `_CELL_OF`), its colour,
and its character when it is a word's. Bytes: shape and colour interleaved, then a uint16 a cell.
`GridRenderer.STYLED_FS` (ids 36, 37, 38) draws the shapes at the screen's own detail: lamps and
full blocks merge with their like neighbours (same shape and colour) into solid pads, rounded only
where they end, lamps with a brighter core; ▂ ▁ ▔ bars merge along the row; box lines are thin
rules with round corners. Then `TEXT_FS` blends the words over it from the app's own glyph atlas
(`uploadText`, `drawText`), the grid stretched over the view as the field is. Python still does
the whole layout, about 2 ms; the gain is the picture. `tests/test_jp_styled_gpu.py` turns the
bytes back into the terminal's glyphs and colours, every frame.

## JP Panel's meters and counter (2026-12-03, gone 2026-12-07)

Gone with the rest of the JP text (the user: "yea remove them"): the display row (TEMPO, key,
four beat lamps), this row (meters, counter), the drum letters and the step numbers under the
pads. The panel is the lamp row and the pads now, centred as one block of `pad_h + 1` rows. JP
Chords lost its foot line (past chords, the key; the history it kept went too) and the note names
under its keys; its big chord name stays, the picture. JP Tracker lost its gutter (note names,
lane names): the roll is the whole width. `_text` and `_tonic` went with them. What follows is how
it was.

The row under JP Panel's display was empty. It now carries what the front of a drum machine
carries: two eight bulb channel meters at the left, and a `BAR nnn` counter at the right, or
`BAR ---` until the bar is known. The counter adds one each time the bar phase wraps while the
bar is known, and starts at one.

The meters are sampled on an onset within 0.16 of a beat and held until the next one. Moving
them every frame dropped the reactivity harness's beat ratio from 3.0 to 1.95: the panel is
otherwise still between beats, so the meters' own motion became the picture's motion. Held on
the beat they change with the beat, as the pads do, and the ratio reads 2.7.

The meters use `stamp_meter` from [`jp`](jp.md), so their segments follow the ladder's zones:
cool at the left, hot at the right. The bar counter is in the group colour, or recede when no
bar is known.

