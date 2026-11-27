# `spektr_audio/modes/scenes.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `retro`

The other mode that was still a nested Python loop — 18 ms per frame at
200x50, and the reason fullscreen Retro was dropping to 33 fps.

Every layer here is a broadcast mask over the whole dot grid instead. The
picture is identical; it just costs about a twentieth as much.

*Line 58, on `grid = np.zeros((dr, dc), dtype=np.int8)`:*

0 empty, 1 grid, 2 wave, 3 sun

*Line 60, above `sun_r = horizon * 0.85`:*

── sun: a half disc above the horizon, cut by scanline slits ──

*Line 62, on `rd = (horizon - rows).astype(np.float64)`:*

distance up from horizon

*Line 66, above `band_zone = sun_r * 0.62`:*

Slits, not a 50/50 chop. This used to band on ``(rd // slice_w) % 2``,
a duty cycle whose gap is as tall as the lit stripe — and with
``slice_w`` landing around 4 dots, that gap is exactly one full braille
row, so it rendered as a blank *text line* straight through the sun,
splitting it into disconnected slabs rather than scoring it with
scanlines. Keeping the slit to a small fraction of the period is what
stops a gap from ever swallowing a whole cell row; widening it toward
the horizon is the motif this is quoting, where the stripes open up as
the disc sinks.

*Line 78, above `slit = np.clip(period * (0.22 + sink * 0.28), 0.8, 3.0)`:*

A *fraction* of the period, and never wider than 3 dots. Both bounds
matter and each caught a real blank row: sized absolutely, the slit
swallowed 87% of the period once ``period`` hit its 3.0 floor on a
short terminal, and left uncapped it grows with ``sun_r`` until it
spans a whole cell again on a tall one. At most 3 dot rows means any
four consecutive — that is, any braille row — keeps at least one lit,
so no size can produce an empty line through the disc.

*Line 92, above `grid[horizon, :] = 1`:*

── horizon line ──

*Line 95, above `below = np.arange(horizon + 1, dr)`:*

── perspective verticals ──

*Line 105, above `sc = ctx.scratch("retro_scroll", lambda: {"v": 0.0})`:*

── scrolling horizontals, spaced by z² so they bunch toward the horizon ──
Speed is integrated into a phase rather than taken as ``t * speed``.
That form is fine only while the speed is constant, which is what this
used to be — a fixed rate that ignored the audio entirely, so the one
thing carrying a sense of travel never responded to the music. Making
the multiplier audio-driven *and* leaving it against ``ctx.t`` would
have been worse than either: the phase is time times speed, so a change
in speed retroactively rewrites the whole history and the grid teleports
rather than accelerating — measured at a 130-turn jump for an ordinary
loudness change a couple of minutes into a session, against the 0.02
turns a frame of honest motion is worth. Accumulating sidesteps that
completely: past phase is banked and only the increment changes.

*Line 125, above `levels = spread(ctx.display_bands(), dc)`:*

── the spectrum, as a wave sitting on the horizon ──

*Line 139, above `heat = np.zeros((dr, dc), dtype=np.float64)`:*

colour: grid cool, sun graded, wave hot

*Line 142, above `sun_heat = 0.34 + 0.38 * np.clip(1.0 - rd / max(sun_r, 1e-6), 0.0, 1.0)`:*

The sun was a single flat value, which is the one thing a sunset can't
be — the disc is the only large area on screen, so a constant index
across all of it reads as a cut-out shape rather than as light. Graded
along the radius instead, deepening toward the horizon. It stays under
the wave's 1.0 at every point so the spectrum still reads on top of it
rather than dissolving into the disc.

## `auroras`

A ribbon of light across the sky, its lower rim riding the spectrum.

The obvious implementation — one full-grid mask per curtain — costs a pass
over 300k dots per curtain at fullscreen. This builds the whole aurora as
three 1-D profiles across the width (how bright, where the lower rim sits,
how tall the ribbon is above it), then *shears* them per row with a single
gather. The billow is real horizontal displacement rather than a per-row
recomputation, so the cost is the same for six curtains or fourteen.

The geometry is a ribbon, not a set of hanging panels. Panels that each ran
from the top of the screen down to their own depth gave a wedge silhouette
and left most of the width empty — measured 0.082 reactivity over 7% of the
screen, the least responsive mode in the app by a wide margin. A ribbon is
continuous across the full width, so every band contributes and the shape
the spectrum draws is the undulating *lower edge*, which is exactly the
feature that reads as an aurora.

Brightness is concentrated at that lower rim rather than at the top: a real
aurora is a faint diffuse column with a hot lower edge, where the electrons
finally reach dense air.

``Plasma`` is a smooth field with no structure; this has a hard lower
boundary, vertical striations and a dithered upper fade.

*Line 185, above `n = int(np.clip(dc // 26, 6, 14))`:*

One curtain per band, not per 110 columns. The old count was
``clip(dc // 110, 2, 5)``, which is *two* curtains on an 80-column
terminal — and two curtains means ``display_bands(2)``, so the entire
mode was driven by the average of the bottom half of the spectrum and
the average of the top half.

*Line 198, above `wsum = np.full(dc, 1e-3, dtype=np.float32)`:*

Weighted blend rather than a per-curtain maximum. Taking the max leaves
the gutters between curtains at zero, and a zero-width curtain has no
rim position at all — there is nothing to divide by. Overlapping weights
that sum to a continuous profile give one sheet whose lower edge dips and
rises band by band.

*Line 204, on `bsum = np.zeros(dc, dtype=np.float32)`:*

rim position, weighted

*Line 205, on `hsum = np.zeros(dc, dtype=np.float32)`:*

ribbon height, weighted

*Line 206, on `gsum = np.zeros(dc, dtype=np.float32)`:*

brightness, weighted

*Line 214, above `gsum += w * (0.18 + 0.82 * level) * np.float32(1.0 + 0.15 * ctx.pulse)`:*

The whole ribbon brightens on the beat and settles through the bar.
``ctx.pulse`` rather than an onset because an aurora should breathe,
not flash, and because a swell keyed to discrete hits does nothing at
all between them — which on the slow material this mode suits best is
most of the time.

*Line 220, on `bsum += w * (0.34 + 0.52 * level)`:*

louder pushes the rim lower

*Line 221, on `hsum += w * (0.26 + 0.40 * level)`:*

and makes the ribbon deeper

*Line 227, above `bright *= 0.66 + 0.34 * np.sin(cols * (0.8 * (160.0 / dc)) + ctx.t * 0.5).astype(np.float3`:*

fine vertical ribbing — the striations are what make an aurora read as an
aurora rather than as a smear, and in 1-D they cost nothing. The period
is ~20 cycles across any width rather than a fixed 7.85 dot-columns:
at 400 wide a fixed period-8 sine is 100 cycles of shimmer across the
screen — sub-resolution noise that also drove the strip builder to emit
a segment for every other cell (see the ``_RLE_TOL`` note in render.py).
The 160 keeps the original 0.8 rad/dot-column at an 80-column terminal,
so the reference look is untouched.

*Line 237, above `bright3 = np.tile(bright, 3)`:*

Tiled three times so the shear can wrap by simple offset. A modulo over
the whole dot grid is one of the most expensive things you can do per
frame; adding dc to the index and reading from the middle copy is free.

*Line 241, above `boh3 = np.tile(bottom * inv_h, 3)`:*

Pre-divided in 1-D so the per-dot ``u`` below is one multiply-subtract
against two gathers, with no division over the whole grid.

*Line 246, above `y = np.arange(dr, dtype=np.float32) / max(1, dr - 1)`:*

per-row horizontal shear — this is the billow

*Line 253, above `off = np.clip((shift + dc).astype(np.int32), 0, 2 * dc)`:*

The shear is a whole-column displacement, and every column index is an
integer already, so the offset can be truncated once per *row* instead of
truncating a full dot grid of floats: ``int(col + s) == col + int(s)``
exactly, for integral col and non-negative s. Halves the cost of building
the index and drops a 1.3 MB float temporary at 400x100.

And once the offset is per-row, the index array is not needed at all. Row
``r`` of the sheared picture is ``bright3[off[r] : off[r] + dc]`` — a
contiguous *slice*, not a scatter of arbitrary positions — so a sliding
window over the tiled profile turns each of the three shears from an
element-wise gather driven by a 1.3 MB index into one row-sized memcpy
apiece. The window itself is a view and costs nothing to build.

The clip is not decoration: ``sway`` is capped at ``0.9 * dc`` while the
two sine terms can reach 1.4x it, so a large enough sway would index past
the end of a three-tile profile. Nothing reaches that today — ``treble``
is at most 1, which puts sway at 0.13 dc — but the cap says otherwise and
a latent out-of-bounds is not worth leaving in for a comparison per row.

*Line 276, above `u = boh_sheared - y[:, None] * inv_h_sheared`:*

Height *within* the ribbon: 0 at the lower rim, 1 at its top edge.
Negative below the rim, above 1 over the top, so one pair of comparisons
masks the whole shape.

*Line 283, above `rim *= np.float32(0.90)`:*

The weight is built in place in ``rim`` — the only array here nothing
else still needs — rather than as four dot-grid temporaries chained by
operators. Same arithmetic in the same order, 1.5 ms against 2.4 at
400x100.

*Line 294, above `grain = ctx.scratch(`:*

Ragged edges, dithered against a *fixed* grain rather than a fresh random
field every frame. Per-frame noise over the whole dot grid was both the
most expensive operation in the mode and a boil: the ribbon already sways,
so a stationary grain for it to move through gives the texture without the
whole sheet fizzing in place. Thresholding on ``heat`` rather than on
vertical extent is what breaks the faint upper body into scattered dots
while the rim stays solid.

*Line 308, above `shade = np.clip(heat, 0.0, 1.0)`:*

Quantised before ramping, the same trick and for the same reason as
Chladni: this is a smooth full-width field, so without it almost every
adjacent pair of cells lands in a different ramp bucket and the strip
builder emits a Segment for each — measured at ~107 runs per row at
400x100, which cost more than building the picture did. Sixteen buckets
over a field whose visible range is a fraction of the ramp is finer than
the eye resolves here, and it does not depend on the theme being gentle
enough for the strip builder's own tolerance to help.

## `keys`

A piano roll, not another bar chart.

Every band gets a key at the bottom instead of a bar height: pressing one
lights it and starts a note sustained for as long as the band stays
loud, and the note scrolls up and away exactly once, the way a struck
note leaves the playhead in a DAW roll. ``Ladder``/``Bars`` redraw a
height every frame from the current level; this only draws something new
when a band actually crosses into "struck," and what it drew keeps
existing after the level drops.

*Line 340, on `roll_h = h - 2`:*

bottom two rows are the keyboard itself

*Line 354, above `acc = ctx.scratch("keys_acc", lambda: {"v": 0.0})`:*

scroll everything already on the roll up by however many rows this
frame's dt is worth, at a fixed pace, so playback speed doesn't drift
with frame rate

*Line 365, on `roll *= 0.995`:*

notes dim slightly as they age, on top of moving away

## `_tunnel_geometry`

Everything about a wireframe corridor of this size that does not move.

Shared by every mode in the tunnel family, so they draw the same strokes,
the same spokes and the same centre. See :func:`_tunnel` for why each piece
is the way it is.

*Line 398, on `s = np.float32(cy / max(cx, 1.0))`:*

_polar's x stretch

*Line 404, above `grad = np.sqrt((s * s) * (xx * s) ** 2 + yy * yy) / safe`:*

Rings sit where depth * 0.55 crosses a whole number, i.e. at
dist = 0.55 max_r / m. The distance to the nearest one, in dots, is
the depth error divided by how fast depth changes per dot here.

*Line 409, above `cut = np.float32(math.sqrt(3.5 * 0.55 * max_r))`:*

Too close to the next ring to resolve: spacing under about three and
a half dots in the tightest direction. Tested per frame, below, on
each ring's *centre line*, so a ring is drawn all the way round or
not at all; a per-dot test clipped a loud ring that straddled the
radius and left its outer edge behind as a scatter of single dots.

*Line 417, above `spoke = np.rint(turn * np.float32(16.0)).astype(np.int32) % 16`:*

Spokes: sixteen straight lines through the centre. The nearest one's
direction, taken from the stretched angle and mapped back to dots,
gives an exact perpendicular distance in dots.

*Line 425, above `step = np.float32(2.0 * math.pi / 16.0)`:*

Outside ``hole`` the spokes are the tapering strokes; inside it they
carry on to the vanishing point as one-dot hairlines. Sixteen lines
cannot all get there — neighbours are ``dist * 2pi/16`` apart and fuse
into a blob under about two and a half dots — so they stop in a
hierarchy, each where it would touch its neighbour: the eight
in-between spokes at that radius, the four diagonals where eight
lines would fuse, and the four axes where four would, which is a
dot or two from the centre. Every line stays one continuous stroke,
and all of them dim toward the centre rather than brighten into a
starburst.

*Line 438, above `dots = np.sqrt(xx * xx + yy * yy)`:*

Stop radii in real dots, not in the stretched distance: stretched,
the horizontal axis stopped more than twice as far out as the
vertical one, and the centre read as a wide horizontal void.

*Line 447, above `edge = dots * hole / np.maximum(dist, np.float32(1e-3))   # ``hole`` along this ray, in do`:*

Each spoke fades from its outer weight at ``hole`` to almost the
background by the radius where it stops, so no line ends in a visible
cut. Stopped at full visibility, the staggered ends drew a ring of
stubs round an empty centre — a second cut-off pattern rather than
lines meeting. Faded out, every spoke dissolves on its way in and the
eye carries it the rest of the way to the vanishing point.

*Line 453, on `edge = dots * hole / np.maximum(dist, np.float32(1e-3))`:*

``hole`` along this ray, in dots

*Line 462, above `"ring_base": (per_dot * (np.float32(0.55) + np.float32(0.30) * near)).astype(np.float32),`:*

half-width in dots: a one-to-two-dot stroke, a touch heavier
toward the viewer, and heavier again when its band is loud

*Line 471, above `"per_dot": per_dot.astype(np.float32),`:*

how fast depth changes per dot, for modes that draw other ring shapes

## `_tunnel`

Ribs travel down the pipe at an audio-reactive speed.

Shared by both Tunnel and Tunnel In, which are the same corridor differing
only in which way the ribs travel: ``inward`` flips the sign the
accumulated phase is applied with, and nothing else. They were separate
implementations until Tunnel In had been patched twice and still did not
read as well as the mode it was imitating; folding it onto this body was
the fix, so keep them sharing it. A change made here that should not apply
to both is a sign the two have diverged in intent, not an invitation to
branch on ``inward``.

Each direction keeps its own phase accumulator (see the scratch key), so
switching modes does not jump the ribs.

**Why the phase is accumulated rather than ``ctx.t * speed``.** This is the
important part of this function and it is not obvious from the arithmetic.

Since phase is time times speed, changing the speed retroactively rewrites
the whole history the multiplication represents, not just the rate going
forward — an ordinary loudness change teleports the ribs by however many
turns of ``depth * 0.55`` separate the old and new phase at the *current*
``t``, and that gap grows without bound the longer the session has been
running. Traced and measured when the same bug was found in Retro's sun
scroll: at t=120s an energy change could jump the ring phase by ~130 turns
in a single frame, and under a gentle energy wobble 53% of frames moved
more than a quarter of a rib-spacing. A ``ctx.dt``-accumulated phase held
in scratch is the fix, and it is the same one Retro's scroll and ECG's and
Spectro's column steps already use — the same bug wearing scenes.py's
clothes instead of fields.py's or scope.py's.

``turn * spin`` below is NOT this bug: that spin rate is a constant
(0.024), so ``ctx.t * constant`` is an ordinary, correct phase. Only
multiplying time by a *varying* rate is unsafe.

*Line 517, above `geo = ctx.scratch("tunnel_geo", lambda: _tunnel_geometry(dr, dc, dist, turn, max_r))`:*

Wireframe, in dot units. Every line in the corridor is a *stroke* — a set
of dots within a half-width of an ideal curve, measured in real braille
dots, not in the stretched coordinates ``_polar`` hands back. The picture
used to be built from bands of those coordinates instead, and on screen
that showed as uneven weight and broken contours, measured at 188x50:

* spokes whose width was quantised from a one-dot hairline to a three-
  and four-dot band at a single radius (46-56 abrupt steps over four
  spokes) and, because the stretch compresses x by the window's aspect,
  drew horizontal strokes several times heavier than vertical ones;
* rings that were a fixed *fraction* of one depth period — near the rim a
  period is tens of dots, so a loud ring was a filled annulus (79% of lit
  dots in solid 5x5 blocks) with a per-frame dither punching holes in it;
* near the centre the same fraction was under a dot, and ring and dither
  together left 60-odd specks under six dots each;
* the dither re-rolled every frame, reversing 2-8% of lit dots each frame.

So: the distance from a dot to its nearest ring and spoke is taken in
dots, using the gradient of the stretched distance so an elliptical
contour is the same weight all the way round; each stroke has a
half-width in dots with a gentle taper toward the viewer; a ring too
close to its neighbours to resolve is not drawn at all, fading in colour
before it goes; and there is no dither — depth is carried by colour.

The corridor itself does not move, so everything that depends only on
where a dot is lives in one cached entry per size. What moves per frame is
the rib phase sliding along the depth axis and the per-band level.

*Line 554, above `shift = np.float32(direction * (phase["v"] % 1.0))`:*

distance, in depth units, to the nearest ring

*Line 562, above `np.minimum(reach, np.float32(0.14), out=reach)`:*

never more than a seventh of the way to the next ring either side, so a
loud ring near the vanishing point of a small terminal stays a line and
does not swell into the gap

*Line 567, above `centre += shift`:*

the ring this dot belongs to sits at depth ``centre + shift``; draw it
only if that ring is wide enough to resolve

*Line 575, above `shade = nrg * np.float32(0.55)`:*

Brightness: rings by depth and by their band's level, spokes by depth.
Where a ring crosses a spoke the brighter one wins rather than the two
adding, so an intersection is not a heavier blob than either line.

*Line 583, above `lo = _faint_walk_point(ctx.palette, _TUNNEL_FADE_FLOOR, 3.0)`:*

Everything except the fading spoke ends keeps a visibility floor of
contrast 3.0: these are lines, and a far line at the quietest colour a
theme can show read as missing rather than as distant. The ends are the
exception — they are meant to disappear — so the colour walk starts much
nearer the background, the rest of the picture is lifted to where 3.0
sits on it, and the ends run from there down toward the background.

## `(module)`

*Line 598, above `_TUNNEL_FADE_FLOOR = 1.3`:*

How close to the background the fading spoke ends get, as WCAG contrast.

## `warp`

*Line 641, above `st["rad"] += st["spd"] * ctx.dt * (0.22 + ctx.energy * 1.9 + ctx.drive * 1.2)`:*

Percussiveness on top of level: how fast you travel should answer to
attack, not only to how loud the mix is. A wall of sustained guitar and
a drum break sit at the same energy and should not fly past at the same
speed.

*Line 661, above `fast = st["rad"] > 0.55`:*

streak the fastest stars outward by one dot, which reads as motion blur

## `matrix`

*Line 699, above `drive = spread(ctx.display_bands(), w)`:*

each column is driven by the band that sits at its horizontal position

*Line 701, above `st["head"] += st["spd"] * ctx.dt * (0.35 + drive * 2.2 + ctx.drive * 1.1)`:*

``ctx.drive`` on top of the per-column band: the columns say *where* the
rain is heavy, the flux says how percussive the moment is, and the two
are different questions. A sustained pad fills the bands and the rain
falls steadily; a drum break barely moves them and the rain should still
race. Continuous, so it fills the gaps between detected onsets.

*Line 715, above `churn = max(1, (h * w) // 90)`:*

churn a few glyphs per frame so the rain doesn't look like sliding text

*Line 728, above `headrow = np.rint(st["head"]).astype(np.int32)`:*

the leading glyph of each drop burns brightest

## `(module)`

*Line 750, above `_BOOT_LOOP = [`:*

Endless idle chatter once the intro's played out — ``{n}``/``{n2}`` are
filled with random digits per line, so the same template doesn't repeat
verbatim.

## `_boot_spawn`

*Line 789, on `"committed": [],`:*

list of int32 arrays, oldest first

*Line 790, on `"committed_t": [],`:*

matching commit timestamps

## `boot`

A monochrome terminal replaying the moment a machine powers on.

Text-cell resolution, not the dot grid — Readout is the other mode that
draws real glyphs rather than braille, for the same reason: sub-cell
packing would mangle character shapes. Everything here is either an
accumulator or a function of elapsed wall time (``ctx.t - event_time``),
never ``ctx.t * speed`` — that pattern is what made Spectro and ECG lag
then jump earlier this session, and a boot log stuttering mid-scroll
would be the same bug wearing a different mode.

The typewriter reveals characters at an audio-reactive rate (louder =
faster typing, a bass hit bursts a few extra characters through); once
a line is fully typed it's committed and scrolls up, and the next line
comes off a short fixed BIOS intro, then an endless pool of idle status
lines. A hard onset occasionally "power-cycles" the machine — clears the
log and replays the intro — throttled to at most once every 12 real
seconds so it reads as a rare dramatic beat, not a flicker.

## `(module)`

*Line 924, end of block:*

── Crosscurrent ─────────────────────────────────────────────────────────────

*Line 926, above `_XC_SIDES = 8`:*

Sides of the inbound stream's rings. Eight, with a corner on every other
spoke: a sixteen-sided ring differs from a round one by under a dot at any
size a terminal has, so the two streams would read as one. At eight the
flat edges bow in by about 8% of the radius between corners, which is three
dots on a 40-dot ring and still a dot on the smallest ring drawn.

*Line 933, above `_XC_FLASH_TAU = 0.085`:*

Seconds a spoke's pulse takes to fade. Short on purpose: a transient is a
flick of light along the line, not a lamp left on.

*Line 937, above `_XC_RISE = 0.045`:*

How far a band has to jump above its own recent level, 0..1, before the
spokes in its sector flick. Steady music sits under it; a hit crosses it.

*Line 941, above `_XC_HIT = 0.68`:*

Onset strength that counts as a hit worth a coordinated event, and the
strength below which an onset is left to the band-rise pulses alone.

*Line 946, above `_XC_RIPPLE_S = 0.018`:*

Delay per spoke of the hit ripple, seconds. The pulse runs round the
wireframe from the loudest sector in about a seventh of a second — every
spoke lights, but one after another, so the event has a direction and the
screen never strobes as a whole.

*Line 952, above `_XC_RIPPLE_REACH = 6.0`:*

How many spokes either side of its origin a hit's pulse reaches before it
has faded out, and the least time between two such pulses. A pulse is a
region of the wireframe answering a hit, not the whole of it; measured on a
percussive folk track, a pulse per hit lighting every spoke had twelve or
more of the sixteen lit in 12% of frames.

*Line 961, above `_XC_TURN_STEPS = 4096`:*

Angular resolution of the spinning wireframe: a turn in this many steps.
4096 is under a tenth of a degree, finer than the dot grid can show.

*Line 965, above `_XC_STROBE_HZ = 9.0`:*

How fast a flickering spoke strobes when no tempo is known, cycles per
second. With a tempo it strobes in sixteenth notes instead.

*Line 969, above `_XC_DASH = 14.0`:*

A flickering spoke's dash pattern, in real dots along the spoke: this long
a period, of which this much stays lit on the dark half of the strobe. The
lit part is kept at nine dots or more, so a dash is a piece of line and not
a speck.

## `_crosscurrent_geometry`

Everything about the spinning corridor that does not depend on the spin.

The wireframe turns, so nothing here is a mask: the spokes and the
octagons are resolved each frame through tables indexed by a dot's angle
*relative to* the current spin (see :func:`crosscurrent`), and what is
cached is the per-dot half of that — each dot's angle step, its radius in
stretched and in real dots, and the tables that do not change as the whole
thing rotates.

A ring of the inbound stream is the set of points whose *octagonal* radius
is the ring's radius: for a point at angle ``phi`` inside its sector, the
flat edge between two corners sits at ``dist * cos(phi - half) / cos(half)``
of the corner radius. Two streams put a ring at every half period of depth
instead of every whole one, so the radius inside which rings are too close
to resolve moves out by root two.

## `_xc_spoke_index`

Where the outer spokes can be, for any spin: dots sorted by angle within
rings of radius.

A dot at stretched radius ``dist`` is within a dot of the spoke line at
angle ``theta`` only if ``dist * |sin(phi - theta)| <= 1`` (the stretch can
only lengthen the perpendicular), so inside a ring of radius starting at
``r`` the candidates for a spoke are the dots within ``asin(1 / r)`` of its
angle. Dots are grouped into rings of radius a quarter wider each, sorted
by angle, and each group is keyed ``angle + 4 * group`` into one array, so
a frame finds every candidate with two ``searchsorted`` calls. Each group
carries a copy of its dots near 0 and 1 a turn away, so a window across
the seam is still one contiguous range.

*Line 1082, above `halves.append(min(math.asin(min(1.0, 1.0 / edges[g])) / (2.0 * math.pi), 1.0 / 32.0) + 2.0`:*

never past half a spoke gap: past it a dot belongs to the next spoke

## `_xc_spoke_candidates`

*Line 1095, above `return _xc_ranges(members, lo, hi, unique=bool(halves.max() >= 1.0 / 32.0))`:*

Neighbouring windows only overlap when a small terminal's hole forces the
half-gap cap, and only then can a dot be listed twice.

## `_xc_depth_bands`

*Line 1103, above `lo = np.searchsorted(ds, np.array([a for a, _ in bands], dtype=np.float32), side="left")`:*

float32 bounds: a float64 needle makes searchsorted cast the whole table

*Line 1106, above `hi = np.maximum.accumulate(hi)`:*

The bands come in increasing depth but may overlap; clipping each start
to the furthest end before it lists every dot once without a sort.

## `_xc_ranges`

``members[lo[i]:hi[i]]`` for every i, gathered at once; sorted and
de-duplicated only when asked, because the order of the dots never changes
what is drawn.

## `_crosscurrent_spin_tables`

Per-frame tables for the current spin: how far a dot at each relative
angle is from its nearest spoke, as a multiple of its stretched radius.

A spoke at absolute angle ``theta`` is a straight line in real dots. For a
dot at stretched radius ``dist`` and angle ``phi`` its perpendicular
distance in dots is ``dist * |sin(theta - phi)| / (s * norm(theta))``, where
``norm`` is the length of the spoke's direction mapped back to dots. That
splits into the per-dot ``dist`` and a table over the relative angle whose
only dependence on the spin is through ``norm`` — 4096 entries a frame.

The second table corrects the octagons' stroke width. Depth changes per
real dot as fast as the octagonal radius does, and on a flat face that
grows along the face's normal, not along the dot's own radius the round
rings' rate is measured on. The stretch makes the two rates differ by up to
an eighth, which is enough to thin a one-dot stroke into broken pieces.

## `crosscurrent`

A spinning tunnel carrying two opposing streams, and the music where they meet.

Round rings travel out toward the viewer and eight-sided rings travel in
toward the vanishing point, in the same wireframe at the same time, and
the whole wireframe turns. Wherever a round ring and an octagon coincide
the round stroke flares, and because a circle and an octagon only meet at
some angles, a crossing is a spark sliding round the ring.

**The spin follows the music.** With a tempo, the spokes advance about a
spoke gap a beat, faster the more active the track is; without one, the
rate is the activity alone. Hits give it a push, the rate eases toward its
target over most of a second — so it visibly accelerates into a busy
passage and coasts down out of one — and silence lets it settle to a slow
turn. The octagons' corners stay on their spokes as it turns, and the
brightness pattern of the bands turns with it.

**The lines flicker.** A band that jumps pulses the spokes in its sector,
and a pulsed spoke strobes: on the beat's sixteenth notes (about 9 Hz with
no tempo) it alternates between a solid, bright line and a dashed one whose
gaps shift on every strobe, so the light visibly stutters along the spoke
rather than only changing colour. A strong hit sends the pulse sweeping
out from the sector that jumped most, fading within six spokes; spokes that
are not pulsing are never touched, and a dashed spoke keeps two thirds of
its dots, so the tunnel never blinks out.

The rest follows the tunnels: the lower half of the spectrum pushes the
outbound stream and the upper half pulls the inbound one, each against its
own recent level; strokes are bounded widths in real dots; spokes fade into
a shared vanishing point; rings too close to resolve are not drawn; no
dither.

*Line 1208, above `levels = ctx.display_bands(9).astype(np.float64)`:*

── the music ──

*Line 1212, above `low = ctx.range(0.0, 0.45)`:*

Each stream answers its own half of the spectrum, measured against that
half's recent level. Absolute levels do not work on real music: across a
minute of each of two ordinary tracks the bottom quarter of the bands had
a median level of 0.00 and 0.02. The floor keeps near-silence from being
amplified into motion.

*Line 1228, above `from_axis = np.minimum(k16 % 8, 8 - k16 % 8)`:*

Spoke k sits k/16 of a turn round from spoke 0. Its band is how far it is
from spoke 0's axis, on either side, so the spectrum is mirrored both
ways across the turning structure: bass on spokes 0 and 8, treble on 4
and 12.

*Line 1235, above `ranked = np.sort(rise[[0, 2, 4, 6, 8]])`:*

Only the two sectors that rose most may flick. A broadband attack lifts
every band at once, and with four spokes mirrored to most bands, lighting
every sector that cleared the threshold had twelve or more spokes lit at
once in 4% of the frames of a percussive track.

*Line 1250, above `origin = int(np.argmax(sector_rise)) if sector_rise.max() > 0 else 0`:*

The pulse starts in the sector that jumped most and spreads to its
neighbours, fading with distance: a region of the wireframe answers
the hit in a quick sweep, not the whole of it.

*Line 1260, above `origin = int(np.argmax(sector_rise)) if sector_rise.max() > 0 else int(np.argmax(levels[se`:*

A smaller onset is a detail: the sector that jumped most and its two
neighbours pulse, in proportion to the hit.

*Line 1274, above `activity = min(1.5, ctx.drive + 0.6 * max(0.0, drive_lo + drive_hi - 1.0) + 0.5 * st["surg`:*

── the spin ──
How active the track is: its attack, how far its two halves sit above
their own recent levels (a steady track sits at one half each, so that
counts for nothing), and the surge of recent hits. A tempo sets the pace,
a spoke gap a beat; without one the pace is that of 96 bpm. Activity
scales it on a curve, so the difference between a steady passage and a
busy one is a visible change of gear: a sixth of the pace for a pad,
about the pace at moderate activity, and up to three and a half times
it when everything is going.

*Line 1291, above `strobe_hz = min(16.0, 4.0 * ctx.tempo_bpm / 60.0) if ctx.tempo_bpm > 0 else _XC_STROBE_HZ`:*

the strobe: sixteenth notes with a tempo, a fixed rate without

*Line 1298, above `lut = _angular_lut(ctx, turn[:1, :1], n, -st["spin"])[0]`:*

The band pattern turns with the wireframe. Only the 512-entry table is
built here; each set of dots that needs a level gathers its own, which
is exactly lut[idx] without an index over the whole grid.

*Line 1310, above `steps = _XC_TURN_STEPS`:*

── the spinning spokes ──
Everything below works on the dots that could be on a stroke, found from
the geometry cache, rather than on the grid: turning the wireframe means
nothing about a stroke can be cached, and at 400x100 the whole-grid form
of this frame cost two thirds as much again as the static one.

*Line 1339, above `pulsing = pulse_level > 0.2`:*

A pulsing spoke's dark strobe: gaps open along it, in real dots, and
shift every strobe so the light visibly stutters along the line. The
first period out of the hole stays solid, and a piece the screen edge
would cut shorter than six dots goes dark with its gap, so a dashed
spoke is pieces of line and never specks.

*Line 1354, above `cap = np.float32(0.11)`:*

── both streams, stroke half-widths in real dots ──

*Line 1367, above `shift_o = np.float32(st["out"] % 1.0)`:*

outbound: round rings, toward the viewer. A ring only just larger than
the screen would show as slivers of a few dots in its corners, so rings
reaching within six units of a corner are not drawn at all.

*Line 1381, above `shift_i = np.float32(st["in"] % 1.0)`:*

inbound: octagonal rings, toward the vanishing point, turning with the
spokes. The same corner rule, but an octagon's reach toward the corners
depends on how far the turn has carried a vertex from them; the corners
are a quarter turn apart in stretched coordinates, as the vertices are,
so one of them stands for all four.

*Line 1401, above `lo_m = math.floor(xc["corner"] + float(shift_o)) - 1`:*

Rings sit at whole depths less the stream's shift, so the dots that can
be on one lie in a handful of narrow depth bands, looked up in the cache.

*Line 1415, above `lo_m = math.floor(corner_i - float(shift_i)) - 1`:*

an octagon's depth lies between the round depth and cos(pi/8) of it

*Line 1427, above `fi_o, ok_i_o, oct_o = in_at(idx_o)`:*

── the crossing ──
Near a round ring the octagon narrows smoothly to a one-dot hairline, so
the pair reads as one line with a thread beside it rather than a heavy
double band, and the round stroke flares where the octagon is near.

*Line 1450, above `ring_value = xc["ring_value"]`:*

── brightness ──

*Line 1453, above `rings_idx = np.concatenate([idx_o, idx_i])`:*

a dot on both streams is listed twice; both writes are the same value

*Line 1465, above `drawn_all = np.concatenate([rings_idx, outer, inner])`:*

Gathered before it is written back, so a dot listed twice is lifted once.

## Playing the drums (2026-10-04)

The user, after the wild family: "now do the same for the scenes family". Boot was rebuilt the
day before and is left alone. Measured on the same scripted song as the wild modes (calm, build,
drop, break), with a better yardstick this time: a cell counts as changed when its glyph or its
colour does, so a brightness flash counts.

Before: Retro, the two Tunnels and Warp drew the same picture in the calm and the drop (Retro lit
.49 in all four sections); Matrix moved .11 in the calm and .25 in the drop on loudness alone;
nothing told a kick from a snare from a hat except where the bands moved.

Now every scene reads `conductor.conduct` (see `conductor.md`):

| | kick | snare | hat | downbeat | the song |
|---|---|---|---|---|---|
| Retro | the grid surges forward | the sun's stripes jump half a period | a star twinkles in the sky | the sun flares | the grid runs 0.4 to 1.6 lines a beat by intensity; grid and sun brighten with it; the sun swells on the beat |
| Auroras | the curtain brightens | a ripple of sway | sparkles along the rim | a shimmer | the ribbon's brightness scales with intensity |
| Keys | the low third of the keys strikes | the middle third | the top third | a faint bar line rolls up | the roll scrolls two bars a screen, so notes sit on the beat grid |
| Tunnel, Tunnel In | a rib swells and the ribs surge | the spokes flash (a hat, a fifth as much) | | every ring flares | ribs pass 0.5 to 1.5 a beat by intensity; the drop throws a burst |
| Warp | a surge of speed | 8% of the stars burst from the centre | stars twinkle | streaks stretch | 35% to 100% of the stars and their speed by intensity; the drop is a jump |
| Matrix | every column jumps a row or two | a glitch row flashes across | glyphs churn four times as fast | idle columns start a new drop | 30% to 100% of the columns rain, by intensity |
| Crosscurrent | a strong one sweeps and surges | sweeps without the surge | flashes one spoke | | the streams flow at 0.5 to 1.3 times by intensity; the strobe waits for intensity over .4 |

After, same song, motion in calm/build/drop/break: Retro .11 .13 .24 .10 (was .02 .04 .07 .03),
Matrix .13 .19 .29 .11, Tunnel .13 .20 .20 .09, Crosscurrent .20 .31 .32 .17, Warp .11 .12 .16 .08.
Frame cost the same within noise, Auroras 0.3 ms more for its rim sparkle.

## After the user looked (2026-10-04, later)

- **Retro's sun does not react.** "We don't need to make the sun react, but we can animate it like
  the strip going top to bottom." The swell on the beat, the flare on the bar and the snare's stripe
  jump are gone; the sun is drawn as before, and its stripes slide down it at `_RETRO_STRIPE_HZ`
  (0.35 periods a second). The grid and the stars still play.
- **Tunnel rings reach the middle.** "The rings don't travel too far; I want them to go to the centre
  and dismiss." `_tunnel_geometry` takes `ring_gap`: rings were cut where the gap between two of them
  fell under 3.5 dots, which on a big screen stopped them at about 40% of the radius. The tunnels use
  `_TUNNEL_RING_GAP` 1.8, with the fade over the last 60% of the cut instead of a whole cut, and near the
  vanishing point a ring is drawn whole (`ring_floor`, `_TUNNEL_RING_FLOOR` 0.8 of a dot, applied after
  the 0.14 cap) so it does not break into specks. They now run in to about 10% of the radius. 1.8 is the
  closest that keeps `test_tunnel.py` clean (no speck under six dots, no solid block). Crosscurrent keeps
  the old 3.5 under its own scratch key.
- **Matrix is back as it was.** "Matrix is buggy now, I think we are over complicating the modes." Its
  function is the one from before this rework, byte for byte; the golden fingerprints match.

## Crosscurrent on the GPU (2026-11-05)

`crosscurrent()` is three parts now: `_xc_state` (the scratch dict), `_xc_advance` (the music:
flashes, ripples, surge, spin, strobe; returns `strobe_dark, dash_shift`) and the dot drawing. The
desktop output is bit-identical to before (400 frames compared). `crosscurrent_gpu(ctx)` runs the
same `_xc_advance` and returns `XC_GPU_FLOATS` (56) float32: a 24-float head (grid size, stretch,
max_r, hole, cut, depth cut, corners, spin quantised to 4096 steps, the band table's offset, the two
stream shifts, kick, strobe, dash shift, fade floor, the contrast walk's two ramp ends, band count),
16 spoke flashes, 16 bands. The Android bridge ships it as a `planes == 6` frame and GridRenderer's
`XC_FS` decides each dot, `DOTS_FS` draws them as braille cells. `tests/test_crosscurrent_gpu.py`
holds the shader in numpy and checks it lights the mode's dots: worst frame 99.9%. The shader skips
`_xc_spoke_candidates`' angular window (a speed-up, it never changes the answer by more than a dot)
and rounds half up where numpy rounds half to even.


## Tunnel near its rings (2026-11-05)

A rib's reach is at most 0.14 (or `ring_floor`), so `_tunnel` looks up the band energy, the reach and the rib shade only for dots that close to a ring (`cand`). 11 to 17% faster, bit-identical.

## Tunnel at rest (2026-11-07)

The user: rings froze at idle. `_tunnel` moved its ring phase by `ribs_per_beat / beat_s`, and
`ribs_per_beat` was 0 in silence, the surge too. Zero speed, same picture every frame. Now
silence moves at `_TUNNEL_IDLE_RIBS_PER_S` (0.08 rings a second); with sound the beat-driven speed
is unchanged. `tests/test_tunnel_idle.py` holds both: drift in silence between 0.04 and 0.20, and
loud faster than quiet.

## On the GPU (2026-11-25)

Every scene here but Keys, Band, Boombox, ASCII Orb, Matrix and Boot hands the Android app its
music and lets a shader draw. The terminal pictures did not move (`tools/mode_speed.py`: 0.000%).

- **Tunnel, Tunnel In**: `_tunnel_advance` (surge, kick, snare, ring, the ribs' run; returns the
  shift); `tunnel_gpu`, `tunnel_in_gpu` (49 floats). `TUNNEL_FS` works out the spokes and ribs
  per pixel from the formulas `_tunnel_geometry` caches per size.
- **Warp**: `_warp_advance` (all the random draws in their old order); `warp_gpu` on the points
  path: stars where they really are, fast ones as streaks fading back to the middle.
- **Auroras**: `_aurora_advance`; `auroras_gpu` (49 floats). The sway moves smoothly where the
  terminal moves whole columns.
- **Retro**: `_retro_advance` (surge, stripes, scroll, stars); `retro_gpu` (161 floats, up to 32
  twinkling stars) and `retro_gpu_bytes` (the spectrum a level a column). The floor's rows scroll
  smoothly where the terminal snaps them to dots.

Tests: `test_tunnel_gpu.py`, `test_warp_gpu.py`, `test_auroras_gpu.py`, `test_retro_gpu.py`.

## Retro on the beat (2026-11-26)

`_retro_advance`: with a tempo, the floor (`v`) and the stripes (`stripe`) chase targets (`v_to`,
`stripe_to`) that jump on each beat (the floor `0.4 + 1.2 * intensity` lines, the stripes
`_RETRO_STRIPE_HZ` of a beat) and on each kick (0.35 of a line), eased with `_RETRO_STEP_S`
(70 ms). A new `ctx.drops` lurches the floor two lines. Without a tempo, the old steady slide
with the kick's speed surge. Measured (offline probe, 3 pop songs + 2 EDM; live rig on the EDM):
steady sliding kept every cell changing between beats, so the kick read as 1.1x. Stepping on
the kick heard instead of the beat clock scored worse everywhere. A grid and sun flash on the
kick (150 ms, then 80 and 50) scored worse than none: the fading colour changed cells every
frame and some kicks land off the beat. Both `retro` and `retro_gpu` (Android) read this state;
the shader did not change.
## crosscurrent_gpu at a finer grid (2026-11-28)

`crosscurrent_gpu(ctx, fine=1)`: the Android bridge hands it a context `fine` times the cells each
way (GPU_FINE, 3 on the tablet). The hole's least size (3 dots) and the corner margin (6 dots) grow
with `fine`; head slot 20 carries it to the shader for the dash and spoke lengths. At 1 the numbers
are as before.
