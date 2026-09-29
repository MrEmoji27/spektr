"""Eco, decided by the machine: how hard spektr may work right now."""
from __future__ import annotations

from dataclasses import dataclass

from ..platform.power import Power

FULL, EASY, ECO, MINIMAL = range(4)
NAMES = ("full quality", "easy", "eco", "minimal")

#: The most frames a second each level allows. ``None``: whatever the user asked for.
FPS_CAP = (None, 45, 30, 20)

#: How often the owner should look at the machine, in seconds.
EVAL_S = 2.0

#: Stress must last this long before spektr eases off; calm must last much longer
#: before it goes back, so it never flaps.
DOWN_AFTER_S = 4.0
UP_AFTER_S = 20.0

#: After any change, no further change for this long.
HOLD_S = 8.0

#: spektr's own share of the whole machine (its CPU seconds a second divided by the
#: logical processors) above which it is a heavy guest, and below which it is fine.
STRESS_SHARE = 0.30
CALM_SHARE = 0.15

#: The whole machine this busy means someone else needs the processors.
BUSY = 0.85
CALM_BUSY = 0.70

#: Below this battery percentage spektr goes to its lightest level.
LOW_BATTERY = 20


@dataclass(frozen=True)
class Reading:
    """One look at how things are."""

    own: float                       # spektr's CPU, in processors (1.0 is one full core)
    machine: float | None = None     # the whole machine's busy share, 0 to 1
    power: Power | None = None
    late: bool = False               # frames are taking too long to build


class Governor:
    """Picks a level: full, easy, eco or minimal. Only the frame rate moves.

    The bar count is left alone on purpose: changing it resets every mode's state,
    which would show as a glitch every time the machine got busy.
    """

    def __init__(self, cores: int = 1) -> None:
        self.cores = max(1, int(cores))
        self.reset()

    def reset(self) -> None:
        """Back to full quality, with no history."""
        self.level = FULL
        self.reason = "plenty of room"
        self._changed = -1e9
        self._stress_since: float | None = None
        self._calm_since: float | None = None

    def floor(self, power: Power | None) -> tuple[int, str]:
        """The lowest level the power state allows, and why."""
        if power is None or (power.on_battery is not True and not power.saver):
            return FULL, "plenty of room"
        if power.saver:
            return MINIMAL, "battery saver is on"
        if power.percent is not None and power.percent <= LOW_BATTERY:
            return MINIMAL, "the battery is low"
        return ECO, "running on battery"

    def fps(self, wanted: int) -> int:
        """The frame rate this level allows, given what the user asked for."""
        cap = FPS_CAP[self.level]
        return wanted if cap is None else min(wanted, cap)

    @property
    def status(self) -> str:
        return f"{NAMES[self.level]} ({self.reason})"

    def update(self, now: float, seen: Reading) -> bool:
        """Take one reading. True when the level changed."""
        floor, why = self.floor(seen.power)
        share = seen.own / self.cores
        machine = seen.machine
        stressed = (
            share > STRESS_SHARE
            or seen.late
            or (machine is not None and machine > BUSY and share > 0.05)
        )
        calm = (
            share < CALM_SHARE
            and not seen.late
            and (machine is None or machine < CALM_BUSY)
        )

        if floor > self.level:
            return self._move(floor, why, now)

        if stressed:
            self._calm_since = None
            if self._stress_since is None:
                self._stress_since = now
            if (
                now - self._stress_since >= DOWN_AFTER_S
                and now - self._changed >= HOLD_S
                and self.level < MINIMAL
            ):
                return self._move(self.level + 1, "this machine is busy", now)
        elif calm:
            self._stress_since = None
            if self._calm_since is None:
                self._calm_since = now
            if (
                now - self._calm_since >= UP_AFTER_S
                and now - self._changed >= HOLD_S
                and self.level > floor
            ):
                lower = self.level - 1
                reason = why if lower == floor and floor > FULL else "the load is back to normal"
                return self._move(lower, reason, now)
        else:
            self._stress_since = self._calm_since = None
        return False

    def _move(self, level: int, why: str, now: float) -> bool:
        if level == self.level:
            return False
        self.level, self.reason, self._changed = level, why, now
        self._stress_since = self._calm_since = None
        return True
