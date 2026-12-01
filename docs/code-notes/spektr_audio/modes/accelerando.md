# `spektr_audio/modes/accelerando.py`

Notes for Accelerando (see [the index](../../README.md)).

## On the GPU (2026-11-27)

The Android app draws Accelerando in a shader (`ACCELERANDO_FS`, id 40) at the screen's own
detail; Python runs the clock (`_advance`) and sends 49 floats (`accelerando_gpu`): the sun's place,
the exposure's span, day- and moonlight, the pillar, the dial, the pole, the stars' turn. Everything
but the stars is the same formula as `_heat`, asked per fragment instead of over the lanes the
terminal keeps (the numpy copy in `tests/test_accelerando_gpu.py` matches it dot for dot).

The stars cannot be a loop over all of them in every fragment. They come once per size
(`accelerando_gpu_bytes`), sorted by distance from the pole, with the index of the first star at
each whole column of distance, so a fragment reads only the stars of its own ring (about one).
Each star is drawn exactly where it is, its trail whole; the terminal snaps it to a block and
samples the trail at 48 points. Lines (rim, hour marks, hatching, furrows, horizon) are
`min(half a design dot, 1.5 screen dots)` thick. Tablet: 60 fps, 1.8 ms a frame, Python 0.5 ms.

## At the song's tempo (2026-11-27)

The user, watching it: "not smooth", and "its speed tied to the bpm of the song". The clock moved a
step on every beat (`m.beat`), eased in `STEP_S`. Now `day_to` grows by `step * bpm / 60 * dt` every
frame: the same distance a beat, laid evenly across it, so time runs at a speed the tempo sets.
No tempo: 1/0.6 beats a second (100 BPM), as the old free-running fallback. The ease (`STEP_S`)
stays and now only smooths changes of speed.

## Pace by the tempo, one clock (2026-12-01)

The user: "tied to the bpm so high bpm songs will drive it crazy and its kinda like the wild mode
just wont slam and at usual music it will go at a smooth pace but rn its fast paced even for an
instrumental song", and "pausing and resume again is reseting the movement progress".

Measured (docs probe accel_pause, Pigalle, read at 137 BPM): five days in 15 s. A step a beat grew
with every BPM and with the loudness, and the section reading found builds and a drop on a
laid-back instrumental, so the rush ran too.

- `pace(bpm)`: `PACE_CALM` (a day a minute) up to 120 BPM, then on a square to `PACE_WILD` (8x)
  at 180. The music's intensity bends it +-15 % (`PACE_SWAY`).
- `wild(bpm)`: the same 120-180 range on a square; the rush's target and a drop's kick are scaled
  by it, so builds and drops race only on fast music.
- One clock per widget (`_CLOCKS`, by the `_owner` the widget writes in every state copy it
  makes, `ui/widget.py _blank_state`): the widget keeps a copy of the mode a detail and one for
  the banner's picture, and a mode moved to another detail "starts over" there, so the sky jumped
  back to dawn. The clock moves once a frame; a copy that wakes takes it up. A state with no owner
  (tests, the audit's quiet and loud pair) keeps its own.

After: Pigalle three quarters of a day in 30 s, acid (159 BPM) three days, a pause holds the day.
Tests: tests/test_accelerando_clock.py.

