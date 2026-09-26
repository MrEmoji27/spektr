"""Feed a recording into a RingBuffer exactly as a capture device would:
in fixed blocks, each pushed when its last sample would have arrived.

Paced against the monotonic clock from the start time, not by sleeping a
block at a time, so small sleep overshoots do not accumulate into drift.
"""
from __future__ import annotations

import threading
import time

import numpy as np


class ReplaySource:
    def __init__(self, samples: np.ndarray, rate: int, ring, block: int = 512) -> None:
        self._x = np.asarray(samples, dtype=np.float32)
        self.rate = int(rate)
        self._ring = ring
        self._block = int(block)
        self.done = False
        self.origin = 0
        self.duration = self._x.shape[0] / self.rate
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self.origin = self._ring.written
        self._thread = threading.Thread(target=self._run, name="replay", daemon=True)
        self._thread.start()

    def join(self, timeout: float | None = None) -> None:
        if self._thread is not None:
            self._thread.join(timeout)

    def _run(self) -> None:
        t0 = time.monotonic()
        n = self._x.shape[0]
        at = 0
        while at < n:
            end = min(n, at + self._block)
            due = t0 + end / self.rate
            wait = due - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self._ring.push(self._x[at:end])
            at = end
        self.done = True
