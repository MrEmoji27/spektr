"""The two facts the real-music scorer needs from spektr_audio itself: when each
block of audio arrived, and which sample each frame was computed at."""
import time

import numpy as np

from spektr_audio.audio.analysis import Analyser, Frame
from spektr_audio.audio.capture import PUSH_LOG, RingBuffer


def test_every_push_is_logged_with_its_arrival_time():
    ring = RingBuffer(48000)
    before = time.monotonic()
    ring.push(np.zeros((256, 2), np.float32))
    ring.push(np.zeros((512, 2), np.float32))
    log = ring.push_log()
    assert [w for w, _ in log] == [256, 768]
    assert all(before <= t <= time.monotonic() for _, t in log)


def test_the_log_is_bounded():
    ring = RingBuffer(4096)
    for _ in range(PUSH_LOG + 10):
        ring.push(np.zeros((1, 2), np.float32))
    log = ring.push_log()
    assert len(log) == PUSH_LOG
    assert log[-1][0] == PUSH_LOG + 10


def test_clearing_the_ring_forgets_the_log():
    ring = RingBuffer(4096)
    ring.push(np.zeros((64, 2), np.float32))
    ring.clear()
    assert ring.push_log() == []


def test_a_frame_says_which_sample_it_was_computed_at():
    assert Frame().sample == 0
    ring = RingBuffer(48000 * 2)
    ring.push(np.random.default_rng(0).normal(0, 0.1, (48000, 2)).astype(np.float32))
    an = Analyser(ring, lambda: 48000)
    an._ensure_plan(48000)
    an._analyse_once(end=24000, now=0.5)
    assert an.frame.sample == 24000
