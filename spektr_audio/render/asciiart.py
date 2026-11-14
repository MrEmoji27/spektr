"""Pictures as ASCII art, each character picked by its shape.

A character is not a pixel. _ is ink at the bottom, ' at the top, / runs corner to
corner. Pick by brightness alone and every edge turns to mush. So a text cell is cut in six, two
across and three down. The picture gives six numbers a cell. Every character has six numbers of
its own (SHAPES, measured from a font by tools/build_ascii_shapes.py). The nearest wins.

The method is Alex Harri's, "ASCII characters are not pixels" (alexharri.com/blog/ascii-rendering):
the six-part shape, the lookup, and the two contrast passes that keep edges sharp.
"""
from __future__ import annotations

import numpy as np

#: How many steps each of the six numbers is rounded to before the lookup. The table has
#: LEVELS ** 6 entries, one byte each, built once.
LEVELS = 7
#: How hard the contrast passes pull a part down when a brighter part is next to it. 1 is off.
CONTRAST = 2.0

#: The six parts of each character from space to tilde: top left, top right, middle left, middle
#: right, bottom left, bottom right. Ink in the part, as a share of the most any character has there.
SHAPES = (
    (0.00, 0.00, 0.00, 0.00, 0.00, 0.00),  # ' '
    (0.24, 0.26, 0.23, 0.26, 0.17, 0.17),  # '!'
    (0.55, 0.54, 0.26, 0.26, 0.00, 0.00),  # '"'
    (0.44, 0.43, 0.98, 1.00, 0.28, 0.26),  # '#'
    (0.83, 0.94, 0.57, 0.69, 0.56, 0.61),  # '$'
    (0.89, 0.11, 0.83, 0.90, 0.04, 0.57),  # '%'
    (0.62, 0.64, 0.86, 0.59, 0.53, 0.59),  # '&'
    (0.26, 0.29, 0.12, 0.14, 0.00, 0.00),  # "'"
    (0.52, 0.67, 0.67, 0.00, 0.35, 0.41),  # '('
    (0.65, 0.55, 0.00, 0.67, 0.42, 0.35),  # ')'
    (0.04, 0.05, 0.72, 0.75, 0.02, 0.02),  # '*'
    (0.09, 0.10, 0.57, 0.61, 0.05, 0.05),  # '+'
    (0.00, 0.00, 0.00, 0.00, 0.49, 0.23),  # ','
    (0.00, 0.00, 0.35, 0.36, 0.00, 0.00),  # '-'
    (0.00, 0.00, 0.00, 0.00, 0.17, 0.17),  # '.'
    (0.00, 0.81, 0.27, 0.39, 0.54, 0.00),  # '/'
    (0.63, 0.64, 0.81, 0.83, 0.41, 0.40),  # '0'
    (0.70, 0.33, 0.20, 0.43, 0.46, 0.50),  # '1'
    (0.71, 0.64, 0.13, 0.62, 0.62, 0.43),  # '2'
    (0.67, 0.69, 0.15, 0.71, 0.41, 0.41),  # '3'
    (0.38, 0.49, 0.84, 0.87, 0.00, 0.30),  # '4'
    (0.73, 0.59, 0.53, 0.64, 0.44, 0.44),  # '5'
    (0.38, 0.60, 0.83, 0.62, 0.45, 0.44),  # '6'
    (0.93, 1.00, 0.18, 0.68, 0.15, 0.19),  # '7'
    (0.69, 0.70, 0.73, 0.74, 0.46, 0.45),  # '8'
    (0.68, 0.72, 0.61, 0.85, 0.37, 0.25),  # '9'
    (0.00, 0.00, 0.13, 0.14, 0.17, 0.17),  # ':'
    (0.00, 0.00, 0.13, 0.14, 0.49, 0.23),  # ';'
    (0.00, 0.08, 0.67, 0.67, 0.00, 0.07),  # '<'
    (0.00, 0.00, 0.71, 0.73, 0.00, 0.00),  # '='
    (0.08, 0.00, 0.66, 0.72, 0.07, 0.00),  # '>'
    (0.71, 0.68, 0.16, 0.45, 0.22, 0.12),  # '?'
    (0.57, 0.64, 1.00, 0.85, 0.67, 0.58),  # '@'
    (0.43, 0.44, 0.77, 0.79, 0.33, 0.31),  # 'A'
    (0.85, 0.70, 0.80, 0.74, 0.55, 0.53),  # 'B'
    (0.60, 0.79, 0.70, 0.00, 0.40, 0.45),  # 'C'
    (0.88, 0.66, 0.62, 0.69, 0.57, 0.42),  # 'D'
    (0.86, 0.77, 0.80, 0.25, 0.55, 0.47),  # 'E'
    (0.83, 0.80, 0.79, 0.26, 0.32, 0.00),  # 'F'
    (0.64, 0.76, 0.70, 0.53, 0.43, 0.53),  # 'G'
    (0.49, 0.49, 0.81, 0.83, 0.32, 0.30),  # 'H'
    (0.74, 0.76, 0.30, 0.33, 0.48, 0.47),  # 'I'
    (0.16, 0.89, 0.14, 0.63, 0.47, 0.40),  # 'J'
    (0.50, 0.50, 0.81, 0.74, 0.32, 0.36),  # 'K'
    (0.49, 0.00, 0.62, 0.00, 0.55, 0.47),  # 'L'
    (0.83, 0.82, 0.88, 0.90, 0.31, 0.29),  # 'M'
    (0.78, 0.47, 0.87, 0.89, 0.31, 0.47),  # 'N'
    (0.68, 0.68, 0.67, 0.67, 0.44, 0.43),  # 'O'
    (0.85, 0.76, 0.80, 0.68, 0.32, 0.00),  # 'P'
    (0.68, 0.68, 0.67, 0.67, 0.55, 0.92),  # 'Q'
    (0.88, 0.75, 0.81, 0.80, 0.32, 0.35),  # 'R'
    (0.66, 0.65, 0.46, 0.49, 0.45, 0.43),  # 'S'
    (0.88, 0.89, 0.29, 0.33, 0.15, 0.16),  # 'T'
    (0.49, 0.49, 0.63, 0.63, 0.44, 0.43),  # 'U'
    (0.52, 0.52, 0.63, 0.64, 0.29, 0.29),  # 'V'
    (0.51, 0.51, 0.97, 1.00, 0.52, 0.49),  # 'W'
    (0.55, 0.54, 0.57, 0.59, 0.35, 0.33),  # 'X'
    (0.53, 0.53, 0.51, 0.53, 0.15, 0.16),  # 'Y'
    (0.68, 0.91, 0.36, 0.38, 0.58, 0.44),  # 'Z'
    (0.85, 0.61, 0.63, 0.00, 0.56, 0.38),  # '['
    (0.82, 0.00, 0.37, 0.30, 0.00, 0.51),  # '\\'
    (0.60, 0.87, 0.00, 0.66, 0.39, 0.56),  # ']'
    (0.45, 0.46, 0.24, 0.24, 0.00, 0.00),  # '^'
    (0.00, 0.00, 0.00, 0.00, 0.44, 0.42),  # '_'
    (0.36, 0.24, 0.00, 0.00, 0.00, 0.00),  # '`'
    (0.00, 0.00, 0.63, 0.74, 0.51, 0.58),  # 'a'
    (0.66, 0.00, 0.81, 0.74, 0.53, 0.37),  # 'b'
    (0.00, 0.00, 0.69, 0.38, 0.41, 0.41),  # 'c'
    (0.00, 0.65, 0.73, 0.83, 0.48, 0.49),  # 'd'
    (0.00, 0.00, 0.82, 0.73, 0.40, 0.36),  # 'e'
    (0.30, 0.88, 0.82, 0.36, 0.30, 0.03),  # 'f'
    (0.00, 0.00, 0.73, 0.78, 0.89, 1.00),  # 'g'
    (0.66, 0.00, 0.80, 0.72, 0.34, 0.32),  # 'h'
    (0.12, 0.42, 0.32, 0.53, 0.40, 0.55),  # 'i'
    (0.00, 0.54, 0.22, 0.68, 0.41, 0.67),  # 'j'
    (0.66, 0.00, 0.83, 0.73, 0.34, 0.39),  # 'k'
    (1.00, 0.09, 0.57, 0.09, 0.19, 0.47),  # 'l'
    (0.00, 0.00, 0.96, 0.95, 0.47, 0.46),  # 'm'
    (0.00, 0.00, 0.76, 0.72, 0.34, 0.32),  # 'n'
    (0.00, 0.00, 0.71, 0.72, 0.43, 0.42),  # 'o'
    (0.00, 0.00, 0.77, 0.74, 1.00, 0.47),  # 'p'
    (0.00, 0.00, 0.73, 0.76, 0.48, 0.94),  # 'q'
    (0.00, 0.00, 0.77, 0.52, 0.60, 0.16),  # 'r'
    (0.00, 0.00, 0.65, 0.66, 0.43, 0.45),  # 's'
    (0.44, 0.00, 0.88, 0.30, 0.26, 0.45),  # 't'
    (0.00, 0.00, 0.62, 0.63, 0.48, 0.60),  # 'u'
    (0.00, 0.00, 0.62, 0.63, 0.29, 0.28),  # 'v'
    (0.00, 0.00, 0.90, 0.91, 0.47, 0.43),  # 'w'
    (0.00, 0.00, 0.60, 0.61, 0.37, 0.36),  # 'x'
    (0.00, 0.00, 0.63, 0.61, 0.86, 0.45),  # 'y'
    (0.00, 0.00, 0.51, 0.62, 0.56, 0.37),  # 'z'
    (0.33, 0.78, 0.46, 0.34, 0.23, 0.50),  # '{'
    (0.45, 0.50, 0.29, 0.33, 0.30, 0.32),  # '|'
    (0.74, 0.37, 0.29, 0.50, 0.50, 0.25),  # '}'
    (0.00, 0.00, 0.51, 0.53, 0.00, 0.00),  # '~'
)


#: Letters and digits read as words, not as shading. A picture uses the rest.
_ART = tuple(i for i in range(95) if not chr(32 + i).isalnum())
_table: np.ndarray | None = None


def _lookup() -> np.ndarray:
    """For every rounded set of six numbers, the code of the nearest character. Built on first use."""
    global _table
    if _table is None:
        shapes = np.asarray(SHAPES, dtype=np.float32)[list(_ART)]
        codes = np.asarray(_ART, dtype=np.uint8) + 32
        steps = np.arange(LEVELS, dtype=np.float32) / (LEVELS - 1)
        grid = np.stack(np.meshgrid(*([steps] * 6), indexing="ij"), axis=-1).reshape(-1, 6)
        # Nearest by squared distance; |grid|^2 is the same for every character, so it is left out.
        far = (shapes * shapes).sum(axis=1)[None, :]
        out = np.empty(len(grid), dtype=np.uint8)
        for a in range(0, len(grid), 16384):
            part = grid[a:a + 16384]
            out[a:a + 16384] = codes[np.argmin(far - 2.0 * (part @ shapes.T), axis=1)]
        _table = out
    return _table


def _sharpen(v: np.ndarray, top: np.ndarray) -> np.ndarray:
    """Pull each number down by how far it is under top: (v / top) ** CONTRAST * top."""
    safe = np.maximum(top, np.float32(1e-6))
    if CONTRAST == 2.0:
        return v * v / safe                      # the same thing, without a power
    return (v / safe) ** np.float32(CONTRAST) * top


def to_ascii(light: np.ndarray) -> np.ndarray:
    """A picture as character codes. light: brightness 0..1, three rows and two columns a cell,
    so its shape is (3 * h, 2 * w). Returns (h, w) code points, space where it is dark."""
    rows, cols = light.shape
    h, w = rows // 3, cols // 2
    v = np.clip(light[:h * 3, :w * 2], 0.0, 1.0).astype(np.float32)

    # Pass one, by direction: a part next to a brighter part of the NEXT cell is pulled down, so
    # an edge that crosses a cell boundary stays an edge.
    near = v.copy()
    np.maximum(near[:, 2::2], v[:, 1:-1:2], out=near[:, 2::2])      # a left part: the cell to the left
    np.maximum(near[:, 1:-1:2], v[:, 2::2], out=near[:, 1:-1:2])    # a right part: the cell to the right
    np.maximum(near[3::3], v[2:-1:3], out=near[3::3])               # a top part: the cell above
    np.maximum(near[2:-1:3], v[3::3], out=near[2:-1:3])             # a bottom part: the cell below
    v = _sharpen(v, near)

    # Pass two, inside the cell: every part against the cell's brightest.
    cells = v.reshape(h, 3, w, 2).transpose(0, 2, 1, 3).reshape(h, w, 6)
    cells = _sharpen(cells, cells.max(axis=2, keepdims=True))

    q = np.rint(cells * (LEVELS - 1)).astype(np.int32)
    index = q[..., 0]
    for k in range(1, 6):
        index = index * LEVELS + q[..., k]
    return _lookup()[index].astype(np.int32)
