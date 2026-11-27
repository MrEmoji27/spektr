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
