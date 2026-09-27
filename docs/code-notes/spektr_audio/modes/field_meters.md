# `spektr_audio/modes/field_meters.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

*Line 17, above `SPECTRO_COLS_PER_SEC = 60.0`:*

Spectro's scroll rate, in columns per second. Paced in seconds rather than
per frame so the time axis means the same thing at any frame rate — see the
mode's docstring.

## `vfd`

The other Japanese hi-fi display technology, next to the LED meters.

A vacuum-fluorescent display doesn't turn off instantly — the phosphor
keeps glowing for a beat after the drive current cuts, so a fast
transient leaves a fading trail above where the bar now sits instead of a
hard edge. Reproduced literally: each frame draws a crisp new bar into a
dot-resolution persistence buffer that decays exponentially, and dots
stay lit — at fading brightness — until the decay carries them below the
draw threshold.

*Line 49, on `rows = np.arange(dr - 1, -1, -1, dtype=np.float32) / dr`:*

row 0 (top) -> ~1

## `_vu_level`

Per-channel loudness, weighted like a real VU rather than flat.

Treble weighs more than bass, so the reading tracks perceived loudness
instead of whatever the kick drum is doing. Shared by both meter modes so
they can never disagree about how loud the signal is.

## `needle`

A hardware VU meter: pivot, arc, red zone, and a peak flag.

The other meters are bar graphs. This is the dial — the level is an angle,
not a length, and the red zone sits where it does on the glass rather than
being implied by colour. Geometry is cached per size, so a frame is three
comparisons over the (small) text grid.

## `needle.geo`

*Line 105, above `dx = (np.arange(w, dtype=np.float64) - cx) * 0.5`:*

halve x: a text cell is about twice as tall as it is wide, and
without this the arc comes out as an ellipse

## `needle`

*Line 122, on `lo, hi = math.radians(160.0), math.radians(20.0)`:*

left = empty, right = full

*Line 136, above `tol_tick = 1.0 / np.maximum(dist, 1.0)`:*

scale ticks every 20% of the sweep, just inside the arc

*Line 144, above `tol = 1.1 / np.maximum(dist, 1.0)`:*

the needle: thin at the tip because the angular tolerance shrinks with radius

## `vu`

*Line 183, on `gutter = (xs % 4) == 3`:*

LED segmentation
