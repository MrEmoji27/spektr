"""The capture opens its source again when the device dies, and keeps looking when there is none."""
import threading
import time

import numpy as np

from spektr_audio.audio import capture as C
from spektr_audio.audio.capture import Capture, Source


class _Stream:
    """A source that pushes blocks until told to die."""

    def __init__(self, ring):
        self.ring = ring
        self.error = None
        self.active = True
        self.alive = True
        self._thread = threading.Thread(target=self._pump, daemon=True)
        self._thread.start()

    def _pump(self):
        while self.alive:
            self.ring.push(np.zeros((256, 2), dtype=np.float32))
            time.sleep(0.005)

    def stop(self):
        self.alive = False

    def close(self):
        self.alive = False


def _rig(monkeypatch, opens):
    monkeypatch.setattr(C, "RETRY_S", 0.05)
    monkeypatch.setattr(C, "STALL_S", 0.3)
    cap = Capture()
    src = Source("dev", 48000, 2, None, "loopback: Test DAC", "loopback")
    cap.candidates = lambda: [src]
    made = []

    def fake_open(dev, sr, ch, extra):
        if not opens():
            raise OSError("AUDCLNT_E_DEVICE_INVALIDATED")
        s = _Stream(cap.ring)
        made.append(s)
        return s

    cap._open = fake_open
    return cap, made


def _wait(cond, seconds=5.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.02)
    return False


def test_a_dead_stream_is_opened_again(monkeypatch):
    cap, made = _rig(monkeypatch, lambda: True)
    cap.start()
    try:
        assert _wait(lambda: len(made) == 1 and cap.status.startswith("listening"))
        made[0].error = OSError("device removed")        # the pump stopped with an error
        made[0].alive = False
        assert _wait(lambda: len(made) == 2)
        assert _wait(lambda: cap.status.startswith("listening"))
    finally:
        cap.stop()


def test_a_stream_that_stops_pushing_is_opened_again(monkeypatch):
    cap, made = _rig(monkeypatch, lambda: True)
    cap.start()
    try:
        assert _wait(lambda: len(made) == 1)
        made[0].alive = False          # hung: no error, the thread gone quiet
        made[0]._thread = threading.Thread(target=lambda: time.sleep(10), daemon=True)
        made[0]._thread.start()
        assert _wait(lambda: len(made) == 2)
    finally:
        cap.stop()


def test_with_no_device_it_keeps_looking_until_one_comes_back(monkeypatch):
    plugged = [False]
    cap, made = _rig(monkeypatch, lambda: plugged[0])
    cap.start()
    try:
        assert _wait(lambda: cap.status.startswith("no audio source"))
        time.sleep(0.2)
        assert not made
        plugged[0] = True
        assert _wait(lambda: len(made) == 1 and cap.status.startswith("listening"))
    finally:
        cap.stop()


def test_a_stop_ends_the_retries(monkeypatch):
    cap, made = _rig(monkeypatch, lambda: False)
    cap.start()
    assert _wait(lambda: cap.status.startswith("no audio source"))
    cap.stop()
    cap._thread.join(timeout=2.0)
    assert not cap._thread.is_alive()


class _Opened:
    """A stream that says how often it was closed."""

    active, error = True, None

    def __init__(self, stubborn=False):
        self.closed, self.stubborn = 0, stubborn

    def stop(self):
        if self.stubborn:
            raise OSError("the device is gone")

    def close(self):
        self.closed += 1


def _capture_opening(monkeypatch, opens):
    cap = Capture()
    src = Source("dev", 48000, 2, None, "loopback: Test DAC", "loopback")
    cap.candidates = lambda: [src]
    monkeypatch.setattr(cap, "_open_source", lambda s: opens())
    return cap


def test_a_source_changed_while_the_old_one_opens_leaves_no_stream_behind(monkeypatch):
    """The late one was put over the new one, which was then freed while the driver still called it:
    not an exception but the end of the process."""
    late, new = _Opened(), _Opened()
    asked, go, given = threading.Event(), threading.Event(), []

    def opens():
        given.append(1)
        if len(given) == 1:
            asked.set()
            assert go.wait(5)
            return late
        return new

    cap = _capture_opening(monkeypatch, opens)
    cap.start()
    try:
        assert asked.wait(5)
        cap.set_source("system")                    # while the first is still opening
        assert _wait(lambda: cap._stream is new)
        go.set()
        assert _wait(lambda: late.closed == 1, 1.0), "opened too late: closed at once"
        assert len(given) == 2, "and not by the stall check three seconds later, which opens it all again"
        assert cap._stream is new and new.closed == 0
    finally:
        go.set()
        cap.stop()
    assert (late.closed, new.closed) == (1, 1)


def test_a_stream_that_will_not_stop_is_still_closed(monkeypatch):
    one = _Opened(stubborn=True)
    cap = _capture_opening(monkeypatch, lambda: one)
    cap.start()
    assert _wait(lambda: cap._stream is one)
    cap.stop()
    assert one.closed == 1
