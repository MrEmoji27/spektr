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


## Every hit (2026-11-07)

Needle and VU read `_meter_level`: with hits, `_vu_level` x `HITS_SCALE` (0.65) plus a kick jolt
(0.18 Needle, 0.12 VU). With react "hits" the springs reach the true peaks (30 ms attack after each
hit) and on the user's 160 BPM acid track both meters sat pinned in the red; 0.65 puts them back
where they were and leaves the kick on top. Needle: snares and hats light the arc, a change
lights it all for 0.3 s, the pivot flashes on the kick. VU: snares and hats flare the peak marker
two cells wide. Without hits both are exactly as before.

## Needle on the GPU (2026-11-25)

`_needle_advance` holds the meter's ballistics (level with the kick's jolt, peak hold and fall,
a change's flash, the hats' shine, the angles), used by `needle` for the glyphs and `needle_gpu`
for the tablet: 24 floats, the grid in cells, a cell's height over its width, the radius in cell
heights, the needle's and the peak's angles, where the red starts, the scale's ends, then the
palette indexes the glyph meter uses (arc, red, needle, flag, pivot, the six ticks, `NEEDLE_TICKS`).
`GridRenderer.NEEDLE_FS` (id 31) works in cell heights from the pivot as the glyph meter does;
lines are at least a screen pixel or so wide. `tests/test_needle_gpu.py`: a numpy copy of the
shader at four samples a cell must put the needle, the arc and the red zone where the glyphs are
(it tells parts apart by layer: at full swing the needle and the red share a colour).

