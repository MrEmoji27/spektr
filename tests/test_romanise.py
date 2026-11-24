"""Other scripts in Latin letters, the Indian scripts beyond Hindi, and the setting that picks them."""
from __future__ import annotations

import random

import pytest

from spektr_audio import config, indic
from spektr_audio import lyrictext as L
from spektr_audio import romanise as R

CYRILLIC = {
    "Привет, мир": "Privet, mir", "Я тебя люблю": "Ya tebya lyublyu", "Москва": "Moskva",
    "Щи да борщ": "Shchi da borshch", "Київ": "Kiyiv", "Шостакович": "Shostakovich",
    "ёлка": "yolka", "Ёлка": "Yolka",
}
GREEK = {
    "Γειά σου κόσμε": "Geia sou kosme", "Ελλάδα": "Ellada", "Καλημέρα": "Kalimera",
    "ΑΓΑΠΗ": "AGAPI", "Θάλασσα": "Thalassa", "αγάπη μου": "agapi mou", "ψυχή": "psychi",
}
KOREAN = {
    "안녕하세요": "annyeonghaseyo", "한국어": "hangugeo", "사랑해": "saranghae", "좋아": "joa",
    "감사합니다": "gamsahamnida", "음악": "eumak", "신라": "silla", "설날": "seollal",
    "한국말": "hangungmal", "먹는": "meongneun", "나는 너를 사랑해": "naneun neoreul saranghae",
    "꽃이": "kkochi", "없어": "eopseo",
}
JAPANESE = {
    "こんにちは": "konnichiwa", "ありがとう": "arigatou", "さくら": "sakura", "きょう": "kyou",
    "がっこう": "gakkou", "ラーメン": "raamen", "コーヒー": "koohii", "あいしてる": "aishiteru",
    "ほんいん": "hon'in", "シャワー": "shawaa", "ファイト": "faito", "ちゃんと": "chanto",
    "まっちゃ": "matcha", "わたし は": "watashi wa", "どこ へ": "doko e", "ひとり": "hitori",
}
INDIC = {
    "ਸਤ ਸ੍ਰੀ ਅਕਾਲ": "Sat sri akaal",                       # Punjabi
    "வணக்கம்": "Vanakkam",                                    # Tamil
    "ప్రేమ": "Prema",                                          # Telugu
    "ಪ್ರೀತಿ": "Preeti",                                       # Kannada
    "സ്നേഹം": "Sneham",                                        # Malayalam
    "പ്രേമം": "Premam",
    "પ્રેમ": "Prem",                                           # Gujarati
    "আমি তোমাকে ভালোবাসি": "Aami tomaake bhaalobaasi",         # Bengali
}


@pytest.mark.parametrize("src, want", sorted(CYRILLIC.items()))
def test_cyrillic(src, want):
    assert R.cyrillic(src) == want


@pytest.mark.parametrize("src, want", sorted(GREEK.items()))
def test_greek(src, want):
    assert R.greek(src) == want


@pytest.mark.parametrize("src, want", sorted(KOREAN.items()))
def test_korean(src, want):
    assert R.hangul(src) == want


@pytest.mark.parametrize("src, want", sorted(JAPANESE.items()))
def test_japanese_kana(src, want):
    assert R.kana(src) == want


@pytest.mark.parametrize("src, want", sorted(INDIC.items()))
def test_the_other_indian_scripts_use_the_same_engine(src, want):
    assert indic.transliterate(src) == want


def test_a_japanese_line_with_kanji_in_it_is_left_whole():
    assert R.kana("愛してる") == "愛してる"
    assert R.kana("君の名は") == "君の名は"


def test_chinese_and_other_scripts_with_no_rules_are_left_alone():
    assert R.to_latin("你好，世界", native=False) == "你好，世界"
    assert R.to_latin("สวัสดี", native=False) == "สวัสดี"
    assert R.to_latin("مرحبا", native=False) == "مرحبا"


# ── native or Latin ─────────────────────────────────────────────────────────

def test_native_keeps_what_can_be_drawn_and_writes_the_rest_in_latin():
    assert R.to_latin("Привет", native=True) == "Привет"
    assert R.to_latin("한국어", native=True) == "한국어"
    assert R.to_latin("こんにちは", native=True) == "こんにちは"
    assert R.to_latin("तुम ही हो", native=True) == "Tum hi ho"       # cannot be drawn, so always


def test_latin_writes_everything_it_can():
    assert R.to_latin("Привет", native=False) == "Privet"
    assert R.to_latin("한국어", native=False) == "hangugeo"
    assert R.to_latin("こんにちは", native=False) == "konnichiwa"
    assert R.to_latin("तुम ही हो", native=False) == "Tum hi ho"


def test_mixed_text_changes_only_the_script_that_has_rules():
    assert R.to_latin("hello Привет 한국 world", native=False) == "hello Privet hanguk world"
    assert R.to_latin("", native=False) == "" and R.to_latin(None, native=False) == ""


def test_the_lyric_engine_follows_the_choice():
    assert L.normalise("Привет, мир") == "Привет, мир"
    assert L.normalise("Привет, мир", latin=True) == "Privet, mir"
    assert L.normalise("안녕하세요", latin=True) == "annyeonghaseyo"
    assert L.width(L.normalise("안녕하세요", latin=True)) == len("annyeonghaseyo")
    assert L.normalise("안녕하세요") == "안녕하세요"                     # native stays wide
    assert L.width(L.normalise("안녕하세요")) == 10


def test_every_indian_script_counts_as_drawable_and_the_rest_do_not():
    for text in ("ਸਤ ਸ੍ਰੀ", "வணக்கம்", "ప్రేమ", "ಪ್ರೀತಿ", "സ്നേഹം", "પ્રેમ", "আমি", "तुम"):
        assert L.classify(text) is L.Script.INDIC
        assert L.undrawable([text] * 3) is None
    for text in ("สวัสดี", "مرحبا", "שלום"):
        assert L.undrawable([text] * 3) == L.UNDRAWABLE


# ── whatever comes in, nothing raises and only the cells the grid needs come out ──

def test_random_text_in_every_script_never_raises_and_keeps_the_cell_count():
    rng = random.Random(8)
    ranges = [(0x0400, 0x04FF), (0x0370, 0x03FF), (0xAC00, 0xD7A3), (0x3041, 0x30FF), (0x0900, 0x0D7F),
              (0x20, 0x7E), (0x4E00, 0x4E80)]
    for _ in range(2000):
        text = "".join(chr(rng.randrange(*rng.choice(ranges))) for _ in range(rng.randrange(0, 20)))
        for latin in (False, True):
            out = L.normalise(text, latin)
            assert len(L.layout(out)) == L.width(out)


def test_a_cache_does_not_mix_the_two_settings_up():
    assert L.normalise("Привет") == "Привет"
    assert L.normalise("Привет", True) == "Privet"
    assert L.normalise("Привет") == "Привет"


# ── the setting ─────────────────────────────────────────────────────────────

def test_the_setting_defaults_to_original_and_survives_a_save(tmp_path):
    s = config.Settings()
    assert s.lyrics_script == "original" and config.LYRICS_SCRIPTS == ("original", "native", "english")
    config.save(config.Settings(lyrics_script="english"), tmp_path)
    assert config.load(tmp_path).lyrics_script == "english"


@pytest.mark.parametrize("junk", [None, 3, "", "English", ["english"], True, "latin"])
def test_a_bad_value_in_the_file_means_original(junk):
    assert config.Settings(lyrics_script=junk).clamp().lyrics_script == "original"
    assert config.Settings(lyrics_script="english").clamp().lyrics_script == "english"
