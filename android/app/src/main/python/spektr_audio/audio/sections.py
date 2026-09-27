"""Is the track building, dropping, breaking down, or just running?"""
from __future__ import annotations

import numpy as np

STATES = ("steady", "build", "drop", "breakdown")

FAST_S = 1.2
SLOW_S = 8.0

BUILD_BRIGHT = 0.035

BUILD_LOW = 0.80

DROP_LOW = 1.45

DROP_AFTER_BUILD_S = 2.0

BREAKDOWN_LEVEL = 0.55

HOLD_S = 1.6

DROP_S = 1.5


def _ema(old, new, dt: float, tau: float):
    """Exponential average in seconds, so the analyser's rate cannot change it."""
    if old is None:
        return new
    return old + (new - old) * (1.0 - float(np.exp(-dt / tau)))


def _envelope(old, new, dt: float, tau: float):
    """Rises instantly, falls slowly — a loudness meter, not an average."""
    if old is None or new >= old:
        return new
    return old * float(np.exp(-dt / tau))


def features(bands, bass_bands: int, rms: float | None = None) -> tuple[float, float, float]:
    """``(level, low_share, brightness)`` for one frame."""
    b = np.asarray(bands, dtype=np.float64)
    if b.size == 0:
        return 0.0, 0.0, 0.0
    total = float(b.sum())
    level = float(b.mean()) if rms is None else float(rms)
    if total <= 1e-9:
        return level, 0.0, 0.0
    cut = max(1, min(int(bass_bands), b.size))
    low = float(b[:cut].sum()) / total
    centre = float(np.dot(b, np.arange(b.size)) / total)
    return level, low, centre / max(1, b.size - 1)


class SectionTracker:
    """Reports which of :data:`STATES` the track is in."""

    __slots__ = (
        "_bright_fast", "_bright_slow", "_build_for", "_drop_for", "_held",
        "_level_fast", "_level_slow", "_low_fast", "_low_slow", "_pending",
        "confidence", "state",
    )

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._level_fast = self._level_slow = None
        self._low_fast = self._low_slow = None
        self._bright_fast = self._bright_slow = None
        self._build_for = 0.0
        self._drop_for = 0.0
        self._pending: str = "steady"
        self._held = 0.0
        self.state = "steady"
        self.confidence = 0.0

    def feed(self, bands, dt: float, bass_bands: int = 6,
             rms: float | None = None) -> None:
        if dt <= 0.0:
            return
        b = np.asarray(bands, dtype=np.float64)
        if b.size == 0 or float(b.sum()) <= 1e-9:
            return
        level, low, bright = features(b, bass_bands, rms)

        self._level_fast = _envelope(self._level_fast, level, dt, FAST_S)
        self._level_slow = _envelope(self._level_slow, level, dt, SLOW_S)
        self._low_fast = _ema(self._low_fast, low, dt, FAST_S)
        self._low_slow = _ema(self._low_slow, low, dt, SLOW_S)
        self._bright_fast = _ema(self._bright_fast, bright, dt, FAST_S)
        self._bright_slow = _ema(self._bright_slow, bright, dt, SLOW_S)

        want, strength = self._read(dt)
        if want == self._pending:
            self._held += dt
        else:
            self._pending, self._held = want, 0.0

        if want == "drop" or self._held >= HOLD_S:
            self.state = want
            self.confidence = 0.0 if want == "steady" else strength

    def _read(self, dt: float) -> tuple[str, float]:
        if self._level_slow is None or self._level_slow <= 1e-9:
            return "steady", 0.0

        level_ratio = self._level_fast / max(self._level_slow, 1e-9)
        low_ratio = self._low_fast / max(self._low_slow, 1e-9)
        bright_lift = self._bright_fast - self._bright_slow

        if self._drop_for > 0.0:
            self._drop_for = max(0.0, self._drop_for - dt)
            if self._drop_for > 0.0:
                return "drop", 1.0
        if low_ratio >= DROP_LOW and self._build_for >= DROP_AFTER_BUILD_S:
            self._drop_for = DROP_S
            self._build_for = 0.0
            return "drop", float(np.clip((low_ratio - DROP_LOW) / 0.8 + 0.5, 0.0, 1.0))

        building = bright_lift >= BUILD_BRIGHT and low_ratio <= BUILD_LOW
        if building:
            self._build_for += dt
            near = bright_lift / BUILD_BRIGHT
            return "build", float(np.clip((near - 1.0) / 1.5 + 0.4, 0.0, 1.0))
        self._build_for = max(0.0, self._build_for - dt * 0.5)

        if level_ratio <= BREAKDOWN_LEVEL:
            return "breakdown", float(
                np.clip((BREAKDOWN_LEVEL - level_ratio) / 0.35 + 0.3, 0.0, 1.0)
            )

        return "steady", 0.0
