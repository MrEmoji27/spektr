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
  `ctx.onset_strength`) on top of the accents. With a tempo, only within `BIG_HIT_GRID` (0.15
  of a beat) of a beat: off-beat hats and snares fired effects between the beats and halved the
  beat contrast of onset-driven modes (Valentine, Shatter, Retro) on pop (offline probe,
  2026-11-26). A hit without the low band needs `BIG_HIT_WIDE` bands.
- `ctx.flux`: the louder of the old flux and 0.8 of the loudest band light.

With "beat" see "React beat, once a beat" below.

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
  from the main spring: one lift a beat is mild.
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


## Transient, release cap and the drop (2026-11-25)

Measured against cava and cliamp on the same songs (a screen-and-loopback rig, kept out of the repo), the
picture barely moved on the beat. The loss was here and in the analyser, not in the modes:

- `frame.transient` (analysis.py `_fast_shape`) multiplies the bars first, clipped at 1. It is
  the last 21 ms over each bar's own long window, so the kick pops and the bars dip between.
- `punch["release"]`: with `frame.tempo_bpm` over 40 the springs fall in at most
  `RELEASE_BEATS` (0.5) of a beat. The cap only speeds a spring up (motion.py `Spring.step`).
- `frame.drop_seq` moving up: `drops` +1 (an onset for every mode, JP too, since `onset_seq`
  adds `drops` before the beat-only cut), `onset_strength` 1.0 until the next accent or big hit,
  the fast attack for `DROP_PUNCH_S`, and every bar lifted `DROP_LIFT` dying over `DROP_FLASH_S`.
- The first frame a Reaction sees sets `_seen_drop` without firing: a mode switch mid-song does
  not replay an old drop. A silent frame runs none of this. With react "beat" the transient
  applies on the beat only (below); the release cap and the drop work as here.

Offline, the Void stretch, glide, bass quarter of the bars: swing 0.276 -> 0.484 of the mean;
mean 3 s after the drop over 3 s before 1.54x -> 1.69x. The whole-bar mean hides it on that track:
it sidechains, so the mids duck on every kick.

## A hit that grows into a big one (2026-11-27)

The hit detector fires on the way up now (audio/hits.md) and the strength climbs to the peak's
over a hop or two. `step` looks at a hit again while it climbs (`_seen_strength`) until it counts
as big (`_big_seq`), so the punch lands a hop after the hit at most and never twice for one hit.
Tried and dropped the same day: a 0.18 s cap on the release (p050 at 227 BPM, tempo read at 114,
hit .77 -> .80, contrast median 6.4 -> 5.0) and doubling a tempo under 125 for react (p050 .86,
contrast 3.2: slow songs punched on the off-beat). The octave is the tempo tracker's to settle.

## React beat, once a beat (2026-11-29)

Until now "beat" passed the bands as they came and fired the modes on the accents. An accent
landed within -50..150 ms of 28% of beats on 20 tapped songs and 19% of 12 playlist songs, 28-39
ms late, so the picture waited for something that mostly did not come. A hit lands by nearly every
beat, a little early.

`_beat_step`: a hit of `BEAT_STRENGTH` (0.4) or more with the clock's phase within `BEAT_WINDOW`
(0.12) of a beat, `BEAT_GAP` (0.6 beat) after the last, is the beat. It counts in `beats` (the
modes' onset), pops the bars (`frame.transient` and the hit lift, both weighted by
`exp(-since / BEAT_FADE_S)`), and takes the fast attack for `HIT_PUNCH_S`. Between beats the bars
pass as they came. With a tempo the release cap is on. No tempo: hits of `BIG_HIT` or more. A hit
still climbing is looked at again until it is taken. `ctx.hits` stays None, as before.

`_gated` says which count `onset_seq` reads. A frame with no hit reading (tests, previews) and the
`BEAT_ONLY` families keep the accents.

Bars, snappy, old beat to new (hit share, delay, beat contrast): tapped .89 36 ms 2.9 to .92 5 ms
7.9; playlist .85 45 ms 2.9 to .94 13 ms 9.8. Beats given an effect 28/20% to 84/87%, effects on a
beat 63/67% to 87/93%. Window tried at .12, .18, .25 (tighter won every measure), strength at .25,
.4, .55, lift doubled (little change). Chosen on those same 32 songs, so a bit flattering; judged
by eye against the old one in two windows. It trusts the beat clock: half a beat out, it is quiet
or wrong.

### `BEAT_PLAIN_SIDES` (2026-11-29)

The all-modes audit had Needle weaker and later on the new beat. Needle reads the left and right
levels; on 12 songs, with them lifted its biggest brightness change came 83 ms after the beat,
with them as they came 33 ms (the old beat: 50), and the beat shows as clearly (contrast 2.72,
old 2.59). VU and Stereo read the same levels and gain from the lift (8.35 and 7.40 against 3.80
and 3.71 without), so the list is Needle alone. The bars, the fast attack and the fall cap are
unchanged.
