"""Open recorders are closed at exit, before soundcard's own exit handler (audio/capture.py)."""
from __future__ import annotations

import time
from contextlib import contextmanager

import numpy as np

from spektr_audio.audio import capture as C


class _Mic:
    """A recorder that hands out silence forever, like a monitor source with nothing playing."""

    @contextmanager
    def recorder(self, samplerate, channels, blocksize):
        class Rec:
            def record(self, numframes):
                time.sleep(0.005)
                return np.zeros((numframes, channels), np.float32)
        yield Rec()


def test_exit_closes_every_open_recorder_and_stops_every_capture():
    """Left open, a recorder sat in record() holding PulseAudio's lock while soundcard's exit
    handler waited on it: the Linux test run never exited, and three open captures aborted."""
    stream = C._LoopbackStream(_Mic(), 48000, 2, 256, C.RingBuffer(48000))
    cap = C.Capture()
    assert stream._thread.is_alive() and stream in C._OPEN and cap in C._CAPTURES
    C._close_open_streams()
    assert not stream._thread.is_alive()
    assert cap.stop_asked and not cap._running


def test_the_exit_handler_is_registered_once():
    import atexit

    calls = []
    real = atexit.register
    atexit.register = lambda fn: calls.append(fn)
    try:
        hooked, C._HOOKED = C._HOOKED, False
        try:
            C.load_soundcard()
            C.load_soundcard()
        except (ImportError, OSError):                 # no soundcard, or no PulseAudio library
            return                                     # nothing to hook
        finally:
            C._HOOKED = hooked or C._HOOKED
    finally:
        atexit.register = real
    assert calls == [C._close_open_streams]


def test_a_recorder_stuck_in_record_skips_soundcards_drain(monkeypatch):
    """If a pump cannot come out of record(), soundcard's exit step would wait on its lock
    forever: it is taken off the exit list (the OS drops the connection anyway)."""
    import sys
    import threading
    import types

    gate = threading.Event()

    class Stuck:
        @contextmanager
        def recorder(self, samplerate, channels, blocksize):
            class Rec:
                def record(self, numframes):
                    gate.wait(10)
                    return np.zeros((numframes, channels), np.float32)
            yield Rec()

    pulse = types.SimpleNamespace(_shutdown=lambda: None)
    monkeypatch.setitem(sys.modules, "soundcard.pulseaudio", types.SimpleNamespace(_pulse=pulse))
    dropped = []
    monkeypatch.setattr(C.atexit, "unregister", dropped.append)
    stream = C._LoopbackStream(Stuck(), 48000, 2, 256, C.RingBuffer(48000))
    try:
        C._close_open_streams()
        assert dropped == [pulse._shutdown]
    finally:
        gate.set()
        stream._thread.join(5)
