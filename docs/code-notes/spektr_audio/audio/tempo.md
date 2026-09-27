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
