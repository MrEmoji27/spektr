"""Tetris Wide: the Tetris board stretched across the whole window."""
from __future__ import annotations

from . import Ctx, mode
from . import tetris as T


@mode("Tetris Wide", group="wild", after="Tetris",
      blurb="the Tetris board stretched to fill the window: wide blocks, a piece on every beat")
def tetris_wide(ctx: Ctx):
    """The same self-playing board as Tetris, its cells stretched to fill the width."""
    return T.draw(ctx, "tetris_wide", True)
