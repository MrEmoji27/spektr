# `spektr_audio/modes/terrain.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

Modes built for the Android terrain view.

These are ordinary registered modes — they return the standard glyph contract
and render flat on the desktop like any half-block picture. What makes them
different is the bargain they strike with the port's GLES renderer: each one
computes its picture as a continuous height field and hands that field to
``ctx.ramp`` whole, in a single call, at full field resolution. The bridge
records exactly those pre-quantisation floats (see ``spektr_android``), so on
Android the terrain view displaces and lights the mode's own numbers rather
than a reconstruction of them. Zero precision lost between mode and mountain.

The craft rules that fall out of that:

* half-block geometry — two field rows per cell, so the height map is twice
  the screen's cell resolution and slopes stay smooth;
* continuous values everywhere, never binary dots — braille silhouettes make
  terrible mountains;
* content that means something as elevation: swells, ridges, craters — not
  pictures flattened into relief.

On a desktop terminal they read as moody shaded landscapes. On the tablet,
lit and displaced, they read as weather.

## `_aspect`

Field-pixel aspect: a cell is twice as tall as wide, and the field is
two rows per cell, so field pixels are square — scale x by width/height.

## `_soft`

Fold a field into 0..1 without ever landing flat on either end.

``np.clip`` was what these modes used, and on a flat picture it is
invisible. Under the terrain view it is not: a clipped region is a plateau
with a crease around it, and — worse — a trough clipped to exactly 0.0 is
indistinguishable from a pixel the mode never drew. Swell at any real
listening level spent most of its surface pinned at one end or the other,
and the sea came out with holes in it.

So the outer ``knee`` of the range is exponential instead of a wall. The
middle is untouched and keeps its contrast; past the knee the curve eases
over and approaches the limit without ever arriving, for any input however
far outside. It matches value and slope at the join, so no crease appears
where the two halves meet.

## `(module)`

*Line 64, end of block:*

── Swell ────────────────────────────────────────────────────────────────────

An ocean surface: three travelling swells whose character comes from the
spectrum, plus impact ripples thrown by onsets. Sum-of-sines was chosen
over noise deliberately — analytic waves are perfectly smooth under
lighting, cost almost nothing, and never alias however the camera drifts.

*Line 71, above `_SWELL_RIPPLES = 6`:*

Ripple slots. Splashes are rare by design — one per strong hit — and old
ones fade fast, so six covers any honest shower without growing forever.

## `_swell_state`

*Line 79, above `xs = np.linspace(-_aspect(w, fh // 2), _aspect(w, fh // 2), w, dtype=np.float32)[None, :]`:*

Coordinate lattices, built once per shape: x spans ±aspect so rings
stay round, y spans ±1 down the screen.

*Line 86, above `"cx": np.zeros(_SWELL_RIPPLES),`:*

cx, cy, born, strength per ripple; age < 0 is the free sentinel.

## `swell`

A sea whose swell is the spectrum and whose splashes are the beat.

Three travelling waves give the water its idle motion — long, slow, and
always there, because a frozen sea reads as a painting. The spectrum
then shapes it: bass drives the long heavy swell, mids add chop, energy
raises the whole surface. Onsets throw stones: each hit lands a ripple
somewhere on the water, an expanding ring that fades as it runs, sized
by ``onset_strength`` — a hard snare reaches the horizon, a soft one
dies mid-field.

Heights cross to the renderer untouched: one ``ramp`` call over the full
field, which is the arrangement this family exists to make.

*Line 123, above `swell_long = (0.16 + bass * 0.28) * np.sin(`:*

── the travelling swells ──
Wavelengths and speeds are fixed; amplitudes come from the music. The
phases drift at different rates so the interference pattern never
repeats visibly.
The three amplitudes are a budget, not three free choices: they sum,
and the sum is the excursion either side of the waterline. At the old
figures three crests in phase reached 1.48 — three times the room there
is — so the surface lived at its limits and the mode read as terraces.

*Line 139, above `if ctx.onsets:`:*

── impact ripples ──

*Line 162, above `ramped = ctx.ramp(field)`:*

One ramp call over the whole field — the contract this family exists
for. Top and bottom halves take their colours from the same array.

## `(module)`

*Line 169, end of block:*

── Terra ────────────────────────────────────────────────────────────────────

A ridged landscape. Value-noise fBm would be the obvious build; this uses
three octaves of sine-hash noise instead — cheaper than a permutation
table, stable across resizes, and smooth enough that the lit slopes show
no facets. The music owns the relief: bass lifts the ranges toward real
mountains, and every onset raises a hill somewhere that subsides slowly.

## `_terra_state`

*Line 189, above `"xs1": xs[0].copy(),`:*

The same two axes un-broadcast. The noise wants the full grids; the
onset hills are separable and only need each coordinate once.

## `(module)`

*Line 202, above `_HASH_U = 12.9898`:*

The two lattice hash multipliers, and the sine and cosine of each and of
their sum. The corner offsets are constants, so these are the only trig
this mode does per *process* rather than per frame.

## `_sine_noise`

Hash-free value noise: sines of lattice coordinates, smoothed.

Not real gradient noise, and does not need to be — the ridged transform
downstream only asks for smooth hills and hollows at a known scale, and
this delivers them at two trig calls per octave.

Two, not the four the corners would suggest. All four lattice corners are
``sin(base + k)`` for a *constant* offset k — 0, A, B and A+B, where A and
B are the two hash multipliers — so the angle-addition identity gives the
other three from ``sin(base)`` and ``cos(base)`` and a handful of scalars
worked out once at import. That halves the transcendental work, which is
nearly all of this mode's cost: Terra evaluated twelve full-grid sines a
frame across three octaves and came out at 20 ms on a 400x100 terminal,
against a 16.7 ms budget at 60 fps. It is the same function to float
rounding, not an approximation of it.

*Line 233, on `fu = fu * fu * (3.0 - 2.0 * fu)`:*

smoothstep the lattice crossings

*Line 237, above `n00 = sb`:*

sin(base + k) = sin(base)cos(k) + cos(base)sin(k)

## Swell, fast (2026-11-05)

The three waves are `sin(a x + b y + c)`. Each is `sin(ax) cos(by + c) + cos(ax) sin(by + c)`, so the
sum is one `(fh x 6) @ (6 x w)` matmul of short rows of sines (`u`, `v` in the state). Ripples go
one at a time into the field in float32, in place. 12.3 -> 2.2 ms at 400x100; 10 cells of 2.4
million moved one colour step, golden re-recorded.
