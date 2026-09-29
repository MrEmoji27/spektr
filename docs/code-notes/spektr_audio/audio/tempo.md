# `spektr_audio/audio/tempo.py`

Notes for the beat tracker (see [the index](../../README.md)).

## Why it replaced the old one (2026-09-27)

The old tempo came from the median gap between detected onsets, and the phase
from the last onset. Any irregular onset pattern (syncopation, fills, off-beat
hats) failed its "regular enough" check and dropped the tempo to 0. On the
RWC-R tune songs, scored at live speed, it found only 5-20% of the beats on
4 of 10 songs; median beat F was 0.56-0.58.

## How it works

`BeatTracker.feed(strength, now)` takes the onset detector's per-hop spectral
flux (`OnsetDetector.flux`, 0..1, about 187 a second) and keeps the last
`ENV_S` (8 s) of it.

Every `UPDATE_S` (0.25 s), once it has `MIN_S` of history:

1. **Tempo.** Autocorrelation of the envelope (via FFT). Each candidate lag in
   the tempo range (60 to 210 BPM, `TEMPO_MIN_S`/`TEMPO_MAX_S` in
   `analysis.py`) scores `ac[lag] + 0.5 * ac[2 * lag]`, times a log-Gaussian
   preference centred on `PRIOR_BPM` (140) with `PRIOR_OCTAVES` (0.9) width.
   The peak is refined by parabolic interpolation.
2. **Holding on.** A new tempo within 5% of the current one is blended in; a
   different one must score `SWITCH_RATIO` (1.15x) better than the held one to
   take over, so the tracker does not flip between octaves.
3. **Confidence.** The autocorrelation height at the chosen lag. Acquiring a
   lock needs `ACQUIRE_MIN` (0.15); keeping it needs `LOCK_MIN` (0.11), and it
   is only dropped after `LOSE_AFTER` (3) weak checks in a row. Measured: white
   noise peaks at 0.092; the weakest song (a 70 BPM ballad) sits at 0.10-0.25.
4. **Phase.** A comb: for each offset within one period, the envelope summed
   at that offset and every period before it over `COMB_S` (4 s), recent beats
   weighted more (`COMB_DECAY`). The best offset is where the last beat was.
   The running clock is nudged toward it by `PHASE_GAIN` (0.3) of the error, so
   single stray hits do not yank it.

Between updates the phase advances with time, so beats are predicted, not
waited for. `LEAD_S` (20 ms) is added to the published phase: flux peaks a
little after a hit starts, and on real music the beats came out about 20 ms
late without it.

`QUIET_*`: if no onset above `QUIET_LEVEL` has arrived for `QUIET_BEATS` (2)
beats, the tracker reports no tempo, so visuals stop beating into silence or
after a song ends; its internal lock is kept, so it picks up at once when the
music returns.

## Results (offline check on the 10 RWC-R tune songs)

Median beat F 0.58 -> 0.96. Remaining failures: a 70 BPM ballad tracked near
double (F 0.5), and one song locked to the off-beats (F 0.26). `PRIOR_BPM`
(140) was chosen on the tune songs; the 5 holdout songs are the check.

## Tests it moved

- `tests/test_tempo.py`: noise and irregular note streams still report no
  tempo (the acquire threshold).
- `tests/test_jp_music.py`: JP Panel's beat response baseline 3.9 -> 3.0; its
  playhead now leads by `LEAD_S`, and the harness keys on detector frames that
  arrive about 30 ms after the true beat, so it reads lower there while being
  closer to the real beat.
- `tests/test_fireworks.py`: a salvo exactly on the beat grid at the very end
  of the clip is no longer counted against it.

## Low-band phase lock (2026-09-28)

Some songs locked to the off-beats: hats and snares dominate the full-band
onset signal, and the comb found them. The detector already computes a
low sub-band flux (the lowest eighth of the bands: kicks and bass,
`OnsetDetector.low_flux`); the tracker keeps it as a second envelope and the
phase comb uses `full + LOW_WEIGHT * low` (`_phase_env`). Tempo still comes
from the full envelope. On the 15 RWC-R songs: r006 0.26 -> 0.88, r007 0.45 ->
0.79, r010 0.62 -> 0.77; median 0.82 -> 0.86.

Tried and dropped: halving the tempo when alternate beats are much weaker
(to catch double-speed locks). It never fired on the songs it was meant for:
r003's labels count a 73 BPM pulse the song plainly moves at 146, with no weak
alternate beats, a genuine metrical ambiguity.

## A sharper signal for the tracker (2026-09-28)

With 75 practice songs (15 RWC-R + 60 RWC-P) the median beat F was 0.60, not
the 0.96 the first 10 songs showed. On the failing songs spektr found the right
number of beats but sat half a beat off. librosa, on the same audio, put its
beats on the labelled ones, so the labels were right and the evidence spektr
tracked was blurry: its onset flux (tuned for detecting single hits:
normalised, whitened) was only 1.17x stronger on the beat than half a beat
later; librosa's onset envelope was 1.3-1.9x.

`OnsetDetector._beat_strength` now builds the tracker's own signal: per band,
log energy's rise above the loudest of the last `BEAT_LOOKBACK` (4) hops,
averaged across bands, normalised by a running peak (`beat_env`). Hit
detection still uses `flux`. Measured on 25 songs, beat / off-beat contrast:
flux 1.17, this 1.72.

The low-band phase help (`LOW_WEIGHT`) is now 0: on the RWC-P songs many bass
lines sit on the off-beats and it pulled the lock there (weight 1: median 0.60,
0.3: 0.63, 0: 0.64). The code stays, at 0, as the knob to revisit.

Result on the 75 songs (offline): median beat F 0.60 -> 0.68, bottom quarter
0.43 -> 0.61, songs under 0.5 25 -> 9, songs at 0.9 or better 8 -> 19. What is
left is mostly the tempo level (double or half) on a few songs.

## The envelopes stopped being copied (2026-09-29)

`BeatTracker.feed` used to shift both envelopes a place along with `np.roll`
and drop the new value in at the end. That copies 1500 float64s twice a hop,
187 times a second, to move one number: about 6.5% of the whole analysis.

Both rings are now twice as long as the history and every value is written at
both ends of a lap, so the last *n* values are always one contiguous slice of
memory with no copy and no allocation. The oldest-first view a caller gets is
byte for byte the array `np.roll` produced. The whole change is worth 6.5% of a
hop on its own; it is in the 25% figure in `analysis.md` along with the rest.

The autocorrelation behind `_update` is untouched. It runs every 0.25 s rather
than every hop, and it is where the maths lives.
