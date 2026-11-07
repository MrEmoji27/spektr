# `spektr_audio/react.py`

The hits into the picture (2026-11-07), one `Reaction` per picture: the desktop widget
(`AudioVisualizer._tick`) and the Android bridge (`spektr_android.py`) both call `step` once a
tick, before the springs, and build the mode's `Ctx` from `seq`, `strength` and `flux`.

With the `react` setting on "hits" (the default):

- Bars. Each hit band's light (`frame.hits.env`) lifts the display bands in its range by
  `HIT_GAIN` (0.25 low down to 0.12 air) of the way to the top. The display bands' centres are
  `Analyser._band_hz`; mapped to the hit bands by `HIT_EDGES_HZ`.
- Speed. For `HIT_PUNCH_S` (60 ms) after a hit the springs attack in `HIT_ATTACK_S` (30 ms),
  a third of snappy's 90 ms. Snappy could not finish rising between sixteenths at 160 BPM.
- Effects. A hit at `BIG_HIT` (0.65) or more, in the low band or across three, at least
  `BIG_HIT_GAP_S` (120 ms) after the last, counts as an onset (`ctx.onset_seq`, `ctx.onsets`,
  `ctx.onset_strength`) on top of the accents.
- `ctx.flux`: the louder of the old flux and 0.8 of the loudest band light.

With "beat" the targets pass as they came and `seq` moves with the accents alone: the picture is
0.7.0's.

Tuned on the user's acid track, Bars, 4 s at 62 s and at 150 s, through the real widget
(`tests/reactivity.py`'s driver): frame-to-frame motion 0.026 to 0.056, effects 7 to 15-24 in
4 s. Gains of 0.45/0.35/0.35/0.30/0.25 with `BIG_HIT` 0.5 fired effects 8 times a second, too
busy for beat-first. The mean bar height went 0.32 to 0.48-0.53 and lower gains barely moved it:
most of it is the fast attack reaching levels the slow springs never did.

`tests/reactivity.py`'s `lost` counts accents that never reached the mode; with hits more can
arrive than were published, so it is `max(0, ...)`.


## Lift by the pop (2026-11-07, later)

The lift is `gain x clip(env - 0.6 x avg)`, `avg` each band's light over `LIFT_AVG_S` (0.5 s), not
`gain x env`: at 14 hits a second the lights barely go dark, and the plain lift was a steady extra
loudness. Each hit still pops. On the acid track it moved Bars' mean only 0.53 to 0.50 (the rest is
the fast attack reaching true peaks), with frame-to-frame motion 0.056 to 0.059.


## The fast attack on big hits only, and the plain spring (2026-11-07, fields family)

- `HIT_PUNCH_S` now follows the big hits only (the ones that fire mode effects). On every hit,
  14 a second on dense acid, it ran most of the time and the springs rode the peaks: Bars' mean
  0.50 against 0.32 without hits. Now 0.445 and 0.37 on two passages, motion still 1.7-1.8x.
- `Plain`: a second spring on the bands as they came, stepped only with react "hits". The widget
  and the Android bridge take `ctx.energy` from it, so energy stays loudness, not loudness plus
  lift. `bands_for` hands the `POST_GROUPS` families (fields) these plain bands too: their own code
  reads the bands as loudness, and they react through `hit_post` instead. With "beat" both come
  from the main spring as before.
- Measuring trap: a script that builds two widgets one after another must reset its patched
  clock first. The second widget's `_t0` was the first run's end, its `ctx.t` went negative, and
  every mode animated on `ctx.t` (Plasma) looked different for no reason but run order.


## Beat-only families (2026-11-07)

`BEAT_ONLY` ({"jp"}): their effects fire on the accents only, with react "hits" too. The JP modes
play the beat (JP Sequencer's pad show on every beat), and big hits between the beats sank JP
Sequencer's and JP Panel's "the beat shows" ratios under their floors (0.99 against 1.0, 2.3
against 2.4). `onset_seq(frame, m)` and `onset_strength(frame, m)` take the mode; the widget and the
Android bridge count the accents alone every frame (`_accent_onsets`, `_last_accent_only`) beside
the full count, so switching between a JP mode and any other never hands over a burst.
