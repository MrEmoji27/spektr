"""Native script on the terminal: lines the grid cannot hold, printed as text over empty cells."""
from __future__ import annotations

import unicodedata

import numpy as np

from spektr_audio import config, lyrics, rtl
from spektr_audio import lyrictext as LT
from spektr_audio.config import Settings
from spektr_audio.palette import BUILTIN, Palette
from spektr_audio.render import SPACE
from spektr_audio.render.direct import MOVE, Screen


def _palette():
    return Palette(BUILTIN["gruvbox"])


def _blank(h=6, w=40):
    return np.full((h, w), SPACE, dtype=np.uint32), np.zeros((h, w), dtype=np.uint8)


# ── rtl ──────────────────────────────────────────────────────────────────────

def test_an_arabic_line_is_joined_and_turned_round():
    out = rtl.visual("حب")
    assert len(out) == 2
    # Read left to right on screen: the final beh first, then the initial hah.
    assert unicodedata.decomposition(out[0]).startswith("<final>")
    assert unicodedata.decomposition(out[1]).startswith("<initial>")


def test_a_line_without_right_to_left_letters_is_left_alone():
    assert rtl.visual("hello world") == "hello world"
    assert rtl.visual("तुम ही हो") == "तुम ही हो"


def test_a_latin_line_with_one_arabic_word_keeps_its_order():
    out = rtl.visual("love حب baby")
    assert out.startswith("love ") and out.endswith(" baby")


def test_digits_inside_an_arabic_line_keep_their_own_order():
    out = rtl.visual("سنة 2024")
    assert "2024" in out and out.startswith("2024")


def test_lam_alef_becomes_one_ligature():
    out = rtl.visual("لا")
    assert len(out) == 1 and unicodedata.decomposition(out).split()[1:] == ["0644", "0627"]


# ── Screen.text_over ─────────────────────────────────────────────────────────

def test_a_native_line_is_printed_over_its_cells_centred():
    s, pal = Screen(), _palette()
    codes, cidx = _blank()
    s.frame(codes, cidx, None, pal)
    item = (2, 0, 40, "तुम", 3, 9, 0, "c")
    assert s.over_begin([item])
    out = s.text_over(pal)
    width = 2                                  # तु and म: two clusters, a cell each
    assert MOVE.format(3, 1 + (40 - width) // 2) in out and "तुम" in out


def test_a_line_that_does_not_fit_is_cut_at_a_cluster():
    s, pal = Screen(), _palette()
    codes, cidx = _blank()
    s.frame(codes, cidx, None, pal)
    s.over_begin([(0, 0, 3, "abcdef", 3, 9, 0, "l")])
    out = s.text_over(pal)
    assert "abc" in out and "abcd" not in out


def test_the_sung_part_takes_the_bright_colour():
    s, pal = Screen(), _palette()
    codes, cidx = _blank()
    s.frame(codes, cidx, None, pal)
    s.over_begin([(0, 0, 20, "ab cd", 1, 15, 3, "l")])
    out = s.text_over(pal)
    hi = "38;2;{};{};{}".format(*[int(pal.hexes[15][i:i + 2], 16) for i in (1, 3, 5)])
    assert out.index(hi) < out.index("ab ") < out.index("cd")


def test_the_colour_changes_only_between_words():
    """The terminal shapes each colour run on its own: a run cut inside a Tamil word came out
    crammed while the line played (2026-12-08). The split goes back to the last space."""
    s, pal = Screen(), _palette()
    codes, cidx = _blank()
    s.frame(codes, cidx, None, pal)
    line = "ஜீவன் நதி, காதல் கடல்"
    mid = len(LT.clusters("ஜீவன் நதி, கா"))          # the sweep inside "காதல்"
    s.over_begin([(0, 0, 60, line, 1, 15, mid, "l")])
    out = s.text_over(pal)
    lo = "38;2;{};{};{}".format(*[int(pal.hexes[1][i:i + 2], 16) for i in (1, 3, 5)])
    tail = out[out.index(lo):]
    assert "காதல் கடல்" in tail and "நதி," not in tail


def test_a_line_over_a_cell_textual_owns_is_left_out():
    s, pal = Screen(), _palette()
    codes, cidx = _blank()
    s.frame(codes, cidx, None, pal)
    skip = np.zeros(codes.shape, dtype=bool)
    skip[1, 5] = True
    s.over_begin([(1, 0, 20, "abc", 3, 9, 0, "l")])
    assert s.text_over(pal, skip) == ""


def test_an_old_line_gone_gets_its_cells_drawn_again():
    s, pal = Screen(), _palette()
    codes, cidx = _blank()
    s.frame(codes, cidx, None, pal)
    s.over_begin([(1, 4, 10, "abc", 3, 9, 0, "l")])
    s.text_over(pal)
    assert s.frame(codes, cidx, None, pal) == ""      # nothing changed: nothing sent
    assert s.over_begin([])                            # the line went
    again = s.frame(codes, cidx, None, pal)
    assert MOVE.format(2, 5) in again                  # its cells, blank, written again
    assert s.text_over(pal) == ""


def test_the_same_lines_again_change_nothing():
    s, pal = Screen(), _palette()
    codes, cidx = _blank()
    s.frame(codes, cidx, None, pal)
    item = (1, 4, 10, "abc", 3, 9, 0, "l")
    assert s.over_begin([item])
    assert not s.over_begin([item])


def test_an_arabic_line_is_printed_turned_round():
    s, pal = Screen(), _palette()
    codes, cidx = _blank()
    s.frame(codes, cidx, None, pal)
    s.over_begin([(0, 0, 30, "حب", 3, 9, 0, "l")])
    assert rtl.visual("حب") in s.text_over(pal)


# ── settings and the lookup ──────────────────────────────────────────────────

def test_native_is_a_lyrics_script_and_native_letters_is_off_by_default():
    assert "native" in config.LYRICS_SCRIPTS
    assert Settings().native_letters is False
    assert Settings(native_letters="yes").clamp().native_letters is False
    assert Settings(lyrics_script="native").clamp().lyrics_script == "native"


def test_romanised_hindi_is_written_back_in_its_own_letters():
    got = lyrics.Lyrics([(0.0, "tum hi ho"), (4.0, "ab tum hi ho")], True)
    out = lyrics.convert_native(got)
    assert out is not None
    assert any(any("ऀ" <= ch <= "ॿ" for ch in line) for _t, line in out.lines)


def test_a_song_already_in_its_own_script_is_left_alone():
    got = lyrics.Lyrics([(0.0, "तुम ही हो")], True)
    assert lyrics.convert_native(got) is got


def test_switching_into_native_looks_the_song_up_again(tmp_path):
    from spektr_audio.ui.app import Spektr

    app = Spektr(settings=Settings(), config_dir=tmp_path)
    app._lyrics_key = ("a", "b")
    app._set_lyrics_script("english")
    assert app._lyrics_key == ("a", "b")               # no lookup between two Latin choices
    app._set_lyrics_script("native")
    assert app._lyrics_key is None                     # dropped: fetched again for the new script
    assert config.load(tmp_path).lyrics_script == "native"


# ── double size, Lyric Line, TTY, wide pairs ─────────────────────────────────

def test_a_tall_line_prints_at_double_size_where_the_terminal_can():
    s, pal = Screen(), _palette()
    s.double_ok = True
    codes, cidx = _blank(10, 40)
    s.frame(codes, cidx, None, pal)
    s.over_begin([(4, 0, 40, "abcd", 3, 9, 0, "c", 2)])
    out = s.text_over(pal)
    assert "\x1b#3" in out and "\x1b#4" in out
    assert MOVE.format(5, 1 + (20 - 4) // 2) in out          # half the columns, centred in them


def test_a_tall_line_is_one_row_where_the_terminal_cannot():
    s, pal = Screen(), _palette()
    codes, cidx = _blank(10, 40)
    s.frame(codes, cidx, None, pal)
    s.over_begin([(4, 0, 40, "abcd", 3, 9, 0, "c", 2)])
    out = s.text_over(pal)
    assert "\x1b#" not in out and MOVE.format(6, 1 + 18) in out


def test_double_rows_go_back_to_single_when_the_line_goes():
    s, pal = Screen(), _palette()
    s.double_ok = True
    codes, cidx = _blank(10, 40)
    s.frame(codes, cidx, None, pal)
    s.over_begin([(4, 0, 40, "abcd", 3, 9, 0, "c", 2)])
    s.text_over(pal)
    s.over_begin([])
    undo = s.take_undo()
    assert undo.count("\x1b#5") == 2
    assert s.take_undo() == ""
    s.over_begin([(4, 0, 40, "abcd", 3, 9, 0, "c", 2)])
    s.text_over(pal)
    assert s.single_all().count("\x1b#5") == 2              # Textual takes over: every one


def test_a_panel_over_a_double_row_puts_it_back_to_single():
    """The size belongs to the whole row: left double under an open panel, the panel's own text
    on that row came out double and shifted (settings open, lyric font changed)."""
    import numpy as np

    s, pal = Screen(), _palette()
    s.double_ok = True
    codes, cidx = _blank(10, 40)
    s.frame(codes, cidx, None, pal)
    line = [(4, 0, 30, "abcd", 3, 9, 0, "c", 2)]
    s.over_begin(line)
    s.text_over(pal)
    panel = np.zeros((10, 40), dtype=bool)
    panel[:, 30:] = True
    assert s.over_begin(line, panel) is False                  # the same line, but now covered
    assert s.take_undo().count("\x1b#5") == 2
    assert "\x1b#3" not in s.text_over(pal, panel)


def test_double_lines_only_in_windows_terminal_and_not_through_a_multiplexer():
    from spektr_audio import termcaps

    assert termcaps.double_lines({"WT_SESSION": "x"})
    assert not termcaps.double_lines({"WT_SESSION": "x", "TMUX": "1"})
    assert not termcaps.double_lines({"TERM": "xterm-256color"})
    assert termcaps.double_lines({"SPEKTR_DOUBLE_LINES": "1"})
    assert not termcaps.double_lines({"WT_SESSION": "x", "SPEKTR_DOUBLE_LINES": "0"})


def _lyric_frame(name, lines, script, overlay=True, secs=1.0):
    import spektr_audio.modes as M
    from spektr_audio.analysis import N_BANDS
    from spektr_audio.modes import Ctx

    m = next(m for m in M.MODES if m.name == name)
    state, c = {}, None
    times = tuple(i * 2.5 for i in range(len(lines)))
    for k in range(int(secs * 60) + 1):
        t = k / 60
        i = min(len(lines) - 1, int(t // 2.5))
        view = lyrics.LyricsView(state="ready", track="a - b", current=lines[i], progress=(t % 2.5) / 2.5,
                                 synced=True, lines=tuple(lines), position=t, index=i, times=times,
                                 duration=times[-1] + 2.5, playing=True, exact=True)
        bands = np.full(N_BANDS, 0.4)
        c = Ctx(w=120, h=30, bands=bands, peaks=bands, bands_l=bands, bands_r=bands,
                stereo=np.zeros((256, 2)), wave=np.zeros(256), frame=k, t=t, dt=1 / 60,
                energy=0.4, silent=False, palette=_palette(), state=state, lyric=view,
                lyric_script=script, overlay=[] if overlay else None, overlay_big=False)
        out = m.fn(c)
    return np.asarray(out[0]), c.overlay


def test_lyric_line_hands_a_native_line_over_big_instead_of_refusing():
    codes, over = _lyric_frame("Lyric Line", ["حبيبي يا نور العين"], "native")
    assert over and over[0][3] == "حبيبي يا نور العين" and over[0][8] == 2
    text = "".join(chr(int(c)) for c in codes.ravel())
    assert "cannot draw" not in text


def test_lyric_line_prints_japanese_big_as_text_when_no_font_has_kana():
    _codes, over = _lyric_frame("Lyric Line", ["夜に駆ける 君と"], "original")
    assert over and over[0][3] == "夜に駆ける 君と" and over[0][8] == 2


def test_lyric_line_without_an_overlay_draws_japanese_in_the_grid_as_before():
    codes, over = _lyric_frame("Lyric Line", ["夜に駆ける 君と"], "original", overlay=False)
    assert over is None and "夜" in "".join(chr(int(c)) for c in codes.ravel())


def test_tty_never_writes_a_native_line_into_the_cells():
    codes, over = _lyric_frame("TTY", ["तुम ही हो, अब तुम ही हो", "ज़िंदगी अब तुम ही हो"], "native", secs=4.0)
    assert not any(0x0900 <= int(c) <= 0x097F for c in codes.ravel())
    assert any("ज़िंदगी" in it[3] or "ज़िं" in it[3] for it in over)
    assert any(it[3] == "तुम ही हो, अब तुम ही हो" for it in over)     # the line before, as history


def test_a_wide_character_cut_from_its_partner_is_blanked():
    from spektr_audio import lyrictext as LT

    zw = 0x200B
    codes = np.array([[ord("夜"), zw, ord("に"), ord("a"), zw, ord("x")]], dtype=np.uint32)
    out = LT.mend_wide(codes)
    assert out.tolist() == [[ord("夜"), zw, 0x20, ord("a"), 0x20, ord("x")]]
    plain = np.full((3, 4), 0x2800, dtype=np.uint32)
    assert LT.mend_wide(plain) is plain


def test_the_morph_leaves_no_wide_character_alone_after_mending():
    from spektr_audio import dissolve
    from spektr_audio import lyrictext as LT

    a = _lyric_frame("Lyrics", ["夜に駆ける 君と二人で", "沈むように溶けてゆくように"], "original", overlay=False)[0]
    b = _lyric_frame("Lyric Line", ["夜に駆ける 君と二人で"], "original", overlay=False)[0]
    cidx = np.zeros(a.shape, dtype=np.uint8)
    for p in (0.2, 0.5, 0.8):
        out = LT.mend_wide(dissolve.blend((a, cidx), (b, cidx), p, push=0.5)[0])
        wide = np.vectorize(lambda c: c > 0x1000 and LT.is_wide(chr(int(c))))(out)
        nxt = np.zeros_like(wide)
        nxt[:, :-1] = out[:, 1:] == 0x200B
        assert not (wide & ~nxt).any()


def test_the_terminal_width_counts_spacing_vowel_signs_not_marks_on_a_letter():
    from spektr_audio import lyrictext as LT

    # Asked of Windows Terminal itself: each printed, then the cursor position read back.
    assert LT.term_width("तुम ही हो") == 8
    assert LT.term_width("ज़िंदगी") == 5
    assert LT.term_width("ฉันรักเธอ") == 7
    assert LT.term_width("夜に駆ける") == 10
    assert LT.term_width("abc") == 3


def test_lyric_gonio_prints_a_native_line_at_its_foot_and_spells_no_question_marks():
    codes, over = _lyric_frame("Lyric Gonio", ["حبيبي يا نور العين"], "native")
    assert over and over[0][3] == "حبيبي يا نور العين"
    assert "?" not in "".join(chr(int(c)) for c in codes.ravel())


def test_lyric_rain_names_the_modes_that_show_another_script(monkeypatch):
    """Where spektr cannot draw text (Android) Rain says which modes show the script. On Windows
    it rains in the script's own letters (2026-12-08)."""
    from spektr_audio.render import textraster

    monkeypatch.setattr(textraster, "available", lambda: False)
    codes, _over = _lyric_frame("Lyric Rain", ["حبيبي يا نور العين"], "native")
    text = "".join(chr(int(c)) for c in codes.ravel())
    assert "Latin dots" in text
