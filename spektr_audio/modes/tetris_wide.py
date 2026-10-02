"""Tetris Wide: four Tetris boards side by side, each its own game."""
from __future__ import annotations

from . import Ctx, mode
from . import tetris as T


@mode("Tetris Wide", group="wild", after="Tetris",
      blurb="four Tetris boards side by side, each its own game, landing on different parts of the beat")
def tetris_wide(ctx: Ctx):
    """Four self-playing boards in a row, a spectrum meter between them."""
    return T.draw_bank(ctx, "tetris_wide")
