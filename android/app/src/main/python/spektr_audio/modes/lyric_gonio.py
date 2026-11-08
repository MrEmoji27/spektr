"""Lyric Gonio: Lyric Line's big words in front of Gonio Beat's trace.

The trace sits behind, dimmed, with its kick echoes. The words sit in front at full light, with a
clear ring of one cell around them so the trace never runs through a letter. A kick lifts the
words a little and lets them settle; the trace takes the beat, the words only nod to it.
"""
from __future__ import annotations

import numpy as np

from ..render import SPACE, cell_max, pack_braille
from . import Ctx, mode
from .gonio_beat import LIT, trace
from .lyric_line import draw_line

TRACE_DIM = 0.5       # the trace's brightest, as a share of the ramp: the words stay on top
PULSE = 0.22          # how far a kick lifts the words' light
PULSE_S = 0.18        # and how fast it settles


def _halo(ink: np.ndarray) -> np.ndarray:
    """The cells within one cell of a letter, letters included."""
    out = ink.copy()
    out[1:] |= ink[:-1]
    out[:-1] |= ink[1:]
    out[:, 1:] |= out[:, :-1].copy()
    out[:, :-1] |= out[:, 1:].copy()
    return out


@mode("Lyric Gonio", group="lyric", after="TTY",
      blurb="the line being sung in big letters, Gonio Beat's trace and echoes behind it")
def lyric_gonio(ctx: Ctx):
    """Big words in front, the goniometer behind; the kick echoes in the trace and nods the words."""
    layer, kick = trace(ctx, "lyric_gonio")
    st = ctx.scratch("lyric_gonio_words", lambda: {"pulse": 0.0})
    st["pulse"] = max(st["pulse"] * float(np.exp(-max(1e-4, ctx.dt) / PULSE_S)), min(1.0, kick))

    codes, cidx = draw_line(ctx, PULSE * st["pulse"])
    back = pack_braille(layer > LIT)
    tint = np.asarray(ctx.ramp((np.sqrt(cell_max(layer)) * TRACE_DIM).astype(np.float32)), dtype=cidx.dtype)
    h, w = codes.shape
    back, tint = back[:h, :w], tint[:h, :w]
    free = back != SPACE
    # On Android the app draws the words as real text over the grid (LyricStage): there are no
    # letters here to keep the trace off, so the whole trace goes in, at the same half light.
    if getattr(ctx, "stage", None) is None:
        free &= ~_halo(codes != SPACE)
    codes[free] = back[free]
    cidx[free] = tint[free]
    return codes, cidx
