# `spektr_audio/modes/falling_bricks.py`

Written for this project, not moved out of code (see [the index](../../README.md)).

## The mode

**Falling Bricks** (wild group, desktop only) is a wall that builds itself to the music. A crane
lowers a brick on a rope and lays it on the beat. One brick a beat.

The wall is 16 columns by up to 12 rows, and always wider than it is high. A cell is `ch` text rows
by `2*ch` columns, so it looks square, and grows with the terminal (`_geometry`). A narrow window
gets fewer columns, down to 10. One extra row under the wall is the floor. Under 8 rows or 10 columns
it draws nothing.

## The bricks

Five sizes (`_SIZES`): a quarter (1 x 1), a half (1 x 2), a plain brick (1 x 3), a long one (1 x 5)
and a slab (2 x 3). Every one is a solid rectangle. It can be laid flat or stood on its end.

A hit that the drums can name picks from its own family (`_BY_DRUM`): a kick brings a long one or a
slab, a snare a plain one, a hat a quarter or a half. Otherwise a shuffled bag of all five. The
random generator is seeded (`_SEED`), so goldens stay stable.

## How a brick moves

Everything is timed in seconds, and the fall is timed off the beat clock.

1. On a beat the hanging brick is laid, and a new one appears above the wall.
2. The builder (`_plan`) has already chosen where it goes. The brick comes down for the whole beat:
   its height is `u ** _FALL_POW` of the way, `u` being the beat phase (or the 0.6 s timer when
   there is no tempo), so it lands exactly on the next beat. It never rises: `p["u"]` only grows.
3. It turns and slides sideways while it is still high (`_FREE_BAND` of the wall's height, `u_end`
   per brick), so it does not cut through the wall.
4. It is drawn at half-row steps, so it slides instead of hopping a whole cell (`_piece_layer`).

Silence freezes the work.

## The builder

A greedy search over every turn and column, one brick deep, scored by `_score`: holes (the heaviest
cost), bumps, height over a target, a cost for filling the last column, and what a clear is worth
(`_CLEAR`). One or two rows at once cost points, three or more earn them, so it waits: the last
column stays open and a brick stood on its end finishes several rows. Over the panic height the
column is given up. `_limits` turns the wall's height into the target, the panic height and the
rows that must be free.

Measured with `_CLEAR` and `_W_WELL` as they are, 90 s at 120 bpm: 33 rows in 11 goes, eight of them
three rows and two of them four, no holes, no falls. With a reward for single rows it was 32 rows in
31 goes and a wall a row lower.

`_score` works out only the columns the brick touches, in plain ints, and gives exactly the number
`_score_slow` gives (that one is still used when a row would clear).

## Look

- **Whose brick is it.** `st["ids"]` holds a number a brick, laid beside `board` (the sizes). An
  edge is where the number changes (`_wall`), so a brick has no seams inside it and two bricks of
  the same size side by side still read as two.
- **Mortar** is half a cell: the last text row of a brick is `▀`, its last column `▌`, the corner
  `▘`. At one text row a cell there is no room under a brick, only beside it.
- **Light**: a lit top and left edge, and a small change of shade a brick (`_GRAIN`).
- **The rope** runs from the top of the wall to the hanging brick, behind anything laid.
- **The sides** are the bass meter (left) and the treble meter (right); a floor with corners closes
  the bottom.
- **Laying** a brick lights it and gives the wall a one-row nudge down that fades.
- **A clear** sweeps left to right (`_view`): a bright front, cells behind it gone, sparks off each
  row. Then the rows above come down (`_collapse`, `shift` saying how far each fell). The sweep is
  0.45 of a beat and the fall 0.30, so it is done before the next brick lands.
- **Sparks** are a pool of 96 (`sy`, `sx`, `svy`, `svx`, `sl`). `sy < 0` is a free slot.
- **Too high**: the wall greys, wipes away from the top down, waits (`_OVER_S`, `_HOLD_S`), and
  the work starts again.

Cost at 188x50: 1.0 ms a frame on average, 2.4 ms at the 99th percentile.

## Shared with Falling Bricks Wide

[Falling Bricks Wide](falling_bricks_wide.md) is one wall with four cranes, so this file holds what
both use, written for any width (`geo["cols"]`, `board.shape[1]`). A crane (clock, generator, bag,
brick) is kept apart from the wall (bricks, flashes, sweep, sparks): `_timing` moves a crane's clock,
`_decay` the wall's, `_act` lays and lifts. With one crane the same dict is passed as both.
