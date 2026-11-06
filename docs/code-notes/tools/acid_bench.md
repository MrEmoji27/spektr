# `tools/acid_bench.py`

Synthetic acid with the answer key written down as it is made (2026-11-07): the song library has
no acid in it. A saw through a 24 dB resonant low-pass on sixteenths with accents, rests and
slides, the cutoff swept; kick on the beat, claps on two and four, closed hats on sixteenths, open
hats off the beat; the line alone for four bars, everything, a breakdown with no kick and the
filter opening, everything again. Three seeds and tempos (128, 138, 122 BPM).

It replays each track through a real `Analyser` offline and scores the old onsets and the hits:
recall per kind of hit, recall and precision over all of them (within 35 ms, after each
detector's median delay), and the changes found against the three true ones.

`--wav DIR` writes the tracks to listen to. Needs scipy; spektr does not.
