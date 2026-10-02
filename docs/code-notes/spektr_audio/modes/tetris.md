# `spektr_audio/modes/tetris.py`

Written for this project, not moved out of code (see [the index](../../README.md)).
Reworked 2026-10-02 (stage 1 of the Tetris plan; stage 2, a wide board that uses the
whole screen, is a separate mode, not built yet).

## The mode

**Tetris** (wild family, desktop only for now) is a board that plays itself to the
music. One piece locks in on every beat.

Board: 10 columns, up to 20 rows, one cell a text row by two text columns so a
cell looks square. The cell grows with the terminal (`ch` text rows by `2*ch`
columns, capped by height and width). One extra row under the board is the floor.
Below 12 rows or 24 columns it draws nothing (`_geometry`).

## How a piece moves

Everything is timed in seconds, and the fall is timed off the beat clock.

1. On a beat the last piece locks, and a new one spawns above the board.
2. The AI (`_plan`) has already chosen where it goes. The piece falls for the whole
   beat: its height is `u ** _FALL_POW` of the way down, `u` being the beat phase
   (or the 0.6 s timer when there is no tempo), so it lands exactly on the next beat
   and falls faster as it goes. It never rises: `p["u"]` only grows.
3. It turns and slides sideways while it is still in the free band at the top
   (`_FREE_BAND`, `u_end` per piece), so it can never cut through the stack. Turns
   and the slide are centred, so a turning piece spins about its middle.
4. It is drawn at **half-row steps**: a half-row bitmap, folded two rows to a text
   row into `▀`, `▄` or `█`, so it slides instead of hopping a whole cell.

With no tempo the same cycle runs from a 0.6 s timer. Silence freezes the game.

## Which piece

A hit that the drums can name picks its own family (`_BY_DRUM`): kick from I and
O, snare from T, S and Z, hat from L and J. Otherwise a seven-bag. The random
generator is seeded (`_SEED`), so goldens stay stable.

## The player

A greedy placement search over every turn and column, one piece deep, scored by
`_score`: holes (the heaviest cost), bumpiness of columns 0 to 8, height above
`_TARGET`, a cost for filling the last column, and a reward for clearing lines
(`_CLEAR`: 1 line is small, 4 lines is big).

The last column is kept open as a **well**. Rows cannot complete without it, so
the stack builds up solid, and an I piece dropped upright clears four lines at
once. Above `_DANGER` rows the well is given up so the stack cannot top out. The
weights were found by simulation (`_W_*`, `_TARGET`, `_DANGER`) on six seeds of
1200 seven-bag pieces:

| | before (Lee's four numbers) | now |
|---|---|---|
| holes, mean on the board | 2.4 | 0.7 |
| four-line clears | 0 to 2 | about 33 |
| mean stack height | 3.4 rows | 4.5 rows |
| game overs | 0 | about 3 per 1200 pieces |
| search time per piece | 4.7 ms | 1.0 ms |

The landing row comes from the column heights (`_tops`, `_landing`), not from
trying every row. A game over is when something lives in the top `_TOP_FREE` rows
at a spawn.

## Look

- **Cells** have a lit top and left and a shaded bottom and right (`_bevel`), by
  colour only, so they read as blocks on any size and theme. The falling piece uses
  the same edges.
- **Ghost**: where the piece will land, `░` in a dim version of its own colour.
- **Frame**: the bass meter (left) and treble meter (right) are the walls, and a
  floor with corners closes the bottom.
- **A lock** lights its cells and gives the board a one-row nudge down that fades.
- **A line clear** sweeps left to right (`_view`): a bright front, cells behind it
  gone. Sparks fly off each row. Then the rows above fall into place
  (`_collapse`, with `shift` saying how far each fell). The sweep is 0.45 of a beat
  and the fall 0.30, so it is done before the next piece lands. More lines mean a
  bigger flash and more sparks.
- **Sparks** are a pool of 96 (`sy`, `sx`, `svy`, `svx`, `sl`). `sy < 0` is a free
  slot, and a spark that leaves the top of the screen is dead too.
- **Game over** greys the stack, wipes it away from the top down, and then waits
  (`_OVER_S`, `_HOLD_S`) with no piece, before play starts again.

Cost at 188x50: 0.5 ms a frame on average, about 2 ms at the 99th percentile.
Planning is 1 ms, once a beat.

## Shared with Tetris Wide

`tetris.py` is also the engine for [Tetris Wide](tetris_wide.md), so the width is a
parameter (`geo["cols"]`, `board.shape[1]`), not the constant `_COLS`:

- `_geometry(w, h, wide)` gives either the classic 10-wide geometry or the wide one.
- `render(ctx, st, geo, pieces, ghost)` draws the board, any number of pieces in the
  air, walls, floor and sparks. The classic mode passes one piece.
- `_commit` puts a landed piece on the board and starts a clear; `_lock` is the
  classic mode's wrapper. `_advance` runs the timers and the sparks. `_game_over`
  starts the drain.
- `_plan(..., keep=N)` scores only an `N`-candidate shortlist (`_shortlist`).
- `_pose(p, cols)` takes `straight` pieces (the wide mode's) as well.

Nothing here changed what the classic mode draws: the goldens were identical before
and after the move.

## Not done

Playing it by hand was ruled out for now (asked and answered 2026-09-29): a
music-driven show only. It is in `modes.DESKTOP_ONLY` until the user has seen it.

The board is still one 10-wide board. On a wide terminal most of the screen is
empty. Stage 2 is the answer, as its own mode.
