# `spektr_audio/modes/breakers.py`

A beach at night (2026-11-15). The user asked for a scene, animated, built on waves. It listens
the way Lanterns and Lighthouse do, through the same `_hear` (lanterns.py).

## What the music does

- **Bar.** A roller is born at the horizon on a downbeat. It takes `TRAVEL_BARS` (4) bars to
  reach the sand, so it breaks on a downbeat. Then `WASH` (a quarter of the travel, one bar): the
  foam runs up the sand and slides back. Four rollers on the water at a time.
- **Beat.** Every beat lifts the crests (`swell`), the downbeat most.
- **Melody note.** A glint on the water: a small four-point sparkle, low notes left, high notes
  right, bigger near us. `GLINT_S` 3.2 s, at most `MAX_GLINTS`.
- **Chord.** Lights the moon's halo and its path on the water.
- **Loudness.** Taller rollers; a roller keeps the height it was born with (`amp`).
- **No bar** (silence, free time): a roller every `BORN_GAP_S`, `TRAVEL_S` to the sand.

## How it is drawn

One brightness field (`heat`), dithered by a fixed grain at the end, as in Lanterns. Dot density
is the shade.

A roller has a depth `d`: 0 at the horizon, 1 at the sand. Its row on screen is
`horizon + (shore - horizon) * d ** PERSPECTIVE`, so rollers bunch up far off. Its height grows
with `d` squared. `_roller` writes its crest (bright edge), then its face (darkening down to the
trough), over whatever is there: that is what hides the sea behind a near wave. Rollers are drawn
far to near. Past `d` 0.76 foam breaks out along the crest, from a second fixed grain.

`_wash` is the roller after `d` 1: a foam front that goes up the sand as a half sine and comes
back, with a thinning sheet behind it.

`_scenery` holds what depends only on size, built once: moon, halo, stars, the moon's path, the
sand. All laid out in shares of the screen, so it is the same beach at double detail.

Rollers and glints live in shares of the screen too, so a new size mid-song keeps them.

Cost 3.3 ms at 400x100. Tests: `tests/test_breakers.py`.

## Split for the GPU (2026-11-24)

Same split as Lanterns: `_advance` (the bar's rollers and swell, a glint for a note, the glints'
age, blink and place), `_heat` (every dot's light) and the dithering. The terminal's picture did
not move (`tools/mode_speed.py`: 0.000%). `breakers_gpu` hands the Android app `GPU_FLOATS` (135):
head (design size, horizon and shore rows, time, lift, halo and path weights, dot aspect, the
moon, the unit, roller and glint counts), 8 rollers far to near (distance, phase, height), 14
glints (column, row, half width, half height, light), the colour table. GridRenderer
`BREAKERS_FS` draws the beach from them; foam, sand grains and stars come from a hash there.
`tests/test_breakers_gpu.py` hands a numpy copy of the shader the Python picture's own foam and
sand: under 0.5% of dots differ by more than 0.02 over 15 s of rollers, washes and glints.
