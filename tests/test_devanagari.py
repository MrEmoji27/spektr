"""Romanised Hindi in Devanagari: the word list, the rules, and the Android wiring.

Every line here is made up for the test. No real song lyrics are used.
"""
from __future__ import annotations

import gzip
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "android" / "app" / "src" / "main" / "python"))

from spektr_audio import devanagari as D  # noqa: E402
from spektr_audio import lyrics  # noqa: E402

# ── the word list ──────────────────────────────────────────────────────────


def test_the_word_list_loads_and_is_small():
    book = D._lexicon()
    assert len(book) > 40000
    path = Path(__file__).resolve().parent.parent / "spektr_audio" / "data" / "hi_latin_to_native.tsv.gz"
    assert path.stat().st_size < 1_000_000
    with gzip.open(path, "rt", encoding="utf-8") as f:
        assert len(f.read().splitlines()) == len(book)


def test_common_words_come_from_the_list():
    assert D.to_devanagari("tum") == "तुम"
    assert D.to_devanagari("dil") == "दिल"
    assert D.to_devanagari("mera") == "मेरा"
    assert D.to_devanagari("zindagi") == "ज़िंदगी"
    assert D.to_devanagari("mohabbat") == "मोहब्बत"
    assert D.to_devanagari("prem") == "प्रेम"
    assert D.to_devanagari("kshama") == "क्षमा"
    assert D.to_devanagari("kitna") == "कितना"
    assert D.to_devanagari("apna") == "अपना"


def test_spelling_variants_find_the_same_word():
    # The list writes long vowels long; lyrics often write them short.
    assert D.to_devanagari("kahaan") == "कहाँ"
    assert D.to_devanagari("kuchh") == "कुछ"
    assert D.to_devanagari("kuch") == "कुछ"


# ── the rules, for words the list does not have ────────────────────────────


def test_an_unknown_word_goes_through_the_rules():
    assert D._lookup("zurmari") is None
    assert D.to_devanagari("zurmari") == "ज़ुरमरी"
    assert D.to_devanagari("zurmari band hai") == "ज़ुरमरी बंद है"


def test_the_rules_themselves():
    # A verb ending in -aun is aa + u + a nasal, not the diphthong.
    assert D._lookup("lagaun") is None
    assert D.to_devanagari("lagaun") == "लगाऊँ"
    # A noun ending in -aun keeps the diphthong.
    assert D.to_devanagari("kaun") == "कौन"
    # A doubled consonant is a conjunct, a final vowel is long.
    assert D.to_devanagari("sambhal") == "संभल"


# ── what passes through ────────────────────────────────────────────────────


def test_english_punctuation_and_numbers_stay_as_they_are():
    assert D.to_devanagari("the love, baby! 123") == "the love, baby! 123"
    assert D.to_devanagari("tum love mein ho") == "तुम love में हो"
    assert D.to_devanagari("don't stop 42") == "don't stop 42"
    assert D.to_devanagari("") == ""


def test_devanagari_stays_as_it_is():
    assert D.to_devanagari("तुम घर") == "तुम घर"
    assert D.to_devanagari("तुम love घर") == "तुम love घर"


# ── looks_hindi ────────────────────────────────────────────────────────────


def test_looks_hindi_says_so_for_made_up_hindi_lines():
    assert D.looks_hindi(["tum ghar jao, mera dil wahin hai"])
    assert D.looks_hindi(["chandni raat mein hum tum, kya hua"])
    assert D.looks_hindi("tum ghar jao")


def test_looks_hindi_says_no_for_english_and_short_lines():
    assert not D.looks_hindi(["we were born to be wild and free tonight"])
    assert not D.looks_hindi(["i love you baby, you are my heart"])
    assert not D.looks_hindi(["tum ghar"])
    assert not D.looks_hindi([])
    assert not D.looks_hindi(None)
    assert not D.looks_hindi(["तुम घर जाओ"])


# ── the wiring (android/app/src/main/python/spektr_android.py) ─────────────

LATIN = [(1.0, "tum ghar jao"), (5.0, "mera dil wahin hai")]
DEVA = [(1.0, "तुम घर जाओ"), (5.0, "मेरा दिल वहीं है")]


def _found(lines, marks=None):
    return lyrics.Lyrics(list(lines), True, 200.0, marks or {})


def _words_with(monkeypatch, found, native=True, hindi=True):
    import spektr_android as B

    monkeypatch.setattr(B._lyrics, "fetch", lambda *a, **k: found)
    words = B._Words()
    words.native = native
    words.native_letters = hindi
    from spektr_audio.platform.nowplaying import Track

    song = Track("Made Up Song", "Made Up Singer", 1.0, 200.0, True, 0.0)
    words.song = song
    words.key = (song.artist, song.title, native, hindi)
    words._fetch(song)
    return words


def test_the_wiring_converts_only_when_on_and_native(monkeypatch):
    words = _words_with(monkeypatch, _found(LATIN), native=True, hindi=True)
    assert words.found.lines == DEVA
    assert words.state == "ready"

    words = _words_with(monkeypatch, _found(LATIN), native=True, hindi=False)
    assert words.found.lines == LATIN

    words = _words_with(monkeypatch, _found(LATIN), native=False, hindi=True)
    assert words.found.lines == LATIN


def test_the_wiring_keeps_times_and_word_times(monkeypatch):
    marks = {(1.0, "tum ghar jao"): (1.0, 1.4, 1.8), (5.0, "mera dil wahin hai"): (5.0, 5.5, 6.0, 6.5)}
    words = _words_with(monkeypatch, _found(LATIN, marks), native=True, hindi=True)
    assert [when for when, _t in words.found.lines] == [1.0, 5.0]
    assert words.found.synced and words.found.duration == 200.0
    assert words.found.marks == {
        (1.0, "तुम घर जाओ"): (1.0, 1.4, 1.8),
        (5.0, "मेरा दिल वहीं है"): (5.0, 5.5, 6.0, 6.5),
    }


def test_the_wiring_leaves_english_and_devanagari_alone(monkeypatch):
    english = [(1.0, "we were born to be wild and free tonight")]
    words = _words_with(monkeypatch, _found(english), native=True, hindi=True)
    assert words.found.lines == english

    already = _found(DEVA)
    words = _words_with(monkeypatch, already, native=True, hindi=True)
    assert words.found is already


def test_the_bridge_setter(monkeypatch):
    import spektr_android as B

    eng = B.Engine.__new__(B.Engine)
    eng._words = B._Words()
    eng._native_letters = "off"
    assert eng.set_native_letters("convert") == "convert"
    assert eng._words.native_letters is True
    assert eng.set_native_letters("bogus") == "convert"
    assert eng.set_native_letters("off") == "off"
    assert eng._words.native_letters is False
    # The old name still works and migrates the stored value.
    eng._hindi_letters = "convert"
    eng._words = B._Words()
    assert eng.set_hindi_letters("off") == "off"
    assert eng._words.hindi_letters is False
    assert eng._hindi_letters == "off"
