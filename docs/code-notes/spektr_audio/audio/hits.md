# `spektr_audio/audio/hits.py`

Every hit in the sound, in five bands, and every change of arrangement (2026-11-07). The user:
"a new beat detection that will recognize every beat and change in audio", for acid, where the
onset detector heard little and the modes did not react. "Songs like that are very dense in
audio information ... so I want something that can directly detect the audio information and
react to that, this will be a lot different from current beat detection."

## Why the onset detector misses dense music

Measured on `tools/acid_bench.py` (synthetic acid, every hit known): it hears 12 to 36% of them.

1. It reads the bars' spectrum: windows of 8192 and 4096 samples, 170 and 85 ms at 48 kHz. A
   sixteenth at 128 BPM is 117 ms. A note's rise is spread over most of its own length.
2. One stream, one threshold, a share (`PEAK_FRAC` 0.3) of the loudest recent rise of the whole
   sound. A 303 note's rise is small next to a kick's.
3. `_region_ok` wants a rise spread over several bins; a resonant note is narrow.
4. A slide or a filter sweep makes nothing louder.

It stays as it was: the beat tracker, the bar tracker, the drums and the accents all stand on it.

## What this does

- Its own FFT: about 21 ms (`WINDOW_S`; 1024 samples at 48 kHz), Hann, once a hop, of the
  analyser's mono. Power into 40 mel bands, 30 Hz to 16 kHz, log-compressed against a slow level.
- The rise of each mel band against the loudest of it and its two neighbours `LAG` (2) hops back
  (SuperFlux, Böck and Widmer 2013): a pitch moving one band is not a rise, a new note is.
- Averaged into five bands (`GROUPS`): low 30-150 Hz, bass 150-500, mid 500-2500, high
  2500-7000, air 7000+.
- Each band fires on its way up (since 2026-11-27, see below): the first hop its rise clears the
  median of its own last half second plus `K_DEV` mean deviations, and above `PEAK_FRAC` (0.12) of its own loudest recent rise,
  outside its refractory time (`REFRACTORY_S`, 90 ms low down to 45 ms air: a kick's pitch falls
  ~160 to ~50 Hz in its first 50 ms and a slide glides ~60 ms, each read as a second rise in the
  next band over until the slow bands waited longer).
- Bands firing within `MERGE_S` (40 ms; the bands answer 10 to 30 ms apart) are one hit: `seq`,
  `strength`, `last_groups`. Each band also has `env`, its light (`0.35 + 0.65 * strength` on a
  hit, dying over `DECAY_S`), and `band_seq`.
- `tone`: the mel-scale centroid, 0 dark to 1 bright, smoothed 50 ms. `motion`: how fast it moves.
- `change`: each band's level (in 10 dB) and hit rate (in 8 a second), the last half second
  against the last four; their mean distance over `CHANGE_MIN` (0.33) fires once, then must fall
  under `CHANGE_REARM` before it can fire again. A cosine of whole log spectra was tried first: it
  sat near 0.02 through every change. The threshold has a cliff: at 0.3 it found 8 of 9 bench
  changes with 10 extra (the slow filter sweep), at 0.4 3 of 9 with 2.

## Numbers (2026-11-07)

`tools/acid_bench.py`, three tracks, ~240 true hits each (recall / precision):

| | old onsets | hits |
|---|---|---|
| acid-7 | 0.28 / 0.92 | 0.99 / 0.72 |
| acid-11 | 0.12 / 0.91 | 0.90 / 0.91 |
| acid-23 | 0.36 / 0.88 | 0.95 / 0.69 |

Kicks and claps 92 to 100%, the 303's notes 93 to 99%, its slides 93 to 100%. The extra finds sit
~50 ms into a note: the 303's resonance sweeping down after an accent, each mel band it enters a
rise. A cap on any one band's rise and a wider SuperFlux spread were tried; neither paid.

On the user's track (acid polyvox, 4:50, ~160 BPM): old onsets 1.8 a second, hits 14.4 (the
sixteenth grid is 10.7; the 303 plays off it too). Its first change: 120.3 s.

Cost: 79 µs a hop at 48 kHz (187.5 hops a second), 1.5% of one desktop core. It was 189 µs before
the threshold was computed only on hops with a local peak and `np.roll`/`np.median`/`bincount`
gave way to slices, `np.partition` and one small matrix product. (`np.roll` also wrapped: the
lowest mel band was compared with the highest.)

## Wiring

`Analyser._analyse_once` makes it on the first hop and again on a rate change, feeds it after
the onset detector, and resets it on the gate's silence. Every frame carries a copy
(`Frame.hits`, `Analyser._hits_now`), because the analyser thread keeps changing its own.
`spektr_audio/react.py` takes it into the picture.


## Rate-independent timing (2026-11-07, debug pass)

`LAG_S` (10.7 ms) and `PEAK_S` (5.4 ms, gone since 2026-11-27) replace a lag of 2 hops and a peak window of 1 hop. A hop
is 5.3 ms at 48 kHz but 2.7 ms at 96, where precision fell to 0.61 (0.72 at 48). Now, on acid-7:
22.05 kHz R 0.99 P 0.77, 44.1 R 0.99 P 0.75, 48 R 0.99 P 0.72 (unchanged), 96 R 0.99 P 0.71.
Silence: no hits in a 3 s gap, normal at once after it.

## Fire on the way up (2026-11-27)

The bands used to fire on a local peak, confirmed a hop later. On a kick the flux is past half its
peak 7 ms in and peaks at 12; the hit came out at +18 ms. A 60 fps picture is drawn every 16.7 ms,
so +18 missed a frame and the kick showed at +33. cliamp showed it at +17.

Now a band fires the first hop its rise clears the threshold while still climbing (`_ready`: a band
re-arms once its rise turns down, so one fire per peak; the refractory times stand). For
`RAISE_S` (25 ms) after, while the rise keeps climbing, `_raise` lifts the band's light and the
hit's strength toward the peak's. Same hit, same `seq`; react.py looks at a hit again while its
strength grows, so a kick that starts at 0.5 and peaks at 0.9 still counts as big, once.

Numbers. Acid bench (tools/acid_bench.py, 3 tracks) delay 16.7 -> 6.2 ms at 48 kHz, 17.1 -> 4.6 at
96, 17.9 -> 7.1 at 44.1; F within 0.012 of before either way (48k .832/.902/.799 -> .820/.897/.794),
kick recall 0.95 -> 1.0 on track 2. Hits a second +0-4% on real songs; beats covered unchanged.
Head to head, 24 songs, Bars (docs/internal/head-to-head.md): picture latency median 11.5 -> 3 ms,
contrast 4.30 -> 6.39, bass hit 0.81 -> 0.84, bass latency 17.5 -> 10.5. Rave loop 33 -> 17 ms,
metal 24 -> 19 and hit 0.81 -> 1.0. `PEAK_S` is gone.

## Comments moved 2026-11-09 (fewer-comments sweep)

### (module)

Hits: every attack in the sound, in five bands, and every change in what it sounds like.

The user (2026-11-07): "a new beat detection that will recognize every beat and change in audio",
because on acid, with so much in it, the onset detector heard little and the modes did not react.

Why the onset detector (``OnsetDetector``) misses them, and what this does instead:

- It reads the display bands, made from 8192- and 4096-sample windows: 170 and 85 ms at 48 kHz.
A sixteenth at 128 BPM is 117 ms. A note's rise is smeared over most of its own length before
the detector sees it. Here: a window of about 21 ms (1024 samples at 48 kHz) of its own.
- It is one stream with one threshold, a share of the loudest recent rise. A 303 note rises little
next to a kick, so it never crosses. Here: five bands, each with its own threshold from its own
recent past, so a note is judged against notes, a hat against hats.
- A slide or a filter sweep makes nothing louder, so no onset. Here the rise is taken against a
frame two hops back, spread over the neighbouring mel bands (SuperFlux, Böck & Widmer 2013):
a new pitch is a rise in a new band. A sweep is a change of tone; ``tone`` and ``motion`` carry
it, and a big change of the whole sound (a drop, a breakdown) is a ``change``.

Everything is numpy, a few hundred microseconds a hop at most. ``Hits.reading`` is what a frame
carries; ``tools/acid_bench.py`` scores it on synthetic acid where every hit is known.

kick, sub

bassline, the 303's body

the 303's resonance, claps, stabs, voice

snare crack, squelch

hats, cymbals

### HISTORY_S

...against the loudest of each mel band and its two neighbours (SuperFlux): a pitch moving by
one band is not a rise, a new note is.

### HitReading

hits so far, any band

the last hit, 0..1

which bands the last hit was in

big changes of the whole sound so far

the last change's size, 0..1

brightness, 0 dark .. 1 bright (spectral centroid, mel scale)

how fast the tone moves, 0..1 (a filter sweep)

hits a second, recent

### _mel_bank

narrower than a bin: take the nearest

### Hits.__init__

Each band's mean over its mel bands, as one small matrix product.

odd: the median is one element

In seconds, not hops: a hop is 5.3 ms at 48 kHz but 2.7 at 96, where a two-hop lag and
a one-hop peak window found a third more wiggles (precision 0.72 -> 0.61 on the bench).

the last lag+1 log-mel frames

flux, oldest first

### Hits.reset

after silence, the arrangement is learned again

### Hits.feed

SuperFlux: the rise over the loudest of each mel band and its neighbours, a lag back.

### Hits._tone_and_change

A change is the arrangement moving: a band gets louder or quieter, or starts or stops
hitting. Each band's level (in 10 dB) and hit rate (in 8 a second), over the last half
second against the last four. The whole spectrum's shape barely moved when the kick
dropped out: a cosine of log spectra stayed near 0.02 through every change on the bench.

Until there are CHANGE_SLOW_S of sound, the slow side is the mean of all of it, so the
first seconds are not one long change from the first frame.

