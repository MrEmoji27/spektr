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


def test_the_offset_tag_moves_every_line():
    """``[offset:+500]`` shows the words half a second sooner; minus, later. Never before zero."""
    assert lyrics.parse_lrc("[offset:+500]\n[00:10.00]a\n[00:00.20]b") == [(0.0, "b"), (9.5, "a")]
    assert lyrics.parse_lrc("[offset:-250]\n[00:10.00]a") == [(10.25, "a")]
    assert lyrics.parse_lrc("[offset: 1000 ]\n[00:10.00]a") == [(9.0, "a")]


def test_a_broken_offset_tag_is_ignored():
    assert lyrics.parse_lrc("[offset:soon]\n[00:10.00]a") == [(10.0, "a")]


def test_word_stamps_are_not_drawn():
    """Enhanced LRC times each word, ``<mm:ss.xx>``; those are not words to sing."""
    text = "[00:12.00]<00:12.00>Hello <00:12.50>dark <00:13.10>world<00:13.90>"
    assert lyrics.parse_lrc(text) == [(12.0, "Hello dark world")]


def test_word_stamps_in_square_brackets_keep_the_whole_line():
    """Some files stamp words with the line's own brackets; the line is all of them, from the first."""
    assert lyrics.parse_lrc("[00:12.00]Hello [00:12.50]dark [00:13.10]world") == [(12.0, "Hello dark world")]


def test_spaces_left_by_stamps_are_closed_up():
    assert lyrics.parse_lrc("[00:01.00]<00:01.00> a  <00:01.40>  b ") == [(1.0, "a b")]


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
    assert len(calls) == 7                  # lrclib twice, Kugou, Kuwo, NetEase, QQ Music, JioSaavn
    assert "api/get" in calls[0] and "api/search" in calls[1]
    asked = {h for u in calls[2:6] for h in ("kugou.com", "kuwo.cn", "163.com", "qq.com") if h in u}
    assert asked == {"kugou.com", "kuwo.cn", "163.com", "qq.com"}, "the four catalogues, asked together"
    assert "jiosaavn" in calls[6], "JioSaavn last, once they all came back empty"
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
    assert (index, progress) == (0, pytest.approx(0.5 / lyrics.SWEPT_SHARE))
    assert lyrics.line_at(LINES, 1.0 + 4.0 * lyrics.SWEPT_SHARE)[1] == pytest.approx(1.0), "then a breath"
    assert lyrics.line_at(LINES, 4.999)[0] == 0
    assert lyrics.line_at(LINES, 5.0) == (2, 0.0)


def test_two_lines_at_the_same_second_do_not_divide_by_zero():
    """The later of the two is the one being sung, and it starts there."""
    assert lyrics.line_at(LINES, 5.0)[1] == 0.0
    assert lyrics.line_at(LINES, 7.0) == (2, pytest.approx(0.5 / lyrics.SWEPT_SHARE))


def test_a_line_before_a_long_break_is_not_swept_across_the_whole_break():
    """A short line, then twenty seconds of guitar: the words are sung in seconds, not twenty."""
    lines = [(10.0, "short line"), (30.0, "after the solo")]
    _index, progress = lyrics.line_at(lines, 10.0 + lyrics.SUNG_MIN_S)
    assert progress == pytest.approx(1.0)
    assert lyrics.line_at(lines, 29.0) == (0, 1.0), "it stays whole on screen until the next line"


def test_a_long_line_gets_longer_to_sing():
    words = "a very long line with a great many words in it to be sung slowly " * 2
    lines = [(0.0, words), (60.0, "next")]
    _index, progress = lyrics.line_at(lines, lyrics.SUNG_MIN_S)
    assert 0.0 < progress < 1.0


def test_word_times_are_followed_past_where_a_guessed_sweep_ends():
    """A slow line with a time for every word: the last word waits for its own time."""
    line = (10.0, "one two three four")
    marks = (10.0, 12.0, 15.0, 17.5)
    found = lyrics.Lyrics([line, (30.0, "next")], True, 60.0, {line: marks})
    pairs = lyrics.with_breaks(found)
    for position, words in ((14.9, 2), (17.4, 3), (18.0, 4)):
        index, p = lyrics.line_at(pairs, position)
        lit = lyrics.snap_sweep(line[1], lyrics.line_progress(found, pairs, index, p, position), "word")
        assert index == 0 and round(lit * len(line[1])) == len(" ".join(line[1].split()[:words])), position


def test_the_last_line_runs_to_the_end():
    _index, progress = lyrics.line_at(LINES, 9.0 + lyrics.SWEPT_MIN_S / 2)
    assert progress == pytest.approx(0.5)
    assert lyrics.line_at(LINES, 9.0 + lyrics.SWEPT_MIN_S)[1] == pytest.approx(1.0)


def test_the_sweep_ends_before_the_line_leaves_for_a_break():
    """The words are done in about their sung time; the line then stands whole until the dots."""
    text = "ten words of about this size sung before a pause"
    lines = lyrics.with_breaks(lyrics.Lyrics([(10.0, text), (40.0, "next")], True, 60.0))
    span = lyrics.sweep_span(lines, 0)
    assert span == pytest.approx(lyrics.SWEPT_BASE_S + lyrics.SWEPT_PER_CELL_S * len(text))
    assert span < lyrics._sung_s(text) < lines[1][0] - 10.0
    close = [(10.0, text), (13.0, "next")]
    assert lyrics.sweep_span(close, 0) == pytest.approx(3.0 * lyrics.SWEPT_SHARE), "the next line still ends it"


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
    assert "\u25ac" not in guess and "timing estimated" not in guess   # no foot note since 2026-11-07


def test_a_paused_player_says_so():
    assert "II paused" in text_of(run(view_at(1, playing=False)))
    assert "II paused" not in text_of(run(view_at(1, playing=True)))


def test_plain_lyrics_are_not_labelled_and_scroll_with_the_song():
    assert "plain lyrics" not in text_of(run(view_at(1, synced=False)))   # noise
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
    s = config.load()
    s.lyrics_lookup = True
    config.save(s)
    assert config.load().lyrics_lookup is True
    s = config.load()
    s.lyrics_lookup = False
    config.save(s)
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
    assert view.progress == pytest.approx(0.25 / lyrics.SWEPT_SHARE)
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
    outro = 8.0 + lyrics.SUNG_MIN_S + lyrics.BREAK_HOLD_S       # a long wait follows the last line
    assert view.lines == ("one", "", "three", "") and view.times == (0.0, 4.0, 8.0, outro)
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
    assert app._lyrics_clock.position == pytest.approx(1.5)
    app.action_gain(1)
    assert app._lyrics_clock.position == pytest.approx(1.0)


def test_the_right_bracket_lights_a_line_later_as_the_timing_row_does(app_for):
    """``]`` and a positive lyrics timing both mean later. The keys ran the other way once."""
    app = app_for(lyrics_lookup=True)
    app._follow_song(_Song())
    app._lyrics_state = "ready"
    app._lyrics = lyrics.Lyrics([(0.0, "one"), (4.0, "two")], True)
    said = []
    app.notify = lambda text, **k: said.append(text)  # type: ignore[method-assign]

    def lit(at, keys=0, timing=0):
        app._lyrics_clock.start(at)
        app.settings.lyrics_delay_ms = timing
        for _ in range(abs(keys)):
            app.action_gain(1 if keys > 0 else -1)
        return app.lyrics_view().index

    assert lit(3.8) == 0 and lit(4.2) == 1
    assert lit(3.8, keys=-1) == 1 and lit(3.8, timing=-500) == 1, "earlier: lit before it was due"
    assert lit(4.2, keys=1) == 0 and lit(4.2, timing=500) == 0, "later: not lit yet"
    assert "earlier" in said[0] and "later" in said[1]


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


def test_the_exact_ask_carries_the_players_length(route, _isolated_config_dir):
    calls = route([("api/get", _rec())])
    lyrics.fetch("Tere Vaaste", "Varun Jain", duration=250.4)
    assert "duration=250" in calls[0]


def test_an_exact_answer_of_another_length_is_another_song(route, _isolated_config_dir):
    # A composer's two songs of one name (2026-11-05, a Dev D song showed another film's words).
    route([("api/get", _rec(length=163.0, lines=("the other song", "its words"))),
           ("api/search", [_rec(length=163.0, lines=("the other song", "its words")),
                           _rec(length=250.0, lines=("this song", "these words"))])])
    got = lyrics.fetch("Tere Vaaste", "Varun Jain", duration=250.0)
    assert got is not None and got.lines[0][1] == "this song"


def test_a_search_never_takes_a_song_of_another_length(route, _isolated_config_dir):
    route([("api/search", [_rec(length=163.0, lines=("the other song", "its words"))])])
    assert lyrics.fetch("Tere Vaaste", "Varun Jain", duration=250.0) is None


def test_without_a_length_from_the_player_the_name_is_enough(route, _isolated_config_dir):
    route([("api/search", [_rec(length=163.0)])])
    assert lyrics.fetch("Tere Vaaste", "Varun Jain") is not None


def test_timed_beats_untimed_and_latin_beats_devanagari_in_a_search(route, _isolated_config_dir):
    route([("api/search", [_rec(synced=False), _rec(lines=DEVA), _rec(lines=("latin one", "latin two"))])])
    got = lyrics.fetch("Tere Vaaste", "Varun Jain")
    assert got is not None and got.synced and got.lines[0][1] == "latin one"


def test_timed_devanagari_beats_untimed_latin_words_already_in_hand(route, _isolated_config_dir):
    """The exact lookup had untimed Latin words; the only timed upload is in Devanagari, which the
    grid writes in Latin letters anyway. Untimed words run lines ahead of the singer (2026-12-01)."""
    route([("api/get", _rec(synced=False)), ("api/search", [_rec(synced=False), _rec(lines=DEVA)])])
    got = lyrics.fetch("Tere Vaaste", "Varun Jain")
    assert got is not None and got.synced and got.lines[0][1] == DEVA[0]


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


def test_a_miss_asks_each_service_once_and_never_more_than_eleven_requests(route, _isolated_config_dir):
    calls = route([])
    lyrics.fetch("Nothing", "Nobody")
    assert len(calls) == 7
    many = {"candidates": [{"id": str(i), "accesskey": "a", "singer": "Nobody", "song": "Nothing",
                            "duration": 0} for i in range(9)]}
    lyrics._SESSION_CACHE.clear()
    kuwo = {"abslist": [{"NAME": "Nothing", "ARTIST": "Nobody", "DURATION": "0", "MUSICRID": f"MUSIC_{i}"}
                        for i in range(9)]}
    calls = route([("krcs.kugou.com", many), ("lyrics.kugou.com", {"content": ""}),
                   ("search.kuwo.cn", kuwo), ("kuwo.cn/openapi", {"data": {"lrclist": []}})])
    lyrics.fetch("Nothing", "Nobody")
    assert len(calls) == 2 + 1 + lyrics.KUGOU_TRIES + 1 + lyrics.KUWO_TRIES + 3 == 11


def test_only_the_title_and_the_artist_ever_leave(route, _isolated_config_dir):
    calls = route([])
    lyrics.fetch("Some Song (Live)", "Some Artist", duration=200.0)
    assert len(calls) == 7
    hosts = ("https://lrclib.net/api/get?", "https://lrclib.net/api/search?",
             "https://krcs.kugou.com/search?", "https://search.kuwo.cn/r.s?",
             "https://music.163.com/api/search/get?", "https://c.y.qq.com/soso/fcgi-bin/client_search_cp?",
             "https://www.jiosaavn.com/api.php?")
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
    assert any("kugou" in u for u in calls) and any("kuwo" in u for u in calls)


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


# ── matching the song, across names and scripts (2026-10-09) ────────────────

def test_a_short_title_inside_the_catalogues_long_one_is_the_song():
    """Players say "Oo Antava"; lrclib says "Oo Antava Oo Oo Antava". The artist settles it."""
    rec = {"trackName": "Oo Antava Oo Oo Antava", "artistName": "Indravathi Chauhan"}
    assert lyrics._same_song(rec, "Oo Antava", "Indravathi Chauhan")
    rec = {"trackName": "Entammede Jimikki Kammal", "artistName": "Vineeth Sreenivasan, Shaan Rahman"}
    assert lyrics._same_song(rec, "Jimikki Kammal", "Vineeth Sreenivasan")


def test_a_title_inside_another_needs_the_artist_too():
    rec = {"trackName": "Lemon Tree", "artistName": "Fools Garden"}
    assert not lyrics._same_song(rec, "Lemon", "Kenshi Yonezu")
    assert not lyrics._same_song(rec, "Lemon", ""), "no artist: only a close title will do"


def test_a_title_inside_another_must_be_whole_words():
    rec = {"trackName": "Kesariyaan", "artistName": "Arijit Singh"}
    assert not lyrics._same_song({"trackName": "Kesariyaan Re", "artistName": "Arijit Singh"}, "Kesariya", "Arijit Singh")
    assert lyrics._same_song({"trackName": "Kesariya Tera", "artistName": "Arijit Singh"}, "Kesariya", "Arijit Singh")
    assert rec


def test_an_artist_in_another_script_is_the_same_when_the_length_agrees():
    """Kuwo knows Kenshi Yonezu as 米津玄師. The names cannot meet; the recording's length can."""
    rec = {"trackName": "Lemon", "artistName": "米津玄師", "duration": 256.0}
    assert lyrics._same_song(rec, "Lemon", "Kenshi Yonezu", 256.0)
    assert lyrics._same_song(rec, "Lemon", "Kenshi Yonezu", 258.5)
    assert not lyrics._same_song(rec, "Lemon", "Kenshi Yonezu", 275.0), "another recording"
    assert not lyrics._same_song(rec, "Lemon", "Kenshi Yonezu"), "no length to check: no"
    other = {"trackName": "Lemon", "artistName": "Sumire", "duration": 256.0}
    assert not lyrics._same_song(other, "Lemon", "Kenshi Yonezu", 256.0), "same script, other artist"


def test_chinese_catalogue_decoration_is_cut_from_titles():
    assert lyrics.clean_title("Lemon-《Unnatural》日剧主题曲") == "Lemon"
    assert lyrics.clean_title("Idol-《【我推的孩子】》TV动画片头曲|第1话片尾曲") == "Idol"
    assert lyrics.clean_title("晴天【Live】") == "晴天"
    assert lyrics.clean_title("《Song》") == "《Song》", "nothing left: keep it"


def test_kuwo_finds_a_japanese_song_under_its_japanese_artist_name(route):
    hit = {"abslist": [
        {"NAME": "Lemon", "ARTIST": "Kenshi Yonezu", "DURATION": "27", "MUSICRID": "MUSIC_1"},
        {"NAME": "Lemon-《Unnatural》日剧主题曲", "ARTIST": "米津玄師", "DURATION": "256", "MUSICRID": "MUSIC_2"},
    ]}
    calls = route([("search.kuwo.cn", hit), ("kuwo.cn/openapi", _kuwo_rows((1.0, "夢ならばどれほどよかったでしょう")))])
    got = lyrics.fetch("Lemon", "Kenshi Yonezu", duration=256.0)
    assert got is not None and got.synced
    assert any("musicId=2" in u for u in calls) and not any("musicId=1" in u for u in calls)


def test_kuwo_ampersands_are_read_as_ampersands(monkeypatch):
    lyrics._SESSION_CACHE.clear()
    slashes = "\\" * 4                       # what Kuwo sends; read, it is two backslashes and u0026
    body = "{'abslist':[{'NAME':'Spring Day','ARTIST':'BTS" + slashes + "u0026IU','DURATION':'274','MUSICRID':'MUSIC_7'}]}"
    monkeypatch.setattr(lyrics, "_get", lambda url, timeout: (body, True))
    found, _ok = lyrics._kuwo_search("Spring Day", "BTS", 5.0)
    assert lyrics._kuwo_artist(found[0]) == "BTS&IU"


# ── a busy server is asked again (2026-10-09) ───────────────────────────────

def _busy_then(monkeypatch, codes, after=b'[]', retry_after="1"):
    """A urlopen that answers each code in ``codes`` as an HTTP error, then ``after``."""
    calls, naps = [], []
    queue = list(codes)

    def fake(request, timeout=None):
        calls.append(request.full_url)
        if queue:
            headers = {"Retry-After": retry_after} if retry_after is not None else {}
            raise HTTPError(request.full_url, queue.pop(0), "busy", headers, None)
        return _Response(after)

    monkeypatch.setattr(lyrics, "urlopen", fake)
    monkeypatch.setattr(lyrics.time, "sleep", naps.append)
    return calls, naps


def test_a_503_with_retry_after_is_asked_again(monkeypatch):
    """lrclib.net answers 503, Retry-After: 1, to about a third of searches. One blip is not a miss."""
    calls, naps = _busy_then(monkeypatch, [503], after=b'{"ok": 1}')
    assert lyrics._call("https://lrclib.net/api/search?q=x", 5.0) == ({"ok": 1}, True)
    assert len(calls) == 2 and naps == [1.0]


def test_busy_answers_are_asked_again_at_most_twice(monkeypatch):
    calls, naps = _busy_then(monkeypatch, [503, 429, 503])
    assert lyrics._call("https://lrclib.net/api/search?q=x", 5.0) == (None, False)
    assert len(calls) == 3 and len(naps) == 2


def test_a_long_retry_after_is_not_waited_for(monkeypatch):
    calls, naps = _busy_then(monkeypatch, [503], retry_after="120")
    assert lyrics._call("https://lrclib.net/api/search?q=x", 5.0) == (None, False)
    assert len(calls) == 1 and naps == []


def test_a_404_is_never_asked_again(monkeypatch):
    calls, naps = _busy_then(monkeypatch, [404])
    assert lyrics._call("https://lrclib.net/api/get?x=1", 5.0) == (None, True)
    assert len(calls) == 1 and naps == []


def test_a_busy_answer_without_retry_after_waits_a_moment(monkeypatch):
    calls, naps = _busy_then(monkeypatch, [502], retry_after=None)
    assert lyrics._call("https://lrclib.net/api/search?q=x", 5.0) == ([], True)
    assert len(calls) == 2 and naps == [lyrics.BUSY_WAIT_S]



# ── NetEase, QQ Music and JioSaavn (2026-10-09) ─────────────────────────────

NETEASE_HIT = {"code": 200, "result": {"songs": [
    {"id": 1, "name": "Lemon", "artists": [{"name": "Sumire"}], "duration": 126000},
    {"id": 2, "name": "Lemon", "artists": [{"name": "米津玄師"}], "duration": 256000},
]}}
NETEASE_WORDS = {"code": 200, "lrc": {"lyric": "[00:00.00] 作词 : 米津玄師\n[00:01.00]夢ならばどれほどよかったでしょう\n"
                                              "[00:05.00]未だにあなたのことを夢にみる\n"}}


def test_netease_is_asked_after_kuwo_and_its_credits_are_left_out(route):
    calls = route([("music.163.com/api/search", NETEASE_HIT), ("music.163.com/api/song/lyric", NETEASE_WORDS)])
    got = lyrics.fetch("Lemon", "Kenshi Yonezu", duration=256.0)
    assert got is not None and got.synced and got.duration == 256.0
    assert got.lines == [(1.0, "夢ならばどれほどよかったでしょう"), (5.0, "未だにあなたのことを夢にみる")]
    assert any("song/lyric?id=2" in u for u in calls) and not any("song/lyric?id=1" in u for u in calls)
    assert all(any(host in u for u in calls) for host in ("kuwo", "163.com"))


QQ_HIT = {"code": 0, "data": {"song": {"list": [
    {"songmid": "003abc", "songname": "Spring Day", "singer": [{"name": "BTS"}], "interval": 274},
]}}}
QQ_WORDS = {"retcode": 0, "lyric": "&#91;00&#58;01&#46;00&#93;보고 싶다&#10;&#91;00&#58;04&#46;00&#93;이렇게 말하니까 더 보고 싶다&#10;"}


def test_qq_music_is_asked_after_netease_and_its_escaped_words_are_read(route):
    calls = route([("c.y.qq.com/soso", QQ_HIT), ("c.y.qq.com/lyric", QQ_WORDS)])
    got = lyrics.fetch("Spring Day", "BTS", duration=274.0)
    assert got is not None and got.synced
    assert got.lines == [(1.0, "보고 싶다"), (4.0, "이렇게 말하니까 더 보고 싶다")]
    assert any("songmid=003abc" in u for u in calls)
    assert all(any(host in u for u in calls) for host in ("163.com", "qq.com"))


def test_qq_music_and_netease_are_sent_their_own_referer(monkeypatch):
    lyrics._SESSION_CACHE.clear()
    seen = {}

    def fake(request, timeout=None):
        seen[request.full_url.split("/")[2]] = request.get_header("Referer")
        raise HTTPError(request.full_url, 404, "Not Found", None, None)

    monkeypatch.setattr(lyrics, "urlopen", fake)
    lyrics.fetch("Some Song", "Some Artist", duration=200.0)
    assert seen["music.163.com"] == "https://music.163.com/"
    assert seen["c.y.qq.com"] == "https://y.qq.com/"
    assert seen["lrclib.net"] is None, "lrclib.net is asked plainly, as before"


SAAVN_HIT = {"results": [
    {"id": "aaa", "title": "Tum Hi Ho (From &quot;Aashiqui 2&quot;)", "more_info": {
        "has_lyrics": "false", "duration": "261", "artistMap": {"primary_artists": [{"name": "Arijit Singh"}]}}},
    {"id": "bbb", "title": "Tum Hi Ho", "more_info": {
        "has_lyrics": "true", "duration": "262",
        "artistMap": {"primary_artists": [{"name": "Mithoon"}, {"name": "Arijit Singh"}]}}},
]}
SAAVN_WORDS = {"lyrics": "Lights Go Low Along The Wall<br>Every Window Hums A Tune<br><br>We Count The Beats Tonight"}


def test_jiosaavn_is_the_last_place_to_look_and_gives_plain_words(route):
    calls = route([("__call=search.getResults", SAAVN_HIT), ("__call=lyrics.getLyrics", SAAVN_WORDS)])
    got = lyrics.fetch("Tum Hi Ho", "Arijit Singh", duration=262.0)
    assert got is not None and not got.synced and got.duration == 262.0
    assert [t for _w, t in got.lines] == [
        "Lights Go Low Along The Wall", "Every Window Hums A Tune", "We Count The Beats Tonight"]
    assert any("lyrics_id=bbb" in u for u in calls) and not any("lyrics_id=aaa" in u for u in calls)
    assert "jiosaavn" in calls[-1]


def test_jiosaavn_is_not_asked_when_any_words_were_found(route):
    plain = {"trackName": "Tum Hi Ho", "artistName": "Arijit Singh", "plainLyrics": "a\nb", "duration": 262.0}
    calls = route([("lrclib.net/api/get", plain), ("__call=search.getResults", SAAVN_HIT),
                   ("__call=lyrics.getLyrics", SAAVN_WORDS)])
    got = lyrics.fetch("Tum Hi Ho", "Arijit Singh", duration=262.0)
    assert got is not None and [t for _w, t in got.lines] == ["a", "b"]
    assert not any("jiosaavn" in u for u in calls)


def test_jiosaavn_words_for_another_recording_are_not_taken(route):
    calls = route([("__call=search.getResults", SAAVN_HIT), ("__call=lyrics.getLyrics", SAAVN_WORDS)])
    assert lyrics.fetch("Tum Hi Ho", "Arijit Singh", duration=330.0) is None
    assert not any("lyrics.getLyrics" in u for u in calls)


# ── words that keep time (2026-10-09) ───────────────────────────────────────

def test_word_stamps_are_kept_as_times_for_each_word():
    rows = lyrics.parse_lrc_marked("[00:12.00]<00:12.00>Lights <00:12.50>go <00:13.10>low")
    assert rows == [(12.0, "Lights go low", (12.0, 12.5, 13.1))]


def test_square_bracket_word_stamps_are_kept_too_and_the_first_words_take_the_line_time():
    rows = lyrics.parse_lrc_marked("[00:12.00]Lights go [00:12.80]low [00:13.40]tonight")
    assert rows == [(12.0, "Lights go low tonight", (12.0, 12.0, 12.8, 13.4))]


def test_a_line_without_word_stamps_has_no_marks_and_parse_lrc_is_unchanged():
    assert lyrics.parse_lrc_marked("[00:01.00]plain line") == [(1.0, "plain line", None)]
    assert lyrics.parse_lrc("[00:12.00]<00:12.00>Lights <00:12.50>go") == [(12.0, "Lights go")]


def test_the_offset_moves_the_word_stamps_too():
    rows = lyrics.parse_lrc_marked("[offset:+500]\n[00:12.00]<00:12.00>a <00:13.00>b")
    assert rows == [(11.5, "a b", (11.5, 12.5))]


def test_lrclib_answers_carry_their_word_marks():
    found = lyrics._from_payload({"syncedLyrics": "[00:02.00]<00:02.00>one <00:03.00>two\n[00:05.00]three"})
    assert found.marks == {(2.0, "one two"): (2.0, 3.0)}


def test_paced_follows_the_word_stamps():
    text = "aa bbbbbbbbbbbb cc"                      # the long word sung fast, the short ones slow
    marks = (10.0, 13.0, 13.5)
    at = lambda pos: lyrics.paced(text, (pos - 10.0) / 4.0, marks, 10.0, 4.0)  # noqa: E731
    assert at(10.0) == 0.0
    assert at(12.9) < 3 / 18, "still on the first word for three seconds"
    assert at(13.5) >= 15 / 18 - 1e-9, "the long word is through in half a second"
    assert 3 / 18 < at(13.25) < 15 / 18, "and swept across while it is sung"
    assert at(14.0) == pytest.approx(1.0)


def test_paced_without_stamps_weights_words_by_syllables():
    text = "a extraordinary"
    early = lyrics.paced(text, 0.2, None, 0.0, 4.0)
    assert early > 2 / 15, "a one-syllable word is done in a fraction of the line, not its share of letters"
    points = [lyrics.paced(text, p / 20, None, 0.0, 4.0) for p in range(21)]
    assert points[0] == 0.0 and points[-1] == pytest.approx(1.0)
    assert all(b >= a for a, b in zip(points, points[1:])), "never goes backwards"


def test_paced_handles_scripts_without_vowels_and_empty_lines():
    points = [lyrics.paced("晴れの日 に 会いましょう", p / 10, None, 0.0, 3.0) for p in range(11)]
    assert points[0] == 0.0 and points[-1] == pytest.approx(1.0)
    assert all(b >= a for a, b in zip(points, points[1:]))
    assert lyrics.paced("", 0.4, None, 0.0, 3.0) == 0.4
    assert lyrics.paced("one two", 0.5, (1.0,), 0.0, 3.0) == lyrics.paced("one two", 0.5, None, 0.0, 3.0), \
        "marks that do not match the words are ignored"


def test_line_progress_uses_the_word_times_for_synced_lyrics_only():
    pairs = [(10.0, "aa bbbbbbbbbbbb cc"), (14.0, "next")]
    found = lyrics.Lyrics(pairs, True, 100.0, {(10.0, "aa bbbbbbbbbbbb cc"): (10.0, 13.0, 13.5)})
    index, raw = lyrics.line_at(pairs, 12.0)
    assert index == 0 and raw == pytest.approx(0.5 / lyrics.SWEPT_SHARE)
    assert lyrics.line_progress(found, pairs, index, raw) < 3 / 18, "the time says: still on the first word"
    plain = lyrics.Lyrics(pairs, False, 100.0)
    assert lyrics.line_progress(plain, pairs, index, raw) == raw, "unsynced lyrics are left alone"
    assert lyrics.line_progress(found, pairs, -1, 0.0) == 0.0



# ── the catalogues are asked together (2026-10-09) ──────────────────────────

def _slow_route(monkeypatch, table, delay):
    """A urlopen that answers by address after ``delay`` seconds a call, and 404s for the rest."""
    import threading
    import time as _time

    lyrics._SESSION_CACHE.clear()
    calls, lock = [], threading.Lock()

    def fake(request, timeout=None):
        with lock:
            calls.append(request.full_url)
        for needle, answer, wait in table:
            if needle in request.full_url:
                _time.sleep(wait)
                return _Response(json.dumps(answer).encode())
        _time.sleep(delay)
        raise HTTPError(request.full_url, 404, "Not Found", None, None)

    monkeypatch.setattr(lyrics, "urlopen", fake)
    return calls


def test_a_miss_takes_as_long_as_the_slowest_catalogue_not_all_of_them(monkeypatch):
    import time as _time

    _slow_route(monkeypatch, [], delay=0.3)
    t0 = _time.monotonic()
    assert lyrics.fetch("Nothing", "Nobody", duration=200.0) is None
    spent = _time.monotonic() - t0
    # lrclib twice and JioSaavn are in line; the four catalogues share one wait. In a row this was 2.1 s.
    assert spent < 1.75, spent


def test_kugou_still_wins_when_netease_answers_first(monkeypatch):
    kugou_hit = {"candidates": [{"id": "1", "accesskey": "k", "singer": "Blur", "song": "Song 2", "duration": 122000}]}
    kugou_words = {"content": __import__("base64").b64encode(b"[00:01.00]from kugou\n").decode()}
    netease = ({"code": 200, "result": {"songs": [{"id": 9, "name": "Song 2", "artists": [{"name": "Blur"}],
                                                  "duration": 122000}]}},
               {"code": 200, "lrc": {"lyric": "[00:01.00]from netease\n"}})
    _slow_route(monkeypatch, [("krcs.kugou.com", kugou_hit, 0.4), ("lyrics.kugou.com", kugou_words, 0.0),
                              ("music.163.com/api/search", netease[0], 0.0),
                              ("music.163.com/api/song/lyric", netease[1], 0.0)], delay=0.0)
    got = lyrics.fetch("Song 2", "Blur", duration=122.0)
    assert got is not None and got.lines == [(1.0, "from kugou")]


def test_a_hung_catalogue_does_not_hold_the_lookup_past_its_budget(monkeypatch):
    import time as _time

    monkeypatch.setattr(lyrics, "FETCH_BUDGET_S", 1.5)
    _slow_route(monkeypatch, [("search.kuwo.cn", {"abslist": []}, 5.0)], delay=0.0)
    t0 = _time.monotonic()
    lyrics.fetch("Nothing", "Nobody", duration=200.0)
    assert _time.monotonic() - t0 < 2.5


def test_sweep_lights_a_word_whole_or_the_line_at_once():
    text = "made up words here"          # cells: made 0-4, up 5-7, words 8-13, here 14-18
    assert lyrics.snap_sweep(text, 0.3, "smooth") == 0.3
    assert lyrics.snap_sweep(text, 0.06, "word") == 4 / 18          # in "made": all of it
    assert lyrics.snap_sweep(text, 4.5 / 18, "word") == 4 / 18      # in the space: holds
    assert lyrics.snap_sweep(text, 9 / 18, "word") == 13 / 18       # into "words": all of it
    assert lyrics.snap_sweep(text, 0.01, "line") == 1.0
    assert lyrics.snap_sweep(text, 0.0, "line") == 0.0              # not begun: dark
    assert lyrics.snap_sweep("こんにちは", 0.4, "word") == 0.4       # no spaces: letter by letter


def test_sweep_words_split_by_the_wide_japanese_space():
    text = "あいう　えおか"                      # cells: 6, a wide space 2, 6: 14
    assert lyrics.snap_sweep(text, 2 / 14, "word") == 6 / 14
    assert lyrics.snap_sweep(text, 9 / 14, "word") == 1.0           # in the last word: all of it


def test_words_timed_past_the_recording_are_another_cuts_and_go_untimed():
    # A 200 s recording whose upload times its words from 2:01 to 5:41 (a longer cut's times).
    late = "[02:01.00]a made up line\n[05:41.00]another made up line"
    found = lyrics._from_payload({"syncedLyrics": late, "plainLyrics": "a made up line\nanother made up line",
                                  "duration": 200.0})
    assert found is not None and not found.synced
    assert [t for _w, t in found.lines] == ["a made up line", "another made up line"]
    # Within the length (an outro line a few seconds past is fine), the times stay.
    fine = lyrics._from_payload({"syncedLyrics": "[00:10.00]one\n[03:25.00]two", "duration": 200.0})
    assert fine.synced
    # No length known: nothing to check against.
    assert lyrics._from_payload({"syncedLyrics": late}).synced


def test_the_last_guard_drops_times_past_the_players_length(monkeypatch):
    lyrics._SESSION_CACHE.clear()
    timed = lyrics.Lyrics([(121.0, "a made up line"), (341.0, "another made up line")], True, 0.0)
    monkeypatch.setattr(lyrics, "_request", lambda *a, **k: (timed, False))
    monkeypatch.setattr(lyrics, "_search", lambda *a, **k: ([], False))
    monkeypatch.setattr(lyrics, "_ask_catalogues", lambda *a, **k: (None, False))
    monkeypatch.setattr(lyrics, "_jiosaavn", lambda *a, **k: (None, False))
    found = lyrics.fetch("Made Up Song", "Nobody", 5.0, 204.0)
    assert found is not None and not found.synced and len(found.lines) == 2


def test_an_instrumental_part_does_not_keep_the_last_line_up():
    found = lyrics.Lyrics([(10.0, "a short line"), (60.0, "the next one"), (66.0, "and on")], True, 120.0, {})
    shown = lyrics.with_breaks(found, 120.0)
    gap = 10.0 + lyrics.SUNG_MIN_S + lyrics.BREAK_HOLD_S
    assert shown == [(10.0, "a short line"), (gap, ""), (60.0, "the next one"), (66.0, "and on"),
                     (66.0 + lyrics.SUNG_MIN_S + lyrics.BREAK_HOLD_S, "")]
    index, progress = lyrics.line_at(shown, (gap + 60.0) / 2)
    assert index == 1 and abs(progress - 0.5) < 0.01                  # the dots, half full


def test_lines_close_together_and_untimed_words_get_no_break():
    close = lyrics.Lyrics([(1.0, "one"), (9.0, "two"), (17.0, "three")], True, 22.0, {})
    assert lyrics.with_breaks(close, 22.0) == close.lines
    plain = lyrics.Lyrics([(0.0, "one"), (4.0, "two")], False, 200.0, {})
    assert lyrics.with_breaks(plain, 200.0) == plain.lines


def test_a_files_own_late_blank_is_not_doubled():
    found = lyrics.Lyrics([(0.0, "sung"), (30.0, ""), (50.0, "again")], True, 56.0, {})
    assert [t for _w, t in lyrics.with_breaks(found, 56.0)] == ["sung", "", "again"]


def test_a_stamp_inside_a_word_is_not_a_space():
    """Enhanced LRC times Japanese letter by letter and splits English syllables; the stamps put
    spaces in the words ("夜 の 電車", 2026-12-08). A word takes the time of its first letter."""
    got = lyrics.parse_lrc_marked("[00:01.00]<00:01.00>夜<00:01.50>の<00:02.00>電車")
    assert got == [(1.0, "夜の電車", (1.0,))]
    got = lyrics.parse_lrc_marked("[00:01.00]<00:01.00>Hel<00:01.40>lo <00:02.00>world")
    assert got == [(1.0, "Hello world", (1.0, 2.0))]


def test_the_word_sweep_lights_whole_tamil_words():
    """``paced`` and the drawing count an Indian script in clusters; the word sweep counted cells
    and lit half words in Tamil (2026-12-08)."""
    from spektr_audio import lyrictext as LT

    text = "ஜீவன் நதி, காதல் கடல், நெஞ்சே"
    ends, at = {0}, 0
    for word in text.split():
        at += len(LT.clusters(word))
        ends.add(at)
        at += 1
    for p in (0.05, 0.2, 0.3, 0.45, 0.5, 0.65, 0.7, 0.85, 0.95):
        assert LT.native_progress(text, lyrics.snap_sweep(text, p, "word")) in ends, p


# ── the uploads vote on the timing ───────────────────────────


def _upload(times, word="la", length=300.0, name="Song", shift=0.0):
    rows = "\n".join(f"[{int(t + shift) // 60:02d}:{(t + shift) % 60:05.2f}] {word} {i}" for i, t in enumerate(times))
    return {"trackName": name, "artistName": "Artist", "duration": length, "syncedLyrics": rows}


_SUNG = [60.0 + 6.0 * i for i in range(30)]
_BAD = [12.0] + [t + 3.0 for t in _SUNG[1:20]]                     # starts far too early, drifts, stops short


def _starts(found):
    return [t for t, line in found.lines if line.strip()][0]


def _vote(first, others, duration=300.0):
    return lyrics._agreed(lyrics._from_payload(first), others, "Song", "Artist", duration)


def test_a_copy_the_other_uploads_disagree_with_is_given_up():
    good = [_upload(_SUNG, shift=s) for s in (0.0, 0.3, 0.6)]
    got = _vote(_upload(_BAD), [_upload(_BAD), *good])
    assert _starts(got) >= 60.0 and len(got.lines) == 30


def test_a_copy_the_others_agree_with_is_kept_word_for_word():
    first = _upload(_SUNG, word="mine", shift=0.2)
    got = _vote(first, [_upload(_SUNG, shift=s) for s in (0.0, 0.4, 0.6)] + [_upload(_BAD)])
    assert got.lines == lyrics._from_payload(first).lines


def test_one_timing_uploaded_many_times_has_one_vote():
    first = _upload(_BAD)
    assert _vote(first, [_upload(_SUNG)] * 8).lines == lyrics._from_payload(first).lines


def test_another_length_or_another_song_does_not_vote():
    first, shifts = _upload(_BAD), (0.0, 0.3, 0.6)
    for others in ([_upload(_SUNG, shift=s, length=240.0) for s in shifts],
                   [_upload(_SUNG, shift=s, name="Nothing Like It") for s in shifts]):
        assert _vote(first, others).lines == lyrics._from_payload(first).lines


def test_a_vote_never_changes_the_letters():
    first = _upload(_BAD)
    others = [_upload(_SUNG, word="さくら", shift=s) for s in (0.0, 0.3, 0.6)]
    assert _vote(first, others).lines == lyrics._from_payload(first).lines


@pytest.mark.parametrize("native", [False, True])
def test_the_lookup_asks_the_others_when_the_first_answer_is_exact(monkeypatch, native):
    lyrics._SESSION_CACHE.clear()
    monkeypatch.setattr(lyrics, "_request", lambda *a, **k: (lyrics._from_payload(_upload(_BAD)), True))
    monkeypatch.setattr(lyrics, "_search", lambda *a, **k: ([_upload(_SUNG, shift=s) for s in (0.0, 0.3, 0.6)], True))
    assert _starts(lyrics.fetch("Song", "Artist", duration=300.0, native=native)) >= 60.0
    lyrics._SESSION_CACHE.clear()
    monkeypatch.setattr(lyrics, "_search", lambda *a, **k: ([], False))           # no answer: the first one stays
    assert _starts(lyrics.fetch("Song", "Artist", duration=300.0)) == 12.0


def test_the_length_coming_late_asks_again_and_the_words_stay_up(app_for, monkeypatch):
    app = app_for(lyrics_lookup=True)
    asked = []
    monkeypatch.setattr(app, "_look_up_lyrics", lambda t: (asked.append(t.duration),
                                                           setattr(app, "_lyrics_asked", float(t.duration or 0.0))))
    song = _Song()
    for length in (None, 122.0, 122.0, 122.4):
        song.duration = length
        app._follow_song(song)
        app._lyrics, app._lyrics_state = lyrics.Lyrics([(0.0, "one")], True), "ready"
    assert asked == [None, 122.0]
    assert app._lyrics is not None and app._lyrics_state == "ready"


# ── words inside a line, timed by the copies with shorter lines ──


def _lrc(rows, length=300.0):
    text = "\n".join(f"[{int(t) // 60:02d}:{t % 60:05.2f}]{line}" for t, line in rows)
    return {"trackName": "Song", "artistName": "Artist", "duration": length, "syncedLyrics": text}


_JOINED = [(60.0, "one two three four five six seven eight"), (67.0, "nine ten"), (75.0, "eleven twelve")]


def _split(at, shift=0.0):
    return _lrc([(60.0 + shift, "one two three four"), (at, "five six seven eight"), (67.0 + shift, "nine ten"),
                 (75.0 + shift, "eleven twelve")])


def _word_times(others):
    found = lyrics._from_payload(_lrc(_JOINED))
    got = lyrics._anchored(found, others, "Song", "Artist", 300.0)
    assert got.lines == found.lines
    return got.marks.get(_JOINED[0])


def test_a_joined_line_takes_its_middle_from_the_copies_that_split_it():
    marks = _word_times([_split(62.0, 0.3), _split(62.2, 0.7)])
    assert len(marks) == 8 and list(marks) == sorted(marks)
    assert marks[0] == 60.0 and marks[4] == pytest.approx(62.1)
    assert marks[-1] < 67.0
    # The sweep follows: at 62.1 s the first half is lit, not a third of the line.
    found = lyrics.Lyrics(_JOINED, True, 300.0, {_JOINED[0]: marks})
    index, p = lyrics.line_at(_JOINED, 62.1)
    half = len("one two three four ") / len(_JOINED[0][1])
    assert lyrics.line_progress(found, _JOINED, index, p) == pytest.approx(half, abs=0.03)


def test_one_copy_or_copies_that_disagree_time_no_word():
    assert _word_times([_split(62.0, 0.3)]) is None
    assert _word_times([_split(62.0, 0.3)] * 5) is None, "one timing uploaded five times is one opinion"
    assert _word_times([_split(61.0, 0.3), _split(64.5, 0.7)]) is None


def test_word_times_of_its_own_are_kept():
    own = (60.0, 60.5, 61.0, 61.5, 63.0, 63.5, 64.0, 64.5)
    found = lyrics.Lyrics(list(_JOINED), True, 300.0, {_JOINED[0]: own})
    got = lyrics._by_all(found, [_split(62.0, 0.3), _split(62.2, 0.7)], "Song", "Artist", 300.0)
    assert got.marks[_JOINED[0]] == own


def test_a_timing_uploaded_many_times_does_not_pull_the_median():
    rows = [(60.0 + 6.0 * i, f"la {i}") for i in range(20)]
    moved = [_lrc([(t + s, line) for t, line in rows]) for s in (0.4, 0.4, 0.4, 0.4, 0.1)]
    got = lyrics._retime(lyrics._from_payload(_lrc(rows)), moved, "Song", "Artist", 300.0)
    assert got.lines[5][0] == pytest.approx(90.1, abs=0.02)


def test_the_list_moves_to_the_next_line_just_before_it_is_sung():
    times = (10.0, 20.0, 20.8)
    assert lyrics.scroll_index(times, 0, 19.6) == 0
    assert lyrics.scroll_index(times, 0, 19.75) == 1
    assert lyrics.scroll_index(times, 1, 20.5) == 1, "a short line keeps most of its own time"
    assert lyrics.scroll_index(times, 1, 20.65) == 2
    assert lyrics.scroll_index(times, 2, 99.0) == 2
    assert lyrics.scroll_index(times, -1, 9.8) == 0 and lyrics.scroll_index(times, -1, 5.0) == -1
    assert lyrics.scroll_index((), -1, 5.0) == -1


def test_the_coming_line_has_nearly_arrived_when_its_first_word_lights():
    words = tuple(f"line {i} here" for i in range(6))
    times = tuple(4.0 * i for i in range(6))

    def view(index, position, synced=True):
        return lyrics.LyricsView(state="ready", lines=words, times=times, index=index, synced=synced,
                                 exact=True, position=position)

    rest = row_with(run(view(2, 9.0)), "line 2")
    state: dict = {}
    run(view(1, 7.0), 90, state)
    out = run(view(1, 7.8), 60, state)                       # line 1 is still the one being sung
    assert row_with(out, "line 2") == rest
    at = {row: out[1][row_with(out, row)][[x != SPACE for x in out[0][row_with(out, row)]]].max()
          for row in ("line 1", "line 2")}
    turn = run(view(2, 8.0), 1, state)
    row = row_with(turn, "line 2")
    assert at["line 2"] <= turn[1][row][turn[0][row] != SPACE].max(), "it dimmed as its turn came"
    assert at["line 1"] >= at["line 2"], "only the list moves early, not the light"
    held: dict = {}
    run(view(1, 7.0, False), 90, held)
    assert row_with(run(view(1, 7.8, False), 60, held), "line 2") != rest, "untimed words have no next time"


@pytest.mark.parametrize("title,artist,want", [
    ("Queen - Bohemian Rhapsody (Official Video)", "QueenVEVO", ("Bohemian Rhapsody", "Queen")),
    ("Arctic Monkeys - Do I Wanna Know? (Official Video)", "ArcticMonkeysVEVO", ("Do I Wanna Know?", "Arctic Monkeys")),
    ("Blinding Lights", "The Weeknd - Topic", ("Blinding Lights", "The Weeknd")),
    ("(3) Blinding Lights - YouTube — Mozilla Firefox", "", ("Blinding Lights", "")),
    ("(99+) Blinding Lights - YouTube - Brave", "", ("Blinding Lights", "")),
    ("Blinding Lights - YouTube Music - Google Chrome", "", ("Blinding Lights", "")),
    ("Cowboys and Angels | YouTube Music", "", ("Cowboys and Angels", "")),
    ("Cowboys and Angels | YouTube Music — Mozilla Firefox", "", ("Cowboys and Angels", "")),
    ("Sara Bareilles - Brave", "SaraBareillesVEVO", ("Brave", "Sara Bareilles")),
    ("Sara Bareilles - Brave - YouTube — Mozilla Firefox", "", ("Sara Bareilles - Brave", "")),
    ("Winter - Vivaldi", "HALIDONMUSIC", ("Winter - Vivaldi", "HALIDONMUSIC")),
    ("A Song | Part II", "An Artist", ("A Song | Part II", "An Artist")),
    ("(500) Days", "A Band", ("(500) Days", "A Band")),
    ("Queen - Bohemian Rhapsody (Lyrics)", "7clouds", ("Queen - Bohemian Rhapsody (Lyrics)", "7clouds")),
    ("残酷な天使のテーゼ - The Cruel Angel's Thesis", "高橋洋子", ("残酷な天使のテーゼ - The Cruel Angel's Thesis", "高橋洋子")),
    ("Bohemian Rhapsody - Remastered 2011", "Queen", ("Bohemian Rhapsody - Remastered 2011", "Queen")),
    ("Official", "Official", ("Official", "Official")),
])
def test_a_videos_name_and_channel_are_a_song_and_an_artist(title, artist, want):
    assert lyrics.from_video(title, artist) == want


def test_youtube_music_tab_title_finds_the_song_with_no_artist(route, _isolated_config_dir):
    calls = route([("api/search", [_rec("Cowboys And Angels", "George Michael", length=435.0,
                                      lines=("first line", "second line"))])])
    got = lyrics.fetch("Cowboys and Angels | YouTube Music", "", duration=435.0)
    assert got is not None and got.synced and got.duration == 435.0
    assert "track_name=Cowboys+and+Angels" in calls[0] and "YouTube" not in calls[0]
    assert "q=Cowboys+and+Angels" in calls[1] and "YouTube" not in calls[1]


def test_a_lyric_channels_upload_is_found_by_the_artist_in_its_title(route, _isolated_config_dir):
    route([("api/search", [_rec("Tere Vaaste", "Varun Jain", length=250.0)])])
    got = lyrics.fetch("Varun Jain - Tere Vaaste (Lyrics)", "SomeLyricChannel", duration=251.0)
    assert got is not None and got.synced


def test_a_film_round_the_song_gives_words_without_times(route, _isolated_config_dir):
    route([("api/search", [_rec("Tere Vaaste", "Varun Jain", length=190.0)])])
    got = lyrics.fetch("Varun Jain - Tere Vaaste (Official Video)", "VarunJainVEVO", duration=400.0)
    assert got is not None and not got.synced


def test_a_filters_page_is_not_an_answer_from_the_site(wire):
    """A login page or a filter answers 200 with HTML: every song would have had "no lyrics"."""
    started = lyrics.time.monotonic()
    wire(b"<!doctype html><title>Blocked</title>")
    assert lyrics.fetch("Song 2", "Blur") is None
    assert lyrics.unreachable(started).startswith("a web page came back")


@pytest.mark.parametrize("error,why", [
    (OSError("[Errno -3] Temporary failure in name resolution"), "the site's name was not found"),
    (OSError("[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed"), "the certificate check failed"),
    (TimeoutError("timed out"), "no answer in time"),
    (lyrics.HTTPError("https://lrclib.net", 503, "busy", {"Retry-After": "0"}, None), "it is too busy"),
    (lyrics.HTTPError("https://lrclib.net", 403, "Forbidden", {}, None), "it refuses to answer (error 403)"),
    (lyrics.HTTPError("https://lrclib.net", 500, "Server Error", {}, None), "it refuses to answer (error 500)"),
])
def test_no_answer_from_the_site_is_not_no_lyrics(app_for, monkeypatch, error, why):
    import asyncio

    def dead(*_a, **_k):
        raise error

    monkeypatch.setattr(lyrics, "urlopen", dead)
    lyrics._SESSION_CACHE.clear()
    app = app_for(lyrics_lookup=True)
    app._follow_song(_Song())
    started = lyrics.time.monotonic()
    asyncio.run(app._fetch_lyrics(_Song()))
    assert app.lyrics_view().state == "offline" and lyrics.unreachable(started) == why

    asked = []
    monkeypatch.setattr(app, "_look_up_lyrics", asked.append)
    app._follow_song(_Song())
    assert not asked, "not again at once"
    app._lyrics_again = 0.0
    app._follow_song(_Song())
    app._follow_song(_Song())
    assert len(asked) == 1, "again after a while, once"
    monkeypatch.setattr(lyrics, "fetch", lambda *a, **k: lyrics.Lyrics([(0.0, "one")], True))
    asyncio.run(app._fetch_lyrics(_Song()))
    assert app.lyrics_view().state == "ready"
