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


def test_blank_and_untimed_lines_are_dropped():
    assert lyrics.parse_lrc("[00:01.00]\n\njust words\n[00:02.00]singing\n") == [
        (2.0, "singing")
    ]


def test_nothing_at_all_parses_to_nothing():
    assert lyrics.parse_lrc("") == []
    assert lyrics.parse_lrc(None) == []
    assert lyrics.parse_lrc("<html>503</html>") == []


# ── fetch, with the network closed ──────────────────────────────────────────

class _Response:
    def __init__(self, body: bytes):
        self._body = body

    def read(self) -> bytes:
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


@pytest.fixture
def wire(monkeypatch):
    """A urlopen that answers from a queue and counts the calls."""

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


def test_a_song_with_no_lyrics_is_remembered_for_a_week(wire, _isolated_config_dir):
    calls = wire(HTTPError("https://lrclib.net", 404, "Not Found", None, None))
    assert lyrics.fetch("Nothing", "Nobody") is None
    assert len(calls) == 1
    again = wire(SYNCED)
    assert lyrics.fetch("Nothing", "Nobody") is None
    assert again == [], "a cached miss must not be asked about again"

    stored = list((_isolated_config_dir / "lyrics-cache").glob("*.json"))
    assert len(stored) == 1
    payload = json.loads(stored[0].read_text(encoding="utf-8"))
    assert payload["lyrics"] is None and payload["t"] > 0

    payload["t"] -= lyrics.MISS_TTL_S + 60
    stored[0].write_text(json.dumps(payload), encoding="utf-8")
    third = wire(SYNCED)
    assert lyrics.fetch("Nothing", "Nobody") is not None
    assert len(third) == 1, "an expired miss is asked about again"


def test_a_network_failure_is_not_remembered_as_a_miss(wire, _isolated_config_dir):
    wire(TimeoutError("timed out"))
    assert lyrics.fetch("Song 2", "Blur") is None
    assert not (_isolated_config_dir / "lyrics-cache").exists()
    calls = wire(SYNCED)
    assert lyrics.fetch("Song 2", "Blur") is not None
    assert len(calls) == 1


def test_an_unreadable_cache_is_not_fatal(_isolated_config_dir):
    folder = _isolated_config_dir / "lyrics-cache"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "x.json").write_text("{not json", encoding="utf-8")
    assert lyrics._read_cache(folder / "x.json") == (False, None)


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


def test_the_three_lines_are_above_and_below():
    view = lyrics.LyricsView(state="ready", prev="before", current="now",
                             next="after", progress=0.0, synced=True)
    rows = drawn(ctx_for(view=view)).splitlines()
    at = [i for i, row in enumerate(rows) if "now" in row][0]
    assert "before" in rows[at - 2]
    assert "after" in rows[at + 2]


def test_the_sweep_moves_with_the_progress():
    early = lyrics_mode.lyrics(ctx_for(view=lyrics.LyricsView(
        state="ready", current="sung words here", progress=0.0, synced=True)))
    late = lyrics_mode.lyrics(ctx_for(view=lyrics.LyricsView(
        state="ready", current="sung words here", progress=0.95, synced=True)))
    assert lit_cells(late) > lit_cells(early)
    assert not np.array_equal(early[1], late[1])


def test_the_current_line_answers_the_music():
    view = lyrics.LyricsView(state="ready", current="sung words here", synced=True)
    quiet = lyrics_mode.lyrics(ctx_for(view=view, energy=0.02))
    loud = lyrics_mode.lyrics(ctx_for(view=view, energy=0.95))
    assert not np.array_equal(quiet[1], loud[1])
    beat = lyrics_mode.lyrics(ctx_for(view=view, tempo_bpm=120.0, beat_phase=0.05))
    off_beat = lyrics_mode.lyrics(ctx_for(view=view, tempo_bpm=120.0, beat_phase=0.9))
    assert beat[1].max() > off_beat[1].max()


def test_a_long_line_wraps_and_never_runs_off_the_screen():
    view = lyrics.LyricsView(state="ready", current=" ".join(["word"] * 40), synced=True)
    out = lyrics_mode.lyrics(ctx_for(view=view))
    rows = [row for row in out[0] if (row != SPACE).any()]
    assert 1 < len(rows) <= 3
    assert out[0].shape == (24, 80)
    for row in rows:
        text = "".join(chr(int(x)) for x in row if x != SPACE)
        assert len(text) <= 80


def test_wide_characters_become_question_marks():
    assert lyrics_mode.safe_text("晴れ") == "??"
    assert lyrics_mode.safe_text("plain words") == "plain words"
    assert lyrics_mode.safe_text("a\nb\tc") == "a b c"
    view = lyrics.LyricsView(state="ready", current="晴れ の 日", synced=True)
    out = lyrics_mode.lyrics(ctx_for(view=view))
    assert "?" in drawn(ctx_for(view=view))
    assert out[0].shape == (24, 80)


def test_unsynced_words_step_one_line_at_a_time():
    lines = ("one", "two", "three", "four")
    seen = []
    for at in (0.0, 4.0, 8.0):
        view = lyrics.LyricsView(state="ready", synced=False, lines=lines, position=at)
        text = drawn(ctx_for(view=view))
        rows = text.splitlines()
        _above, top, _below = lyrics_mode._place(24, 1, True)
        seen.append(rows[top].strip())
        assert "unsynced" in text
    assert seen == ["one", "two", "three"]


def test_unsynced_words_step_a_bar_at_a_time_when_there_is_a_tempo():
    lines = ("one", "two", "three", "four")

    def current_at(position: float, bpm: float) -> str:
        view = lyrics.LyricsView(state="ready", synced=False, lines=lines,
                                 position=position)
        rows = drawn(ctx_for(view=view, tempo_bpm=bpm)).splitlines()
        _above, top, _below = lyrics_mode._place(24, 1, True)
        return rows[top].strip()

    assert current_at(2.0, 120.0) == "two"     # a two second bar at 120 bpm
    assert current_at(2.0, 60.0) == "one"      # four seconds at 60 bpm
    assert current_at(0.0, 0.0) == "one"       # and four with no tempo at all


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


def test_the_config_folder_is_where_the_answers_live():
    folder = lyrics._cache_path("Blur", "Song 2")
    assert folder.parent.name == "lyrics-cache"
    assert folder.parent.parent == config.config_dir()


# ── what the app hands the mode ─────────────────────────────────────────────

class _Song:
    def __init__(self, title="Song 2", artist="Blur"):
        self.title = title
        self.artist = artist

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
    assert view.synced is True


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
                                     "the words", "after", 0.4, True)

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
