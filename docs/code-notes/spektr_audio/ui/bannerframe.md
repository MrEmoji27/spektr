# `spektr_audio/ui/bannerframe.py`

The frame of a plain banner, drawn by the music. `frame(inner, width, title, tag, feed, left,
ink, dim)` takes the banner's rows (picture, words) and returns them wrapped:

- top: `╭`, the title, then one tick per column from the bands (`▁`..`█`, theme ramp through
  `Palette.lit`, so the rainbow turns); a quiet column is `─` so the edge meets the corners.
- sides: `┃` lit from the floor up to the level (energy x 2), ramp colour by height; `│` dim above.
- corners: bold in the ink colour on a beat (pulse > 0.6), dim otherwise.
- bottom: `━` for the time left in the ramp, `─` dim for the time gone, the mode and theme at
  the right end.

`SIDE` = 2: the edge and one column of air each side; the banner hands it `width - 4`.
Each row is the same width (`Text.truncate(pad=True)`). Pure: no state, no Textual.
