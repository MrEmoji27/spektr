# `spektr_audio/modes/spectrum.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `mirror`

*Line 101, on `top = blocks_from_levels(levels, half)`:*

(half, w), row 0 = top

*Line 102, on `bottom = blocks_from_levels(levels, h - half)`:*

grows upward…

*Line 103, on `bottom = bottom[::-1]`:*

…so flip it to grow down

*Line 107, above `dist = np.abs(np.arange(h) - (h - 1) / 2.0) / max(1.0, (h - 1) / 2.0)`:*

hottest at the centre, cooling outward

## `readout`

Every level as text, not as a shape.

Every other mode in this file is a block height in disguise — fractional
blocks, chunky bricks, LED segments, a mirrored pair. This is the only
one with no bar at all: the numbers scroll past like a ticker tape, and
the only shape on screen at any instant is whatever the digits say.

*Line 129, above `fields = [f"{i:02d}:{min(99, int(round(float(l) * 99))):02d} " for i, l in enumerate(lv)]`:*

one "lap" of the tape: each band as a fixed-width "NN:LL " field, so the
character-to-band mapping is exact regardless of what the numbers say

*Line 140, above `reps = w // unit_len + 4`:*

repeated enough times to cover one row plus the largest scroll offset

*Line 147, on `speed = unit_len * (0.55 + ctx.energy * 1.1)`:*

characters/second

*Line 156, above `idx = (base + rows * 7 + cols) % tape_len`:*

each row starts at a different phase into the same tape, so it reads as
a wall of independent readouts rather than one line repeated downward

## `stereo`

cliamp's stereo meters, done as a mirrored pair.

Each row is one band: the left channel grows leftward from the centre
column, the right channel grows rightward. LED gutters every third column
keep it reading as segments rather than a solid slab.

*Line 180, on `left = resample_bands(ctx.bands_l, n)[::-1]`:*

low frequencies at the bottom

*Line 188, above `top_pad = max(0, (h - n) // 2)`:*

one band per row, centred vertically if the widget is taller than n

*Line 194, above `heat = ctx.ramp(np.abs(xs - mid) / max(1.0, max(span_l, span_r)))`:*

colour by distance from centre: quiet is cool, loud is hot. Identical for
every row, so it's computed once rather than per band.

*Line 199, above `lit_l = (np.rint(left[:rows] * span_l).astype(np.int32))[:, None]`:*

solve the whole block at once: how far from the centre each row reaches

## Every hit (2026-11-07)

`_react` runs last in Bars, Bricks, Columns, Ladder and Mirror; Readout has its own. With a hit
reading: each column's colour lifts by its hit band's light x `HEAT` (0.30), softened across
w/16 columns so the gapless modes show no seams; a kick adds `PUMP` (0.10) everywhere; a change
adds a quarter-second lift. The lift scales with how hot a cell already is, plus a quarter of its
room to the top: the tops flare and the floor keeps the theme's colour (a flat lift turned
whole bars one colour, checked on the user's acid track). Peak caps in the high and air bands turn
thick (`━`) while their hit is lit. Readout: a kick shoves the tape on, each band's digits go hot
on its hit. Nothing changes without hits, so the goldens stand.
