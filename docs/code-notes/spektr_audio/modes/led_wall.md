# `spektr_audio/modes/led_wall.py`

Written for this project (see [the index](../../README.md)). Added 2026-10-03. The mode is
**JP LED Wall**, in the `jp` family, after JP Sequencer. Desktop only.

## Why a third wall

Two walls were built before this one (2026-09-27 and 2026-09-29, in `jp_music.py`) and
both were withheld; the second was "would not even release it". Rendered through a fake
song on 2026-10-03, the reason was plain: almost every LED was lit almost all the time, at
about the same colour, so a beat changed little that the eye could find. More shows would
not have fixed that. Contrast would. The user's brief for this one: a real DJ LED pad (a
Launchpad, a Push) as the reference, the grid reacting systematically and in sync, in
proper shapes. Both old walls and their tests are gone.

## The pads

A pad grid, not a field of dots. `_layout` works in half-cell pixels (a cell is one pixel
wide and two tall, and a terminal cell is about twice as tall as it is wide, so a pixel is
about square). Eight rows of pads (`ROWS`) when there is room, fewer on a tiny window; the
pitch is the height over the rows; the gap between pads is 18% of the pitch (`GAP`), at
least one pixel; as many columns as fit, at most 16 (`MAX_COLS`), at least 4. The grid is
centred. Because there is always a gap of a pixel or more, one cell never holds two pads:
a cell is a whole pad (`█`), the top of one (`▀`), the bottom of one (`▄`), or empty. So
the mode needs no background colour, which matters: a background of 0 is the ramp's low
colour, not the theme's background.

An unlit pad is drawn as `░` in the ramp's low colour, in its whole cells only: faint
hardware, the way an unlit pad on a controller still shows. A lit pad is solid, every cell
of it the same colour.

## Everything from the clock

Nothing on the wall is random and nothing is per pad. Every frame, `light` builds two
arrays over the pad grid, `glow` and `heat`, from layers, each a whole-grid mask; where
layers overlap the brighter wins. `clock` gives the phase through the beat (from
`ctx.beat_phase`, or, with no tempo, the time since the last onset over 0.5 s), the beat of
the bar (`ctx.beat_in_bar` when `bar_confidence` is at least 0.5, else a count) and the
beat's length. A shape steps on sixteenths: `step = floor(phase * steps)` with four steps a
beat, eight late in a build. So the whole grid changes at once, on the grid of the music.

`shape(kind, step, steps, lay)` is the vocabulary, all measured from the grid's centre in
units where the grid's half-height and half-width are both 1, so a ring is the grid's own
rectangle:

| shape | at each step |
|---|---|
| `ring` | the band of pads at the step's distance out (Chebyshev) |
| `diamond` | the same along the diagonal distance (Manhattan) |
| `frame` | a ring from the outside in |
| `plus` | the middle row and column, arms growing |
| `x` | the two diagonals, growing |
| `checker` | a checkerboard, flipping every step |
| `rise` | a band of rows, climbing |
| `wipe` | a band of columns, crossing |

The travelling ones cover the whole grid once per beat, step by step, with no pad in two
steps; the centred ones are mirror-symmetric both ways. Tests hold both.

## The layers

- **Meter.** One column a band (`ctx.display_bands(cols)`), lit from the floor up, with a
  fast attack and a slower fall, and a peak pad that holds and drops. It never rises past
  five of eight rows (`METER_ROWS`) and is coloured from the cool end of the ramp
  (`METER_HEAT`, 0 to 0.3), so the shapes, in the hot end, always read over it.
- **The bar's shape.** Each bar plays the next shape in the section's list (`SHAPES`), at
  the section's heat (`HEAT`), brightest on the beat and with a kick behind it.
- **Snare.** For half a beat after a snare, a full cross.
- **Hats.** Every hat flips which half of the border's pads is lit, a checker along the edge.
- **Peak strobe.** In a peak, the first sixteenth of every bar lights every pad (`STROBE`).
  That is the only time the whole grid is lit; a test runs a 30 s song and holds it.
- **Build riser.** In a build, one row climbs a row a beat, and its colour heats as the
  build goes on.
- **Break.** Only the border, breathing with the level.
- **Silence.** One diagonal lane walking across the grid, four steps a second: the wall is
  on, the music is not.

A hit is `ctx.onsets`; which drum it was is the loudest of `ctx.drums` at that moment
(they are held between hits). A kick swells the shape; a snare or hat needs more than 0.2.

## The director

`section_of` reads the song's shape from three slow numbers, kept in the mode's scratch: a
level averaged over 8 s, one over 1 s, and the onset rate over 4 s. Calm is quiet with few
onsets; a build is the fast level more than 1.18 times the slow one; a peak is loud with
more than 1.2 onsets a second; a break is the fast level falling under 0.6 of a loud slow
one; anything else is a groove. A section holds 3 s before the next can take it. A build
ends after 12 s (`BUILD_MAX_S`), handing over to a peak or a groove: the slow average takes
that long to catch up with a step in loudness, and a build that never ends never gets to
the good part.

## Constants

| Name | What it is |
|---|---|
| `ROWS`, `MAX_COLS`, `MIN_COLS` | eight rows of pads; at most 16 and at least 4 columns |
| `MIN_W`, `MIN_H` | under this the mode draws nothing |
| `GAP` | the gap between pads, as a share of the pitch |
| `LIT` | a pad under this glow is drawn unlit |
| `SLOW_S`, `FAST_S`, `RATE_S`, `DWELL_S` | the director's two levels, its onset window, and how long a section holds |
| `CALM`, `PEAK`, `LOUD`, `RISE`, `FALL`, `RATE_PEAK`, `RATE_CALM` | the director's thresholds |
| `NO_TEMPO_BEAT_S` | a beat's length when there is no tempo |
| `BUILD_S`, `BUILD_MAX_S` | a build's riser heats over 8 s; a build ends after 12 s |
| `BAR_CONFIDENT` | how sure the bar has to be before its downbeat is trusted |
| `HEAT`, `METER`, `SHAPES` | per section: the shapes' colour, how tall the meter reads, and the shape list |
| `METER_ROWS`, `METER_HEAT`, `METER_ATTACK_S`, `METER_DECAY_S` | the meter's ceiling, colours and speed |
| `STROBE` | the peak's downbeat flash lasts this share of a beat |

## How it was checked

Rendered frames of a fake song (calm, build, groove, peak, break) through the real mode;
measured lit pads per section (calm 33, groove 48, build 58, peak 38 of 128 on average,
the whole grid only on the five strobe frames). Not yet seen in a real terminal with real
music.

## The display strip (2026-12-03, gone 2026-12-07)

Gone with the rest of the JP text (the user: "yea remove them"). `TOP` is 0: the pads fill the
screen again. What follows is how it was.

The top two rows are a display now: the song's section (`CALM`, `BUILD`, `GROOVE`, `PEAK`,
`BREAK`) at the left in a hot step of the ramp, an elapsed clock at the right, and two eight
bulb channel meters under them. `TOP` cell rows are reserved in `_layout`; the pad grid is built
and centred in the rest, so it is a little shorter than before.

Unlit pads now use `recede_index` rather than the ramp's low end. On gruvbox, index 0 is the
brightest colour on the ramp, so the ghost grid was the loudest thing on the wall; the measured
recede colour is quiet on every theme (see [`jp`](jp.md)).
