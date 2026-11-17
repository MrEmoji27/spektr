"""Pay for a mode's first frame before it is on screen."""
from __future__ import annotations

import threading
import time

import numpy as np

from .. import modes as mode_registry
from ..analysis import N_BANDS, WAVE_POINTS
from ..modes import Ctx

IDLE_S = 30.0

SETTLE_S = 0.75
GAP_S = 0.05


def warm_ctx(w: int, h: int, palette, state: dict, level: float = 0.0) -> Ctx:
    """A frame with nothing in it: bands at ``level``, no time passing."""
    bands = np.full(N_BANDS, level, dtype=np.float64)
    wave = np.zeros(WAVE_POINTS, dtype=np.float64)
    return Ctx(
        w=w, h=h, bands=bands, peaks=bands.copy(), bands_l=bands.copy(),
        bands_r=bands.copy(), wave=wave, stereo=np.zeros((WAVE_POINTS, 2)),
        frame=0, t=0.0, dt=0.0, energy=float(level), silent=False,
        palette=palette, state=state,
    )


class ModeWarmer:
    """One background thread drawing first frames for modes not yet shown."""

    def __init__(self, settle: float = SETTLE_S, gap: float = GAP_S) -> None:
        self.settle = settle
        self.gap = gap
        self._cv = threading.Condition()
        self._queue: list[tuple] = []
        self._tasks: list = []
        self._running: str | None = None
        self._running_job: tuple | None = None
        self._thread: threading.Thread | None = None
        self._stopped = False

    def request(self, name: str, state: dict, w: int, h: int, palette, seen=None) -> None:
        """Draw ``name`` once into ``state`` at ``w`` x ``h``, soon. ``seen(name, picture)`` is then called on the warmer's thread."""
        with self._cv:
            if self._stopped or self._running_job == (name, w, h):
                return
            if any(job[0] == name and job[2:4] == (w, h) for job in self._queue):
                return
            self._queue.append((name, state, w, h, palette, seen))
            self._start()
            self._cv.notify_all()

    def prime(self, task) -> None:
        """Run ``task()`` on the thread, ahead of any mode waiting."""
        with self._cv:
            if self._stopped:
                return
            self._tasks.append(task)
            self._start()
            self._cv.notify_all()

    def _start(self) -> None:
        if self._thread is None or not self._thread.is_alive():
            self._thread = threading.Thread(
                target=self._run, name="spektr-warm", daemon=True
            )
            self._thread.start()

    def claim(self, name: str) -> None:
        """Make ``name`` safe to draw: drop its queued warm-up, or wait out the one that is running."""
        with self._cv:
            self._queue = [job for job in self._queue if job[0] != name]
            while self._running == name:
                self._cv.wait()

    def busy(self, name: str) -> bool:
        with self._cv:
            return self._running == name or any(j[0] == name for j in self._queue)

    def wait(self, name: str, timeout: float) -> bool:
        """Block until ``name`` has no warm-up pending."""
        end = time.monotonic() + timeout
        with self._cv:
            while self._running == name or any(j[0] == name for j in self._queue):
                left = end - time.monotonic()
                if left <= 0.0:
                    return False
                self._cv.wait(left)
        return True

    def stop(self) -> None:
        with self._cv:
            self._stopped = True
            self._queue.clear()
            self._cv.notify_all()

    def _run(self) -> None:
        with self._cv:
            self._cv.wait_for(lambda: self._stopped, timeout=self.settle)
        while True:
            with self._cv:
                if not self._queue and not self._tasks and not self._stopped:
                    self._cv.wait(IDLE_S)
                if self._stopped or not (self._queue or self._tasks):
                    self._thread = None
                    return
                task = self._tasks.pop(0) if self._tasks else None
                if task is None:
                    name, state, w, h, palette, seen = self._queue.pop(0)
                    self._running = name
                    self._running_job = (name, w, h)
            if task is not None:
                try:
                    task()
                except Exception:
                    pass
                continue
            try:
                out = self._warm(name, state, w, h, palette)
                if seen is not None and out is not None:
                    seen(name, out)
            except Exception:
                pass
            finally:
                with self._cv:
                    self._running = None
                    self._running_job = None
                    self._cv.notify_all()
                    self._cv.wait_for(lambda: self._stopped, timeout=self.gap)

    @staticmethod
    def _warm(name: str, state: dict, w: int, h: int, palette):
        m = mode_registry.ensure_loaded(name)
        if m is None or m.is_plugin:
            return None
        return m.fn(warm_ctx(w, h, palette, state))
