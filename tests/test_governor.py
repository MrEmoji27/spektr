"""The eco governor: it eases off when the machine needs it and comes back slowly.

A governor that flaps between frame rates is worse than none, so most of this file
is about *when it does not move*. The readers of battery and load are tested through
their parsers, so no test depends on the machine it runs on.
"""
from __future__ import annotations

import pytest

from spektr_audio.platform import power as P
from spektr_audio.ui import governor as G
from spektr_audio.ui.governor import EASY, ECO, FULL, MINIMAL, Governor, Reading

PLUGGED = P.Power(False, 90)
BATTERY = P.Power(True, 70)


def _run(gov, seconds, seen, start=0.0, step=G.EVAL_S):
    """Feed one reading every ``step`` seconds; return the times the level changed."""
    changes = []
    t = start
    while t < start + seconds:
        if gov.update(t, seen):
            changes.append(t)
        t += step
    return changes


CALM = Reading(own=0.2, machine=0.2, power=PLUGGED)
HEAVY = Reading(own=1.6, machine=0.5, power=PLUGGED)          # 40% of a 4 core machine


def test_a_relaxed_machine_stays_at_full_quality_forever():
    gov = Governor(cores=8)
    assert _run(gov, 600, Reading(own=0.55, machine=0.3, power=PLUGGED)) == []
    assert gov.level == FULL


def test_the_same_load_is_heavy_on_a_small_machine_and_fine_on_a_big_one():
    seen = Reading(own=0.8, machine=0.4, power=PLUGGED)
    assert _run(Governor(cores=16), 120, seen) == []
    small = Governor(cores=2)
    assert _run(small, 60, seen) != []
    assert small.level > FULL


def test_stress_has_to_last_before_spektr_eases_off():
    gov = Governor(cores=4)
    assert not gov.update(0.0, HEAVY)
    assert not gov.update(2.0, HEAVY)
    assert gov.update(4.0, HEAVY) and gov.level == EASY


def test_a_short_spike_is_forgiven():
    gov = Governor(cores=4)
    gov.update(0.0, HEAVY)
    gov.update(2.0, CALM)
    assert not gov.update(4.0, HEAVY) and not gov.update(6.0, HEAVY)
    assert gov.level == FULL


def test_it_steps_down_one_level_at_a_time_with_a_pause_between():
    gov = Governor(cores=4)
    changes = _run(gov, 60, HEAVY)
    assert gov.level == MINIMAL
    assert all(b - a >= G.HOLD_S for a, b in zip(changes, changes[1:]))
    assert len(changes) == 3


def test_coming_back_takes_a_long_calm_and_goes_one_step_at_a_time():
    gov = Governor(cores=4)
    _run(gov, 60, HEAVY)
    assert gov.level == MINIMAL
    changes = _run(gov, 200, CALM, start=100.0)
    assert gov.level == FULL
    assert len(changes) == 3
    assert changes[0] - 100.0 >= G.UP_AFTER_S


def test_a_middling_load_neither_eases_off_nor_recovers():
    gov = Governor(cores=4)
    _run(gov, 60, HEAVY)
    level = gov.level
    middling = Reading(own=0.9, machine=0.6, power=PLUGGED)      # 22%: neither stressed nor calm
    assert _run(gov, 300, middling, start=100.0) == []
    assert gov.level == level


def test_a_busy_machine_makes_a_light_guest_step_aside():
    gov = Governor(cores=4)
    seen = Reading(own=0.3, machine=0.93, power=PLUGGED)          # someone else is working hard
    assert _run(gov, 30, seen) != []


def test_a_busy_machine_is_not_spektrs_fault_when_it_uses_almost_nothing():
    gov = Governor(cores=4)
    assert _run(gov, 60, Reading(own=0.05, machine=0.95, power=PLUGGED)) == []


def test_late_frames_count_as_stress_even_on_a_quiet_machine():
    gov = Governor(cores=8)
    assert _run(gov, 30, Reading(own=0.3, machine=0.1, power=PLUGGED, late=True)) != []


# ── power ───────────────────────────────────────────────────────────────────

def test_the_battery_puts_it_at_eco_at_once():
    gov = Governor(cores=8)
    assert gov.update(0.0, Reading(own=0.2, power=BATTERY))
    assert gov.level == ECO and "battery" in gov.reason


def test_a_low_battery_or_the_saver_goes_to_minimal():
    for power, word in ((P.Power(True, 15), "low"), (P.Power(True, 80, saver=True), "saver")):
        gov = Governor(cores=8)
        gov.update(0.0, Reading(own=0.2, power=power))
        assert gov.level == MINIMAL and word in gov.reason


def test_plugging_in_lets_it_recover_after_a_calm_stretch_not_instantly():
    gov = Governor(cores=8)
    gov.update(0.0, Reading(own=0.2, power=BATTERY))
    assert gov.level == ECO
    assert not gov.update(2.0, Reading(own=0.2, power=PLUGGED))
    _run(gov, 120, Reading(own=0.2, power=PLUGGED), start=4.0)
    assert gov.level == FULL


def test_power_unknown_counts_as_plugged_in():
    gov = Governor(cores=8)
    assert _run(gov, 60, Reading(own=0.2, power=P.Power())) == []
    assert _run(gov, 60, Reading(own=0.2, power=None), start=100.0) == []


def test_a_desktop_with_no_battery_is_never_slowed_for_power():
    assert Governor().floor(P.parse_windows(1, 128, 255, 0))[0] == FULL


# ── what a level allows ─────────────────────────────────────────────────────

def test_each_level_caps_the_frame_rate_and_never_raises_it():
    gov = Governor(cores=4)
    expected = {FULL: 90, EASY: 45, ECO: 30, MINIMAL: 20}
    for level, cap in expected.items():
        gov.level = level
        assert gov.fps(90) == cap
    gov.level = ECO
    assert gov.fps(24) == 24          # the user asked for less than the cap


def test_the_user_frame_rate_is_the_ceiling_at_full_quality():
    gov = Governor(cores=4)
    assert gov.fps(144) == 144 and gov.fps(60) == 60


def test_a_reset_forgets_everything():
    gov = Governor(cores=4)
    _run(gov, 60, HEAVY)
    gov.reset()
    assert gov.level == FULL and gov.status.startswith("full quality")


def test_the_status_says_what_and_why():
    gov = Governor(cores=4)
    gov.update(0.0, Reading(own=0.1, power=BATTERY))
    assert gov.status == "eco (running on battery)"


# ── the readers, through their parsers ──────────────────────────────────────

@pytest.mark.parametrize("ac, flag, pct, saver, battery, percent, save", [
    (1, 1, 100, 0, False, 100, False),      # plugged in, full
    (0, 1, 55, 0, True, 55, False),         # on battery
    (0, 1, 12, 1, True, 12, True),          # low, and the saver is on
    (1, 128, 255, 0, None, None, False),    # a desktop: no battery at all
    (255, 255, 255, 0, None, None, False),  # the system did not say
])
def test_windows_power_bytes(ac, flag, pct, saver, battery, percent, save):
    got = P.parse_windows(ac, flag, pct, saver)
    assert (got.on_battery, got.percent, got.saver) == (battery, percent, save)


def test_linux_mains_wins_and_a_discharging_battery_alone_is_battery_power():
    assert P.parse_linux(True, True, 40) == P.Power(False, 40)
    assert P.parse_linux(False, True, 40) == P.Power(True, 40)
    assert P.parse_linux(False, False, 40) == P.Power(None, 40)


def test_machine_busy_share_from_two_counter_readings():
    assert P.busy_share((100, 1000), (150, 1100)) == pytest.approx(0.5)
    assert P.busy_share((0, 0), (100, 100)) == pytest.approx(0.0)
    assert P.busy_share((0, 0), (0, 100)) == pytest.approx(1.0)
    assert P.busy_share((5, 5), (5, 5)) is None


def test_the_first_load_sample_has_nothing_to_compare_with(monkeypatch):
    monkeypatch.setattr(P.sys, "platform", "linux")
    readings = iter([(100, 1000), (150, 1100)])
    monkeypatch.setattr(P, "_linux_times", lambda: next(readings))
    load = P.MachineLoad()
    assert load.sample() is None
    assert load.sample() == pytest.approx(0.5)


def test_an_unreadable_machine_is_unknown_not_an_error(monkeypatch):
    monkeypatch.setattr(P.sys, "platform", "linux")

    def boom():
        raise OSError("no /proc")

    monkeypatch.setattr(P, "_linux_times", boom)
    load = P.MachineLoad()
    assert load.sample() is None and load.sample() is None


def test_the_core_count_is_at_least_one(monkeypatch):
    monkeypatch.setattr(P.os, "cpu_count", lambda: None)
    assert P.cores() == 1
    monkeypatch.setattr(P.os, "cpu_count", lambda: 12)
    assert P.cores() == 12
