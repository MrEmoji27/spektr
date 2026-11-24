# OledShift.kt

OLED protection. One object holding the current offset (`dx`, `dy`, screen pixels), stepped every
two seconds by SpektrScreen: `step(now, ampPx, on)` puts it on a slow orbit, `ampPx` (3 dp) times
the sines of two unlike periods, 431 s across and 307 s down, rounded to whole pixels, so it moves
a pixel every several seconds and the path does not repeat soon. Off: (0, 0).

Who reads it:
- GridRenderer: both passes to the screen (the picture and the glow) set the viewport at
  (`dx`, `dy`). Their shaders sample by texture coordinate, so the whole picture moves; the clear
  fills the strip it uncovers with the background.
- SceneRenderer: its shader works from `gl_FragCoord`, which a viewport does not move, so it gets
  `uShift` and subtracts it.
- SpektrScreen: the controls (the Crossfade of home and capture) and the lyric overlays get
  `Modifier.offset(dx, -dy)`: GL's y runs up, Compose's down. The words stay on the grid's cells.

Setting: `EngineManager.oledShift`, key `oled_shift`, on by default ("oled protection").
