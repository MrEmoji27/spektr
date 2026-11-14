# `modes/dotfont.py`: a 5x7 dot font

Words as dots. For modes that want letters they can size freely, move by a dot, and send out
as pixels (see [the index](../../README.md)).

Why not the 3x5 font in `lyric_line.py`: three columns cannot draw W, M or N. W reads as H.
5x7 is the smallest grid where every capital is itself. Same characters as the 3x5 font
(A-Z, 0-9, `. , ! ? ' " - : ( ) /`, space), so `lyric_line.bigify` says what it can set. A test
holds the two sets equal.

- `raster(rows, ux, uy)`: rows of text to a bool array, each font pixel `ux` by `uy` dots,
  rows centred. Also each dot's letter number, counting on across rows, for a sweep. Cached.
- `size(rows, ux, uy)`: how big that array is, without making it.
- `box`, `grow`, `shrink`: a square window sum by cumulative sums, and the two things it is
  for. No scipy.
- `rounded(mask, unit)`: blur and threshold at 0.4. Rounds the corners of big blocky letters;
  0.4 and not 0.5 so two blocks that touch only at a corner (every diagonal) stay joined.

`ADVANCE` 6 (a letter and a gap), `LEADING` 10 (a letter and three empty rows).
