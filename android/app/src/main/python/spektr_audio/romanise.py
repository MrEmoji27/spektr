"""Other scripts in Latin letters: Cyrillic, Greek, Korean and Japanese kana.

The Indian scripts have their own module (:mod:`indic`). What is not here, and why:
Chinese characters and Japanese kanji need a dictionary to be read, and Arabic, Hebrew and
Thai leave their vowels out, so none of them can be romanised by rules. They stay as they are.
"""
from __future__ import annotations

import re
import unicodedata

from . import indic

# ── Cyrillic: Russian first, with the Ukrainian and Serbian letters ──────────

_CYRILLIC = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo", "ж": "zh", "з": "z",
    "и": "i", "й": "y", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r",
    "с": "s", "т": "t", "у": "u", "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh",
    "щ": "shch", "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
    "і": "i", "ї": "yi", "є": "ye", "ґ": "g",
    "ђ": "dj", "ј": "j", "љ": "lj", "њ": "nj", "ћ": "c", "џ": "dz", "ѓ": "gj", "ќ": "kj", "ѕ": "dz",
}

# ── Greek ────────────────────────────────────────────────────────────────────

_GREEK = {
    "α": "a", "β": "v", "γ": "g", "δ": "d", "ε": "e", "ζ": "z", "η": "i", "θ": "th", "ι": "i",
    "κ": "k", "λ": "l", "μ": "m", "ν": "n", "ξ": "x", "ο": "o", "π": "p", "ρ": "r", "σ": "s",
    "ς": "s", "τ": "t", "υ": "y", "φ": "f", "χ": "ch", "ψ": "ps", "ω": "o",
}
_GREEK_PAIRS = {"αι": "ai", "ει": "ei", "οι": "oi", "ου": "ou", "υι": "yi", "γγ": "ng", "γκ": "gk"}


def _cased(roman: str, upper: bool, next_upper: bool = False) -> str:
    """The Latin spelling of one letter, in the case of the letter it stands for."""
    if not upper or not roman:
        return roman
    return roman.upper() if next_upper and len(roman) > 1 else roman[0].upper() + roman[1:]


def cyrillic(text: str) -> str:
    out = []
    for i, ch in enumerate(text):
        roman = _CYRILLIC.get(ch.lower())
        if roman is None:
            out.append(ch)
            continue
        nxt = text[i + 1] if i + 1 < len(text) else ""
        out.append(_cased(roman, ch.isupper(), nxt.isupper()))
    return "".join(out)


def greek(text: str) -> str:
    text = "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c))
    out, i = [], 0
    while i < len(text):
        ch = text[i]
        pair = text[i:i + 2].lower()
        if pair in _GREEK_PAIRS:
            out.append(_cased(_GREEK_PAIRS[pair], ch.isupper()))
            i += 2
            continue
        roman = _GREEK.get(ch.lower())
        out.append(ch if roman is None else _cased(roman, ch.isupper()))
        i += 1
    return "".join(out)


# ── Korean: the Revised Romanization, syllable by syllable ──────────────────

_INITIAL = ["g", "kk", "n", "d", "tt", "r", "m", "b", "pp", "s", "ss", "", "j", "jj", "ch", "k", "t", "p", "h"]
_VOWEL = ["a", "ae", "ya", "yae", "eo", "e", "yeo", "ye", "o", "wa", "wae", "oe", "yo", "u", "wo",
          "we", "wi", "yu", "eu", "ui", "i"]
#: A final consonant said as a final (before a pause or another consonant).
_FINAL = ["", "k", "k", "k", "n", "n", "n", "t", "l", "k", "m", "l", "l", "l", "p", "l", "m", "p",
          "p", "t", "t", "ng", "t", "t", "k", "t", "p", "t"]
#: What a final consonant becomes when it moves to a following vowel: (stays, moves).
_LIAISON = {
    1: ("", "g"), 2: ("", "kk"), 3: ("k", "s"), 4: ("", "n"), 5: ("n", "j"), 6: ("n", ""),
    7: ("", "d"), 8: ("", "r"), 9: ("l", "g"), 10: ("l", "m"), 11: ("l", "b"), 12: ("l", "s"),
    13: ("l", "t"), 14: ("l", "p"), 15: ("", "r"), 16: ("", "m"), 17: ("", "b"), 18: ("p", "s"),
    19: ("", "s"), 20: ("", "ss"), 21: ("ng", ""), 22: ("", "j"), 23: ("", "ch"), 24: ("", "k"),
    25: ("", "t"), 26: ("", "p"), 27: ("", ""),
}
_HANGUL = re.compile("[가-힣]+")
#: A final k, t or p before n or m is said through the nose: 감사합니다 is gamsahamnida.
_NASALISE = {"k": "ng", "t": "n", "p": "m"}


def _syllable(cp: int) -> tuple[int, int, int]:
    n = cp - 0xAC00
    return n // 588, (n % 588) // 28, n % 28


def _hangul_run(run: str) -> str:
    parts = [_syllable(ord(c)) for c in run]
    out: list[str] = []
    carry = ""
    for i, (lead, vowel, final) in enumerate(parts):
        initial = "l" if lead == -1 else (carry if (lead == 11 and carry) else _INITIAL[lead])
        carry = ""
        tail = _FINAL[final]
        nxt = parts[i + 1] if i + 1 < len(parts) else None
        if final and nxt is not None and nxt[0] == 11 and final in _LIAISON and final != 21:
            tail, carry = _LIAISON[final]
        if nxt is not None and nxt[0] == 2 and tail == "l":
            parts[i + 1] = (-1, nxt[1], nxt[2])
        if nxt is not None and nxt[0] != -1 and tail in _NASALISE and _INITIAL[nxt[0]] in ("n", "m"):
            tail = _NASALISE[tail]
        if nxt is not None and (nxt[0] != -1 and _INITIAL[nxt[0]] == "r") and tail in ("l", "n"):
            tail = "l"
            parts[i + 1] = (-1, nxt[1], nxt[2])
        out.append(initial + _VOWEL[vowel] + tail)
    return "".join(out)


def hangul(text: str) -> str:
    return _HANGUL.sub(lambda m: _hangul_run(m.group()), unicodedata.normalize("NFC", text))


# ── Japanese kana: Hepburn ───────────────────────────────────────────────────

_KANA = {
    "あ": "a", "い": "i", "う": "u", "え": "e", "お": "o",
    "か": "ka", "き": "ki", "く": "ku", "け": "ke", "こ": "ko",
    "さ": "sa", "し": "shi", "す": "su", "せ": "se", "そ": "so",
    "た": "ta", "ち": "chi", "つ": "tsu", "て": "te", "と": "to",
    "な": "na", "に": "ni", "ぬ": "nu", "ね": "ne", "の": "no",
    "は": "ha", "ひ": "hi", "ふ": "fu", "へ": "he", "ほ": "ho",
    "ま": "ma", "み": "mi", "む": "mu", "め": "me", "も": "mo",
    "や": "ya", "ゆ": "yu", "よ": "yo",
    "ら": "ra", "り": "ri", "る": "ru", "れ": "re", "ろ": "ro",
    "わ": "wa", "ゐ": "i", "ゑ": "e", "を": "o",
    "が": "ga", "ぎ": "gi", "ぐ": "gu", "げ": "ge", "ご": "go",
    "ざ": "za", "じ": "ji", "ず": "zu", "ぜ": "ze", "ぞ": "zo",
    "だ": "da", "ぢ": "ji", "づ": "zu", "で": "de", "ど": "do",
    "ば": "ba", "び": "bi", "ぶ": "bu", "べ": "be", "ぼ": "bo",
    "ぱ": "pa", "ぴ": "pi", "ぷ": "pu", "ぺ": "pe", "ぽ": "po",
    "ゔ": "vu", "ぁ": "a", "ぃ": "i", "ぅ": "u", "ぇ": "e", "ぉ": "o",
}
_SMALL = {"ゃ": "ya", "ゅ": "yu", "ょ": "yo"}
#: A letter and a small one: きゃ is kya, ふぁ is fa.
_PAIRS = {
    "きゃ": "kya", "きゅ": "kyu", "きょ": "kyo", "しゃ": "sha", "しゅ": "shu", "しょ": "sho",
    "ちゃ": "cha", "ちゅ": "chu", "ちょ": "cho", "にゃ": "nya", "にゅ": "nyu", "にょ": "nyo",
    "ひゃ": "hya", "ひゅ": "hyu", "ひょ": "hyo", "みゃ": "mya", "みゅ": "myu", "みょ": "myo",
    "りゃ": "rya", "りゅ": "ryu", "りょ": "ryo", "ぎゃ": "gya", "ぎゅ": "gyu", "ぎょ": "gyo",
    "じゃ": "ja", "じゅ": "ju", "じょ": "jo", "びゃ": "bya", "びゅ": "byu", "びょ": "byo",
    "ぴゃ": "pya", "ぴゅ": "pyu", "ぴょ": "pyo", "ぢゃ": "ja", "ぢゅ": "ju", "ぢょ": "jo",
    "ふぁ": "fa", "ふぃ": "fi", "ふぇ": "fe", "ふぉ": "fo", "てぃ": "ti", "でぃ": "di", "でゅ": "dyu",
    "うぃ": "wi", "うぇ": "we", "うぉ": "wo", "しぇ": "she", "じぇ": "je", "ちぇ": "che",
    "つぁ": "tsa", "ゔぁ": "va", "ゔぃ": "vi", "ゔぇ": "ve", "ゔぉ": "vo", "いぇ": "ye",
}
#: Whole words where a particle's sound is the exception.
_WORDS = {"こんにちは": "konnichiwa", "こんばんは": "konbanwa"}
_LONG, _TSU = "ー", "っ"
_KATAKANA = re.compile("[ァ-ヶ]")
_HAN = re.compile("[㐀-䶿一-鿿豈-﫿]")
_KANA_RUN = re.compile("[ぁ-ゖァ-ヶー]+")


def _to_hiragana(text: str) -> str:
    return _KATAKANA.sub(lambda m: chr(ord(m.group()) - 0x60), text)


def _kana_run(run: str, alone: bool) -> str:
    run = _to_hiragana(run)
    if run in _WORDS:
        return _WORDS[run]
    if alone and run in ("は", "へ"):
        return {"は": "wa", "へ": "e"}[run]
    out: list[str] = []
    i, n = 0, len(run)
    double = False
    while i < n:
        ch = run[i]
        if ch == _TSU:
            double = True
            i += 1
            continue
        if ch == _LONG:
            prev = next((c for c in reversed("".join(out)) if c in "aiueo"), "")
            out.append(prev)
            i += 1
            continue
        if ch == "ん":
            nxt = run[i + 1] if i + 1 < n else ""
            roman = "n'" if nxt and (_KANA.get(nxt, "")[:1] in "aiueoy" or nxt in _SMALL) else "n"
            i += 1
        elif run[i:i + 2] in _PAIRS:
            roman, i = _PAIRS[run[i:i + 2]], i + 2
        elif i + 1 < n and run[i + 1] in _SMALL and ch in _KANA:
            base = _KANA[ch]
            roman = (base[:-1] if base.endswith("i") and len(base) > 1 else base) + _SMALL[run[i + 1]][-2:] \
                if base[:-1] in ("sh", "ch", "j") else base[:-1] + _SMALL[run[i + 1]]
            i += 2
        elif ch in _KANA:
            roman, i = _KANA[ch], i + 1
        else:
            roman, i = ch, i + 1
        if double and roman:
            roman = ("t" + roman) if roman.startswith("ch") else roman[0] + roman
            double = False
        out.append(roman)
    return "".join(out)


def kana(text: str, kanji: bool = False) -> str:
    """Hiragana and katakana as Hepburn romaji. A line with kanji is left whole, unless ``kanji``
    asks for them to be read too (:mod:`kanji`); one it cannot read is still left whole."""
    if _HAN.search(text):
        if not kanji:
            return text
        from . import kanji as _kanji
        read = _kanji.to_kana(text)
        if read is None:
            return text
        text = read
    parts = []
    last = 0
    for m in _KANA_RUN.finditer(text):
        before = text[m.start() - 1] if m.start() else " "
        after = text[m.end()] if m.end() < len(text) else " "
        parts.append(text[last:m.start()])
        parts.append(_kana_run(m.group(), before == " " and after == " "))
        last = m.end()
    parts.append(text[last:])
    return "".join(parts)


# ── the lot ─────────────────────────────────────────────────────────────────

_CYRILLIC_RUN = re.compile("[Ѐ-ӿ]")
_GREEK_RUN = re.compile("[Ͱ-Ͽἀ-῿]")
_HANGUL_ANY = re.compile("[ᄀ-ᇿ㄰-㆏가-힯]")
_KANA_ANY = re.compile("[ぁ-ゖァ-ヶ]")


def has_kana(text: str) -> bool:
    return bool(_KANA_ANY.search(text or ""))


def to_latin(text: str, native: bool = True, kanji: bool = False) -> str:
    """``text`` with its scripts written in Latin letters.

    The Indian scripts always are, because they cannot be drawn as they are. With ``native``
    off, Cyrillic, Greek, Korean and Japanese kana are too, and with ``kanji`` also a Japanese
    line's kanji (a line with kana in it; kanji alone could be Chinese).
    """
    if not text:
        return ""
    if indic.has_indic(text):
        text = indic.transliterate(text)
    if native:
        return text
    if _CYRILLIC_RUN.search(text):
        text = cyrillic(text)
    if _GREEK_RUN.search(text):
        text = greek(text)
    if _HANGUL_ANY.search(text):
        text = hangul(text)
    if _KANA_ANY.search(text):
        text = kana(text, kanji)
    return text
