# `spektr_audio/modes/conductor.py`

Written for this project (2026-10-04). One reading of the music, shared by every mode that
plays the drums: the wild family (`wild.md`, "Played by the drums") and the scenes
(`scenes.md`, "Playing the drums").

`conduct(ctx, st)` keeps its own state under `st["conductor"]` in the mode's scratch dict and
returns, for this frame:

| field | what it is |
|---|---|
| `kick`, `snare`, `hat` | this frame's hit, 0..1, by the analyser's drum guess (`ctx.drums`); a hit with no clear drum counts as a kick, as the JP LED Wall does |
| `beat`, `down` | a beat started this frame; the first beat of a bar |
| `phase`, `pulse`, `beat_s` | through the beat; `(1 - phase)^2`, or a decay since the last hit with no tempo; seconds a beat |
| `bar_beat`, `bar`, `sixteenth` | beat of the bar, bars counted, the 16th-note grid (eight steps a second with no tempo) |
| `section`, `drop` | the JP LED Wall's director (calm, build, groove, peak, break); the frame a build turns into a groove or a peak |
| `intensity` | calm .2, build .4 rising .45 more over `led_wall.BUILD_S`, groove .65, peak 1, break .12, blended 70/30 with the level, eased over 0.6 s |

The beat clock and the director are `led_wall.clock` and `led_wall.section_of`, so the wall,
the wild modes and the scenes agree on where the song is. The director's slow and fast levels
and the intensity start at the music's level on the first frame: switching to a mode never
shows a fake build.
