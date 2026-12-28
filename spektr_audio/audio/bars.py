"""Which beat of the bar we are on, from what the drums did."""
from __future__ import annotations

import numpy as np

BEATS = 4

KICK_ON = (1.0, 0.0, 0.45, 0.0)
SNARE_ON = (0.0, 1.0, 0.0, 1.0)

HARMONY_ON = (1.0, 0.0, 0.30, 0.0)

_KICK_C = np.asarray(KICK_ON) - np.mean(KICK_ON)
_SNARE_C = np.asarray(SNARE_ON) - np.mean(SNARE_ON)
_HARMONY_C = np.asarray(HARMONY_ON) - np.mean(HARMONY_ON)


def _rolls(template: np.ndarray) -> np.ndarray:
    """``template`` at every rotation, one per row: row ``k`` is ``np.roll(template, k)``."""
    return np.stack([np.roll(template, k) for k in range(len(template))])


_KICK_R = _rolls(_KICK_C)
_SNARE_R = _rolls(_SNARE_C)
_HARMONY_R = _rolls(_HARMONY_C)

HARMONY_WEIGHT = 2.0

MIN_ONSETS = 8

MIN_MARGIN = 0.15

REGRID_AFTER = 4

DECAY = 0.85


class BarTracker:
    """Files onsets against the beat grid and reports where the bar starts."""

    __slots__ = (
        "_anchor", "_down", "_harmony", "_kick", "_last_on_grid", "_period", "_prev_residue",
        "_regrid", "_regrid_for", "_score_confidence", "_seen", "_snare", "_uses_position",
        "beat", "confidence",
    )

    def __init__(self) -> None:
        self._reset()

    def _reset(self) -> None:
        self._kick = np.zeros(BEATS)
        self._snare = np.zeros(BEATS)
        self._harmony = np.zeros(BEATS)
        self._prev_residue: int | None = None
        self._regrid: float | None = None
        self._regrid_for = 0
        self._anchor: float | None = None
        self._uses_position = False
        self._period = 0.0
        self._seen = 0
        self._last_on_grid: float | None = None
        self._score_confidence = 0.0
        self._down: int | None = None
        self.beat: int | None = None
        self.confidence = 0.0

    def reset(self) -> None:
        """Forget everything."""
        self._reset()

    def advance(self, now: float, pos: float | None = None) -> None:
        """Age the evidence even if the gate stays open and no onsets arrive."""
        if self._last_on_grid is None:
            return
        bars = (now - self._last_on_grid) / (BEATS * self._period)
        if bars >= 3.0:
            self.reset()
        elif self._uses_position and pos is None:
            self._down = None
            self.beat = None
            self.confidence = 0.0
        elif bars > 2.0 and self._down is not None:
            self.confidence = self._score_confidence * (3.0 - bars)

    def feed(self, t: float, period: float, drums: dict,
             harmony: float = 0.0, pos: float | None = None) -> None:
        """File one onset, then re-read the metre."""
        if period <= 0.0 or (self._uses_position and pos is None):
            self._down = None
            self.beat = None
            self.confidence = 0.0
            return

        moved = (
            self._anchor is None
            or abs(period - self._period) > self._period * 0.12
        )
        if moved and self._anchor is not None:
            agrees = (
                self._regrid is not None
                and abs(period - self._regrid) <= self._regrid * 0.12
            )
            self._regrid_for = self._regrid_for + 1 if agrees else 1
            self._regrid = period
            if self._regrid_for < REGRID_AFTER:
                return
        else:
            self._regrid, self._regrid_for = None, 0

        if moved:
            self._reset()
            self._uses_position = pos is not None
            self._anchor = t if pos is None else float(round(pos))
            self._period = period

        steps = (t - self._anchor) / period if pos is None else pos - self._anchor
        residue = int(round(steps)) % BEATS
        if abs(steps - round(steps)) > 0.25:
            return

        self._last_on_grid = t
        self._kick[residue] += float(drums.get("kick", 0.0))
        self._snare[residue] += float(drums.get("snare", 0.0))
        if self._prev_residue is not None:
            self._harmony[self._prev_residue] += max(0.0, float(harmony))
        self._prev_residue = residue
        self._seen += 1

        if self._seen % (BEATS * 2) == 0:
            self._kick *= DECAY
            self._snare *= DECAY
            self._harmony *= DECAY

        self._score(residue)
        self._score_confidence = self.confidence

    @staticmethod
    def _rotations(kick, snare, harmony) -> np.ndarray:
        """How well each rotation of a grid fits the evidence on it."""
        return (_KICK_R @ np.asarray(kick) + _SNARE_R @ np.asarray(snare)
                + HARMONY_WEIGHT * (_HARMONY_R @ np.asarray(harmony)))


    def _score(self, residue: int) -> None:
        """Pick the grid, and the rotation of it, that the drums best fit."""
        if self._seen < MIN_ONSETS:
            self._down = None
            self.beat = None
            self.confidence = 0.0
            return

        scores = self._rotations(self._kick, self._snare, self._harmony)

        best = int(np.argmax(scores))
        top = scores[best]
        if top <= 1e-9:
            self._down = None
            self.beat = None
            self.confidence = 0.0
            return

        rest = np.delete(scores, best)
        margin = (top - float(rest.max())) / top
        if margin < MIN_MARGIN:
            self._down = None
            self.beat = None
            self.confidence = 0.0
            return

        self._down = best
        self.beat = (residue - best) % BEATS
        self.confidence = float(min(1.0, margin / 0.5))

    def phase(self, now: float, pos: float | None = None) -> float:
        """0..1 across the bar, 0.0 on the downbeat."""
        if self._down is None or self._anchor is None or self._period <= 0.0:
            return 0.0
        if self._uses_position and pos is None:
            return 0.0
        steps = (now - self._anchor) / self._period if pos is None else pos - self._anchor
        return float(((steps - self._down) % BEATS) / BEATS)
