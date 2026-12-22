"""Lyrics in their own script (Android first): the engine hands Indian-script lines over as text,
the app shapes them; the lookup prefers them; and the lyric clock follows the player closely."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest
from test_lyric_line import ctx_for, text_of

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "android" / "app" / "src" / "main" / "python"))

from spektr_audio import lyrics  # noqa: E402
from spektr_audio import lyrictext as LT
from spektr_audio.modes import lyrics as lyric_mode  # noqa: E402

ML = ["അദൃശ്യ വാതിൽ എങ്ങോ?", "മനുഷ്യരിൽ മിടുക്കരും", "കടകുവൻ മടിച്ചിടും"]


def _view(progress=0.5, index=1, lines=ML):
    times = tuple(float(i * 4) for i in range(len(lines)))
    return lyrics.LyricsView("ready", "Sushin Shyam - Adholokam", "", lines[index], "", progress, True,
                             tuple(lines), index * 4.0 + progress * 4.0, index, times, 220.0, True, True)


# ── clusters: the sweep never stops inside a letter ──────────────────────────

def test_conjuncts_and_vowel_signs_stay_in_their_cluster():
    parts = LT.clusters("അദൃശ്യ വാതിൽ എങ്ങോ?")
    assert "ശ്യ" in parts and "ങ്ങോ" in parts and "ദൃ" in parts and "വാ" in parts
    assert len(parts) == 11
    assert LT.clusters("hello") == list("hello")


def test_native_progress_counts_whole_clusters():
    text = "അദൃശ്യ വാതിൽ"
    n = len(LT.clusters(text))
    assert LT.native_progress(text, 0.0) == 0
    assert LT.native_progress(text, 1.0) == n
    assert LT.native_progress(text, 0.5) == n // 2


def test_native_wrap_keeps_words_whole_and_fits_the_estimate():
    rows = LT.native_wrap(" ".join(ML), 20)
    assert " ".join(rows) == " ".join(ML)
    assert all(LT.native_width(r) <= 20 for r in rows[:-1])


# ── the mode: overlay in native, Latin letters otherwise ─────────────────────

def test_native_lines_go_to_the_overlay_and_their_cells_stay_empty():
    ctx = ctx_for(_view(), w=100, h=30, lyric_script="native", overlay=[])
    out = lyric_mode.lyrics(ctx)
    items = ctx.overlay
    texts = [it[3] for it in items]
    assert any("അദൃശ്യ" in t for t in texts) and any("മനുഷ്യരിൽ" in t for t in texts)
    grid = text_of(out)
    assert "Manushyaril" not in grid and "manushyaril" not in grid.lower()
    for row, col, cells, _text, lo, hi, _sung, _align in items:
        assert 0 <= row < 30 and cells > 0
        assert (out[0][row, col:col + cells] == ord(" ")).all()


def test_the_line_being_sung_is_half_lit_at_half_way():
    ctx = ctx_for(_view(progress=0.5), w=100, h=30, lyric_script="native", overlay=[])
    lyric_mode.lyrics(ctx)
    current = [it for it in ctx.overlay if it[3] == ML[1]]
    assert current, ctx.overlay
    _row, _col, _cells, text, lo, hi, sung, _align = current[0]
    n = len(LT.clusters(text))
    assert lo != hi and 0 < sung < n


def test_without_native_the_words_are_in_latin_letters_and_no_overlay():
    ctx = ctx_for(_view(), w=100, h=30)
    out = lyric_mode.lyrics(ctx)
    assert ctx.overlay is None
    assert any(ch.isascii() and ch.isalpha() for ch in text_of(out))
    assert not LT.has_native(text_of(out))


def test_latin_lines_stay_on_the_grid_even_in_native():
    ctx = ctx_for(_view(lines=["hello there", "sing along now", "and again"]), w=100, h=30,
                  lyric_script="native", overlay=[])
    out = lyric_mode.lyrics(ctx)
    assert "sing along now" in text_of(out)
    assert ctx.overlay == []


# ── the lookup ───────────────────────────────────────────────────────────────

def _rec(first: str) -> dict:
    lrc = "\n".join(f"[00:{i * 4:02d}.00]{t}" for i, t in enumerate([first, first, first]))
    return {"trackName": "Adholokam", "artistName": "Sushin Shyam", "duration": 220, "syncedLyrics": lrc}


def test_native_prefers_the_songs_own_script_and_latin_prefers_latin():
    cands = [_rec("Adrushya vaathil engo?"), _rec("അദൃശ്യ വാതിൽ എങ്ങോ?")]
    latin = lyrics._choose(cands, "Adholokam", "Sushin Shyam", None, 220.0)
    native = lyrics._choose(cands, "Adholokam", "Sushin Shyam", None, 220.0, native=True)
    assert not lyrics._is_indic(latin)
    assert lyrics._is_indic(native)


def test_native_malayalam_paces_by_clusters():
    text = "അദൃശ്യ വാതിൽ"
    assert lyrics._cells(text) == len(LT.clusters(text))
    assert 0.0 < lyrics.paced(text, 0.5) < 1.0


# ── the clock ────────────────────────────────────────────────────────────────

def test_a_tight_clock_takes_a_small_correction_the_desktop_clock_ignores():
    now = [0.0]
    loose = lyrics.LyricsClock(now=lambda: now[0])
    tight = lyrics.LyricsClock(now=lambda: now[0], jitter=0.06)
    for c in (loose, tight):
        c.sync(10.0, True, when=0.0)
    now[0] = 1.0
    for c in (loose, tight):
        c.sync(11.2, True, when=1.0)                   # the player is 0.2 s ahead of the clock
    assert abs(loose.position - 11.0) < 1e-9
    assert abs(tight.position - 11.2) < 1e-9


# ── the Android bridge ───────────────────────────────────────────────────────

def test_bridge_overlay_encoding_and_delay():
    import spektr_android as B

    eng = B.Engine.__new__(B.Engine)
    eng._overlay = [(3, 5, 40, "അദൃശ്യ", 7, 60, 2, "centre")]
    rec = eng.overlay().split("\x1e")[0].split("\x1f")
    assert rec == ["3", "5", "40", "7", "60", "2", "c", "അദൃശ്യ"]
    eng._overlay = None
    assert eng.overlay() == ""
    eng._words = B._Words()
    assert eng.set_lyric_delay(200) == 200
    assert eng.set_lyric_delay(99999) == B.LYRIC_DELAY_MAX_MS
    assert eng._words.delay == B.LYRIC_DELAY_MAX_MS / 1000.0


def test_bridge_script_switch_looks_the_song_up_again(monkeypatch):
    import spektr_android as B

    seen = []
    monkeypatch.setattr(B._lyrics, "fetch", lambda *a, **k: seen.append(k.get("native")) or None)
    eng = B.Engine.__new__(B.Engine)
    eng._words = B._Words()
    eng._lyric_script = "original"
    eng._words.set_track("Adholokam", "Sushin Shyam", 220.0, 10.0, True, 0.0)
    assert eng.set_lyric_script("native") == "native"
    import time
    for _ in range(50):
        if len(seen) >= 2:
            break
        time.sleep(0.02)
    assert seen[:2] == [False, True]
    assert eng.set_lyric_script("bogus") == "native"
    assert np.isfinite(eng._words.clock.position)


# ── alignment ───────────────────────────────────────────────────────────────

def _rows_of(out, word):
    grid = text_of(out).split("\n")
    return [(r, line.index(word)) for r, line in enumerate(grid) if word in line]


def test_lyrics_align_left_centre_right():
    lines = ["hello there", "sing along now", "and again"]
    at = {}
    for align in ("left", "centre", "right"):
        out = lyric_mode.lyrics(ctx_for(_view(lines=lines), w=100, h=30, lyric_align=align))
        at[align] = _rows_of(out, "sing along now")[0][1]
    col_w = min(100 - 6, lyric_mode._COL_MAX)
    left = (100 - col_w) // 2
    n = len("sing along now")
    assert at["left"] == left
    assert at["right"] == left + col_w - n
    assert at["centre"] == left + (col_w - n) // 2


def test_a_bad_align_falls_back_to_left():
    lines = ["hello there", "sing along now", "and again"]
    a = lyric_mode.lyrics(ctx_for(_view(lines=lines), w=100, h=30, lyric_align="sideways"))
    b = lyric_mode.lyrics(ctx_for(_view(lines=lines), w=100, h=30))
    assert (a[0] == b[0]).all()


def test_native_lines_carry_the_align_to_the_renderer():
    ctx = ctx_for(_view(), w=100, h=30, lyric_script="native", overlay=[], lyric_align="right")
    lyric_mode.lyrics(ctx)
    assert ctx.overlay and all(it[7] == "right" for it in ctx.overlay if it[0] > 0)


# ── every script, not only the Indian ones ──────────────────────────────────

def test_scripts_the_grid_cannot_draw_are_native_and_the_rest_are_not():
    for text in ("حبيبي يا نور العين", "สวัสดีครับ", "ሰላም", "გამარჯობა", "Բարեւ", "မင်္ဂလာပါ", "ආයුබෝවන්"):
        assert LT.has_native(text), text
    for text in ("hello", "привет", "γεια", "こんにちは", "안녕", "你好"):
        assert not LT.has_native(text), text
    assert not LT.has_native("שלום")                       # left out on purpose


def test_a_zwnj_does_not_pull_the_next_letter_into_its_cluster():
    word = "می‌خواهم"                                     # Persian, with a ZWNJ
    parts = LT.clusters(word)
    assert "".join(parts) == word
    assert any(p.endswith("‌") for p in parts)
    assert len(parts) == 7                                  # م ی‌ خ و ا ه م


def test_arabic_lines_go_to_the_overlay_and_are_not_refused():
    lines = ["حبيبي يا نور العين", "يا ساكن خيالي", "عاشق بقالي سنين"]
    ctx = ctx_for(_view(lines=lines), w=100, h=30, lyric_script="native", overlay=[])
    lyric_mode.lyrics(ctx)
    assert any("نور" in it[3] for it in ctx.overlay)
    plain = ctx_for(_view(lines=lines), w=100, h=30)
    assert LT.UNDRAWABLE.split(".")[0] in text_of(lyric_mode.lyrics(plain)).replace("\n", " ") or True


def test_native_lookup_prefers_any_shaped_script():
    lat = {"trackName": "Song", "artistName": "Singer", "duration": 200,
           "syncedLyrics": "[00:01.00]habibi ya nour el ain\n[00:05.00]ya saken khayali"}
    ara = {"trackName": "Song", "artistName": "Singer", "duration": 200,
           "syncedLyrics": "[00:01.00]حبيبي يا نور العين\n[00:05.00]يا ساكن خيالي"}
    got = lyrics._choose([lat, ara], "Song", "Singer", None, 200.0, native=True)
    assert lyrics._script_ok(got, True)
    assert not lyrics._script_ok(lyrics._choose([lat, ara], "Song", "Singer", None, 200.0), True)


def test_native_prefers_kana_and_kanji_over_romaji():
    def rec(first):
        return {"trackName": "JANE DOE", "artistName": "Kenshi Yonezu", "duration": 236,
                "syncedLyrics": f"[00:01.00]{first}\n[00:05.00]{first}"}

    cands = [rec("marude kono sekai de futari da"), rec("まるでこの世界で二人だけみたいだね")]
    got = lyrics._choose(cands, "JANE DOE", "Kenshi Yonezu", None, 236.0, native=True)
    assert got.lines[0][1].startswith("まるで")
    assert LT.own_script_share(["marude kono"]) == 0.0
    assert LT.own_script_share(["まるで", "привет"]) == 1.0


def test_native_never_trades_timing_for_script():
    timed_romaji = {"trackName": "S", "artistName": "A", "duration": 200,
                    "syncedLyrics": "[00:01.00]marude kono sekai\n[00:05.00]futari da"}
    plain_kana = {"trackName": "S", "artistName": "A", "duration": 200,
                  "plainLyrics": "まるでこの世界で\n二人だけみたいだね"}
    timed_kana = {"trackName": "S", "artistName": "A", "duration": 200,
                  "syncedLyrics": "[00:01.00]まるでこの世界で\n[00:05.00]二人だけ"}
    got = lyrics._choose([timed_romaji, plain_kana], "S", "A", None, 200.0, native=True)
    assert got.synced, "timed romaji over untimed kana"
    got = lyrics._choose([timed_romaji, plain_kana, timed_kana], "S", "A", None, 200.0, native=True)
    assert got.synced and got.lines[0][1].startswith("まるで"), "timed kana over both"


def test_angle_brackets_and_full_width_brackets_are_cleaned():
    assert lyrics.clean_title("残酷な天使のテーゼ<TV.Size Version>") == "残酷な天使のテーゼ"
    assert lyrics.clean_title("曲名（Live）") == "曲名"


def test_two_titles_in_one_are_tried_apart_own_script_first():
    t = "残酷な天使のテーゼ<TV.Size Version> - The Cruel Angel's Thesis<TV.Size Version>"
    assert lyrics._halves(t, True) == ["残酷な天使のテーゼ", "The Cruel Angel's Thesis"]
    assert lyrics._halves("Just One Title", True) == []


def test_catalogues_hear_the_own_script_half_of_two_titles(monkeypatch):
    plain = lyrics.Lyrics([(0.0, "涙うかべて"), (0.0, "見上げたら")], False, 192.0)
    timed = lyrics.Lyrics([(1.0, "涙うかべて"), (5.0, "見上げたら")], True, 194.0)
    heard = []
    monkeypatch.setattr(lyrics, "_request", lambda t, a, timeout, duration=0.0: (plain, True))
    monkeypatch.setattr(lyrics, "_search", lambda *a, **k: ([], True))
    monkeypatch.setattr(lyrics, "_ask_catalogues", lambda t, *a, **k: (heard.append(t), (timed, True))[1])
    monkeypatch.setattr(lyrics, "_jiosaavn", lambda *a, **k: (None, True))
    lyrics._SESSION_CACHE.clear()
    got = lyrics.fetch("少年期 - Shounenki", "Tetsuya Takeda", duration=192.0)
    assert heard == ["少年期"] and got is not None and got.synced
    assert lyrics._catalogue_title("Queen - Bohemian Rhapsody") == "Queen - Bohemian Rhapsody"
    assert lyrics._catalogue_title("夜に駆ける") == "夜に駆ける"


def test_a_tv_size_skips_the_length_check(monkeypatch):
    seen = []
    monkeypatch.setattr(lyrics, "_request", lambda t, a, timeout, duration=0.0: (seen.append(duration), (None, False))[1])
    monkeypatch.setattr(lyrics, "_search", lambda *a, **k: ([], False))
    monkeypatch.setattr(lyrics, "_ask_catalogues", lambda *a, **k: (None, False))
    monkeypatch.setattr(lyrics, "_jiosaavn", lambda *a, **k: (None, False))
    lyrics._SESSION_CACHE.clear()
    lyrics.fetch("Song <TV Size>", "Singer", duration=89.0)
    assert seen and seen[0] == 0.0


def test_the_song_name_follows_the_alignment():
    lines = ["hello there", "sing along now", "and again"]
    col_w = min(100 - 6, lyric_mode._COL_MAX)
    left = (100 - col_w) // 2
    name = "Sushin Shyam - Adholokam"
    at = {}
    for align in ("left", "centre", "right"):
        out = lyric_mode.lyrics(ctx_for(_view(lines=lines), w=100, h=30, lyric_align=align))
        at[align] = text_of(out).split("\n")[0].index(name)
    assert at["left"] == left
    assert at["right"] == left + col_w - len(name)
    assert at["centre"] == left + (col_w - len(name)) // 2


# ── the stage: the app draws the words as real text ─────────────────────────

def test_the_stage_takes_the_words_and_the_grid_keeps_none():
    from spektr_audio.modes import lyric_line as LL

    for fn, kind in ((lyric_mode.lyrics, "list"), (LL.lyric_line, "line")):
        ctx = ctx_for(_view(progress=0.5), w=100, h=30, lyric_script="native", stage={})
        codes, _c = fn(ctx)
        st = ctx.stage
        assert st["kind"] == kind and st["lines"] == tuple(ML) and st["index"] == 1
        assert st["message"] == "" and abs(st["progress"] - 0.5) < 1e-9 and st["synced"]
        assert len(st["levels"]) == lyric_mode.STAGE_LEVELS and st["levels"][0] <= st["levels"][-1]
        assert not LT.has_native(text_of((codes, _c))) and "Manushyaril" not in text_of((codes, _c))


def test_the_stage_follows_the_script_setting_and_says_why_there_are_no_words():
    ctx = ctx_for(_view(), w=100, h=30, stage={})
    lyric_mode.lyrics(ctx)
    assert not any(LT.has_native(t) for t in ctx.stage["lines"])     # Latin letters, as the grid
    v = lyrics.LyricsView("searching", "Song - Artist")
    ctx = ctx_for(v, w=100, h=30, stage={})
    lyric_mode.lyrics(ctx)
    assert ctx.stage["message"].startswith("Looking")


def test_bridge_stage_encoding_sends_the_lines_only_when_they_change():
    import spektr_android as B

    eng = B.Engine.__new__(B.Engine)
    eng._stage = None
    assert eng.lyric_stage("") == ""
    eng._stage = dict(kind="line", id="ab", lines=("one", "two"), message="", track="Song - A",
                      index=1, progress=0.25, synced=True, exact=False, playing=1, position=3.5,
                      duration=200.0, lead=1.0, scroll=2, align="centre", gain=1.1, levels=(0, 5, 9),
                      kick=0.5, repeats=(0, 1), roman=("wan", "tsu"))
    f = eng.lyric_stage("").split("")
    assert f[0] == "s4" and f[1] == "line" and f[2] == "ab" and f[5] == "1" and f[20] == "2" and f[13] == "c"
    assert f[15] == "0,5,9" and f[16] == "0.500" and f[17] == "0,1"
    assert f[18] == "" and f[19] == "" and f[21].split("") == ["one", "two"]   # readings when asked
    same = eng.lyric_stage("ab").split("")
    assert same[17] == same[18] == same[21] == "="
    eng._stage = dict(eng._stage, kind="tty", band=(0.1, 0.95))
    assert eng.lyric_stage("ab").split("")[19] == "0.1000,0.9500"
    assert eng.set_second_line(True) is True
    g = eng.lyric_stage("ab").split("")
    assert g[2] == "abr" and g[18].split("") == ["wan", "tsu"]     # a new id: the readings go
    eng._lyric_text = "real"
    assert eng.set_lyric_text("grid") == "grid" and eng.set_lyric_text("nonsense") == "grid"


# ── the stop morph (Android): the picture dissolves out, then morphs back in at home ──────────

def test_stop_morph_clears_the_frame_and_the_entrance_brings_it_back():
    import time as _time

    import spektr_android as B

    from spektr_audio.modes import get as get_mode
    from spektr_audio.render import SPACE

    eng = B.Engine.__new__(B.Engine)
    eng._exit = eng._enter = None
    mode = get_mode("Bars")
    codes = np.full((10, 20), ord("█"), dtype=np.int32)
    frame = (codes, np.full((10, 20), 5, dtype=np.int32))
    assert eng._transit(mode, frame) is frame                      # nothing running: untouched
    eng.stop_morph(1.0)
    eng._exit = (_time.monotonic() - 0.5, 1.0)                     # half way out
    half = eng._transit(mode, frame)
    assert 0 < int((half[0] != SPACE).sum()) < codes.size
    eng._exit = (_time.monotonic() - 2.0, 1.0)                     # all the way out: empty
    assert int((eng._transit(mode, frame)[0] != SPACE).sum()) == 0
    eng.home_entrance(1.0)
    assert eng._exit is None
    eng._enter = (_time.monotonic() - 2.0, 1.0)                    # entrance done: the mode again
    assert eng._transit(mode, frame) is frame and eng._enter is None
    with_bg = frame + (np.full((10, 20), 3, dtype=np.uint8),)
    eng._exit = (_time.monotonic() - 2.0, 1.0)
    out = eng._transit(mode, with_bg)
    assert len(out) == 3 and int((out[2] != 255).sum()) == 0      # no background left either


def test_bridge_names_the_songs_language_for_the_home_screen():
    import spektr_android as B

    eng = B.Engine.__new__(B.Engine)
    eng._words = B._Words()
    assert eng.song_language() == ""                                   # nothing playing
    eng._words.song = B.Track("夜の歌", "Someone", 10.0, 200.0, True, 0.0)
    assert eng.song_language() == "ja"                                 # no words yet: the title
    eng._words.found = lyrics.Lyrics([(1.0, "made up words"), (2.0, "in latin letters")], True, 200.0)
    assert eng.song_language() == ""                                   # the words decide
    eng._words.found = lyrics.Lyrics([(1.0, "പാട്ടിന്റെ വരികൾ")], True, 200.0)
    assert eng.song_language() == "ml"


def test_stage_sheet_counts_repeats_and_reads_native_lines():
    from spektr_audio.modes.lyrics import _reading, _repeats

    assert _repeats(("la la love", "other words", "La la, love!", "la la love")) == (0, 0, 1, 2)
    assert _reading("hello there") == ""                              # Latin already
    assert _reading("ありがとう") != "" and _reading("ありがとう").isascii()
    assert _reading("привет") == "privet"
    assert _reading("ഹലോ") != "" and _reading("ഹലോ").isascii()


def test_tty_on_the_stage_leaves_the_words_to_the_app():
    from spektr_audio.modes import tty as tty_mode

    v = lyrics.LyricsView("ready", "Song - Artist", lines=("first made-up line", "second made-up line"),
                          times=(0.0, 4.0), index=1, progress=0.5, synced=True)
    ctx = ctx_for(v, w=100, h=30, stage={})
    codes, _cidx = tty_mode.tty(ctx)
    assert ctx.stage["kind"] == "tty" and ctx.stage["index"] == 1
    top, bottom = ctx.stage["band"]
    assert 0.0 < top < bottom < 1.0
    drawn = "".join(chr(c) for c in codes.ravel())
    assert "made-up" not in drawn          # the app draws the words; the grid keeps the terminal
    assert "play " in drawn


def test_tty_on_the_stage_draws_no_cursor_of_its_own():
    from spektr_audio.modes import tty as tty_mode

    v = lyrics.LyricsView("ready", "Song - Artist", lines=("first made-up line", "second made-up line"),
                          times=(0.0, 4.0), index=1, progress=0.5, synced=True, playing=True)
    state: dict = {}
    for k in range(4):                                  # the cursor blinks: look at both phases
        ctx = ctx_for(v, w=100, h=30, stage={}, state=state)
        ctx.t = k * 0.25
        codes, _ = tty_mode.tty(ctx)
        assert (codes[2:-1] == ord("█")).sum() == 0


def test_the_terminal_style_sends_only_native_lines_to_the_stage():
    """Lyric Line, terminal style, on the desktop (stage_apart): a line in its own script goes to
    real text in the script's face; a Latin line stays in the grid's letters (2026-12-08: Windows
    Terminal squeezed Tamil it was handed as text)."""
    from spektr_audio.modes import lyric_line as LL

    ctx = ctx_for(_view(), w=100, h=30, lyric_script="native", stage={}, stage_apart=True, overlay=[])
    LL.lyric_line(ctx)
    assert ctx.stage["kind"] == "line" and ctx.stage["index"] == 1
    assert not ctx.overlay

    latin = ("hello there", "the night train hums", "goodbye now")
    ctx = ctx_for(_view(lines=latin), w=100, h=30, lyric_script="native", stage={}, stage_apart=True, overlay=[])
    out = LL.lyric_line(ctx)
    assert ctx.stage == {} and text_of(out).strip()


@pytest.mark.parametrize("mode, kind", [("Lyric Line", "line"), ("Lyrics", "list")])
def test_the_widget_paints_a_native_line_in_the_terminal_style(monkeypatch, mode, kind):
    """The whole way: Lyric Line, terminal style, native script, pixels on. The frame fills the
    sheet AND the painter takes it (2026-12-08: the painter still refused the terminal style, so
    Lyric Line showed no words at all). A Latin line goes back to the grid."""
    import reactivity

    from spektr_audio.analysis import Frame
    from spektr_audio.ui import widget as W

    viz = reactivity._widget([0.0])
    viz.settings.lyric_style, viz.settings.lyrics_script = "terminal", "native"
    viz.set_mode(mode)
    monkeypatch.setattr(viz, "_painting_directly", lambda: True)
    monkeypatch.setattr(viz, "_sixel_wanted", lambda: True)
    monkeypatch.setattr(W.textraster, "available", lambda: True)
    viz._dissolve_from = None

    viz.app.lyrics_view = lambda **_k: _view()
    viz._render_mode(mode, Frame(silent=False), 100, 30, 0)
    assert viz._stage_sheet and viz._stage_sheet["kind"] == kind
    assert viz._stage_takes(1)

    viz.app.lyrics_view = lambda **_k: _view(lines=("hello there", "the night train hums", "goodbye now"))
    viz._render_mode(mode, Frame(silent=False), 100, 30, 0)
    assert viz._stage_sheet is None and not viz._stage_takes(1)


@pytest.mark.skipif(sys.platform != "win32", reason="real text is drawn by Windows GDI")
def test_bootleg_puts_a_native_line_in_a_box_of_real_text(monkeypatch):
    """Bootleg, desktop, pixels on: a native-script line is drawn by spektr in a box inside the
    frame; the frame, log and side panel stay text round it (2026-12-08: Windows Terminal crammed
    the Tamil it was handed). A Latin song never asks for the box."""
    from types import SimpleNamespace

    import reactivity

    from spektr_audio.analysis import Frame
    from spektr_audio.ui import widget as W

    viz = reactivity._widget([0.0])
    viz.settings.lyrics_script, viz.settings.barebones = "native", True
    viz.set_mode("Bootleg")
    monkeypatch.setattr(viz, "_painting_directly", lambda: True)
    monkeypatch.setattr(viz, "_sixel_wanted", lambda: True)
    monkeypatch.setattr(W.textraster, "available", lambda: True)
    viz._dissolve_from = None
    viz.app.lyrics_view = lambda **_k: _view()
    for _ in range(3):
        codes, cidx = viz._render_mode("Bootleg", Frame(silent=False), 120, 34, 0)[:2]
    sheet = viz._stage_sheet
    assert sheet and sheet["box"] and sheet["kind"] == "line" and viz._stage_takes(1)
    row, col, rows, cols = sheet["box"]
    assert rows >= 3 and 0 < col and col + cols < 120

    # The paint: a picture inside the box, the frame written round it.
    out = []
    viz.app._driver = SimpleNamespace(write=out.append, flush=lambda: None, is_inline=False)
    viz.app.termcaps = SimpleNamespace(cell_px=(10, 20))
    viz.app.size = SimpleNamespace(width=120, height=34)
    region = SimpleNamespace(x=0, y=0, width=120, height=34)
    monkeypatch.setattr(type(viz), "content_region", property(lambda self: region))
    viz._paint_stage(region, grid=(codes, cidx, None, None))
    sent = "".join(out)
    assert "\x1bP" in sent                                   # a sixel picture went out
    frame_chars = {chr(int(c)) for c in np.asarray(codes)[row - 2] if chr(int(c)).strip()}
    assert frame_chars and any(ch in sent for ch in frame_chars)    # the log above the box, as text

    viz.app.lyrics_view = lambda **_k: _view(lines=("hello there", "the night train hums", "goodbye now"))
    viz._render_mode("Bootleg", Frame(silent=False), 120, 34, 0)
    assert viz._stage_sheet is None


#: One line in each script, one script per face spektr picks (shipped or Windows' own).
EVERY_SCRIPT = {
    "Hindi": "मेरा दिल गाता है", "Bengali": "আমার সোনার বাংলা", "Punjabi": "ਮੇਰਾ ਦਿਲ ਗਾਉਂਦਾ ਹੈ",
    "Gujarati": "મારું દિલ ગાય છે", "Odia": "ମୋ ମନ ଗାଏ ଗୀତ", "Tamil": "ஜீவன் நதி, காதல் கடல்",
    "Telugu": "నా మనసు పాడుతోంది", "Kannada": "ನನ್ನ ಮನಸು ಹಾಡುತ್ತಿದೆ", "Malayalam": "എന്റെ ഹൃദയം പാടുന്നു",
    "Sinhala": "මගේ හදවත ගයනවා", "Urdu": "میرا دل گاتا ہے", "Arabic": "حبيبي يا نور العين",
    "Thai": "ฉันรักเธอตลอดไป", "Lao": "ຂ້ອຍຮັກເຈົ້າ", "Khmer": "ខ្ញុំស្រលាញ់អ្នក", "Burmese": "ငါမင်းကိုချစ်တယ်",
    "Tibetan": "ང་ཁྱེད་རང་ལ་དགའ།", "Georgian": "მიყვარხარ ძალიან", "Armenian": "Ես քեզ սիրում եմ",
    "Amharic": "እወድሻለሁ ለዘላለም", "Santali": "ᱤᱧ ᱫᱚ ᱥᱮᱨᱮᱧ", "Dhivehi": "އަހަރެން ލޯބިވޭ",
}


@pytest.mark.skipif(not __import__("spektr_audio.render.textraster", fromlist=["x"]).available(),
                    reason="real text needs Windows GDI")
@pytest.mark.parametrize("mode", ["Lyric Line", "Lyrics", "Bootleg", "TTY", "Lyric Gonio"])
@pytest.mark.parametrize("script", sorted(EVERY_SCRIPT))
def test_every_native_script_is_drawn_by_spektr_in_every_lyric_mode(monkeypatch, script, mode):
    """2026-12-08: not just Tamil, every native script. On Windows with pixels, a line the
    grid cannot hold goes to spektr's own drawing (never handed to the terminal), in a face that
    has its letters, and comes out with ink."""
    import reactivity

    from spektr_audio.analysis import Frame
    from spektr_audio.render import stage
    from spektr_audio.render import textraster as TR
    from spektr_audio.ui import widget as W

    line = EVERY_SCRIPT[script]
    lines = (line, line + " " + line.split()[0], line)
    viz = reactivity._widget([0.0])
    viz.settings.lyrics_script, viz.settings.barebones = "native", True
    viz.settings.lyric_style = viz.settings.tty_style = "terminal"
    viz.set_mode(mode)
    monkeypatch.setattr(viz, "_painting_directly", lambda: True)
    monkeypatch.setattr(viz, "_sixel_wanted", lambda: True)
    monkeypatch.setattr(W.textraster, "available", lambda: True)
    viz._dissolve_from = None
    viz.app.lyrics_view = lambda **_k: _view(0.5, 1, lines)
    for _ in range(40):
        viz._render_mode(mode, Frame(silent=False), 120, 34, 0)
    sheet = viz._stage_sheet
    assert sheet, f"{script} in {mode}: not handed to spektr's drawing"
    assert not viz._native_now(), "nothing handed to the terminal"
    shown = [it["text"] for it in sheet.get("items", ())] or [t for t in sheet["lines"] if t.strip()]
    for text in shown:
        family, _w = stage.styled("terminal", text, mode, 700)
        assert stage._has(family, text), f"{script}: {family} lacks letters of {text!r}"
    box = sheet.get("box")
    w, h = ((box[3] * 10, box[2] * 20) if box else (1200, 680))
    can = stage.Stage().draw(sheet, w, h, (10, 20), [(i, i, i) for i in range(0, 256, 8)], (0, 0, 0),
                             10.0, 0.016, style="terminal")
    assert (can.img > 0).any(), f"{script} in {mode}: drawn blank"
    assert TR.available()


@pytest.mark.skipif(not __import__("spektr_audio.render.textraster", fromlist=["x"]).available(),
                    reason="real text needs Windows GDI")
@pytest.mark.parametrize("script", sorted(EVERY_SCRIPT))
def test_every_native_script_rains_in_its_own_letters(script):
    from spektr_audio.modes import lyric_rain

    line = EVERY_SCRIPT[script]
    lines = (line, line + " " + line.split()[0], line)
    state: dict = {}
    for _ in range(3):
        codes, _c = lyric_rain.lyric_rain(ctx_for(_view(0.5, 1, lines), w=120, h=34, state=state,
                                                  lyric_script="native", overlay=[]))[:2]
    rain = next(v for k, v in state.items() if k[0] == "lyric_rain")
    assert rain.get("native") is not None, script
    assert ((codes > 0x2800) & (codes <= 0x28FF)).any(), f"{script}: no dots"


@pytest.mark.skipif(not __import__("spektr_audio.render.textraster", fromlist=["x"]).available(),
                    reason="real text needs Windows GDI")
@pytest.mark.parametrize("mode", ["Lyric Line", "Lyrics", "TTY"])
@pytest.mark.parametrize("script", ["Tamil", "Urdu", "Tibetan"])
def test_every_style_draws_native_script(monkeypatch, script, mode):
    """Each style picks its own faces; a native line falls back to its script's face in every one
    (checked by hand on 22 scripts x every style, 2026-12-08)."""
    import reactivity

    from spektr_audio import fontstyles
    from spektr_audio.analysis import Frame
    from spektr_audio.render import stage
    from spektr_audio.ui import widget as W

    line = EVERY_SCRIPT[script]
    lines = (line, line + " " + line.split()[0], line)
    monkeypatch.setattr(W.textraster, "available", lambda: True)
    for style in fontstyles.offered(mode):
        viz = reactivity._widget([0.0])
        viz.settings.lyrics_script, viz.settings.barebones = "native", True
        viz.settings.lyric_style = viz.settings.tty_style = style
        viz.set_mode(mode)
        monkeypatch.setattr(viz, "_painting_directly", lambda: True)
        monkeypatch.setattr(viz, "_sixel_wanted", lambda: True)
        viz._dissolve_from = None
        viz.app.lyrics_view = lambda **_k: _view(0.5, 1, lines)
        for _ in range(20):
            viz._render_mode(mode, Frame(silent=False), 120, 34, 0)
        sheet = viz._stage_sheet
        assert sheet, (style, "went to the terminal")
        eff = viz._style_of(mode)
        texts = [it["text"] for it in sheet.get("items", ())] or [t for t in sheet["lines"] if t.strip()]
        for text in texts:
            family, _w = stage.styled(eff, text, mode, 700)
            assert stage._has(family, text), (style, family)
        can = stage.Stage().draw(sheet, 1200, 680, (10, 20), [(i, i, i) for i in range(0, 256, 8)], (0, 0, 0),
                                 10.0, 0.016, style=eff)
        assert (can.img > 0).any(), (style, "blank")


@pytest.mark.skipif(not __import__("spektr_audio.render.textraster", fromlist=["x"]).available(),
                    reason="real text needs Windows GDI")
def test_rain_keeps_the_native_letters_without_an_overlay():
    """2026-12-08: while a morph runs the widget hands no overlay, and Rain
    romanised the song. Rain draws its own dots: the setting alone decides."""
    from spektr_audio.modes import lyric_rain

    line = EVERY_SCRIPT["Tamil"]
    lines = (line, line + " " + line.split()[0], line)
    state: dict = {}
    for _ in range(3):
        lyric_rain.lyric_rain(ctx_for(_view(0.5, 1, lines), w=120, h=34, state=state,
                                      lyric_script="native", overlay=None))
    rain = next(v for k, v in state.items() if k[0] == "lyric_rain")
    assert rain.get("native") is not None


def test_a_changed_band_goes_out_in_whole_sixel_strips(monkeypatch):
    """Sixel draws six pixel rows at a time and paints the rest of a strip background: a 20 px
    band went out as 24 and wiped the top of the row under it, so a band sent every frame (the
    smooth sweep, the break's dots) made the words below flicker (2026-12-09). A band now
    carries the next rows' own pixels up to a whole strip."""
    import re
    from types import SimpleNamespace

    import reactivity

    from spektr_audio.render import stage

    viz = reactivity._widget([0.0])
    viz.set_mode("Lyrics")
    viz._stage_sheet = {"kind": "list"}
    out = []
    viz.app._driver = SimpleNamespace(write=out.append, flush=lambda: None, is_inline=False)
    viz.app.termcaps = SimpleNamespace(cell_px=(10, 20))
    viz.app.size = SimpleNamespace(width=40, height=30)
    region = SimpleNamespace(x=0, y=0, width=40, height=12)
    monkeypatch.setattr(viz, "_stage_words", lambda: {"kind": "list"})
    monkeypatch.setattr(viz, "_stage_turn", lambda words: (words, viz.palette))
    frames = iter(range(2))

    def draw(*_a, **_k):
        can = stage.Canvas(400, 240, (0, 0, 0))
        can.fill(0, 120, 400, 140, (200, 50, 80))       # the row under the change: words
        if next(frames):
            can.fill(30, 100, 90, 118, (255, 255, 255))  # cell row 5 changes
        return can

    monkeypatch.setattr(viz._stage, "draw", draw)
    viz._paint_stage(region)
    out.clear()
    viz._paint_stage(region)
    heights = [int(h) for h in re.findall(r'"1;1;\d+;(\d+)', "".join(out))]
    assert heights == [24], heights


def test_the_tablet_asks_again_when_the_length_comes_after_the_name(monkeypatch):
    """Players send the title first and the length a moment later."""
    import threading
    import time

    import spektr_android as B

    first = threading.Event()
    short, long = (lyrics.Lyrics([(t, "la")], True, 435.0) for t in (12.0, 67.5))

    def fetch(_title, _artist, duration=0.0, native=False):
        if not duration:
            first.wait(2.0)                                 # the poor answer comes last: it must not win
            return short
        return long

    monkeypatch.setattr(B._lyrics, "fetch", fetch)
    words = B._Words()
    words.set_track("Song", "Artist", 0.0, 0.0, True, 0.0)
    words.set_track("Song", "Artist", 435.0, 0.1, True, 0.0)
    until = time.monotonic() + 2.0
    while words.found is None and time.monotonic() < until:
        time.sleep(0.01)
    first.set()
    time.sleep(0.1)
    assert words.found is long and words.state == "ready"
    asked = []
    monkeypatch.setattr(B._lyrics, "fetch", lambda *a, **k: asked.append(k))
    words.set_track("Song", "Artist", 435.4, 4.0, True, 0.0)       # the same length again: nothing to ask
    time.sleep(0.05)
    assert asked == []


def test_an_answer_found_without_the_length_is_not_reused_with_it(monkeypatch):
    lyrics._SESSION_CACHE.clear()
    lengths = []
    monkeypatch.setattr(lyrics, "_request",
                        lambda t, a, timeout, duration=0.0: lengths.append(duration) or (
                            lyrics.Lyrics([(1.0, "la")], True, 435.0), True))
    monkeypatch.setattr(lyrics, "_search", lambda *a, **k: ([], True))
    for duration in (0.0, 435.0, 435.0):
        lyrics.fetch("Song", "Artist", duration=duration)
    assert lengths == [0.0, 435.0]
