"""When a due shuffle switch should land: the next bar start, else the fourth beat."""
from __future__ import annotations

SURE = 0.4
MAX_WAIT = 6.0
BEATS = 4


class BarCue:
    """Armed when a switch is due; ``ready`` says which frame it lands on."""

    def __init__(self) -> None:
        self.since = 0.0
        self._bar: float | None = None
        self._beat: float | None = None
        self.beats = 0

    def arm(self, now: float) -> None:
        self.since = now
        self._bar = self._beat = None
        self.beats = 0

    def ready(self, frame, now: float) -> bool:
        if now - self.since >= MAX_WAIT or frame.tempo_bpm <= 0.0:
            return True
        sure = frame.bar_confidence >= SURE
        bar, beat = self._bar, self._beat
        self._bar, self._beat = frame.bar_phase, frame.beat_phase
        if sure:
            return bar is not None and frame.bar_phase < bar - 0.5
        if beat is not None and frame.beat_phase < beat - 0.5:
            self.beats += 1
        return self.beats >= BEATS
