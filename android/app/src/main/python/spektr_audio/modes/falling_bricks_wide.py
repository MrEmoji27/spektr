"""Falling Bricks Wide: four boards merged into one well, four times as wide."""
from __future__ import annotations

from . import Ctx, mode
from . import falling_bricks as F


@mode("Falling Bricks Wide", group="wild", after="Falling Bricks",
      blurb="four boards merged into one wide well: four pieces in the air, landing on different parts of the beat")
def falling_bricks_wide(ctx: Ctx):
    """One well as wide as four boards, four players, lines cleared across the whole width."""
    return F.draw_well(ctx, "falling_bricks_wide")
