# `spektr_audio/modes/field_dither.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `dither`

The spectrum as a continuous two-dimensional field, thresholded to one
bit by an ordered dither — so the whole frame is one textured surface,
not a row of bars.

The field is the sum of eight directional plane waves, one per band, at
angles spreading around the circle. Each wave's amplitude is that band's
level, so the *shape* of the spectrum steers the texture: heavy bass
swells the low-frequency waves into broad slow undulations while the
high bands draw fine grain on top, and the sum is normalized by the band
total so the mix rotates with the music instead of saturating. The
wavelengths run from a twentieth of the width up to a quarter of it, so
every braille cell sees a different slice of the wave mix and the
cross-hatch pattern varies across the frame instead of repeating. The
level drives two scalars — a baseline lift and the texture depth — so a
louder signal reads as a denser, deeper field and a quiet one as a flat,
even grey.

The one piece of state is a slow drift phase integrated through ``ctx.dt``,
which rides a single low-frequency swell across the field so the crosshatch
does not look like a frozen print and a quiet passage still has something
to do. It is lighting, not subject: the pattern itself is a pure function
of the spectrum. This docstring claimed the opposite — no clock, no state,
a frozen spectrum giving a frozen frame — for as long as the drift has
existed.

The threshold is an s x s Bayer matrix tiled by *absolute* dot position
on both axes. The tile alignment is what makes this a texture rather
than stripes: because the threshold varies with the column inside every
row, a row whose field is uniform still breaks into the cross-hatch
pattern of the matrix, and because the field varies along x as well as
y, no row ever resolves to a single solid line. Wherever the field is
near the threshold the matrix turns the gradient into structured dots
and wedges — the ordered-dither effect — and the density of the pattern
stands in for the field's value: a grey-scale rendering of a surface
that is only ever lit or unlit.

One guard on top of that: a row whose field rides high across its whole
width would saturate every dot. Each row's maximum threshold is known,
so the top threshold cell of any such row is forced dark — a uniformly
solid row becomes structurally impossible without dimming anything
else, and the baseline keeps every row lit somewhere.

There is deliberately no left-right mirroring here. A mirror line
through the centre is exactly the seam the eye locks onto, splitting
one surface into two panels; a dithered field should read as a single
continuous skin, and the absolute tiling keeps it that way across the
whole frame.

Colour walks the ramp by the lit density of each cell, so brighter
patches of the texture sit higher in the ramp.

## `dither.grid`

*Line 75, above `x = (np.arange(dc, dtype=np.float32) - np.float32((dc - 1) / 2.0)) / np.float32(max(dc - 1`:*

Eight directional plane waves, one per band. Band q runs at angle
pi*q/8; its wavelength goes from a twentieth of the width (fine
grain, high bands) up to a quarter of the width (broad swells,
low bands), scaled to the terminal so the texture keeps its
structure at any size.

*Line 86, above `kq = np.float32(1.4 + 5.2 * (q / 7.0))`:*

Cycles across the field, not a fraction of the dot count.

This read ``dc * (0.06 + 0.28 * q/7)``, which at a 400x100
terminal is 48 cycles for the lowest band and 272 for the
highest -- three dots per cycle. Nothing at that frequency is
visible as structure; it is the speckle failure recorded in
Plasma's docstring, and it is why the mode read as static.
The comment above it described the intent correctly ("a
twentieth of the width up to a quarter") and the arithmetic
did something else entirely.

Three to seventeen cycles is broad swells for the bass through
fine grain for the treble, all of it coarse enough to see, and
it is resolution-independent because x and y are normalised.

*Line 103, above `ph.append(np.sin(wx * x[None, :] + wy * y[:, None]).astype(np.float32))`:*

Stored already evaluated. The wave's geometry depends only on
the grid, so sin() of it is a constant for the whole life of
this size — but it was being recomputed every frame, eight
times over the dot grid. At 400x100 that is 2.56 million
transcendentals a frame and it was most of the mode's cost.
Only the band weights change, so the per-frame work is a
weighted sum of fixed fields, with no sin() in it at all.

*Line 111, above `s = 8 if (dr >= 16 and dc >= 16) else 4`:*

The ordered-dither threshold: an s x s Bayer matrix (the standard
recursion, normalized to [0, 1)) tiled by ABSOLUTE dot position on
both axes, so the cross-hatch runs continuously across the whole
grid instead of restarting at each row or folding at the centre.

*Line 123, above `driftx = (np.arange(dc, dtype=np.float32) / np.float32(max(dc - 1, 1)))[None, :] * np.floa`:*

One contiguous (8, dr, dc) block so the per-frame combine is a
single tensordot rather than eight separate multiply-adds each
walking the whole grid.

## `dither`

*Line 133, above `prof = resample_bands(ctx.bands, dc).astype(np.float32)`:*

The field is the spectrum's own silhouette, not a wave interference
pattern.

This mode used to sum eight directional plane waves. That produced a
texture, and the texture was the problem: an interference field is what
Plasma, Chladni and Maelstrom already draw, so dithering one only
changed how it was shaded, not what it was. A halftone is a printing
technique, and a printing technique needs a subject.

The subject here is the spectrum, drawn the way a newspaper would print
it: the band profile as a filled silhouette, given a vertical tone ramp
so it is dense along the floor and thins toward its own upper edge, and
then thresholded to pure black and white. What survives is a picture of
the spectrum made entirely of crosshatch, which nothing else in the set
does.

*Line 149, above `prof = (prof + np.roll(prof, 1) + np.roll(prof, -1)) * np.float32(1.0 / 3.0)`:*

A little horizontal smoothing so band boundaries do not read as steps;
the halftone exaggerates any hard vertical edge into a visible seam.

*Line 154, above `edge = np.clip((prof[None, :] * np.float32(1.05) - v) * np.float32(6.0), 0.0, 1.0)`:*

Height above the floor, in the same 0..1 units as the profile. Soft
rather than a hard cut, so the top edge of the silhouette dissolves
into dots instead of terminating in a line -- that dissolve is the
halftone's signature and the reason the edge reads as tone.

*Line 160, above `shade = np.float32(0.30) + np.float32(0.62) * (np.float32(1.0) - v)`:*

Tone inside the silhouette: densest at the floor, lighter toward the
top, so the fill carries a gradient for the dither to resolve rather
than being one flat grey.

*Line 165, above `ph = ctx.scratch("dither_drift", lambda: {"v": 0.0})`:*

A slow drift keeps the crosshatch from looking like a frozen print, and
gives quiet passages something to do. Integrated through ctx.dt, and
the wave that carries it is a single low-frequency swell rather than a
field of them -- it is lighting, not subject.

*Line 175, above `hot = field.max(axis=1) > g["th_rowmax"]`:*

guard: a row whose field stays above its own row-max threshold would
saturate every dot. The top threshold cell of such a row is forced
dark, which makes a uniformly solid row structurally impossible
without dimming anything else.

*Line 185, above `col = cell_mean(np.clip(field, 0.0, 1.0))`:*

Colour follows the underlying field, not the dithered result.

Reading it off the lit dots looks equivalent and is not, for two
reasons. Visually, the dither pattern is already carrying the texture;
colouring by lit density paints per-cell noise on top of it and fights
the halftone the mode exists to draw. And structurally it is the worst
possible input to the strip builder: neighbouring cells almost never
agree, so run-length encoding finds no runs and emits a segment per
cell. Measured at 400x100 that was 24.61 ms in make_strips alone,
against 15.79 ms to build the frame -- the mode was over the 16.7 ms
budget almost entirely on colour it did not need.

Sampling the smooth field instead gives neighbours the same ramp index
over stretches, which is what run-length encoding is for.
Quantised to a few buckets before ramping, the same lesson Chladni's
docstring records. The field is a sum of eight waves, so even sampled
smoothly it crosses ramp buckets almost every cell, and neighbours that
never agree are neighbours run-length encoding cannot merge. Eight
levels is invisible against a one-bit texture -- the dither is already
doing the shading -- and collapses the segment count enough to bring
make_strips from 15.4 ms back to something ordinary.
