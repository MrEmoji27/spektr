# `packaging/make_icon.py`

Notes moved out of the code (see [the index](../README.md)). Grouped by where they sit.

## `(module)`

Generate every icon in the project from the one logo in ``assets/spektr.png``.

Run it only when the logo changes:

    python packaging/make_icon.py

The results are committed, so neither the exe build nor the APK build needs
Pillow. What it writes:

* ``packaging/spektr.ico`` — the Windows executable and installer icon, drawn
  at 512 and downsampled into every size Windows asks for, because a 16x16
  drawn directly is unreadable and a 16x16 downsampled from 512 keeps the
  silhouette. The square is rounded off and the corners made transparent: the
  logo's own field is black, and a hard black square on a dark taskbar reads
  as a hole rather than an icon.
* ``android/.../mipmap-*/ic_launcher_foreground.png`` — the mark alone, on
  transparency, for the adaptive icon's foreground layer. The logo fades its
  bars out to black, so alpha is taken from luminance and the fade survives as
  a fade rather than becoming a black smear on a launcher's own wallpaper.
* ``android/.../mipmap-*/ic_launcher.png`` — the same thing flattened onto the
  background colour, as the legacy square. minSdk is 29 so nothing should ever
  reach for it, but a launcher that does gets an icon rather than a blank.

The adaptive icon XML, the monochrome layer and the notification icon are
hand-written vectors under ``res/`` and are not generated — they are the same
mark reduced to flat shapes, which is a drawing decision rather than a
resampling one.

Sizing follows the adaptive-icon geometry: the foreground canvas is 108 units,
of which only the central 66 is guaranteed to survive an arbitrary mask. The
mark is 1.40:1, so the widest box whose *diagonal* fits that circle is 54
units across — half the canvas. Anything wider clips its own extremes under a
circular mask, and the extremes here are the cyan bar and the end of the
underscore.

*Line 54, above `BG = (0, 0, 0, 255)`:*

The logo's own field, and the adaptive icon's background layer. Kept in step
with ``res/values/ic_launcher_background.xml`` by hand — one number.

*Line 58, above `DENSITIES = {"mdpi": 1, "hdpi": 1.5, "xhdpi": 2, "xxhdpi": 3, "xxxhdpi": 4}`:*

Density buckets, as multiples of the 108-unit adaptive canvas at mdpi.

*Line 61, above `CANVAS_UNITS = 108`:*

Adaptive-icon canvas, and the width the mark is drawn at inside it.

## `load_mark`

The logo cropped to its ink, with the black field turned to alpha.

Alpha comes from luminance rather than from a colour key. Every bar in the
mark is a gradient that runs out into the background, so keying black would
cut each one off at whatever threshold was picked and leave a hard edge
where the design has a fade.

## `write_ico`

*Line 97, above `tile = on_canvas(mark, size, round(size * 0.78))`:*

A little tighter than the Android safe box: a Windows icon is never
masked, so the only constraint is that it not touch its own edges.

## `write_android`

*Line 117, above `legacy_px = round(48 * factor)`:*

The legacy square: the same mark, flattened, at the launcher's own
icon size rather than the adaptive canvas — 48 units, not 108.
