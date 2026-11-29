# `android/app/src/main/kotlin/dev/spektr/FrameBuf.kt`

## FrameBuf

One rendered frame, parsed from the bridge's wire format.

Layout (little-endian, no padding): a 12-byte header ("SPKT", version u16,
planes u16, w u16, h u16), then codes as w*h int32 (Unicode codepoints),
then cidx as w*h uint8 (foreground ramp index), then bidx as w*h uint8 —
only when planes == 3. The plane count must be honoured: dropping the
background plane of a half-block mode does not crash, it renders half-wrong.

`planes == 1` is the field format: no codes and no glyphs, just w*h ramp
indices, one per picture pixel, with [FIELD_EMPTY] for "paint the
background". The grid is the terminal's constraint, not the mode's, and
this is the same frame with that constraint taken off.

`planes == 5` (wire v3) is the scene format, and it is not a picture at
all: [SCENE_FLOATS] float32 describing what the music is doing — energy,
bands, the beat, an onset envelope — which [SceneRenderer] hands to a
fragment shader that draws the whole frame itself. `w` is the float count
and `h` is 1. Wire v2's float *height* plane is gone with the height-mapped
terrain view it existed for.

## isDots

True when this frame is a dot mode's numbers for [GridRenderer]'s shader (`planes == 6`): the
mode's state as floats, the dots found on the GPU. Crosscurrent is the first.

## SCENE_FLOATS

Floats in a scene frame. Python's `SCENE_HEAD + SCENE_BANDS`, and
the two have to move together — the layout is read by index on both
sides, so a mismatch is silently wrong rather than an error.


## planes == 7 (2026-11-24)

A GPU field mode's numbers (`isGpuField`): floats, read like `planes == 6`. Lanterns.

`h` is the scene's shader id for `planes == 7` (1 to 16); `planes == 6` keeps `h == 1`.

A `planes == 7` frame may carry bytes after its floats (`bytes`): Skyline's window lights every
frame, and its town when sent. `planes == 6` still must end at the floats.

### `turn` (2026-11-29)

A GPU frame's `h` is two bytes: the shader id below, an animated theme's turn above (0: still).
`parse` splits them, so `h` stays the id for everything that reads it.
