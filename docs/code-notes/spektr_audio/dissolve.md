# `spektr_audio/dissolve.py`

Notes moved out of the code (see [the index](../README.md)). Grouped by where they sit.

## `(module)`

Dissolve one mode's frame into another's.

Shuffle used to cut. This mixes the two frames instead, dot by dot, in the
order :mod:`spektr_audio.bluenoise` lays down: at progress ``p`` a dot belongs to the
incoming frame when its rank is below ``p``. Blue noise is what keeps that
even — with random ranks the change arrives in clumps and reads as tearing.

Before the dots swap, both pictures are moved onto each other: every column of
ink slides and stretches so its centre and spread land where the other's is,
and the columns themselves are shuffled across, so ink that moved sideways
travels across the frame instead of sliding up and down in place. Two
pictures the same shape as each other are what make the swap underneath read
as one picture becoming the other rather than as dots being replaced.

How the change gets there is a separate matter from where it is going, and it
is all in :class:`Style`: the travel sweeps across the frame rather than
setting off everywhere at once, lands a little past its target and settles,
leans out of the straight line on the way, and swaps its dots behind a
wavefront that the music has a say in. Each of those is a strength that can be
turned down to zero on its own, and the widget decides what each is worth for
the switch being made.

Frame kinds do not mix in one output. A braille frame is ``(codes, cidx)``,
where every cell is eight dots packed into one codepoint, so a cell can hold
dots from both frames at once and the dissolve happens inside it. Every other
frame is a single glyph per cell — a half-block or octant ``(codes, fg, bg)``,
or a bar mode's ``(codes, cidx)``, which is block glyphs and not braille at
all — and there the whole cell switches at once, which at the sizes these
modes run is still fine-grained enough to read as a dissolve rather than a
wipe. Two frames of different kinds never share a frame: the incoming picture
grows out of the outgoing one's shape instead (see :func:`_grow`).

Nothing here is per-frame expensive: the mask is cached, and each call is a
handful of whole-array operations.

*Line 46, above `SECONDS = 0.9`:*

How long a morph lasts. Long enough to be seen as a change of scene —
half a second reads as a glitch when the two modes look nothing alike —
and short enough that a fifteen-second shuffle still shows the mode.

*Line 51, above `FAMILY_SECONDS = 0.5`:*

How long a morph between two modes of the same family lasts. Shorter,
because there is less to say: both are drawing the same kind of picture,
and the change is one of shape rather than of scene. A morph the user
asked for by hand runs for this long too, whatever the two modes are:
a keypress has to feel like it did something.

*Line 58, above `GATHER = 0.22`:*

How far the picture gathers in on itself at the half-way point, as a share
of its own height. The travel alone is invisible between two modes that
happen to fill the frame the same way; drawing in and blooming back out is
what makes a change of family read as one picture becoming another.

*Line 64, above `TRAVEL = 0.80`:*

The share of the morph the shapes have to reach each other's geometry by.
The handover finishes later, so the colours land after the shapes have
stopped moving: dots swapping under a picture that is still travelling is
what the eye catches, and the last of the old ink is the louder change.

*Line 70, above `HANDOVER = (0.22, 0.98)`:*

When the handover from old ink to new runs, as a share of the morph. The
first part is the old picture bending into the new shape; the swap runs
from there to the very end. It used to stop at 0.9 of an already eased
clock, and with the travel done by then too, the last third of every
cross-family morph was one frame held still.

*Line 77, above `CLASSIC_HANDOVER = (0.30, 0.90)`:*

The window the classic morph swaps in, as it shipped in 0.5.5: the shapes
bend onto each other first and the colours land after they have stopped.
Kept because the classic morph is still offered (``morph = "classic"``).

*Line 82, above `PUSH = 0.06`:*

What one beat adds to the travel, and the most a morph's beats can add
between them. A hit that lands mid-morph shoves the shape on towards the
incoming picture, so a change lands with the music rather than to its own
schedule. Only the travel: the handover stays on its own clock, or a beat
would swap the colours before the shapes had met.

*Line 90, above `SLACK = 0.0025`:*

The least a column map may move anything, as a share of the frame's width,
before it is worth moving at all. Two pictures whose ink already sits in
the same place come out with a map that shifts a column or so, which cannot
be seen — and a gather over the whole grid to do it can. Under a quarter of
a percent, and never under a whole column, the map is dropped.

*Line 97, above `EDGE = 0.04`:*

How far past the edge of the frame, as a share of the size of the grid
being moved, ink goes on drawing as it leaves. Nothing is drawn off the
frame, so without this a dot is dropped the instant it crosses the boundary
and the picture reads as clipped rather than as one being replaced.

*Line 103, above `MASK = 32`:*

Size of the mask tiled over the frame. 32 is enough that the pattern does
not repeat visibly at terminal sizes, and it builds in about half a second.

*Line 107, end of block:*

── what gives a morph its life ─────────────────────────────────────────────

Everything below is manner rather than content: none of it changes which
picture the morph is heading for, only the way it gets there. Each one is a
strength and each one can be taken out on its own by setting it to zero —
that is the switch for keeping the ones that work and dropping the rest.
They are read per call rather than bound as defaults, so a running app can
be talked out of any of them without a restart.

*Line 116, above `SWEEP = 0.15`:*

How much of a morph the sweep across the frame takes: the leading column
sets off when the morph does, the trailing one this much later. Zero moves
every column together — the change happening everywhere at once, which is
what reads as mechanical however well it is timed.

*Line 122, above `SWEEP_FAMILY = 0.35`:*

The share of that sweep a morph inside one family uses. The two pictures
are nearly the same shape already and its morph is the short one, where the
full delay would be most of the change.

*Line 127, above `OVERSHOOT = 0.03`:*

How far past its target the travel lands, as a share of the way it came,
before settling back onto it. Zero eases flat into place, which is correct
and lifeless: nothing with weight stops dead on the mark.

*Line 132, above `ARRIVE = 0.85`:*

Where the travel has arrived, as a share of its own window, when there is a
spring in the landing. The rest of the window is the settle, so the shapes
come to rest on their target instead of reaching it at the last instant.

*Line 137, above `SWAY = 0.02`:*

How far the picture leans sideways at the top of its flight, as a share of
the frame's width. Nothing at either end, so it starts and ends straight
and the ink is carried through an arc rather than slid down the screen.

*Line 142, above `WAVEFRONT = 0.15`:*

The share of a morph the handover's wavefront takes to cross the frame.
Zero swaps dots everywhere at once — an even scatter, which the eye reads
as a flicker — and anything larger lets it watch the change travel.

*Line 147, above `MUSIC = 0.5`:*

How much the frame's own bands reorder a sweep, as a share of it either
way: a loud column sets off early, a quiet one waits, so the front runs
through the loud parts of the picture. Zero sweeps by position alone.

*Line 152, end of block:*

── entrances ────────────────────────────────────────────────────────────────

How the incoming picture arrives, by the family it belongs to. Every switch
used to hand over in one order -- a blue-noise scatter behind a single
left-to-right front -- so a bar mode arrived exactly the way a starfield or a
fluid did. An entrance is an order field over the frame, 0 where the new
picture lands first and 1 where it lands last, and the blue-noise rank still
dithers every cell inside its own window, so the front is a soft band of
mixed cells rather than a slideshow wipe.

*Line 162, above `ENTRANCES = {`:*

The gesture each family arrives with. A family missing here arrives by the
plain sweep; ``tests/test_morph_entrances.py`` checks none is missing.

*Line 165, on `"spectrum": "rise",`:*

bars grow up out of the floor

*Line 168, on `"terrain": "rise",`:*

a sea comes up to its horizon

*Line 169, on `"lofi": "fall",`:*

rain, snow and embers come down from the top

*Line 170, on `"scope": "draw",`:*

a trace is drawn across, the way a scope sweeps

*Line 171, on `"particles": "burst",`:*

thrown out of the centre

*Line 173, on `"fields": "ripple",`:*

rings running outward through the field

*Line 174, on `"scenes": "dive",`:*

the view closes in from the edges

*Line 175, on `"wild": "clash",`:*

two currents rush in from the sides and collide

*Line 179, above `ENTRANCE_FRONT = 0.85`:*

How much of the handover the front takes to cross the frame. The rest of
the window is each cell's own dither, which is how soft the front's edge
is. It was 0.6, and at the height of a morph two thirds of the frame was
a speckle of old and new cells, which is what read as messy: a gesture
needs an edge you can follow. At 0.85 the mixed band is about a sixth of
the frame -- soft enough not to be a slideshow wipe, narrow enough to be
one front moving.

*Line 188, above `ENTRANCE_PUSH = 0.5`:*

How much of the morph a beat moves the front on by, per unit of ``push``.
The travel already takes the beats; this lets the front take them too, so a
hit mid-morph visibly throws the new picture further in.

*Line 193, above `RIPPLE_RINGS = 3.0`:*

Ripple's rings: how many run across the frame, and how deep each is as a
share of the whole order. Shallow enough that the rings ride on a front
moving outward rather than breaking it into separate bands.

*Line 199, above `CLASH_LEAN = 0.3`:*

Clash's two fronts: how far each leans, the left one way and the right the
other, like two currents crossing, and how deep the seam where they meet is
jagged, as a share of the whole order. The jag is a fixed random walk down
the rows, so the seam is the same crack every time at a given size.

*Line 206, above `FADE_BY = 0.75`:*

The share of a clean morph by which the old picture has thinned away
completely, wherever the front has not yet reached. Before three quarters,
so the last stretch of a burst or a ripple is the new picture arriving into
an empty frame rather than into a ghost of the one it replaced.

*Line 212, above `GROW_HOLD = 0.55`:*

Between two kinds of frame, how far the incoming picture travels out of
the old shape on its own before the entrance takes over. All the way, and
it had reached its own form by 0.8 of the morph and the entrance had
nothing left to reveal; this far, the picture is still visibly in the old
shape when the front reaches it, and the front is what sets it free.

## `Style`

How a morph moves, as opposed to what it changes.

Built once per morph and handed to every frame of it — the widget shortens
the sweep for a switch inside one family and for a fast tempo, and passes
the bands in as they are. A test wanting one of these out of the way turns
that one to zero and leaves the others alone.

*Line 230, above `sweep: float = SWEEP`:*

Share of the morph the sweep across the frame takes. 0: all at once.

*Line 232, above `wavefront: float = WAVEFRONT`:*

Share of the morph the handover's wavefront takes to cross it.

*Line 234, above `overshoot: float = OVERSHOOT`:*

How far past its target the travel lands, of the way it came.

*Line 236, above `sway: float = SWAY`:*

How far the picture leans sideways in flight, of the frame's width.

*Line 238, above `levels: np.ndarray | None = None`:*

The frame's bands, for the sweep to be reordered by. None: in order.

*Line 240, above `music: float = MUSIC`:*

How much of the sweep those bands may reorder.

*Line 242, above `entrance: str | None = None`:*

How the incoming picture arrives, one of :data:`ENTRANCE_NAMES`.
None: the plain left-to-right sweep.

*Line 245, above `travel: bool = True`:*

Whether the two pictures are bent onto each other's shape as they
change. The widget turns it off: with the entrance's front doing the
moving, two pictures also sliding and stretching underneath it was
most of the cost of a morph and most of the mess. Off, the old picture
holds still ahead of the front and the new one is itself behind it.

*Line 251, above `handover: tuple[float, float] = HANDOVER`:*

When the swap runs, as shares of the morph. See :data:`HANDOVER`.

## `ease`

Smoothstep: start and finish gently, travel quickly in the middle.

Takes an array as readily as a number: once the swap has a wavefront in it
the handover has a threshold per column rather than one for the frame.

## `_curve`

Where the travel has got to at ``u``, its own clock from 0 to 1.

Eased, and with a little spring in the landing: the shapes are at their
target by ``ARRIVE`` of the way through and then settle onto it from
``over`` past it, which is what anything with weight does. Zero ``over``
is the plain ease, arriving at the last instant.

``over`` is how far past the target it lands, as a share of the way it
came; below zero it is read from ``OVERSHOOT``, so that the constant stays
a switch a running app can be talked out of.

*Line 280, above `settle = np.clip((u - ARRIVE) / (1.0 - ARRIVE), 0.0, 1.0)`:*

Rise to the target early, then bow out and back. The sine squared
settles at both ends, so the picture leaves the rise and lands on the
target without a step in speed at either join.

## `_sweep`

Where each column sits in a sweep: 0 leads, 1 trails.

With ``levels`` — the bands the frame was drawn from — the sweep is
reordered by what the music is doing, loud columns setting off before
quiet ones, so the front runs through the loud parts of the picture. The
levels are read against their own mean, which keeps the pattern at any
volume and leaves a silent frame sweeping in order of position.

## `_travel`

Progress through the shapes' move: done before the colours are.

``TRAVEL`` finishes the travel with the morph still going, and the
handover runs past it, so the picture has stopped moving by the time the
last dot of the new one lands. ``push`` — beats that landed earlier in the
morph — moves the whole thing along; it is spent, not borrowed, so the
travel never runs backwards except for the settle the overshoot puts at
the end of it, which is the picture coming to rest rather than setting off
again.

``delay`` is where each column sits in the sweep, 0 leading and 1
trailing (None: one clock for the whole frame). The trailing column still
lands by ``TRAVEL``, so however wide the sweep is the shapes are all in
place before the handover is over; the columns ahead of it arrive early
and wait.

## `_handover`

Progress through the swap itself, held back until the ink has moved.

``delay`` gives each column the same head start the sweep gives it, so the
swap crosses the frame behind the front rather than arriving everywhere at
once. The trailing column keeps the plain window, so the colours still
finish where they finished before. ``window`` is when the swap runs; see
:data:`HANDOVER` and :data:`CLASSIC_HANDOVER`.

## `_order`

Where each cell sits in an entrance, 0 first to 1 last.

``aspect`` is how tall one unit of the grid is against how wide: a cell
is about twice as tall as it is wide, a braille dot about as tall. The
round entrances need it, or a burst from the centre is an ellipse lying
on its side.

The straight ones are reordered by the music the way the sweep is: a loud
column rises (or falls, or is drawn) ahead of a quiet one, so the front is
shaped by the frame's own spectrum rather than being a ruled line.

*Line 370, above `plain = np.arange(cols, dtype=np.float32) / max(1, cols - 1)`:*

How far the music moves each column's front, from the sweep's own
reordering of it: a loud column is ahead, a quiet one behind.

## `_order_base`

The part of an entrance that depends on the frame's size alone.

Built once per size: at 400x100 in braille dots it was a sixth of every
morph frame, rebuilt sixty times a second to the same answer.

*Line 402, above `fx = x / max(1, cols - 1)`:*

The new picture comes in from both sides at once, each front leaning
the opposite way, and the two meet down the middle along a jagged
seam: two currents colliding, which is what the wild family is.

*Line 412, above `left = fx * np.float32(2.0) + lean + jag`:*

the same lean on both sides makes the fronts mirror each other, so
they meet at the top first and close down the frame like a crack
running; opposite jags put the crack in the seam itself

## `_arrival`

Per cell of ``shape``, the rank below which it has handed over.

With an entrance, each cell has its own window inside the handover,
placed by its order and ``ENTRANCE_FRONT`` of the way across it; without,
the plain sweep along the columns.

## `_braille`

Whether every glyph in a frame is a braille codepoint.

A two-array frame is not braille by virtue of its shape: the bar modes
draw block glyphs, one to a cell, in exactly the same ``(codes, cidx)``.
Reading those as braille finds no dots at all, which would erase the
outgoing picture on the first frame of a morph.

*Line 473, on `return False`:*

nothing to read: a cell frame, so nothing is lost

## `_ink_onto`

A frame's ink, read on the grid another frame is drawn on.

A cross-kind morph has to measure both pictures on one grid to compare
their columns, and that grid is the incoming frame's: dots are the finer
of the two, so cells blow up to fill them rather than the other way
round, which would throw away the dots the incoming frame is made of.

## `_dot_count`

Per cell, how many of its eight dots are set.

Eight strided adds rather than a reshape and a two-axis reduction: the
same elements either way, but reducing along contiguous axes instead of
across them is what ``pack_braille`` is written that way for, and this
runs on the dot grid twice per morph.

## `_profile`

Where each column's ink sits: how much, its centre, and its spread.

Three numbers a column at a time is enough to move one picture onto
another: a bar that is tall on the left and short on the right becomes a
wave by sliding and stretching each column, which is what the eye reads as
the picture changing shape rather than being replaced.

The two moments come out of one matrix-vector product each rather than a
broadcast multiply and a reduction: on the dot grid that is eight times
fewer passes over 300,000 elements, and this runs twice per picture per
morph. The spread is the mean square less the square of the mean, which at
these sizes is stable to well under a row — and a column whose ink is one
dot thick has no spread to lose anyway, since one dot-row is the floor.

*Line 547, above `empty = count < 1.0`:*

An empty column has no centre of its own; it keeps the grid's, so ink
arriving into it grows from the middle instead of leaping in from row 0.

*Line 551, above `spread = np.maximum(spread, 1.0)`:*

A single lit dot has no spread; one dot-row keeps the scale finite.

## `_span`

Where a picture's ink sits across the frame, and whether it has any.

The same two numbers a column gets in y — centre and spread — taken once
over the whole frame, so the picture can be slid and scaled across it as
one. Per-column ink totals, summed up rather than matched column for
column: matching the columns themselves means stretching the ink over
every part of the other picture that has none, which reads as a smear
where a picture whose mass moved sideways should read as one travelling.

*Line 573, above `return centre, max(float(np.sqrt(max(var, 0.0))), 0.5), True`:*

A picture one column wide has no spread; half a column keeps the scale
finite, the way one dot-row does for a column in y.

## `_across`

Source columns to move a picture's ink to ``centre_t``/``spread_t``.

The x half of the same move the columns get in y: a picture whose mass
sits on the left of the frame and one whose mass sits on the right travel
across to meet, where matching column for column would only slide each
one's ink up and down where it stands. Returns one source column per
column out, or ``None`` when the map is the identity — which is the
common case, since most modes spread their ink across the frame evenly
and never need moving at all.

## `_reached`

Which cells of a move land on the frame, and which slide off it.

A cell whose source sits past an edge is not simply gone: it holds its
place at the edge for a few rows' or columns' worth of travel, thinning
out as it goes, which is what ink leaving a picture looks like. Dropped
outright, the whole dot disappears on the frame it crosses the boundary
and the picture reads as clipped rather than as one being replaced.

*Line 619, above `outside = np.flatnonzero((over > 0.0).ravel())`:*

Only the cells that did leave are asked about their fade: on a full dot
grid a threshold for every cell would be a bigger array than the move.

## `_warp`

Resample each cell so its column's ink sits at ``centre_t``/``spread_t``.

``across`` moves the columns sideways in the same pass — source columns
from :func:`_across`, one per column out — and ``rank`` is the blue-noise
grid whose values decide how long ink that has left the frame keeps
drawing (see :func:`_reached`).

Returns the moved arrays and the mask of cells the move actually reached.
What to put outside that mask is the caller's business: blank for ink,
but a colour or a glyph code has no zero that means "nothing", and filling
those with 0 paints real ramp colour and invalid codepoints into the gap.

## `_morph`

Both pictures, each moved a share of the way to the other's shape.

A column with ink on only one side has nothing to move towards, so it
keeps its own geometry and simply fades. Without that, ink heading into an
empty column gets squeezed onto a single row on its way out, which looks
like the picture collapsing rather than changing.

*Line 677, on `if not ink_old:`:*

neither has a shape to lend the other

*Line 684, above `held = np.clip(t, 0.0, 1.0)`:*

The gather and the sideways lean both belong to the flight, and the
flight is over by the time the travel passes its target: they ride the
travel up to 1 and stop there, so only the shapes settle.

*Line 692, above `mid = float(t.mean())`:*

Across the frame the two pictures move as one, on the average of the
column clocks: there is one width to share between them, so it cannot
sweep. The lean bows it out and back, which is what carries the ink
through an arc instead of down a straight line.

## `_settle`

The incoming picture alone, on its way out of the outgoing one's shape.

Where :func:`_morph` moves both pictures towards a shape between them,
this leaves the incoming one where it belongs and starts it in the
outgoing one's geometry — each column's centre and spread, and the ink's
centre and spread across the frame — so a picture of a different kind can
arrive as something growing rather than as a cut.

*Line 719, above `lonely = (n_old < 1.0) | (n_new < 1.0)`:*

A column with ink on one side only has no parting shape to settle out
of, so the incoming picture keeps its own there and simply arrives.

## `_grow`

The incoming picture, starting out in the outgoing picture's shape.

Two frames of different kinds cannot share one, so past the first instant
only one of them is drawn: the incoming one, which is where the change is
going. It settles out of the outgoing picture's geometry as the morph
runs, so the new picture grows out of the old shape instead of appearing
beside it or cutting over at the half-way point.

*Line 757, above `travel = progress * GROW_HOLD if style.entrance is not None else progress`:*

With an entrance, the travel out of the old shape only goes part way:
the rest of the change is the front arriving (see GROW_HOLD).

*Line 761, above `dots_new = _ink(new, True)`:*

A braille frame is moved on two grids at once: the dots that make
the picture, and one colour per cell for where they are.

*Line 773, above `rank = _rank(*dots_new.shape)`:*

Along the entrance, the picture lets go of the old shape and snaps
to its own: the dots that have arrived are the new frame's own.

## `_reveal`

The new picture behind the front; ahead of it, the old one fading.

No bending of either picture: the front is the whole of the motion. Two
braille frames mix dot by dot, so the front's edge is a dither of single
dots; anything else mixes cell by cell, in the incoming frame's kind --
a braille cell and a block cell are both just a glyph and a colour.

Ahead of the front the old picture thins away (see :data:`FADE_BY`). It
used to stand there whole and still animating until the front reached it,
which for a burst or a ripple is the very end: two complete modes on
screen at once for most of the change, which is what ghosting is.

*Line 812, above `kept = dots_old & (rank < np.float32(1.0 - fade))`:*

The dots that go first are the ones the front reaches last, so the
thinning and the arrival do not both empty the same place.

*Line 818, above `own = _dot_count(showing_new) >= _dot_count(showing_old)`:*

A cell takes the colour of whichever picture owns more of its lit
dots: taking the new colour only once half the cell had arrived drew
the first new dots in the old mode's colour.

*Line 831, above `for i in range(1, len(out)):`:*

A faded cell shows what the new picture's ground is there, not what
the old one's was.

*Line 840, above `return codes, fg, new[2]`:*

The old frame had no background of its own: ahead of the front its
glyphs are drawn over the background the new picture is arriving with.

## `_refit`

An old frame resampled onto a new cell shape, after a resize.

Nearest neighbour, which for a codepoint or a ramp index is the only
thing it could be: there is no average of two glyphs. It is the old
picture stretched to the size the new one is drawn at, which then morphs
into it — the picture is being redrawn to a new size either way, so the
morph rides along with it rather than cutting to the incoming frame.

## `_dots`

*Line 873, above `warped_old = moved_old & keep_old`:*

Ink the move pushed off the frame, or faded out at the edge, is not
there any more: the mask says which cells the move reached at all.

*Line 880, above `cells_old = codes_old != BRAILLE_BASE`:*

Colour travels with the shape: the ramp indices are moved by the same
per-column slide, judged on where each cell's ink is, and a cell takes
the incoming colour once most of its dots have arrived.

*Line 889, above `cidx_old = np.where(cell_keep_old, moved_cidx_old, old[1])`:*

A cell the move did not reach keeps its own colour rather than
taking ramp index 0, which is a colour like any other.

## `_cells`

*Line 908, above `warped_old = tuple(np.where(keep_old, m, f)`:*

Outside the move: a blank cell where the glyph was, and the cell's own
colour everywhere else.

## `blend`

The frame part way from ``old`` to ``new``.

``progress`` is 0 at the start and 1 at the end, eased by the caller or
by :func:`ease`.

``gather`` is how far the picture draws in on itself half way through.
Pass 0 between two modes of the same family: there the two pictures are
already the same kind of thing, both still reacting to the music, and
gathering them would interrupt motion the eye is following.

``push`` is what beats landing during this morph have added to the travel
so far, 0 to ``PUSH_MAX``: the shapes move on with the music, while the
handover and the morph itself keep to their own clock.

``style`` is how it moves rather than what it changes — the sweep, the
landing, the lean, the wavefront and the music's say in them. None is the
house style; see :class:`Style` for taking any one of them out.

Two frames of different kinds — a braille pair against a half-block or
octant triple, a block-glyph pair against either — are not mixed at all;
the incoming one is drawn in the outgoing one's shape and settles out of
it. See the module docstring.

*Line 953, above `old = _refit(old, codes_new.shape)`:*

A resize part way through. Nothing can be blended against a frame of
another shape, but the morph does not have to die here: the outgoing
picture is resampled onto the new one's size and carries on, so the
change finishes as a morph at the size it is now being drawn at,
rather than cutting to the incoming frame on the frame it resized.

## The clean morph on cells (2026-11-16)

The user: the morph must not lag or break with the glow shader on. The shader runs in the
terminal and costs us nothing. What lagged was our own frame: at double detail (pixels, 380x100
cells, 304,000 dots) `_reveal` unpacked both pictures to dots, compared, and packed again.
5.3 ms a frame.

A braille cell's eight dots are the eight bits of its code. So:

- `_rank8(rows, cols)`: the blue-noise rank per dot, laid out (rows, cols, 8) in bit order.
  Cached.
- `_arrival8`: the same numbers `_arrival` gives for the dot grid, in that layout. An entrance
  that depends on the column alone (`draw`, or none) is worked out per dot column and broadcast.
  The others take their order from `_order_base8` (cached). The ease runs in two kept buffers
  (`_buffers`); allocating a megabyte five times a frame was most of its cost.
- `_bytes`: `rank < arrival` packed to one byte per cell. Flat `packbits`: 0.01 ms. Along axis 2
  it was 0.6.
- The mix: `new & arrived | old & ~arrived & kept`. Whose colour: `_POP` (a 256-entry dot count).

Same operations on the same numbers in the same order, so the picture is the same dot for dot.
`tests/test_morph_entrances.py` holds the old dot-by-dot code as the reference and compares every
entrance at four sizes.

| entrance | before | now |
|---|---|---|
| none | 3.5 ms | 0.8 |
| draw | 5.7 | 0.7 |
| burst, ripple, clash | 5.3 | 0.9 |
| rise | 5.8 | 1.8 |

Not touched: the classic morph (`travel`), 16 ms at this size. It bends both pictures and is the
user's own choice in settings.

## The classic morph, twice as fast (2026-11-17)

At double detail the classic morph was 27 ms a frame. Three quarters of it was `_warp` and
`_reached` on the dot grid (384x760). Now:

- `_warp` turns each move into one flat index (row from the column's own move, times the width,
  plus the column from the move across) and gathers each array once with plain indexing.
  take_along_axis twice was three times the cost; `take()` with int32 indices was slower too.
- `_reached`: a rank is in [0, 1), so a cell inside the frame (over <= 0) passes `over <= rank`
  on its own. One compare replaces the scatter over the cells outside.
- Work arrays kept per size and type (`_work`). The type is what the old one-line sum came out in:
  `_grow` hands float64 centres, and computing those in float32 moved 34 of 6240 test frames.
- `_rank` cached and read only.

27 -> 13 ms. Same picture: `tests/test_classic_morph.py` keeps the old `_warp` and `_reached`
and compares every kind pair, three sizes, gathers, pushes.

## The swarm (2026-11-27)

The user's idea: rearrange half the old picture's pixels and draw the rest, for a better switch
and a lighter one. `Swarm(old)` reads the old picture once, at the switch:

- Its dots below `SWARM_SHARE` (0.5) in the blue-noise rank fly; the rest stay and fade out by
  `SWARM_FADE` (0.6), higher ranks last.
- Fliers are kept column by column (`flatnonzero` of the transposed grid: x * R + y, no sort),
  and flier *i* lands on the new picture's dot at the same place in the same order (quantile).
  The leftmost ink lands on the leftmost ink, so the shape travels instead of scattering. The new
  picture is read each frame (it is live), so the targets move with it; at the end every flier
  sits on a dot of the new picture.
- Each flier sets off at `SWARM_STAGGER` (0.35) times its column (70%) and its rank (30%), lands
  by `SWARM_LAND` (0.9), smoothstep, arcing up by `SWARM_ARC` (0.12 of the height) times
  0.5-1.5. Its colour goes from its old cell's to its target cell's on the way.
- The new picture draws in by blue-noise rank over `SWARM_BUILD` (0.3-1.0).

The widget (`_swarm_for`) makes it on the morph's first frame from `_frozen_old` and never calls
`_outgoing`: the old mode is not drawn. Braille pictures only (`Swarm.usable`); otherwise the clean
morph runs. Headless at 190x48, double detail, real analysed music: Flame -> Pulse 3.8 ms a frame
(clean 3.7), Scatter -> Radial 1.2 (1.4), Pulse -> Sonar 3.5 (4.0). `tests/test_swarm_morph.py`.
