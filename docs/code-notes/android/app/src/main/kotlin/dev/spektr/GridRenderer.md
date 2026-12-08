# `android/app/src/main/kotlin/dev/spektr/GridRenderer.kt`

## GridRenderer

The grid, drawn by the graphics chip.

The Compose painter typeset every run of same-coloured glyphs with its own drawText call: about
12 ms of the UI thread per frame on a braille mode, which capped a busy mode near 45 fps and made
120 out of the question. Here every glyph a mode uses is drawn once into an atlas texture; each
frame uploads one small texture saying, per cell, which glyph and which two colours; and one
shader paints the screen in a single draw. The CPU cost of a frame is a loop over the cells.

Braille, the block elements and the box-drawing lines are drawn as geometry into the atlas, not
typeset, so they fill their cells exactly and join their neighbours. Everything else comes from
the grid font, centred in its cell.

Smooth frames (one index per pixel) take a second shader that looks the palette up per texel and
blends between texels, so a Chladni line is a curve. Glow is a blur of a quarter-size copy of the
picture, screen-blended on top: two small textures, three cheap passes.

## glow

blur radius in px; 0 is off

## xcProg

Crosscurrent: every dot, into dotTex

## dotsProg

a dot texture drawn as braille cells

## dotFbo

A dot mode's own picture, one texel a dot: r lit, g shade.

## atlasTex

The atlas: one slot per glyph, slotW x slotH texels, R8.

## nextSlot

slot 0 is blank

## glowFbo

Glow: quarter-size picture and its blur.

## draw

The picture, to the screen.

Brightness is read here, per drawn frame, not carried in with the frame: the start and
stop fades are a function of the clock (CaptureController.brightness).

The same picture at a quarter of the size, blurred twice, screened on top.

screen: a + b - ab

Round dots as circles: the font's ● sat right of its advance, so the slot cut its
right edge, and the squeeze to a 2:1 cell made it an oval (2026-11-07, Lyrics' dots).

● ⬤

•

▀

▁..█

▉..▏

▐

░▒▓

▔

▕

quadrants: bit 0 upper left, 1 upper right, 2 lower left, 3 lower right

## ensureAtlas

Clear the whole atlas: a stale glyph in a reused slot would show up as the wrong letter.

## drawSlot

Baseline so ascent..descent sits centred in the cell. At -fontMetrics.top (the
tallest glyph's top, above the ascent) the line sat low and `_`, which hangs under
the baseline, fell off the bottom: figlet letters lost their top and bottom strokes.

Centred by the advance, as a terminal does; but a glyph whose ink would run past the
slot is moved back inside it, or the slot cuts that edge off.

## QUADS

▖ ▗ ▘ ▙ ▚ ▛ ▜ ▝ ▞ ▟

## XC_FS

Crosscurrent, one fragment a dot. The same tests as scenes.crosscurrent asks of index lists
of dots, asked here of each dot alone: on its spoke, in a ring of either stream, in the hole.
The numbers in uP are spektr_audio.modes.scenes.crosscurrent_gpu's; read by index.

## DOTS_FS

A dot texture drawn as the braille cells the terminal would show: each dot a disc where
GridRenderer's braille glyphs put theirs, the cell coloured by its brightest dot through
the contrast walk (uRamp: its two ends on the palette).


## LANTERNS_FS and runGpuField (2026-11-24)

The user: the scenic modes look weird on the tablet, and then "make sure these modes are as
detailed as the screen size is available". Lanterns, drawn by the engine in cells, had a third of
the terminal's dots and cost 4-7 ms of Python a frame, so double detail was out of reach.

Now the engine sends 97 floats a frame (`planes == 7`) and `LANTERNS_FS` works out every dot at
`GPU_DOT_PX` (2) screen pixels a dot: 1280x768 dots on the tablet. The scene's formulas are
`lanterns._scenery`'s and `_heat`'s, asked at fractional design dots, so a ridge, the moon and a
lantern are as fine as the screen; the dither grain and the stars come from a PCG hash (a
one-round hash of a linear mix showed waves). The output is a palette index per dot (255 where
none is lit) written straight into fieldTex through `lanFbo`, and FIELD_FS draws it as any field,
glow included. `picture` reads the field's size from fieldW/fieldH, not the frame.

Measured on the tablet: 60 fps, render 1.6 ms (was 6.7 at a third of the detail), engine 0.4 ms
a frame (was 3.5).

## Many GPU field scenes (2026-11-24)

`GPU_FIELD_SHADERS` maps the id a `planes == 7` frame carries in its header's `h` to the scene's
shader and float count: 1 Lanterns (97), 2 Breakers (135). One program each, built at surface
creation (`gpuProgs`). Breakers on the tablet: 60 fps, render 1.5 ms, engine 0.4 ms a frame.

Lighthouse is id 3, 217 floats. A float array can take a whole uniform vector a float on some
drivers, and ES 3.0 promises only 224, so a shader that declares `uQ` gets its floats as vec4s
(`gpuQuad`, `glUniform4fv`) and reads them through `P(i)`. Each scene's program is built on its
own: a shader the driver refuses costs that scene its GPU path only. Found the hard way: a local
called `half` (reserved in GLSL ES) stopped the renderer and blanked every mode;
`tests/test_android_shaders.py` now checks every shader for reserved words.

Skyline is id 4, 81 floats, and the first scene with textures. It is drawn at the size the engine
built it (`OWN_SIZE_SCENES`: the field's size comes from floats 0 and 1, not the view), one texel
a dot. `uploadSkyline` cuts the frame's bytes: the windows' light into an R8 texture 256 wide
(every frame), and, when sent, the town into RGBA8 and the window ids into RG8 (16 bits, low byte
first). Units 3 to 5 (`uTown`, `uIds`, `uWin`). A new GL context has no textures, so
`onSurfaceCreated` sets `EngineManager.gpuSurfaceNew` and the engine sends the town again.

Static Shooting Star is id 5, 513 floats (`uQ[129]`), drawn at `GPU_DOT_PX` like Lighthouse.
Trails are lines worked out per fragment for each of up to 40 meteors; the stars flash by a
hash on the tenth-second tick and settle over the next five.

## Detail for the screen (2026-11-24)

A GPU scene's dot size is no longer a fixed 2 px. Each scene starts at `START_PIXELS` (2.2 M) for
the screen: the tablet at 1.34 px a dot, a 1080p phone at one. `EXT_disjoint_timer_query` times the
scene's pass (three queries, read when they answer, so the CPU never waits). `steer` keeps an
average and every 30 answers makes dots 12% bigger over 40% of a frame at the chosen rate
(`GPU_SHARE`, 2.5 to 7 ms), 6% smaller under half of it. Sizes are kept per scene until the surface
changes size. Measured on the tablet at 60 fps: native pixels cost 8 to 10 ms and still held 60;
2 px cost 3 to 5.6. Steered: Lanterns 1.5 px, Breakers and Lighthouse ~2, Skyline's own size.
`EngineManager.fixedDotPx` forces a size: the debug `--ef dotpx`, else the scene detail setting
(sharp 1, balanced 1.6, light 2.5; auto steers). No timer extension: the start size stays.

Skyline's design multiplier comes from the screen (`EngineManager.ownScale`): about as many pixels a
texel as the start size, inside the cell budget.

## The cosmos family (2026-11-24)

Ids 7 Shooting Star (`STAR_FS` again, no ridge), 8 Supernova (`NOVA_FS`), 9 Constellations
(`CHART_FS`; `uploadStars` puts its star ids and lights in the textures Skyline uses, at the design
size; the bridge's town key holds the mode's name, so switching between the two sends the right
one), 10 Star Trails ([TrailsGpu]: its own passes, no `GPU_FIELD_SHADERS` entry).

`timed` wraps a pass in a GPU timer. A slot is free only at -1: Skyline's own-size marker is -2,
and before 2026-11-24 `< 0` took that as free and restarted a query nobody had read.

Seen on the tablet (2026-11-24, 60 fps each): Shooting Star 1.34 px a dot / 5 ms of GPU, Supernova
1.19 / 4.7, Star Trails 1.0 / 3.6, Constellations 1.68 / 7.5. Constellations first cost 8.8 ms at
2.9 px: `P(i)` picks a float out of a vec4 by a computed index, slow on Mali, 180 times a pixel.
Its lines are now two whole vec4s each (`uQ[4 + 2k]`) and a pixel outside a line's box skips it.
Stars in STAR_FS and NOVA_FS are one per design dot by a hash, a round dot with a soft halo: a hash
per screen dot made them a pixel each, too small to see at 1.3 px a dot.

## The fields (2026-11-24)

14 Plasma (`PLASMA_FS`), 15-17 Chladni, Chladni Flow, Chladni Extreme (one `CHLADNI_FS`, the
variant in the head), 18 Kaleidoscope (`KAL_FS`). They draw continuous where the terminal rounds
(Chladni to 12 or 8 steps, Kaleidoscope to 32 levels) and blend the 17 colour steps with a fine
noise. Kaleidoscope makes its glass from its 36 cuts a chamber (`uCut`, 144 vec4 uniforms) and
finds a fragment's number by binary search of the chamber's sorted codes (`uIds`, R32I), so the
glass's edges are straight at any detail; a 512 x 128 map showed its grid. `gpuProgs` is sized by
the largest id: ids have gaps (10 to 13 are not shaders).

Tablet, 60 fps each: Plasma 1.06 px / 3.7 ms, Chladni 1.0 / 3.6, Flow 1.06 / 3.4, Extreme
1.06 / 4.8, Kaleidoscope 1.34 / 6.2 (7.5 at 1.68 with the cuts in a texture).

19 Valentine (`VAL_FS`): the big heart from its outline (`uploadOutline`: its radius at 1024
angles, R32F, read between angles, so the curve is smooth), the small hearts as the heart curve
itself, 24 at most as whole vec4s. Its colour stays in rounded steps: in the big heart they read as
nested hearts. Tablet: 60 fps at 1.12 px / 4.6 ms.

Left on the cell path on purpose: Dither, Dither Storm, Dither Storm Extreme. Their look is the
one-bit ordered dither at dot scale; at screen detail it turns to grey noise, and the grid already
draws their dots round. The GPU would only save about 1.5 ms of CPU.

20 Locket, 21 Locket Beat (one `LOCKET_FS`): every pixel in heart radii (the locket's outline via
`uploadOutline`), the rim by the 8 bands, up to 12 rings as (heart radii, width, light, profile
power 2 or 3), continuous where the terminal reads a 1024-step table. Tablet: 60 fps at 1.19 px,
4.1 and 5.0 ms.

2026-11-25, Locket's lower arcs broke up (user). A width in heart radii is thick on the heart's
sides and thin on its lower arcs, where the radii change fastest across the screen. `LOCKET_FS`
now measures each distance against the slope of the heart radii, worked out from the formula
(scale = rad / rh(angle); the outline's slope blended between neighbouring angles) and taken
against a middle rate between the sides' and the top's, clamped 0.5 to 2: a ring is about as
thick all the way round. Tried and dropped: `dFdx`/`dFdy` (steps in 2 x 2 blocks, frayed edges),
and matching the sides' rate (every ring too heavy). GPU only; the terminal keeps its widths.

## Scenes on the GPU (2026-11-25)

22 Tunnel, 23 Tunnel In (one `TUNNEL_FS`: the pipe's spokes and ribs worked out per pixel from the
formulas `_tunnel_geometry` caches per size), 24 Warp (points path: stars where they really are,
fast ones as streaks fading back to the middle), 25 Auroras (`AURORA_FS`: the ribbon's column
profile per pixel from the bands, the sway smooth where the terminal moves whole columns), 26
Retro (`RETRO_FS`: sun, perspective floor and smooth scrolling rows, the spectrum's skyline from a
row of floats in `uTown` via `uploadRow`, up to 32 twinkling stars). Not yet seen on the tablet
(the user asked it be left alone, 2026-11-25).
27 Radial (`RADIAL_FS`: spokes by the band at their angle, blended where the terminal steps through
512) and 28 Arcs (`ARCS_FS`: a ring per band at its peak's radius, brighter by the band at its
angle); both 81 floats (`POLAR_FLOATS`). Not yet seen on the tablet.
29 Riptide (`RIPTIDE_FS`: both currents' wave lines and up to 6 shockwave bends per pixel) and 30
Twin Storms (points path: each of 520 particles a streak back along its orbit, about 0.12 s, the
terminal's short trail without a kept picture). Not yet seen on the tablet.

## Night Train, and the float table (2026-11-27)

`NIGHT_TRAIN_FS` (id 39, 193 floats as 49 vec4s). Its static data is a float table, not a texture
of dots: `uploadTable` puts any scene's table (TABLE_IDS) into `skyTex[0]` as R32F, 1024 wide, as
many rows as it needs. Python sends it only when the size is new; a frame without bytes keeps the
last one. Lines are `hw = min(0.5, 1.5 * dr / uOut.y)` design dots half-wide, so the scene is as
fine as the screen. Shaders are checked with glslang before they go to the device.

## Finer than the tablet's cells (2026-11-27)

`spektr_android.GPU_FINE`: GPU scenes the bridge builds on a finer grid, as a factor on the cells
(Night Train, Accelerando, Spider Lily, Higanbana: 3). The mode gets a copy of the context with
`w` and `h` times the factor; the shaders read the design size from the floats, so nothing else
changes. On the tablet's own 226 x 136 dots a dot was 11 px and the user found the scenes coarse;
at 3x (678 x 408) they are drawn about as fine as the terminal draws them at sixel 2x.

Crosscurrent (2026-11-28), the one dot mode, takes it too (3). `crosscurrent_gpu(ctx, fine)` puts
the factor in head slot 20; `XC_FS` scales the lengths it keeps in dots (dash 14, piece 6, inner
spoke start) by it, and the dots draw (`picture`, `isDots`) divides `uCellPx` by it, so the braille
cells and their discs are that much smaller. Lines stay a dot wide: a third as thick.
`tests/test_crosscurrent_gpu.py::test_fine_keeps_the_shape_with_thinner_lines`.

`spektr_android.GPU_THIN` (2026-11-28): thinner at the same layout, for modes whose layout grows
with the grid (Constellations: stars by area, so GPU_FINE would give eight times the stars). The
bridge calls the mode's `_gpu(ctx, thin=...)`; Constellations puts it in head slot 4 and `CHART_FS`
draws lines `0.5 * mx / thin` across, stars (and a line's end stars, now round, not a square cell)
`0.5 / sqrt(thin)` in radius. Tablet: lines 11 px -> about 3. Star Trails needs neither: `TrailsGpu`
keeps its exposure at the field's own detail (about 1.3 px a texel), lines one texel.
`tests/test_constellations_gpu.py::test_thin_draws_the_same_chart_finer`.

### `uTurn` (2026-11-29)

In `FIELD_FS`, `DOTS_FS` and `TEXT_FS`: an animated theme's turn from the frame (`FrameBuf.turn`,
0 for a still theme), added to the palette index with one turn spread across the width, `& 63`.
Write it `x / width * 64.0`, never `x * 64.0 / width`: on the TB132FU the product is worked in 16
bits and overflows at x = 1024, and everything right of that column came out black. The glsl check
cannot see it; only the tablet can.

## Unlit JP bulbs: an outline, not a lens (2026-12-09)

`JP_LED_FS` (JP Bars, JP Drift) and `JP_PULSE_FS` drew every unlit bulb as a filled lens at ramp
index `recede * 0.6`, on the idea that a lower index is darker. It is not. Ramp index is a place
on the theme, not a brightness. On ruby the lens came out at contrast 1.78 against black and the
lowest lit bulbs at 1.82: the same red, every bulb filled, a wall (the user: "its all red"). On
gruvbox the lens was brighter than the lit bars. Now an unlit bulb is its outline only (JP LED: a
rim 0.05 of a row thick; Pulse: a thin line at each end of the segment), in the measured recede
colour itself (`recede_index`, contrast 2.2). Little ink, so the lit bars carry on every theme,
like the terminal's small `·`.

Same day, after a mock of lens / outline / none, the user chose none: unlit bulbs and segments
are not drawn at all here. Only lit bulbs, lamps and peaks show. (The terminal keeps faint dots:
see the jp.py note.)
