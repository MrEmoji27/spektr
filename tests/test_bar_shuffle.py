"""Shuffle "by bar": a due switch lands on the next bar start, else beat, else now."""
from types import SimpleNamespace

from spektr_audio.ui.barcue import MAX_WAIT, BarCue


def _f(bar, beat, sure=0.9, bpm=120.0):
    return SimpleNamespace(bar_phase=bar, beat_phase=beat, bar_confidence=sure, tempo_bpm=bpm)


def test_it_waits_for_the_next_bar_start():
    cue = BarCue()
    cue.arm(0.0)
    assert not cue.ready(_f(0.60, 0.4), 0.1)
    assert not cue.ready(_f(0.80, 0.2), 0.2)          # a beat went by, not a bar
    assert not cue.ready(_f(0.95, 0.8), 0.3)
    assert cue.ready(_f(0.02, 0.1), 0.4)              # the bar wrapped: now


def test_an_unsure_bar_falls_back_to_the_beat():
    cue = BarCue()
    cue.arm(0.0)
    assert not cue.ready(_f(0.60, 0.9, sure=0.1), 0.1)
    assert cue.ready(_f(0.70, 0.05, sure=0.1), 0.2)   # the beat wrapped


def test_no_tempo_switches_at_once():
    cue = BarCue()
    cue.arm(0.0)
    assert cue.ready(_f(0.5, 0.5, bpm=0.0), 0.1)


def test_it_never_waits_forever():
    cue = BarCue()
    cue.arm(0.0)
    assert not cue.ready(_f(0.1, 0.1), 0.1)
    assert cue.ready(_f(0.2, 0.2), MAX_WAIT + 0.01)


def test_the_first_frame_after_arming_is_never_a_wrap():
    cue = BarCue()
    cue.arm(0.0)
    assert not cue.ready(_f(0.01, 0.01), 0.05)
