"""Shuffle "by bar": a due switch lands on the next bar start, else the fourth beat, else now."""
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


def test_an_unsure_bar_counts_four_beats():
    cue = BarCue()
    cue.arm(0.0)
    assert not cue.ready(_f(0.60, 0.9, sure=0.1), 0.1)
    for t in (0.2, 0.7, 1.2):                                        # beats 1, 2, 3
        assert not cue.ready(_f(0.7, 0.05, sure=0.1), t)
        assert not cue.ready(_f(0.7, 0.9, sure=0.1), t + 0.1)
    assert cue.ready(_f(0.7, 0.05, sure=0.1), 1.7)                   # the fourth beat


def test_a_bar_that_becomes_sure_lands_on_its_own_wrap():
    cue = BarCue()
    cue.arm(0.0)
    assert not cue.ready(_f(0.6, 0.9, sure=0.1), 0.1)
    assert not cue.ready(_f(0.7, 0.05, sure=0.1), 0.2)               # one beat counted
    assert not cue.ready(_f(0.95, 0.5, sure=0.9), 0.3)
    assert cue.ready(_f(0.02, 0.6, sure=0.9), 0.4)                   # the bar wrapped


def test_arming_again_forgets_the_beats_counted():
    cue = BarCue()
    cue.arm(0.0)
    cue.ready(_f(0.6, 0.9, sure=0.1), 0.1)
    cue.ready(_f(0.7, 0.05, sure=0.1), 0.2)
    cue.arm(1.0)
    assert cue.beats == 0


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
