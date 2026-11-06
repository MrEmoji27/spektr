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
