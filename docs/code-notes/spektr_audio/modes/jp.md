# `spektr_audio/modes/jp.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

The JP family — one bar graph, three machines around it.

Inspired by Japanese car audio hardware: the segmented LED level meters on the
faceplates of in-dash head units and equalisers, where every bulb of every
column is printed on the panel whether it is lit or not. The family takes that
panel, not any one maker's design.

Every mode here is the *same* segmented LED meter: a column per band, a fixed
ladder of bulbs per column, the unlit bulbs drawn rather than left blank. That
ladder is :func:`bar_panel` and all three modes draw it. What differs is the
mode each one is *blended with*: ``Keys``' note roll, ``Dune``'s sandpile, and
``Radial``'s circle.

Three rules keep this a family rather than a shelf of near-duplicates, and all
three were learned by breaking them.

**The bars come first.** The mechanic is layered onto a ladder that stays
legible — the first version of this file lost the bars entirely in three of
the four and had to be rewritten.

**The partner has to be a real mechanic, not a decoration.** A scan light
sweeping the panel was cut because ``Sonar`` already owns the travelling sweep,
and what was left was a bar chart with a line moving over it. A Keys mode was
cut for the same reason from the other side: its partner was a piano keyboard,
which is not a mode, and the keys implied note names that 32 log-spaced FFT
bands cannot give. If a new JP mode cannot be named as "``Bars`` ×
*something that already exists*", it is a clone of ``Bars`` and it should not
be added.

**Hierarchy is carried by ink, not by colour.** Everything on a panel is one
of four weights, heaviest first: a lit bulb ``▆``, a peak ``▂``, a trail
``▁``, an unlit bulb ``·``. Colour cannot do this job, because a theme's ramp
is a hue gradient and not a brightness one — on ``gruvbox`` the bottom of the
ramp is the *brightest* colour on it, so the old unlit bulbs, parked at index
0, were the loudest thing on screen and drew a ruled grid over the bars. See
:func:`recede_index` for the one colour decision that is made on measurement.

Against the flat spectrum group they sit next to: ``Bars`` draws smooth
fractional blocks and ``Ladder`` a contiguous stack, both of which show only
the lit part of a column. These draw the unlit part too, which is the whole
difference between a bar chart with gaps in it and a panel of hardware.

*Line 60, above `_LED = ord("▆")          # a lit bulb`:*

The four ink weights, heaviest first. See the module docstring.

*Line 61, on `_LED = ord("▆")`:*

a lit bulb

*Line 62, on `_PEAK = ord("▂")`:*

where the peak is holding

*Line 63, on `_TRAIL = ord("▁")`:*

Bars' shed trail

*Line 64, on `_OFF = ord("·")`:*

an unlit bulb

*Line 66, above `_LIT_FLOOR = 0.22`:*

Where the foot of a lit ladder sits on the ramp. The ladder is coloured by
height, hot at the top, and this keeps its lowest bulb a step along the
gradient rather than at the very end of it.

*Line 71, above `_QUIET = 0.03`:*

Below this a level lights nothing and a peak is not drawn. Bands decay
toward zero without reaching it, and without a floor the bottom bulb of
every column stayed lit for as long as the app was open after the music
stopped — a threshold of ``0`` is crossed by any positive float.

*Line 77, above `_RECEDE_CONTRAST = 2.2`:*

The WCAG contrast an unlit bulb aims for against the theme's background.
See :func:`recede_index`.

*Line 81, above `_KW_WAVES = 2`:*

Concurrent chaser slots on the ring. Two is enough to overlap a fast pair
of kicks (see particles.pulse for the same policy).

*Line 85, above `_RING_SEGS = 12`:*

Bulbs along one spoke of the ring.

*Line 88, above `_FALL_MAX = 512`:*

How many bulbs can be falling at once, across the whole panel. A fixed
pool: loud material cannot grow it, and 512 is more than a 60-row ladder
can show at one time.

*Above `_DRIFT_FALL_S = 0.5`:*

How long a Drift bulb takes to fall the whole ladder from rest, in seconds; the gravity is
``2 · bulbs / _DRIFT_FALL_S²``, so a short ladder and a tall one look alike. It was a fixed 26
bulbs/s² until 2026-12-09: on a 25-bulb ladder a dropped bulb fell one bulb in the first third of
a second, and the next kick came back over it before it landed.

*Line 101, above `_CAP_MELT = 1.5`:*

Bulbs a second a Drift cap melts on top of its decay, so it reaches zero
rather than approaching it.

*Line 105, above `_CAP_MAX = 0.12`:*

The deepest a cap may get, as a share of the ladder: a cap, not a second bar.

*Line 108, above `_CAP_LIFE_S = 0.7`:*

How long a cap takes to melt, in seconds, as a time constant. Long enough
to be seen riding the bar down, short enough to be gone by the next bar.

*Line 112, above `_PEAK_HOLD_S = 0.45`:*

JP Bars' peak LED: how long it holds at the top before it lets go, and how
hard it then falls, in levels per second per second. A real meter's peak
lamp holds and drops; the shared peak trace slides down at a steady rate.

*Line 118, above `_RING_FLASH_S = 0.12`:*

How long JP Pulse's beat ring stays lit, in seconds.

## `recede_index`

The ramp index an unlit element should be drawn in, measured.

"Draw it at the bottom of the ramp" is the obvious answer and it is wrong
in both directions. On about half the built-ins the low anchor is the
*most* visible colour on the ramp — gruvbox's index 0 is a contrast of 7.1
against its background and index 63 is 4.3 — so the thing meant to recede
is the loudest thing on screen. On most of the rest index 0 is nearly the
background itself (plasma 1.34, sapphire 1.19), and a small glyph in it
simply is not there.

So pick by measurement: the index whose contrast against ``theme.bg`` is
closest to :data:`_RECEDE_CONTRAST`. That is the quietest available colour
on a theme whose whole ramp is loud, and a colour that is still visible on
a theme whose ramp fades into its background. Recomputed per call, because
an animated theme's ramp moves every frame; it is 64 entries.

## `bulb_rows`

Which of ``rows`` rows carry bulbs: the bottom one and every other up.

The unlit rows between them are what make a column read as a stack of
discrete elements instead of a solid bar, so they are structural rather
than decorative — a ladder drawn on every row is ``Ladder``.

## `bulb_row_index`

Screen row of each bulb, counting bulb 0 as the bottom one.

Anything that travels *along* a ladder has to move in bulbs, not in rows:
a trail advanced one screen row at a time spends half its life on the dark
rows between bulbs and flickers. So the roll buffers here are indexed by
bulb and converted to rows only when they are drawn.

## `bulb_thresholds`

The level each bulb lights above, bottom bulb first.

Bulb *k* lights when ``level > 2k / rows`` — and never below
:data:`_QUIET`, which is what lets the bottom bulb go dark. The one place
this is decided: :func:`bar_panel` and :func:`crest_bulb` both read it, and
they have to agree to the ulp (see :func:`crest_bulb`).

## `crest_bulb`

Index of the topmost lit bulb for each level, or -1 for none.

This counts the same comparison :func:`bar_panel` makes rather than
inverting it into ``ceil(level * rows / 2) - 1``, which is the closed form
and is wrong about one level in forty. The two arithmetic paths disagree
at exactly the boundaries: a level that is a couple of ulps above ``34/40``
lights the bulb, while the closed form rounds ``level * 40 / 2`` back down
to ``17.0`` and reports the bulb below it. Half a screen away that is a
trail detaching one bulb inside its own bar, which looks like a rendering
glitch and is impossible to find by reading either function on its own.

## `zone`

Where on the ramp a bulb sits, from how far up its ladder it is (0..1).

Three zones, the way a car stereo's meter is printed: a long low stretch,
a middle, and a short hot top -- not a smooth gradient, which is what
``Bars`` draws and what made the panel read as ``Bars`` with gaps. Each
zone keeps a narrow slope of its own, so the theme's ramp still shows and
a column's height is still readable inside a zone.

## `bar_panel`

The ladder itself — ``(codes, cidx)`` of shape ``(rows, ctx.w)``.

``levels`` and ``active`` are per *column*, already gathered through
:func:`band_columns`, because every caller here needs the column mapping
for something else as well and gathering it twice would be waste.

``heat`` is an optional per-column multiplier on where the lit bulbs land
on the ramp — Drift pins a collapsing column to the top of it. Values above
1 are fine, since :meth:`Ctx.ramp` clips. Leave it out and the ladder is
coloured by height alone.

*Line 318, above `k = np.maximum(rows - 1 - np.arange(rows), 0) // 2`:*

Row r of a bulb row holds bulb (rows - 1 - r) / 2; the rows between
bulbs never light, so what they are compared against does not matter.

*Line 330, above `off = _OFF if unlit else SPACE`:*

The bulbs above the level are drawn as dots rather than left blank,
which is what makes this a panel with the power on rather than a bar
chart. ``unlit=False`` blanks them, for a caller that wants the ladder
without the lattice behind it.

## `peak_bulbs`

Mark the bulb the peak is holding at, one weight under a lit bulb.

Only where the peak has come clear of its bar. A peak level with the bar
snaps to the bulb directly above the crest, and drawing that put a cap on
every column all the time — a second outline of the bars that said nothing
the bars were not already saying. So a peak shows once it is at least two
bulbs above the crest, which is when a bar has *fallen away* from it.

The marker takes the ladder's own colour at that height rather than a
highlight, so it reads as *where that bar was*, not as a second thing
competing with it.

The row is snapped **down** onto the nearest bulb, never up. The bottom
row is always a bulb row and bulb rows alternate, so ``r + 1`` is a bulb
row whenever ``r`` is not and is always still on the panel — snapping up
is what walked off the top of a full-scale column.

## `jp_bars`

The meter, blended with the note roll out of ``Keys``.

``Bars`` shows a level as a height of ink and nothing else. A graphic
equalizer's panel is fully there at all times — the bulbs above the level
are unlit, not absent — and on top of that this keeps what the bar *did*:
when a bar falls, the bulbs it is leaving keep their shape, detach, and
climb the ladder as a thin trail, the way a struck note leaves the
keyboard and travels up the roll in ``Keys``.

The trail is the lightest lit thing on the panel, and it is short: it
stops being drawn once it has decayed to a quarter of the level that shed
it. A longer trail was the first thing that made this mode unreadable —
on busy material every column above its bar was full of history, and the
bar was one stack of ink among several.

**Not VFD, and the difference is the whole point.** ``VFD`` is the other
Japanese hi-fi display and it also puts something above the bar, but its
phosphor decays *in place* — the trail marks where the bar was and stays
there while it dims. These trails *travel*.

*Line 421, above `step = np.float32(max(ctx.dt, 0.0))`:*

The peak LED: it jumps to a new high and holds there, then lets go and
falls under gravity until it meets its bar again, the way the peak lamp
on a real meter does -- rather than the steady slide the shared peak
trace makes, which reads as a second, slower bar.

*Above `pos[live] += np.float32(nb / _SHED_RISE_S) * step`:*

Paced in seconds, not frames, like every other scroll in the app: the
block must climb the same way at 30 fps and at 144. Its position is a float, drawn at its
floor, so it moves as one piece.

*Above `armed |= crest > was`:*

Emit only the bulbs a *rise* actually added. Emitting at the crest every
frame filled the whole panel with trail: the crest wanders, so a
continuous emitter smears across every bulb it visits. A held note sheds
nothing, and that is correct; it is not doing anything.

*Above `go = armed & (crest < was) & ~live`:*

A *falling* bar's top is what peels off, once, at the start of the fall:
the top of the bar keeps its shape, detaches, and climbs the ladder
while the bar drops away underneath it. Seeding on the rise instead put
the trail above a bar that was still growing into it, so the two were
never apart and the peeling never read.

*Line 466, above `rws = bulb_row_index(rows)`:*

Trails go in only on unlit bulbs, so the live bar and its peak always
win their own cells. Colour is the ladder's at that height — the fade
is carried by the cutoff, since a hue ramp has no "dimmer" to fade to.

*Above `show = ghost & (sub_c == _OFF)`:*

A shed bar stays a bar. It used to thin to the lightest glyph on the
panel the moment it detached, which read as smoke coming off the meter
rather than as the top of the bar leaving in one piece; it keeps the lit
bulb's own weight.

**One block a fall (2026-12-09).** The trail was a grid seeded with every bulb a falling bar
vacated, every frame, and climbing in whole-bulb steps. The bar drops a bulb every frame or two;
the grid moved one bulb every five. So each fall laid ``##.##.##`` stripes up the ladder, as heavy
as the bar, cut at a fixed level 0.25 (a loud bar's trail climbed half the panel). On busy music
every column was lit to the top and the bar was lost, the very thing this note warns of above.
Now the start of a fall launches the bar's top ``_SHED_BULBS`` (3) as one block. It rises at
``bulbs / _SHED_RISE_S`` a second and dies when its life (time constant ``_SHED_LIFE_S``) falls
under ``_SHED_CUT``: about half a second, a quarter of the ladder. A column re-arms only once its
bar rises again, and holds one block at a time. tests/test_jp.py
``test_bars_sheds_one_short_block_with_air_under_it``.

## `jp_drift`

The meter, blended with the rain out of ``Rain``.

``JP Bars`` sheds a bar upward when the level drops. This sheds downward:
when a column falls, the bulbs it loses break off and drop down the ladder
under gravity, and a kick knocks one off the peak marker as well, so on a
beat the panel rains from where the level just was.

**Where they land.** On the bar. A falling bulb comes to rest on top of its
column and stays there as a short cap that melts away, riding up and down
with the bar while it lasts. It used to land in a pile at the foot of the
ladder -- underneath the bar, which is where the ink already was, so the
one thing this mode does that no other does was hidden behind the reading.
On the bar it is the first thing you see: a column that has just dropped
wears what it lost.

**How it falls.** One acceleration for every bulb, scaled to the ladder (``_DRIFT_FALL_S``),
integrated through ``ctx.dt`` like everything else here, so the fall looks the same at 15 fps and
at 240. Nothing bounces. Only every other bulb a bar loses breaks off (``_DRIFT_EVERY``, rows
alternate between neighbouring bands), so a falling column sheds drops with air between them. Each
lets go after a short stagger (``_DRIFT_HANG_SPREAD_S``, golden-ratio steps: the same music sheds
the same way on the terminal and the tablet).

**The cap.** Each column keeps a depth in bulbs. A landing adds one; the
whole cap melts continuously and a little faster when it is deep, and it
is held to ``_CAP_MAX`` of the ladder (8 %, two bulbs on 25) so it reads as a cap and not as a
second bar.

**Landing is falling onto the cap from above** (2026-12-09). The cap rides the bar, so it sits
exactly where the bar's lost bulbs are born. The old test was "at or under the top", and every
bulb passed it the frame it broke off: no bulb was ever seen in the air, and every column wore a
full three-bulb cap at all times. The mode was JP Bars with a hat. Now a bulb lands only on the
frame it crosses the top going down; one born under the cap comes out from behind it as the bar
falls away. One the bar grows back over is part of the bar again and adds nothing.

*Line 517, above `"y": np.full(_FALL_MAX, -1.0, dtype=np.float32),`:*

One row of state per possible falling bulb: which column it is in,
where it is, and how fast. A fixed pool rather than a list, so the
whole step is array work and a loud passage cannot grow it without
bound. y < 0 marks a free slot, the sentinel every particle system
in this app uses.

*Line 537, above `was = st["was"].copy()`:*

── what breaks off this frame ───────────────────────────────────────────
A falling column loses the bulbs between where it was and where it is;
every other one breaks off, each starting from where it was lit.

*Line 546, above `peak = np.clip(crest_bulb(ctx.display_peaks(n), rows), -1, nb - 1)`:*

A beat knocks a bulb off the peak marker, wherever it is holding
clear of its bar, so the hit rains from where the level just was.

*Line 563, above `live = y >= 0.0`:*

── fall, and land on the bar ────────────────────────────────────────────

*Line 575, above `cap *= np.float32(np.exp(-dt / _CAP_LIFE_S))`:*

── the cap melts ────────────────────────────────────────────────────────
Exponential decay alone never reaches zero, so a small absolute melt on
top of it takes the last bulb away and lets the panel go dark in silence.

*Line 582, above `cap[crest < 0] = 0.0`:*

A column with nothing lit has no bar to wear a cap.

*Line 585, above `codes, cidx = bar_panel(ctx, rows, levels, active)`:*

── draw ─────────────────────────────────────────────────────────────────

*Line 591, above `depth = np.rint(cap).astype(np.int32)[col_band]`:*

the caps, riding on top of each bar, only on unlit bulbs, and a weight
lighter than the bar: drawn as lit bulbs they read as the bar being
taller, which is the one thing a cap is not

*Line 602, above `flying = np.flatnonzero(y >= 0.0)`:*

the bulbs still in the air

## `jp_pulse`

The same ladder, once round the circle: one spoke of bulbs per band.

``Radial`` fills a smooth wedge out from the centre and ``Pulse`` blobs a
disc. This is the bar graph in polar coordinates: each band gets a spoke
with a dark gutter either side of it, the spoke carries the family's
ladder of discrete bulbs growing outward from a hub, and the peak hangs
out past the level exactly as it does on the flat panel.

The ink weights are the flat panel's, in dots. A lit bulb is a solid arc
``_RING_SEGS`` of the spoke deep; the peak is a thin arc; an unlit bulb is
a few dots on the spoke's centreline. The first version drew unlit bulbs
with every dot set and told them apart from lit ones by colour alone — so
on a hue ramp the dial read as one solid ring and the spokes that were
actually lit were close to invisible.

An onset launches a chaser: a bright band position that runs once round
and fades, flaring each spoke it passes. *Only* an onset — the chaser
used to be launched on a timer as well, which fired it in silence.

**Where the frame goes.** The *radial* half — which bulb a dot belongs to,
and whether it is on the solid, thin or dotted part of it — depends only
on the geometry, so it is built once per size and cached. The *angular*
half is a 512-entry table gathered with an index that spin advances by
integer addition, so rotation is quantised to 0.7 degrees, below what the
dot grid can show anyway.

*Line 681, above `def radial():`:*

── the radial half, built once per size ─────────────────────────────────

## `jp_pulse.radial`

*Line 686, on `pitch = (r1 - r0) / segs`:*

dots per bulb

*Line 692, above `thin = inside & (f < np.float32(min(0.6, max(0.22, 1.05 / max(pitch, 1e-6)))))`:*

at least a dot deep, or a small terminal loses the thin arcs entirely

*Line 695, above `if pitch >= 3.0:`:*

Every other dot, on a ladder deep enough for a thin arc to be thinner
than a lit one. Under three dots a bulb it is not — thin and solid
are the same depth — so the unlit arc thins by dropping to one dot in
four instead, or at 60x20 it was half as dense as a lit bulb and the
lit spokes did not stand out.

*Line 709, above `"warm": zone(np.clip(s * np.float32(1.0 / segs), 0.0, 1.0)),`:*

hot at the outer end of the spoke, which is the ring's version
of the ladder being hot at the top

## `jp_pulse`

*Line 717, above `lv = ctx.display_bands(n).astype(np.float32)`:*

── the angular half, as a 512-entry table ───────────────────────────────
``-1`` marks the gutter between two spokes, so one gather answers both
"is this dot inside a spoke" and "how far up that spoke is lit". A peak
at or under the quiet floor is ``-1`` too, so silence draws no peak arcs
— it used to light a full hot ring at the hub.

*Line 734, above `pk_a = np.where(spoke & (pk_b[band] > top_b[band]), pk_b[band], -1).astype(np.int16)`:*

a peak in the same bulb as the level is part of the bar, not above it

*Line 743, above `if 0.0 <= ctx.t - st["flash"] < _RING_FLASH_S:`:*

A beat lights the outermost bulb of every spoke at once, all the way
round the dial, for a moment: the ring flashes on the hit while the
chaser runs round after it.

*Line 749, above `centre = (np.abs(gut - np.float32(0.5)) < np.float32(0.06))[idx]`:*

Unlit bulbs are a dotted centreline down each spoke, at every size. A
full-width dotted arc per bulb was a dot field the size of the dial, and
live in the terminal a bass hit's two or three active spokes did not
stand out of it — first at 60x20 on every theme, then at 120x40 on
flexoki-light, where the lit and unlit colours are both olive on cream.
A centreline still shows where every spoke and bulb is, and is too
little ink to compete with a spoke that is lit, whatever the ramp.

*Line 760, above `heat = np.full(bulb.shape, np.float32(-1.0), dtype=np.float32)`:*

A cell holding any lit or peak dot takes that colour; a cell holding
only unlit dots takes the recede colour. A cell with no dots paints
nothing whatever its index says (see tests/test_blank_runs.py).

## `jp_stack` (JP Stack)

Added 2026-09-29 at the user's request: the meter stands on the floor as usual
and follows the spectrum, but a bar *grows* by bulbs that fall in from the top
of the frame like Tetris pieces and land on the stack.

Per band there is a stack height (whole bulbs) and a target: the bulbs the
band's level would light (`crest_bulb + 1`, clipped to the column). A band whose
stack plus bulbs still in flight is under its target throws a new bulb from the
top, at most one per `_STACK_SPAWN_S` (0.08 s). Bulbs fall under a gravity set
from the column height, so the whole drop always takes `_STACK_FALL_S` (0.6 s)
at any terminal height, and one that reaches the stack adds a bulb to it. When
the target drops, bulbs leave the top of the stack at about a column height per
`_STACK_SHED_S` (0.9 s). Silence drains the stack to nothing.

So the reaction on the bar is delayed by the fall time (about half a
second), on purpose: that delay is what makes the falling read as the growth.
The pool is `_FALL_MAX` (shared with Drift). It is in `modes.DESKTOP_ONLY`
until the user has seen it and picked it (prototype rule); the Android engine
copy is synced but the picker hides it.

Slowed 2026-09-29 at the user's request ("slow down the pace of the falling
bricks"): fall 0.35 s to 0.6 s, spawn gap 0.04 s to 0.08 s, shed 0.6 s to 0.9 s.

## JP Bars and JP Drift on the GPU (2026-11-25)

Each split in two: `_jp_bars_advance` / `_jp_drift_advance` move the meter (levels, peak lamps,
the roll of bulbs rising off; the falling bulbs and the caps), and the glyph functions draw from
it as before (pictures unchanged). `jp_bars_gpu` / `jp_drift_gpu` lay the same bulbs into a
(bulbs, bands) grid of `LED_OFF`, `LED_LIT`, `LED_LAMP` in the glyphs' own order (bars, then
lamps or caps on unlit bulbs, then risers or fallers on what is still unlit), spread it over
the columns (`LED_NONE` in the gutters) and keep it as the frame's bytes, a byte a bulb.
`_led_frame` packs the floats: width, rows, bulbs, the unlit colour (`recede_index`), and each
bulb's lit colour (`ladder_colours` of its row), at most `LED_MAX_BULBS` (40).
`GridRenderer.JP_LED_FS` (ids 32, 33) draws every bulb as a lamp: rounded at the panel's edges,
the lit ones with a core four ramp steps brighter, unlit ones a dark lens at 60% of the dot's
colour, lamps and caps a slim bar where the glyph is ▂. `tests/test_jp_led_gpu.py` turns the
bytes back into glyphs and colours and asserts they equal the terminal's, every frame.

## JP Pulse on the GPU (2026-11-25)

`_jp_pulse_advance` (spin, flash, the chase, each band's reach `top_b` and peak `pk_b` in bulbs)
and `_jp_pulse_masks` (the dots: lit, peak, unlit, warmth) split the old function; `jp_pulse`
packs the masks as before (pictures unchanged). `jp_pulse_gpu`: 81 floats, the head (dot grid,
bands, spin, flash, the ring's radius, the unlit colour), reach and peak per band (24 each), the
17-step colour table. `GridRenderer.JP_PULSE_FS` (id 34) works out the polar place per pixel as
`polar_grid` does, but the angle is not stepped into 512: the spokes' edges are smooth, a dot off
the terminal's at most. Bulbs are ring segments lit in `zone` of their radius with a core two
steps brighter; unlit ones dark lenses; peaks thin arcs. `tests/test_jp_pulse_gpu.py` compares
the lit bulbs and peaks dot for dot with a dot of slack at the edges.

## The deck's face (2026-12-03)

**2026-12-07: the words went.** The user, of the JP modes: "why do we have the text and such?",
then "yea remove them"; then, of the scale left at the bottom, still text. `panel_display`,
`_pulse_readout`, `stamp_meter`, `channel_levels`, `panel_scale`, `panel_rows`, `_panel_frame`
and `stamp` are gone: the ladder is the whole screen, on the terminal as on the tablet. Below is
how it was built.

The flat meters drew only their ladder, so they read as bar charts with gaps in them. A car
stereo's faceplate also prints the scale and a small display. Three things were added, and only
where they fit.

**The strips.** `panel_rows(h)` gives the ladder its rows: two above for the display and a clear
row under it, two below for the scale's ruler and labels. A screen shorter than eight rows is all
ladder, as before. JP Bars, JP Drift and JP Stack lose four rows of bulbs to the strips (25 bulbs
to 23 at 50 rows). `_panel_frame` lays the ladder on the screen under the strips.

**The display.** `panel_display` prints the mode word at the left (`SPECTRUM`, `LEVEL`, `STACK`),
an elapsed clock in the middle when there is room, and two five bulb channel meters at the right,
each in the ladder's zones. Under 24 cells the meters become `L` and `R` lamps, coloured by their
channel's level. The levels are the mean of `bands_l` and `bands_r`, doubled, because a spectrum's
mean sits near a third of full scale. The clock and the word are printed in `recede_index`; the
clock is in a warm step of the ramp.

**The scale.** `panel_scale` prints 63, 125, 250, 500, 1k, 2k, 4k, 8k and 16k under the bars, five
labels under 56 cells and three under 28, and a ruled line with a tick under each label above
them. The labels are spread evenly under the active bars, as a graphic equalizer prints them, not
placed at their measured Hz positions: the 27 bars are log spaced, and the nine labels are the
faceplate's, not a scale drawing of the FFT.

**Stack's peak.** JP Stack now holds a peak lamp per band, as JP Bars does: the level jumps to a
new high, holds `_PEAK_HOLD_S`, then falls under `_PEAK_GRAVITY` until it meets the stack. It is
drawn as ▂ two bulbs above the stack, on an unlit bulb only, in the ladder's colour there.

**Pulse's hub.** The empty hub holds a small display: the loudest spoke's peak as a two digit
figure, and two two bulb channel meters under it when the dial has the room (`max_r` at least
45). It had the words `PEAK` over the figure and `L`, `R` by the meters; the user had them
removed on 2026-12-07. In silence the value reads `--` in the recede colour, so a silent dial still paints nothing
but unlit bulbs.

**What the GPU gets.** The strips are the terminal's. `_jp_bars_advance` and `_jp_drift_advance`
take the ladder's `rows`: the terminal passes the screen less its strips (`panel_rows`), the
tablet's `jp_bars_gpu` and `jp_drift_gpu` pass nothing and keep the whole height, as before, so the
shader on the tablet sees exactly what it saw (not checked on the tablet; nothing there changed).
`tests/test_jp_led_gpu.py` draws the terminal four rows taller so its ladder is the GPU's, and
compares the bulbs.

**Why.** The unlit lattice already said "hardware". What it did not say was which box this is.
Printed text does that at a glance, the way a head unit's face does, and it costs no reaction:
the strips are static except the clock and the channel meters, and the clock changes once a
second.

