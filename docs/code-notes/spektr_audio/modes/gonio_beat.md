# `spektr_audio/modes/gonio_beat.py`

Gonio Beat, third cut (2026-11-07). The user, of the second: "a variant of gonio like how it
looks, but what we have now is ugly". The rule now: it is Gonio. Same trace, same phosphor, same
colours, nothing hung around it. The beat moves the picture; it does not decorate it.

History, so nobody puts the clutter back:

- First cut (2026-11-06, chat mode): a beat clock, a ripple per beat, a comet once round per beat,
  the tempo read out three ways. It answered the clock, not the sound.
- Second cut (2026-11-07 morning): on the hit detector, each band its own effect. A graticule, a
  dotted rim, kick rings, bass dashes, mid arcs, hat sparks, a hits a second readout and a
  five-band meter. Busy, and it did not look like Gonio. Removed.

## What draws what

- The trace: Gonio's (`TAU_S` 0.14 s, `INK` 0.6 a frame at 60 fps, `LIT` 0.06, rotated 45 degrees,
  `dot_aspect` for round), at `SCOPE` (0.86) of the room instead of Gonio's 0.95, so a punch has
  somewhere to go. Inked brighter with every band lit (`1 + 0.2 * env.sum()`), as Gonio does.
- Punch: `PUNCH_LOW` (0.16) times the low band's light, `PUNCH_BASS` (0.07) times the bass band's.
  0.86 x 1.16 is the room's edge.
- Afterglow: a kick stretches the phosphor's decay up to `1 + GLOW` (2.5) times, easing back over
  `GLOW_S` (0.3 s). A hit blooms, then settles.
- Echo: a kick copies `ECHO_POINTS` (256) of the trace's points as they are, and over `ECHO_S`
  (0.55 s) draws that copy swelling to `1 + ECHO_GROW` (1.55) times and fading (ease-out size,
  squared fade). The ripple is the figure's own shape, never a circle. `MAX_ECHOES` (3).
- A change of section: one echo at full strength that swells twice as far (`CHANGE_GROW`).
- Mid, high and air hits only brighten the ink. No echo, no punch.

Only braille and blanks, every frame: it goes out as sixel pixels whole.

Without `ctx.hits` (react "beat", hand-built contexts) the onsets are the kicks.

On near-mono music (the user's acid track) the trace is a vertical line, as in Gonio, and the beat
shows as the line punching longer and its echoes stretching past it. Wide stereo shows the echoes
best. Checked 2026-11-07 frame by frame against Gonio, rendered to PNG. Desktop only
(`DESKTOP_ONLY`).

## `trace` (2026-11-08)

The whole picture-making half lives in `trace(ctx, key)`: it returns the phosphor layer (one value a
dot, echoes in) and this frame's kick. `gonio_beat` packs it to braille and colours it, as before;
goldens did not move. Lyric Gonio calls `trace` under its own scratch key, so the two never share a
phosphor.
