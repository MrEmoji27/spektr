# `spektr_audio/shaders/`: the glow, for terminals that run a shader

Two files, one glow. `glow.hlsl` is for Windows Terminal (`experimental.pixelShaderPath`),
`glow.glsl` for Ghostty (`custom-shader`, Shadertoy style: `mainImage`, `iChannel0`,
`iResolution`). spektr does not load them. The terminal does, on its GPU, over everything it draws.
`spektr --glow` prints the paths and the settings lines (`cli.md`).

## What it does

Per pixel, one pass:

1. Read the picture.
2. Read `TAPS` (32) samples on a golden-angle spiral of radius `RADIUS` (16 px; Windows Terminal
   multiplies by its DPI `Scale`). The spiral is turned per pixel by a hash, so the gaps between
   samples never line up into ghost copies. The hash is of the position, not the time, so it does
   not crawl.
3. Each sample counts by a Gaussian of its distance (`exp(-4 r^2)`, r 0 to 1) and by a knee:
   `smoothstep(KNEE, KNEE + 0.25, max(r, g, b))`. The brightest channel, not luminance: spektr's
   purples have a luminance of 0.18 and must glow. Every dark theme's background sits under
   `KNEE` (0.15), so the background stays black.
   A sample spills only by how much brighter it is than the pixel itself: `max(c - base, 0)`.
   2026-11-07: before, it spilled whole, and a mode that fills the screen with colour (Chladni)
   glowed into itself: the field lifted and shifted colour, and the taps dragged faint copies of
   every bright line beside it ("ghosting and wrong coloured characters", the user saw). Measured
   first that spektr's own output was exact (every cell checked through a terminal emulator, 0
   wrong over 360 frames), then reproduced the shader in numpy on a Chladni frame. Dots on a dark
   background glow the same as before. 24 taps became 32 for the same reason.
4. Average, times `STRENGTH` (0.8), and screen it over the picture: `1 - (1 - a)(1 - g)`. Same
   blend as the Android app's (`GL_ONE_MINUS_DST_COLOR, GL_ONE`). It brightens and never clips.

The Android app does it properly: a quarter-size copy, a separable nine-tap blur, two passes. A
terminal gives one pass, so this is the one-pass version of the same look.

## Why not the terminal's Background

Windows Terminal passes the profile's background colour. spektr paints its theme's own background
over it, so the two differ, and subtracting the wrong one glows the whole screen. The knee does not
care what the background is, as long as it is dark.

## Rules

- The four `#define`s are the same in both files. `tests/test_glow_shaders.py` checks it.
- The HLSL compiles with `fxc /T ps_4_0` (the test runs it when the Windows SDK is there). The GLSL
  was checked by compiling it as WebGL2 with a Shadertoy wrapper.
- Light themes: everything is over the knee, everything glows. Documented as "leave it off".
- Cost: 32 texture reads a pixel, every frame the terminal redraws. Fine on any real GPU.
