# `spektr_audio/modes/_shared.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `band_columns`

Map each terminal column to a band index, with gutters that fit.

Returns ``(col_band, active)`` where ``col_band`` is an int array of length
w and ``active`` is False on gutter columns. Cached, because this only
changes when the terminal is resized.

Gutters are what make neighbouring bars read as separate bars, and every
gutter column is a column of background. A hard one-column gutter between
each pair of bands therefore only works while the bands are wide enough to
pay for it: past roughly one band per four columns the bands shrink onto
single cells and the gutters grow into half the picture, which reads as
thin bright bars ruled apart by dark lines — exactly what a band-count
control set past what the screen affords produces. So the gutter count
scales with what the bands can spare, stepping down while any band would
get fewer than two columns:

* one column between every pair of bands — the classic look, and what
  every default layout still gets;
* half of those (after every second band), which groups bars into pairs;
* none at all, which reads as the gapless wall :meth:`Columns` draws;
* and when even one column per band does not fit, a nearest-band
  downsample that keeps every band on screen and never leaves a column
  unassigned.

## `band_columns.layout`

Spread n bands over w columns, gutters after every k-th band.

A gutter follows band ``b`` when ``(b + 1)`` is a multiple of
``gutters_after`` — so 1 means between every pair of bands, 2 groups
bars into pairs, and anything ≥ n means none. Returns None when some
band would draw less than two columns wide, which is the signal to
step down to a sparser gutter plan rather than thin the bands out.

*Line 65, on `x += 1`:*

leave a gutter

## `band_columns`

*Line 70, above `for step in (1, 2, n):`:*

One gutter per gap first, then every other gap, then none: the classic
layouts take the first branch and look exactly as they always did.

*Line 77, above `if w > 1:`:*

More bands than columns. Every band still appears: column i shows the
band nearest i's position across the count, so the spectrum's shape
survives whole instead of losing its treble off the right edge.

## `smooth_columns`

*Line 95, above `frac = (1.0 - np.cos(frac * np.pi)) * 0.5`:*

cosine blend reads smoother than linear across a coarse band set

## `(module)`

*Line 114, end of block:*

── shared polar geometry ────────────────────────────────────────────────────

These two lived in ``particles.py`` and were imported out of it by
``scenes.py`` and ``lofi.py``, which made a leaf module the de facto home of
a shared primitive: adding a polar mode to a third file meant importing from
a sibling that has nothing to do with it. They belong here beside
``band_columns`` and ``spread``, which are the same kind of thing.

Not every polar mode uses these, and that is deliberate rather than an
oversight to clean up later. ``Needle`` pivots at the bottom edge of a
*cell* grid rather than the centre of a dot grid; ``Locket`` normalises each
axis independently so the heart stretches to fill whatever aspect it is
given; ``Kaleidoscope`` evaluates on a half-width ``|x|`` fold so that a dot
and its mirror compute bit-identical values. Those are different geometries
with different reasons, and forcing them through one signature would cost
more in parameters than it saves in lines.

What *was* worth removing is two derivations of the same grid inside one
function, which is how ``Kaleidoscope`` ended up with ``max(1.0, cy - 1.0)``
in one place and ``max(cy - 1.0, 1.0)`` in another — the same number by luck
rather than by construction.

## `bg_contrast`

WCAG contrast of every ramp entry against the theme's own background.

A theme's ramp is a hue gradient, not a brightness one: on gruvbox the low
end is the most visible colour on it and on plasma the low end is nearly
the background. A mode that wants something to *recede* or to *stand out*
has to ask this rather than assume a low index is dim. Computed per call,
because an animated theme's ramp moves every frame; it is 64 entries.

## `contrast_ramp`

Ramp indices for 0..1 *brightness*, measured against the background.

0 lands on the entry whose contrast is closest to ``faint`` — visible, but
the quietest thing the theme can show — and 1 on the highest-contrast
entry; values between walk the ramp from one to the other. Walking the
ramp keeps neighbouring values neighbouring colours, and across the 55
built-ins contrast never steps backwards along that walk.

## `polar_grid`

``(dist, turn, max_r)`` over the dot grid, cached per size.

``dist`` is in dots from the centre, aspect-corrected so a circle comes
out round rather than as an ellipse — a braille cell is about twice as
tall as it is wide. ``turn`` is the angle as a fraction of a full turn
(0..1), which is the form :func:`angular_bands` wants and which keeps a
divide out of the per-frame path. ``max_r`` is the inscribed radius.

Rebuilt only when the terminal resizes.

## `polar_grid.build`

*Line 185, on `x_scale = cy / max(cx, 1.0)`:*

braille cells are ~2x taller than wide

## `angular_lut`

The pieces behind :func:`angular_bands`: ``(lut, idx)``.

``lut`` is 512 blended band levels around the circle; ``idx`` says which
entry each dot reads. :func:`angular_bands` is ``lut[idx]`` and that is
what most modes want.

This exists for the ones that then do arithmetic on the result. A mode
computing, say, ``max_r * (0.1 + 0.9 * nrg * nrg)`` is doing three passes
over every dot on the grid to produce a value that can only take 512
distinct forms — the same arithmetic on ``lut`` is 512 elements wide and
the gather is unchanged. At 400x100 that is 320,000 elements against 512,
per operation, for exactly the same numbers: ``f(lut)[idx]`` and
``f(lut[idx])`` are the same float operations on the same inputs.

Transform the table, then gather. Not the other way round.

*Line 224, above `offset = np.float32(float(spin) % 1.0)`:*

keep the spin bounded so float32 precision doesn't drift over a long session

## `angular_bands`

Map every dot's angle onto the band set, blended between neighbours.

``turn`` is the angle as a fraction of a full turn. Doing the lookup as a
single table index into a pre-blended ramp costs one gather instead of the
two gathers, a cosine and three multiplies the per-dot blend needed — worth
it when this runs over 100k dots a frame.


## `hit_post` and `POST_GROUPS` (2026-11-07)

For families whose own code stays as it was (fields: Chladni's 0.6 motion is pinned by the
user's 2026-11-04 call), the reaction is laid over the finished picture. Called by the widget
(main and banner mini) and the Android bridge right after the mode; never for plugins. The kick's
pop (light over 0.6 x its own last half second) lifts the colours by 0.25 (`hit_lift`), snares and
hats turn up to 5% of the already-bright lit cells to the top colour, a change lifts by 0.4 for
0.3 s. Works on copies: some modes hand back arrays they keep. `hit_cols`: a left-to-right
spectrum's per-column hit light. `hit_lift`: the colour lift every family uses.


`POST_MIX` (2026-11-07, later): every family but spectrum, stereo, scope, particles (reworked in
their own code) and lyric (words must stay readable) reacts through `hit_post`, each with its own
(kick pump, hat glitter, glitter brightness floor): cosmos twinkles any star (0.30, floor 0), wild
pumps hardest (0.30), JP takes the kick only (no glitter: nothing between the beats).

## scene_height (2026-11-24)

`scene_height(dr, dc, aspect)`: the height a landscape scene sizes its things by. On a screen 3:2
or wider (`SCENE_WIDE`), the real height, so wide terminals and the tablet did not move a dot. On a
taller one (a phone upright, a narrow pane), the height 3:2 would give for this width. Where things
stand (horizon, ground, shore) still goes by the real height, so a tall screen gets more sky, not a
tower stretched out of the side. Used by Lanterns (hills, moon, glow), Breakers (moon, rollers),
Lighthouse (headland, tower, glow, spray), Skyline (buildings, roofs, moon, masts, glow). Their GPU
shaders work the same number out from the dot aspect they are sent.

## Shorter slam (2026-11-28)

`SLAM_DECAY` 0.12 of a beat, at most `SLAM_DECAY_MAX_S` 45 ms (was 0.22 / 70 ms). Sizing each beat
by the kick heard at it was tried and reverted the same day: see code-notes modes/wild.md.

## Retro is not wild (2026-11-29)

The user: why is Retro bouncing. `wild_slam` goes by `families.place`, and the family tree
had filed Retro under wild rides, so the sunset grid was zoomed 10% on every beat (and took the
wild rainbow loop). It is in night scenes now. A family move changes how a mode is drawn:
check `wild_slam` and `_rainbow_style` before moving one.

## Families removed (2026-11-29)

``modes/families.py`` (nine families over the groups, 2026-11-26) is gone: the user's call, the
merge moved modes and changed how some drew. ``wild_slam`` goes by ``group == "wild"`` plus
``SLAM_MODES`` (Crosscurrent, asked for as the flagship); the games style by ``SLAM_GAMES``. The
"rides" style went with the rides' slam. Where an earlier note here says family, read group.

## Mode tuning by family (2026-12-01)

The user's brief: "the wild modes need to react wildly at high bpm and scenic modes are for low
layed back instrumentals that do not punch thru so i want these modes to react to such music and
hold that visual reactivity elegantly and fade gracefully". Scenic = the lofi group. Judged in
old/new trial windows on the user's own playlist; the user: "the lofi and wild family are ok".

**Scenic (group lofi).** Measured first (docs probe family_probe, 30 s of Pigalle, Reverie,
i was born to be alone, Adagio for Strings): the hit detector fires 11-17 times a second even on
soft music, the kick pump flickered with each hit and was gone in 0.08 s, the light moved in a
sliver (0.04-0.09 of the ramp) and Lanterns, Skyline, Higanbana stood still 92-99 % of frames.
Now `scenic_swell` (stepped once a frame, shared by every scenic mode so a switch keeps the song's
level): the loudness against the song's own peak (`SCENIC_REF_RISE_S` 1.5 s up, 20 s down,
`SCENIC_FLOOR` so silence is not levelled up), rising in 0.25 s, held 0.4 s, falling over 1.6 s.
`family_in` hands it to the mode as `ctx.energy` (Lanterns' own scale: 0.35 at full, plus a third
of the glow). `hit_post` gives scenic modes a lift for a swell over the song's 8 s average
(`SCENIC_LIFT`, a steady song gets none) and a beat glow: a kick eases in over 0.08 s and is spent
within a third of a beat (`SCENIC_GLOW_FADE_BEATS`; 0.5 s held a 104 BPM song's floor up), no
glitter. A cell is lifted by how bright the mode drew it: nothing at 0.7 of the ramp or below, all from
0.9 (`SCENIC_LIT_FROM`, `SCENIC_LIT_FULL`): lifting the faint halo round Lanterns' moon (its dots
at 0.53; a first cut at 0.35 still caught it) made the moon look bigger. Result: light range 1.5-3.5x on soft pieces,
swells hold and fade over seconds.

**Wild.** The slam grows with the tempo (`slam_scale`): 0.6x at 100 BPM or less, 1.4x at 160 or
more. Small slams on the kicks between the beats were tried and dropped: on acid's rolling
bassline the low band fires every 16th and Twin Storms became a wall (darkest frames 0.41 to
0.53, range halved).

Both reach the tablet: `family_in` is called in spektr_android.py on the grid and the GPU path.
Tests: tests/test_family_tuning.py.

## The scenic lift is a table (2026-12-10)

`hit_post` on a scene lifts each lit cell by `lift * weight`, and the weight goes by the cell's
colour alone. So the whole step is a table of RAMP_STEPS entries and one gather, as `hit_lift`
already did for one lift over the picture. Float maths over every cell cost 4.5 ms a frame at
fine detail live (Lanterns at 190x50), the table about 1.5. Colours out of the ramp keep the old
answers: below zero untouched, above the top set to the top where lit.
`test_the_scenic_lift_by_table_matches_lifting_each_cell` holds it to the per-cell sum.
