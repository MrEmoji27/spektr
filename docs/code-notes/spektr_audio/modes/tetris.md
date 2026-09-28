# `spektr_audio/modes/tetris.py`

Written for this project, not moved out of code (see [the index](../../README.md)).

## The mode

**Tetris** (wild family, desktop only for now) is a board that plays itself to the
music. One piece locks in on every beat.

Board: 10 columns, up to 20 rows, one cell a text row by two text columns so a
cell looks square. The cell grows with the terminal (`ch` = 2 columns per unit,
capped by height and width). Below 12 rows or 24 columns it draws nothing.

## How a piece moves

Everything is timed in seconds through `ctx.dt`, and the drop is timed off the
beat clock, not off onsets.

1. On a beat the last piece is forced down (if it is still in flight) and locks,
   and a new one spawns.
2. The AI (`_plan`) already chose where it goes. The piece rotates in steps of
   `_ROTATE_S` and glides sideways over half the beat, sinking slowly.
3. `_DROP_S` (0.07 s) before the next beat it hard drops, so the impact lands
   *on* the beat, not after it. The test measures the median lock at under 0.06 s
   from a beat at 120 bpm.

With no tempo the same cycle runs from a 0.6 s timer. Silence freezes the game.

## Which piece

A hit that the drums can name picks its own family (`_BY_DRUM`): kick from I and
O, snare from T, S and Z, hat from L and J. Otherwise a seven-bag. The random
generator is seeded (`_SEED`), so goldens stay stable.

## The player

A greedy placement search over every turn and column, scored with the usual
four numbers: aggregate height, lines cleared, holes, bumpiness (weights from
Yiyuan Lee's well-known Tetris AI, `_W_*`). No look-ahead, so it leaves the odd
hole and the stack drifts up over minutes; at `_TOP_FREE` (4) rows from the top
the board is cleared with a dissolve (`_OVER_S`) and play restarts. In a
3-minute run at 120 bpm it cleared lines all the way through and never topped out.

A full row flashes for `_FLASH_S` while the rows above it drop at once (the
flash is drawn from a copy, so the board logic never waits for the animation).
A lock lights its cells and pulses the whole board (`_HIT_S`, `_IMPACT_S`).

## What the music does besides the beat

The two walls are level meters: the left one follows the bass (`ctx.range(0,
0.15)`), the right one the treble (`ctx.range(0.5, 1)`). A ghost (`▒`) marks where
the falling piece will land.

Cost: about 14 ms on a spawn frame at 96x30 (the placement search), well under
1 ms otherwise. That is once a beat.

## Not done

Playing it by hand was ruled out for now (asked and answered 2026-09-29): a
music-driven show only. It is in `modes.DESKTOP_ONLY` until the user has seen it.
