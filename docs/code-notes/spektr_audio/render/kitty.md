# `spektr_audio/render/kitty.py`

Pixels for terminals that have kitty's graphics protocol and no sixel: kitty, Ghostty.

- `raster`: a dot frame as RGBA pixels. Same dots as `sixel.image`: `tests/test_kitty_pixels.py` decodes a
  sixel picture and compares every pixel. One table lookup across, one down: 1.8 ms at 1278x756, no C needed.
- `Pictures.show`: two picture ids in turn. The new one goes up, then the old one is deleted. No blink.
- By memory: a file in `/dev/shm`, its name in the command, deleted by the terminal once read. So files
  still there are pictures not yet read, and `behind` waits when there are two. A terminal that reads
  nothing for a second is not waited for. Memory full: that picture goes as text.
- By text: zlib, base64, pieces of 4096.
- `UNDER`: below the text and below any cell with a background of its own. A cell whose background is the
  same as the terminal's own counts as having none, so a panel's cells are also left see-through in the picture.
- `C=1` leaves the cursor alone, so a picture may end on the last row without scrolling. Sixel cannot.
