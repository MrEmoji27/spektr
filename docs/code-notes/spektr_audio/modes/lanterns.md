# modes/lanterns.py — Lanterns

A scene for music with no words. A lake at night, and the melody written into it as lanterns.
Built 2026-11-09 after a piano roll (Score) that the user turned down: they wanted a scene.

## What it hears (`_hear`)

1. Chroma followed over 60 ms; share of the loudest class.
2. **The bed**: the share followed over 2.5 s. A lofi pad or a held chord sinks into it.
3. **Melody**: the class rising most above the bed, by 12% of the loudest, and itself 45% of it.
4. **Chord**: how full the bed's top three classes are, 0 to 1. Warms the horizon.

On the user's lofi clip the bed mattered: without it the pad was the "melody" all the time.

## What it draws

- Still, built once per size (`_scenery`): two ridges (sums of sines), stars, the moon and its
  halo, the horizon glow's shape, the land mask, the shimmer's two stored waves, the dither noise.
- Per frame: glow times the chord, stars twinkled (only their dots), lanterns stamped as small
  patches, the water as the sky mirrored about the horizon, shifted per row, only what is brighter
  than 0.3 (so the water stays dark), times a shimmer.
- Lantern: spawned when the melody note changes, 0.55 s apart at least, at most 16 up. Placed
  across the lake by pitch class. Rises 4% of the height a second, sways, lives 13 s.
- A beat on a sure bar (bar_confidence >= 0.5) swells the water for about a second.
- Braille dots dithered against fixed noise. Colour starts at 40% of the ramp: true black blackens
  the ramp's bottom third, and a dim glow drawn there vanished. Dot density carries brightness.

## Numbers

2.9 ms a frame at 400x100 (`tools/mode_speed.py time Lanterns`), was 7.6 before the still sky was
cached and the shimmer's `sin` replaced by mixing two stored waves.

## Traps

- Offline runs of the bridge render faster than real time and measure `dt` by the wall clock:
  pin `ctx.dt` to 1/60 or nothing climbs.
- In `SELF_ANIMATING` in the audit: water, stars and lanterns move on frozen input.
