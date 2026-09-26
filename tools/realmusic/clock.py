"""Map the monotonic clock onto a recording's own sample clock.

A push log entry (written_after, t) says: by monotonic time t, the stream had
delivered written_after samples, so the last sample of that block arrived at
t. Between entries we interpolate; outside them we extrapolate at the sample
rate. Sample positions are relative to ``origin``, the ring's written count
when the recording began.
"""
from __future__ import annotations

import numpy as np


class ClockMap:
    def __init__(self, log, samplerate: int, origin: int = 0) -> None:
        if not log:
            raise ValueError("an empty push log cannot map any time")
        arr = np.asarray(log, dtype=np.float64)
        self._w = arr[:, 0]
        self._t = arr[:, 1]
        self.samplerate = int(samplerate)
        self.origin = int(origin)

    def sample_at(self, mono: float) -> float:
        t, w, sr = self._t, self._w, self.samplerate
        if mono <= t[0]:
            s = w[0] - (t[0] - mono) * sr
        elif mono >= t[-1]:
            s = w[-1] + (mono - t[-1]) * sr
        else:
            s = float(np.interp(mono, t, w))
        return float(s) - self.origin

    def seconds_at(self, mono: float) -> float:
        return self.sample_at(mono) / self.samplerate
