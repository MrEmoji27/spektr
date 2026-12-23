# `android/app/src/main/kotlin/dev/spektr/CaptureController.kt`

## State

[Stopping] is the grace stop: stop was tapped, the mode keeps running on the music, and the
picture leaves the way [stopKind] says, then the service ends. Tapping stop again ends it at
once. [StopKind.Morph]: the picture dissolves out like a mode change played backwards, at full
light, over [MORPH_STOP_MS]; home then morphs the mode back in at the home screen's level.
[StopKind.Fade]: a slow cinematic fade to black over [FADE_STOP_MS]; home then rises in.
[StopKind.Glide]: one motion into home over [GLIDE_STOP_MS]: the engine turns the music down
to silence (Engine.wind_down) while the light eases to [IDLE_DIM], and the home screen's name
and bar come in over it; when the service ends the picture is already home's.

## stopCompleted

Morph: full light while the picture dissolves; glide: down to home's level as the
music fades; fade: slowly down to black.

## home

Back home. After a morph the screen is empty: the light goes straight to the home level and
the engine morphs the mode in. After a whole fade the picture is black and rises back. After
a cut it settles quickly from wherever it was, no jump.

A glide ends where home starts: whatever is left of the ease runs on, no jump.

## Fade

The fade is a pure function of the clock, read by the renderers on the GL thread every frame.
The first version animated a Compose float: every step recomposed the capture screen, and each
recomposition re-submitted the view's last *kind-change* frame, seconds old, so the dimming
picture flickered back to an old frame sixty times a second. Here nothing recomposes.

## fade

One object swapped whole, so the GL thread never reads half of a new fade.

## brightness

Smoothstep: no kink at either end, so the dim neither jolts in nor lands with a bump.
The cinematic fade uses smootherstep, flatter still at both ends: it lingers at full
light, then lets go, and settles into black instead of arriving there.


## `debugLit` (2026-11-24)

Debug builds: the `lit` intent extra shows the mode at full brightness on the home screen, so it
can be shot from a desk without a capture. The home screen otherwise dims it to `IDLE_DIM`.

## homeRest (2026-11-25)

The home screen's rest as a screensaver: `REST_LEVEL` 0.7 over `REST_RISE_MS` (2.5 s), back to
`IDLE_DIM` over `REST_WAKE_MS` (0.35 s). Only when `state == Idle`, so it never fights the
brightness a capture's start or stop sets.

## `messageBrightness`

The home screen draws the picture at 0.35. A message on the stage is an instruction, not a picture, so it is drawn at
full. While the home screen rests it falls with the picture, to 0.7, to spare an OLED.
