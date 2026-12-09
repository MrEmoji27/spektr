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

## Comments moved 2026-11-09 (fewer-comments sweep)

### (module)

Lanterns: a lake at night, for music with no words.

Mountains in layers against a glowing horizon, a moon, and the water below giving it all back,
trembling. The music writes itself into the scene instead of into bars:

- The melody (the note rising above whatever has been sounding a while) sends a paper lantern up
from the shore. Where it starts across the lake is the note, C on the left to B on the right; how
big and bright it is, how loud it was. Lanterns rise slowly, sway, fade as they climb.
- The chord under the melody (the bed: what has sounded for a couple of seconds) warms the glow
along the horizon. A full chord lights the sky behind the mountains; a lone line leaves it dim.
- A clear beat (lofi) sends a slow swell across the water. Classical, with no pulse, just floats.
- In silence nothing new rises; the lanterns already up drift off and the lake goes still.

Drawn in braille dots, dithered against fixed noise like Auroras, so the glow is soft and the
background stays the theme's own.

### still

The still part of the sky, built once: the moon, the far range faintly moonlit, both ridges
drawn by their lit edge, the land dark. A frame only lifts the glow and twinkles the stars.

### rows

The water's shimmer, sin(a + phase) = sin a cos phase + cos a sin phase, so a frame only
mixes two stored waves.

The water gives the sky back, upside down, broken into trembling streaks; the swell of a
beat bends it further.

### lanterns

A new melody note sends a lantern up from the shore, placed by its pitch.

A beat on a sure bar swells the water.

### heat

The sky: the horizon's glow (the chord), the stars, the moon; the land hides them.

### alive

The lanterns, in front of the mountains: a bright core and a soft glow, fading with age.

### cidx

Dot density carries the brightness; the colour starts at 40% of the ramp, so a faint glow is
still a colour (true black blackens the ramp's bottom third).


## Split for the GPU (2026-11-24)

The mode is three steps now: `_advance` (the music into the lake: glow, a lantern for a note, the
swell, the climb; returns the lanterns to draw), `_heat` (every dot's light) and the dithering.
The terminal runs all three; the picture did not move (`tools/mode_speed.py`: 0.000% codes and
colour). `lanterns_gpu` runs `_advance` only and hands the Android app `GPU_FLOATS` (97) floats:
head (design size in dots, horizon, time, glow weight, shore light, swell, dot aspect, lantern
count, the moon), 16 lanterns of four, and the colour for each sixteenth of light. The app's
shader (GridRenderer `LANTERNS_FS`) draws the lake from those at the screen's own detail.
`tests/test_lanterns_gpu.py` runs a numpy copy of the shader's maths at every design dot against
`_heat`: within 0.02 everywhere in the sky, under 1% of water dots further out (a row's whole-dot
shift can round the other way). Stars are left out: the shader places them by a hash.

## Thinner ridges on the tablet (2026-11-27)

The user, on the tablet: the landscapes' lines feel a little thick. `LANTERNS_FS` drew a ridge where
`abs(Y - ridge) < 1.0` design dots: two dots, and on the tablet a design dot is 11 px, so a 22 px
band. The half width is now `min(1.0, 2.5 * dr / uOut.y)`: a dot where the screen is as coarse as
the design (the terminal, the numpy copy in `tests/test_lanterns_gpu.py`), 2.5 screen dots on the
tablet, about 7 px. Nothing else in the scene changed: building it on a finer grid (`GPU_FINE`, as
the new scenes) would also have put nine times the stars in the sky and shrunk the water's ripples.

## The moon looked bigger (2026-12-01)

Not the mode: the scenic family's lift (modes/_shared.py hit_post) raised the faint halo round the
moon (its dots sit at 0.53 of the ramp; the mode starts every colour at 0.4), and held on a scene
the halo read as part of the disc. The lift now starts at 0.7 of the ramp (`SCENIC_LIT_FROM`).
Bright cells round the moon (docs probe moon_probe, Reverie): 75 median before the family tuning,
75 after.

**Far-range specks are single dots (2026-12-03).** At fine detail they shared the stars' 2 x 2 block
grid, so they read twice as thick as the moon's haze above them (user). Stars stay blocks: they
are meant to look like stars. The specks are a dither of a faint level, and a dither at the dot
size covers the same share of the hill, finer.

## Kept arrays (2026-12-10)

At fine detail the screen is 1.17 million dots, and `_heat` and `lanterns` made a new 4 MB
array for nearly every step: about half the frame. They keep three now in `st["_heat_buf"]`
(the light, a spare, a mask), sized to the screen, and write into them (`out=`). The water's
streaks are worked straight into the water rows. 9.6 ms to 5.3 a frame headless; every frame
identical to the old code over 900 frames at three sizes, music and silence. Only the frame
uses them: the returned codes and colours are new arrays.
