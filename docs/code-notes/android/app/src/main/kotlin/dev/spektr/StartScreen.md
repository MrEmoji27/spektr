# `android/app/src/main/kotlin/dev/spektr/StartScreen.kt`

## StartScreen

The Android start screen: drawn while Python loads, so it cannot ask the engine for anything.

A show in about two seconds, every step timed in seconds, so it plays the same at 60 and 120 Hz:

- **Power on** (0 to 0.3 s): a beam opens across the middle from the centre out, CRT style.
- **The bars** (0.15 to 1.1 s): thirty-two bars rise off the beam, with a dim reflection under it,
  and dance. Three kicks ([KICKS]) jump them, throw sparks off their tops and punch the whole
  picture in a little.
- **The word** (from 1.05 s): the bars rush to the middle and go, and "spektr" lands a letter at a
  time with an overshoot, its colour split in two and coming together as it lands; a ring runs out
  from it.
- **The tagline** types itself in with a cursor.

It lasts at least [MIN_S] and holds until the engine is up; while it waits, a small equaliser under
the tagline keeps dancing so it never looks stuck. Then the word zooms through and the screen fades
into home. A tap skips it once there is a home screen to skip to.

The loop below starts once and runs for the whole intro; read through this, or it keeps the
`ready` of the first composition (always false: Python takes seconds) and never leaves.

The sparks each kick throws: which bar, which way, how fast. Seeded: the same show every time.

The theme's colours along its bright part: the bottom third of a ramp is near the
background (black on most themes) and would draw nothing.

## kick

The kicks: each one an envelope that jumps to 1 and falls off in a tenth of a second.

## tone

Power on: a beam opens from the centre, bright, then settles to a thin line under the bars.

The bars, off the beam, with a dim reflection under it.

Up the ramp with height, and across it from left to right, drifting.

Sparks: each kick throws some off the bar tops; they arc and fade in about 0.7 s.

The word: a letter at a time, each dropping in with an overshoot, its colour split
in two (cool to one side, hot to the other) closing as it lands.

A light runs along the word through the theme's colours, round and round.

A ring runs out from the word as the last letter lands.

The tagline types itself in, a cursor at its end.

Still loading after the show: a small equaliser keeps dancing under the tagline.

