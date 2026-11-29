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

## Octave: a beat has a pulse under it (2026-11-27)

The whole tapped library replayed through the tracker alone (117 songs) showed the real weak part:
32 of 100 RWC pop songs came out at double tempo. An 80 BPM ballad with hats on the eighths reads
as 160, because the eighths are a clean pulse and the prior (140) likes 160 better than 80. Double
time still lights every beat, so the old "lit" score hid it. The picture did not: with beat first,
a double clock lets every off-beat hit through the grid, and the beat over the off-beat sat near 2
on those songs, against 4 to 65 on the songs read right. Forcing the right level on them doubled
it. A lower prior fixes the doubles and halves the fast songs, so the level is now chosen on
evidence. `_octave` runs on each update for a pulse of 140 BPM or more whose half is 70 or more,
and counts the slow beat when, averaged over 2 s, all three hold:

1. **No pulse under it.** The autocorrelation at half the period is under `SUB_ON` (0.1; back over
   `SUB_OFF`, 0.2). Half a real 170 BPM beat is its eighths, and they are there (median 0.26 on the
   songs read right). Half a doubled reading is the sixteenths of a slow song, which most pop barely
   plays (median -0.03 on the doubled songs). This split them where loudness alone did not.
2. **Every other pulse stands taller** by `ALT_MIN` (1.25; kept down to `ALT_KEEP`, 1.1). Without
   it the slow beat landed on the off-beat half the time: tempo right, beats wrong, worse than
   double (four songs went from 0.97 of beats lit to 0.2-0.57).
3. **The shorter pulses are a steady train** (`WEAK_EVEN`): the weaker of each pair at least 0.3 of
   the other. Kick, snare, rest, snare stands taller on its snares, but its 1 and 3 are a kick and a
   rest, not eighths. Without this, the 150 and 174 BPM backbeats in `tests/test_tempo.py` came back
   at half.

A flip sets the period and measures the phase fresh. The alternation is capped at `ALT_CAP` (3): one
silent gap on a synthetic beat once made it a hundred-million-fold, and the average never came back.

Measured on the replay (`lit` counts double as fine, so the level is counted on its own):

| | right level | double | half | beat F (median / mean) | beats lit (mean) |
|---|---|---|---|---|---|
| 100 pop, before | 61 | 32 | 2 | 0.695 / 0.733 | 0.844 |
| 100 pop, after | 78 | 14 | 3 | 0.789 / 0.763 | 0.826 |
| 15 rwc-r, before | 10 | 4 | 0 | 0.861 / 0.801 | 0.878 |
| 15 rwc-r, after | 11 | 3 | 0 | 0.861 / 0.816 | 0.875 |

The picture, Bars against hand taps, on the 22 songs whose level changed: the beat over the
off-beat 1.99 -> 3.90 (median; better on 18, worse on 4), beats hit 0.894 -> 0.885, bass kicks hit
0.836 -> 0.799. A slow beat lets fewer off-beat hits punch and gives the bars a longer fall, so a
few beats show less; the beat stands out twice as far. On the 24-song head-to-head sample and the
three loops nothing moved but rwc-p094 (1.8 -> 4.3). The worst song: rwc-p046, a real 167 BPM song
now read at 84 (beats hit 0.90 -> 0.75).

Tried and dropped:

- **Alternation alone** (halve when every other pulse is 1.2x taller): 32 doubles -> 6, but 2 halves
  -> 10, one of them the Void EDM track. Real fast songs with a kick-snare backbeat alternate just as
  much as slow songs with eighth hats.
- **The kick deciding** (the taller pulses must carry more low band): on real songs it changed
  nothing; on the synthetic backbeat the kick and snare looked alike in the low band.
- **The range up to 240 BPM** for the 227 BPM song (rwc-p050): the prior still picks 114.

Still wrong: 14 pop songs at double (the alternation is too small to pick the beat's half, so they
stay fast on purpose: double lights every beat), 5 at 4:3 (a 90 BPM song read as 120; fixed
below), 3 at half, and the off-beat locks (rwc-p018, p038).

### The pulse under it, in the score (same day)

Five pop songs read at 4:3: a 90 BPM song as 120. The tracker had picked a lag of three quarters
of a beat (a dotted-eighth pattern), and the prior liked 120 more than 90. The autocorrelation at
the real beat was as high or higher (rwc-p081: 0.43 against 0.39); half the real beat is its
eighths (+0.3), half the 3/4 lag is nothing (-0.2). So the score now adds `SUB_WEIGHT` (0.25) of
the autocorrelation at half each lag, and `PRIOR_BPM` went 140 -> 150 to hold the fast songs, which
the new term pulls toward half.

| 100 pop | right level | double | half | 4:3 | beat F (median / mean) | beats lit (mean) |
|---|---|---|---|---|---|---|
| octave rule alone | 78 | 14 | 3 | 5 | 0.789 / 0.763 | 0.826 |
| plus the score term | 79 | 18 | 3 | 0 | 0.809 / 0.779 | 0.844 |

The 4:3 songs go to double, not to the tapped tempo: double lights every beat, 4:3 lights a third.
rwc-r: F 0.816 -> 0.809, lit 0.875 -> 0.855. The picture on the 12 songs that changed: beats hit
0.838 -> 0.859 (mean; better on 5, worse on none), the beat over the off-beat 3.60 -> 3.83, bass
kicks hit 0.724 -> 0.746. Loops identical. Weight 0.5 got more songs to the right level (87) but
halved the fast ones.

What stays wrong, and why it is left:

- **The off-beat locks** (rwc-p018, p038, p085, p074; tempo right, the clock half a beat off).
  On these songs the off-beat is louder than the beat in nearly every band; only the lowest band
  (the kick) points at the beat (p018: 2.05x). But on 38 of 100 songs read right the low band
  points at the off-beat (bass on the "and"). Blending the kick into the phase choice fixed 2 and
  broke 8 at its best weight. People tap these beats from the harmony and the words; a loudness
  tracker does not see them.
- **Fast songs read at half** (rwc-p041 200, p050 227, r012 200). Doubling a reading when the pulse
  under it is strong and even was the obvious rule. On both measures (the autocorrelation at half
  the lag, how much taller the beat is than its half) they sit among the songs read right at
  100-115. No line separates them.
- **The halving's own misses**: rwc-p085 halved onto the off-beat (beats lit 0.97 -> 0.30), rwc-p046
  a real 167 BPM song halved (0.73 -> 0.42). Against about 17 songs the rule put right.

## `lead_s` per tracker (2026-11-28)

`LEAD_S` became each tracker's `lead_s` (still 20 ms by default): the learned beat detector's
activation lags a beat less than the hand-made flux, so the analyser gives its tracker
`LEARNED_LEAD_S` when weights are loaded. `set_rate` keeps it when it rebuilds the tracker.

## `PHASE_JUMP`, `PHASE_HOLD` (2026-11-29)

A correction of near half a beat is usually a few bars of loud off-beats (a build, a hat pattern),
not a clock that was wrong. With a held tempo (period within 5% of the last), a phase error past
``PHASE_JUMP`` (0.4 of a beat) is ignored until ``PHASE_HOLD`` (16) updates running ask for it,
4 s at ``UPDATE_S``. Anything smaller, a new tempo, an octave flip or a lost lock starts the count
again, and a new tempo takes its phase as it comes.

Chosen on 75 hand-tapped songs from 74 single changes, the only one that held everywhere; 40
holdout songs and 56 playlist songs after:

| set | beats lit | F | songs better / worse |
|---|---|---|---|
| tune 75 | .859 to .872 | .800 to .816 | 6 / 0 |
| holdout 40 | .820 to .838 | .751 to .771 | 5 / 1 |
| playlist 56 | .760 to .768 (noise) | .696 to .710 | 7 / 3 |
| all 171 | .818 to .830 | .754 to .771 | 18 / 4 |

(better or worse: a song moving more than .05.) Every cell of the grid hold 6..48, jump 0.2..0.45
was positive on the tune songs. 16 / 0.4 was preferred among five after seeing holdout and
playlist; the five differ little. Hold 20, jump 0.3 peaks higher on tune and hurts more songs.
