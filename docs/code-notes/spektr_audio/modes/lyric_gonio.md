# `spektr_audio/modes/lyric_gonio.py`

Lyric Gonio (2026-11-08). The user asked for Lyric Line plus Gonio. Picked: the trace behind the big
words, Gonio Beat's kick echoes on the trace, a slight pulse on the words. The trace takes the beat;
the words only nod.

## What draws what

- The words: `lyric_line.draw_line`, so every font, the sweep, the messages, the pause tag and the
  backdrop setting work the same as in Lyric Line.
- The trace: `gonio_beat.trace` under the scratch key `lyric_gonio`. Coloured at `TRACE_DIM` (0.5)
  of the ramp at its brightest, so a letter is always brighter than the trace.
- The ring: `_halo` marks every cell within one cell of a letter. The trace is not drawn there, so
  it never runs through or touches a letter. The words stay readable at any trace size.
- The nod: a kick sets `pulse` to its strength; it decays over `PULSE_S` (0.18 s). `PULSE` (0.22)
  times it goes to `draw_line` as `boost`. Sung letters are already at full light, so the nod
  shows on the unsung part and on letters still rising in.

No song, no lookup, paused: the trace still runs behind the message.

## Where it runs

On the desktop and on Android since 2026-11-08 (the user asked). On Android it is a stage mode
(`STAGE_MODES` in the bridge and the app): `draw_line` fills `ctx.stage` with the kick's `boost` in
the gain, the app draws the words as real text, and the grid keeps the whole trace (no ring: there
are no letters in the grid to keep it off). In `LYRIC_MODES`, so it
turns the lookup on and stays out of shuffle like the rest of the family. Name card: marquee in
alligator2, the family's font.

## Tests

`tests/test_lyric_gonio.py`: registered after TTY, words and trace both there with the trace
dimmer, nothing in the ring, the kick lifts then settles, the message keeps the trace, silence
leaves the words alone, any size draws.
