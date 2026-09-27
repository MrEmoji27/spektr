"""Which hits are the beat, and which are only in it."""
from __future__ import annotations

import math
from collections import deque

PRE_S = 0.06

MEMORY_S = 3.0

KEEP_S = 0.4

ACCENT_MIN = 0.5


class AccentMeter:
    """How much each hit stands out from the passage around it."""

    __slots__ = ("_hist", "_peak", "_peak_t")

    def __init__(self) -> None:
        self._hist: deque[tuple[float, float]] = deque()
        self._peak = 0.0
        self._peak_t = 0.0

    def reset(self) -> None:
        self._hist.clear()
        self._peak = 0.0
        self._peak_t = 0.0

    def feed(self, t: float, rms: float) -> None:
        self._hist.append((t, float(rms)))
        while self._hist and t - self._hist[0][0] > KEEP_S:
            self._hist.popleft()

    def judge(self, t: float) -> float:
        """The accent of a hit at ``t``, 0..1: its jump over the recent best."""
        before = [v for u, v in self._hist if t - PRE_S <= u < t]
        after = [v for u, v in self._hist if u >= t]
        if not before or not after:
            return 0.0
        rise = max(0.0, max(after) - min(before))
        if rise <= 0.0:
            return 0.0
        faded = self._peak * math.exp(-max(0.0, t - self._peak_t) / MEMORY_S)
        self._peak = max(faded, rise)
        self._peak_t = t
        return rise / self._peak
