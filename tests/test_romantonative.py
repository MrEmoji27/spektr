"""Romanised words in their own script, for every Dakshina language.

Every line here is made up for the test. No real song lyrics are used.
"""
from __future__ import annotations

import gzip
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "android" / "app" / "src" / "main" / "python"))

from spektr_audio import lyrics  # noqa: E402
from spektr_audio import romantonative as R  # noqa: E402

DATA = Path(__file__).resolve().parent.parent / "spektr_audio" / "data"

# ── the word lists ─────────────────────────────────────────────────────────


def test_every_lexicon_loads():
    for lang in R.LANGS:
        book = R._lexicon(lang)
        assert len(book) > 10000, lang
        path = DATA / f"{lang}_latin_to_native.tsv.gz"
        assert path.stat().st_size > 0, lang
        with gzip.open(path, "rt", encoding="utf-8") as f:
            assert len(f.read().splitlines()) == len(book), lang


def test_the_tables_together_stay_under_five_megabytes():
    total = sum((DATA / f"{lang}_latin_to_native.tsv.gz").stat().st_size for lang in R.LANGS)
    assert total < 5_000_000


def test_a_common_word_per_language_converts():
    assert R.to_native("tum", "hi") == "तुम"
    assert R.to_native("amma", "bn") == "আম্মা"
    assert R.to_native("chhe", "gu") == "છે"
    assert R.to_native("amma", "kn") == "ಅಮ್ಮ"
    assert R.to_native("amma", "ml") == "അമ്മ"
    assert R.to_native("majha", "mr") == "माझा"
    assert R.to_native("amma", "pa") == "ਅੰਮਾ"
    assert R.to_native("dil", "sd") == "دل"
    assert R.to_native("amma", "si") == "අම්මා"
    assert R.to_native("amma", "ta") == "அம்மா"
    assert R.to_native("amma", "te") == "అమ్మ"
    assert R.to_native("dil", "ur") == "دِل"


# ── the rules per script ───────────────────────────────────────────────────


def test_unknown_words_go_through_the_rules_per_script():
    # Tamil has no aspirates: kh and gh are the plain letter.
    assert R.to_native("kham", "ta") == "கம"
    assert R.to_native("dhal", "ta") == "தல"
    # Bengali, Gurmukhi, Gujarati, Telugu, Kannada, Malayalam share the
    # Hindi rules shifted to their block.
    assert R.to_native("zurmari", "bn") == "জ়ুরমরী"
    assert R.to_native("prem", "pa") == "ਪ੍ਰੇਮ"
    assert R.to_native("prem", "gu") == "પ્રેમ"
    assert R.to_native("prem", "te") == "ప్రేమ్"
    assert R.to_native("prem", "kn") == "ಪ್ರೇಮ್"
    assert R.to_native("prem", "ml") == "പ്രേം"


def test_sinhala_sindhi_urdu_have_no_rules():
    # An unknown word stays in Latin where there are no letter rules.
    assert R.to_native("zurmari", "si") == "zurmari"
    assert R.to_native("zurmari", "sd") == "zurmari"
    assert R.to_native("zurmari", "ur") == "zurmari"
    # A known word still converts from the list.
    assert R.to_native("dil", "ur") == "دِل"


def test_english_stays_english_in_every_language():
    for lang in R.LANGS:
        assert R.to_native("the love, baby! 123", lang) == "the love, baby! 123", lang
        assert R.to_native("don't stop 42", lang) == "don't stop 42", lang
    assert R.to_native("tum love mein ho", "hi") == "तुम love में हो"
    assert R.to_native("", "ta") == ""
    assert R.to_native("தமிழ் வீடு", "ta") == "தமிழ் வீடு"


def test_the_hindi_wrappers_still_work():
    assert R.to_devanagari("tum") == "तुम"
    assert R.looks_hindi(["tum ghar jao, mera dil wahin hai"])
    assert not R.looks_hindi(["we were born to be wild and free tonight"])


# ── guess_language ─────────────────────────────────────────────────────────


def test_guess_on_made_up_lines_per_language():
    assert R.guess_language(["thumas venner entraa porida uruppu"]) == "ta"
    assert R.guess_language(["jinnaa bankunu natti evariki undagaa"]) == "te"
    assert R.guess_language(["vazhiye kavalam sabhaye traakk lalithu"]) == "ml"
    assert R.guess_language(["saider pongti varii shaalei hotti"]) == "bn"
    assert R.guess_language(["warag iqwanja sharirak pahinee wicchoun"]) == "pa"
    assert R.guess_language(["brunavu nodida balliya eduva manegu"]) == "kn"
    assert R.guess_language(["beejaae yaadeo vitelaa paatnna prajae"]) == "gu"
    assert R.guess_language(["majalgav falatan oleet samiitee sayneka"]) == "mr"
    assert R.guess_language(["hakmeyah jahanee haosla haabil shahada"]) == "ur"


def test_guess_hindi_urdu_tie_break_prefers_hindi():
    # These words are in Hindi and Urdu and in no other list.
    assert R.guess_language(["isharey chalkon chalaaye khadiya chheenee"]) == "hi"
    # Urdu clearly wins over a Hindi word.
    assert R.guess_language(["alnisaa witah likhary mosay mahrak haqaa isharey"]) == "ur"


def test_guess_hindi_marathi_punjabi_tie_break():
    # Shared Marathi/Hindi words: Hindi wins the close call.
    assert R.guess_language(["kadachit mangalwar mundada bagvan jagarukata"]) == "hi"
    # Marathi-only words win clearly.
    assert R.guess_language(["majalgav falatan oleet samiitee sayneka"]) == "mr"
    # Punjabi-only words win clearly.
    assert R.guess_language(["warag iqwanja sharirak pahinee wicchoun"]) == "pa"


def test_guess_says_no_for_english_and_short_lines():
    assert R.guess_language(["we were born to be wild and free tonight"]) is None
    assert R.guess_language(["i love you baby, you are my heart"]) is None
    assert R.guess_language(["tum ghar"]) is None
    assert R.guess_language([]) is None
    assert R.guess_language(None) is None
    assert R.guess_language(["ਤੁਮ ਘਰ"]) is None


# ── the wiring (android/app/src/main/python/spektr_android.py) ─────────────


def _found(lines, marks=None):
    return lyrics.Lyrics(list(lines), True, 200.0, marks or {})


def _words_with(monkeypatch, found, native=True, convert=True):
    import spektr_android as B

    monkeypatch.setattr(B._lyrics, "fetch", lambda *a, **k: found)
    words = B._Words()
    words.native = native
    words.native_letters = convert
    from spektr_audio.platform.nowplaying import Track

    song = Track("Made Up Song", "Made Up Singer", 1.0, 200.0, True, 0.0)
    words.song = song
    words.key = (song.artist, song.title, native, convert)
    words._fetch(song)
    return words


def test_the_bridge_guesses_and_converts_tamil(monkeypatch):
    latin = [(1.0, "thumas venner entraa"), (5.0, "porida uruppu meelum")]
    words = _words_with(monkeypatch, _found(latin))
    # The guessed language is Tamil, so the words come back in Tamil.
    assert words.found.lines == [
        (1.0, R.to_native("thumas venner entraa", "ta")),
        (5.0, R.to_native("porida uruppu meelum", "ta")),
    ]


def test_the_bridge_keeps_times_and_word_times(monkeypatch):
    latin = [(1.0, "thumas venner entraa"), (5.0, "porida uruppu meelum")]
    marks = {(1.0, "thumas venner entraa"): (1.0, 1.4, 1.8), (5.0, "porida uruppu meelum"): (5.0, 5.5, 6.0)}
    words = _words_with(monkeypatch, _found(latin, marks))
    assert [when for when, _t in words.found.lines] == [1.0, 5.0]
    assert words.found.synced and words.found.duration == 200.0
    text1 = R.to_native("thumas venner entraa", "ta")
    text2 = R.to_native("porida uruppu meelum", "ta")
    assert words.found.marks == {(1.0, text1): (1.0, 1.4, 1.8), (5.0, text2): (5.0, 5.5, 6.0)}


def test_the_bridge_leaves_native_text_and_english_alone(monkeypatch):
    tamil = [(1.0, "அம்மா வீடு"), (5.0, "என்ன இது")]
    already = _found(tamil)
    words = _words_with(monkeypatch, already)
    assert words.found is already

    english = [(1.0, "we were born to be wild and free tonight")]
    words = _words_with(monkeypatch, _found(english))
    assert words.found.lines == english


def test_the_bridge_migrates_the_old_setting(monkeypatch):
    import spektr_android as B

    eng = B.Engine.__new__(B.Engine)
    eng._words = B._Words()
    # An engine made before the rename carries the old stored value.
    eng._hindi_letters = "convert"
    assert eng.set_native_letters("convert") == "convert"
    assert eng._words.native_letters is True
    assert eng._native_letters == "convert"
    assert eng.set_native_letters("bogus") == "convert"
    assert eng.set_native_letters("off") == "off"
    assert eng._words.native_letters is False


def test_romanised_japanese_is_never_guessed_as_an_indian_language():
    # Made-up romaji lines: short words like no, ni, wo, ga sit in the Urdu list too.
    lines = ["kimi no koe ga kikoeru yoru ni", "watashi wa mada koko ni iru yo",
             "sora wo miagete namida ga ochiru", "ashita mo kitto hikari ga aru"]
    assert R.romaji([w for ln in lines for w in ln.split()])
    assert R.guess_language(lines) is None
    # Romanised Hindi has words ending in consonants (dil, hum, pyaar): not romaji.
    hindi = ["mera dil tera hai yaar", "hum tum ek kamre mein band", "pyaar kiya to darna kya",
             "dil se dil tak raasta"]
    assert not R.romaji([w for ln in hindi for w in ln.split()])
