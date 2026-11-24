# `modes/lighthouse.py`: Lighthouse

A light on a headland over a night sea. The third scene for music with no words, after
Lanterns and Skyline (see [the index](../../README.md)). Asked for on 2026-11-14: "a new and
unique scenic mode".

## What the music does

- **The lens turns once a bar.** `turn` is the lens angle. With a bar to follow
  (`bar_confidence >= BAR_SURE`) it moves exactly as far as `bar_phase` moved since the last
  frame, then closes what is left of the gap in `LOCK_S`. No lag, no jump. A beam points at
  you at the top of the bar and again half way: beats one and three in 4/4.
- **No bar: it turns by itself**, once in `TURN_S` (8 s). That is why the mode is in
  `SELF_ANIMATING`.
- **A melody note puts a ship out.** `_hear` is Lanterns' detector. Low notes far from the
  rocks, high notes close in. A ship is a lamp on the horizon and a trembling line of light on
  the water. It lives 16 s, drifts away from the rocks, at most ten at once.
- **The downbeat breaks on the rocks** (`crash`): a puff of spray that opens out and is gone
  in under a second. Every beat leaves a swell that raises more crests.
- **Loud music raises the sea**: more crests, running faster. The sea's clock (`sea`) is
  integrated, so a change of level does not jump the waves.
- **The chord warms the horizon**, as in the other two scenes.

## How it is drawn

One float field of dots, dithered against fixed grain. `_scenery` builds what depends only on
the size: the headland, the tower with its three bands, gallery, lamp room and cap, the stars,
the sea's stored waves, and the small patches for the lamp and the spray.

**The beam is a real lens seen from the side** (`_beam`). Two beams, opposite. Length is
`reach * |sin(turn)|`: full when it lies across the picture, nothing when it points at you or
away. The one coming at you is wide and bright, the one going away thin and dim. Only a strip
of rows round the lamp is touched. The headland and the tower are copied back over it: they
stand in front.

**The lamp flares** as `|cos(turn)|^8`: a disc that swells each time a beam swings through you.

**The sea** is two stored waves per dot, sin and cos, so a frame is four multiplies and no
trig over the field. The first wave is the crest. The second is longer and slower: crests come
in patches, not as a grid. Rows are cut in bands, thin far off and thick near; each band has
its own phase; every other band carries crests. Laid out in shares of the screen, so it is the
same sea at double detail.

Cost: 1.0 ms at 190x50, 3.2 ms at 380x100.

## Split for the GPU (2026-11-24)

`_advance` (the chord's glow, a ship for a note, the lens with the bar, the swell and the spray,
the sea's run, the ships' drift) and `_heat` (every dot's light), then the dithering. The swell
and the spray are read for the frame before they settle, as the drawing always read them. The
terminal's picture did not move (`tools/mode_speed.py`: 0.000%). `lighthouse_gpu` hands the
Android app `GPU_FLOATS` (217): a 32-float head (sizes, time, weights, the sea's run and crest
threshold, swell, turn, spray, the beam's band, the tower's eight numbers, the spray's centre and
radius, the lamp's radius, the ship count), 10 ships (column, light, reflection rows, phase), the
sea's two lanes of 64 phases (`_scenery` keeps them as `lanes`), the colour table. GridRenderer
`LIGHTHOUSE_FS` draws it; `tests/test_lighthouse_gpu.py` holds a numpy copy of the shader to
`_heat` (under 0.5% of dots off by more than 0.02, ships and spray included).
