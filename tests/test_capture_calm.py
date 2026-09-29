"""The capture thread's polling, and the key detector's rate: the two cheap CPU wins.

Both are about doing less work for the same answer. The capture loop of
``soundcard`` asked the device for its period on every spin, about 560 times a
second, and the key was re-judged on every 5 ms hop although it moves over
seconds. Neither may change what the app hears or reports.
"""
from __future__ import annotations

import sys
import types

import numpy as np
import pytest

from spektr_audio.audio import capture
from spektr_audio.audio import key as key_module


class _Client:
    """A stand-in for soundcard's ``_AudioClient``: a period that costs a call."""

    asked = 0

    @property
    def deviceperiod(self):
        type(self).asked += 1
        return 0.010, 0.003


class _RealTime:
    def __init__(self):
        self.slept = []

    def sleep(self, seconds):
        self.slept.append(seconds)

    def perf_counter_ns(self):
        return 123


@pytest.fixture
def fake_soundcard(monkeypatch):
    """soundcard.mediafoundation with the two things the throttle touches."""
    _Client.asked = 0
    mf = types.ModuleType("soundcard.mediafoundation")
    mf._AudioClient = _Client
    real = _RealTime()
    mf.time = real
    pkg = types.ModuleType("soundcard")
    pkg.mediafoundation = mf
    monkeypatch.setitem(sys.modules, "soundcard", pkg)
    monkeypatch.setitem(sys.modules, "soundcard.mediafoundation", mf)
    original = _Client.__dict__["deviceperiod"]
    yield mf, real
    _Client.deviceperiod = original


def test_the_period_is_asked_once_per_stream(fake_soundcard):
    assert capture._calm_soundcard() is True
    client = _Client()
    for _ in range(500):
        assert client.deviceperiod == (0.010, 0.003)
    assert _Client.asked == 1


def test_each_stream_asks_for_its_own_period(fake_soundcard):
    capture._calm_soundcard()
    _Client().deviceperiod
    _Client().deviceperiod
    assert _Client.asked == 2


def test_a_wait_is_never_shorter_than_the_floor(fake_soundcard):
    mf, real = fake_soundcard
    capture._calm_soundcard()
    mf.time.sleep(0.0005)
    mf.time.sleep(0.010)
    assert real.slept == [capture.MIN_POLL_S, 0.010]


def test_the_rest_of_time_still_works(fake_soundcard):
    mf, _ = fake_soundcard
    capture._calm_soundcard()
    assert mf.time.perf_counter_ns() == 123


def test_calming_twice_does_nothing_the_second_time(fake_soundcard):
    assert capture._calm_soundcard() is True
    assert capture._calm_soundcard() is False


def test_no_soundcard_is_not_an_error(monkeypatch):
    monkeypatch.setitem(sys.modules, "soundcard", None)
    assert capture._calm_soundcard() is False


def test_a_soundcard_that_changed_shape_is_left_alone(monkeypatch):
    mf = types.ModuleType("soundcard.mediafoundation")
    mf.time = _RealTime()
    pkg = types.ModuleType("soundcard")
    pkg.mediafoundation = mf
    monkeypatch.setitem(sys.modules, "soundcard", pkg)
    monkeypatch.setitem(sys.modules, "soundcard.mediafoundation", mf)
    assert capture._calm_soundcard() is False


# ── the key ────────────────────────────────────────────────────────────────

HOP_S = 256 / 48000.0
C_MAJOR = np.array([1.0, 0.0, 0.3, 0.0, 0.7, 0.4, 0.0, 0.8, 0.0, 0.3, 0.0, 0.2])


def _feed(est, seconds):
    for _ in range(int(seconds / HOP_S)):
        est.feed(C_MAJOR, HOP_S)


def _counting(monkeypatch):
    """Record every judgement (its dt) without changing what it does."""
    seen: list[float] = []
    real = key_module.KeyEstimator._decide

    def spy(self, dt=0.0):
        seen.append(dt)
        return real(self, dt)

    monkeypatch.setattr(key_module.KeyEstimator, "_decide", spy)
    return seen


def test_the_key_is_judged_far_less_often_than_it_is_fed(monkeypatch):
    seen = _counting(monkeypatch)
    est = key_module.KeyEstimator()
    _feed(est, 10.0)
    hops = int(10.0 / HOP_S)
    assert len(seen) <= 10.0 / key_module.DECIDE_EVERY_S + 2
    assert len(seen) < hops / 8


def test_no_time_is_lost_between_judgements(monkeypatch):
    seen = _counting(monkeypatch)
    est = key_module.KeyEstimator()
    _feed(est, 6.0)
    assert sum(seen) == pytest.approx(6.0, abs=key_module.DECIDE_EVERY_S)


def test_the_same_key_is_found_as_before():
    est = key_module.KeyEstimator()
    _feed(est, 12.0)
    assert est.key == "C major"
    assert est.confidence > 0.3


def test_a_reset_forgets_what_was_owed():
    est = key_module.KeyEstimator()
    _feed(est, 0.03)
    est.reset()
    assert est._owed == 0.0
