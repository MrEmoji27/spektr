# `spektr_audio/modes/particles.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `_noise_at`

``render.noise`` evaluated at explicit (row, col) positions.

The hash is positional — ``row * 6271 + col * 3037`` before the mixing
chain — so a field sampled at a few thousand scattered cells is exactly
the same field :func:`spektr_audio.render.noise` would produce over the whole
grid at those positions, at a fraction of the memory traffic. This is
Flame's flicker: it only touches a thin band of cells, and the full-grid
hash was over 2 ms of the mode's budget at 400x100.

## `scatter`

*Line 57, above `return codes, ctx.ramp(cell_max(density))`:*

Coloured from the density field itself, not from ``density * dots``.
Zeroing the unlit dots made the dither decide the colour as well as the
coverage, so two neighbouring cells with a different number of lit dots
got a different colour and the strip builder paid for a run boundary
between them -- on a sparkle field, that is most pairs of cells. Density
is smooth across the width, so colouring from it directly costs a third
of the strips and looks the same: a blank cell has no visible foreground
anyway, and a lit one takes the colour of the sparkle it contains.

## `flame`

*Line 75, above `maxlvl = float(lvl.max())`:*

The flame is pinned to the top of the grid — ``alive`` is ``y <= lvl``
and every band is quieter than the loudest one, so no row above the
loudest band's top row can light. Everything below that row is dead
every frame; the whole per-frame pass over those rows (the wobble, the
width, the edge, the dither) spends its time writing zeros. Bound the
grid to the top rows the flame can actually occupy; the values there
are identical to the full-grid ones because every row-level input
(``y``) is the same function of the absolute row index.

*Line 91, above `a = np.float32(ctx.t * 9.0) + y * np.float32(6.0)`:*

sin(a + b) expanded so the trig runs over a column vector and a row
vector rather than the full dot grid — same wobble, a fraction of the
cost, and this is the hottest line in the mode. float32 throughout: at
400x100 a dot grid is 320k cells and every float64 pass moves twice the
memory of a float32 one.

*Line 99, above `tip = np.float32(1.0) - y / np.maximum(lvl, np.float32(0.01))`:*

hot at the base, cooling toward the tip — the opposite of the bar modes.
On alive cells this lands in [0, 1], so one pass serves both as the
flame's width and as its heat.

*Line 105, above `edge = np.abs(np.arange(dc, dtype=np.float32)[None, :] - centre + np.float32(0.5) - wobble`:*

``dist < fw`` is exactly ``edge < 1.0`` wherever fw is positive, which is
every alive cell, so the separate distance pass folds into this division.
fw is ``>= 0.3 * seg / 2 > 0`` on every alive cell, but a dead cell below
a quiet band drives ``tip`` negative and fw through zero — ``fw == 0``
lands only on cells whose ``edge`` is never consulted, so the ``where=``
guard skips the divide there (divide-by-zero warnings, and a hard
FloatingPointError under ``np.seterr``) without touching the visible
cells, and the old full-grid ``maximum(fw, 1e-6)`` pass stays gone.

*Line 116, above `solid = alive & (edge < 0.7)`:*

Re-seeded every frame, and this is the one mode in the file where that
is right. Pulse, Auroras and Murmuration all moved to fixed grain
because their dither is a *texture* on something whose own motion
supplies the animation. A flame's edge dither is not texture, it is the
flicker — it is what the mode is a picture of. Swapping it for a fixed
field was measured at 18.3% of cells changing per frame under frozen
audio against 5.9%, a three-fold drop in exactly the property that makes
it read as fire, to save about 2 ms in a mode that fits its budget.

The dither only needs the hash where it is consulted — the band of
cells with ``0.7 <= edge < 1.0``, a thin arc a few percent of the grid
at 400x100 — so the full-grid noise() call (several uint32 passes over
320k cells, ~2.4 ms here) becomes a hash over just those cells via
:func:`_noise_at`. ``noise < 0.6`` is only ever evaluated there, so the
result is bit-identical: solid cells stay lit, cells past the flame's
edge stay dark, and the flicker band gets exactly the same field.

## `(module)`

*Line 147, above `_PULSE_WAVES = 2`:*

Concurrent shockwave slots. Two is enough to overlap a fast pair of kicks
without the screen turning into a ripple tank, and each costs a handful of
full-grid passes.

*Line 152, above `_PULSE_LIFE = 0.22`:*

How long a thrown wave lasts, in seconds, and the whole of this mode's beat
response.

A ring is a moving annulus, so the change it makes is proportional to the
ground it covers: one crossing is a fixed amount of change spread over
however many frames that crossing takes, and a longer life is the same
change spread thinner. At 0.9 s a wave outlived a bar at any ordinary
tempo — a ring was always in flight, and the field its travel re-rolled
landed on the beat frames and the frames between them alike. Measured
through ``tests/reactivity.py`` on a four-on-the-floor: 3.5% of the cells
changed per frame on a beat against 4.3% between them, *less* on the beat,
because the level rising towards the next kick moved the blob more than the
wave did. A quarter of that life concentrates the same crossing into a
quarter of the frames, and the ratio goes 0.81 to 1.89.

*Line 168, above `_PULSE_BLAST = 0.4`:*

The front decelerates: ``R ∝ age ** 0.4``, the Sedov-Taylor blast-wave law,
where the mode used to draw ``R ∝ age``.

Position is not the point, the *sweep* is. A front moving linearly covers
the same ground every frame, so its churn is flat across the wave's life
and the first frame after the beat changes no more of the screen than the
tenth — which is exactly the shape that measured below 1.0. Decelerating,
it covers most of its travel in the opening frames: at this life the front
is past halfway by the third frame, and the sweep lands on the beat. That a
real shock front does the same is why this curve rather than any other that
front-loads as well.

## `pulse`

A dithered radial blob whose edge is the spectrum, ringing on kicks.

``Radial`` maps the spectrum onto a static circle and ``Arcs`` lights a
thin annulus per band. This is a solid mass whose *boundary* is the
spectrum — the radius at each angle is that angle's band, squared, so
loud bands bulge and quiet ones pull the outline in — and the fill is
dithered so the inside reads as energy rather than as a filled disc.

The shockwaves are thrown by the music. They used to expand on
``fmod(ctx.t * 3.6, 1.0)``, a free-running 3.6 Hz sawtooth that fired at
exactly the same rate whether the track was a ballad or a drum solo, and
scaled only its brightness by the overall level. Now a bass onset launches
one, into whichever of two slots is oldest, and its radius is a function
of how long ago it was launched. That makes the ring a thing the music
*did* rather than a thing the clock did.

Two further things had to change before that was true on screen, and both
are in the constants above: a wave thrown from the centre is drawn inside
the blob while it is still a small ring, where the fill is already solid
and there is nothing to see, and one crossing over 0.9 s spreads its sweep
so thin that the level's ordinary rise and fall moves more of the picture
than it does. It now leaves the rim and crosses in under a quarter of a
second, which is the difference between a mode that measured 0.81 on the
reactivity harness and one that measures 1.89.

Noise is a fixed per-size field rather than a fresh hash every frame. The
hash was over 2 ms of the mode's budget at 400x100 and bought nothing: the
blob's edge and the shockwaves both sweep across the field, so a
stationary grain still animates everywhere it matters.

*Line 222, above `r = r_lut[idx]`:*

The blob radius and the halo's brightness are both functions of the band
level alone, so they are computed on the 512-entry table and gathered,
rather than gathering the level and then running the arithmetic over
320,000 dots. Same numbers, three fewer full-grid passes. See
:func:`angular_lut`. The gather sits above the launch block because the
wave needs the blob's rim on the frame it is thrown; it is the same
gather either way.

*Line 240, above `st["acc"] += (0.8 + ctx.energy * 5.0) * ctx.dt`:*

A shockwave per onset, sized by how hard it hit. The analyser detects
these properly now — spectral flux across the whole band plan, with an
adaptive threshold — so this no longer keeps a pair of envelopes over
the bass band and calls their difference an onset. That approximation
could not tell a kick from the track simply getting louder, which is
why it needed a threshold tuned by hand.

The rate term underneath it is not a second detector, and the
distinction matters. It is a clock whose speed is the loudness: it
cannot tell where a beat is and does not try. It exists because the
detector has measured gaps — recall drops to about 0.4 on dense fast
drums — and a mode whose entire identity is "radial pulse with
shockwaves" must not go still on material the analyser reads poorly. On
anything with a clear beat the onsets arrive first and the clock rarely
reaches its threshold; on a drone it keeps the mode breathing.

*Line 256, above `due = st["acc"] >= 1.0 or st["born"].max() < 0.0`:*

Fire the first one on arrival rather than making the clock earn it.
Otherwise the mode opens on an empty screen for most of a second, which
reads as broken rather than as anticipation.

*Line 267, above `st["rim"][slot] = float(r.mean())`:*

Where this wave starts from: the blob's mean rim, as it stands on the
frame the wave is thrown. A ring drawn inside the blob has nowhere to
show — the fill past ``prox > 0.45`` is solid and the rest is already
dithered — so a wave from the centre spends its first tenth of a
second on top of a picture that is not changing. Starting at the rim
also means the wave leaves the thing that threw it, which is what the
blurb says happens. Captured at the launch rather than read per
frame: a live rim would drag the ring in and out with the level, and
a wave's radius is a thing that only ever grows.

*Line 283, above `inside = dist <= r`:*

``r >= 0.1 * max_r >= 1`` at every cell, so the second comparison of the
original mask never fired and was a full-grid pass for nothing; and
``maximum(r, 1e-6)`` could never fire either. Both drop bit-identically.

*Line 290, above `hv = np.clip(1.0 - (dist - r) * 0.25, 0.0, 1.0)`:*

Folded into one threshold field rather than a separate mask, a clipped
overshoot and a product: each of those is a pass over the whole dot grid
and the halo was eleven of them. The 0.4 rides in the table with the
band level, which is the same product with one grid pass fewer.

*Line 298, above `for k in range(_PULSE_WAVES):`:*

A wave leaves the rim it was thrown from, reaches the edge of the field
in ``_PULSE_LIFE`` and fades over the same span, so its position is set
by seconds since launch and nothing here is per-frame.

*Line 310, above `radius = st["rim"][k] + (max_r - st["rim"][k]) * (phase ** _PULSE_BLAST)`:*

The ring is a thin annulus — a few thousand cells on a 320k grid —
so the dither math runs only on the cells inside it. The membership
mask still needs the full-grid distance pass, but the expensive part
— the division, the fade and the threshold — is per-ring-cell, and
the per-cell values are the same float operations on the same
inputs as the old dense version. Cells outside the ring never had
their ``lit`` bit touched (``near & ...`` was false there).
A ring of radius R cannot reach a row further than R + band from the
centre, because ``dist`` is never smaller than the vertical offset
alone. Clipping the rows first means a wave still near the rim — a
small ring, which is its first frames — tests a few dozen rows
instead of all four hundred, and the membership pass stops being the
expensive part of the mode. Cells outside the slice could not have
been ``near``, so nothing is lost.

*Line 338, above `heat = prox * lit`:*

The core is a handful of dots; giving it its own full-grid ``where`` and
``maximum`` cost two passes over 320k cells to colour about twelve.

## `arcs`

Concentric rings whose radius is a band's level.

``Radial`` fills wedges out from the centre; this lights only a thin
annulus per band, so a kick reads as a ring expanding outward rather than
as a slab growing.

Ring membership depends only on the radius, so the entire per-band loop
collapses into a 512-entry lookup table indexed by distance — one gather
over the dot grid instead of one full-grid comparison per ring. That is the
same trick :func:`_angular_bands` plays with the angle, and it is why the
ring count can be raised without touching the frame cost.

*Line 368, above `st = ctx.scratch("arcs_peak", lambda: np.zeros(n, dtype=np.float32))`:*

Peak-hold per ring, so a kick actually *pushes the ring out* and it eases
back over the following half-second. Without it the radius tracked the
level frame for frame: the ring snapped to a new size and snapped back,
which is not the expanding ring this mode is named for. The release rate
is in units per second, so it is frame-rate independent.

*Line 384, above `breath = 0.012 * math.sin(ctx.t * 1.7 + j * 0.8)`:*

a slow breath per ring so a held note still has life in it

*Line 395, above `ridx = ctx.scratch(`:*

``dist`` never changes, so the whole index conversion — scale, truncate
and clamp — is per-size state, not per-frame work. Rebuilding the three
passes over 320k cells every frame cost over a millisecond for a table
that is the same 400x800 array of small ints all session.

*Line 407, above `lut_a = _angular_bands(ctx, turn, min(12, n), ctx.t * 0.05)`:*

The spectrum also modulates brightness around the ring, so the rings
shimmer where the energy is rather than glowing evenly. The modulation
is folded into the angle table itself — ``0.55 + 0.45 * lut_a`` over the
512-entry table, then one multiply of two gathered fields — instead of
gathering ``lut_a`` and building the modulation over the full dot grid.
Each angle step's value is the same float expression either way.

*Line 419, above `shade = cell_max(heat * lit)`:*

Graded to twelve steps before ramping, the same trick and for the same
reason as Chladni and Auroras. A ring is a radial gradient and colour
runs are horizontal, so near the top and bottom of one every cell lands
in a different ramp bucket from its neighbour: 47 distinct indices and
8,366 runs a frame at 400x100, which cost more than building the picture
did. Twelve steps is finer than the eye separates on an annulus this
thin and takes it to 6,716.

## `(module)`

*Line 433, above `def _ring_offsets(radius: int) -> tuple[np.ndarray, np.ndarray]:`:*

Ring outlines for bubble radii 1..4, as (dy, dx) offset pairs. Built once at
import rather than per frame — a bubble is always one of four sizes.

## `_ring_offsets`

*Line 436, above `ys = np.arange(-radius, radius + 1)`:*

x runs twice as far as y and is halved in the distance test, because a
braille dot is about twice as tall as it is wide. Without both halves of
that the "circle" comes out as a pair of horizontal dashes with no sides.

## `bubbles`

Rising outlines that burst at the surface, fed by the bass.

Distinct from ``Flame``, which grows upward from a fixed base: these are
discrete objects that travel, and the spawn rate — not the height — is what
the audio drives. Spawning uses an accumulator rather than a per-frame
probability so the rate is bubbles per second at any frame rate.

## `bubbles.spawn_state`

*Line 467, on `"y": np.full(cap, -1.0),`:*

< 0 means the slot is free

*Line 468, on `"x": np.zeros(cap),`:*

centreline; wobble is added at render time

*Line 471, on `"pop": np.zeros(cap),`:*

seconds left in the burst

*Line 472, on `"wfreq": np.zeros(cap),`:*

per-bubble wobble rate, constant once spawned

## `bubbles`

*Line 485, above `burst = rising & (st["y"] <= st["r"] + 1.0)`:*

reaching the surface starts a burst; the burst is what kills the bubble

*Line 512, above `wobble_amp = (dr * 0.018) / np.maximum(radii.astype(np.float64), 1.0)`:*

small bubbles get buffeted more than large ones on the way up —
a real bubble doesn't rise in a straight line, and a fixed wobble
amplitude for every size reads as the whole column swaying in
unison rather than each bubble jittering on its own. Frequency and
phase are drawn once at spawn and multiplied by ``ctx.t`` directly,
not accumulated — the rate is constant per bubble, not audio-driven,
so this is the safe half of the ``ctx.t * rate`` pattern (see
``Tunnel``'s docstring for the unsafe half).

*Line 523, above `grow = np.where(st["pop"][live] > 0.0, 1.0 + (0.16 - st["pop"][live]) * 9.0, 1.0)`:*

a popping bubble expands and fades over its last frames

*Line 542, above `mids = ctx.range(0.25, 0.60)`:*

The surface the bubbles are heading for. Dotted and shallow on purpose —
a full-amplitude line across the top reads as a waveform, which is the
one thing this mode should not look like.

The amplitude cap is what keeps it a *line*. The surface lives inside the
first braille cell, which is four dot rows tall, so an amplitude past
about 1.0 scatters it across all four and it stops reading as a surface
at all — just speckle along the top edge. The old ``0.4 + mids * 1.1``
crossed that at mids > 0.55, which was rare while the analyser ran at 94
analyses/sec and is constant at 188, where the mid envelope tracks
transients twice as sharply and peaks much higher. Capped at 0.95 the
ripple can only ever occupy two adjacent dot rows.

*Line 555, above `sx = np.arange(0, dc, 2)`:*

Every other dot column, not every third. At a stride of 3 the lit dots
fall 1.5 braille cells apart, so one cell in three is empty and the
"surface" is a broken row of specks — legible on a tall window where
there is room to read it as a line, easy to lose entirely on a short
one. A stride of 2 puts exactly one dot in every cell column.

*Line 561, above `ripple = np.sin(sx * (14.0 / max(dc, 1)) + ctx.t * 1.4) * min(0.95, 0.4 + mids * 1.1)`:*

The ripple is a fraction of the width rather than a fixed 0.07 rad/dot,
so the surface carries the same two-and-a-bit waves at any size instead
of one lazy curve at 60 columns and nine at 400.

*Line 566, above `field[srow, sx] = np.maximum(field[srow, sx], 0.34 + 0.46 * mids)`:*

Loudness goes into how brightly the surface glows rather than into how
far it swings, so the reaction is one the shape survives.

## `_radial`

*Line 587, above `def build():`:*

Everything here that does not move lives in scratch: the gutters between
the wedges are a function of the angle and the band count, the inner ring
and the "outside the hub" test are functions of the radius, and the
radius offset the shading divides is the same array every frame. Five
full-grid passes at 400x100, rebuilt sixty times a second for numbers
that only change when the terminal is resized or the band count moves.
Each version keeps its own entry, so one never sees the other's.

*Line 609, above `span_lut = (max_r - inner) * lut * np.float32(1.0 + 0.12 * ctx.pulse)`:*

The rays breathe on the beat. ``ctx.pulse`` is the gated form of
beat_phase — 0.0 until a tempo is established, so silence and the first
seconds of a track get no swell rather than a permanent one. Small,
because the rays are already the loudest thing here.

The ray length is a function of the band level, so it is computed on the
512-entry table and gathered — see angular_lut. Same for the reciprocal
the shading needs, which turns a full-grid division into a gather.

*Line 625, above `lo_cell, hi_cell = cell_hilo(heat)`:*

Two colours and a glyph threshold per cell, like Kaleidoscope: the
whole viewport is field — wedges, hub and the dark between them —
so the cell's range is ramped into background and foreground and
the glyph says which of the eight subcells sit on which side of the
cell's midpoint. Hard-edged wedges keep a soft rim where the field
crosses its own midpoint inside a cell.

## `radial_fine`

Radial on octant cells.

Separate mode rather than a switch on the original, for the same reason
Kaleidoscope (o) is: octants are Unicode 16 and an older terminal or
font draws a grid of tofu, which is a thing to opt into rather than to
discover when a mode you liked stops working.

## `(module)`

*Line 657, above `_BEAM_DOTS = 1.7`:*

Beam thickness, in braille dots, held constant at every radius.

*Line 660, above `_SWEEP_GLOW = 0.07`:*

How brightly the bare sweep line is written into the phosphor buffer.

This is a tuned value, not a taste one. Dots are drawn while the buffer is
above 0.05 and it decays on a 0.9 s constant, so the intensity written here
decides how far the beam smears before it drops out: 0.17 survives 1.1 s,
which at 0.15 turns/sec is a 59-degree wedge, and because the sweep line
runs the full radius that reads as a solid filled sector rather than a
beam. 0.07 lasts ~0.3 s, or about 16 degrees — a crisp line with just
enough trail to show which way it is going. Contacts are written far
brighter and so persist ~146 degrees, which is what makes them read as
lingering returns against a moving beam.

## `_sonar`

A ship's sonar scope, not another way to draw a spectrum.

Two modes share this body. ``octant=False`` is the original: the lit
dots are packed into braille, so the sweep reads as a chain of dots and
a return as a clump of stipple. ``octant=True`` packs the identical dot
set into Unicode 16 octant glyphs — block mosaic at the same 4x2
resolution — so the same beam and the same returns read as a solid
stroke on the scope. Nothing else differs: same sweep rate, same
phosphor decay, same colours. See :func:`render.pack_octant_bits`.

That substitution is worth a mode here because this one is almost pure
edge. A sweep line and contact blips against empty space have no
interior to speak of, so the foreground is the only colour either
version sets: an octant cell is opaque once it is given a background
index, and the space around the beam has to stay the terminal's own.

Radial already shows every band at once, wrapped into a static ring —
the whole picture, all the time. This shows one bearing at a time: a
beam sweeps continuously, and only the band it's currently crossing gets
painted, as a return reaching out from the centre in proportion to that
band's level. Everywhere else on the screen is memory, not signal — each
return decays exponentially once the beam moves on, the way a real
CRT's phosphor keeps glowing after the electron gun passes, so what's on
screen at any instant is a fading fan of *recent* returns trailing the
beam around rather than a live readout. Band-to-bearing assignment is
fixed (``spin=0`` into ``_angular_bands``) like a real plot, where a
contact stays at its bearing and only the sweep moves over it.

Three things about the beam are load-bearing and each has a comment at
the line that does it: it holds a constant *screen* width instead of a
constant angle, it has a soft edge instead of a hard threshold, and it
is drawn faintly even where there is no return. A contact is painted at
its range rather than filled in from the centre, which is the difference
between a sonar plot and a polar bar chart.

*Line 728, above `buf = ctx.scratch(`:*

The phosphor buffer is the mode's one piece of mutable state, and each
version keeps its own: sharing one would make the two modes advance
each other's decay, so every frame would come out "different" for no
reason.

*Line 737, above `sweep = frac(ctx.t * 0.15)`:*

SWEEP_TURNS_PER_SEC=0.15 is one full rotation every ~6.7s — slow enough
that a band's return is still clearly a fading trail behind the beam
rather than a blur, at the frame rates this runs at. Deliberately not
audio-driven: a real scope sweeps at a constant rate, and the returns
are what carry the music.

*Line 743, above `dtheta = np.abs(frac(turn - sweep + 0.5) - 0.5)`:*

shortest signed angular distance from the beam, in turns: wrapping
turn-sweep through +0.5 before taking frac() folds the far side of the
wrap back onto [-0.5, 0.5) instead of leaving a 1.0-turn discontinuity
at the 0/1 seam that a plain subtraction would show as a false return.

*Line 749, above `arc = dtheta * _sonar_circ(ctx, dist)`:*

Angular distance converted to arc length in dots, so the beam keeps a
constant on-screen thickness. Thresholding the angle directly — which
this did originally — makes a wedge rather than a beam: a fixed 0.004
turns is 0.1 dots across near the centre, where it falls between dots
and disappears, against 20 at the rim of a large terminal.

*Line 756, above `decay = float(np.exp(-max(ctx.dt, 0.0) / (0.9 + 0.5 * ctx.pulse)))`:*

Persistence, and the beat holds it. A radar screen's phosphor is what
carries the last sweep, so lengthening it on the pulse leaves the whole
trail hanging a moment longer on the beat and fading back between —
visible across the entire swept area rather than only where the beam
currently is, which a brightness kick would not be. ``ctx.pulse`` is 0.0
until a tempo is established, so this is exactly the 0.9 s constant
until there is a beat to hold for.

*Line 766, above `sel = (arc < _BEAM_DOTS) & (dist <= max_r)`:*

Everything below runs only on the dots the beam actually covers. A
constant-width beam is a ~2-dot line reaching one radius across a grid
of up to 320k cells — around 0.2% of it — so evaluating the contact
maths densely spent essentially the whole frame on cells guaranteed to
paint nothing: measured 17.6 ms that way against ~2 ms here at 400x100,
which is the difference between missing the 60 fps budget and sitting
comfortably inside it.

*Line 779, above `beam = 1.0 - a * np.float32(1.0 / _BEAM_DOTS)`:*

Soft edge rather than a hard cutoff, for the same reason
``_animate_ramp`` rounds instead of flooring: a binary edge visibly
jitters between dot columns as it rotates, where a ramp lets
intensity carry the sub-dot position and the sweep reads as smooth.

*Line 785, above `blip = np.clip(`:*

A contact sits *at* its range rather than smearing back to the
centre. Filling from the origin out to the level, as this used to,
is a polar bar chart with a sweep over it; a return is an echo from
one distance, and keeping it that way is also what leaves the middle
of the scope open instead of permanently lit.

*Line 793, above `live = np.clip((e - np.float32(0.05)) * np.float32(12.0), 0.0, 1.0)`:*

gate out silent bands, whose target radius would otherwise be ~0 and
park a permanent false contact on top of the origin

*Line 797, above `vals = beam * np.maximum(`:*

the floor keeps the sweep line itself drawn even with no return
under it — without it the scope goes blank through a quiet passage
and reads as switched off rather than as showing no contacts

## `sonar_fine`

Sonar on octant cells.

Separate mode rather than a switch on the original, for the same reason
Kaleidoscope (o) is: octants are Unicode 16 and an older terminal or
font draws a grid of tofu, which is a thing to opt into rather than to
discover when a mode you liked stops working. The two versions also keep
separate phosphor buffers in scratch, so switching between them never
advances the other's decay.

## `orbit`

Kepler, not a wheel of dots.

The first version put each band at a radius equal to its level and gave it
a constant angular speed. Two things went wrong with that, and they are the
same thing twice: with a flat-ish spectrum every body sits at the *same*
radius, so sixteen of them pile into one ring, and a constant angular rate
means each one traces a perfect circle. What you got was a set of
concentric circular trails -- ``Radial`` with motion, which is not a reason
for a mode to exist.

Here each band owns a fixed **semi-major axis**, spread across the disc, so
the bodies keep their own lanes however the spectrum moves. What the level
drives is **eccentricity**: quiet bands run near-circular, loud ones stretch
into long ellipses that dive through the middle and swing far out. The
picture reacts by changing the *shape* of the paths rather than by moving
dots along fixed ones.

Motion is Keplerian, which is what makes it read as orbiting. The ellipse
in polar form about a focus at the centre is ``r = a(1-e^2) / (1 + e cos f)``,
and conservation of angular momentum gives ``df/dt = L / r^2`` -- so a body
whips through periapsis and crawls at apoapsis, all from one integration
with no special-casing. Taking ``L`` proportional to ``sqrt(a(1-e^2))``
falls out as Kepler's third law, period proportional to ``a^1.5``, so the
outer bands genuinely orbit slower than the inner ones instead of the mode
having to fake a speed gradient.

The orbits also precess: each ellipse's long axis turns at its own rate, so
the paths never close into a static figure and the trails weave. Precession
speed follows overall energy.

Brightness is speed. A body is hottest at periapsis where it is moving
fastest, which is free -- ``df/dt`` is already computed.

Kept from the previous version: the phosphor trail buffer, which is the one
part that was right, and the single vectorised ``maximum.at`` that writes
every body at once.

*Line 879, above `wide = max(1.0, (dc / max(dr, 1)) * 0.82)`:*

Braille dots are square, so a circle in dot space is a circle on screen.
The orbits are still drawn wider than tall on purpose: a terminal is a
wide letterbox and a height-limited circle leaves most of it empty.

## `orbit.spawn`

*Line 888, above `"a": max_r * (0.32 + 0.66 * (np.arange(n) / max(n - 1, 1)) ** 0.85),`:*

Fixed lanes. Squared spacing so the inner orbits are not all
crammed together, which is where the crowding used to happen.
0.32..0.98 of the disc, not 0.16..0.96. Kepler makes the period
ratio the *1.5 power* of the axis ratio, so a 6x spread of lanes
is a 15x spread of orbital periods and the outer bands crawl.
A 3x spread keeps them all moving at watchable rates.

*Line 895, on `"f": rng.uniform(0.0, 2 * math.pi, n),`:*

true anomaly

*Line 896, on `"w": rng.uniform(0.0, 2 * math.pi, n),`:*

argument of periapsis

## `orbit`

*Line 906, above `target_e = np.clip(0.06 + lv * 0.78, 0.0, 0.86)`:*

Eccentricity eases rather than snapping: an orbit whose shape changed
discontinuously would teleport its body, since r depends on e.

*Line 913, above `grav = 0.63 * max_r ** 1.5`:*

r from the focal-polar form, then df/dt = L / r^2 with
L = k * sqrt(a(1 - e^2)) -- Kepler's third law, so outer bands are slower.
``grav`` sets the timescale, and it is derived rather than guessed: with
L = grav * sqrt(a(1-e^2)) the period is 2*pi*a^1.5 / grav, so
grav = C * max_r^1.5 makes the period independent of terminal size, and
C = 0.63 puts the innermost lane at about 1.8 s and the outermost at
about 9 s. The first cut used a constant near 0.42*max_r, which works out
to a ~35 s inner orbit — slower than the 0.35 s trail decay by two orders
of magnitude, so nothing ever drew an arc at all.

*Line 929, above `r = semi_latus / (1.0 + e * np.cos(st["f"]))`:*

recompute r at the new anomaly so position and brightness agree

*Line 936, above `buf *= float(np.exp(-max(ctx.dt, 0.0) / 0.16))`:*

Trail length, and it was the whole problem with this mode.

At a 0.55 s decay against a 0.04 threshold a stroke stays lit for
0.55 * ln(1/0.04) = 1.77 seconds. The inner bodies orbit in a couple of
seconds, so each one was drawing most of a full revolution at once and
sixteen of them overlapped into a solid scribble -- 41% of the frame
filled, almost all of it the heaviest glyph, with no individual path
readable anywhere in it. The Keplerian motion underneath was correct
and completely invisible.

Short enough now (0.42 s to the threshold) that a body pulls a comet
tail rather than painting its whole orbit, which is what makes the
ellipse legible: you see where it has just been, not everywhere it has
ever been.

*Line 952, above `mean_rate = (np.sqrt(np.maximum(semi_latus, 1e-6)) * grav) / np.maximum(a * a, 1e-6)`:*

Speed is the brightness. Normalised against each body's own mean rate so
a slow outer orbit still lights up at its own periapsis rather than being
permanently dim next to the inner ones.

*Line 959, above `prev = st.get("prev")`:*

The path between frames, not just its endpoints. A body at periapsis
covers several dots per frame, so stamping only where it lands leaves a
dashed arc of disconnected blobs instead of a curve -- which is what the
ellipses looked like until this went in. Interpolating gives the
continuous line the trail buffer was always meant to be smearing.

*Line 981, above `px = np.clip(np.rint(fx).astype(np.int32), 0, dc - 1)`:*

The head gets the cross, so the body reads as an object on the line
rather than as the brightest pixel of it.

## `(module)`

*Line 1001, above `_FW_SHELL, _FW_WILLOW, _FW_CRACKLE = 0, 1, 2`:*

burst kinds, chosen per rocket at launch — each biases its shower's count,
speed, gravity and lifetime, so a hit-heavy stretch doesn't just replay the
same spherical pop over and over.

*Line 1006, above `_FW_SHELL:   ((34, 52), (0.28, 0.80), 1.6, (1.1, 1.5)),`:*

       count       speed (x dr)   gravity (x dr)  life (s)

*Line 1012, above `_FW_BEAT_FLIGHT = 0.5`:*

The beat's rockets: how long one takes from the ground to its burst, in
seconds, and the most of a beat that flight may take at a fast tempo.

*Line 1017, above `_FW_BEAT_FLASH = (0.02, 0.10)`:*

How far a beat rocket's burst has already spread on the frame it breaks,
as a share of the frame's height: the flash of the break, so the burst
lands on the beat rather than blooming after it.

*Line 1022, above `_FW_GLOW = ((0, 0, 1.0), (-1, 0, 0.5), (1, 0, 0.5), (0, -1, 0.5), (0, 1, 0.5))`:*

A spark is drawn as a small cross rather than a single dot. One dot per
spark left the mode covering ~2% of the screen — the sparsest in the file
by a wide margin — so a burst barely registered against a dark terminal.

## `fireworks`

Discrete triggered events, not a continuous field.

Every other mode in this file paints a field that reacts to the current
level. This is the only one built around one-shot events with their own
lifetime: a bass transient launches a rocket, the rocket climbs and
bursts into a shower, and the shower falls under gravity and fades —
three phases, not a shape redrawn from this frame's energy.

``ctx.energy`` is spring-smoothed (see widget.py) and would smear a hit
across several frames if thresholded directly, so this rolls its own fast
/slow envelope over the low end instead — a rising edge over the slow
average is the trigger.

Three burst kinds (``_FW_KIND_PARAMS``), chosen randomly per launch, give
the shower real variety: a shell's even spherical pop, a willow's slow
sparse droop with a long fade, a crackle's dense fast flicker that burns
out quickly. Rockets ease off their climb speed near the burst height
instead of popping at a constant velocity, which reads as a brief hang at
the apex. Both rockets and sparks carry a one-dot motion trail — the same
"streak the fastest point backward along its own velocity" trick ``Warp``
uses for its stars, just applied to two more particle systems.

## `fireworks.spawn_state`

*Line 1063, above `"rtimed": np.zeros(r_cap, dtype=bool), "ry0": np.zeros(r_cap),`:*

a beat rocket flies on the clock, not on its velocity: where it
left from, when, and how long it has to reach its burst

## `fireworks`

*Line 1079, above `hit = bool(ctx.onsets)`:*

One shell per detected onset. Previously a pair of bass envelopes
differenced against a hand-tuned 0.1 — an onset detector in miniature,
and a worse one than the analyser's, which looks at the whole spectrum
rather than the bottom fifth of it and so still fires on a snare.

*Line 1085, above `b8 = ctx.display_bands(8).astype(np.float64)`:*

Burst kind follows the spectrum's centre of mass instead of a coin
flip: a bass-heavy passage throws slow drooping willows, a bright one
throws fast crackles. Picking at random meant the audio decided *when*
a shell went up but never *what* it was.

*Line 1099, above `st["launch_acc"] += (0.25 + ctx.energy * 2.2) * ctx.dt`:*

A barrage under the beat, not one shell per onset. Rockets also launch on
sustained loudness rather than only on a rising bass edge, so a dense
passage keeps the sky busy instead of going dark between transients.

This rate is also what keeps the mode alive where the detector is weak.
Onsets punctuate the barrage; they no longer constitute it. Recall falls
to roughly 0.4 on dense fast drums, and a sky that only lights on
detected onsets would visibly thin out on exactly the music that should
fill it.

It was 0.35 + 7.0 * energy, which on a busy track is a rocket every third
of a second on top of the beat's own. With 200 sparks in the air at once
the sky was a permanent haze, and the measure showed it: churn was
0.120 on the frame of a beat against 0.118 between them, i.e. a detected
onset made no difference to the picture. Weather is weather — it is here
so the sky is never empty, and it has to stay thin enough that a shell
landing on it is an event.

*Line 1117, above `if st["launched"] == 0 and st["launch_acc"] < 1.0:`:*

Open with a shell instead of making the accumulator earn the first one:
at a moderate level that takes most of a second, and a fireworks mode
that begins on an empty sky reads as not working.

*Line 1127, above `tempo = float(ctx.tempo_bpm)`:*

A detected onset sends up more rockets on top of the barrage, more for
a harder hit. Several onsets inside one frame each count: at a low frame
rate or on fast drums ctx.onsets can be 2 or 3, and collapsing that to
one would quietly drop beats the analyser did detect.

The beat used to fire a salvo of "mines" as well, bursts lit in the
lower sky with no rocket under them. A burst with nothing that climbed
to it looks like a rocket that went off just after leaving the ground,
and the mode read as misfiring; a ground fountain in their place was
tried and cut too. Every burst on screen is a rocket's.

With a tempo, the beat is not left to the hits at all: a salvo goes up
just before each beat, timed on the beat clock to burst on it. A rocket
sent up by a hit bursts half a second after the hit, which is off the
beat by a rocket's flight; one sent up ahead of the beat arrives on it.
The beat clock runs ahead of the detector and lands within about 10 ms
of the true beat, so this is what can be on time.

*Line 1166, above `ralive = st["ry"] >= 0.0`:*

stage 1: rockets climb toward a randomly chosen burst height, easing
off their speed over the final stretch — a constant-velocity climb that
just stops and pops read as mechanical; slowing into the burst reads as
a rocket fighting gravity, cresting, and letting go.

*Line 1175, above `timed = ralive & st["rtimed"]`:*

a beat rocket is wherever the clock says: fast off the ground, slowing
into its burst, and at its burst height exactly when its time is up

*Line 1187, above `lift = 0.55 + ctx.energy * 0.75`:*

Loud throws higher and faster. Height and speed were drawn from
a fixed range, so a shell launched during a quiet passage was
indistinguishable from one launched at full tilt — the music
chose when a rocket went up and, after the kind, nothing about
how it flew.

*Line 1194, above `top = dr * (0.42 - 0.30 * min(1.0, ctx.energy * 2.2))`:*

Burst height, as a distance down from the top of the screen —
so a smaller number is a higher shell.

Recalibrated for the energy real music actually produces.
``ctx.energy`` is the mean over every band, and the analyser's
autosens normalises the loudest band to about 1.0, so a mean of
0.25-0.35 is a busy track, not a quiet one. The previous mapping
wanted 0.77 before it would send a shell near the top, which
nothing short of white noise reaches: measured across the range,
rockets burst at 56-65% of the screen height and the sky above
them was simply never used.

*Line 1212, above `st["ry"][i] = st["ry0"][i] = dr - 1.0`:*

spread across the width, so a beat is one gesture over the sky

*Line 1224, above `for i in np.flatnonzero(burst):`:*

stage 2: a bursting rocket seeds a shower of sparks from its position,
shaped by whichever kind it was launched as

*Line 1235, above `r0 = rng.uniform(dr * _FW_BEAT_FLASH[0], dr * _FW_BEAT_FLASH[1], k) \`:*

a beat rocket's burst opens already spread a little -- the
flash of the break -- so it lands on the beat instead of
blooming out of one dot over the frames after it

*Line 1242, above `st["svy"][slots] = -np.sin(ang) * spd`:*

Isotropic, because a shell bursts as a sphere and only gravity
is allowed to make it anything else.

The vertical component used to be halved, which reads as an
aspect correction and is not one: a terminal cell is twice as
tall as it is wide, and braille puts four dot rows and two dot
columns in it, so a dot is already square and needs no
correction at all. Halving it a second time made every burst an
ellipse — measured at 2.4 to 3.6 times wider than tall across
the energy range, which is what a firework looks like if you
sit on it.

*Line 1262, above `salive = st["sy"] >= 0.0`:*

stage 3: sparks fall under their own gravity and fade over their own life

*Line 1278, above `for k in range(1, 5):`:*

a real exhaust trail, not one dot: the rocket is the only thing on
screen between bursts and a single lit cell reads as a stuck pixel

## `(module)`

*Line 1320, end of block:*

Gray-Scott runs on its own fixed lattice and is upsampled to whatever the
terminal is, the same split ``Maelstrom`` uses for its fluid grid. The
reaction's feature size is set by the diffusion constants, not by the
window, so letting the lattice track the terminal would change the size of
the spots every time the window was resized.

## `dune`

Height that accumulates, not a level that's redrawn.

Every other mode in this group is stateless with respect to loudness —
read the current level, draw it. This is the only one where the picture
is a running sum: sand rains in proportional to each band, a column's
pile only grows, and it takes a genuine collapse — height crossing a
threshold — to bring it back down, spilling into its neighbours the way
a real sandpile does. A loud passage can still trigger a chain of
collapses over the following frames even after the level drops, because
the state that decides that is height, not the current spectrum.

*Line 1377, above `depth = (rows - tops[None, :]).astype(np.float32)`:*

grit texture: threshold noise against depth-into-the-pile rather than a
solid fill, so it reads as packed grains and not a filled bar chart.
Seeded with a constant, not ``ctx.frame`` — packed sand doesn't
rearrange its own grains every 1/60th of a second. With ``ctx.frame``
this was measured shimmering ~40 cells a frame even under near-silent
audio with the pile height barely moving; a fixed seed means only
``tops`` crossing a grain boundary changes what's lit.

*Line 1385, above `sand = ctx.scratch("dune_grain", lambda: noise((dr, dc), 0))`:*

The seed is constant, so the hash is too — it was being recomputed over
320,000 cells every frame to produce the same field. Scratch.

## `_blob_offsets`

A soft round stamp, as (dy, dx, weight). Braille dots are ~square.

## `(module)`

*Line 1410, above `_MURM_BLOB = _blob_offsets(2.5)`:*

One bird's deposit into the density field. Small on purpose: the mass has
to come from birds overlapping each other, not from each bird being big.

## `_murmuration_state`

*Line 1417, above `n = int(np.clip(dc * 0.55, 150, _MURM_CAP))`:*

Enough birds that overlapping blobs actually make a mass. At the old
floor of 90 an 80x24 terminal got a scatter of separate specks, because
the flock is drawn as density and 90 agents cannot be dense.

*Line 1433, above `"box": (0, dr, 0, dc),`:*

last frame's density bounding box, so only that region needs clearing

## `murmuration`

Real boid flocking — separation, alignment, cohesion — not a projectile system.

Every other particle mode here tracks agents that ignore each other
(sparks, bubbles, sand grains) or a field with no individual agents at
all. This is the only one where each agent's motion depends on where its
*neighbours* are: steer away from whoever's too close, match the local
average heading, drift toward the local centre of mass. That needs an
every-agent-to-every-agent distance check, which sounds like it should be
the expensive part of this mode — it isn't. At the ~200-agent cap that's
a ~200x200 pairwise distance matrix, on the order of 40,000 floats,
computed with plain numpy broadcasting and one matmul per rule for the
neighbour-average reductions (``mask @ vx`` sums velocity over exactly
the masked neighbours per agent in one BLAS call). That's a rounding
error next to the 320,000-cell dot grid every mode in this file already
processes every frame — measured well under a millisecond of the total.

Distances use the same x_scale aspect correction ``_polar`` computes for
the whole dot grid (dot cells aren't square), just applied locally here
instead of over a cached full-grid array, so the perception radius reads
as circular and not squashed sideways.

Audio drives real dynamics, not just brightness — this isn't one of the
lofi modes. What the spectrum plays is the flock's *size and shape*: bass
stiffens the centroid spring and shrinks the birds' comfort spacing, so
the whole thing contracts into a dense ball; treble drives separation and
speed and blows it back open into a churning sheet. On top of that, bass
adds a wind force in a slowly rotating direction (``ctx.t * constant``,
the safe half of the pattern ``Tunnel``'s docstring warns about), treble
adds per-agent jitter (genuinely random every frame on purpose — this is
stochastic forcing on the physics, not a texture that should hold still
like ``Dune``'s grain), and a hard bass onset gives the whole flock an
outward kick from its own centroid. Nothing scripts the flock back
together afterward — cohesion is already pulling every agent toward its
neighbours every frame, so it reforms because that's what the same three
rules that hold it together always do.

It is drawn as a *density field*, not as bodies. Each bird deposits a soft
blob into one shared buffer and the buffer is dithered against fixed
grain; nothing on screen corresponds to one agent. A real murmuration
reads as mass — you see the shape of the whole thing and only pick out
individuals at the thin edge — and giving each agent a bright head and a
tapering trail instead made two hundred tadpoles.

*Line 1495, above `hit = (`:*

The scatter has to stay an *event*, and that is a different requirement
from "was there a beat". The analyser answers the second one now, so
this only has to answer the first: the centroid spring needs about a
second to haul the flock back in, so scattering on every kick leaves it
permanently blown out against the walls, and a flock that is always
scattered is indistinguishable from one that never scatters.

So: a real onset, hard enough to be worth reacting to, and not too soon
after the last one. What this replaces was a pair of envelopes over the
bass band differenced against a 0.22 threshold — a hand-rolled onset
detector that fired on the track getting louder as readily as on a drum,
and needed a 2.2 s refractory to be usable at all.

*Line 1513, above `x_scale = dr / dc`:*

The domain is bounded, not periodic. Wrapping positions is the obvious
thing to do and it was wrong twice over: the pairwise deltas did not
wrap with them, so a pair either side of the seam measured a full width
apart and cohesion tore apart any flock that touched an edge — and once
that was fixed the flock would sit *across* the seam, drawn as two
halves glued to opposite edges, because nothing on a terminal tells the
viewer the screen is a torus. Soft walls keep it one readable mass.

*Line 1526, above `r_perc = min(dr, dc) * 0.22`:*

Perception has to be wide enough that a bird actually has neighbours;
too tight and cohesion never binds, so the "flock" is just a scatter of
independent particles obeying rules against an empty neighbourhood.

*Line 1530, above `r_sep = r_perc * (0.34 - 0.12 * bass)`:*

Comfort spacing. Bass shrinks it as well as stiffening the spring below:
a flock contracts because the birds tolerate being closer, not only
because something outside is squeezing them.

*Line 1543, above `coh_x = -(nf * raw_dx).sum(axis=1) / cnt_safe`:*

Cohesion from *relative* offsets, not an absolute centre of mass: on a
wrapped grid the mean of raw coordinates is not a position the flock is
anywhere near. ``raw_dx[i, j]`` is already the wrapped i->j delta, so
the pull toward the neighbourhood is just its negated mean.

*Line 1550, above `sf = sep_m.astype(np.float64)`:*

Separation with a real distance falloff. This used to be a mean of pure
*unit* offsets, which is purely directional: it says which way to go but
not how badly, so inside a uniformly compressed cloud the unit vectors
cancel and there is no force left resisting the squeeze. The flock had
no spacing floor at all and cohesion crushed it to a blob a tenth of the
screen wide. Weighting each push by ``r_sep/d - 1`` makes it zero at the
comfort distance and steep below it, so the flock has a size set by how
many birds are in it.
Separation as a *sum* of distance-weighted pushes, which is what gives
the flock a size. It used to be a mean of pure unit offsets, and that is
doubly toothless: unit offsets carry no "how badly", and averaging them
divides by neighbour count, so the term gets *weaker* exactly as the
flock gets denser. Interior pushes cancel by symmetry either way — that
part is correct, it is how a fluid works — but with a sum the birds on
the boundary feel an outward force proportional to the density behind
them, which is the pressure that balances cohesion. Without it there is
no equilibrium radius at all and the flock crushes to a dot.

*Line 1573, above `scale = float(min(dr, dc))`:*

The two rules that fight each other are what the music drives, so the
flock's *shape* tracks the spectrum: bass tightens cohesion into a
dense ball, treble drives separation and blows it out into a scattered
cloud. Previously the audio only pushed the flock around as a whole
(wind) and jittered it, which moved the birds without ever changing
what the flock looked like.
Both steering terms are normalised to roughly unit vectors before their
gains are applied, because they are not natively on the same scale:
``sep_*`` is a sum of unit offsets (magnitude ~1) while ``coh_*`` is an
average *displacement* and runs to the perception radius, ~17 dots
here. Applying comparable-looking gains to those directly makes
cohesion about seventeen times the stronger rule, and the flock
collapses to a single point and stays there.

*Line 1589, above `sep_gain = (0.80 + treble * 0.60) * scale`:*

Separation sets *spacing inside* the flock; it is not the thing that
makes treble read. Driving it hard (it used to reach 2.8x scale) simply
overpowers cohesion and the flock stops being a flock — every bird ends
up an isolated agent obeying rules against an empty neighbourhood, which
is the scattered-dots picture this mode had. Treble goes into speed and
churn below instead, where an agitated flock actually shows it.

*Line 1599, above `gcx, gcy = float(x.mean()), float(y.mean())`:*

Global cohesion toward the flock's own centroid, on top of the local
rule. Local cohesion only reaches one perception radius, so as soon as
the flock grows past that it fragments into unconnected sub-clusters and
the sub-clusters drift apart for good — there is no force left that can
find them again. This is the term that keeps it one readable mass, and
it is a spring, so bass tightening it makes the whole flock contract.
The spring constant is what the bass actually plays: slack, and the
flock spreads into a loose sheet that separation alone shapes; stiff,
and it contracts into a dense ball. That swing is the mode's whole
reaction, so the range has to be wide — a narrow one just moves a
constant-looking blob around the screen.

*Line 1611, above `pull = 1.00 + 1.30 * bass`:*

Sizing note, because the numbers are not arbitrary: at the flock's edge
the outward separation force (max ``sep_gain``) balances the inward
spring (``pull`` x radius), so the flock settles at a radius of about
``sep_gain / pull`` dots. At 80x24 (96 dot rows) that is a ~33-dot mass
when nothing is playing, ~14 dots under heavy bass, and ~57 dots when
treble drives separation and blows it open — a real change of shape at
every end, with a flock still on screen at all of them. A slacker spring
than this does not read as "spread out", it reads as dissolved.

*Line 1623, above `wind_ang = st["wind_dir"] + ctx.t * 0.32`:*

The wind veers a full turn every ~20s. At the original 0.05 rad/s it
took two minutes to come round, which is long enough that it acts as a
steady push: the flock rides it into a wall and sits there balanced
against the boundary force for most of a track.

*Line 1632, above `ax += ((dc - 1) * 0.5 - x) * 0.35`:*

a weak pull toward mid-screen so the flock stays where it can be seen

*Line 1640, above `margin = min(dr, dc) * 0.16`:*

soft walls: a smooth inward push that starts a margin in from each edge

*Line 1677, above `field = ctx.scratch("murm_field", lambda: np.zeros((dr, dc), dtype=np.float32))`:*

Density, not bodies. Drawing each bird as a bright cross with a
tapering three-step trail behind it gives every agent a head and a tail,
and two hundred of those read as a field of tadpoles rather than as a
flock. A real murmuration reads as *mass*: you see the shape of the
whole thing and only pick out individuals at the thin edge. So every
bird deposits a soft round blob into one shared field and the field is
what gets drawn — overlap is what makes the middle solid.
Everything below only ever touches the flock's bounding box. The field
is exactly zero outside it, and at 400x100 a full-grid pass is 320k
cells — three or four of those cost more than the entire n-squared
flocking simulation does. The buffer is kept in scratch and only the
previous frame's box is cleared, so the cost tracks the flock's size
rather than the terminal's.

*Line 1704, above `box = field[y0:y1, x0:x1]`:*

Saturating rather than clipped: one bird alone is faint, a pile of them
goes solid, and there is no flat ceiling where a dense core stops
getting denser and the interior structure disappears.

*Line 1711, above `thr = ctx.scratch(`:*

Dithering against a *fixed* noise field, so the edge of the mass breaks
up into individual dots on its own. The threshold field is per-size and
never regenerated: the grain has to belong to the screen, not to the
frame, or the whole flock boils (invariant: animated randomness is
almost always wrong).

## Bounded and sorted (2026-11-05)

- **Pulse, Radial**: nothing past the widest radius (plus Pulse's 4-dot halo) can light, so the
  blob and the spokes are worked out in that radius's bounding box (`pulse_span`, `radial_span`:
  each row's and column's nearest dot, per size). Pulse's rim mean on a new wave still reads the
  full grid. Pulse 8.5 -> 3.3 ms, Radial 5.0 -> 2.1.
- **Sonar**: past `_SONAR_NEAR` dots the beam is under `_SONAR_SLICE` of a turn wide. Dots are
  sorted by angle once (`_sonar_sort`); a frame tests the near dots and the ones in the slice.
  7.4 -> 2.7 ms.
- **Arcs**: the angular scale is 0.55..1, so the angle is looked up only where the rings give
  more than 0.06. 4.8 -> 3.3 ms.
All bit-identical to before (goldens unchanged).


## The particles family on the hits (2026-11-07)

`hit_cols` (`_shared`) gives a left-to-right spectrum each column's hit light, softened over a
sixteenth of the width. Scatter: sparkle density x (1 + 0.9 x it). Flame: the level + 0.22 x it,
so the flames in a hit's band leap. Dune: no hit sand (see below). Pulse: the blob x (1 + 0.15 x kick), its halo x (1 + 1.2 x
snare/hat). Arcs: a hit pushes its band's ring by 0.25 x its light. Bubbles: a kick blows 2-5
new bubbles, a snare or hat pops the two highest early. Radial: the span x (1 + 0.15 x kick).
Sonar: a kick lengthens the echoes' fade by up to 0.6 s. Orbit: a bassline whirls the orbits
(+1.5 x its light on the precession). Fireworks and Murmuration launch and scatter on
`ctx.onsets`, which now carries the big hits. All add zero without hits: the goldens stand.

## Dune stays incremental (2026-11-07)

Dune is the one mode whose picture is a running sum: sand rains in by each band's level squared,
a pile only grows, and only crossing 1.0 brings it down to 0.55, spilling into its neighbours. The
hits rework added 0.05 x (0.5 + strength) of sand per fresh hit. Measured on the acid track through
the Android engine, 30 s: with it, 23.7 collapses a second and every pile full within 5 s, so it read
as a meter bouncing like Ladder; without it (hits still lifting the bands), 0 collapses and the mean
height climbing 0.14 -> 0.29 over the 30 s. Taken out. A wind that eroded the piles was tried the
same day and rejected: the user wants Dune to only grow.

## On the GPU (2026-11-25)

Radial (`radial_gpu`) and Arcs (`_arcs_advance` keeps the peaks; `arcs_gpu`), 81 floats each.
`RADIAL_FS` and `ARCS_FS` blend between bands where the terminal steps through 512 angles and a
512-step ring table. Pictures unchanged. `tests/test_polar_gpu.py`.
