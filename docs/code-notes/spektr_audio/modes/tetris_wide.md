# `spektr_audio/modes/tetris_wide.py`

Written for this project, not moved out of code (see [the index](../../README.md)).
Added 2026-10-02 (stage 2 of the Tetris plan).

## The mode

**Tetris Wide** (wild family, desktop only for now) is the same game on a board as
big as the window. It borrows everything it can from [`tetris.py`](tetris.md): the
piece shapes, the placement search, the drawing and the effects. What is its own is
the **timing**: more than one piece in the air, landing on the groove.

Board (`_geometry(w, h, wide=True)`): the smallest cell that keeps the board at 64
columns by 32 rows or fewer, so a bigger terminal gets bigger cells and a small one
finer cells. 188x50 is 46 by 24 cells of 4x2 characters (184 of 188 columns, 49 of 50
rows). 120x30 is 58 by 29 of 2x1. Below 16 columns or 12 rows it draws nothing.

## The groove

Time is **beats** (`st["bt"]`), from the beat clock (`beat_phase` plus a wrap
counter), or a 0.6 s timer when there is no tempo. A **tick** is half a beat, and a
bar is eight ticks.

`_listen` keeps `mem[8][3]`: for each tick of the bar, how strongly a kick, a snare
and a hat sounded there. A hit adds `_HEARD` (0.6) to its tick's slot. When the
tick's window closes, the slot is multiplied by `_DECAY` (0.6). A drum that keeps
playing settles near 0.9; one that stops is gone (below `_NEED`, 0.5) in two bars.

At each tick `k`, `_schedule` sends the pieces that will land at tick `k + 2`, one
beat later. It reads `mem` for that slot a bar ago (`_voice`): the loudest drum
wins, a tie goes to the kick, and below `_NEED` the slot is a rest. The drum picks
the family (`_BY_DRUM`), and the number of pieces: kick `cols // 14`, snare
`cols // 20`, hat 1, so a wider board gets more. Until anything has been heard (the
first bar) it sends one piece on every whole beat from the bag.

So the song's own rhythm shows in the landings, one bar behind it. If the song is
not in four-four the memory is wrong for a bar or two and then follows it.

## A piece in the air

Every piece falls for exactly one beat from `bt0` to `bt1` and locks when the beat
clock reaches `bt1`, so landings sit on the half-beat grid. A test measures every
landing within 70 ms of it, and the median within 40 ms (one frame is 17 ms).

- It drops straight down its own column (`straight` in `_pose`): it spawns above its
  column and only turns in place, about its centre, so two pieces never cross.
- `_aim` finds each piece's landing row every frame, in landing order, on the real
  board plus the pieces that land before it. It eases toward the row (rate 14 a
  second), so a clear that moves the stack under a piece slides it, not snaps it.
- `_below` is the board as it will be once everything in the air has landed. A new
  piece is planned on that, so two pieces never choose the same gap.
- A piece whose column has no room any more is dropped quietly.

## The player

The same as stage 1, with two changes for a board this wide:

- `_shortlist` ranks every placement by the gaps it leaves under the piece, in
  numpy, and only the best `_KEEP` (8) are scored in full. A full search on 46
  columns cost about 11 ms a piece. The shortlist costs under 1 ms.
- The well penalty grows with the width (`cols / 10`), and a placement in the last
  column ranks last in the shortlist until the stack is near its danger height. Rows
  can only complete through the well, so the stack builds up, then an I piece clears
  four at a time, or the stack passes the target and the well is used. Heights
  (`_TARGET` 0.45, `_DANGER` 0.65) are fractions of the rows, which is exactly the
  old 9 and 13 on a 20-row board, so the classic mode did not change.

An I piece that clears three rows leaves one cell in the well until that row fills.
That is fine, and a test allows it (never more than four cells).

## The rest

Everything drawn comes from `tetris.render`: bevelled cells, frame and floor, the
bass and treble meters as walls, sweeps, collapse and sparks (a pool of 320, the
classic mode's is 96), and the game-over drain. Differences: no ghost (with several
pieces in the air it is noise), and a landing only glows (`_LAND`, 0.35) and does
not nudge the board; a line clear still does.

When the top four rows fill at a tick, `tetris._game_over` runs, the pieces in the
air are dropped, and nothing is sent until the drain is done. Silence freezes
everything, including the beat time. If the beat time jumps by more than two beats
(coming back from silence), the pieces in the air are dropped and the tick counters
start again.

Cost at 188x50: about 1.1 ms a frame on average, about 3 to 4.5 ms at the 99th
percentile. The worst frame is a spawn, the shortlist for up to four pieces.

## Not done

Nothing reads the bar position or the chords; the bar is counted in ticks from the
start, not from the song's downbeat. The spectrum does not shape the board.
