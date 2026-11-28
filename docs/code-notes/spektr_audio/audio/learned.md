# spektr_audio/audio/learned.py

The learned beat detector, for a personal build. Releases ship no weights, so for everyone else this
file does nothing and the analyser runs exactly as before (tools/analyser_equivalence.py:
IDENTICAL, 38600 frames).

## What it is

A small causal network. Each hop it says how likely a beat, and a bar's first beat, is right now.
The beat tracker (audio/tempo.py) keeps time on it, mixed with today's hand-made strength. Why: the
tracker head to head (2026-11-28) showed spektr's clock on the off-beat for long stretches of dense
EDM, and live neural trackers well ahead of it on pop.

- **Input**: the hit detector's 40 mel bands each hop (audio/hits.py `Hits.power`, 21 ms window).
  `features`: log power less its own 3 s average, clipped (loudness does not matter), and the
  rise over two hops ago. 80 numbers.
- **Network**: a 1x1 in, seven residual blocks (kernel 3, dilations 1 to 64, ELU, a 1x1 back),
  a 1x1 out to two sigmoids. It sees about 1.4 s back, never ahead. Width 48: 69k weights.
- **Live**: `Stream.step` keeps a ring of each block's past inputs and does a few small matrix
  products: 150 us a hop on the laptop (under 3% of a core). `Model.run` does a whole song at
  once; tests/test_learned.py holds the two equal, features and network both.
- **Weights**: `learned_beats.npz` in the config folder. `load` gives None for no file or a bad
  one. Never in the repo, never in a release.

## The hook (audio/analysis.py)

`Analyser._learned_step`: loads once, on the first hop; feeds the hit detector's power through
`Stream.step`; three hops in a row over `LEARNED_BUDGET_S` (2 ms) switch it off for the session.
The hit detector now runs before the onset detector in a hop, so the activation is ready when the
tracker is fed (frames unchanged). `OnsetDetector.feed` gives the tracker
`LEARNED_MIX` (0.3) x activation + 0.7 x today's `beat_env`. The tracker's lead
(`BeatTracker.lead_s`) becomes `LEARNED_LEAD_S`: the activation lags a beat about 4 ms, the
hand-made flux 20 ms, mixed the same way. Silence resets the stream. `SPEKTR_NO_LEARNED` switches
it off.

## How it was made (tools/learnbeat/)

`decode.py` (a song folder to 48 kHz WAVs, names kept in the data folder only), `label.py`
(Beat This! beats and downbeats, the teacher), `features.py` (spektr's own Analyser over every
song, hop by hop, at 48 kHz), `train.py` (PyTorch; tempo-stretch 0.85-1.18 and level
augmentation, dropout 0.15; best epoch picked on a tenth of the training songs), `eval.py`
(held-out songs through the real BeatTracker, against the teacher and the hand taps).
Data lives in `$SPEKTR_LEARN` (default ~/spektr-learn).

## Where it stands (2026-11-28)

173 songs (100 RWC pop, 15 RWC other, 2 EDM, 56 from the user's playlist), 41 held out. With the
0.3 mix, on the held-out songs: lit against the teacher 0.815 -> 0.904 (median), F 0.758 ->
0.862; against the hand taps F 0.753 -> 0.869. Four songs better by more than 0.1, two worse:
Into the Void 0.54 -> 0.35 and one RWC pop song 0.72 -> 0.57. The learned signal alone did worse
(9 songs down); the network's own peaks score F 0.72, so the network is the part to grow next.
Not installed by default: the spec says a song that gets worse is a stop sign.
