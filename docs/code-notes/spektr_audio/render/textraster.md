# `spektr_audio/render/textraster.py`

Text to a grey coverage mask with Windows GDI through ctypes. `DrawTextW` gives shaping, right to
left and font fallback for free: Hindi, Urdu, Japanese, Malayalam, Korean, Tamil all came out
right with Segoe UI asked for (2026-11-30). Pillow here has no raqm, so it cannot shape.

Very big type: from about 280 px GDI stops smoothing. From 200 px a line is drawn twice as
big and averaged down (`_draw`): three times took 40 ms a line.

Windows only: `available()` says so, and the modes fall back to the grid. Masks and sizes are
cached, oldest out first. Fonts are made once and kept.

## `unload`

Let a loaded font file go (RemoveFontResourceEx, FR_PRIVATE) after dropping every font made, so
the file can be moved or deleted: a preview kept or dropped, a downloaded font removed. On this
Windows the file was not locked while loaded; unloading keeps GDI from drawing a family whose
file is gone.
