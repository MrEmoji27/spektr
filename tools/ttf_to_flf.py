"""A TrueType, OpenType or WOFF2 font as a FIGlet font of braille dots, for the lyric modes.

    python tools/ttf_to_flf.py FONT OUT.flf --dot UNITS [--pixel] [--threshold 0.5] [--name NAME]

A terminal cell holds a 2 x 4 grid of braille dots, and a dot is square (a cell is twice as tall
as it is wide). So a font drawn in dots keeps its shapes, where block halves would make every pixel
a tall stripe. ``--dot`` is how many font units one dot is: the size.

An outline font (Geist, Geist Mono) is rasterised eight times finer than the dots and a dot is lit
when at least ``--threshold`` of it is ink. A pixel font (``--pixel``, Geist Pixel) is sampled
instead: one point a dot, at the centre of the dot's last design pixel. Its strokes are two design
pixels thick, so at ``--dot`` of two design pixels every stroke lands as exactly one dot, never as
two half-lit ones.

The glyphs are the printable ASCII range; the band from the highest ink to the lowest is kept, the
same for every glyph, so the letters sit on one baseline. Layout is full width: the font's own
advance is its spacing. FIGlet files are text, so the output is plain UTF-8.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

_OVERSAMPLE = 8
#: Braille dot bits by (row, column) inside a cell.
_BITS = {(0, 0): 0, (1, 0): 1, (2, 0): 2, (0, 1): 3, (1, 1): 4, (2, 1): 5, (3, 0): 6, (3, 1): 7}


def _glyph_dots(font_path: str, upm: int, dot: float, pixel: bool, threshold: float) -> dict[int, np.ndarray]:
    """Every printable ASCII glyph as a boolean dot grid, all of one height, baseline shared."""
    k = _OVERSAMPLE
    size = upm / dot * k
    font = ImageFont.truetype(font_path, size)
    ascent, descent = font.getmetrics()
    # The baseline on a whole dot, so a pixel font's design pixels line up with the dot grid.
    above = math.ceil(ascent / k)
    rows = above + math.ceil(descent / k)
    out: dict[int, np.ndarray] = {}
    for code in range(32, 127):
        ch = chr(code)
        cols = max(1, math.ceil(font.getlength(ch) / k))
        img = Image.new("L", (cols * k, rows * k), 0)
        ImageDraw.Draw(img).text((0, above * k), ch, font=font, fill=255, anchor="ls")
        ink = np.asarray(img, dtype=np.float32) / 255.0
        if pixel:
            # The centre of the dot's second design pixel: a two-pixel stroke covers it exactly once.
            at = k - k // 4
            lit = ink[at::k, at::k][:rows, :cols] > 0.5
        else:
            lit = ink.reshape(rows, k, cols, k).mean(axis=(1, 3)) >= threshold
        out[code] = lit
    return out


def _band(glyphs: dict[int, np.ndarray]) -> tuple[int, int]:
    rows = np.zeros(next(iter(glyphs.values())).shape[0], dtype=bool)
    for g in glyphs.values():
        rows |= g.any(axis=1)
    lit = np.flatnonzero(rows)
    return int(lit[0]), int(lit[-1]) + 1


def _cells(dots: np.ndarray) -> list[str]:
    """A dot grid as rows of braille characters, an empty cell a space."""
    h, w = dots.shape
    h4, w2 = math.ceil(h / 4) * 4, math.ceil(w / 2) * 2
    pad = np.zeros((h4, w2), dtype=bool)
    pad[:h, :w] = dots
    lines = []
    for cy in range(h4 // 4):
        row = []
        for cx in range(w2 // 2):
            bits = 0
            for (r, c), b in _BITS.items():
                if pad[cy * 4 + r, cx * 2 + c]:
                    bits |= 1 << b
            row.append(chr(0x2800 + bits) if bits else " ")
        lines.append("".join(row))
    return lines


def build(font_path: str, out: Path, dot: float, pixel: bool, threshold: float, name: str) -> tuple[int, int]:
    """Write ``out``; returns ``(height in rows, widest glyph in cells)``."""
    upm = TTFont(font_path)["head"].unitsPerEm
    glyphs = _glyph_dots(font_path, upm, dot, pixel, threshold)
    top, bottom = _band(glyphs)
    tall = bottom - top
    height = math.ceil(tall / 4)
    pad = height * 4 - tall
    drawn = {}
    for code, g in glyphs.items():
        band = g[top:bottom]
        band = np.vstack([band, np.zeros((pad, band.shape[1]), dtype=bool)]) if pad else band
        drawn[code] = _cells(band)
    widest = max(len(r) for rows in drawn.values() for r in rows)
    baseline = height
    comment = [
        f"{name}: {Path(font_path).name} as braille dots, one dot = {dot:g} font units"
        + (" (pixel font, sampled)" if pixel else f" (outline, lit at {threshold:g} ink)"),
        "Made by spektr's tools/ttf_to_flf.py. The font is under the SIL Open Font License 1.1;",
        "see OFL-Geist.txt beside this file. This conversion is under the same licence.",
    ]
    lines = [f"flf2a$ {height} {baseline} {widest + 2} -1 {len(comment)} 0 0"] + comment
    for code in range(32, 127):
        rows = drawn[code]
        w = max(len(r) for r in rows)
        rows = [r.ljust(w).replace(" ", "$") if code == 32 else r.ljust(w) for r in rows]
        lines += [r + "@" for r in rows[:-1]] + [rows[-1] + "@@"]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return height, widest


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("font")
    ap.add_argument("out", type=Path)
    ap.add_argument("--dot", type=float, required=True, help="font units per dot")
    ap.add_argument("--pixel", action="store_true", help="a pixel font: sample, do not average")
    ap.add_argument("--threshold", type=float, default=0.5)
    ap.add_argument("--name", default="")
    a = ap.parse_args()
    h, w = build(a.font, a.out, a.dot, a.pixel, a.threshold, a.name or a.out.stem)
    print(f"wrote {a.out}: {h} rows tall, widest glyph {w} cells")


if __name__ == "__main__":
    main()
