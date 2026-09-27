"""When a due shuffle switch should land: the next bar start, else the next beat."""
from __future__ import annotations

SURE = 0.4
MAX_WAIT = 6.0


class BarCue:
    """Armed when a switch is due; ``ready`` says which frame it lands on."""

    def __init__(self) -> None:
        self.since = 0.0
        self._bar: float | None = None
        self._beat: float | None = None

    def arm(self, now: float) -> None:
        self.since = now
        self._bar = self._beat = None

    def ready(self, frame, now: float) -> bool:
        if now - self.since >= MAX_WAIT or frame.tempo_bpm <= 0.0:
            return True
        sure = frame.bar_confidence >= SURE
        prev = self._bar if sure else self._beat
        phase = frame.bar_phase if sure else frame.beat_phase
        self._bar, self._beat = frame.bar_phase, frame.beat_phase
        return prev is not None and phase < prev - 0.5
