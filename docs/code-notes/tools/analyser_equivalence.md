# `tools/analyser_equivalence.py`

Written for this project, not moved out of code (see [the index](../README.md)).

## What it is for

Every optimisation of the analyser has to be invisible. The frames a mode
draws, the beats it counts and the key it names must come out bit for bit the
same, on real songs, before and after. "Looks the same" is not a bar worth
clearing, and the test suite is not that bar: the tests assert what the
detector finds, not that it found exactly the same thing it found yesterday.
Sums reordered across a threshold, a window one element longer, a median taken
a different way, and every assertion in the suite still passes while the
picture moves by a hair nobody can point at.

So this is the bar. It takes the first 45 seconds of five songs from the
real-music library, replays each through the real `Analyser`, and writes down
every field of every frame it publishes. `--record` writes the file,
`--compare` re-runs and checks field by field with exact equality
(`np.array_equal` for arrays, `==` for numbers) and prints the first place the
two runs disagree, or `IDENTICAL: N frames`.

## Making it deterministic

Nothing here reads a wall clock. The ring is pushed in fixed blocks and drained
after each one, exactly as a capture backend would, and `_analyse_hops` stamps
every hop with `sample / rate` rather than `time.monotonic`. The push size is
a multiple of `HOP`, so no hop straddles two pushes, and the result does not
depend on how fast the machine is. That is what lets a recorded baseline stay
valid on a different day, on a different laptop.

`--publish` is wrapped rather than replaced. The real publish owns the sequence
counter; skipping it renumbers every frame and quietly turns the check into a
comparison of ones.

The songs are real and unseen: four from the RWC classical set, which is steady
and harmonic, and the first of the popular set, which is drums and a loud mix.
An optimisation that only holds on one of them has not held.

## `--time`

Milliseconds per hop, median of three passes, analysis only: the ring is
pushed outside the timed region, so this is what `_analyse_once` costs and not
what the capture thread costs. It is the number to quote when a change is
claimed to be cheaper.
