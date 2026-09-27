# `spektr_audio/audio/chroma.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

The twelve pitch classes, folded out of a spectrum spektr already has.

A band tells you where the energy is in hertz. Chroma tells you what note it
is: every C in every octave lands in the same bin, so a chord reads as a shape
rather than as a spread. It is what lets a mode colour by harmony instead of by
height, and it is the first half of naming a key.

The work is a matrix multiply against weights that depend only on the sample
rate and the window size, so they are built once and reused. Nothing here
decides what key a piece is in: that needs a long memory and a confidence, and
:mod:`spektr_audio.audio.key` is where it will live.

*Line 19, above `NOTES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")`:*

Note names, starting at C, which is where pitch-class 0 sits by convention.

*Line 22, above `A4_HZ = 440.0`:*

Concert pitch. A4 = 440 Hz puts every other note where the rest of the
world expects it; spektr never tunes to anything else, and a recording that
is a few cents off simply spreads over two bins rather than failing.

*Line 27, above `LOW_HZ = 65.0      # about C2`:*

The range chroma is read over. Below this, one FFT bin is wider than a
semitone and the fold is a guess; above it, what is left is mostly cymbals
and air, which have no pitch to contribute and would flatten the picture.

*Line 30, on `LOW_HZ = 65.0`:*

about C2

*Line 31, on `HIGH_HZ = 2100.0`:*

about C7

## `weights`

A ``(12, bins)`` matrix folding an FFT magnitude spectrum into classes.

Each bin is spread across the two nearest pitch classes in proportion to
how close it sits to them, so a note between two bins does not jump from
one class to the other as it drifts. Bins outside :data:`LOW_HZ` to
:data:`HIGH_HZ` contribute nothing.

*Line 64, above `per_class = out.sum(axis=1, keepdims=True)`:*

Each class ends up covering a different number of bins — the high ones
far more than the low — so without this a picture of the chroma would
say more about the fold than about the music.

## `fold`

Twelve numbers from one magnitude spectrum, each 0..1.

Normalised by the loudest class, so it describes the shape of the harmony
rather than how loud the passage is. Silence gives twelve zeros rather
than twelve equal values, which would read as every note at once.

## `strongest`

The loudest pitch class and how far it stands above the rest.

The margin is what stops a mode acting on noise: a chord gives one or
three classes well clear of the others, while a cymbal or a drum fills all
twelve about equally and leaves almost nothing between the top and the
average.
