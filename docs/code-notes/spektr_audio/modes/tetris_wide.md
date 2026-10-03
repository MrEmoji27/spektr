# `spektr_audio/modes/tetris_wide.py`

Written for this project, not moved out of code (see [the index](../../README.md)).
Added 2026-10-02 (stage 2 of the Tetris plan). Redone a fourth time 2026-10-03.

## What it is

Four [Tetris](tetris.md) games merged into one well. The user: "merge the 4 tetris instance as
one and dont scale it just make 4 of them as one like merge them". So: one board 40 columns
wide (`_COLS` times four), its cells exactly the classic size (`cw = 2 * ch`, never wider), one
pair of walls, one floor. Four players drop pieces into it at once. A line clears only when
all 40 cells of it are full. `tetris_wide.py` is one call, `tetris.draw_well(ctx, "tetris_wide")`.

`_well_geometry(w, h)`: four lanes from 82 columns, three from 62, two from 42, one from 22. The
cell height is the classic one when four boards' worth fits the width; on a window too narrow
for that (400 x 100 is one) the cells shrink, they are never stretched.

## Four players, one board

The shared state is one `_state` (board, flashes, sweep, drain, sparks) with a `players` list.
Each player has its own generator (`_SEED + 11 * i`), bag, clock and beat offset
(`_OFFSETS`: on the beat, half after, a quarter either side), so the landings still ripple
across the screen.

- **Lanes.** Player `i` spawns over the middle of its quarter (`mid`) and may place anywhere
  from 3 columns left of its quarter to 3 right of it (`_REACH`). The overlap is what fills the
  seams; with strict quarters the seams stayed open and the well filled up.
- **No well column.** The classic AI keeps the last column empty for an I piece. In a 40-wide
  well that column holds every line hostage to one player's I pieces. Merged pieces plan with
  `well=False`: no well term, and the bumpiness counts every column.
- **Nobody lands on anybody.** A player plans around the cells other falling pieces are going
  to fill (`_taken`, passed to `_plan` as `blocked`). Landing rows still come from the real
  board, so a piece never rests on a piece that has not landed yet.
- **A clear re-aims everyone.** Rows above a cleared line drop, so every other falling piece
  plans again on the new board (`_replan`). A piece keeps its kind and how far it has fallen.
- **One drain.** A full well drains for all four, every piece in the air goes, and all four
  start again together.

Measured over four minutes at 100 x 24, 120 bpm: 170 lines and 1 drain. Classic Tetris over the
same run: 145 lines and 4 drains.

## Cost

Planning used to copy the board and redo every column for every candidate: 3 ms a plan on 40
columns. `_score` now works out only the columns the piece touches, in plain ints, and gives
exactly the number the old one gave (`_score_slow`, still used when a line would clear; 268,200
candidates checked equal). 0.74 ms a plan on a 16-column lane, 0.43 ms on the classic board.
The worst frame, a spawn and three re-aims together, is about 6.6 ms; the mean is far under.

## History

`1f53211`: one 46-column board with small pieces landing on the groove. A miss. `5ea2fc0`: the
classic board stretched four and a half times wider. Not it. Then four boards side by side
with walls between them. This one merges those four into one well.
