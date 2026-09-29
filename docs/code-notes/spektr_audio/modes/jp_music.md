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
- ``JP LED Wall``, a wall of small LEDs with a show on every beat, and a
  director that changes the show as the song goes.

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

## `jp_led_wall` (added 2026-09-27, tiles 2026-09-29, reworked 2026-09-29)

A wall of small LEDs, one show at a time, and a director that changes what the
wall does as the song goes.

The wall used to be a grid of big tiles, each one plainly bigger than a
Sequencer pad. That was a rule about size, and a rule about size is the wrong
thing to hang a mode on: it made the wall a grid of pictures of LEDs rather
than a wall of LEDs, there were forty of them at 96x30, and the padding between
them was more screen than picture. The rule is gone. The wall is now the LED
grid itself, drawn at subcell resolution, and it is small.

**The LEDs.** One LED every second subcell. A text cell is 2 subcells wide and
4 tall, so the wall puts two LED rows and one LED column in a cell, and a
one-dot gap between every two LEDs. That makes an LED pitch square on screen
(1 cell wide, half a cell tall) and the wall is 59 by 95 at 96x30, 199 by 399
at 400x100. One dot of margin all round, which is the smallest a subcell grid
can have: a 2w-wide field holds w-1 LEDs and the gaps between them with one dot
left over, and one dot cannot be split in two. The gap and the margin are the
point. A grid of LEDs with no gap between them is a picture; a grid with a gap
is hardware.

**The director.** A wall that plays one show on every beat looks the same in
minute 1 and minute 3, because the beat is the beat. So the mode reads three
slow features off what `Ctx` gives it and keeps them in `ctx.scratch`: a slow
average of `ctx.energy` over eight seconds, a fast one over one second, and
the rate of accented onsets over four seconds. Those three name a section:

- **calm** -- low energy, few onsets. The spectrum as a soft field, one slow
  wave about a bar long, and only a ring or a corner ring when something hits.
- **build** -- energy rising over the last few seconds. Shows that widen and
  quicken as the build goes on: each show reaches further than the last, over
  twelve seconds from a third of the wall to all of it, and crosses in 60% of
  the time so the wall both grows and speeds up. The spectrum's floor rises
  with it.
- **hit** -- the steady groove. The per-beat wave from the middle, plus a drum
  show for every hit the drums can name.
- **peak** -- energy and onset rate both high. The fullest shows, the hottest
  colour, and on the first beat of the bar a strobe: a checker that flips, or
  the whole wall at once.
- **break** -- the floor fell out after a loud stretch. Nothing plays on the
  beat at all; the hats throw a broken ring and everything else stays dim.

A section holds for three seconds before the next can take it. That is the
hysteresis: without it the wall trades places between two readings of the same
stretch several times a bar, which is worse than being a bar late. It is also
why `st["held"]` counts seconds and not `ctx.t`: the dwell is a duration, so it
has to be timed in seconds, and it is the same rule the whole family obeys.

**The vocabulary.** Ten shows, and who plays each one:

| show | what it is | played by |
|---|---|---|
| `ring` | a rim out from the middle | beat, kick |
| `ring_corner` | the same out from the top-left corner | beat |
| `square` | an expanding square from the middle | beat |
| `spokes` | eight arms out of the middle | beat |
| `cross` | a cross out of the middle | snare, beat |
| `h_wipe` | a bar crossing the wall top to bottom | snare, beat |
| `v_wipe` | the same left to right | snare, beat |
| `pulse` | the whole wall at once | kick, the peak downbeat |
| `checker` | a checker of 2x2 LED blocks, flipping | the peak downbeat |
| `sparkle` | a broken ring, and a broken field behind it | hat |

A hit the drums cannot name plays the section's own beat list, and so does a
hit with no tempo behind it at all. Nothing is listed more than twice running:
`_wall_pick` remembers the last show and, once it has run twice, bans it until
the list offers something else. That is the whole of the variety rule, and it
is why a four-show list does not feel like four shows.

**One show, one shape.** Every show is a single mask over the whole LED grid,
and the mask is a *shape*: a distance band, a square band, one bar, one pair of
arms, or a checker. There is no per-LED randomness anywhere in the wall, and no
`rng`. That was the old wall's mistake, and it cost more than it looks: with
four unrelated things happening at once at 1.5 cells by 3 cells, nothing read
as a shape, and a mirror had no place in any frame of it. `tests/test_jp_music.py`
now checks every show against the family it belongs to, and that the lit LEDs
of one show lie in one band.

The show is timed off the beat clock (`ctx.beat_phase` wrapping), never off the
onsets, when there is a tempo: the detector reports a beat late and misses most
of them on real music. A show's life is the beat interval clamped, so the wall
is lit from one beat to the next at any tempo, and the age is advanced by
`ctx.dt` so that is seconds and not frames. It starts at the *innermost* LED of
its family rather than at zero, because on an even grid there is no LED at the
centre and a wave that began at radius zero would show nothing for the first
tenth of every beat. A soft hit (an onset under `_WALL_FULL`, off the beat)
plays the same show over `_WALL_SMALL` of the wall and at `_WALL_SOFT` of the
brightness, and only when nothing is still travelling: an accent never cuts the
main show in half.

**The field under the show.** One band a row, the bass at the foot, so the
wall is lit from the bottom up as far as the spectrum reaches. A slow wave
crosses it, quickening through a build. A radial bowl keeps the middle a shade
brighter than the corners. The colour of a row follows its level, the section's
tint and the wave, and the key nudges the whole thing along the ramp when the
key is sure enough, slowly, so the wall sits somewhere different in a song in F
than in a song in A. A show always sits above all of that, which is what makes
it read as a show on the wall rather than as more wall.

**The playhead** is the wall's own top row of LEDs: one light running the bar,
on the same clock as the rest of the JP family and on the idle bar when there is
no tempo at all. It is why the wall moves on a frozen spectrum, which is what
puts it in the audit's `SELF_ANIMATING` set.

**Silence** shows the idle lattice -- one LED in four, dim, still, no shows --
so the wall is visibly there and off, and the first beat after the music comes
back lands on a wall that was waiting rather than a blank one.

*Line 742, above `_WALL_DOT = 0.05`:*

An LED at or under this glow is off. It is the wall's own black level, and the
field is read against it, so it also decides how much of the wall is lit: the
spectrum's top end flickers across it as the slow wave goes by, which is the
wall breathing.

*Line 746, above `_WALL_BREATH = 1.0`:*

How much of the spectrum the wall shows between shows, and the floor under it
(`_WALL_FLOOR_LIT`). A wall with the music on is never entirely out: at 0.06
the dimmest end of the spectrum still lights the foot of the wall at the
shimmer's trough, and at 1.0 the loudest end is at about 0.8, under a show.

*Line 750, above `_WALL_WAVE_LIT = 0.3`:*

The slow wave, as a share of the field it rides on. Enough to read as a wave
crossing the wall, not enough to put the wall out.

*Line 753, above `_WALL_WASH = 0.5`:*

What the wall keeps lit behind a show's front, and the colour it keeps there as
a share of the front's. Enough to read as lit, not enough to look like a second
rim.

*Line 756, above `_WALL_FADE = 0.5`:*

How a show dims as it travels: the exponent on the life it has left.

*Line 758, above `_WALL_BAND = 1.5`:*

Half a travelling show's rim, in LED pitches. It is in LED pitches and not in
cells because a cell is two rows and one column: 1.5 is three LED rows of rim
at the top of the wall and three columns at the side, which is one shell of
LEDs either way.

*Line 760, above `_WALL_LINE = 1.2`:*

Half a wipe's bar, in LED rows or columns, so a wipe is two LEDs thick.

*Line 762, above `_WALL_ARM = 1.5`:*

Half the cross's arms, in LEDs: three columns across and three rows down.

*Line 764, above `_WALL_ARMS = 8`:*

Spokes in a spokes show, and how many LEDs the twinkle keeps in three. The
twinkle is a distance band with a hole in it, one LED in three, which is what
makes a hat read as a hat and not as a smaller ring.

*Line 767, above `_WALL_CHECK = 2`:*

The checker's blocks, in LEDs a side. Two, because one LED a side is a checker
you cannot see at 96 columns and three is a grid of squares.

*Line 769, above `_WALL_IDLE = 4`:*

One LED in this many is lit while the music is off, and where on the ramp: the
idle lattice is dim but it is not off, or the wall would look broken rather than
idle.

*Line 776, above `_WALL_LOW = 0.03`:*

The floor of the wall's own colour and the span the spectrum covers across it,
`_WALL_LOW + _WALL_SPAN * level`. A show always sits above this, and the gap
between the two is what makes a show read as a show. The span is wide on
purpose: the audit wants a mode to use the ramp it is handed, and a vertical
gradient across the wall is the honest way to use all of it.

*Line 778, above `_WALL_TINT`:*

How far each section's mood pushes the spectrum under it: down in a calm
passage and a break, up a little at a peak. The show carries the brightness, not
the field, so the field's tint stays small.

*Line 779, above `_WALL_TWINKLE_HEAT = 0.07`:*

How far the slow wave moves each row's colour as it goes by. A little, or the
gradient under it stops being a gradient.

*Line 783, above `_WALL_LAMP = 0.8`:*

The playhead: how bright, and how wide a share of the wall its light is. Bright
enough to beat the field, or it would not be a playhead.

*Line 789, above `_WALL_LIFE_S = 0.5`:*

A show's life with no tempo to pace it to, in seconds, and the bounds on a
paced one (`_WALL_MIN_LIFE_S`, `_WALL_MAX_LIFE_S`): a 300 BPM beat is 0.2 s, and
past about 54 BPM a show is over long before the next beat arrives.

*Line 793, above `_WALL_FLASH_S = 0.2`:*

How long a flash lives. A pulse or a checker is a hit, not a wave, and pacing it
to a beat would leave it hanging over the next two.

*Line 796, above `_WALL_MERGE_S = 0.15`:*

Two events this close are the same beat, and do not start two shows. The
detector reports accents tens of milliseconds late, so a snare on beat two
arrives after the beat two show has already gone.

*Line 799, above `_WALL_FULL = 0.8`:*

The onset strength, as the hit strength the rest of the family uses, at which a
hit plays the whole wall rather than a share of it.

*Line 802, above `_WALL_SMALL = 0.45`:*

How much of the wall a soft hit's show crosses, and how bright it is as a
share of a full one.

*Line 807, above `_WALL_BUILD_S = 12.0`:*

A build fills the wall as it goes: this share at its start, over this many
seconds, and its shows cross in `_WALL_RUSH` of the time. The wall both widens
and quickens, which is what a build is.

*Line 812, above `_WALL_SLOW_S = 8.0`:*

The director's slow features: how far back the two levels lean, in seconds, and
the window the onset rate is counted over. The slow one is about a phrase, the
fast one about a bar, and the difference between them is what "changing" means
here.

*Line 817, above `_WALL_RATE_PEAK = 1.2`:*

Onsets a second, at the top of the rate scale, and the rate a quiet passage has
to stay under to count as calm. A peak is a busy second; a calm passage is not
a slow second, it is an empty one.

*Line 821, above `_WALL_DWELL_S = 3.0`:*

A section holds this long before the next can take it, in seconds.

*Line 824, above `_WALL_CALM = 0.1`:*

Energy below this, with few onsets, is a calm passage; above this
(`_WALL_PEAK`), with plenty, is a peak.

*Line 828, above `_WALL_RISE = 1.18`:*

The fast level over the slow one by this much is a build, and under it by this
much (`_WALL_FALL`) from a stretch that was loud (`_WALL_LOUD`) is a break. The
break is checked first: it is the floor falling out of something, and it is
also loud and rising for the first second of a drop, so it has to win.

*Line 833, above `_WALL_KEY_SURE = 0.7`:*

How sure the key has to be before it nudges the wall's colour, how far it can
nudge it, and how slowly it moves there.

*Line 840, above `_WALL_HEAT`:*

Where a show's own colour sits on the ramp, per section, and how many seconds
the slow shimmer takes to cross the wall in each. A calm passage breathes about
as slowly as a bar; a peak does it several times over.

*Line 847, above `_WALL_BEATS`:*

The show vocabulary, the downbeat list and the drum list. The break's beat list
is empty on purpose: a break is sparse, and only the hats play.

*Line 871, in `_wall_layout`:*

The three distance families a show reaches along -- from the middle, from the
top-left corner, and out to the wall's edge as a square -- and each show's own
`near` and `far` on them, so a show crosses the same distance whatever the
terminal size. `near` is the innermost LED, never zero: on an even grid there
is no LED at the centre.

*Line 909, in `_wall_layout`:*

the wall a shade brighter in the middle than at its corners

*Line 1004, above `if section == "build":`:*

the build's share of the wall, growing as the section runs

*Line 1007, above `base = _WALL_HEAT[section]:`:*

a show's colour: the section's own, or the drum's where the drums named one,
weighted so the section sets the mood and the drum sets the identity

*Line 1042, at the end of `_wall_front`:*

a wipe's masks are one row or one column tall; the wall is always read whole,
so they are spread back over it here

*Line 1052, on `if ctx.silent:`*

the idle lattice, and no shows at all

*Line 1060, above `rush = 1.0 + min(1.0, st["held"] / _WALL_BUILD_S)`:*

the slow shimmer, quickening through a build

*Line 1068, above `level = np.asarray(ctx.display_bands(n_r), np.float32)[::-1][:, None]`:*

one band a row, the bass at the foot, and a wave crossing the wall

*Line 1085, on `over = lit > glow`:*

a show takes an LED only where it beats the field; the other way round the
spectrum would swallow every rim

*Line 1121, on `on = lit[0::2].copy()`:*

a text cell holds LED rows 2r and 2r+1 and one LED column, and takes the
brighter of the two, so it is lit if either of them is; the last cell holds one
row, and the right-hand column is the wall's margin. This was wrong by half a
cell once, which put every colour half a row off the lights it belonged to.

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

The wall's share of it is the beat, the breathing and the playhead, which it
keeps, and none of the rest. It has its own show vocabulary and its own
director, and reads the drums for a show's shape now that a show is a shape;
see `jp_led_wall` below.

## JP LED Wall is withheld from 0.6.5 (2026-09-29)

The maintainer's verdict on the second version of the wall (fine LEDs, a section
director): "would not even release it". `hidden=True` was tried first and rejected by
`tests/test_hidden_modes.py`, which holds that the hidden set is exactly the subcell "(o)"
variants. So the function `jp_led_wall` has no `@mode` line: it is in no picker, no
catalogue, no golden and no count, and `--mode "JP LED Wall"` does not find it. The code,
the director and all their tests are kept; the tests call the function directly
(`WITHHELD` in `tests/test_jp_music.py`, `_fn` in `tests/test_robustness.py`). To bring it
back after a redesign, restore the decorator noted above the function, add the name to
`DESKTOP_ONLY`, rebuild the catalogue and goldens, and put its README row back.
What to think about before another round: two attempts have now been rejected, so per the
working notes, ask before building (what should it look like, what should it react to),
and consider showing a mock render for approval first.
