"""The frame of a plain banner, drawn by the music: the top edge is the spectrum, the sides are a
level meter each, the corners light on the beat, the bottom edge is the time left.

Chosen 2026-12-01 over two frameless looks (the card faded into the screen, a glow behind the
words): on a mode that fills the screen (Plasma, Auroras) both read as a dark box, this one reads
on anything. Warnings and errors keep the plain box: they are there to be read.

Pure and cheap: the inner rows are not touched, only wrapped. Rows in, rows out.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
from rich.style import Style
from rich.text import Text

from ..analysis import resample_bands

TICKS = "▁▂▃▄▅▆▇█"
SIDE = 2                          # columns each side: the edge and one of air


@lru_cache(maxsize=1024)
def _st(colour: str, bold: bool = False) -> Style:
    return Style(color=colour, bold=bold or None)


def frame(inner: list[Text], width: int, title: str, tag: str, feed, left: float,
          ink: str, dim: str) -> list[Text]:
    """``inner`` rows, ``width`` wide, in the music's frame. ``feed`` is the banner feed
    (group, bands, wave, energy, pulse, palette); ``left`` the time left, 0..1."""
    _, bands, _, energy, pulse, palette = feed
    W = width + 2 * SIDE
    hue = palette.hue_now(W)

    def ink_at(levels) -> list[str]:
        idx = palette.lit(palette.indices(np.clip(np.asarray(levels, dtype=np.float64), 0.0, 1.0)), hue[:len(levels)])
        return [palette.hexes[int(i)] for i in np.atleast_1d(idx)]

    levels = (np.clip(resample_bands(np.asarray(bands, dtype=np.float64), W), 0.0, 1.0)
              if bands is not None and len(bands) else np.zeros(W))
    beat = float(pulse) > 0.6
    corner = _st(ink if beat else dim, beat)

    top = Text(no_wrap=True, overflow="crop")
    top.append("╭", corner)
    label = f" {title} " if title else ""
    cols = ink_at(0.3 + 0.7 * levels)
    for x in range(1, W - 1):
        if 2 <= x < 2 + len(label):
            top.append(label[x - 2], _st(ink, True))
        else:
            v = levels[x]
            top.append(TICKS[min(7, int(v * 8))] if v > 0.04 else "─", _st(cols[x] if v > 0.04 else dim))
    top.append("╮", corner)

    rows = [top]
    n = len(inner)
    lit = int(round(n * min(1.0, max(0.0, float(energy) * 2.0))))
    side_cols = ink_at([0.4 + 0.6 * (n - 1 - y) / max(1, n - 1) for y in range(n)]) if n else []
    for y, row in enumerate(inner):
        on = (n - 1 - y) < lit
        edge = Text("┃" if on else "│", _st(side_cols[y] if on else dim))
        body = row.copy()
        body.truncate(width, overflow="crop", pad=True)
        line = Text(no_wrap=True, overflow="crop")
        line.append_text(edge)
        line.append(" ")
        line.append_text(body)
        line.append(" ")
        line.append_text(edge)
        rows.append(line)

    bottom = Text(no_wrap=True, overflow="crop")
    bottom.append("╰", corner)
    span = W - 2
    tail = f" {tag} " if tag else ""
    full = int(round(span * max(0.0, min(1.0, left))))
    bar_cols = ink_at([0.35 + 0.65 * x / max(1, span) for x in range(span)])
    for x in range(span):
        at = x - (span - 1 - len(tail))
        if tail and 0 <= at < len(tail):
            bottom.append(tail[at], _st(dim))
        else:
            bottom.append("━" if x < full else "─", _st(bar_cols[x] if x < full else dim))
    bottom.append("╯", corner)
    rows.append(bottom)
    return rows
