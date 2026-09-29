# `spektr_audio/audio/key.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

What key the music is in, or an honest refusal.

:mod:`spektr_audio.audio.chroma` says which pitch classes are sounding right now.
A key is not a property of a moment: C major and A minor contain the same
twelve weights, and the difference between them is which note the music keeps
returning to over a phrase. So this accumulates chroma over seconds and scores
the result against the twenty-four major and minor profiles.

The profiles are Krumhansl and Kessler's probe-tone ratings, which is the
standard that every later method is measured against. They are correlations,
not a chord dictionary: what they encode is how strongly each scale degree
belongs to a key, so a passage that never plays the seventh still lands on the
right key from the weight of everything else.

What it deliberately does not do is guess. Three states, not two:

* a key, with a confidence
* ``None`` with confidence 0.0 — not enough has been heard yet
* ``None`` with a confidence above zero — enough has been heard and it is
  genuinely ambiguous, which is the state a chromatic or atonal passage sits
  in, and the state a relative major and minor pair sit in until the music
  commits

A visualiser that recolours on a key change must not do it on a coin flip, so
:attr:`uncertain` is a state a caller can draw differently rather than a
failure it has to hide.

*Line 34, above `MAJOR = (6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88)`:*

Krumhansl-Kessler probe-tone profiles, rooted on C. The major profile's
peaks are the tonic, the fifth and the third, in that order, which is what
makes the correlation able to tell a key from its relative minor at all.

*Line 40, above `MEMORY_S = 8.0`:*

How long the running average of the chroma leans back, in seconds. A key is
established over a phrase; anything much shorter tracks the current chord
instead, which is a different question and a much less stable answer.

*Line 45, above `MIN_EVIDENCE_S = 4.0`:*

How much evidence before any answer is offered, in seconds of tonal audio.
Silence and percussion do not count towards it, so this is eight seconds of
music rather than eight seconds of wall clock.

*Line 50, above `MIN_FIT = 0.55`:*

How well the best key has to actually fit before it is named at all.

The obvious gate — "the winner must beat the runner-up by some margin" —
does not work here, and measuring said so plainly: a chromatic passage
produced a *larger* margin (0.15 of the spread) than a clean I-IV-V-I in C
(0.06), because noise picks a winner as decisively as music does. What
separates them is not how far ahead the winner is but how well it fits:
real keys correlated at 0.58 to 0.87, while a chromatic run managed 0.38
and a single repeated note 0.46.

So the gate is on the fit, and the margin only shades the confidence. A
relative major and minor sitting a hair apart both fit well; which of the
two it is comes out as a low confidence rather than as a refusal.

*Line 65, above `FIT_RANGE = 0.30`:*

The fit at which confidence reaches its ceiling, measured above MIN_FIT.

*Line 68, above `SWITCH_MARGIN = 0.06`:*

How much better a challenger has to score than the key currently being
reported before the answer changes, as a share of the incumbent's score.

Without this the reported key flickers, and a relative major and minor are
where it flickers worst: they share every note, so their scores sit a hair
apart and noise alone decides which is ahead from one frame to the next. A
mode that recolours on the key would strobe. Real modulations clear this
easily -- a new key is not a hair better, it is a different shape.

*Line 78, above `SWITCH_HOLD_S = 2.5`:*

...and how long the challenger has to stay ahead, in seconds. A passing
chord borrowed from another key wins for a moment; a modulation does not
give the old key back.

*Line 83, end of block:*

Hysteresis only applies once a full :data:`MEMORY_S` of tonal audio has
been heard. Before that the average is still filling and its early winner
is not an incumbent worth defending — holding one cost the right answer on
a cadence in C, which settles correctly a few seconds in but had already
locked onto its relative minor.

*Line 90, above `FIFTH_BLEED = 0.33`:*

How much of a note's energy its harmonics put on other pitch classes.

A played note is not one frequency. Its third harmonic is an octave and a
fifth above the fundamental, which folds onto the pitch class seven
semitones up; its fifth harmonic folds onto the major third, four semitones
up. In a sawtooth — near enough to most instruments for this — the nth
harmonic has amplitude ``1/n``, so those two land at a third and a fifth of
the fundamental's weight. These are those two numbers, not fitted
constants.

Left in, this is not a small error: it is a systematic one, and it always
points the same way. Every note quietly votes for its own fifth, so the
accumulated chroma of a piece in C looks like a piece in G, and the
estimator returned the dominant for every key it was given — C major read
as G major, D major as A major, A minor as E major. Subtracting the
harmonics each class would have produced puts all four back on the tonic.

## `deharmonise`

Take out the energy a note's own harmonics put on other classes.

Only for naming a key. :func:`spektr_audio.audio.chroma.fold` deliberately does
not do this: a mode colouring by harmony wants what is *sounding*, and a
note's harmonics are part of that sound. Deciding what key a piece is in
is the opposite question, and there the fifths are an artefact.

*Line 122, above `return np.maximum(out, 0.0)`:*

Clipped rather than allowed negative: a class the correction pushes
below zero carried nothing of its own, and a negative weight would then
count as evidence *against* every key containing it.

## `score`

Correlate ``chroma`` against all 24 keys.

Returns a ``(2, 12)`` array: row 0 the major keys, row 1 the minor, each
column a tonic from C. Correlation rather than dot product, so a loud
passage and a quiet one covering the same notes score the same.

*Line 153, above `return _PROFILES @ c`:*

Each row of the table is a profile rotated to its tonic and normalised,
built once: rotating 24 profiles per call was most of this function.

## `_rotated`

``profile`` rotated to each of the twelve tonics, one per row, and
normalised. Rotated rather than the chroma, so the sign of the rotation
cannot quietly go the wrong way.

## `(module)`

*Line 166, above `_PROFILES = np.stack((_rotated(_MAJOR_C), _rotated(_MINOR_C)))`:*

Every key's profile, ``(2, 12, 12)``: major then minor, a row per tonic.

## `KeyEstimator`

Accumulates chroma and reports a key when the evidence supports one.

Fed the chroma of each analysed frame along with how much time that frame
covers. Frames with nothing tonal in them are ignored rather than counted
as evidence of a flat profile, so a drum break does not wash out the key
of the track it sits in.

## `KeyEstimator.reset`

*Line 200, above `self._heard = 0.0`:*

Seconds of *tonal* audio folded in so far.

*Line 202, above `self._challenger: str | None = None`:*

The key trying to take over, and how long it has been ahead.

*Line 205, above `self.key: str | None = None`:*

``"C major"`` or ``None``. See the module docstring for the three
states this and :attr:`confidence` make between them.

*Line 208, above `self.confidence = 0.0`:*

0..1. With ``key is None`` a non-zero value means "heard enough,
still ambiguous".

*Line 211, above `self.uncertain = False`:*

True when there is evidence but no clear winner.

## `KeyEstimator.feed`

*Line 219, above `alpha = 1.0 - float(np.exp(-dt / MEMORY_S))`:*

Exponential average in seconds, so the answer does not depend on
what rate the analyser happens to run at.

## `KeyEstimator._decide`

*Line 243, above `self.key = None`:*

Nothing fits a key well enough to name one. Atonal, chromatic,
percussion-only, or simply too little of the scale played.

*Line 253, above `settled = self._heard >= MEMORY_S`:*

Hysteresis. The winner only takes over when it is clearly better
than what is already being reported and has stayed that way.

*Line 265, above `best = held`:*

Keep reporting the incumbent, and say how well *it* fits.

*Line 277, above `fit = float(np.clip((best - MIN_FIT) / FIT_RANGE, 0.0, 1.0))`:*

Two things make an answer trustworthy, and both belong in the
number: how well the winner fits, and how far clear of the next one
it is. A key sitting a hair above its relative minor is still the
best reading of the notes -- it just is not a confident one.

## Judged every 50 ms, not every hop (2026-09-29)

`KeyEstimator.feed` used to average the chroma and then run `_decide` (24 profile
scores, an argsort and a standard deviation) on every analysis hop, about 190 times
a second, for a result that moves over seconds. The average and the heard time are
still updated every hop; `_decide` now runs once `DECIDE_EVERY_S` (0.05 s) of music
has accumulated, and is handed all the time owed (`_owed`), so the challenger's
hold timer counts the same seconds as before. The worst change is a key switch
landing up to 50 ms later. In the profile it was about a twentieth of the
analyser.
