# `spektr_audio/ui/splash.py`

The startup screen (2026-10-03). spektr had none. The user agreed to one on these terms: about
a second, shown while the audio opens so it adds no wait, any key skips it, off under
barebones, its own setting.

## What it draws

`spektr` in the biggest font that fits (`art`, trying `FONTS`: ANSI Shadow, Elite, RubiFont,
Pagga, then spaced capitals). The letters build left to right over `BUILD_S` (0.45 s) behind a
bright head, then each column is lit from the floor up to its band's level, in the theme
ramp; the unlit part is the theme's text colour mixed into the background (30% on dark
backgrounds, 45% on light ones, where 30% was too faint to read). Before any sound the levels
are a moving sine, so it is never still. Under it: a one-row spectrum in eighth blocks, the
tagline, and `v0.6.5 · <source>` with a spinner until sound flows, then `listening`.

## When it goes

`ready()` is the capture ring having been written to at all (`ring.written`), which means
the device is open and samples arrive, silence included. It starts leaving at
`MIN_S` (0.9 s) if ready, or at `MAX_S` (2.5 s) regardless, fading over `FADE_S` (0.25 s) by
setting `styles.opacity` from its own 60 fps timer, then removes itself.

Any key: `Spektr.on_event` calls `leave()` before the bindings run, so the key is not eaten;
pressing `m` on the splash skips it and changes the mode. A click skips it too.

## Wiring

- Yielded last in `Spektr.compose`, on the `overlay` layer, so it is there on the very
  first frame and the header and footer are under it.
- `Spektr.splash_up` is true until it is gone; `AudioVisualizer._painting_directly` checks it
  as it checks `banners_up`, so the direct writer does not paint over it.
- `_wants_splash`: the `splash` setting on, barebones off, and not a headless run (tests and
  pilots), unless `splash_headless` is set on the app, which the splash tests do.
