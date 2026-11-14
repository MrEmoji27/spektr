# `modes/boombox.py`: Boombox

ASCII art that plays. Asked for on 2026-11-14: an ASCII art mode that "moves if there happens
to be music and if no music then it will stand still like completely motionless". The details
were left to me. I picked a boombox: every part of one has a job a sound can do.

It is desktop only (`DESKTOP_ONLY`) until the user has seen it and said keep.

## The rule: the sound moves it, the clock does not

Nothing here reads `ctx.t`. Every moving part is an envelope fed by the sound, or an angle
added to only while there is sound. So silence is a still picture, to the cell. A test draws
400 frames of silence and compares every one.

It IS in the audit's `SELF_ANIMATING` list. That list means "moves when the spectrum holds
still", and a steady tone is sound: the tape turns. It does not mean "moves in silence".

Envelopes under `DEAD` (0.02) are set to zero. An exponential never gets there by itself, and
a cone that creeps for ten seconds is not still.

## What the music does (`_listen`)

- **A kick** (the drum detector's kick, else any onset): `punch` on the cones (0.13 s), `hop`
  for the whole box (0.16 s), and a ring of sound out of each side (`waves`, 0.75 s, five at
  most, no two closer than 0.16 s).
- **Level** turns the tape: `reel` is an angle, `tape` is how much has wound across (three
  minutes a side). Both stop dead in silence.
- **Dials** ease in 0.25 s: volume, bass, treble, balance, and the tuner's needle, which sits
  on the loudest note of the chroma.
- **Bands** fill the level display, ten bars.
- **The keys:** play is down while there is sound. 0.8 s after it stops, stop goes down.

## How it is drawn

`_Sheet` is a picture of brightness, three samples down and two across a cell: the six parts
`asciiart.to_ascii` wants. Boxes, lines, discs and rings, all with soft edges half a sample
wide. The soft edge matters: it is what gives the ASCII pass a slope to see.

The box is laid out on a sheet 100 by 40 and fitted to the screen (`_still`). At 190x50 a
sheet unit is 1.37 cells.

**Most of it is drawn once.** `_still` draws everything that never moves into `box`, and the
floor into `floor`. A frame copies the floor, lays the box over it moved up by the hop in whole
samples, then draws only what moves: the cones (from a kept distance field, `cones`), the arcs
(from kept strips beside the box, `strips`), four dial pointers, the needle, the bars, the
reels, one key. First cut drew everything every frame: 6.8 ms. Now 3.1 ms.

Real letters go on last (`_write`): "spektr" on the cassette, "S T E R E O" under the keys. A
maker's name is letters, not shading.

Colour follows the brightness, from 35% of the ramp up.
