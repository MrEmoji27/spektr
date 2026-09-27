"""One place that knows how fast the analyser runs."""
from __future__ import annotations

HOP = 256

DESIGN_RATE = 48000

DEFAULT_RATE = DESIGN_RATE


def analyses_per_sec(samplerate: float | None = None) -> float:
    """Hops a second at ``samplerate`` — 187.5 at 48 kHz."""
    rate = float(samplerate or DEFAULT_RATE)
    if rate <= 0:
        rate = DEFAULT_RATE
    return rate / HOP


def hop_seconds(samplerate: float | None = None) -> float:
    """Seconds between hops — 5.33 ms at 48 kHz."""
    return 1.0 / analyses_per_sec(samplerate)
