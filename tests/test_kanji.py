"""Kanji read as kana, then romaji: made-up lines only, never a song's words."""
from spektr_audio import kanji, romanise
from spektr_audio.modes.lyrics import _reading


def test_words_stems_and_particles():
    assert kanji.to_kana("君の声が") == "きみ の こえ が"
    assert romanise.kana(kanji.to_kana("猫と歩いて"), False) == "neko to aruite"


def test_a_stem_takes_its_ending():
    assert romanise.kana("食べた", True) == "tabeta"
    assert romanise.kana("行って", True) == "itte"


def test_repeat_mark_and_kana_alone():
    assert romanise.kana("時々", True) == "tokidoki"
    assert kanji.to_kana("ひらがな") == "ひらがな"


def test_kana_leaves_kanji_unless_asked():
    assert romanise.kana("君の声") == "君の声"
    assert romanise.kana("君の声", True) == "kimi no koe"


def test_reading_under_a_japanese_line():
    assert _reading("赤い車で走る", True) == "akai kuruma de hashiru"
    # Kanji alone reads only when the song is Japanese; else it could be Chinese.
    assert _reading("東京", True) == "toukyou"
    assert _reading("東京", False) == ""


def test_unknown_kanji_leaves_the_line(monkeypatch):
    monkeypatch.setattr(kanji, "_table", lambda: ({}, {}, {}, 1))
    assert kanji.to_kana("君の") is None
