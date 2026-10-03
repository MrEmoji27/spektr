"""The Lyrics mode and the lookup behind it.

Three things live here and each has its own way of going wrong:

* ``parse_lrc`` reads a file of other people's making, so it has to survive
  every shape of it that lrclib.net hands back;
* ``fetch`` talks to a server over the network, so the test patches
  ``urlopen`` and never touches one, and the answers it gives back are read
  from a cache folder that ``conftest`` has already pointed at a temp one;
* the clock is the whole idea of the mode, and the thing that breaks first is
  it running while the music is silent.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from urllib.error import HTTPError

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from spektr_audio import config, lyrics  # noqa: E402
from spektr_audio.analysis import N_BANDS  # noqa: E402
from spektr_audio.app import Spektr  # noqa: E402
from spektr_audio.config import Settings  # noqa: E402
from spektr_audio.modes import Ctx  # noqa: E402
from spektr_audio.modes import lyrics as lyrics_mode  # noqa: E402
from spektr_audio.palette import BUILTIN, Palette  # noqa: E402
from spektr_audio.render import SPACE  # noqa: E402

PAL = Palette(BUILTIN["gruvbox"])


def ctx_for(w: int = 80, h: int = 24, view=None, energy: float = 0.4, **kwargs) -> Ctx:
    bands = np.full(N_BANDS, energy, dtype=np.float64)
    return Ctx(
        w=w, h=h, bands=bands, peaks=bands, bands_l=bands, bands_r=bands,
        wave=np.zeros(16), stereo=np.zeros((16, 2)), frame=0, t=1.0,
        dt=1 / 60, energy=energy, silent=False, palette=PAL, state={},
        lyric=view, **kwargs,
    )


def drawn(ctx: Ctx) -> str:
    """The picture as text, one line per row."""
    codes = lyrics_mode.lyrics(ctx)[0]
    return "\n".join(
        "".join(chr(int(x)) if x != SPACE else " " for x in row) for row in codes
    )


def lit_cells(out) -> int:
    """How many cells are brighter than the dimmest text the mode draws."""
    return int((out[1] >= 32).sum())


# ── parse_lrc ────────────────────────────────────────────────────────────────

def test_a_centisecond_timestamp():
    assert lyrics.parse_lrc("[00:12.34]hello") == [(12.34, "hello")]


def test_a_millisecond_timestamp():
    assert lyrics.parse_lrc("[00:12.345]hello") == [(12.345, "hello")]


def test_a_timestamp_with_no_fraction():
    assert lyrics.parse_lrc("[01:05]word") == [(65.0, "word")]


def test_a_colon_between_minutes_and_fraction():
    assert lyrics.parse_lrc("[00:12:34]word") == [(12.34, "word")]


def test_one_line_sung_at_several_times():
    lines = lyrics.parse_lrc("[00:10.00][00:40.00][01:10.00]chorus")
    assert lines == [(10.0, "chorus"), (40.0, "chorus"), (70.0, "chorus")]


def test_metadata_tags_are_not_times():
    text = "[ar:Blur]\n[ti:Song 2]\n[al:Blur]\n[by:someone]\n[length:03:58]\n[00:01.00]first"
    assert lyrics.parse_lrc(text) == [(1.0, "first")]


def test_lines_come_back_in_time_order():
    text = "[00:30.00]second\n[00:10.00]first\n[00:20.00]third"
    assert [line for _when, line in lyrics.parse_lrc(text)] == ["first", "third", "second"]


def test_a_timed_blank_line_is_a_gap_and_untimed_words_are_dropped():
    assert lyrics.parse_lrc("[00:01.00]\n\njust words\n[00:02.00]singing\n") == [
        (1.0, ""), (2.0, "singing")
    ]


def test_nothing_at_all_parses_to_nothing():
    assert lyrics.parse_lrc("") == []
    assert lyrics.parse_lrc(None) == []
    assert lyrics.parse_lrc("<html>503</html>") == []


# ── fetch, with the network closed ──────────────────────────────────────────

class _Response:
    def __init__(self, body: bytes):
        self._body = body

    def read(self, size: int = -1) -> bytes:
        return self._body if size is None or size < 0 else self._body[:size]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


@pytest.fixture
def wire(monkeypatch):
    """A urlopen that answers from a queue and counts the calls."""
    lyrics._SESSION_CACHE.clear()

    def install(answer):
        calls: list = []

        def fake(request, timeout=None):
            calls.append(request.full_url)
            if isinstance(answer, Exception):
                raise answer
            return _Response(answer if isinstance(answer, bytes)
                             else json.dumps(answer).encode())

        monkeypatch.setattr(lyrics, "urlopen", fake)
        return calls

    return install


SYNCED = {
    "trackName": "Song 2",
    "artistName": "Blur",
    "syncedLyrics": "[00:01.00]first line\n[00:05.50]second line\n",
    "plainLyrics": "first line\nsecond line",
}


def test_a_synced_answer_wins_and_is_timed(wire):
    calls = wire(SYNCED)
    got = lyrics.fetch("Song 2", "Blur")
    assert got is not None and got.synced
    assert [line for _when, line in got.lines] == ["first line", "second line"]
    assert got.lines[0][0] == 1.0
    assert "lrclib.net/api/get" in calls[0]
    assert "track_name=Song+2" in calls[0] and "artist_name=Blur" in calls[0]


def test_only_plain_words_is_still_an_answer(wire):
    wire({"plainLyrics": "one\n\ntwo\n"})
    got = lyrics.fetch("Song 2", "Blur")
    assert got is not None and not got.synced
    assert [line for _when, line in got.lines] == ["one", "two"]


def test_synced_text_with_no_timestamps_falls_back_to_plain(wire):
    wire({"syncedLyrics": "no times in here at all", "plainLyrics": "one\ntwo"})
    got = lyrics.fetch("Song 2", "Blur")
    assert got is not None and not got.synced
    assert got.lines[0][1] == "one"


def test_a_404_is_no_answer_and_never_raises(wire):
    wire(HTTPError("https://lrclib.net", 404, "Not Found", None, None))
    assert lyrics.fetch("Nothing", "Nobody") is None


@pytest.mark.parametrize("boom", [
    TimeoutError("timed out"),
    OSError("connection refused"),
    ValueError("no json here"),
])
def test_a_network_or_json_failure_is_no_answer_and_never_raises(wire, boom):
    wire(boom)
    assert lyrics.fetch("Song 2", "Blur") is None


def test_no_title_asks_nothing(wire):
    calls = wire(SYNCED)
    assert lyrics.fetch("  ", "Blur") is None
    assert calls == []


def test_the_user_agent_says_what_this_is(wire):
    calls = wire(SYNCED)
    lyrics.fetch("Song 2", "Blur")
    assert len(calls) == 1
    assert lyrics.USER_AGENT.startswith("spektr/")
    assert "github.com/MrEmoji27/spektr" in lyrics.USER_AGENT


def test_a_cached_answer_is_not_asked_for_twice(wire, _isolated_config_dir):
    first = wire(SYNCED)
    one = lyrics.fetch("Song 2", "Blur")
    assert len(first) == 1
    second = wire(HTTPError("https://lrclib.net", 500, "Server Error", None, None))
    two = lyrics.fetch("song 2", "BLUR")           # same song, other case
    assert second == [], "a cache hit must not touch the network"
    assert [row for _w, row in two.lines] == [row for _w, row in one.lines]


def test_a_song_with_no_lyrics_is_remembered_for_the_session(wire):
    calls = wire(HTTPError("https://lrclib.net", 404, "Not Found", None, None))
    assert lyrics.fetch("Nothing", "Nobody") is None
    assert len(calls) == 4                                  # lrclib twice, then Kugou, then Kuwo
    assert "api/get" in calls[0] and "api/search" in calls[1] and "kugou.com" in calls[2]
    assert "kuwo.cn" in calls[3]
    again = wire(SYNCED)
    assert lyrics.fetch("Nothing", "Nobody") is None
    assert again == [], "a cached miss must not be asked about again in this session"


def test_a_network_failure_is_not_remembered_as_a_miss(wire, _isolated_config_dir):
    wire(TimeoutError("timed out"))
    assert lyrics.fetch("Song 2", "Blur") is None
    assert not (_isolated_config_dir / "lyrics-cache").exists()
    calls = wire(SYNCED)
    assert lyrics.fetch("Song 2", "Blur") is not None
    assert len(calls) == 1


def test_nothing_about_a_song_is_ever_written_to_disk(wire, _isolated_config_dir):
    wire(SYNCED)
    assert lyrics.fetch("Song 2", "Blur") is not None
    assert not (_isolated_config_dir / "lyrics-cache").exists()
    assert not any(_isolated_config_dir.rglob("*.json"))


# ── the clock ───────────────────────────────────────────────────────────────

def test_the_clock_only_moves_while_something_is_playing():
    clock = lyrics.LyricsClock()
    clock.start()
    clock.tick(0.5, silent=False)
    clock.tick(0.5, silent=True)
    clock.tick(0.5, silent=False)
    assert clock.position == pytest.approx(1.0)


def test_a_new_song_starts_the_clock_again():
    clock = lyrics.LyricsClock()
    clock.start(-2.5)
    assert clock.position == pytest.approx(-2.5)
    clock.tick(1.0, silent=False)
    clock.start(0.0)
    assert clock.position == 0.0


def test_nudging_moves_the_words_by_hand():
    clock = lyrics.LyricsClock(10.0)
    clock.nudge(0.5)
    clock.nudge(-0.5)
    assert clock.position == pytest.approx(10.0)
    clock.nudge(-2.0)
    assert clock.position == pytest.approx(8.0)


def test_a_backwards_frame_does_not_run_the_clock_backwards():
    clock = lyrics.LyricsClock(4.0)
    clock.tick(-0.3, silent=False)
    assert clock.position == pytest.approx(4.0)


def _live(start=100.0):
    now = [start]
    return lyrics.LyricsClock(now=lambda: now[0]), now


def test_a_synced_clock_follows_the_players_position_between_reports():
    clock, now = _live()
    clock.sync(50.0, True)
    now[0] += 2.0
    assert clock.position == pytest.approx(52.0)
    assert clock.synced and not clock.paused


def test_a_synced_clock_ignores_the_frame_counter():
    clock, now = _live()
    clock.sync(10.0, True)
    clock.tick(5.0, silent=False)
    assert clock.position == pytest.approx(10.0)


def test_a_report_that_agrees_within_the_jitter_keeps_the_running_clock():
    clock, now = _live()
    clock.sync(50.0, True)
    now[0] += 2.0
    clock.sync(52.2, True)
    assert clock.position == pytest.approx(52.0)


def test_a_seek_moves_the_clock():
    clock, now = _live()
    clock.sync(50.0, True)
    now[0] += 2.0
    clock.sync(120.0, True)
    assert clock.position == pytest.approx(120.0)


def test_a_paused_player_freezes_the_clock_and_a_resume_moves_it_again():
    clock, now = _live()
    clock.sync(70.0, False)
    now[0] += 5.0
    assert clock.position == pytest.approx(70.0) and clock.paused
    clock.sync(70.0, True)
    now[0] += 1.0
    assert clock.position == pytest.approx(71.0) and not clock.paused


def test_a_hand_nudge_survives_a_resync_and_a_new_song_forgets_it():
    clock, now = _live()
    clock.sync(50.0, True)
    clock.nudge(-1.5)
    now[0] += 10.0
    clock.sync(200.0, True)
    assert clock.position == pytest.approx(198.5)
    clock.start(0.0)
    assert clock.position == 0.0 and not clock.synced


# ── which line is being sung ────────────────────────────────────────────────

LINES = [(1.0, "one"), (5.0, "two"), (5.0, "two again"), (9.0, "three")]


def test_before_the_first_line_there_is_nothing_to_sing():
    assert lyrics.line_at(LINES, 0.9) == (-1, 0.0)


def test_the_line_starts_exactly_on_its_own_time():
    assert lyrics.line_at(LINES, 1.0) == (0, 0.0)


def test_the_sweep_runs_through_a_line_and_stops_at_the_next():
    index, progress = lyrics.line_at(LINES, 3.0)
    assert (index, progress) == (0, pytest.approx(0.5))
    assert lyrics.line_at(LINES, 4.999)[0] == 0
    assert lyrics.line_at(LINES, 5.0) == (2, 0.0)


def test_two_lines_at_the_same_second_do_not_divide_by_zero():
    """The later of the two is the one being sung, and it starts there."""
    assert lyrics.line_at(LINES, 5.0)[1] == 0.0
    assert lyrics.line_at(LINES, 7.0) == (2, pytest.approx(0.5))


def test_the_last_line_runs_to_the_end():
    _index, progress = lyrics.line_at(LINES, 9.0 + lyrics.LAST_LINE_S / 2)
    assert progress == pytest.approx(0.5)


# ── the mode ────────────────────────────────────────────────────────────────

def test_a_terminal_too_small_for_words_draws_nothing():
    for w, h in ((19, 24), (80, 5), (0, 0)):
        codes, cidx = lyrics_mode.lyrics(ctx_for(w=w, h=h))
        assert codes.shape == (h, w)
        assert not (codes != SPACE).any()


def test_every_state_says_its_own_words():
    lines = ("first line", "second line", "third line")
    for state, want in (
        ("off", "Lyrics lookup is off"),
        ("waiting", "Waiting for the song title"),
        ("searching", "Looking for the lyrics"),
        ("none", "No lyrics found for this song"),
        ("ready", "second line"),
    ):
        view = lyrics.LyricsView(state=state, track="Blur - Song 2",
                                 current="second line", lines=lines, position=6.0,
                                 progress=0.5, synced=True)
        text = drawn(ctx_for(view=view))
        assert want in text, f"{state} drew:\n{text}"
        assert "Blur - Song 2" in text


def test_an_unknown_state_falls_back_to_the_setting_being_off():
    view = lyrics.LyricsView(state="something else")
    assert "Lyrics lookup is off" in drawn(ctx_for(view=view))


def test_no_view_at_all_is_the_setting_being_off():
    assert "Lyrics lookup is off" in drawn(ctx_for(view=None))


WORDS = ("first line here", "second line here", "", "fourth line here", "fifth line here")
TIMES = (10.0, 14.0, 18.0, 24.0, 28.0)


def view_at(index, progress=0.0, **kw):
    base = dict(state="ready", track="Blur - Song 2", lines=WORDS, times=TIMES, index=index,
                progress=progress, synced=True, position=TIMES[max(index, 0)] + 1.0,
                duration=200.0, playing=True, exact=True)
    base.update(kw)
    return lyrics.LyricsView(**base)


def run(view, frames=90, state=None, **kw):
    """The mode run for a while on one state, so its scroll catches up."""
    state = {} if state is None else state
    out = None
    for _ in range(frames):
        c = ctx_for(view=view, **kw)
        c.state = state
        out = lyrics_mode.lyrics(c)
    return out


def rows_of(out):
    return ["".join(chr(int(x)) if x != SPACE else " " for x in row) for row in out[0]]


def text_of(out) -> str:
    return "\n".join(rows_of(out))


def row_with(out, text):
    return next(i for i, row in enumerate(rows_of(out)) if text in row)


def test_the_list_scrolls_the_line_being_sung_to_the_same_place():
    at = [row_with(run(view_at(i)), WORDS[i]) for i in (0, 1, 3, 4)]
    assert len(set(at)) == 1, at


def test_the_lines_around_it_sit_above_and_below_in_order():
    out = run(view_at(1))
    assert row_with(out, "first") < row_with(out, "second") < row_with(out, "fourth")


def test_the_line_being_sung_is_the_brightest():
    out = run(view_at(3, progress=1.0))
    row, other = row_with(out, "fourth"), row_with(out, "fifth")
    lit = out[0] != SPACE
    assert out[1][row][lit[row]].max() > out[1][other][lit[other]].max()


def test_the_sweep_moves_with_the_progress():
    assert lit_cells(run(view_at(1, progress=0.95))) > lit_cells(run(view_at(1, progress=0.0)))


def test_the_display_glides_to_a_new_line_instead_of_jumping():
    state: dict = {}
    run(view_at(0), 60, state)
    first = row_with(run(view_at(1), 1, state), "second")
    final = row_with(run(view_at(1), 90, state), "second")
    assert final < first, "the list never moved up"


def test_a_seek_snaps_instead_of_scrolling_through_everything():
    words = tuple(f"line {i} of many" for i in range(40))
    times = tuple(float(i * 4) for i in range(40))

    def view(index):
        return lyrics.LyricsView(state="ready", lines=words, times=times, index=index,
                                 synced=True, exact=True, position=times[index] + 1)

    state: dict = {}
    run(view(0), 30, state)
    jumped = run(view(30), 1, state)
    settled = run(view(30), 90)
    assert row_with(jumped, "line 30 ") == row_with(settled, "line 30 ")


def test_an_instrumental_gap_shows_dots_that_fill_as_it_passes():
    early, late = run(view_at(2, progress=0.0)), run(view_at(2, progress=1.0))
    assert lyrics_mode._DOT in text_of(early) and lyrics_mode._DOT in text_of(late)
    assert lit_cells(late) > lit_cells(early)


def test_before_the_first_line_there_are_dots_and_the_first_line_waits_below():
    text = text_of(run(view_at(-1, position=3.0)))
    assert lyrics_mode._DOT in text and "first line here" in text


def test_the_progress_bar_and_the_time_show_only_with_an_exact_position():
    exact = text_of(run(view_at(1)))
    assert "\u25ac" in exact and "0:15 / 3:20" in exact
    guess = text_of(run(view_at(1, exact=False)))
    assert "\u25ac" not in guess and "timing estimated" in guess


def test_a_paused_player_says_so():
    assert "II paused" in text_of(run(view_at(1, playing=False)))
    assert "II paused" not in text_of(run(view_at(1, playing=True)))


def test_plain_lyrics_are_labelled_and_scroll_with_the_song():
    assert "plain lyrics" in text_of(run(view_at(1, synced=False)))
    a = row_with(run(view_at(1, synced=False)), "second")
    b = row_with(run(view_at(3, synced=False)), "fourth")
    assert a == b


def test_the_current_line_answers_the_music():
    assert not np.array_equal(run(view_at(1), energy=0.02)[1], run(view_at(1), energy=0.95)[1])


def test_a_long_line_wraps_and_never_runs_off_the_screen():
    long = " ".join(["word"] * 40)
    v = lyrics.LyricsView(state="ready", lines=(long, "after"), times=(1.0, 9.0), index=0,
                          synced=True, exact=True, position=2.0)
    out = run(v)
    assert out[0].shape == (24, 80)
    for row in rows_of(out):
        assert len(row.rstrip()) <= 80
    assert sum("word" in row for row in rows_of(out)) <= 3


def test_wide_characters_are_drawn_in_two_cells():
    from spektr_audio import lyrictext as LT

    assert lyrics_mode.safe_text("\u6674\u308c") == "\u6674\u308c"       # kept, not turned into ?
    assert lyrics_mode.safe_text("plain words") == "plain words"
    assert lyrics_mode.safe_text("a\nb\tc") == "a b c"
    v = lyrics.LyricsView(state="ready", lines=("\u6674\u308c \u306e \u65e5",), times=(1.0,), index=0,
                          synced=True, exact=True, position=2.0)
    out = run(v)
    picture = text_of(out).replace(LT.ZWSP, "")
    assert "\u6674\u308c \u306e \u65e5" in picture and out[0].shape == (24, 80)
    codes, cidx = out
    for y, x in zip(*np.nonzero(codes == ord(LT.ZWSP))):
        assert LT.is_wide(chr(codes[y, x - 1])) and cidx[y, x] == cidx[y, x - 1]


def test_a_japanese_korean_and_chinese_song_are_drawn():
    from spektr_audio import lyrictext as LT

    for line in ("\u3053\u3093\u306b\u3061\u306f\u4e16\u754c", "\uc548\ub155\ud558\uc138\uc694 \uc138\uacc4",
                 "\u4f60\u597d\uff0c\u4e16\u754c"):
        v = lyrics.LyricsView(state="ready", lines=(line, line), times=(1.0, 3.0), index=0,
                              synced=True, exact=True, position=1.5, progress=0.4)
        picture = text_of(run(v)).replace(LT.ZWSP, "")
        assert line in picture, line


def test_a_wide_line_never_leaves_half_a_character_at_any_width():
    from spektr_audio import lyrictext as LT

    line = "\u3053\u3093\u306b\u3061\u306f\u4e16\u754c" * 6
    for w in range(20, 70):
        v = lyrics.LyricsView(state="ready", lines=(line, "abc"), times=(1.0, 3.0), index=0,
                              synced=True, exact=True, position=1.5, progress=0.5)
        codes, cidx = lyrics_mode.lyrics(ctx_for(view=v, w=w, h=24))
        for y in range(codes.shape[0]):
            for x in range(w):
                c = chr(codes[y, x])
                if c == LT.ZWSP:
                    assert x > 0 and LT.is_wide(chr(codes[y, x - 1])), (w, y, x)
                elif LT.is_wide(c):
                    assert x + 1 < w and codes[y, x + 1] == ord(LT.ZWSP), (w, y, x)


def test_the_direct_writer_keeps_every_wide_pair_in_one_run():
    """The real writer, on a real frame: no colour change lands between a character and its partner."""
    import re

    from spektr_audio import lyrictext as LT
    from spektr_audio.modes import lyric_line
    from spektr_audio.render.direct import Screen

    line = "こんにちは世界 안녕하세요 你好"
    v = lyrics.LyricsView(state="ready", lines=(line, "next"), times=(1.0, 3.0), index=0,
                          synced=True, exact=True, position=1.8, progress=0.5)
    for mode_fn in (lyrics_mode.lyrics, lyric_line.lyric_line):
        codes, cidx = mode_fn(ctx_for(view=v, w=90, h=24))
        out = Screen().frame(codes, cidx, None, PAL)
        assert not re.search(r"[ᄀ-ᇿ぀-퟿＀-￯](?!​)", out), "a wide character lost its partner"
        assert not re.search(r"​[^\x1b]*​​", out)
        seen = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", out).replace(LT.ZWSP, "")
        assert "こんにちは世界" in seen


def test_a_hindi_song_is_drawn_in_hinglish_in_both_modes():
    from spektr_audio.modes import lyric_line

    lines = ("तुम ही हो", "क्या हुआ")
    v = lyrics.LyricsView(state="ready", track="तुम ही हो - Arijit",
                          lines=lines, times=(1.0, 3.0), index=0, synced=True, exact=True,
                          position=1.5, progress=0.4)
    picture = drawn(ctx_for(view=v))
    assert "Tum hi ho" in picture and "cannot draw" not in picture
    assert not any(0x900 <= ord(c) <= 0x97F for c in picture)
    line_pic = text_of(lyric_line.lyric_line(ctx_for(view=v)))
    assert "cannot draw" not in line_pic and not any(0x900 <= ord(c) <= 0x97F for c in line_pic)
    assert any(c in line_pic for c in "▀▄█"), "Lyric Line should draw it in block letters"


def test_a_song_in_a_script_it_cannot_draw_says_so_in_both_modes():
    from spektr_audio.modes import lyric_line

    thai = lyrics.LyricsView(state="ready", lines=("\u0e2a\u0e27\u0e31\u0e2a\u0e14\u0e35",) * 3,
                             times=(1.0, 3.0, 5.0), index=0, synced=True, exact=True, position=1.5)
    assert "cannot draw" in drawn(ctx_for(view=thai))
    assert "cannot draw" in text_of(lyric_line.lyric_line(ctx_for(view=thai)))


def test_a_ready_state_with_no_words_says_so():
    view = lyrics.LyricsView(state="ready", synced=False, lines=(), position=3.0)
    assert "No lyrics found" in drawn(ctx_for(view=view))


# ── the setting ─────────────────────────────────────────────────────────────

def test_the_setting_is_off_until_asked_for():
    assert Settings().lyrics_lookup is False


def test_it_survives_a_save_and_a_load(_isolated_config_dir):
    config.save(Settings(lyrics_lookup=True))
    assert config.load().lyrics_lookup is True
    config.save(Settings(lyrics_lookup=False))
    assert config.load().lyrics_lookup is False


@pytest.mark.parametrize("junk", ["yes", "off", 1, 0, None, [], {}])
def test_junk_never_turns_the_lookup_on(junk):
    s = Settings(lyrics_lookup=junk)
    assert s.clamp().lyrics_lookup is False
    assert Settings(lyrics_lookup=True).clamp().lyrics_lookup is True


# ── what the app hands the mode ─────────────────────────────────────────────

class _Song:
    def __init__(self, title="Song 2", artist="Blur", position=None, duration=None, playing=None):
        self.title = title
        self.artist = artist
        self.position = position
        self.duration = duration
        self.playing = playing

    def now(self):
        return self.position

    def __str__(self) -> str:
        return f"{self.artist} - {self.title}"


@pytest.fixture
def app_for(monkeypatch):
    """The app with a stub widget that says which mode is on screen."""

    def build(mode: str = "Lyrics", **settings):
        app = Spektr(settings=Settings(mode=mode, **settings))
        widget = type("Viz", (), {"mode_name": mode})()
        monkeypatch.setattr(Spektr, "viz", property(lambda self: widget))
        return app

    return build


def test_nothing_is_looked_up_while_the_setting_is_off(app_for):
    app = app_for(lyrics_lookup=False)
    app._follow_song(_Song())
    assert app.lyrics_view().state == "off"


def test_nothing_is_looked_up_while_another_mode_is_showing(app_for):
    app = app_for("Bars", lyrics_lookup=True)
    app._follow_song(_Song())
    assert app.lyrics_view().state == "off"


def test_with_the_setting_on_and_no_song_it_waits(app_for):
    app = app_for(lyrics_lookup=True)
    app._follow_song(None)
    view = app.lyrics_view()
    assert view.state == "waiting" and view.current == ""


def test_a_new_song_starts_a_search_and_rewinds_the_clock(app_for):
    app = app_for(lyrics_lookup=True)
    app._follow_song(_Song())
    view = app.lyrics_view()
    assert view.state == "searching"
    assert view.track == "Blur - Song 2"
    assert app._lyrics_clock.position == pytest.approx(-0.5 * 5.0)


def test_the_same_song_again_does_not_start_another_search(app_for):
    app = app_for(lyrics_lookup=True)
    app._follow_song(_Song())
    app._follow_song(_Song())
    assert app._lyrics_state == "searching"
    app._lyrics_state = "ready"
    app._follow_song(_Song())
    assert app._lyrics_state == "ready", "polling again must not undo what we found"


def test_an_answer_arriving_makes_it_ready(app_for, monkeypatch):
    import asyncio

    app = app_for(lyrics_lookup=True)
    app._follow_song(_Song())
    found = lyrics.Lyrics([(0.0, "one"), (4.0, "two"), (8.0, "three")], True)
    monkeypatch.setattr(lyrics, "fetch", lambda *a, **k: found)
    asyncio.run(app._fetch_lyrics(_Song()))
    assert app.lyrics_view().state == "ready"

    app._lyrics_clock.start(0.0)
    view = app.lyrics_view(tick=5.0)
    assert (view.prev, view.current, view.next) == ("one", "two", "three")
    assert view.progress == pytest.approx(0.25)
    assert view.synced is True and view.index == 1


def test_no_answer_leaves_it_saying_none(app_for, monkeypatch):
    import asyncio

    app = app_for(lyrics_lookup=True)
    app._follow_song(_Song())
    monkeypatch.setattr(lyrics, "fetch", lambda *a, **k: None)
    asyncio.run(app._fetch_lyrics(_Song()))
    assert app.lyrics_view().state == "none"


def test_an_answer_for_a_song_we_have_moved_past_is_dropped(app_for, monkeypatch):
    import asyncio

    app = app_for(lyrics_lookup=True)
    app._follow_song(_Song())
    monkeypatch.setattr(lyrics, "fetch", lambda *a, **k: lyrics.Lyrics([(0.0, "one")], True))
    asyncio.run(app._fetch_lyrics(_Song("Old Song", "Blur")))
    assert app.lyrics_view().state == "searching"


def test_a_song_that_reports_its_position_anchors_the_clock(app_for):
    app = app_for(lyrics_lookup=True)
    app._follow_song(_Song(position=61.0, duration=200.0, playing=True))
    assert app._lyrics_clock.synced
    assert app._lyrics_clock.position == pytest.approx(61.0, abs=0.2)


def test_a_seek_reported_by_the_player_moves_the_words(app_for):
    app = app_for(lyrics_lookup=True)
    app._follow_song(_Song(position=10.0, duration=200.0, playing=True))
    app._follow_song(_Song(position=150.0, duration=200.0, playing=True))
    assert app._lyrics_clock.position == pytest.approx(150.0, abs=0.2)


def _ready(app, lines, synced=True):
    app._lyrics_state = "ready"
    app._lyrics = lyrics.Lyrics(lines, synced)
    app._lyrics_key = ("Blur", "Song 2")


def test_a_paused_player_shows_as_paused_in_the_view(app_for):
    app = app_for(lyrics_lookup=True)
    _ready(app, [(0.0, "one"), (4.0, "two")])
    app._follow_song(_Song(position=5.0, duration=200.0, playing=False))
    view = app.lyrics_view()
    assert view.playing is False and view.exact is True and view.index == 1


def test_a_view_carries_the_index_times_and_duration_the_mode_scrolls_by(app_for):
    app = app_for(lyrics_lookup=True)
    _ready(app, [(0.0, "one"), (4.0, ""), (8.0, "three")])
    app._follow_song(_Song(position=5.0, duration=200.0, playing=True))
    view = app.lyrics_view()
    assert view.lines == ("one", "", "three") and view.times == (0.0, 4.0, 8.0)
    assert view.index == 1 and view.duration == 200.0


def test_plain_lyrics_are_spread_over_the_songs_length(app_for):
    app = app_for(lyrics_lookup=True)
    _ready(app, [(0.0, "a"), (0.0, "b"), (0.0, "c"), (0.0, "d")], synced=False)
    app._follow_song(_Song(position=150.0, duration=200.0, playing=True))
    view = app.lyrics_view()
    assert view.times == (0.0, 50.0, 100.0, 150.0) and view.index == 3


def test_the_clock_only_runs_on_frames_the_widget_says(app_for):
    app = app_for(lyrics_lookup=True)
    app._follow_song(_Song())
    for _ in range(10):
        app.lyrics_view(tick=1 / 60, silent=True)
    assert app._lyrics_clock.position == pytest.approx(-2.5)
    app.lyrics_view(tick=0.5, silent=False)
    assert app._lyrics_clock.position == pytest.approx(-2.0)


def test_the_brackets_move_the_words_and_not_the_sensitivity(app_for, monkeypatch):
    app = app_for(lyrics_lookup=True)
    app._follow_song(_Song())
    app._lyrics_state = "ready"
    app._lyrics = lyrics.Lyrics([(0.0, "one"), (4.0, "two")], True)
    app._lyrics_clock.start(1.0)
    app.notify = lambda *a, **k: None  # type: ignore[method-assign]
    app.action_gain(-1)
    assert app._lyrics_clock.position == pytest.approx(0.5)
    app.action_gain(1)
    assert app._lyrics_clock.position == pytest.approx(1.0)


def test_the_brackets_are_still_sensitivity_anywhere_else(app_for, monkeypatch):
    app = app_for("Bars", lyrics_lookup=True)
    app.notify = lambda *a, **k: None  # type: ignore[method-assign]
    moved = []
    monkeypatch.setattr(
        Spektr, "viz",
        property(lambda self: type("Viz", (), {
            "mode_name": "Bars",
            "nudge_sensitivity": lambda self_, f: moved.append(f) or 1.0,
        })()),
    )
    app.action_gain(1)
    assert moved and moved[0] > 1.0


def test_the_settings_panel_has_a_row_for_it(app_for):
    from spektr_audio.ui.widget import AudioVisualizer

    app = app_for(lyrics_lookup=True)
    viz = AudioVisualizer(settings=app.settings)
    rows, values = app._settings_rows(viz, app.settings)
    row = next(r for r in rows if r.key == "lyrics_lookup")
    assert row.label == "lyrics lookup"
    assert row.choices == (False, True)
    assert values["lyrics_lookup"] is True
    assert "lrclib.net" in row.about() and "artist" in row.about()
    assert "Kugou" in row.about() and "Kuwo" in row.about()                        # says every place it asks
    assert "nothing is written to disk" in row.about()
    row.apply(True)
    assert app.settings.lyrics_lookup is True


def test_the_widget_hands_the_snapshot_to_the_mode():
    """The whole chain, without the app: the widget asks and the mode draws."""
    import asyncio

    from textual.app import App

    from spektr_audio.ui.widget import AudioVisualizer

    seen = []

    class _Probe(App):
        def compose(self):
            yield AudioVisualizer(device=None, settings=Settings(), allow_mic=False)

        def lyrics_view(self, *, tick: float = 0.0, silent: bool = False):
            seen.append(tick)
            return lyrics.LyricsView("ready", "Blur - Song 2", "before",
                                     "the words", "after", 0.4, True,
                                     ("before", "the words", "after"), 5.0, 1,
                                     (0.0, 4.0, 8.0))

    async def drive():
        app = _Probe()
        async with app.run_test(size=(80, 24)) as pilot:  # noqa: F841
            viz = app.query_one(AudioVisualizer)
            viz.set_mode("Lyrics")
            for _ in range(3):
                await pilot.pause()
            viz._dt = 1 / 60
            codes = viz._picture()[0]
            return "\n".join("".join(chr(int(x)) for x in row) for row in codes)

    text = asyncio.run(drive())
    assert seen, "the widget never asked the app for the lyrics"
    assert "the words" in text and "Blur - Song 2" in text


# ── a second try on the same server ─────────────────────────────────────────

@pytest.fixture
def route(monkeypatch):
    """A urlopen that answers by what the address contains, and 404s for the rest."""
    lyrics._SESSION_CACHE.clear()

    def install(table):
        calls: list = []

        def fake(request, timeout=None):
            calls.append(request.full_url)
            for needle, answer in table:
                if needle in request.full_url:
                    if isinstance(answer, Exception):
                        raise answer
                    return _Response(json.dumps(answer).encode())
            raise HTTPError(request.full_url, 404, "Not Found", None, None)

        monkeypatch.setattr(lyrics, "urlopen", fake)
        return calls

    return install


def _rec(title="Tere Vaaste", artist="Varun Jain", length=250.0, lines=("tere vaaste", "main aaya"), synced=True):
    stamps = "".join(f"[00:{i * 4 + 1:02d}.00]{t}\n" for i, t in enumerate(lines))
    rec = {"trackName": title, "artistName": artist, "duration": length}
    rec["syncedLyrics" if synced else "plainLyrics"] = stamps if synced else "\n".join(lines)
    return rec


DEVA = ("तेरे वास्ते", "मैं आया")
NOT_FOUND = HTTPError("https://lrclib.net", 404, "Not Found", None, None)


def test_titles_lose_the_decoration_players_add():
    assert lyrics.clean_title('Tum Hi Ho - From "Aashiqui 2"') == "Tum Hi Ho"
    assert lyrics.clean_title('Kesariya (From "Brahmastra")') == "Kesariya"
    assert lyrics.clean_title("Heeriye (feat. Arijit Singh)") == "Heeriye"
    assert lyrics.clean_title("Song 2 - Remastered 2011") == "Song 2"
    assert lyrics.clean_title("Plain Title") == "Plain Title"
    assert lyrics.clean_title("(Untitled)") == "(Untitled)"
    assert lyrics.clean_title("") == ""


def test_the_first_of_several_artists_is_asked_for():
    assert lyrics.first_artist("Arijit Singh, Shilpa Rao") == "Arijit Singh"
    assert lyrics.first_artist("Jubin Nautiyal & Asees Kaur") == "Jubin Nautiyal"
    assert lyrics.first_artist("Jasleen Royal feat. Arijit") == "Jasleen Royal"
    assert lyrics.first_artist("Blur") == "Blur" and lyrics.first_artist("") == ""


def test_an_exact_hit_in_latin_letters_is_one_request(route, _isolated_config_dir):
    calls = route([("api/get", _rec())])
    got = lyrics.fetch("Tere Vaaste", "Varun Jain")
    assert got is not None and len(calls) == 1


def test_a_miss_is_tried_again_with_the_search_and_the_cleaned_title(route, _isolated_config_dir):
    calls = route([("api/search", [_rec("Other Song", "Someone"), _rec()])])
    got = lyrics.fetch('Tere Vaaste (From "Zara Hatke Zara Bachke")', "Varun Jain, Sachin-Jigar")
    assert got is not None and [t for _w, t in got.lines] == ["tere vaaste", "main aaya"]
    assert len(calls) == 2 and "api/search" in calls[1]
    assert "q=Tere+Vaaste+Varun+Jain" in calls[1]
    assert "Zara" not in calls[1] and "Sachin" not in calls[1]          # only the cleaned strings go


def test_a_search_answer_that_is_another_song_is_not_used(route, _isolated_config_dir):
    route([("api/search", [_rec("A Completely Different Song", "Varun Jain"), _rec("Tere Vaaste", "Somebody Else")])])
    assert lyrics.fetch("Tere Vaaste", "Varun Jain") is None


def test_timed_beats_untimed_and_latin_beats_devanagari_in_a_search(route, _isolated_config_dir):
    route([("api/search", [_rec(synced=False), _rec(lines=DEVA), _rec(lines=("latin one", "latin two"))])])
    got = lyrics.fetch("Tere Vaaste", "Varun Jain")
    assert got is not None and got.synced and got.lines[0][1] == "latin one"


def test_a_hindi_title_finds_the_song_by_its_latin_spelling(route, _isolated_config_dir):
    calls = route([("api/search", [_rec("Tum Hi Ho", "Arijit Singh")])])
    got = lyrics.fetch("तुम ही हो", "Arijit Singh")
    assert got is not None and "api/search" in calls[1]


def test_devanagari_lyrics_are_swapped_for_a_latin_twin_of_the_same_recording(route, _isolated_config_dir):
    route([("api/get", _rec(lines=DEVA)),
           ("api/search", [_rec(lines=DEVA), _rec(length=251.0, lines=("tere vaaste", "main aaya"))])])
    got = lyrics.fetch("Tere Vaaste", "Varun Jain")
    assert got is not None and got.lines[0][1] == "tere vaaste"


def test_a_latin_version_of_a_different_length_is_not_swapped_in(route, _isolated_config_dir):
    route([("api/get", _rec(lines=DEVA)), ("api/search", [_rec(length=300.0, lines=("tere vaaste", "main aaya"))])])
    got = lyrics.fetch("Tere Vaaste", "Varun Jain")
    assert got is not None and got.lines[0][1] == DEVA[0]               # kept, its timing is the one that fits


def test_devanagari_with_no_twin_is_cached_only_when_the_search_answered(route):
    route([("api/get", _rec(lines=DEVA)), ("api/search", TimeoutError("timed out"))])
    got = lyrics.fetch("Tere Vaaste", "Varun Jain")
    assert got is not None and got.lines[0][1] == DEVA[0]
    cache_miss = lyrics._SESSION_CACHE.get(lyrics._session_key("Varun Jain", "Tere Vaaste"))
    assert cache_miss is None, "try again next time since search timed out"

    route([("api/get", _rec(lines=DEVA)), ("api/search", [])])
    lyrics._SESSION_CACHE.clear()
    result = lyrics.fetch("Tere Vaaste", "Varun Jain")
    assert result is not None
    assert result in lyrics._SESSION_CACHE.values(), "now cached since search answered"


def test_a_failed_search_does_not_make_a_miss_stick(route):
    route([("api/get", NOT_FOUND), ("api/search", OSError("refused"))])
    assert lyrics.fetch("Nothing", "Nobody") is None
    key = lyrics._session_key("Nobody", "Nothing")
    assert key not in lyrics._SESSION_CACHE, "failure is not cached"


def test_a_found_song_carries_its_length():
    assert lyrics._from_payload(_rec(length=250.0)).duration == 250.0
    assert lyrics._from_payload({"plainLyrics": "a\nb", "duration": "junk"}).duration == 0.0


def test_a_miss_asks_each_service_once_and_never_more_than_eight_requests(route, _isolated_config_dir):
    calls = route([])
    lyrics.fetch("Nothing", "Nobody")
    assert len(calls) == 4
    many = {"candidates": [{"id": str(i), "accesskey": "a", "singer": "Nobody", "song": "Nothing",
                            "duration": 0} for i in range(9)]}
    lyrics._SESSION_CACHE.clear()
    kuwo = {"abslist": [{"NAME": "Nothing", "ARTIST": "Nobody", "DURATION": "0", "MUSICRID": f"MUSIC_{i}"}
                        for i in range(9)]}
    calls = route([("krcs.kugou.com", many), ("lyrics.kugou.com", {"content": ""}),
                   ("search.kuwo.cn", kuwo), ("kuwo.cn/openapi", {"data": {"lrclist": []}})])
    lyrics.fetch("Nothing", "Nobody")
    assert len(calls) == 2 + 1 + lyrics.KUGOU_TRIES + 1 + lyrics.KUWO_TRIES == 8


def test_only_the_title_and_the_artist_ever_leave(route, _isolated_config_dir):
    calls = route([])
    lyrics.fetch("Some Song (Live)", "Some Artist", duration=200.0)
    assert len(calls) == 4
    hosts = ("https://lrclib.net/api/get?", "https://lrclib.net/api/search?",
             "https://krcs.kugou.com/search?", "https://search.kuwo.cn/r.s?")
    for url in calls:
        assert url.startswith(hosts), url
        assert "Some" in url
    asked = " ".join(calls)
    for other in ("user", "path", "device", "token", "key="):
        assert other not in asked.lower()


# ── more places to look ─────────────────────────────────────────────────────

def _lrc(text: str) -> dict:
    import base64

    return {"status": 200, "content": base64.b64encode(text.encode("utf-8")).decode("ascii")}


KUGOU_HIT = {"candidates": [{"id": "1", "accesskey": "abc", "singer": "Blur", "song": "Song 2",
                             "duration": 122000}]}
KUGOU_WORDS = _lrc("[00:00.00]Song 2 - Blur\n[00:00.50]作词：Damon Albarn\n"
                   "[00:01.00]Written by: Blur\n[00:02.00]woo hoo\n[00:05.00]when I feel heavy metal\n")


def test_kugou_finds_timed_words_when_lrclib_has_none(route):
    calls = route([("krcs.kugou.com", KUGOU_HIT), ("lyrics.kugou.com", KUGOU_WORDS)])
    got = lyrics.fetch("Song 2", "Blur", duration=122.0)
    assert got is not None and got.synced and got.duration == 122.0
    assert got.lines == [(2.0, "woo hoo"), (5.0, "when I feel heavy metal")]   # credits and title gone
    search = next(u for u in calls if "krcs.kugou.com" in u)
    assert "keyword=Blur+-+Song+2" in search and "duration=122000" in search


def test_kugou_timed_words_replace_plain_ones_from_lrclib(route):
    route([("lrclib.net/api/get", {"plainLyrics": "woo hoo\nplain"}),
           ("krcs.kugou.com", KUGOU_HIT), ("lyrics.kugou.com", KUGOU_WORDS)])
    got = lyrics.fetch("Song 2", "Blur")
    assert got.synced and got.lines[0][1] == "woo hoo"


def test_plain_words_from_lrclib_stay_when_kugou_has_nothing(route):
    route([("lrclib.net/api/get", {"plainLyrics": "woo hoo\nplain"})])
    got = lyrics.fetch("Song 2", "Blur")
    assert got is not None and not got.synced and got.lines[0][1] == "woo hoo"


@pytest.mark.parametrize("cand", [
    {"id": "1", "accesskey": "a", "singer": "Somebody Else", "song": "Song 2", "duration": 122000},
    {"id": "1", "accesskey": "a", "singer": "Blur", "song": "Another Song", "duration": 122000},
    {"id": "1", "accesskey": "a", "singer": "Blur", "song": "Song 2", "duration": 180000},
])
def test_kugou_never_takes_another_song_or_another_recording(route, cand):
    calls = route([("krcs.kugou.com", {"candidates": [cand]}), ("lyrics.kugou.com", KUGOU_WORDS)])
    assert lyrics.fetch("Song 2", "Blur", duration=122.0) is None
    assert not any("lyrics.kugou.com" in u for u in calls)


def test_kugou_words_that_are_not_base64_are_skipped(route):
    route([("krcs.kugou.com", KUGOU_HIT), ("lyrics.kugou.com", {"content": "%%% not base64 %%%"})])
    assert lyrics.fetch("Song 2", "Blur") is None


def test_kugou_credit_lines_of_every_kind_are_dropped():
    lines = [(0.07, "Drums：FRANTS"), (0.08, "Bass：FRANTS"), (0.1, "Producer: Somebody"),
             (0.2, "Dynamite - BTS"), (3.0, "Cause I, I, I'm in the stars tonight"),
             (9.0, "Shining through the city with a little funk and soul: yeah")]
    kept = lyrics._strip_credits(lines, "Dynamite", "BTS")
    assert kept == lines[4:]


def test_a_slow_lookup_gives_up_on_the_later_services(route, monkeypatch):
    monkeypatch.setattr(lyrics, "FETCH_BUDGET_S", 0.5)
    calls = route([])
    assert lyrics.fetch("Song 2", "Blur") is None
    assert not any("kugou" in u for u in calls)


def _kuwo_rows(*rows):
    return {"code": 200, "data": {"lrclist": [{"lineLyric": t, "time": str(w)} for w, t in rows]}}


KUWO_HIT = {"abslist": [{"NAME": "Song 2", "ARTIST": "Blur", "DURATION": "122", "MUSICRID": "MUSIC_42"}]}
KUWO_WORDS = _kuwo_rows((0.0, "Song 2 - Blur (Live)"), (0.5, "Lyrics by：Damon"), (2.0, ""), (2.0, "woo hoo"),
                        (5.0, "呜呼"), (5.0, "when I feel heavy metal"), (8.0, "当我感到重金属"))


def test_kuwo_is_the_third_place_to_look_and_its_translations_are_left_out(route):
    calls = route([("search.kuwo.cn", KUWO_HIT), ("kuwo.cn/openapi", KUWO_WORDS)])
    got = lyrics.fetch("Song 2", "Blur", duration=122.0)
    assert got is not None and got.synced and got.duration == 122.0
    assert got.lines == [(2.0, "woo hoo"), (5.0, "when I feel heavy metal")]
    assert any("musicId=42" in u for u in calls)
    assert calls.index(next(u for u in calls if "kugou" in u)) < calls.index(next(u for u in calls if "kuwo" in u))


def test_kuwo_answers_in_single_quotes_and_that_is_read(monkeypatch):
    lyrics._SESSION_CACHE.clear()
    body = "{'abslist':[{'NAME':'Song&nbsp;2','ARTIST':'Blur','DURATION':'122','MUSICRID':'MUSIC_7'}]}"
    monkeypatch.setattr(lyrics, "_get", lambda url, timeout: (body, True))
    found, ok = lyrics._kuwo_search("Song 2", "Blur", 5.0)
    assert ok and found[0]["MUSICRID"] == "MUSIC_7"
    monkeypatch.setattr(lyrics, "_get", lambda url, timeout: ("__import__('os').system('x')", True))
    assert lyrics._kuwo_search("Song 2", "Blur", 5.0) == ([], False)        # never run, only read


def test_a_chinese_song_keeps_its_chinese_lines():
    rows = [(1.0, "故事的小黄花"), (4.0, "从出生那年就飘着"), (7.0, "童年的荡秋千")]
    assert lyrics._drop_translations(rows) == rows


def test_a_japanese_song_keeps_its_lines_and_loses_the_chinese_ones():
    rows = [(1.0, "夢ならばどれほどよかったでしょう"), (3.0, "如果这一切都是梦境该有多好"), (3.0, "未だにあなたのことを夢にみる")]
    assert lyrics._drop_translations(rows) == [rows[0], rows[2]]


def test_a_title_in_chinese_characters_can_be_matched():
    assert lyrics._key("晴天") == "晴天"
    assert lyrics._same_song({"trackName": "晴天", "artistName": "周杰伦"}, "晴天", "周杰伦")
    assert not lyrics._same_song({"trackName": "七里香", "artistName": "周杰伦"}, "晴天", "周杰伦")


def test_a_kuwo_failure_is_not_remembered_as_a_miss(route):
    route([("search.kuwo.cn", TimeoutError("slow"))])
    assert lyrics.fetch("Song 2", "Blur") is None
    calls = route([("search.kuwo.cn", KUWO_HIT), ("kuwo.cn/openapi", KUWO_WORDS)])
    assert lyrics.fetch("Song 2", "Blur") is not None and calls


def test_a_kugou_failure_is_not_remembered_as_a_miss(route):
    route([("krcs.kugou.com", TimeoutError("slow"))])
    assert lyrics.fetch("Song 2", "Blur") is None
    calls = route([("krcs.kugou.com", KUGOU_HIT), ("lyrics.kugou.com", KUGOU_WORDS)])
    assert lyrics.fetch("Song 2", "Blur") is not None and calls


# ── lyrics script: both modes follow the setting ────────────────────────────

def _song(*lines):
    return lyrics.LyricsView(state="ready", track="Song", lines=tuple(lines),
                             times=tuple(float(i * 3 + 1) for i in range(len(lines))), index=0,
                             synced=True, exact=True, position=1.5, progress=0.4)


def test_native_draws_russian_and_korean_as_they_are_and_latin_romanises_them():
    from spektr_audio import lyrictext as LT

    for line, roman in (("Привет, мир", "Privet, mir"), ("안녕하세요", "annyeonghaseyo"),
                        ("こんにちは", "konnichiwa"), ("Γειά σου", "Geia sou")):
        v = _song(line, "next")
        native = drawn(ctx_for(view=v)).replace(LT.ZWSP, "")
        latin = drawn(ctx_for(view=v, lyric_script="english")).replace(LT.ZWSP, "")
        assert line in native and roman not in native, line
        assert roman in latin and line not in latin, line


def test_hindi_is_in_latin_letters_whichever_is_chosen():
    v = _song("तुम ही हो", "next")
    for choice in ("native", "latin"):
        assert "Tum hi ho" in drawn(ctx_for(view=v, lyric_script=choice))


def test_the_song_title_follows_the_choice_too():
    v = lyrics.LyricsView(state="ready", track="Привет - Мир", lines=("a", "b"), times=(1.0, 3.0), index=0,
                          synced=True, exact=True, position=1.5)
    assert "Привет" in drawn(ctx_for(view=v)) and "Privet" in drawn(ctx_for(view=v, lyric_script="english"))


def test_switching_the_setting_redraws_at_once_not_from_a_stale_cache():
    state: dict = {}
    v = _song("Привет, мир", "next")
    def draw(**kw):
        ctx = ctx_for(view=v, **kw)
        ctx.state = state                      # the same scratch every frame, as in the app
        return drawn(ctx)

    a, b, c = draw(), draw(lyric_script="english"), draw()
    assert "Привет" in a and "Privet" in b and "Привет" in c


def test_barebones_jumps_to_the_new_line_instead_of_gliding():
    state: dict = {}
    run(view_at(0), 60, state, bare=True)
    first = row_with(run(view_at(1), 1, state, bare=True), "second")
    final = row_with(run(view_at(1), 90, state, bare=True), "second")
    assert first == final
