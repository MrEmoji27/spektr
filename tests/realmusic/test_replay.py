import time

import numpy as np
from realmusic.replay import ReplaySource

from spektr_audio.audio.capture import RingBuffer


def _run(n, rate, block):
    ring = RingBuffer(rate * 4)
    src = ReplaySource(np.zeros((n, 2), np.float32), rate, ring, block=block)
    t0 = time.monotonic()
    src.start()
    src.join(10)
    return ring, src, time.monotonic() - t0


def test_it_runs_at_live_pace():
    ring, src, took = _run(24000, 48000, 512)       # half a second of audio
    assert src.done and ring.written == 24000
    assert 0.45 <= took <= 0.9


def test_blocks_are_the_size_asked_for():
    ring, src, _ = _run(4096, 48000, 256)
    log = ring.push_log()
    sizes = np.diff([0] + [w for w, _ in log])
    assert set(sizes.tolist()) == {256}


def test_rate_is_the_files():
    ring, src, took = _run(22050, 44100, 441)       # half a second at 44.1 kHz
    assert 0.45 <= took <= 0.9 and src.duration == 0.5


def test_short_audio():
    ring, src, _ = _run(100, 48000, 512)
    assert src.done and ring.written == 100
