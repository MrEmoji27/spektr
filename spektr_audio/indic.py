"""The Indian scripts in Latin letters: Hindi as Hinglish, and the rest the same way.

Every Indian script sits in its own 128-code-point block, laid out the same way as Devanagari
(that is how Unicode took them from ISCII). So a letter in any block is mapped to its Devanagari
twin and read by one set of rules; the script only decides a few habits (see ``_STYLE``).
"""
from __future__ import annotations

import re
import unicodedata

_CONSONANT = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "ng",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "ny",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "ळ": "l", "व": "v",
    "श": "sh", "ष": "sh", "स": "s", "ह": "h",
    "ऩ": "n", "ऱ": "r", "ऴ": "zh",                    # Tamil and Malayalam letters
    "": "gy",                                    # ज्ञ, joined by _prepare
}
#: A dot under the letter: the sounds borrowed from Persian and English.
_NUKTA = {"क": "q", "ख": "kh", "ग": "gh", "ज": "z", "ड": "r", "ढ": "rh", "फ": "f", "य": "y"}
_INDEPENDENT = {
    "अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo", "ऋ": "ri",
    "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au", "ऑ": "o", "ऍ": "e", "ऎ": "e", "ऒ": "o",
}
_MATRA = {
    "ा": "aa", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo", "ृ": "ri", "े": "e", "ै": "ai",
    "ो": "o", "ौ": "au", "ॉ": "o", "ॅ": "e", "ॆ": "e", "ॊ": "o",
}
_VIRAMA, _NUKTA_MARK = "्", "़"
_NASAL = "ंँ"                                          # anusvara and chandrabindu
_VISARGA = "ः"
#: Every block puts its ten digits at the same place, so one table covers them all.
_DIGITS = {start + 0x66 + d: str(d) for start in range(0x0900, 0x0D80, 0x80) for d in range(10)}
_LABIAL = ("p", "b", "m")

#: Gurmukhi's own marks: the tippi is a nasal, the addak doubles the next consonant.
_TIPPI, _ADDAK = "ੰ", "ੱ"
#: Malayalam's final consonants, written as one letter.
_CHILLU = {"ൺ": "n", "ൻ": "n", "ർ": "r", "ൽ": "l", "ൾ": "l", "ൿ": "k"}

#: The blocks, by start. Same layout in each, so a code point is its offset from the start.
_BLOCKS = {
    0x0900: "devanagari", 0x0980: "bengali", 0x0A00: "gurmukhi", 0x0A80: "gujarati",
    0x0B00: "odia", 0x0B80: "tamil", 0x0C00: "telugu", 0x0C80: "kannada", 0x0D00: "malayalam",
}
_FIRST, _LAST = 0x0900, 0x0D7F
_RUN = re.compile("[ऀ-ൿ‌‍]+")

#: The habits that differ: whether a final a goes silent (Hindi, Punjabi, Gujarati, Bengali, Odia:
#: yes; the four southern languages say it), what the inherent vowel is written as, and the nasal.
_STYLE = {
    "devanagari": {"drop": True, "inherent": "a", "nasal": "n"},
    "gurmukhi": {"drop": True, "inherent": "a", "nasal": "n"},
    "gujarati": {"drop": True, "inherent": "a", "nasal": "n"},
    "bengali": {"drop": True, "inherent": "o", "nasal": "ng"},
    "odia": {"drop": True, "inherent": "o", "nasal": "n"},
    "tamil": {"drop": False, "inherent": "a", "nasal": "m"},
    "telugu": {"drop": False, "inherent": "a", "nasal": "m"},
    "kannada": {"drop": False, "inherent": "a", "nasal": "m"},
    "malayalam": {"drop": False, "inherent": "a", "nasal": "m"},
}

#: A long vowel at the end of a word, with no nasal after it, is written short: mera, meri, tu.
_FINAL_SHORT = {"aa": "a", "ee": "i", "oo": "u"}
#: With a nasal after it: kahaan, nahin, hoon, mein, hain.
_FINAL_NASAL = {"aa": "aan", "ee": "in", "oo": "oon", "e": "ein", "ai": "ain", "o": "on",
                "i": "in", "u": "un", "au": "aun", "a": "an"}

#: The few Hindi words everyone spells differently from how the rule would.
_SPELT = {"हम": "hum", "यह": "yeh", "वह": "woh", "वो": "woh"}


class _Tok:
    """One syllable: a consonant with its vowel, or a vowel on its own."""

    __slots__ = ("double", "kind", "nasal", "roman", "tail", "vowel")

    def __init__(self, roman: str, vowel: str, kind: str):
        self.roman = roman      # the consonant, "" for a lone vowel
        self.vowel = vowel      # what is written after it
        self.kind = kind        # "inherent" (the a it carries), "virama" (none), or "marked"
        self.nasal = False
        self.double = False     # a Gurmukhi addak: say it twice
        self.tail = ""          # an h from a visarga


def _script_of(run: str) -> str:
    for ch in run:
        cp = ord(ch)
        if _FIRST <= cp <= _LAST:
            return _BLOCKS[cp & ~0x7F]
    return "devanagari"


def _prepare(run: str) -> str:
    """The run as Devanagari, with the marks that have no Devanagari twin dealt with."""
    out: list[str] = []
    for ch in unicodedata.normalize("NFC", run):
        cp = ord(ch)
        if ch == _TIPPI:
            out.append("ं")
        elif ch == _ADDAK:
            out.append("")
        elif ch in _CHILLU:
            out.append("" + _CHILLU[ch])
        elif _FIRST <= cp <= _LAST:
            out.append(chr(_FIRST + (cp & 0x7F)))
        else:
            out.append(ch)
    text = "".join(out)
    return text.replace("ज्ञ", "").replace("‌", "").replace("‍", "")


def _tokens(run: str) -> list[_Tok]:
    out: list[_Tok] = []
    i, n = 0, len(run)
    double = False
    while i < n:
        ch = run[i]
        i += 1
        if ch in _CONSONANT:
            roman = _CONSONANT[ch]
            if i < n and run[i] == _NUKTA_MARK:
                roman = _NUKTA.get(ch, roman)
                i += 1
            tok = _Tok(roman, "", "inherent")
            tok.double, double = double, False
            if i < n and run[i] in _MATRA:
                tok.vowel, tok.kind = _MATRA[run[i]], "marked"
                i += 1
            elif i < n and run[i] == _VIRAMA:
                tok.kind = "virama"
                i += 1
            out.append(tok)
        elif ch in _INDEPENDENT:
            out.append(_Tok("", _INDEPENDENT[ch], "marked"))
        elif ch in _NASAL and out:
            out[-1].nasal = True
        elif ch == _VISARGA and out:
            out[-1].tail = "h"
        elif ch == "":
            double = True
        elif ch == "" and i < n:
            out.append(_Tok(run[i], "", "virama"))
            i += 1
    return out


def _has_vowel(tok: _Tok, keep: bool) -> bool:
    return tok.kind == "marked" or (tok.kind == "inherent" and keep)


def _keep_schwa(toks: list[_Tok], drop: bool) -> list[bool]:
    """Which consonants say their a. Hindi drops it at the end of a word, and in the
    middle of one when the syllable before has a vowel and the one after has one
    that is said (kitna, not kitana; but zindagi, because a nasal holds it)."""
    n = len(toks)
    keep = [True] * n
    if not drop:
        return keep
    for i in range(n - 1, 0, -1):
        tok = toks[i]
        if tok.kind != "inherent":
            continue
        if i == n - 1:
            keep[i] = False
            continue
        prev, nxt = toks[i - 1], toks[i + 1]
        deletable = (
            prev.kind != "virama" and not prev.nasal and not tok.nasal
            and _has_vowel(nxt, keep[i + 1])
        )
        keep[i] = not deletable
    return keep


def _word(run: str, style: dict) -> str:
    if run in _SPELT:
        return _SPELT[run]
    toks = _tokens(run)
    if not toks:
        return ""
    keep = _keep_schwa(toks, style["drop"]) if len(toks) > 1 else [True]
    out: list[str] = []
    last = len(toks) - 1
    for i, tok in enumerate(toks):
        vowel = tok.vowel
        if tok.kind == "inherent":
            vowel = style["inherent"] if keep[i] else ""
        nasal = ""
        if tok.nasal:
            ahead = toks[i + 1].roman if i < last else ""
            nasal = "m" if ahead.startswith(_LABIAL) and i < last else style["nasal"]
            if ahead.startswith(nasal):
                nasal = ""
        if i == last and tok.kind == "marked":
            if tok.nasal:
                vowel, nasal = _FINAL_NASAL.get(vowel, vowel + style["nasal"]), ""
            else:
                vowel = _FINAL_SHORT.get(vowel, vowel)
        glide = "y" if (not tok.roman and vowel[:1] in "ei" and out and out[-1][-1:] in "ai") else ""
        roman = tok.roman[:1] + tok.roman if tok.double else tok.roman
        out.append(glide + roman + vowel + nasal + (tok.tail if i == last else ""))
    return "".join(out)


def _run(text: str) -> str:
    style = _STYLE[_script_of(text)]
    return _word(_prepare(text), style)


def transliterate(text: str) -> str:
    """The Indian scripts in ``text`` as Latin letters; everything else is left as it is.

    A line that starts in an Indian script starts with a capital, like the Latin lines around it.
    """
    if not text:
        return ""
    text = text.translate(_DIGITS).replace("।", ".").replace("॥", ".").replace("ॐ", "om ")
    out = _RUN.sub(lambda m: _run(m.group()), text)
    first = next((i for i, c in enumerate(text) if c.isalpha()), None)
    if first is not None and _FIRST <= ord(text[first]) <= _LAST:
        j = next((i for i, c in enumerate(out) if c.isalpha()), None)
        if j is not None:
            out = out[:j] + out[j].upper() + out[j + 1:]
    return out


def has_indic(text: str) -> bool:
    return bool(_RUN.search(text or ""))
