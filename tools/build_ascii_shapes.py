"""Measure the shape of every printable ASCII character, for render/asciiart.py.

    python tools/build_ascii_shapes.py [font.ttf]

A character is not a pixel. It has a shape: `_` is ink at the bottom, `'` at the top, `/` runs
corner to corner. This cuts a text cell into six parts, two across and three down, draws each
character in a monospace font, and measures how much ink lands in each part. Six numbers a
character. The renderer picks the character whose six numbers are nearest to the picture's.

The method is Alex Harri's ("ASCII characters are not pixels", alexharri.com/blog/ascii-rendering),
with squares where he uses circles.

Needs Pillow and a monospace font file; neither ships with spektr. Only the table it prints
does: paste it over ``SHAPES`` in spektr_audio/render/asciiart.py. Default font: Cascadia Mono,
the Windows Terminal default. Other monospace fonts give nearly the same numbers.
"""
from __future__ import annotations

import sys

from PIL import Image, ImageDraw, ImageFont

FONT = sys.argv[1] if len(sys.argv) > 1 else r"C:\Windows\Fonts\CascadiaMono.ttf"
CELL_W, CELL_H = 30, 60          # a cell twice as tall as wide, drawn big so the parts are well filled


def main() -> None:
    font = ImageFont.truetype(FONT, 50)
    ascent, descent = font.getmetrics()
    advance = font.getlength("M")
    rows = []
    for code in range(32, 127):
        img = Image.new("L", (int(advance), ascent + descent), 0)
        ImageDraw.Draw(img).text((0, 0), chr(code), fill=255, font=font)
        img = img.resize((CELL_W, CELL_H), Image.BILINEAR)
        px = img.load()
        parts = []
        for r in range(3):
            for c in range(2):
                x0, y0 = c * CELL_W // 2, r * CELL_H // 3
                ink = sum(px[x, y] for y in range(y0, y0 + CELL_H // 3) for x in range(x0, x0 + CELL_W // 2))
                parts.append(ink / (255.0 * (CELL_W // 2) * (CELL_H // 3)))
        rows.append(parts)
    top = [max(row[k] for row in rows) or 1.0 for k in range(6)]
    print("SHAPES = (")
    for code, row in zip(range(32, 127), rows):
        nums = ", ".join(f"{v / top[k]:.2f}" for k, v in enumerate(row))
        print(f"    ({nums}),  # {chr(code)!r}")
    print(")")


if __name__ == "__main__":
    main()
