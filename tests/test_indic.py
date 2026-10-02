"""Devanagari to Hinglish: Hindi as people type it in Latin letters."""
from __future__ import annotations

import random

import pytest

from spektr_audio import indic as H
from spektr_audio import lyrictext as L

WORDS = {
    # the rule at work: a final a is not said, a middle one often is not
    "तुम": "tum", "दिल": "dil", "सब": "sab", "अब": "ab", "समझ": "samajh", "समझना": "samajhna",
    "कितना": "kitna", "अपना": "apna", "सपना": "sapna", "रहना": "rahna", "जानता": "jaanta",
    "ज़िंदगी": "zindagi", "मोहब्बत": "mohabbat", "पत्थर": "patthar", "संभल": "sambhal",
    "समय": "samay", "कभी": "kabhi", "किसी": "kisi", "हमेशा": "hamesha", "दुनिया": "duniya",
    # long vowels: aa, ee, oo inside a word, a, i, u at the end
    "साथ": "saath", "आज": "aaj", "प्यार": "pyaar", "बारिश": "baarish", "मेरा": "mera", "मेरी": "meri",
    "तेरे": "tere", "तू": "tu", "भी": "bhi", "कहानी": "kahaani", "तुम्हारे": "tumhaare",
    # nasals
    "हूँ": "hoon", "हैं": "hain", "में": "mein", "नहीं": "nahin", "यहाँ": "yahaan", "कहाँ": "kahaan",
    "मैंने": "maine", "आँखें": "aankhein", "बातों": "baaton", "क्यों": "kyon", "कौन": "kaun",
    # conjuncts, dots under letters
    "क्या": "kya", "ज्ञान": "gyaan", "ख़ुशी": "khushi", "फ़िक्र": "fikr", "वक़्त": "vaqt", "इश्क़": "ishq",
    "ज़रा": "zara", "क्षमा": "ksham" + "a", "मंज़िल": "manzil",
    # vowels on their own
    "और": "aur", "एक": "ek", "ये": "ye", "ऐसे": "aise", "उम्र": "umr", "बताए": "bataaye",
    # the few words spelt by habit
    "हम": "hum", "यह": "yeh", "वह": "woh", "वो": "woh",
}


@pytest.mark.parametrize("hindi, hinglish", sorted(WORDS.items()))
def test_a_word_comes_out_the_way_it_is_typed(hindi, hinglish):
    assert H.transliterate(hindi).lower() == hinglish


def test_a_whole_line_keeps_its_spaces_and_punctuation_and_starts_with_a_capital():
    assert H.transliterate("तुम ही हो, अब तुम ही हो") == "Tum hi ho, ab tum hi ho"
    assert H.transliterate("क्या हुआ तेरा वादा?") == "Kya hua tera vaada?"
    assert H.transliterate("ज़िंदगी अब तुम ही हो।") == "Zindagi ab tum hi ho."
    assert H.transliterate("कौन तुझे यूँ प्यार करेगा") == "Kaun tujhe yoon pyaar karega"


def test_the_real_lines_that_started_this():
    # from the lyrics LRCLIB returns for Kesariya, Ae Dil Hai Mushkil and Kaun Tujhe
    assert H.transliterate("कैसे तुझसे दिल ना लगाए कोई?") == "Kaise tujhse dil na lagaaye koi?"
    assert H.transliterate("तेरे बिना गुज़ारा ऐ दिल, है मुश्किल") == "Tere bina guzaara ai dil, hai mushkil"
    assert H.transliterate("मैं हर रोज़ गुज़रती हूँ") == "Main har roz guzarti hoon"


def test_digits_and_the_danda_and_om():
    assert H.transliterate("१२३") == "123"
    assert H.transliterate("हाँ। हाँ॥") == "Haan. haan."
    assert "om" in H.transliterate("ॐ").lower()


def test_latin_and_mixed_text_is_left_alone_around_the_hindi():
    assert H.transliterate("Hello, world") == "Hello, world"
    assert H.transliterate("I love तुम 123") == "I love tum 123"
    assert H.transliterate("") == "" and H.transliterate(None) == ""


def test_the_line_only_gets_a_capital_when_it_began_in_devanagari():
    assert H.transliterate("hello तुम") == "hello tum"
    assert H.transliterate("तुम hello") == "Tum hello"


def test_a_visarga_is_an_h_and_a_chandrabindu_a_nasal():
    assert H.transliterate("दुःख") == "Dukh"
    assert H.transliterate("साँस").lower() == "saans"


def test_has_devanagari_says_so():
    assert H.has_indic("मेरा नाम") and H.has_indic("x तुम y")
    assert not H.has_indic("hello") and not H.has_indic("") and not H.has_indic(None)


# ── whatever comes in, only Latin letters come out, and it never raises ─────

def test_random_devanagari_never_raises_and_comes_out_in_ascii_letters():
    rng = random.Random(5)
    pool = [chr(c) for c in range(0x0900, 0x0980)] + [" ", ",", "a", "‍", "‌"]
    for _ in range(3000):
        text = "".join(rng.choice(pool) for _ in range(rng.randrange(0, 25)))
        out = H.transliterate(text)
        assert not any("ऀ" <= c <= "ॿ" for c in out), (text, out)
        assert out == out.encode("ascii", "ignore").decode() or any(c in text for c in "‌‍")


def test_a_lone_mark_and_a_lone_virama_are_harmless():
    for text in ("ं", "ँ", "ः", "्", "़", "ा", "ि", "क्", "्क"):
        H.transliterate(text)


# ── in the lyric engine ─────────────────────────────────────────────────────

def test_normalise_writes_hindi_in_latin_letters():
    assert L.normalise("तुम ही हो   अब") == "Tum hi ho ab"
    assert L.width(L.normalise("तुम ही हो")) == len("Tum hi ho")


def test_hindi_is_drawable_but_thai_and_arabic_are_not():
    assert L.classify("तुम ही हो") is L.Script.INDIC
    assert L.undrawable(["तुम ही हो"] * 4) is None
    assert L.undrawable(["สวัสดีชาวโลก"]) == L.UNDRAWABLE
    assert L.undrawable(["مرحبا بالعالم"]) == L.UNDRAWABLE
    assert L.undrawable(["तुम ही हो", "สวัสดีชาวโลกสวัสดีชาวโลก"]) == L.UNDRAWABLE


def test_wrapping_works_on_the_hinglish():
    text = L.normalise("मुझको इतना बताए कोई कैसे तुझसे दिल ना लगाए कोई")
    assert text == "Mujhko itna bataaye koi kaise tujhse dil na lagaaye koi"
    rows = L.wrap(text, 16, 4)
    assert all(L.width(r) <= 16 for r in rows) and " ".join(rows) == text


def test_a_glide_goes_between_a_and_i_and_a_vowel_but_not_after_o():
    assert H.transliterate("कोई").lower() == "koi" and H.transliterate("हुई").lower() == "hui"
    assert H.transliterate("लिए").lower() == "liye" and H.transliterate("किए").lower() == "kiye"
