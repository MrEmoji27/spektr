"""Falling Bricks Wide: four cranes building one wide wall."""
from __future__ import annotations

from . import Ctx, mode
from . import falling_bricks as F


@mode("Falling Bricks Wide", group="wild", after="Falling Bricks",
      blurb="four cranes build one wide wall: four bricks in the air, landing on different parts of the beat")
def falling_bricks_wide(ctx: Ctx):
    """One wall, four cranes, rows cleared across the whole width."""
    return F.draw_well(ctx, "falling_bricks_wide")
