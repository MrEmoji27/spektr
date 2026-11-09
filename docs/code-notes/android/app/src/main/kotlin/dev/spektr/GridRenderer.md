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

