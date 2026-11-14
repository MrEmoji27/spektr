"""Romanised lyrics in their own script, for every Dakshina language."""
from __future__ import annotations

import gzip
import re
import unicodedata
from array import array
from functools import lru_cache
from pathlib import Path

#: The languages with a word list, as Dakshina codes. ``or`` (Odia) has
#: the letter rules but no list, and is not guessed.
LANGS = ("bn", "gu", "hi", "kn", "ml", "mr", "pa", "sd", "si", "ta", "te", "ur")

#: The word lists beside this module's package (see data/README.md).
_DATA = Path(__file__).resolve().parent / "data"

#: Where each script sits. Devanagari first: the rules are written in
#: Devanagari and shifted to the target block. Hindi and Marathi share
#: Devanagari. Sindhi and Urdu are Arabic, Sinhala is its own layout:
#: those three have no rules, only the word list.
_BLOCKS = {
    "hi": 0x0900, "mr": 0x0900,
    "bn": 0x0980, "pa": 0x0A00, "gu": 0x0A80, "or": 0x0B00,
    "ta": 0x0B80, "te": 0x0C00, "kn": 0x0C80, "ml": 0x0D00,
}

#: Languages whose unknown words go through the letter rules.
_RULE_LANGS = frozenset({"hi", "mr", "bn", "pa", "gu", "or", "ta", "te", "kn", "ml"})

#: Order for exact ties in guessing: Hindi first (the shared words of
#: Hindi, Marathi, Punjabi and Urdu are mostly Hindi's), then the order
#: a reader would expect. A tie is not a win.
_GUESS_ORDER = ("hi", "mr", "pa", "ur", "bn", "gu", "kn", "ml", "ta", "te", "sd", "si")

_WORD = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")

#: English words lyrics mix in, kept in Latin letters as they are.
#: Only words that are clearly English: a word that is also a word in
#: the song's language in Latin letters (``hi``, ``do``, ``to``,
#: ``na``, ``us``...) is not here, or a line would keep it in Latin.
_ENGLISH = frozenset(
    """
    a about above after again against all also always am an and another any as at
    away baby back bad beautiful been before being below between both but by
    born called can cannot come could crazy cry cried dance dancing dark darkness
    dear did die died does done down dream each early either else enough even
    ever every face fall fell feel feeling feel felt fine first for forever
    forget forgot free from friend friends get girl give gave glad go good
    goodbye got gonna gotta great had hair hand happy has have heart hello her
    here hers hey high him his home honey how however i if into it its itself
    just keep kept kiss know knew lady laugh laughed lay leave left less let
    lets life light like liked listen little live lived long look looked love
    lowly made make many may maybe me mean meant meet met might miss missed
    money more morning most mother mouth much music must my name need never
    new next night no nobody not nothing now of off oh ocean oh okay old on
    once one only or other our ours out over own party pay paid pearl people
    place please pretty put really ready real remember right repeat run ran sad said
    same say saw school see seem sell sent she setting should show sing since sing
    shining sister sleep slow small smile smiled so some song soon sorry soul
    sound speak special spend stand star start still stop story sure sweet
    take talk tell than thank that the their them then there these they thing
    things think thought this those though thought thousand three through time
    together tonight too took top touch toward town true two under until upon
    up very voice wait want was watch water way we week well went were what
    when where which while white who whole why wild will win wind with woman
    wonder word work world would write wrong yeah year yes yet you young your
    yours yourself
    """.split()
)

#: Words that are English and a language word at once in Latin letters
#: (``hi``, ``do``, ``to``, ``is``, ``man``, ``sun``...). They are
#: evidence for neither language in :func:`guess_language`, and in a
#: line they are converted as the song's language.
_AMBIGUOUS = frozenset(
    "are be do ha he hi in is man na sun teen to us".split()
)

#: A few core words the sampled word list misses or spells as a rarer
#: word (``ab`` as an abbreviation, ``sun`` as a name), fixed by hand.
#: Like the exceptions in :mod:`spektr_audio.indic`, for the words
#: everyone uses. Only Hindi needs them: the other lists cover their
#: core words, and a Hindi exception spelled in Devanagari would be
#: wrong in another script anyway.
_EXCEPTIONS_HI = {
    "ab": "अब", "aaye": "आए", "accha": "अच्छा", "achha": "अच्छा",
    "chaar": "चार", "das": "दस", "di": "दी",
    "do": "दो", "door": "दूर", "hi": "ही", "hume": "हमें", "hum": "हम",
    "jaun": "जाऊँ", "kahin": "कहीं", "karna": "करना", "karu": "करूँ",
    "karun": "करूँ", "karoon": "करूँ", "kuch": "कुछ", "paas": "पास",
    "sambhal": "संभल", "sun": "सुन", "tab": "तब", "teen": "तीन",
    "tera": "तेरा", "tu": "तू", "tumhe": "तुम्हें", "tumhen": "तुम्हें",
    "us": "उस", "wahan": "वहाँ", "woh": "वह", "yahin": "यहीं",
}

_EXCEPTIONS = {"hi": _EXCEPTIONS_HI}

#: A Latin consonant sound and the Devanagari letter it is written with.
#: Multi-letter sounds first (longest match wins). ``ng`` and ``ny`` are
#: not here on purpose: they are a nasal or a ``n`` plus ``y``, not one
#: letter, in Hindi words (``mangal``, ``kanya``).
_CONSONANT = [
    ("ksh", "क्ष"), ("chh", "छ"), ("cch", "च्छ"),
    ("kh", "ख"), ("gh", "घ"), ("ch", "च"), ("jh", "झ"), ("th", "थ"),
    ("dh", "ध"), ("ph", "फ"), ("bh", "भ"), ("sh", "श"), ("gy", "ज्ञ"),
    ("zh", "झ़"), ("rh", "ढ़"),
    ("q", "क़"), ("z", "ज़"), ("f", "फ़"), ("x", "क्स"),
    ("k", "क"), ("g", "ग"), ("c", "च"), ("j", "ज"), ("t", "त"), ("d", "द"),
    ("p", "प"), ("b", "ब"), ("m", "म"), ("y", "य"), ("r", "र"), ("l", "ल"),
    ("v", "व"), ("w", "व"), ("s", "स"), ("h", "ह"), ("n", "न"),
]

#: A vowel sound and the sign written after a consonant. ``a`` has no
#: sign: it is the letter's own vowel. ``ei`` is ``e`` (``mein``).
_VOWEL = [
    ("aa", "ा"), ("ee", "ी"), ("oo", "ू"), ("ai", "ै"), ("au", "ौ"),
    ("ei", "े"), ("e", "े"), ("i", "ि"), ("u", "ु"), ("o", "ो"), ("a", ""),
]

#: The same vowels standing on their own, at the start of a word or
#: after another vowel. ``ei`` is ``e`` here as well.
_VOWEL_ALONE = {
    "a": "अ", "aa": "आ", "i": "इ", "ee": "ई", "u": "उ", "oo": "ऊ",
    "e": "ए", "ai": "ऐ", "o": "ओ", "au": "औ", "ei": "ए",
}

#: Consonant pairs written as one conjunct (a halant between them):
#: the onset clusters Hindi writes as one letter, and the Sanskrit
#: clusters. Any other consonant before another is written bare: its
#: ``a`` is silent but the letter stands on its own (``kitna``).
_CONJUNCT = {
    ("k", "r"), ("p", "r"), ("b", "r"), ("t", "r"), ("d", "r"),
    ("s", "t"), ("s", "th"), ("t", "th"), ("d", "dh"),
    ("k", "t"), ("p", "t"), ("d", "w"), ("d", "v"),
    ("k", "y"), ("p", "y"), ("b", "y"), ("t", "y"), ("d", "y"),
    ("n", "y"), ("s", "y"),
}

#: How much of a song's words must be in the winning word list for it
#: to read as that language. Picked from the old Hindi bench
#: (``tools/hindi_bench.py``): real romanised lines sit well above it,
#: English ones well below.
_GUESS_SHARE = 0.4
#: Fewer eligible words than this says nothing: one or two words that
#: happen to be in a list are not a song.
_GUESS_WORDS = 3

# Romanised Japanese: nearly every word is Hepburn syllables (a vowel, or n, at the end of each).
_HEPBURN = re.compile(r"(?:(?:kk|ss|tt|pp|tch|cch|[kgsztdnhbpmrwfjv]|ch|sh|ts)?y?[aeiou]|n)+")
_ROMAJI_SHARE = 0.88
_ROMAJI_WORDS = 12


def _lexicon_path(lang: str) -> Path:
    name = f"{lang}_latin_to_native.tsv.gz"
    path = _DATA / name
    if path.exists():
        return path
    if lang == "hi":
        old = _DATA / "hi_latin_to_deva.tsv.gz"
        if old.exists():
            return old
    return path


class _Book:
    """A word list packed small: the Latin words in one string, the native spellings in another, and where each starts, looked up by binary search over the sorted Latin words."""

    __slots__ = ("_kat", "_keys", "_n", "_vals", "_vat")

    def __init__(self, pairs: list[tuple[str, str]]):
        pairs.sort()
        self._n = len(pairs)
        self._keys = "".join(k for k, _ in pairs)
        self._vals = "".join(v for _, v in pairs)
        self._kat = array("l", _starts(k for k, _ in pairs))
        self._vat = array("l", _starts(v for _, v in pairs))

    def __len__(self) -> int:
        return self._n

    def _find(self, word: str) -> int:
        lo, hi = 0, self._n
        keys, at = self._keys, self._kat
        while lo < hi:
            mid = (lo + hi) // 2
            k = keys[at[mid]:at[mid + 1]]
            if k < word:
                lo = mid + 1
            elif k > word:
                hi = mid
            else:
                return mid
        return -1

    def __contains__(self, word: object) -> bool:
        return isinstance(word, str) and self._find(word) >= 0

    def get(self, word: str, default: str | None = None) -> str | None:
        i = self._find(word)
        return default if i < 0 else self._vals[self._vat[i]:self._vat[i + 1]]

    def __getitem__(self, word: str) -> str:
        i = self._find(word)
        if i < 0:
            raise KeyError(word)
        return self._vals[self._vat[i]:self._vat[i + 1]]


def _starts(parts) -> list[int]:
    """Where each of ``parts`` starts in their concatenation, and where the last one ends."""
    out = [0]
    for p in parts:
        out.append(out[-1] + len(p))
    return out


@lru_cache(maxsize=None)
def _lexicon(lang: str) -> _Book:
    """The word list: lower-case Latin word to its commonest native spelling."""
    pairs: list[tuple[str, str]] = []
    if lang in LANGS:
        try:
            with gzip.open(_lexicon_path(lang), "rt", encoding="utf-8") as f:
                for line in f:
                    latin, tab, native = line.rstrip("\n").partition("\t")
                    if tab and latin:
                        pairs.append((latin, unicodedata.normalize("NFC", native)))
        except OSError:
            pass
    return _Book(pairs)


def release_lexicons() -> None:
    """Drop every word list."""
    _lexicon.cache_clear()


def _variants(word: str) -> list[str]:
    """The common spellings of ``word`` to try in the word list."""
    out: list[str] = []

    def add(candidate: str) -> None:
        if candidate and candidate != word and candidate not in out:
            out.append(candidate)

    for a, b in (("w", "v"), ("v", "w"), ("z", "j"), ("j", "z"),
                 ("ph", "f"), ("f", "ph"), ("sh", "s"), ("ai", "ei"), ("ei", "ai"),
                 ("chh", "ch"), ("ch", "chh")):
        if a in word:
            add(word.replace(a, b))
    # Long vowels written short, all together and one at a time.
    short = word.replace("aa", "a").replace("ee", "i").replace("oo", "u")
    add(short)
    for a, b in (("aa", "a"), ("ee", "i"), ("oo", "u")):
        if a in word:
            add(word.replace(a, b))
    add(re.sub(r"([bcdfghjklmnpqrstvwxz])\1+", r"\1", word))
    # A trailing ``h`` that is only aspiration or breath (``kuchh``).
    if word.endswith("h"):
        add(word[:-1])
    add(word + "h")
    if "u" in word:
        add(word.replace("u", "a"))
    for a, b in (("u", "oo"), ("i", "ee"), ("a", "aa")):
        if a in word:
            add(word.replace(a, b))
    return out


def _lookup(word: str, lang: str) -> str | None:
    """The word list's spelling for ``word`` in ``lang``, through its variants."""
    book = _lexicon(lang)
    if word in book:
        return book[word]
    for candidate in _variants(word):
        if candidate in book:
            return book[candidate]
    return None


def _match(table, word: str, at: int) -> tuple[str, str] | None:
    """The longest entry of ``table`` that starts at ``at``, as (key, value)."""
    for key, value in table:
        if word.startswith(key, at):
            return key, value
    return None


def _rule_devanagari(word: str) -> str:
    """One unknown word in Devanagari, by the letter rules alone."""
    # A nasal at the end written as part of the vowel: ``mein``, ``baatein`` (``ein``), the oblique plural ``baaton`` (``on``).
    aun_tail = word.endswith("aun") and len(word) > 4
    nasal_tail = word.endswith("ein") or (word.endswith("on") and len(word) > 3) or aun_tail
    core = word[:-1] if nasal_tail else word
    out: list[str] = []
    at, n = 0, len(core)
    first = True
    while at < n:
        if core[at] in "aeiou":
            vowel, _sign = _match(_VOWEL, core, at)
            alone = _VOWEL_ALONE[vowel]
            if aun_tail and vowel == "u" and at + len(vowel) == n:
                alone = "ऊ"
            out.append(alone)
            at += len(vowel)
            first = False
            continue
        got = _match(_CONSONANT, core, at)
        if got is None:
            out.append(core[at])
            at += 1
            first = False
            continue
        phoneme, letter = got
        after = at + len(phoneme)
        if phoneme in ("n", "m") and after < n and core[after] not in "aeiou":
            nxt = _match(_CONSONANT, core, after)
            nxt_phoneme = nxt[0] if nxt else ""
            if nxt_phoneme not in ("y", "h", phoneme):
                out.append("ं")
                at = after
                first = False
                continue
        vowel_got = _match(_VOWEL, core, after) if after < n else None
        if vowel_got is not None:
            vowel, sign = vowel_got
            if aun_tail and core.startswith("au", after) and after + 2 == n:
                vowel, sign = "a", "ा"
            if after + len(vowel) == n and vowel == "i":
                sign = "ी"
            elif after + len(vowel) == n and vowel == "u":
                sign = "ू"
            elif after + len(vowel) == n and vowel == "a":
                sign = "ा"
            out.append(letter + sign)
            at = after + len(vowel)
        else:
            joined = False
            if after < n:
                nxt = _match(_CONSONANT, core, after)
                nxt_phoneme = nxt[0] if nxt else ""
                joined = (
                    nxt_phoneme == phoneme
                    or first
                    or (phoneme, nxt_phoneme) in _CONJUNCT
                )
            out.append(letter + "्" if joined else letter)
            at = after
        first = False
    text = "".join(out)
    if aun_tail:
        text += "ँ"
    elif nasal_tail:
        text += "ं"
    return unicodedata.normalize("NFC", text)


def _shift(text: str, lang: str) -> str:
    """Devanagari ``text`` in ``lang``'s script, by the block offset."""
    if lang in ("hi", "mr") or not text:
        return text
    base = _BLOCKS.get(lang)
    if base is None:
        return text
    out: list[str] = []
    for ch in text:
        cp = ord(ch)
        if not 0x0900 <= cp <= 0x097F:
            out.append(ch)
            continue
        if lang == "ta":
            if ch == "\u093c":
                continue
            if ch == "\u0901":
                out.append("\u0b82")
                continue
            if ch in ("\u0916", "\u0917", "\u0918"):
                out.append("\u0b95")
                continue
            if ch == "\u091b":
                out.append("\u0b9a")
                continue
            if ch == "\u091d":
                out.append("\u0b9c")
                continue
            if ch in ("\u0920", "\u0921", "\u0922"):
                out.append("\u0b9f")
                continue
            if ch in ("\u0925", "\u0926", "\u0927"):
                out.append("\u0ba4")
                continue
            if ch in ("\u092b", "\u092c", "\u092d"):
                out.append("\u0baa")
                continue
        elif lang == "ml":
            if ch == "\u093c":
                continue
        elif lang == "bn" and ch == "\u0935":
            out.append("\u09ac")
            continue
        out.append(chr(base + (cp - 0x0900)))
    return unicodedata.normalize("NFC", "".join(out))


def _word_to_native(token: str, lang: str) -> str:
    """One token in its own script: the word list, then the rules. English stays English."""
    lower = token.lower()
    if lower in _ENGLISH or "'" in token:
        return token
    for word, native in _EXCEPTIONS.get(lang, {}).items():
        if lower == word:
            return native
    if lang not in _RULE_LANGS:
        got = _lookup(lower, lang)
        return got if got is not None else token
    got = _lookup(lower, lang)
    if got is not None:
        return got
    return _shift(_rule_devanagari(lower), lang)


def to_native(line: str, lang: str) -> str:
    """One lyric line in its own script, from romanised words."""
    if not line:
        return ""
    if lang not in LANGS and lang not in _RULE_LANGS:
        return line
    return _WORD.sub(lambda m: _word_to_native(m.group(), lang), line)


def _texts(lines) -> list[str]:
    """Lyric lines from whatever ``lines`` is: one line, or lines, or timed rows."""
    if lines is None:
        return []
    if isinstance(lines, str):
        return [lines]
    out = []
    for item in lines or ():
        if isinstance(item, str):
            out.append(item)
        elif isinstance(item, (tuple, list)) and item and isinstance(item[-1], str):
            out.append(item[-1])
    return out


def romaji(tokens) -> bool:
    """Whether lower-case Latin ``tokens`` (English words left out) read as romanised Japanese."""
    words = [t for t in tokens if t not in _ENGLISH]
    if len(words) < _ROMAJI_WORDS:
        return False
    return sum(1 for t in words if _HEPBURN.fullmatch(t)) / len(words) >= _ROMAJI_SHARE


def guess_language(lines) -> str | None:
    """Which word list covers ``lines`` best, as a Dakshina code, or None."""
    tokens: list[str] = []
    for text in _texts(lines):
        for token in _WORD.findall(text):
            if "'" in token:
                continue
            lower = token.lower()
            if lower in _AMBIGUOUS:
                continue
            tokens.append(lower)
    total = len(tokens)
    if total < _GUESS_WORDS:
        return None
    if romaji(tokens):
        return None
    scores = {lang: 0 for lang in LANGS}
    english = 0
    eligible: list[str] = []
    for lower in tokens:
        if lower in _ENGLISH:
            english += 1
        else:
            eligible.append(lower)
    for lang in LANGS:
        n = 0
        for lower in eligible:
            if lower in _EXCEPTIONS.get(lang, {}) or _lookup(lower, lang) is not None:
                n += 1
        scores[lang] = n
        _lexicon.cache_clear()
    best = max(scores.values())
    if best == 0 or best < english or best / total < _GUESS_SHARE:
        return None
    winners = [lang for lang, score in scores.items() if score == best]
    hindi = scores["hi"]
    if "hi" in winners:
        winner = "hi"
    elif any(lang in ("ur", "mr", "pa") for lang in winners) and hindi > 0:
        if not (best >= hindi + 2 and best >= hindi * 1.5):
            winner = "hi"
        else:
            winner = next(lang for lang in _GUESS_ORDER if scores[lang] == best)
    else:
        winner = next(lang for lang in _GUESS_ORDER if scores[lang] == best)
    _lexicon(winner)
    return winner


# ── the old Hindi names, kept working ─────────────────────────────────────

def to_devanagari(line: str) -> str:
    """One lyric line in Devanagari letters, from romanised Hindi."""
    return to_native(line, "hi")


def looks_hindi(lines) -> bool:
    """Whether ``lines`` read as romanised Hindi."""
    return guess_language(lines) == "hi"
