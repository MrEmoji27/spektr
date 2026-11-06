# `spektr_audio/modes/gonio_beat.py`

Gonio Beat, reworked 2026-11-07 ("rework the gonio mode that the chat agent made, completely").
The first cut (2026-11-06, chat mode) kept time with the beat ear's clock (the ear was removed
2026-11-07: the user wanted every hit, not a second beat clock): a ripple per beat, a
comet once round per beat, and the tempo read out three ways (BPM, BPM/60, beat-to-beat). It
answered the beat clock, not the sound. This one answers the hit detector (audio/hits.py).

## What draws what

- The trace: Gonio's phosphor (`TAU_S`, `INK`, ink per second), scaled to `SCOPE` of the room and
  thrown out by `PUNCH_LOW` x the low band's light plus `PUNCH_BASS` x the bass band's, inked up to
  2.5x brighter with every band lit.
- Each new band hit (`band_seq` moved since the last frame) starts an effect:
  - low: a solid double ring from inside the trace to the rim in `RING_S` (0.32 s), ease-out;
  - bass: a dashed ring, dimmer, half as far, `DASH_S` (0.26 s);
  - mid: an arc of 0.7-1.2 rad thrown along the stereo cloud's main axis (`0.5 * atan2(2 Sxy,
    Sxx - Syy)`: vertical for mono), either end, in `ARC_S`;
  - high, air: three and two sparks, short streaks falling in from the rim, `SPARK_S`.
- `MAX_RINGS` (2) of each ring kind at once: on the user's acid track (~13 hits a second) the
  first tuning (0.42 s rings, no cap) stacked four to six rings into a target.
- The rim: dotted, `0.10 + 0.25 * tone` bright, solid and bright for `FLASH_S` after a change; a
  change also cuts the phosphor to a quarter (the old section's trail goes).
- Corner (not bare, 22x5 and up): `hits/s` (`density`) and a five-band eighth-block meter.

Without `ctx.hits` (hand-built contexts) the onsets stand in as low hits.

Checked 2026-11-07 on the user's track (acid polyvox, 118-123 s) through the real analyser,
frames rendered to PNG: shockwaves on the kicks, dashed rings on the 303, sparks on the hats.
Desktop only (`DESKTOP_ONLY`).
