"""The lyric family: Lyrics, Lyric Line, Bootleg and TTY, as one group, safe against bad numbers, cheap per frame."""

from __future__ import annotations

import math
import types

import numpy as np
import pytest
from test_lyric_line import PAL, ctx_for

import spektr_audio.modes as M
from spektr_audio import lyrics
from spektr_audio.modes import lyrics as lyric_mode
from spektr_audio.ui import namecard

FAMILY = sorted(M.LYRIC_MODES)
LINES = ("Lights go low along the harbour wall", "", "emoji 🎵 and 晴れ and हिंदी",
         "x" * 240, "control \x00\x07 chars", "Hold the signal steady")


def test_the_lyric_modes_are_one_family():
    assert set(FAMILY) == {"Lyrics", "Lyric Line", "Bootleg", "TTY", "Lyric Gonio", "Lyric Gonio Hollow", "Lyric Rain"}
    assert {M.get(n).group for n in FAMILY} == {"lyric"}
    others = [m.name for m in M.MODES if m.group == "lyric" and m.name not in M.LYRIC_MODES]
    assert not others, "every mode in the lyric group needs the lookup"


def test_the_family_shares_one_name_card_font():
    fonts_used = {namecard.MODE_FONTS.get(n) for n in FAMILY}
    assert len(fonts_used) == 1 and None not in fonts_used


def _view(progress, position, duration, index=2):
    current = LINES[index] if 0 <= index < len(LINES) else ""
    return lyrics.LyricsView("ready", "Song - Artist", "", current, "", progress, True, LINES,
                             position, index, tuple(float(i) for i in range(len(LINES))), duration, True, True)


@pytest.mark.parametrize("name", FAMILY)
@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -float("inf"), None])
def test_a_bad_number_from_the_player_never_breaks_a_frame(name, bad):
    """A player can report a position of NaN; once that crashed Lyrics, Bootleg and TTY."""
    mode = M.get(name)
    for index in (-1, 2, 9):
        state: dict = {}
        for k in range(30):
            v = _view(bad if bad is not None else 0.5, bad, bad, index)
            ctx = ctx_for(v, 120, 32, state, dt=1 / 30, tempo_bpm=120.0, beat_phase=(k / 15) % 1.0,
                          beat_in_bar=0)
            ctx.t = k / 30
            codes, cidx = mode.fn(ctx)[:2]
            assert codes.shape == (32, 120)
            assert (cidx >= 0).all() and (cidx < len(PAL.rgb)).all()
            assert not ((codes >= 0xD800) & (codes <= 0xDFFF)).any()


def test_finite_turns_every_bad_number_into_the_default():
    for bad in (float("nan"), float("inf"), -float("inf"), None, "x", object()):
        assert lyric_mode._finite(bad, 7.0) == 7.0
    assert lyric_mode._finite("2.5") == 2.5 and math.isfinite(lyric_mode._finite(1e308))


def test_the_same_words_hit_the_cache_whatever_tuple_carries_them():
    """The app used to build a new tuple every frame, so a cache keyed on id never hit."""
    a = tuple(["one", "two", "three"])
    b = tuple(list(a))
    assert a is not b
    assert lyric_mode._words_key(a) == lyric_mode._words_key(b)
    assert lyric_mode._words_key(a) != lyric_mode._words_key(("one", "two", "four"))


def test_the_app_builds_the_song_rows_once_not_every_frame():
    from spektr_audio.app import Spektr

    found = lyrics.Lyrics([(1.0, "one"), (4.0, "two")], True, 100.0)
    host = types.SimpleNamespace()
    first = Spektr._lyric_rows(host, found, 100.0)
    again = Spektr._lyric_rows(host, found, 100.0)
    assert first is again, "the same words, the same tuple"
    words, times, pairs = first
    outro = 4.0 + lyrics.SUNG_MIN_S + lyrics.BREAK_HOLD_S       # a long wait follows the last line
    assert words == ("one", "two", "") and times == (1.0, 4.0, outro)
    assert pairs == [(1.0, "one"), (4.0, "two"), (outro, "")]
    other = lyrics.Lyrics([(1.0, "one")], True, 100.0)
    assert Spektr._lyric_rows(host, other, 100.0)[0] == ("one", ""), "a new song is built afresh"


@pytest.mark.parametrize("name", FAMILY)
def test_every_lyric_mode_stays_cheap(name):
    """Measured 2026-10-09 at 190x50: 0.6 to 1.5 ms a frame. A budget well above, so only a real slip fails."""
    import time

    mode = M.get(name)
    state: dict = {}
    spent = []
    for k in range(240):
        v = _view((k % 60) / 60, k / 30, 200.0, min(len(LINES) - 1, k // 60))
        ctx = ctx_for(v, 190, 50, state, dt=1 / 60, tempo_bpm=120.0, beat_phase=(k / 30) % 1.0, beat_in_bar=0)
        ctx.t = k / 60
        t0 = time.perf_counter()
        mode.fn(ctx)
        spent.append(time.perf_counter() - t0)
    assert float(np.median(spent[60:])) * 1000 < 8.0


@pytest.mark.parametrize("name", ["Lyric Line", "Bootleg", "TTY"])
def test_the_next_line_is_drawn_early_so_the_change_costs_nothing(name):
    """A new line used to cost up to 4 ms on the frame it arrived: the big letters drawn from scratch."""
    from spektr_audio.modes import lyric_line as L

    mode = M.get(name)
    words = ("Lights go low along the wall", "Every window hums a tune", "Hold the signal steady")
    state: dict = {}

    def frame(k, index):
        v = lyrics.LyricsView("ready", "Song - Artist", "", words[index], "", 0.3, True, words, k / 30, index,
                              (0.0, 4.0, 8.0), 200.0, True, True)
        ctx = ctx_for(v, 160, 40, state, dt=1 / 30, tempo_bpm=120.0, beat_phase=(k / 15) % 1.0, beat_in_bar=0,
                      lyric_line_font="ansi-shadow")
        ctx.t = k / 30
        mode.fn(ctx)

    L._art_fit.cache_clear()
    for k in range(260):
        frame(k, 0)
    before = L._art_fit.cache_info().misses
    frame(260, 1)
    assert L._art_fit.cache_info().misses == before, "the new line's letters were already drawn"
