# `spektr_audio/ui/barcue.py`

Notes for shuffle "by bar" (see [the index](../../README.md)).

## `BarCue`

Shuffle's third timing, `bar` (settings: "shuffle when", "every 15 s, on the
bar"). The timer still decides *that* a switch is due; `BarCue` decides *when*
it lands, so the morph starts on the music rather than mid-bar.

When the timer fires, the app arms the cue and polls it every 1/240 s against
the analyser's latest frame (`_shuffle_tick`, `_shuffle_cue` in `ui/app.py`).
`ready` returns True on the first frame where:

- the bar phase wraps (a bar starts), if `bar_confidence >= SURE` (0.4, the
  same trust level the JP modes use);
- otherwise the fourth beat wraps, counting from the first one after arming
  (`BEATS`, 4). Bar tracking is weak on real music (bar F about 0.07 on the
  holdout), so most songs land here; counting four beats keeps the switch on
  a bar-sized step instead of the next single beat;
- or immediately, when there is no tempo (`tempo_bpm <= 0`: speech, ambient,
  silence), or once `MAX_WAIT` (6 s) has passed, so a switch is never lost.

A wrap is a phase dropping by more than half a cycle between two frames. The
first frame after arming never counts as one: there is no previous phase to
compare with. Both phases are tracked every frame, so a confidence change
mid-wait switches cleanly between the bar wrap and the beat count (the count
keeps what it has).

The bar and beat phases come from the beat clock, which predicts beats rather
than waiting to hear them, so a wrap arrives close to the real downbeat.
Bars are assumed 4/4 (`audio/bars.py`, `BEATS = 4`).

Next steps discussed (2026-09-27): phrase alignment (switch on a 4-bar group)
needs a known phrase start; an energy-aware choice of the next mode; section
changes once the real-music scores show the section detector is ready.

Changed 2026-09-29: the unsure fallback was "the next beat"; it is now the
fourth beat, since a single beat is not a bar.
