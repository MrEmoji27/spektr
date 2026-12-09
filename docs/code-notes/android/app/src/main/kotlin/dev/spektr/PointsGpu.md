# PointsGpu.kt

The points path: scenes of many particles at the screen's own detail. Owned by GridRenderer, run
from `runGpuField` for the ids in `POINTS_IDS` (Snow 11), timed and steered like any GPU scene.

A frame is `spektr_audio.modes._points.points_frame`: 65 floats (sizes, counts, lit threshold,
background id, the background's 32 numbers, the colours) and bytes (points as column, row, light,
kind; lines as two ends; the background's numbers as one texture row).

Passes into an R8 brightness picture: the background (`BG_FS[id]`, full screen), then lines and
points with `GL_MAX` (the brighter stays, as the terminal's maximum), then `OUT_FS` turns
brightness into palette indices in the field texture. A point is sized in design dots
(`POINT_VS`: reach by kind) and shaped by `gl_PointCoord` (`POINT_FS`): 0 a round dot, 1 a soft
flake, 2 a six-armed crystal with twigs, 3 a splash, 4 a spark. Places are floats, so a particle
sits between dots where the terminal rounds it to one. Lines are as wide as a design dot where the
driver allows (`GL_ALIASED_LINE_WIDTH_RANGE`).

Snow: 520 flakes at most, 16 bytes each, plus a depth a column for the drifts (`SNOW_BG_FS` reads
between columns, so the snow lies smooth). Tablet: 60 fps at one pixel a dot, 2.7 ms of GPU,
engine 0.9 ms a frame.

Rain (id 12): each drop's streak a line from its head (0.55 + 0.45 bass) fading to nothing behind
it, each splash three points of kind 3, the six glows behind the glass in `RAIN_BG_FS` (column,
row, radius, light in the background's numbers). Tablet: 60 fps at one pixel a dot, 3.2 ms of GPU,
engine 1.0 ms.

`OUT_FS` rounds each pixel's brightness up or down by a fine noise before it picks one of the 17
colours: Rain's glows showed contour rings at screen detail, now they are smooth gradients.

Ember (id 13): each spark a point of kind 4 (a spark with a halo), each column's heat the
background's numbers, the bed's top row and height its uniforms; `EMBER_BG_FS` draws the bed
(brighter with depth) and the haze (a grain lit by how high its column's heat reaches). Tablet:
60 fps at 1.1 px a dot, 3.7 ms of GPU, engine 0.8 ms.

## Tints: Christmas Tree's own colours (2026-12-10)

Float 7 of a frame set: each light came as `tint * 4 + light`. The point and line shaders split it
(`uTints`) and write `level * 10 + tint` (level 0..16 of the light times the shape) into the R8
picture, so GL_MAX keeps a pixel's brightest step and its tint. OUT_FS reads the code back and
writes `tint * 17 + level`, an index into the tree's table; no dither (the step is already taken).
17 x 10 = 170 codes: a byte holds them. GridRenderer swaps in `EngineManager.treePalette` for such
frames.
