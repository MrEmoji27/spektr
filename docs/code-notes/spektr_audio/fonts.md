# spektr_audio/fonts

## The Geist family (2026-11-05)

`geist-pixel`, `geist-pixel-large`, `geist`, `geist-mono` are made, not downloaded as FIGlet:
`tools/ttf_to_flf.py` turns a TrueType/OpenType/WOFF2 font into a FIGlet font of braille dots. A
dot is square (a cell is 2 x 4 dots and twice as tall as wide), so shapes keep their proportions.
Outline fonts are rasterised 8x finer and a dot is lit at half ink; a pixel font is sampled at the
centre of each dot's second design pixel, which a two-pixel stroke always covers once. The text is
drawn at its baseline on a whole dot, so the design grid lines up. Sources (npm `geist` 1.9.1):

- geist-pixel: `GeistPixel-Square.woff2 --dot 76 --pixel` (two design pixels a dot; 4 rows)
- geist-pixel-large: same, `--dot 38` (7 rows)
- geist: `Geist-SemiBold.ttf --dot 50` (5 rows)
- geist-mono: `GeistMono-Medium.ttf --dot 50` (5 rows)

Licence: SIL OFL 1.1, no reserved font name; `OFL-Geist.txt` ships beside the files (package data
`OFL-*.txt`), and each .flf says so in its comment lines.

## Bounded caches (2026-11-09)

`load` keeps 8 parsed fonts (it kept every one) and `render` 128 drawn lines (was 1024). A song uses
one or two fonts; the picker's fit probe asks for some sixty, and those are read again from disk
when wanted. A parsed font is a few hundred kilobytes, so unbounded was megabytes for nothing.
