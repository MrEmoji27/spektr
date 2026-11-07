# `spektr_audio/ui/splash.py`

The startup screen (2026-10-03). spektr had none. The user agreed to one on these terms: about
a second, shown while the audio opens so it adds no wait, any key skips it, off under
barebones, its own setting.

## What it draws

`spektr` in the biggest font that fits (`art`, trying `FONTS`: ANSI Shadow, Elite, RubiFont,
Pagga, then spaced capitals). Each column is lit from the floor up to its band's level, in the
theme ramp; the unlit part is the theme's text colour mixed into the background (30% on dark
backgrounds, 45% on light ones, where 30% was too faint to read). Under it: a one-row spectrum in
eighth blocks, the tagline, and `v<version> · <source>` with a spinner until sound flows, then
`listening`.

The levels: a moving sine until the music shows (`_spring.x` above 0.01 once), then the music,
crossfaded over `BLEND_S` (0.3 s), and it never flips back. A hard switch dropped the graph to the
springs' first, near-zero frame, a visible collapse.

## The animation, on the splash's clock (2026-11-07)

Times count from `build_from`, the clock when the audio devices are open.

1. Wait. The whole name in the quiet colour, still. This frame is on screen through the
   `Capture.start` stall, about 0.45 s. Nothing can move then: the main thread is held.
2. Build, `BUILD_S` (0.7 s). The sweep crosses left to right, eased in and out (`_smooth`, a
   smoothstep), a bright head and `TRAIL` (4) columns of afterglow mixed toward the text colour.
   Behind it the letters show the music. The meter row grows with it (blank ahead, so the row
   keeps its place in the centre). The tagline comes up out of the background.
3. Glint, from `GLINT_AT` (0.72 s) for `GLINT_S` (0.35 s). One slanted band mixed 85% toward the
   text colour runs across the name, as in the installer's logo (install.ps1 `LogoFrame`).
4. Beat. All through, a new `onset_seq` on the visualiser's `_frame_data` sets `pulse` to 1; it
   dies over `PULSE_S` (0.12 s) and lifts the graph and the colours by a quarter of it.
5. Cut, at `MIN_S` (1.15 s) after the build started if sound flows. The visualiser starts
   building under it at `leave()`, and `EXIT_S` (0.08 s) later the splash is removed.

Measured 2026-11-07 in Windows Terminal (a trace wrapper in a fresh `wt.exe` window): 60 frames a
second through all of it, 1.4 ms a render on average, 3.6 ms at worst. Synchronized output (DECSET
2026) is on from the first frame: spektr asks (`_ask_for_synchronized_output`), and Textual wraps
every frame once the terminal says yes. About 1.8 s from start to cut.

## When it goes

`ready()` is the capture ring having been written to at all (`ring.written`), which means
the device is open and samples arrive, silence included. `opened()` is `capture._running` (set
once `Capture.start` returns, after the stall) or `stop_asked`. The sweep starts at `opened()`,
or at `HOLD_MAX_S` (0.8 s) of real time if that never comes. The splash leaves at `MIN_S` after
the sweep started if `ready()`, or at `MAX_S` (2.5 s) of real time regardless.

Its own clock (`Splash.clock`) moves by the real gap between ticks, but at most `STEP_MAX_S`
(0.05 s) a tick, so a stall slows it for a frame instead of jumping it.

History, so nobody does these again:
- 2026-10-03: wall clock, 0.45 s build. It was over before the second frame (the stall).
- 2026-11-06: a cap of 1/30 s a tick. At 60 ticks a second that is fine, but any tick late past
  33 ms lost time, and under startup load the sweep ran in slow motion: "it lags".
- 2026-11-06: the sweep started on the first tick, ran 0.05 s, froze through the stall, then went
  on. The user saw it as a stutter in the draw. Hence `build_from`.
- Exits tried and dropped: an opacity fade (Textual blends toward the flat background, so it
  faded to an empty screen and the picture popped in) and a lift off the top through
  `styles.offset` (the user: a gimmick). It cuts now.

`Splash.covers` (up and not yet leaving) is read through `Spektr.splash_covers` by
`AudioVisualizer._tick`, which then steps the springs (the splash draws from them) and builds
no picture.

Any key: `Spektr.on_event` calls `leave()` before the bindings run, so the key is not eaten;
pressing `m` on the splash skips it and changes the mode. A click skips it too.

## Wiring

- Yielded last in `Spektr.compose`, on the `overlay` layer, so it is there on the very
  first frame and the header and footer are under it.
- `Spektr.splash_up` is true until it is gone; `AudioVisualizer._painting_directly` checks it
  as it checks `banners_up`, so the direct writer does not paint over it.
- `_wants_splash`: the `splash` setting on, barebones off, and not a headless run (tests and
  pilots), unless `splash_headless` is set on the app, which the splash tests do.


## Late frames, 2026-11-07 debug pass

Traced in a real terminal after the hits work: 2-3 frames of 26-55 ms in the animation. At the
sweep's start: the analyser catching up on its backlog right after the devices open, so the sweep
now also waits for the first sound (`ready()`, ~0.1 s later, same `HOLD_MAX_S` fallback). At
~1.1 s: the start-up status (`action_show_status`, set for 1.5 s after mount) now fell inside the
longer splash; `Spektr._show_status_after_splash` waits until it is gone. Two traces after: none.
