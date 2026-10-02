# `spektr_audio/modes/tetris_wide.py`

Written for this project, not moved out of code (see [the index](../../README.md)).
Added 2026-10-02 (stage 2 of the Tetris plan), and redone the same day.

## What it is

The [Tetris](tetris.md) board stretched across the window. It is the same game: ten
columns, twenty rows, one piece on every beat, the same player, the same effects. The
only change is the shape of a cell. In Tetris a cell is square in characters (`2*ch`
wide, `ch` tall). Here it keeps the same height and grows to `(w - 4) // 10` wide. On a
188x50 terminal that is 18 characters, against 4: the board goes from 44 columns to 182,
four and a half times wider. On 120x30 a cell is 11 wide against 2.

`tetris_wide.py` is one line of code: `tetris.draw(ctx, "tetris_wide", True)`.

## What changes besides the width

- **The slide is in characters.** In Tetris a piece slides sideways a whole column at
  a time. With cells 18 wide that would jump 18 characters, so `_pose(p, smooth)`
  keeps the left edge as a fraction, and `_piece_layer` places each cell at
  `round((left + dc) * cw)`. The cells of one piece stay a whole `cw` apart, and a piece
  comes to rest exactly on its column. Tetris keeps the whole-column slide.
- **The height does not change.** The cell height is `h // 20`, the same as in Tetris,
  so the board is as tall as it was. On a tall, narrow window the wide mode is the
  same size as Tetris, because the cell cannot be narrower than a square.
- Bevel, sweep, sparks and the game-over drain run on the stretched cells unchanged. The
  bevel is one character on each side of a cell, so a big cell is mostly flat colour.

## History

The first wide mode (commit `1f53211`) was a different idea: a board 46 columns wide with
several small pieces in the air, landing on the groove. It was tried and judged a miss.
The groove idea (learn which drum plays on which half-beat of the bar, and land pieces
there a bar later) is in that commit if it is ever wanted again.

## Not done

The cell is wider than it is tall, about 4.5 to 1 on a big terminal, so the blocks look
like flat bars. If that is too much, cap the cell width (and leave margins), or let the
board grow to more than ten columns.
