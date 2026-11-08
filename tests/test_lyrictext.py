"""The lyric text engine: width, wrapping and drawing, and the five things it must keep true."""
from __future__ import annotations

import random
import unicodedata

import numpy as np
import pytest

from spektr_audio import lyrictext as L

# The strings the probe tried in the user's Windows Terminal on 2026-09-30.
JAPANESE = "こんにちは世界"
CHINESE = "你好，世界"
KOREAN = "안녕하세요 세계"
DECOMPOSED = "résumé café naïve"
THAI = "สวัสดีชาวโลก"
HINDI = "नमस्ते दुनिया"
ARABIC = "مرحبا بالعالم"
CYRILLIC = "Привет, мир"
GREEK = "Γειά σου κόσμε"


def _grid(h=3, w=40):
    return np.full((h, w), 32, dtype=np.int32), np.zeros((h, w), dtype=np.int32)


# ── the probe samples, as a table ────────────────────────────────────────────

@pytest.mark.parametrize("text, cells", [
    ("hello", 5),
    (JAPANESE, 14),
    (CHINESE, 10),
    (KOREAN, 15),                    # five syllables, a space, two more: 7 * 2 + 1
    (CYRILLIC, len(CYRILLIC)),
    (GREEK, len(GREEK)),
])
def test_width_counts_two_cells_for_a_wide_character(text, cells):
    clean = L.normalise(text)
    assert L.width(clean) == cells


def test_a_wide_character_is_followed_by_a_zero_width_space():
    cells = L.layout("あB")
    assert [chr(c) for c in cells] == ["あ", L.ZWSP, "B"]


def test_decomposed_accents_are_composed():
    assert L.normalise(DECOMPOSED) == "résumé café naïve"
    assert L.width(L.normalise(DECOMPOSED)) == len("résumé café naïve")


def test_the_scripts_are_told_apart():
    assert L.classify("hello world") is L.Script.LATIN
    assert L.classify(CYRILLIC) is L.Script.CYRILLIC
    assert L.classify(GREEK) is L.Script.GREEK
    for text in (JAPANESE, CHINESE, KOREAN):
        assert L.classify(text) is L.Script.CJK
    for text in (THAI, ARABIC):
        assert L.classify(text) is L.Script.OTHER
    assert L.classify(HINDI) is L.Script.INDIC
    assert L.classify("123 ... !!") is L.Script.NONE


def test_a_song_in_a_script_it_cannot_draw_gets_the_message():
    assert L.undrawable([THAI, THAI]) == L.UNDRAWABLE
    assert L.undrawable([HINDI]) is None                              # Hindi is written out in Latin letters
    assert L.undrawable([ARABIC]) == L.UNDRAWABLE
    assert L.undrawable(["hello", JAPANESE, CYRILLIC]) is None
    assert L.undrawable(["hello hello world again", "so long " + ARABIC[:4]]) is None   # a word of Arabic in an English song
    assert L.undrawable([]) is None and L.undrawable(["123"]) is None


def test_a_letter_it_cannot_draw_becomes_a_question_mark_not_a_misaligned_row():
    out = L.normalise("hi " + ARABIC)
    assert set(out) <= set("hi ?")
    assert L.width(out) == len(out)


def test_control_bidi_and_emoji_are_cleaned():
    assert L.normalise("a‏b‮c\td\ne") == "abc d e"
    assert L.normalise("love \U0001F600 you") == "love you"
    assert L.normalise("one　two  three") == "one two three"
    assert L.normalise("♪ la la ♪") == "♪ la la ♪"                   # a narrow symbol stays
    assert L.normalise("") == "" and L.normalise(None) == ""


# ── invariant 1: the cells are the width, always ─────────────────────────────

def _random_text(rng, n):
    pool = "abc XYZ 012 .,!?'" + "éüñ" + "жзи" + "αβγ" + "あいう世界你好" + "한국어"
    return "".join(rng.choice(pool) for _ in range(n))


def test_the_cell_count_is_the_width():
    rng = random.Random(1)
    for _ in range(300):
        text = L.normalise(_random_text(rng, rng.randrange(0, 60)))
        assert len(L.layout(text)) == L.width(text)


# ── invariant 2: a wide character's second cell has its colour ──────────────

def test_the_partner_cell_takes_the_colour_of_its_wide_character():
    codes, cidx = _grid()
    text = "aあbい"
    colours = np.array([1, 2, 3, 4, 5, 6])              # a, あ, (zwsp), b, い, (zwsp)
    L.put(codes, cidx, 0, 2, text, colours)
    row = cidx[0, 2:8].tolist()
    assert row[1] == row[2] == 2 and row[4] == row[5] == 5
    assert row[0] == 1 and row[3] == 4


def test_the_colour_rule_holds_for_random_text_and_colours():
    rng = random.Random(2)
    for _ in range(200):
        text = L.normalise(_random_text(rng, rng.randrange(1, 30)))
        if not text:
            continue
        codes, cidx = _grid(1, 80)
        L.put(codes, cidx, 0, 3, text, [rng.randrange(1, 90) for _ in range(L.width(text))])
        for x in np.flatnonzero(codes[0] == ord(L.ZWSP)):
            assert cidx[0, x] == cidx[0, x - 1], (text, x)


# ── invariant 3: nothing wide is cut in half at an edge ─────────────────────

def test_a_wide_character_cut_by_the_right_edge_is_dropped_whole():
    codes, cidx = _grid(1, 6)
    L.put(codes, cidx, 0, 3, "abあい", np.ones(6))      # a b あ ZWSP い ZWSP, from column 3
    assert chr(codes[0, 3]) == "a" and chr(codes[0, 4]) == "b" and chr(codes[0, 5]) == " "


def test_a_wide_character_cut_by_the_left_edge_is_dropped_whole():
    codes, cidx = _grid(1, 6)
    L.put(codes, cidx, 0, -1, "あい", np.ones(4))               # あ is cut: its second cell is not drawn alone
    assert chr(codes[0, 0]) == " " and chr(codes[0, 1]) == "い" and chr(codes[0, 2]) == L.ZWSP
    codes, cidx = _grid(1, 6)
    L.put(codes, cidx, 0, -2, "あい", np.ones(4))
    assert chr(codes[0, 0]) == "い" and chr(codes[0, 1]) == L.ZWSP


def test_no_wide_character_is_ever_left_without_its_partner():
    rng = random.Random(3)
    for _ in range(400):
        text = L.normalise(_random_text(rng, rng.randrange(1, 25)))
        if not text:
            continue
        codes, cidx = _grid(1, 14)
        L.put(codes, cidx, 0, rng.randrange(-8, 16), text, np.ones(L.width(text)))
        row = codes[0]
        for x, c in enumerate(row):
            if L.is_wide(chr(c)) and chr(c) != L.ZWSP:
                assert x + 1 < len(row) and row[x + 1] == ord(L.ZWSP), (text, x)
            if c == ord(L.ZWSP):
                assert x > 0 and L.is_wide(chr(row[x - 1])), (text, x)


# ── wrapping ─────────────────────────────────────────────────────────────────

def test_wrap_breaks_a_line_with_no_spaces_anywhere_it_fits():
    rows = L.wrap("こんにちは世界こんにちは世界", 10, 4)
    assert all(L.width(r) <= 10 for r in rows) and len(rows) == 3
    assert "".join(rows) == "こんにちは世界こんにちは世界"


def test_wrap_never_splits_a_wide_character_across_rows():
    rows = L.wrap("aあいう", 4, 4)                      # a=1, あ=2: the next wide one needs two more
    assert rows == ["aあ", "いう"]
    assert all(L.width(r) <= 4 for r in rows)


def test_wrap_a_long_word_hard_breaks_and_the_rows_are_capped():
    assert L.wrap("x" * 30, 10, 2) == ["x" * 10, "x" * 10]
    assert L.wrap("one two three four", 9, 2) == ["one two", "three"]


# ── invariant 5: Latin, Cyrillic and Greek behave exactly as they did ────────

def _old_wrap(text, width, rows=3):
    width = max(4, int(width))
    out, row = [], ""
    for word in (text or "").split():
        while len(word) > width:
            if row:
                out.append(row)
                row = ""
            out.append(word[:width])
            word = word[width:]
        if not row:
            row = word
        elif len(row) + 1 + len(word) <= width:
            row = f"{row} {word}"
        else:
            out.append(row)
            row = word
    if row and len(out) < rows:
        out.append(row)
    return out[:rows]


def _old_safe(text):
    out = []
    for ch in text or "":
        if unicodedata.east_asian_width(ch) in "WF":
            out.append("?")
        elif ch.isprintable():
            out.append(ch)
        else:
            out.append(" ")
    return "".join(out)


def test_latin_cyrillic_and_greek_wrap_exactly_as_before():
    rng = random.Random(4)
    words = ["love", "the", "night", "Привет", "мир", "κόσμε", "café", "naïve", "x" * 17, "don't", "!"]
    for _ in range(500):
        text = " ".join(rng.choice(words) for _ in range(rng.randrange(0, 14)))
        width = rng.randrange(1, 40)
        rows = rng.randrange(1, 5)
        assert L.wrap(text, width, rows) == _old_wrap(text, width, rows), (text, width, rows)


def test_latin_text_is_unchanged_by_normalise_except_for_spaces():
    for text in ("Hello, World!", "Don't stop me now", "Привет, мир", "Γειά σου", "naïve café — ok…"):
        assert L.normalise(text) == " ".join(_old_safe(text).split())


def test_latin_text_lays_out_one_cell_a_character():
    codes, cidx = _grid(1, 30)
    L.put(codes, cidx, 0, 4, "Hello", np.arange(1, 6))
    assert "".join(chr(c) for c in codes[0, 4:9]) == "Hello"
    assert cidx[0, 4:9].tolist() == [1, 2, 3, 4, 5]


def test_clip_cuts_by_cells():
    assert L.clip("abcdef", 4) == "abcd"
    assert L.clip("あいう", 5) == "あい"
    assert L.clip("あいう", 3) == "あ"
    assert L.clip("a", 0) == ""


def test_centre_puts_the_text_in_the_middle():
    codes, cidx = _grid(1, 20)
    L.centre(codes, cidx, 0, "ab", np.ones(2))
    assert chr(codes[0, 9]) == "a" and chr(codes[0, 10]) == "b"
    codes, cidx = _grid(1, 20)
    L.centre(codes, cidx, 0, "あい", np.ones(4))
    assert chr(codes[0, 8]) == "あ" and chr(codes[0, 10]) == "い"


def test_language_reads_the_songs_letters():
    from spektr_audio.lyrictext import language

    assert language(["こんにちは 世界", "夜に"]) == "ja"
    assert language(["你好 世界", "夜晚"]) == "zh"
    assert language(["मेरे सपनों की", "रात"]) == "hi"
    assert language(["പാട്ടിന്റെ വരികൾ"]) == "ml"
    assert language(["привет мир"]) == "ru"
    assert language(["hello there", "made up line"]) == ""
    assert language(["kyon na bole"]) == ""                      # romanised: Latin letters
    assert language([], "夜に駆ける") == "ja"                      # no words yet: the title
    assert language(["hello there"], "夜に駆ける") == ""          # the words decide
