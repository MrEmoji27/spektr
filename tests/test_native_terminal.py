"""Native script on the terminal: lines the grid cannot hold, printed as text over empty cells."""
from __future__ import annotations

import unicodedata

import numpy as np

from spektr_audio import config, lyrics, rtl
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
    s.over_begin([(0, 0, 20, "abcd", 1, 15, 2, "l")])
    out = s.text_over(pal)
    hi = "38;2;{};{};{}".format(*[int(pal.hexes[15][i:i + 2], 16) for i in (1, 3, 5)])
    assert out.index(hi) < out.index("ab") < out.index("cd")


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
