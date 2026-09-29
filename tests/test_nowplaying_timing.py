"""The media session's own position: what the players report, and how it is read.

Lyrics sync to this. A player that reports nothing must leave the fields empty,
never a wrong number, because a wrong number moves the words off the music.
"""
from __future__ import annotations

import datetime
from types import SimpleNamespace as NS

import pytest

from spektr_audio.platform import nowplaying, windows
from spektr_audio.platform.nowplaying import Track


def _secs(n: float) -> datetime.timedelta:
    return datetime.timedelta(seconds=n)


def _session(status=4, position=60.0, length=200.0, ago=0.0):
    updated = datetime.datetime.now(datetime.timezone.utc) - _secs(ago)
    return NS(
        get_playback_info=lambda: NS(playback_status=status),
        get_timeline_properties=lambda: NS(
            position=_secs(position), start_time=_secs(0.0), end_time=_secs(length),
            last_updated_time=updated,
        ),
    )


# ── Track ───────────────────────────────────────────────────────────────────

def test_the_song_is_the_identity_and_the_timing_never_takes_part():
    a = Track("Song 2", "Blur", position=10.0, duration=120.0, playing=True, at=1.0)
    b = Track("Song 2", "Blur", position=99.0, duration=120.0, playing=False, at=5.0)
    assert a == b and hash(a) == hash(b)
    assert str(a) == "Blur — Song 2"


def test_no_timing_means_no_position():
    assert Track("Song 2", "Blur").now() is None


def test_a_playing_track_moves_on_from_when_it_was_read():
    t = Track("s", "a", position=10.0, duration=200.0, playing=True, at=100.0)
    assert t.now(103.5) == pytest.approx(13.5)


def test_a_paused_track_stands_still():
    t = Track("s", "a", position=10.0, duration=200.0, playing=False, at=100.0)
    assert t.now(160.0) == 10.0


def test_a_track_never_runs_past_its_end():
    t = Track("s", "a", position=198.0, duration=200.0, playing=True, at=100.0)
    assert t.now(150.0) == 200.0


def test_a_time_before_the_reading_never_runs_backwards():
    t = Track("s", "a", position=10.0, duration=200.0, playing=True, at=100.0)
    assert t.now(90.0) == 10.0


# ── the Windows reader ──────────────────────────────────────────────────────

def test_windows_reports_position_length_and_playing():
    out = windows._timing(_session(status=4, position=60.0, length=200.0, ago=0.0))
    assert out["playing"] is True and out["duration"] == pytest.approx(200.0)
    assert out["position"] == pytest.approx(60.0, abs=0.5)


def test_windows_adds_the_time_since_the_player_last_reported_when_playing():
    out = windows._timing(_session(status=4, position=60.0, length=200.0, ago=12.0))
    assert out["position"] == pytest.approx(72.0, abs=0.5)


def test_windows_leaves_a_paused_position_where_it_is():
    out = windows._timing(_session(status=5, position=60.0, length=200.0, ago=90.0))
    assert out["playing"] is False and out["position"] == pytest.approx(60.0)


def test_windows_gives_nothing_for_a_player_with_no_timeline():
    out = windows._timing(_session(status=4, position=0.0, length=0.0))
    assert "position" not in out and "duration" not in out
    assert out["playing"] is True


def test_windows_distrusts_a_position_far_past_the_end():
    """A player that never updates its timeline would extrapolate off the end."""
    out = windows._timing(_session(status=4, position=10.0, length=200.0, ago=3600.0))
    assert "position" not in out


def test_windows_survives_a_session_that_raises():
    def boom():
        raise RuntimeError("no session")

    out = windows._timing(NS(get_playback_info=boom, get_timeline_properties=boom))
    assert "position" not in out and "playing" not in out
    assert "at" in out


def test_windows_leaves_playing_unknown_for_a_stopped_session():
    out = windows._timing(_session(status=3, position=0.0, length=200.0))
    assert "playing" not in out


# ── the public reader hands the timing on ──────────────────────────────────

def test_current_passes_the_reader_s_track_through(monkeypatch):
    import asyncio

    track = Track("Song 2", "Blur", position=5.0, duration=100.0, playing=True, at=1.0)

    async def reader():
        return track

    monkeypatch.setattr(nowplaying, "_windows", reader, raising=False)
    monkeypatch.setattr(nowplaying.sys, "platform", "win32")
    got = asyncio.run(nowplaying.current())
    assert got is track and got.position == 5.0
