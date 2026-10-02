# `spektr_audio/modes/tetris_wide.py`

Written for this project, not moved out of code (see [the index](../../README.md)).
Added 2026-10-02 (stage 2 of the Tetris plan), and redone twice the same day.

## What it is

Four [Tetris](tetris.md) boards side by side, merged into one mode: four separate games, each
the size and look of the classic board, sharing one floor and one set of walls. On a 188x50
terminal they take 165 of 188 columns. `tetris_wide.py` is one line of code,
`tetris.draw_bank(ctx, "tetris_wide")`; everything else is in `tetris.py`.

`_bank_geometry(w, h)` gives the layout. The number of boards is the most that fit at the
smallest cell, up to four (`_BANK`): 4 from 85 columns, 3 from 64, 2 from 43, 1 from 22. The
cell height is the classic one. The cell width is the classic one too, or up to half again as
wide (`3 * ch`) when there is width to spare, so a 150-column window is not mostly empty.

## Four different games

- **Own seed.** `_SEED + 11 * i`, so each board has its own piece sequence. Each board also
  reads the drums at its own moment, so which pieces the kicks and snares choose differs too.
- **Own part of the beat.** Board `i` runs the classic `_step` on a beat phase shifted by
  `_OFFSETS[i]` (0, 0.5, 0.25, 0.75 of a beat), so its pieces lock there: on the beat, half a
  beat after it, and a quarter either side. With no tempo, the shift is a different starting
  point on the 0.6 s timer. The landings ripple across the screen.
- **Own everything else.** A board's stack, sweep, sparks and game-over drain are its own: one
  board filling up and draining does not stop the others (a test checks it).

## Shared frame

- **Walls** are one spectrum meter, `n + 1` walls for `n` boards: each lights from the floor
  with a slice of the spectrum, bass on the left to treble on the right
  (`edges = (arange(n + 2) / (n + 1)) ** 1.7`, a curve so the bass does not take half the
  bands).
- **One floor** runs under every board, with a `┻` foot under each inner wall and `┗` `┛` at
  the ends.
- Sparks of every board are drawn last, so they fly over the walls.

Cost at 188x50: about 1.6 ms a frame on average, about 3.3 ms at the 99th percentile. At
400x100 about 2.1 ms.

## History

Commit `1f53211` was a different idea: one 46-column board with several small pieces in the
air, landing on the groove (it learned which drum plays on which half-beat of the bar). The
user called it a miss. Commit `5ea2fc0` was the classic board stretched four and a half times
wider: also not what was meant. This is the third, and it is what was meant: four games merged.
The groove code is in `1f53211` if it is ever wanted.

## Not done

The four boards do not talk to each other. A clear on one board could send rows to the next, as
in a two-player game, but nobody asked for it.
