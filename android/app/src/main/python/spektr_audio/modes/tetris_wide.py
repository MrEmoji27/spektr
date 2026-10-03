"""Tetris Wide: four Tetris games merged into one well, four times as wide."""
from __future__ import annotations

from . import Ctx, mode
from . import tetris as T


@mode("Tetris Wide", group="wild", after="Tetris",
      blurb="four Tetris games merged into one wide well: four pieces in the air, landing on different parts of the beat")
def tetris_wide(ctx: Ctx):
    """One well as wide as four boards, four players, lines cleared across the whole width."""
    return T.draw_well(ctx, "tetris_wide")
