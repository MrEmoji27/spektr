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
- ``JP LED Wall``, a wall of LED tiles, one wave from the middle on every beat.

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

Two numbers decide the Sequencer's grid: the gutters between its pads, and the
pad itself. They were inline in the mode until the wall needed to know how big
a pad is at the current size, so a tile could be made plainly bigger than one.
Split out rather than recomputed, so the two cannot drift apart.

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

*Line 548, above `key = f"key of {ctx.key}" if _tonic(ctx) is not None and ctx.key else ""`:*

── the foot: the last few chords on the left, the key on the right ──────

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
pads until the new bar writes over it. Above the pads, a display shows
the tempo, the key when it is known, and four beat lamps; under them, the
drums on each step by letter and the step numbers, the fours marked the
way a panel prints them.

*Line 588, above `pad_h = min(12, rows - 8) if rows >= 11 else rows - 6`:*

tall enough to read as a button, not so tall it reads as a bar

*Line 626, above `tempo = f"TEMPO {ctx.tempo_bpm:3.0f}" if ctx.tempo_bpm > 0.0 else "TEMPO ---"`:*

── the display: tempo, key, and a lamp per beat ─────────────────────────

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

## `jp_led_wall` (added 2026-09-27, reworked 2026-09-29)

A wall of LED tiles, and one wave from the middle on every beat.

It used to run the Sequencer's own engine, `_pads_step`, on a grid of small
tiles. That bought consistency and cost clarity: every hit picked a show and a
pad to play it on, a hat blinked two or three tiles at random, the corner
wipe came out as a full-height column down the edge, and flux sparkles added
one to three more lit tiles at a time. Four unrelated things at once, at
1.5 cells by 3 cells, so nothing read as a shape. The Sequencer keeps all of
it; the wall now plays exactly one show.

**The tiles are big, and big means bigger than a pad.** `_tile_size` grows the
Sequencer's pad (`_pad_size`, so the two cannot drift) by half again in width
and double in height, with a floor of 5 by 4 cells. At 96x30 that is a 10x5
tile against a 6x2 pad, and 40 tiles instead of the 168 the old 3x6 LEDs
needed; at 400x100, 26x13 against 24x11. The pads grow with the window, so
the rule is a formula and not a constant: a fixed tile would be larger than a
pad in a small terminal and smaller than one on a big one. Gutters are a whole
text cell, so a cell is never half tile, and the grid starts on a cell
boundary for the same reason. The top text row is the playhead's lamps and no
tile is drawn under it.

**One show, one shape.** A wave leaves the middle tile on every beat and every
hard hit and is across the wall by the next one: a bright rim
(`|distance - reach| < _SHOW_BAND`, hot, the whole tile lit) with the wall
behind it held at `_SHOW_WASH` of the rim in the colour of the loudest drum in
the hit. The reach is timed to the beat (the beat interval, clamped to
`_SHOW_MIN_S`..`_SHOW_MAX_S`; `_SHOW_LIFE_S` with no tempo), so the wall is
lit all the way from one beat to the next at any tempo, and the age is
advanced by `ctx.dt` so that is seconds and not frames. It starts at the
*innermost tile* rather than at zero: on an even grid there is no tile at the
centre, and a wave that began at radius zero would show nothing for the first
tenth of every beat. A soft hit (an onset under `_SHOW_FULL`, off the beat)
plays the same wave over `_SHOW_SMALL` of the wall, shorter and dimmer, and
only when no full wave is still travelling: an accent never cuts the main wave
in half. With no tempo at all there is no beat to pace to, so every hit throws
the whole wall.

**Four weights, and every one of them the same on every tile.** `face` in the
layout is what a tile lights at each level: the whole tile (the rim), a
checkerboard anchored to the tile's own centre (the wash), its bottom text row
(the spectrum breathing through), and a mark at its exact centre (unlit). The
anchoring matters: a checkerboard counted from the wall's left edge is not the
same pattern under a mirror, and neither is a centre mark that picks one of two
centre cells. `tests/test_jp_music.py` holds the picture to that: left-right
symmetric, every frame, over the tiles.

The breathing is the Sequencer's, unchanged: each tile's glow is raised to its
spectrum ring's level (`ring_of`) times `_BREATH`, cool-coloured, skipped in
silence. The top row keeps one lamp per tile column running the bar in eighths,
which is also what puts the mode in the audit's `SELF_ANIMATING` set: with a
frozen spectrum and no tempo the lamps still run, on `dt`.

*Line 737, above `_TILE_MIN_W = 5`:*

The smallest a tile may be, in text cells. A ring on a grid of two tiles is a
rectangle.

*Line 740, above `_SHOW_LIFE_S = 0.45`:*

How long a wave lives with no tempo to pace it to, in seconds.

*Line 741, above `_SHOW_MIN_S = 0.2`:*

The bounds on a wave's life, in seconds: a 300 BPM beat is 0.2 s, and past
about 54 BPM the wave is over long before the next one.

*Line 743, above `_SHOW_MERGE_S = 0.15`:*

A hit this soon after a full wave is the same beat (the detector reports
accents tens of milliseconds late), and does not throw a second one.

*Line 744, above `_SHOW_FULL = 0.8`:*

The onset strength, as the hit strength the rest of the family uses, at which
a hit throws the whole wall rather than `_SHOW_SMALL` of it.

*Line 745, above `_SHOW_SMALL = 0.45`:*

How much of the wall a soft hit's wave crosses: the middle, and no further.

*Line 746, above `_SHOW_SOFT = 0.8`:*

A soft hit's wave, as a share of the full one in brightness and in life.

*Line 747, above `_SHOW_BAND = 0.45`:*

Half the rim's thickness, in tiles. Just under half a tile pitch, so the rim
is one shell of tiles thick and not two.

*Line 748, above `_SHOW_WASH = 0.5`:*

What the wall keeps lit behind the rim, as a share of the rim's brightness:
enough to read as lit, not enough to look like a second rim.

*Line 749, above `_SHOW_FADE = 0.35`:*

How the wave dims as it travels, as the exponent on the life left. Below one,
so the rim stays a rim for most of its way over and the last of it dies at the
edge.

*Line 750, above `_SHOW_HEAT = 0.7`:*

The wave's colour when the drums cannot be named.

*Line 754, in `_tile_size`:*

the pad, grown: half again as wide, twice as tall, never below the floor

*Line 770, in `_wall_layout`:*

`face[t]` is what a tile at level `t` lights, all four stacked, so the mode
picks one by index instead of testing four masks per subcell.

*Line 776, above `rr = (np.arange(h * 4) - top) % (cell_h * 4 + 4)`:*

where each subcell sits inside its tile, wrapping at the gutter, so one
expression describes the tile's four weights

*Line 779, above `panel &= (np.arange(h * 4) >= 4)[:, None]`:*

the top text row belongs to the lamps

*Line 818, above `if st["full"] and (st["since"] < _SHOW_MERGE_S or (st["age"] >= 0.0 and not big))`:*

the same beat, and an accent will not cut a travelling wave short

*Line 835, above `reach = lay["near"] + (st["far"] - lay["near"]) * p`:*

from the innermost tile, not from the middle of a gap

*Line 837, above `ring = np.abs(centre - reach) < _SHOW_BAND`:*

the rim, hot, and the whole tile lit; behind it the wash

*Line 840, above `heat = np.where(ring, 1.0, np.where(wash, st["heat"], _WALL_HEAT))`:*

the rim takes the top of the ramp, the wash the colour of the drum

*Line 868, above `for step, tile in enumerate(lay["face"]):`:*

each tile drawn with the one face its level calls for

*Line 876, above `cidx[lit] = colour[np.maximum(tr[0::4], 0)][:, np.maximum(tc[0::2], 0)][lit]`:*

a cell takes the colour of the tile it is in, and only if something is lit

*Line 885, above `if here and beating:`:*

the eighth the bar is on, and a beat under it when there is one

Desktop-only for now (`modes.DESKTOP_ONLY`): the Android font has no octant
glyphs, and new modes stay off Android until the user picks them.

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

The wall's share of it is the beat and the breathing, which it keeps, and none
of the rest: it throws one wave per beat off the beat clock (`ctx.beat_phase`),
plays a smaller one for a soft onset, and breathes from the spectrum between
them. It reads no drums for the show's shape (only for the wash's colour), so
there is no per-drum show to place, no `rng`, and no diagonal-show swap: the
`_NO_DIAGONALS` table and the `diagonals` argument of `_pad_geometry` went with
them, since the wall was their only caller.
