# `spektr_audio/audio/drums.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

Which drum it sounded like, from where the spectrum moved.

The detector says *that* something hit. This says what it sounded like: a
kick, a snare, a hat, or none of them. It reads the same rectified flux the
peak picker already has, so it adds no analysis of its own and cannot change
what the detector finds.

These are likelihoods, never verdicts. A kick and a floor tom differ by
almost nothing a spectrum can see, a rim shot lands between snare and hat, and
plenty of music has no drums at all. A mode reading these should lean on them,
not branch on them, and :func:`classify` returning three small numbers is the
honest answer to a bar of piano.

The method is deliberately the simple one: how the energy that *arrived* is
spread in frequency, and how broad it is. A kick is a narrow burst near the
bottom; a hat is a wide burst near the top; a snare is a body low down with
noise above it, which is why it is the hardest of the three and why its
likelihood is the one to trust least.

*Line 24, above `KICK_HZ = (20.0, 160.0)`:*

Where each drum lives, in hertz. Wider than a drum-tuning chart, because
these are bands of a spectrum rather than the fundamental of an instrument:
a kick's thump is at 50 Hz but its click is far above it.

*Line 31, above `BROAD = 0.45`:*

How broad a burst has to be, as a share of the bands in its range, before
it reads as noise rather than as a note. A hat lights nearly everything
above it; a bass note lights two bands and a couple of harmonics.

*Line 36, above `FLOOR = 0.18`:*

Below this share of the frame's total rise, a drum is not claimed at all.
Without it, a quiet piece of music with no percussion in it still produces
a winner every time something moves.

## `_share`

How much of the rise landed in a range, and how much of it it filled.

"Filled" is measured against the loudest band in the whole frame, not the
loudest in the range. Against its own peak every range looks full: the
analyser hands this thirty-two log-spaced band sums rather than an FFT,
and a band sum is smooth enough that almost every band in a range clears a
quarter of that range's own maximum. Measured against the frame's peak the
number means what it is supposed to -- how much of this range is carrying
real energy compared to wherever the hit actually landed.

## `_near`

How well the loudest band of the rise sits inside a range, 0..1.

1.0 inside it, halving for every octave outside. Share alone cannot tell a
kick from a snare on band sums: a kick's click spreads upward, and the
mid range covers more bands than the low one, so the mid share of a plain
four-on-the-floor comes out *higher* than the low share even though every
hit peaks near 60 Hz. Where the rise peaks is the part that does not lie.

## `classify`

Kick, snare and hat likelihoods for one rectified flux frame.

``flux`` is the per-band rise, already rectified, and ``freqs`` the centre
frequency of each band. All three come back 0..1 and do not sum to
anything in particular: two drums can land together, and often do.

*Line 99, above `kick = low * (1.0 - 0.5 * max(0.0, low_lit - BROAD)) * _near(peak_hz, *KICK_HZ)`:*

A kick is the low end carrying the frame, and narrow with it: a bass
note that happens to be loud fills the same range but keeps its shape.

*Line 103, above `hat = high * min(1.0, high_lit / BROAD)`:*

A hat is the top end carrying the frame *and* filling it. A cymbal and
a high melody line divide on the second half of that, not the first.

*Line 107, above `snare = (`:*

A snare is a body in the middle with noise above it. Neither half alone
is enough: the mid on its own is most of a mix, and the noise on its own
is a hat. The peak gate is what keeps a kick out: a hit whose loudest
band is at 60 Hz is not a snare however much of its click lands here.

## `(module)`

*Line 122, above `NAMED_SHARE = 0.6`:*

A drum is named in a hit when its likelihood is at least this share of the
strongest drum's. A snare with plenty of hat in it names both; a kick with
a trace of snare names the kick.

## `named`

The drums a hit is, strongest first, from :func:`classify`'s answer.

Relative, not a fixed floor. The likelihoods are shares of a hit's rise,
and a clean kick on its own reads about 0.2: a mode that asked for 0.35
before it would believe in a kick never believed in one. :data:`FLOOR`
has already zeroed what is not a drum at all, so what is left is judged
against the strongest.

## `band_freqs`

Centre frequency of each of ``n`` log-spaced bands.

The same distribution the analyser lays its bands out on, so a caller with
a band vector and nothing else can still ask this module a question.
