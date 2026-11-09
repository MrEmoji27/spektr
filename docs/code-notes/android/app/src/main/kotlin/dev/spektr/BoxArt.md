# `android/app/src/main/kotlin/dev/spektr/BoxArt.kt`

## BoxArt

Box-drawing characters drawn as lines, not as font glyphs.

The grid pads every glyph out to one cell and centres it, which keeps braille on the grid but
leaves a gap either side of a `─`: frames came out as dashes, the joins missing. A terminal draws
these edge to edge, so here they are drawn the same way: each character is up to four arms from
the cell's centre (left, right, up, down), light, heavy or double.

## put

Rounded corners: drawn square; at this size the curve is a pixel or two.

## draw

Draws [n] copies of [code] starting at cell ([x], [y]) of size [cw] x [ch].
A run of a pure horizontal line is one rectangle per stroke, not [n].

