# `spektr_audio/modes/falling_bricks_wide.py`

Written for this project, not moved out of code (see [the index](../../README.md)).

## What it is

Four cranes on one wall, the bricks and the rules of [Falling Bricks](falling_bricks.md). One wall 40
columns wide, one pair of sides, one floor. A row clears only when all 40 cells of it are full.
`falling_bricks_wide.py` is one call, `falling_bricks.draw_well(ctx, "falling_bricks_wide")`.

`_well_geometry(w, h)`: four cranes from 82 columns, three from 62, two from 42, a lane of 10 columns
each. Up to 20 rows, never more than three quarters of the columns, so the wall is always wider than
it is high. A cell is `ch` text rows by up to `3*ch` columns: the width is filled first, and a cell
stays near square. Under 42 columns it is the wall with one crane.

## Four cranes, one wall

The shared state is one `_state` (bricks, flashes, sweep, sparks) with a `players` list. Each crane
has its own generator (`_SEED + 11 * i`), bag, clock and beat offset (`_OFFSETS`: on the beat, half
after, a quarter either side), so the landings ripple across the screen.

- **Lanes.** Crane `i` starts over the middle of its lane (`mid`) and may lay anywhere from 3 columns
  left of it to 3 right of it (`_REACH`). The overlap fills the seams.
- **No open column.** With one crane the last column is kept open for a brick on its end. Here that
  column would hold every row hostage to one crane, so the builder runs with `well=False`: no cost
  for the last column, and the bumps count every column.
- **Nobody lays on anybody.** A crane plans around the cells other hanging bricks are going to fill
  (`_taken`, passed to `_plan` as `blocked`). Landing rows still come from the real wall, so a brick
  never rests on one that has not landed yet.
- **A clear re-aims everyone.** Rows above a cleared one come down, so every other hanging brick
  plans again (`_replan`). It keeps its size and how far it has come down.
- **One end.** Too high a wall goes for all four, every brick in the air with it, and all four start
  again together.

Measured over 90 s at 188 x 50, 120 bpm: 47 rows in 20 goes, one fall, no holes. 2.3 ms a frame on
average, 4.6 ms at the 99th percentile.
