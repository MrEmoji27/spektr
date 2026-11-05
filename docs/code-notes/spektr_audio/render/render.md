# `spektr_audio/render/render.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

Grid primitives and the Strip pipeline.

Every render mode produces the same thing: a ``(h, w)`` array of Unicode
codepoints and a ``(h, w)`` array of ramp indices. This module turns that pair
into Textual ``Strip`` objects.

That uniformity is the point. The old design had each mode assemble a Rich
``Text`` by appending styled runs, which meant Textual re-rendered the whole
widget through the Rich console every frame — 2-4 ms at fullscreen regardless
of what was being drawn. Emitting Strips straight from ``render_line`` skips
the console pass entirely, and run-length encoding the colour indices means a
smooth field costs a handful of Segments per row instead of one per cell.

*Line 24, above `BRAILLE_BITS = np.array(`:*

braille dot -> bit, indexed [row][col] over the 4x2 cell

*Line 35, above `UPPER_HALF = ord("▀")`:*

The two-colour half-block: foreground paints the top half of the cell,
background the bottom. What every smooth field in the app is drawn with,
and what :func:`shade_cells` falls back to for a cell holding no edge.

*Line 47, end of block:*

── dot grid ─────────────────────────────────────────────────────────────────

## `pack_braille`

``(h*4, w*2)`` bool dot grid -> ``(h, w)`` braille codepoints.

Written as eight strided slices OR-ed together rather than the obvious
``reshape(h, 4, w, 2)`` followed by a two-axis reduction. Both touch the
same number of elements, but reducing across non-contiguous axes is
dramatically slower and builds a large temporary: at 240x60 this is 1.49 ms
the reshape way against 0.18 ms this way, and the dot-field modes call it
every frame. Output is bit-identical.

*Line 63, on `out = d[0::4, 0::2].astype(np.int32)`:*

0x01

*Line 64, on `out |= d[1::4, 0::2] << 1`:*

0x02

*Line 65, on `out |= d[2::4, 0::2] << 2`:*

0x04

*Line 66, on `out |= d[3::4, 0::2] << 6`:*

0x40

*Line 67, on `out |= d[0::4, 1::2] << 3`:*

0x08

*Line 68, on `out |= d[1::4, 1::2] << 4`:*

0x10

*Line 69, on `out |= d[2::4, 1::2] << 5`:*

0x20

*Line 70, on `out |= d[3::4, 1::2] << 7`:*

0x80

## `cell_max`

Reduce a dot-resolution float field to one value per text cell.

Same story as :func:`pack_braille` — seven pairwise maxima over strided
views beat one reduction over two non-contiguous axes by roughly 16x.

## `(module)`

*Line 105, end of block:*

── octant cells ─────────────────────────────────────────────────────────────

*Line 109, above `OCTANT_BITS = np.array(`:*

octant -> bit, indexed [row][col] over the 4x2 cell. Row-major, matching the
numbering Unicode uses in the character names:

     1 2
     3 4
     5 6
     7 8

Deliberately *not* the braille bit order — braille numbers its dots down the
left column then down the right, and reusing that table here silently
transposes the picture.

*Line 130, above `_OCTANT_ELSEWHERE = {`:*

The 26 patterns the octant block does not contain, because characters for
them already existed when it was encoded (Unicode 16). Everything else lives
contiguously in U+1CD00..U+1CDE5 in ascending mask order, which is what
:func:`_octant_lut` relies on.

The four single-subcell patterns are the ones worth pointing at: they are
*not* in the octant block at all but in the half-by-quarter set at U+1CEA0,
and U+1FBE6/U+1FBE7 — the middle-left and middle-right quarter blocks — were
added by Unicode 16 specifically so this set could be completed. Every entry
was checked against the real character names rather than derived by eye.

*Line 141, on `0b00000000: 0x0020,`:*

SPACE

*Line 142, on `0b00000001: 0x1CEA8,`:*

LEFT HALF UPPER ONE QUARTER BLOCK

*Line 143, on `0b00000010: 0x1CEAB,`:*

RIGHT HALF UPPER ONE QUARTER BLOCK

*Line 144, on `0b00000011: 0x1FB82,`:*

UPPER ONE QUARTER BLOCK

*Line 145, on `0b00000101: 0x2598,`:*

QUADRANT UPPER LEFT

*Line 146, on `0b00001010: 0x259D,`:*

QUADRANT UPPER RIGHT

*Line 147, on `0b00001111: 0x2580,`:*

UPPER HALF BLOCK

*Line 148, on `0b00010100: 0x1FBE6,`:*

MIDDLE LEFT ONE QUARTER BLOCK

*Line 149, on `0b00101000: 0x1FBE7,`:*

MIDDLE RIGHT ONE QUARTER BLOCK

*Line 150, on `0b00111111: 0x1FB85,`:*

UPPER THREE QUARTERS BLOCK

*Line 151, on `0b01000000: 0x1CEA3,`:*

LEFT HALF LOWER ONE QUARTER BLOCK

*Line 152, on `0b01010000: 0x2596,`:*

QUADRANT LOWER LEFT

*Line 153, on `0b01010101: 0x258C,`:*

LEFT HALF BLOCK

*Line 154, on `0b01011010: 0x259E,`:*

QUADRANT UPPER RIGHT AND LOWER LEFT

*Line 155, on `0b01011111: 0x259B,`:*

QUADRANT UPPER LEFT AND UPPER RIGHT AND LOWER LEFT

*Line 156, on `0b10000000: 0x1CEA0,`:*

RIGHT HALF LOWER ONE QUARTER BLOCK

*Line 157, on `0b10100000: 0x2597,`:*

QUADRANT LOWER RIGHT

*Line 158, on `0b10100101: 0x259A,`:*

QUADRANT UPPER LEFT AND LOWER RIGHT

*Line 159, on `0b10101010: 0x2590,`:*

RIGHT HALF BLOCK

*Line 160, on `0b10101111: 0x259C,`:*

QUADRANT UPPER LEFT AND UPPER RIGHT AND LOWER RIGHT

*Line 161, on `0b11000000: 0x2582,`:*

LOWER ONE QUARTER BLOCK

*Line 162, on `0b11110000: 0x2584,`:*

LOWER HALF BLOCK

*Line 163, on `0b11110101: 0x2599,`:*

QUADRANT UPPER LEFT AND LOWER LEFT AND LOWER RIGHT

*Line 164, on `0b11111010: 0x259F,`:*

QUADRANT UPPER RIGHT AND LOWER LEFT AND LOWER RIGHT

*Line 165, on `0b11111100: 0x2586,`:*

LOWER THREE QUARTERS BLOCK

*Line 166, on `0b11111111: 0x2588,`:*

FULL BLOCK

*Line 182, above `OCTANT_LUT = _octant_lut()`:*

mask -> codepoint, all 256. Built once; 230 octants plus the 26 above.

*Line 185, above `_OCTANT_WIDEN = {`:*

Eight patterns rendered as their nearest neighbour instead of exactly.

Of the 26 patterns held outside the octant block, eighteen are Block
Elements — quadrants, halves, quarters, the full block — which every
terminal font has had for decades. The other eight are not: the four
single-subcell patterns live in the Symbols for Legacy Computing
*Supplement* at U+1CEA0, and the middle quarters at U+1FBE6/U+1FBE7 were
added by Unicode 16 alongside the octants themselves. A font can ship the
whole octant block and still miss all eight, which is exactly what happens
in practice — and the patterns are not exotic: an isolated lit subcell is
what the *rim of any shape* is made of, so a mode like Valentine produces
them constantly while a continuous field like Kaleidoscope almost never
does. One mode looks perfect and the next is speckled with tofu.

Each one is widened to the nearest pattern that is either a Block Element
or inside the octant block: an isolated subcell grows to its quadrant, the
top row grows to the top half, a middle quarter picks up the subcell above
it, and three-quarters fills. Growing rather than dropping, so a lit
subcell is never silently erased — at a 4x4 pixel subcell the difference is
not visible, where a hole in an outline is.

Every substitution keeps its mirror partner's substitution its own mirror
(1 and 2 to the two upper quadrants, 64 and 128 to the two lower ones,
20 and 40 to left and right, 3 and 63 both self-mirrored). Kaleidoscope's
bilateral symmetry is a property of the glyphs, not just of the field, and
an asymmetric substitution table would break it.

*Line 212, on `0b00000001: 0b00000101,`:*

subcell 1      -> quadrant upper left

*Line 213, on `0b00000010: 0b00001010,`:*

subcell 2      -> quadrant upper right

*Line 214, on `0b00000011: 0b00001111,`:*

top row        -> upper half

*Line 215, on `0b00010100: 0b00010101,`:*

middle left    -> left column, rows 1-3

*Line 216, on `0b00101000: 0b00101010,`:*

middle right   -> right column, rows 1-3

*Line 217, on `0b00111111: 0b11111111,`:*

upper 3/4      -> full block

*Line 218, on `0b01000000: 0b01010000,`:*

subcell 7      -> quadrant lower left

*Line 219, on `0b10000000: 0b10100000,`:*

subcell 8      -> quadrant lower right

*Line 222, above `OCTANT_LUT_WIDE = OCTANT_LUT[[_OCTANT_WIDEN.get(m, m) for m in range(256)]]`:*

What the packers actually emit: :data:`OCTANT_LUT` with the eight patterns
above widened. Keep :data:`OCTANT_LUT` for anything that needs the exact
mapping — it is the one the character names verify against.

## `cell_hilo`

``(4h, 2w)`` dot field -> per-cell ``(lo, hi)``.

The two-colour companion to :func:`cell_max`: an octant cell carries a
background and a foreground, so it needs both ends of the cell's range
rather than one. Seven pairwise min/max over strided views, for the same
reason :func:`cell_max` is written that way.

## `(module)`

*Line 252, above `QUADRANT_LUT = np.array(`:*

mask -> codepoint over a 2x2 cell, bits row-major (1 = upper left).

All sixteen are Block Elements, which is the entire point: the quadrant set
is *complete* where the octant set is not, and it has been in every terminal
font for decades. Half the linear resolution of octants and twice that of
the half-block trick.

*Line 260, on `0x0020,`:*

....

*Line 261, on `0x2598,`:*

UL

*Line 262, on `0x259D,`:*

UR

*Line 263, on `0x2580,`:*

UL UR      upper half

*Line 264, on `0x2596,`:*

LL

*Line 265, on `0x258C,`:*

UL LL      left half

*Line 266, on `0x259E,`:*

UR LL

*Line 267, on `0x259B,`:*

UL UR LL

*Line 268, on `0x2597,`:*

LR

*Line 269, on `0x259A,`:*

UL LR

*Line 270, on `0x2590,`:*

UR LR      right half

*Line 271, on `0x259C,`:*

UL UR LR

*Line 272, on `0x2584,`:*

LL LR      lower half

*Line 273, on `0x2599,`:*

UL LL LR

*Line 274, on `0x259F,`:*

UR LL LR

*Line 275, on `0x2588,`:*

all        full block

*Line 280, above `QUADRANT_DITHER = np.array([[0.25, 0.25], [0.75, 0.75]], dtype=np.float32)`:*

Ordered thresholds down a 2x2 cell's two rows. Both columns equal, for the
mirror reason in :data:`OCTANT_DITHER`.

*Line 284, above `CELL_MODE = "octant"`:*

Which cell geometry the packers emit: ``"octant"`` (2x4 subcells, Unicode
16) or ``"quadrant"`` (2x2, Block Elements only).

There is no way to ask a terminal which it can draw — a missing glyph comes
back as a replacement box, not an error — so this is a setting, not a probe.
It lives here rather than in each mode because it is a property of the
*terminal*, and because a mode that has already built its field at subcell
resolution should not have to know: the packers reduce.

## `subcell_rows`

Subcell rows per text cell in the current mode: 4 octant, 2 quadrant.

A mode that builds its own field should ask, and build ``h * subcell_rows()``
rows. Building four and letting the packer reduce is correct but wasteful,
and the waste is the whole frame at a large terminal: Plasma's field is
1.28 million points at 800x200 with four rows a cell, and half of them are
averaged away again before anything is drawn.

## `_quadrant_subcells`

A ``(4h, 2w)`` subcell field reduced to the four quadrants of each cell.

Pairs of octant rows collapse by maximum rather than by mean: these fields
carry thin features — a nodal line, a trace, the rim of a shape — and a
mean loses a one-row-thick one to its neighbour, where a maximum keeps it
and only thickens it.

## `pack_octant_bits`

``(4h, 2w)`` bool subcell grid -> ``(h, w)`` octant codepoints.

The octant twin of :func:`pack_braille`, and the right one for a mode that
already knows which subcells are lit — a silhouette, an outline, a shape
with an inside and an outside. Same dot resolution as braille, drawn as
solid block mosaic rather than as separated dots, which is the difference
between a filled region reading as a surface and reading as stipple.

Colour it with a foreground alone and the unlit subcells stay the
terminal's background; give it a background index too and the cell becomes
opaque, which is what the two-colour modes want and what a shape drawn
against empty space does not.

*Line 374, above `f = lit.astype(np.float32)`:*

OR, not maximum: a subcell pair is lit if either half is, so a
one-row-thick outline survives the reduction as a thicker one rather
than vanishing.

## `(module)`

*Line 390, above `OCTANT_DITHER = np.array(`:*

Ordered threshold offsets over the 4x2 cell, in (0, 1).

A Bayer spread down the rows — neighbouring rows get thresholds far apart
in the sequence, which breaks an edge into a stipple instead of stepping it
a row at a time. Fixed relative to the cell rather than to the grid, so a
shape crossing the screen does not drag a crawling pattern behind it.

**The two columns are deliberately identical.** Mirroring a cell swaps its
subcell columns, so a matrix whose columns differ makes a symmetric field
come out asymmetric — measured, on the first version of this table, as
Kaleidoscope losing the bilateral symmetry that is the whole point of a
mirror tube. Equal columns are the only form that survives the mirror, and
the loss is nothing: a cell is four rows tall and two columns wide, so the
staircase worth breaking up is the vertical one.

## `shade_block_for`

How wide the colour pair should be, in ramp steps.

The pair spans ``block`` steps and the dither resolves ``subcells + 1``
positions inside it, so a level costs ``block / subcells`` ramp steps. The
whole point is to land *below* one — a block equal to the subcell count
reproduces the ramp's own granularity exactly and buys nothing, which is
the trap the first version fell into: 4 steps across 4 quadrant subcells
measured 1.00 steps a level, indistinguishable from not dithering.

Half the subcell count is the default, so a level is half a ramp step and
the field carries roughly twice what the palette can name.

Above that the strip builder starts to bind — colour costs per *run* and
runs scale with cells — so a very large grid trades back toward the coarse
end. It can afford to: the cells are smaller, so a step between two of
them subtends less.

*Line 429, on `if cells <= 56_000:`:*

up to about 400x140, a maximised window

*Line 431, on `if cells <= 200_000:`:*

up to about 800x250

## `shade_cells`

``(4h, 2w)`` field -> ``(codes, fg_index, bg_index)``, shaded not masked.

The other packers treat a cell's two colours as its extremes and the glyph
as a shape cut between them. That is right for an edge and wrong for a
gradient: a smooth field has no shape to cut, so thresholding it turns
colour precision into texture and the picture comes out *more* pixelated
than the half-block renderer it replaced. Plasma is the mode that shows it.

So each cell is sorted into one of two kinds, and the deciding question is
whether it holds an edge at all:

* **Flat** — the cell's range is under about a ramp step and a half. It is
  drawn exactly the way the half-block renderer drew it: ``▀``, the top
  half's mean as the foreground and the bottom half's as the background,
  both straight off the 64-step ramp with no snapping. There is no shape in
  the cell, so nothing is spent trying to describe one.
* **Edge** — the cell straddles a boundary. Now the glyph earns its keep:
  the subcells are cut against a single midpoint, so the mask is the shape
  the boundary makes and the boundary lands *inside* the cell instead of on
  its border. Four subcell rows instead of one is the whole reason these
  modes have octant variants.

Both mistakes on the way here were the same mistake — spending the glyph on
a cell with no shape in it — and both measured fine. Ordered dithering
every cell turned smooth fields into an all-over stipple; ordered dithering
only the edge cells turned Chladni's nodal lines into a halftone screen.
Neither survived being rasterised to pixels and looked at.

The field must be ``(h * subcell_rows(), w * 2)`` — four rows a cell in
octant mode, two in quadrant. A mode that builds its own field should ask
:func:`subcell_rows` rather than always building four, because in quadrant
mode half of those samples are averaged away again and at a large terminal
that half is most of the frame.

Returns palette indices directly rather than floats: the quantisation is
the point here, so doing it once inside is both cheaper and the only way
the two colours are guaranteed to land a single step apart.

*Line 496, above `edge = (hi - lo) * top >= np.float32(1.5)`:*

Where a cell holds no edge, do not dither it at all.

This is the correction to the first version, and the screenshot that
forced it showed why: a smooth field has an edge in almost no cells, so
thresholding every one of them covered the whole screen in a 1-bit
stipple. Dithering buys sub-cell *position*; a cell with nothing to
position gets texture in exchange for nothing, and the half-block
renderer it replaced — two exact colours, no pattern — was plainly
better there.

So a flat cell is drawn the half-block way: upper half foreground, lower
half background, straight from the means of its two halves. A cell that
does straddle an edge keeps the octant mask, which is where the extra
resolution was ever worth having. The two agree at the boundary because
a barely-flat cell's halves are nearly its extremes.
The *raw* range, not the snapped one: snapping forces a pair at least a
block wide, so testing that would call every cell an edge and take the
edge path for the whole screen — the bug this guard exists to undo.

*Line 516, above `mid = (lo + hi) * np.float32(0.5) * top`:*

An edge cell is *cut*, not stippled: every subcell is decided against one
midpoint, so the lit set is the shape the boundary actually makes.

This replaced an ordered (Bayer) threshold, and the pictures settled it.
A Bayer matrix scatters its thresholds deliberately — that is what turns
a coverage fraction into a tone — so the subcells it lights are spread
across the cell rather than lying where the field is high. For a gradient
that is exactly right. For a *line* it is destruction: Chladni's nodal
curves came out as a halftone screen rather than as curves, which is what
"the old ones were much better in looks" was about. Rasterising the cells
to pixels and looking at them showed it in a second; the numbers had
called it correct for weeks.

Tone is not lost with it. A flat cell keeps the whole 64-step ramp below,
and a cell holding a real edge has an edge to draw — there is nothing
left for a stipple to buy.

The midpoint comes from the cell's *own* range, so ``block`` below moves
only the two colours and never the shape. Snapping the threshold too would
tie the boundary's position to the colour quantisation: a mode passing a
coarser block to buy back strip time would find its edges drifting off the
field as a side effect, which is not a trade anyone would knowingly make.

*Line 550, above `mask = np.zeros((h, w), dtype=np.int32)`:*

The mask, and with it the mean of the subcells on each side of the cut.

*Line 567, above `total = (top_mean + bot_mean) * np.float32(half)`:*

An edge cell is coloured by the **mean of each side**, not by the cell's
two extremes.

This is the last of the three things that made these modes read as
pixels, and the one that survived the other two fixes. Painting a cell
with its extremes makes it more contrasty than the field it stands for:
around a Chladni nodal line the halo came out as flat slabs of orange
with a hard step between them — "the coloured streaks are what are kinda
pixelated" — because every cell in the halo reported the brightest and
darkest thing in it rather than what was actually there. The mean of the
subcells the glyph lights is what an antialiased downsample would use,
and the halo becomes the gradient it is.

Both sides are non-empty whenever ``edge`` is true: the cut is at the
midpoint of a range that spans at least a ramp step and a half, so the
subcell holding ``hi`` is above it and the one holding ``lo`` is below.
The clamps are there for the flat cells sharing the array, not for these.

*Line 588, above `e_fg = np.clip(np.rint(np.clip(fg_mean * top, 0.0, top) / b) * b, 0.0, top)`:*

Snapped to the block, which is purely a strip-builder concession: exact
means measured 45,216 colour runs against 18,629 on Chladni Extreme at
400x100 and cost 6 ms a frame, and against the snapped version the
difference was not visible in the rasterised cells. Nothing above depends
on it, so a mode may pass a coarser ``block`` to buy time knowing it moves
the colours alone.

*Line 597, above `flat_fg = np.clip(top_mean * top, 0.0, top)`:*

A flat cell's colours are its two halves, exact and unquantised beyond
the ramp itself — no block snapping, because there is no coverage to
resolve inside the block and snapping would only band a smooth gradient.

## `pack_octant_smooth`

``(4h, 2w)`` field -> ``(h, w)`` codepoints, with the edge antialiased.

:func:`pack_octant` decides each subcell against the cell's midpoint, so a
boundary crossing a cell lands on a subcell edge — the staircase that
reads as "pixelated" however fine the grid is, and one that no amount of
resolution removes because it is a quantisation of *position*, not of
detail.

Here each subcell is judged against its own ordered threshold instead, so
how many subcells light follows how far through the cell the boundary
actually sits. The step becomes a stipple whose density tracks coverage,
and the eye integrates that back into a boundary falling *between*
subcells.

This only does something when the field has a gradient across the cell. A
field that is flat on each side of its edges — one drawn from a table of
flat values, say — hands every cell exactly two values, and for two values
every threshold in (0, 1) picks the same subcells. Interpolate the source
first or this is an expensive no-op; Kaleidoscope Ultra (o)'s docstring has
the measured version of that mistake.

## `pack_octant`

``(4h, 2w)`` float field -> ``(h, w)`` octant codepoints.

The dot-grid resolution of :func:`pack_braille` with two colours a cell
instead of one, which is the whole point: ``make_strips`` bills per colour
*run*, so shape carried by the glyph is shape that costs nothing. A subcell
lights when it is at or above its own cell's midpoint, leaving ``lo`` and
``hi`` to be ramped into the background and foreground.

Octants are Unicode 16 (2024). Terminals that custom-draw block glyphs
(kitty, ghostty, Windows Terminal 1.22+) and fonts that ship them (Cascadia
Code 2404.03+) render them; older setups show tofu, so a mode using this
should be reachable but not the default.

## `noise`

Deterministic hash noise in [0, 1).

Cheaper than an RNG and stable across frames for a given seed, which is
what the sparkle modes want. The positional part of the hash only depends
on the grid size, so it's computed once per terminal size and reused —
at 240x60 that's two 115k-element broadcasts saved per call, and the
particle modes call this two or three times a frame.

uint32 is deliberate: unsigned overflow wraps, which is exactly the mixing
behaviour wanted, and it halves the memory traffic against int64.

## `_noise_bits`

The hash itself, as 24-bit integers. See :func:`noise`.

## `noise_level`

A 0..1 dither threshold, pre-scaled into :func:`noise_below`'s space.

Fixed per terminal size in every mode that dithers by radius or depth, so
it belongs in scratch rather than in the frame.

``ceil``, not truncation, and that is the whole reason this is a function
rather than a multiply at the call site: ``h < ceil(t * 2**24)`` is exactly
``h * 2**-24 < t`` for integer ``h``, where truncating flips the comparison
for every sample that lands on the bucket the threshold sits inside.

## `noise_below`

``noise(shape, seed) < level``, without building the float field.

Same answer, bit for bit, for a threshold prepared by :func:`noise_level`
— the dither is a comparison, and the conversion to float existed only to
make the comparison readable. At 400x800 dots this measured 1.27 ms
against 2.02 ms for the float route, which on the tunnel modes is most of
the difference between holding 60 fps and being reused on alternate
frames.

## `frac`

Fractional part — ``x - floor(x)``, equivalent to ``np.mod(x, 1.0)``.

Not a rewrite for style: ``np.mod`` on floats is dramatically slower than
this, likely because it has to handle an arbitrary divisor rather than
the fixed 1.0 every caller here actually wants. Measured on a 400x800
dot grid — Tunnel and Radial's size at a 400x100 terminal — np.mod cost
6.7 ms against this function's 0.5 ms, a 13x difference that was most of
Tunnel's entire frame budget. Bit-identical output, including for
negative input: ``floor`` rounds toward -infinity, which is the same
convention Python's ``%`` and ``np.mod`` use.

## `blocks_from_levels`

Column heights in 0..1 -> ``(h, len(levels))`` partial-block codepoints.

Row 0 is the top of the widget, so the comparison is inverted here once
rather than in every caller.

*Line 766, on `rows = np.arange(h - 1, -1, -1, dtype=np.float64)[:, None]`:*

bottom row = 0

## `(module)`

*Line 777, end of block:*

── colour ───────────────────────────────────────────────────────────────────

*Line 790, end of block:*

── strips ───────────────────────────────────────────────────────────────────

## `make_strips`

``(h, w)`` codepoints + ramp indices -> one Strip per row.

Colour indices are run-length encoded, so a row of constant colour becomes
a single Segment and a smooth gradient becomes a few dozen. Runs tolerate
a small drift from their start colour before splitting, and every merged
boundary is one Segment fewer. How much drift is ``palette.rle_tol``, which
each theme derives from its own ramp: "two ramp steps" is not a fixed
amount of colour, and a tolerance that is invisible on a gentle ramp is
visible banding on ``rainbow``, which walks a hue wheel. Blank cells are
folded into whichever run they land in — a space has no visible
foreground, so letting it inherit avoids splitting runs for nothing.

With ``palette.transparent`` no cell may name the theme's background, so
the terminal's own shows through. The foreground styles already carry
none. A two-colour grid is the other way a background reaches the
terminal, and there the floor of the ramp is what the modes paint where
there is nothing — the dark between Radial's wedges, the plate between
Chladni's nodal lines, the air around Maelstrom's dye. ``clear`` marks the
cells whose background is that floor and is left to the terminal; given
None it is every cell whose background index is 0. A caller that remaps
indices after the mode ran (the animated themes do) passes the mask it
took beforehand. A cleared cell whose foreground is the same index as its
background has nothing of its own to draw, so it goes out as a space.
Every other background is a real colour of the field and stays.

*Line 832, above `bidx = np.where(clear, np.int32(RAMP_STEPS), bidx)`:*

RAMP_STEPS is not a ramp index, so it is the cleared marker, and
packing pairs on RAMP_STEPS + 1 keeps its keys from colliding
with a real pair's.

*Line 838, above `budget = palette.rle_budget if base == RAMP_STEPS else palette.rle_budget_clear`:*

Per-palette *and* per-index: how far a run may drift is a question about
this theme's colours at the colour the run started on. See
Palette.rle_budget — one number for the whole ramp is decided by its
steepest segment, which on `classic` is 0 and switches the merge off
entirely.

*Line 846, above `text_all = codes.astype("<u4", copy=False).tobytes().decode("utf-32-le", errors="replace")`:*

One C-level decode for the whole grid beats h*w calls to chr(). At 240x60
that is 14,400 interpreter round trips replaced by a single memcpy and a
codec pass — worth more than every other optimisation in this function.

errors="replace" is a safety net, not an expectation: a codepoint in the
UTF-16 surrogate range or past U+10FFFF is undecodable and would
otherwise raise, taking the whole render down. Replacement substitutes
one character per four-byte unit, so the grid stays aligned. It costs
nothing on the normal path.

*Line 860, above `if bidx is None:`:*

Blank cells inherit the colour to their left, so they stop splitting runs.

The docstring has promised this for a long time and the code never did it.
A space and a blank braille cell paint no foreground, so their colour
index is not visible — but it was still compared, and a sparse mode is
mostly blanks, so every gap between two lit cells forced two extra
Segments for colours nobody can see. Measured at 400x100: Vinyl 7,774
colour runs against 3,040, Ember 4,110 against 2,142, Murmuration 1,534
against 985, Tunnel and Sonar both down by a third.

Every *lit* cell keeps its own index exactly — the fill only ever writes
to cells that have no ink — so this changes which Segments are emitted
and never what any of them draws.

Foreground-only path alone. With a background index the pair is what gets
encoded, and a space's background is thoroughly visible.

*Line 883, above `chg = np.empty((h, w), dtype=bool)`:*

Whole-grid run starts: column 0 of every row, plus every cell that
differs from its left neighbour. One flatnonzero over the whole grid
replaces ~five numpy calls per row — at h=50 that is roughly 200 calls
a frame, each paying microseconds of dispatch on arrays of only a few
hundred elements. Runs are row-ordered and cannot cross a row boundary;
the merge loops below enforce that by breaking at every row end.

*Line 900, above `if tol and np.any(np.abs(np.diff(arr)) <= budget[arr[:-1]]):`:*

If no two adjacent runs are within tol of each other, the drift
merge below is a no-op — every adjacent pair more than T apart
forces a boundary immediately, by induction — and the whole Python
merge pass can be skipped. Rows of sharply distinct colours (a
Chladni grid, say) stay exactly as cheap as before this tolerance.

*Line 920, above `cache = palette.pair_styles`:*

foreground + background: run-length encode on the pair.

The style cache lives on the Palette, not here. A per-call dict meant
every distinct fg/bg pair was re-parsed from a hex string on every frame
— the one per-frame style cost left in the pipeline. It now survives
until the theme changes, which is when the colours actually change.

*Line 930, above `if tol and np.any(`:*

Same skip-check and drift merge as the foreground-only path, applied to
both indices — a step of background colour is as invisible as a step of
foreground.
AND, not OR: a merge needs *both* channels inside the tolerance, so a
pair that qualifies on only one of them can never merge and must not
drag the grid onto the Python path.

*Line 960, above `for s, e, key in zip(ms, ends, mv):`:*

Transparent, with cleared cells: a cleared background is the
foreground style alone, which on a transparent palette names none.

## `_rle_merge`

Merge runs whose colour stays within ``tol`` of the current run's start.

Sequential by nature — whether a run merges depends on the value the
current run started with, which is what the previous merges left behind —
so this is one flat Python scan over the whole grid's runs rather than one
scan per row. ``p >= row_end`` is the row-boundary test: run starts are
contiguous within a row, so the first run of the next row sits exactly at
the previous row's end. Returns ``(starts, values, ends)`` of the merged
runs; each end is its successor in the same row, or the row end — merged
runs never cross a row boundary.

## `_rle_merge_pair`

Pair version of :func:`_rle_merge`.

A run merges only if *both* channels stay within ``tol`` of the current
run's start pair — AND, not OR: a pair that qualifies on one channel
alone can never merge. Values are packed ``f * base + b``; ``base`` is
one wider than the ramp when the background carries a cleared marker.

## `_row_clamped_ends`

Exclusive end of every run, clamped to its start's row end.

Only the fast path needs this: a run's end is the next run's start unless
that lies in a later row. The merge loops build the same list for free
while they scan, so it is not computed twice.

## Faster packing and shading (2026-11-05)

- `pack_braille` on a bool grid ORs bytes (`uint8` view), one widening at the end: a third faster.
  Other dtypes keep the old path, which shifts raw values.
- `shade_cells` for octants (`_shade_octant`) copies the eight sub-cells into one contiguous
  `(8, h, w)` stack first; the strided views cost a cache line a value. Sums in the same order:
  identical output, about a quarter faster. `shade_cells_doubled` is the same for a field whose
  two columns in a cell are one sample.
