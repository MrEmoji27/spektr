"""What the Android app's lyrics page has, on the terminal: the sweep, the word pop, a chorus
lit brighter, the reading under a line, a saved timing offset, and a settings page of its own."""
from __future__ import annotations

import dataclasses
import sys
from pathlib import Path

import numpy as np
import pytest
from test_lyric_line import ctx_for, text_of
from test_lyrics import _ready, _Song, app_for  # noqa: F401  (app_for is a fixture)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from spektr_audio import config, lyrics  # noqa: E402
from spektr_audio.modes import lyrics as lyric_mode  # noqa: E402
from spektr_audio.ui import app as app_mod  # noqa: E402

SONG = ["hello there", "sing along now", "and again", "sing along now", "the end"]


def _view(progress=0.5, index=1, lines=SONG):
    times = tuple(float(i * 4) for i in range(len(lines)))
    return lyrics.LyricsView("ready", "Blur - Song 2", "", lines[index], "", progress, True,
                             tuple(lines), index * 4.0 + progress * 4.0, index, times, 220.0, True, True)


def _draw(view, state, t=1.0, **kw):
    ctx = dataclasses.replace(ctx_for(view, w=100, h=30, state=state, level=0.0, **kw), t=t, energy=0.0)
    return lyric_mode.lyrics(ctx)


def _row(out, words, nth=0):
    grid = text_of(out).split("\n")
    r, c = [(r, line.index(words)) for r, line in enumerate(grid) if words in line][nth]
    return np.asarray(out[1])[r, c:c + len(words)]


# ── the sweep ─────────────────────────────────────────────────────────────────

def test_the_view_lights_by_the_sweep_the_setting_names(app_for):  # noqa: F811
    seen = {}
    for sweep in config.LYRIC_SWEEPS:
        app = app_for(lyrics_lookup=True, lyric_sweep=sweep)
        _ready(app, [(0.0, "one two three four"), (8.0, "next")])
        app._follow_song(_Song(position=3.0, duration=200.0, playing=True))
        seen[sweep] = app.lyrics_view().progress
    assert 0.0 < seen["smooth"] < 1.0
    assert seen["line"] == 1.0
    ends = [len("one") / 18, len("one two") / 18, len("one two three") / 18, 1.0]
    assert any(abs(seen["word"] - e) < 1e-6 for e in ends), "word: stopped at the end of a word"
    assert seen["word"] >= seen["smooth"]


# ── the timing ────────────────────────────────────────────────────────────────

def test_the_saved_offset_holds_the_words_back_and_is_kept(app_for, tmp_path):  # noqa: F811
    app = app_for(lyrics_lookup=True)
    app._config_dir = tmp_path
    _ready(app, [(0.0, "one"), (4.0, "two"), (8.0, "three")])
    app._follow_song(_Song(position=4.2, duration=200.0, playing=True))
    assert app.lyrics_view().index == 1
    for _ in range(6):
        app._step_lyrics_delay(1)                # later, 300 ms
    assert app.settings.lyrics_delay_ms == 300
    assert app.lyrics_view().index == 0, "4.2 s less 0.3 s is still the first line"
    assert config.load(tmp_path).lyrics_delay_ms == 300
    for _ in range(200):
        app._step_lyrics_delay(-1)
    assert app.settings.lyrics_delay_ms == -config.LYRICS_DELAY_MAX_MS


def test_junk_in_the_file_goes_back_to_the_defaults():
    s = config.Settings(lyric_sweep="sideways", word_pop="bounce", lyric_reading="yes", lyrics_delay_ms=123456).clamp()
    assert (s.lyric_sweep, s.word_pop, s.lyric_reading) == ("smooth", "glow", False)
    assert s.lyrics_delay_ms == config.LYRICS_DELAY_MAX_MS
    assert config.Settings(lyrics_delay_ms=130).clamp().lyrics_delay_ms == 150, "kept on the 50 ms step"


# ── the word pop and the chorus ───────────────────────────────────────────────

def test_the_word_under_the_sweep_burns_brighter_than_the_words_sung_before_it():
    out = _draw(_view(progress=9.5 / 14), {}, lyric_pop="glow")      # the head is inside "along"
    row = _row(out, "sing along now")
    sing, along, now = row[0:4], row[5:10], row[11:14]
    assert along[:4].min() > sing.max(), "the popped word is above the sung level"
    assert along[4] > now.max(), "and lit a little ahead of the sweep"
    plain = _row(_draw(_view(progress=9.5 / 14), {}, lyric_pop="off"), "sing along now")
    assert plain[5:9].max() == plain[0:4].max(), "off: the sweep alone"


def test_a_popped_word_cools_to_the_rest_once_the_sweep_has_left_it():
    st: dict = {}
    _draw(_view(progress=9.5 / 14), st, t=1.0, lyric_pop="glow")
    hot = _row(_draw(_view(progress=11.5 / 14), st, t=1.05, lyric_pop="glow"), "sing along now")
    cold = _row(_draw(_view(progress=11.5 / 14), st, t=1.05 + 2 * lyric_mode._POP_S, lyric_pop="glow"), "sing along now")
    assert hot[5:10].min() > cold[5:10].max()
    assert cold[5:10].max() == cold[0:4].max()


def test_the_line_sweep_pops_the_whole_line_once():
    st: dict = {}
    first = _row(_draw(_view(progress=1.0), st, t=1.0, lyric_pop="glow"), "sing along now")
    later = _row(_draw(_view(progress=1.0), st, t=3.0, lyric_pop="glow"), "sing along now")
    assert first[[0, 5, 11]].min() > later[[0, 5, 11]].max()


def test_a_chorus_come_back_is_lit_brighter_than_the_first_time():
    assert lyric_mode._repeats(SONG) == (0, 0, 0, 1, 0)
    once = _row(_draw(_view(progress=1.0, index=1), {}), "sing along now", 0)
    again = _row(_draw(_view(progress=1.0, index=3), {}), "sing along now", 1)
    assert again.min() > once.max()


# ── the second line ───────────────────────────────────────────────────────────

def test_a_line_in_another_script_gets_its_reading_under_it_and_a_latin_line_does_not():
    words = ["привет мир", "hello world", "спасибо"]
    off = text_of(_draw(_view(index=0, lines=words), {})).split("\n")
    on = text_of(_draw(_view(index=0, lines=words), {}, lyric_reading=True)).split("\n")
    assert not any("privet" in row for row in off)
    r = next(i for i, row in enumerate(on) if "привет мир" in row)
    assert "privet mir" in on[r + 1], "the reading is the next row down"
    h = next(i for i, row in enumerate(on) if "hello world" in row)
    assert not on[h + 1].strip(), "a Latin line has nothing to read"
    assert h == r + 3, "line, reading, one blank row, next line"
    assert sum("hello world" in row for row in on) == 1


def test_the_reading_is_dimmer_than_its_line_and_never_swept():
    words = ["привет мир", "hello world"]
    out = _draw(_view(progress=0.5, index=0, lines=words), {}, lyric_reading=True)
    line, said = _row(out, "привет мир"), _row(out, "privet mir")
    assert len(set(said.tolist())) == 1 and said[0] < line.max()


# ── the page ──────────────────────────────────────────────────────────────────

def test_every_lyric_row_is_on_the_lyrics_page_and_none_is_left_on_the_main_one(app_for):  # noqa: F811
    from spektr_audio.ui.widget import AudioVisualizer

    app = app_for(lyrics_lookup=True)
    rows, values = app._settings_rows(AudioVisualizer(settings=app.settings), app.settings)
    keys = [r.key for r in rows]
    assert set(app_mod.LYRIC_ROWS) <= set(keys)
    assert [k for k in keys if "lyric" in k and k not in app_mod.LYRIC_ROWS] == []
    for key in ("lyric_sweep", "word_pop", "lyric_reading"):
        row = next(r for r in rows if r.key == key)
        assert key in values and row.about()
    timing = next(r for r in rows if r.key == "lyrics_delay")
    assert timing.live() == "0 ms" and "Bluetooth" in timing.about()


def test_the_door_opens_the_page_and_esc_comes_back_to_the_door(tmp_path):
    import asyncio

    from spektr_audio.app import Spektr
    from spektr_audio.ui.settings import SettingsPanel

    async def run() -> None:
        app = Spektr(settings=config.Settings(), config_dir=tmp_path)
        app.action_show_status = lambda: None
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause(0.3)
            await pilot.press("c")
            await pilot.pause(0.2)
            panel = app.query_one(SettingsPanel)
            keys = [s.key for s in panel._settings]
            assert "lyrics" in keys and not set(app_mod.LYRIC_ROWS) & set(keys)
            door = keys.index("lyrics")
            while panel._on != door:
                await pilot.press("down")
            await pilot.press("right")
            await pilot.pause(0.2)
            page = app.query_one(SettingsPanel)
            assert [s.key for s in page._settings] == list(app_mod.LYRIC_ROWS)
            sweep = [s.key for s in page._settings].index("lyric_sweep")
            while page._on != sweep:
                await pilot.press("down")
            await pilot.press("right")
            assert app.settings.lyric_sweep == "word"
            await pilot.press("escape")
            await pilot.pause(0.2)
            back = app.query_one(SettingsPanel)
            assert back._settings[back._on].key == "lyrics", "back on the row it left from"
            await pilot.press("escape")
            await pilot.pause(0.1)
            assert not app.query(SettingsPanel)
        assert config.load(tmp_path).lyric_sweep == "word"

    asyncio.run(run())


# ── the pop and the reading, in the other lyric modes ─────────────────────────

OTHERS = ("Lyric Line", "Bootleg", "TTY", "Lyric Gonio", "Lyric Gonio Hollow", "Lyric Rain")


def _mode_frames(name, view, frames=6, **kw):
    from spektr_audio import modes as M

    st: dict = {}
    out = None
    for i in range(frames):
        ctx = dataclasses.replace(ctx_for(view, w=120, h=36, state=st, bare=True, **kw), t=1.0 + i / 60, frame=i)
        out = M.get(name).fn(ctx)
    return out


def test_pop_sweep_rests_sung_letters_lower_and_lifts_the_word_the_sweep_is_on():
    chars = "sing along now"
    sung = np.clip(7.5 - np.arange(len(chars)), 0.0, 1.0)             # the head is inside "along"
    off = lyric_mode.pop_sweep(ctx_for(_view(), state={}), 0, chars, sung)
    assert off is sung, "off: untouched"
    lit = lyric_mode.pop_sweep(ctx_for(_view(), state={}, lyric_pop="glow"), 0, chars, sung)
    assert np.allclose(lit[0:4], lyric_mode._SUNG_SHARE), "sung letters rest under full"
    assert lit[5:8].min() == 1.0, "the word under the sweep is at full"
    assert 0.0 < lit[8] < lit[5] and lit[11:].max() == 0.0, "lit a little ahead, and no further"
    assert lyric_mode.pop_sweep(ctx_for(_view(), state={}, lyric_pop="glow"), 0, chars, sung, synced=False) is sung


def test_pop_sweep_cools_and_a_word_pops_only_once():
    st: dict = {}
    chars = "sing along now"
    sung = np.clip(7.5 - np.arange(len(chars)), 0.0, 1.0)

    def at(t):
        return lyric_mode.pop_sweep(dataclasses.replace(ctx_for(_view(), state=st, lyric_pop="glow"), t=t), 0, chars, sung)

    assert at(1.0)[5] == 1.0
    assert lyric_mode._SUNG_SHARE < at(1.0 + lyric_mode._POP_S / 2)[5] < 1.0
    assert np.isclose(at(2.0)[5], lyric_mode._SUNG_SHARE), "cooled, and not popped again while the sweep sits there"


def test_a_row_with_no_spaces_pops_a_letter_at_a_time():
    chars = "東京の夜"
    sung = np.clip(1.5 - np.arange(4), 0.0, 1.0)
    lit = lyric_mode.pop_sweep(ctx_for(_view(), state={}, lyric_pop="glow"), 0, chars, sung)
    assert lit[1] == 1.0 and np.isclose(lit[0], lyric_mode._SUNG_SHARE) and lit[2] == 0.0


def test_every_other_lyric_mode_draws_the_same_with_the_pop_off_and_differently_with_it_on():
    view = _view(progress=7.5 / 14)
    for name in OTHERS:
        off = _mode_frames(name, view)
        again = _mode_frames(name, view, lyric_pop="off")
        on = _mode_frames(name, view, lyric_pop="glow")
        assert (np.asarray(off[1]) == np.asarray(again[1])).all(), name
        changed = (np.asarray(off[1]) != np.asarray(on[1])) | (off[0] != on[0])
        assert changed.any(), f"{name}: the pop shows"


def test_every_other_lyric_mode_puts_the_reading_under_a_line_in_another_script():
    words = ["привет мир", "hello world", "спасибо"]
    for name in ("Lyric Line", "Bootleg", "TTY", "Lyric Gonio", "Lyric Rain"):
        off = text_of(_mode_frames(name, _view(index=0, lines=words)))
        on = text_of(_mode_frames(name, _view(index=0, lines=words), lyric_reading=True))
        assert "privet mir" not in off, name
        assert "privet mir" in on, f"{name}: the reading is on screen"
        latin = text_of(_mode_frames(name, _view(index=1, lines=words), lyric_reading=True))
        assert "privet" not in latin, f"{name}: a Latin line has nothing to read"


def test_no_reading_when_the_words_are_written_in_latin_letters_anyway():
    words = ["привет мир", "hello world"]
    with_it = _mode_frames("Lyric Line", _view(index=0, lines=words), lyric_reading=True, lyric_script="english")
    without = _mode_frames("Lyric Line", _view(index=0, lines=words), lyric_script="english")
    assert (with_it[0] == without[0]).all(), "the line is its own reading; no second copy under it"


def test_in_tty_the_cursor_stays_on_the_line_being_typed_not_on_its_reading():
    words = ["привет мир", "hello world"]
    grid = text_of(_mode_frames("TTY", _view(progress=0.5, index=0, lines=words), lyric_reading=True)).split("\n")
    said = next(i for i, row in enumerate(grid) if "privet mir" in row)
    assert "█" not in grid[said]
    assert any("█" in row for row in grid[:said]), "the cursor is above, with the words"


def _dot_colours(name, beat, state, index, h=24):
    """The colours of a break's three dots (index 1) or the intro's (-1), at a place in the beat."""
    from types import SimpleNamespace as NS

    import numpy as np

    from spektr_audio.modes import Ctx
    from spektr_audio.modes import get as get_mode
    from spektr_audio.palette import BUILTIN, Palette

    b = np.full(16, 0.4)
    view = NS(state="ready", track="a", lines=("one two", "", "three four"), times=(4.0, 6.0, 14.0), index=index,
              progress=0.3, synced=True, exact=True, playing=True, position=1.0 if index < 0 else 8.4, duration=60.0,
              word_times=())
    c = Ctx(w=100, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)), frame=1,
            t=1.0, dt=0.0, energy=0.4, silent=False, palette=Palette(BUILTIN["gruvbox"]), state=state, lyric=view,
            tempo_bpm=120.0, beat_phase=beat)
    out = get_mode(name).fn(c)
    return [int(x) for x in np.asarray(out[1])[np.asarray(out[0]) == ord("\u25cf")]]


@pytest.mark.parametrize("index", [1, -1])
@pytest.mark.parametrize("name", ["Lyrics", "Lyric Line"])
def test_the_breaks_dots_do_not_blink_with_the_beat(name, index):
    state = {}
    _dot_colours(name, 0.5, state, index)
    seen = {tuple(_dot_colours(name, beat, state, index)) for beat in (0.0, 0.1, 0.5, 0.99)}
    assert len(seen) == 1 and len(next(iter(seen))) == 3, seen
    lit, *waiting = next(iter(seen))
    assert waiting[0] == waiting[1] < lit


def test_every_painter_holds_a_waiting_dot_at_the_same_light():
    from spektr_audio.modes import lyrics as M
    from spektr_audio.render import stage

    root = Path(__file__).resolve().parent.parent
    kt = (root / "android/app/src/main/kotlin/dev/spektr/LyricStage.kt").read_text(encoding="utf-8")
    assert stage.DOT_WAIT == M.DOT_WAIT and f"DOT_WAIT = {M.DOT_WAIT}f" in kt
    dots = kt[kt.index("private fun drawDots("):]
    assert "gain" not in dots[:dots.index("\n    }\n")]
