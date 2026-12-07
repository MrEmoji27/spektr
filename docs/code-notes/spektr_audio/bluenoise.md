# `spektr_audio/bluenoise.py`

Notes moved out of the code (see [the index](../README.md)). Grouped by where they sit.

## `(module)`

A blue-noise rank mask, for dissolving one picture into another.

A dissolve needs an order to reveal dots in. White noise gives each dot a
random rank, and the eye reads that as clumping: holes open in one place while
another area is still solid. Blue noise spreads the ranks so that any two dots
close together get ranks far apart, and the picture then dissolves evenly —
the same reason ordered dithering uses it rather than random thresholds.

The mask is built once by the void-and-cluster algorithm (Ulichney, 1993) and
tiled over the dot grid. At progress ``p`` a dot shows the incoming picture
when ``mask < p``. Generation is not cheap: 64x64 is about 4,400 small FFTs, a
whole second of solid work. Done at start-up it froze the first frame (Night
Train and the postcards both want the 64 mask; the warmer built the 32 one and
held the lock). So the sizes the app uses, 32 and 64 with the default seed, are
made once by `tools/build_bluenoise.py` and shipped in `_bluenoise_table.py` as
base64 of uint16 ranks. Loading one takes 0.1 ms. Any other size or seed is
still made here (`_make`), and :func:`mask` caches per size.
`tests/test_bluenoise.py` checks the table against `_make`, so the table can
never drift from the algorithm.

    m = mask(64)              # values in [0, 1), each appearing once
    show_new = m[rows, cols] < progress

*Line 24, above `SIGMA = 1.5`:*

Width of the gaussian used to measure how clustered a dot is. 1.5 samples
is Ulichney's value and it is what makes the result blue rather than merely
scattered: wider blurs the distinction between neighbours, narrower stops
the energy reaching the next dot at all.

## `_energy`

How crowded each cell is, wrapping at the edges.

A gaussian is separable, so this is two 1-D convolutions rather than one
2-D one, and wrapping makes the mask tileable: the dot pattern stays even
across the seam when the mask repeats over a large grid.

*Line 42, on `kernel = np.roll(kernel, -half)`:*

centre at index 0, so the roll wraps

## `(module)`

*Line 76, above `_BUILDING = threading.Lock()`:*

One build at a time. ``lru_cache`` does not stop two threads that miss the
cache together from both building the mask, and it costs a few hundred
milliseconds of solid work: the warmer and the render path asking at once
would each pay it, and every caller after the first can simply wait.

## `mask`

An ``n`` x ``n`` rank mask of floats in ``[0, 1)``, each value once.

Deterministic for a given size and seed, so a dissolve looks the same on
every machine and every run — the same rule the rest of spektr follows for
anything that should look settled.

## `_make`

*Line 103, above `working = binary.copy()`:*

Phase 1: take the initial dots away, tightest cluster first. Those are
the last dots a dissolve should reveal, so they rank downward from the
size of the initial pattern.

*Line 112, above `working = binary.copy()`:*

Phase 2: fill the rest in, largest void first, so every added dot lands
as far as possible from the ones already there.

*Line 121, on `out.setflags(write=False)`:*

cached: a caller must not edit it in place
