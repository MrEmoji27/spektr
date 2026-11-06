# `spektr_audio/modes/scope.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

Waveform modes, drawn with braille sub-cells.

``Wave`` was one of the two modes still written as nested Python loops over
every braille dot — 15 ms per frame at 200x50, against ~1 ms for the numpy
modes. The line-fill is expressed here as a single broadcast comparison
instead, which is the same maths with none of the interpreter overhead.

*Line 18, above `_WAVE_SPAN_S = 0.085`:*

How many seconds of audio ``ctx.wave`` spans.

The analyser downsamples its mid FFT window — 4096 samples, whatever the
rate — to WAVE_POINTS, so this is 85 ms at 48 kHz and 93 ms at 44.1 kHz.
ECG needs it to work out how much of the buffer is genuinely new since the
last column it committed.

It read 0.043 for a long time, left over from the 2048-sample FFT the
analyser used before the split into bass and mid windows. Exactly half, so
every column reduced twice the audio it should have and the trace came out
flatter than the signal. Not exact across rates, and it does not need to
be: the result is clipped to the buffer either way.

## `_stereo_mix`

Mono mix of a stereo buffer; ``None`` when the buffer is empty.

The two channels of a ``(N, 2)`` buffer average to one trace; a 1-D buffer
is its own trace — a mono signal handed to a stereo slot is rendered rather
than dropped, and ``None`` sends callers to their mono fallback.

## `_stereo_channels`

The two channels of a stereo buffer; ``None`` when the buffer is empty.

A 1-D buffer becomes two identical channels, which is the same mono
treatment :func:`_stereo_mix` gives the mean-based scopes — one trace
renders as its own L/R pair instead of crashing the axis indexing.

## `_trace_dots`

Sample a signal across the width and fill between consecutive points.

Filling between ``y[x-1]`` and ``y[x]`` is what stops a fast waveform from
breaking into disconnected specks — without it, a steep edge only lights
one dot per column.

## `_scope`

A real oscilloscope, with edge triggering.

Two modes share this body. ``octant=False`` is the original: the trace
is a chain of separated braille dots, which is exactly what a trace
should not read as — a fast edge looks like stipple between two columns.
``octant=True`` packs the identical dot set into Unicode 16 octant
glyphs, block mosaic at the same 4x2 resolution, so the fill between
consecutive sample points becomes a continuous stroke. Nothing else
differs — same trigger, same window, same colour. See
:func:`render.pack_octant_bits`.

The trace is a shape against empty space, so the foreground is the only
colour either version sets: an octant cell is opaque once it is given a
background index, and the space around the waveform has to stay the
terminal's own.

Plain waveform display slides sideways because each frame starts at an
arbitrary phase. Locking onto a rising zero crossing near the middle of the
buffer makes a steady tone sit still, which is the whole point of a scope.

*Line 129, above `start = int(rising[np.argmin(np.abs(rising - span // 2))])`:*

the crossing nearest the middle of the search window is the most
stable choice frame to frame

## `scope_fine`

Scope on octant cells.

Separate mode rather than a switch on the original, for the same reason
Kaleidoscope (o) is: octants are Unicode 16 and an older terminal or
font draws a grid of tofu, which is a thing to opt into rather than to
discover when a mode you liked stops working.

## `_ecg`

The waveform as history rather than as a snapshot.

Two modes share this body. ``octant=False`` is the original: the trace
is a chain of separated braille dots. ``octant=True`` packs the
identical dot set into Unicode 16 octant glyphs, block mosaic at the
same 4x2 resolution, so the filled band between each column's minimum
and maximum reads as a continuous stroke. Nothing else differs — same
scroll clock, same peak-preserving decimation, same age colouring. See
:func:`render.pack_octant_bits`.

Like Scope, the trace is a shape against empty space, so the foreground
is the only colour either version sets — a background index would paint
the whole cell opaque and the space around the trace has to stay the
terminal's own.

``Spectro`` scrolls the *spectrum*; nothing scrolled the raw signal. The
buffer holds one value per dot column and shifts left by however many
columns the elapsed time is worth, so the scroll speed is in columns per
second and does not change with the frame rate.

New columns are decimated peak-preserving — the largest-magnitude sample in
each block rather than one sampled sample. A transient that lands between
two sample points still shows up, which is the whole difference between a
trace that looks like a heartbeat and one that looks like noise.

*Line 191, above `hist = ctx.scratch(`:*

The history and the scroll accumulator are the mode's mutable state,
and each version keeps its own: sharing one would make the two modes
advance each other's clock, so every frame would come out "different"
for no reason.

*Line 203, above `acc = ctx.scratch(`:*

~55% of the width per second, so a full sweep takes just under two
seconds at any terminal size.

The fractional remainder is carried in scratch rather than rounded away
each frame. Rounding made the scroll rate wrong in two different
directions depending on how ``dc * 0.55 * dt`` landed: at a narrow
terminal it quantised to alternating 1- and 2-column steps, so the trace
advanced at two visibly different speeds from one frame to the next, and
the old ``max(1, ...)`` floor forced a whole column even when the frame
was worth a fraction of one — measured at +74% too fast at 60 columns and
120 fps, against -13% too slow at 60 fps. Accumulating instead lets a
frame legitimately advance zero columns, which is what keeps the average
exact at any width and frame rate.

*Line 226, above `span = acc["elapsed"]`:*

Only the newest slice of the buffer is new: the analyser publishes an
85 ms window and the render loop reads it every ~17 ms, so consuming
the whole thing every frame would smear each column across the same
five frames of audio and flatten the trace. Take the tail worth the
time actually elapsed since the last committed column — not this one
frame's dt, which would silently drop the audio from any frame that
advanced zero columns.

*Line 252, above `centre = (dr - 1) / 2.0`:*

Filled between the per-column minimum and maximum rather than drawn as a
single line. That is how every audio editor draws a waveform, and it is
the only honest way to show a signal whose period is shorter than one
column — a line would alias into a staircase.

*Line 262, above `filled = int(acc["filled"])`:*

Columns the trace has not reached yet draw nothing at all.

The buffer starts as zeros and zero is the centre line, so an unwritten
column drew a dot exactly halfway up — and a screen's worth of them drew
a hard horizontal rule across the middle of the mode. It reads as a
feature of the display rather than as an absence of data, and it is
visible every time the mode is selected, every resize, and for the whole
of any silence, which is precisely when there is nothing else to look at.

*Line 274, above `age = (np.arange(dc, dtype=np.float64) / max(1, dc - 1)) ** 2`:*

colour by age: the leading edge is hot and the tail cools behind it,
which is what makes the direction of travel readable

## `ecg_fine`

ECG on octant cells.

Separate mode rather than a switch on the original, for the same reason
Kaleidoscope (o) is: octants are Unicode 16 and an older terminal or
font draws a grid of tofu, which is a thing to opt into rather than to
discover when a mode you liked stops working. The two versions also keep
separate scroll buffers in scratch, so switching between them never
advances the other's history.

## `strings`

One vertical string per band, standing-wave bowed from its rest line.

Drawn by scattering one dot per row per string rather than masking the
whole dot grid: the shape is a function of the row, so the work is
``rows x strings`` (a few thousand cells) instead of ``rows x cols``
(a hundred thousand). Odd-numbered strings vibrate in their second mode,
which keeps a wall of them from moving as one block.

*Line 323, above `shape = np.sin(np.pi * y[:, None] * harmonic[None, :])`:*

nodes at both ends, so the string is pinned top and bottom

*Line 338, above `heat[rows, x] = np.clip(np.abs(disp) / max(spacing * 0.42, 1e-6), 0.06, 1.0)`:*

brightest where the string is furthest from rest — the bow, effectively

*Line 341, above `fat = np.abs(disp) > spacing * 0.16`:*

a second dot on the leading side while a string is really swinging, so a
loud string reads as a thick blurred line rather than a hairline

## `helix`

A corkscrew, not a flat trace.

``Gonio`` plots L against R as a static Lissajous shape and ``Strings``
plucks one line per band; this is the only stereo mode with actual
rotation — two sine strands spinning around a shared axis, one per
channel, with a pseudo-3D depth cue (the strand curling away dims)
instead of a flat line. The strands' phase offset is a real measurement,
not a fixed 90°: it's the Pearson correlation between L and R turned into
an angle — 0 when the channels are identical, which correctly collapses
the two strands onto one, through pi when they're fully inverted, which
is as far apart as the strands ever swing.

*Line 405, on `depth = (np.cos(t) + 1.0) * 0.5`:*

0 = curling away, 1 = facing the viewer

## `goniometer`

Lissajous of L against R, rotated 45° so mono collapses to a vertical
line and out-of-phase content spreads horizontally.

Keeps a decaying intensity field between frames, which is what gives a real
phosphor scope its look — and is only possible because the whole grid is a
numpy array we can multiply in one go.

*Line 433, above `field = ctx.scratch("gonio", lambda: np.zeros((dr, dc), dtype=np.float32))`:*

scratch is keyed on (w, h) and the dot grid is derived from those, so the
buffer can never be the wrong shape — no defensive re-check needed

*Line 437, above `field *= float(np.exp(-ctx.dt / 0.14))`:*

decay is dt-correct, so the trail length doesn't change with frame rate

*Line 448, above `r = min(cx, cy) * 0.95`:*

One radius for both axes, so the display is actually circular.

The comment here used to claim a squash and there was none: both axes
were scaled by their own half-extent, which draws the trace into
whatever rectangle the terminal happens to be. Measured, a fully
uncorrelated pair came out 684 x 344 dots at 400x100 — a 2:1 ellipse.

That is not cosmetic on this mode. A goniometer is read by its
geometry: a circle means uncorrelated, a 45-degree line means mono,
a vertical one means out of phase. Stretched 2:1, mono drew at 27
degrees and every phase judgement off the display was wrong.

A braille dot is square — cells are about twice as tall as wide and
hold 2x4 dots — so equal radii in dots really is a circle on screen.
``polar_grid`` normalises the same way for the same reason.

## Gonio's ink is per second (2026-11-06)

The trail faded by the clock (`exp(-dt / 0.14)`) but took a fixed 0.6 of ink a frame, so its
brightness followed the frame rate: against 60 fps, 26% dimmer at 30 and 25% brighter at 120.
Eco auto (the default since 0.7.0) drops to 45 or 30 under load, so this showed. Ink is now
`0.6 * min(3, dt * 60)`: at 60 fps the factor is exactly 1.0 and the picture is 0.6.0's to the
bit (checked on mono, anti-phase, wide and mixed input, octant and quadrant).

How much the brightness moved depends on the sound, because the trail saturates. The numbers
above (26% and 25%, and "within 8%" after the fix) came from the first session and its input was
not kept. Measured again on 2026-11-07, a 110 Hz stereo sine with noise, mean brightness of the lit
dots against 60 fps: before, 7% dimmer at 30 and 5% brighter at 120; after, 3% and 1%. The lit
area still moves (-11% at 30 fps): fewer frames take fewer windows of samples, which is the
sampling, not the ink.

The full-field clip went too: decay keeps the field in [0, 1], so only the dots just inked can
pass 1, and only they are clipped. Same output, about 15 µs less a frame at 200x50.

Gonio Beat (`gonio_beat.py`) is this scope hit by every hit the hit detector hears.


## Every hit (2026-11-07)

Helix: a kick widens both strands by 0.30 x its light, a bass note pushes the spin on
(`surge`, 3.5 rad a second at full light), a change jumps half a turn, snares and hats brighten
the strands by up to half. Gonio: the kick throws the trace out by 15%, every band's light inks it
up to 20% brighter each. Without hits both are exactly as before (the multipliers are 1.0).


## The scope family on the hits (2026-11-07)

- Wave, Scope: `_trace_hits` gives (gain, glow): the kick throws the trace 35% wider, snares and
  hats brighten it by half, a change by double for a quarter second. (1.0, 1.0) without hits.
- ECG: the big hits (`ctx.onsets`, react.py `BIG_HIT`) are written into the scrolling history as
  two-dot bright ticks (`ecg_marks`), a heart monitor's beats. The low band alone marked a quarter
  of the history on the user's acid track (the 303's bassline lands there too); the whole kick
  envelope lit nearly every column. With ticks on the big hits: 5.5 a second at 160 BPM, the old
  half of the history still dim (mean colour 19 against 15 without hits).
- Strings: each string is plucked by its own hit band (`hit_band_of`), `0.4 + 0.6 x strength`,
  ringing out over 0.25 s, added to its level.
