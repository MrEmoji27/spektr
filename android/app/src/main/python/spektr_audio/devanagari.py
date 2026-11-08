"""Romanised Hindi (Hinglish) in Devanagari letters.

Many Hindi songs are only in Latin letters online: lrclib, Kuwo and
JioSaavn all carry them romanised, so in the "native" lyric script the
user still reads Latin. This turns a Latin line into Devanagari.

First a word list (``data/hi_latin_to_deva.tsv.gz``, from Google's
Dakshina dataset; see the README beside it): a known word is used
exactly as the list spells it. Then the common Hinglish spelling
variants of that list (``aa``/``a``, ``ee``/``i``, ``oo``/``u``,
``w``/``v``, ``z``/``j``, a trailing ``h``, doubled letters) are tried
against it. Only an unknown word goes through the letter rules, which
are the reverse of :mod:`spektr_audio.indic` (Devanagari to Latin).

English words lyrics mix in (``the``, ``love``, ``baby``...) and
anything that is not a Latin word at all pass through unchanged. The
terminal cannot draw Devanagari, so this is only used on Android,
in the native lyric path, and only when :func:`looks_hindi` says the
song is Hindi.
"""
from __future__ import annotations

import gzip
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

#: The word list beside this module's package (see data/README.md).
_LEXICON = Path(__file__).resolve().parent / "data" / "hi_latin_to_deva.tsv.gz"

_WORD = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")

#: English words lyrics mix in, kept in Latin letters as they are.
#: Only words that are clearly English: a word that is also a Hindi
#: word in Latin letters (``hi``, ``do``, ``to``, ``na``, ``us``...)
#: is not here, or a Hindi line would keep it in Latin.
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

#: Words that are English and Hindi at once in Latin letters (``hi``,
#: ``do``, ``to``, ``is``, ``man``, ``sun``...). They are evidence for
#: neither language in :func:`looks_hindi`, and in a Hindi line they
#: are converted as Hindi.
_AMBIGUOUS = frozenset(
    "are be do ha he hi in is man na sun teen to us".split()
)

#: A few core words the sampled word list misses or spells as a rarer
#: word (``ab`` as an abbreviation, ``sun`` as a name), fixed by hand.
#: Like the exceptions in :mod:`spektr_audio.indic`, for the words
#: everyone uses.
_EXCEPTIONS = {
    "ab": "अब", "aaye": "आए", "accha": "अच्छा", "achha": "अच्छा",
    "chaar": "चार", "das": "दस", "di": "दी",
    "do": "दो", "door": "दूर", "hi": "ही", "hume": "हमें", "hum": "हम",
    "jaun": "जाऊँ", "kahin": "कहीं", "karna": "करना", "karu": "करूँ",
    "karun": "करूँ", "karoon": "करूँ", "kuch": "कुछ", "paas": "पास",
    "sambhal": "संभल", "sun": "सुन", "tab": "तब", "teen": "तीन",
    "tera": "तेरा", "tu": "तू", "tumhe": "तुम्हें", "tumhen": "तुम्हें",
    "us": "उस", "wahan": "वहाँ", "woh": "वह", "yahin": "यहीं",
}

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

#: How much of a song's words must be in the word list for it to read
#: as Hindi. Picked from the bench (``tools/hindi_bench.py``): real
#: romanised Hindi lines sit well above it, English ones well below.
_LOOKS_HINDI_SHARE = 0.4
#: Fewer eligible words than this says nothing: one or two words that
#: happen to be in the list are not a song.
_LOOKS_HINDI_WORDS = 3


@lru_cache(maxsize=1)
def _lexicon() -> dict[str, str]:
    """The word list: lower-case Latin word to its commonest Devanagari spelling."""
    out: dict[str, str] = {}
    try:
        with gzip.open(_LEXICON, "rt", encoding="utf-8") as f:
            for line in f:
                latin, tab, deva = line.rstrip("\n").partition("\t")
                if tab and latin:
                    out[latin] = unicodedata.normalize("NFC", deva)
    except OSError:
        pass
    return out


def _variants(word: str) -> list[str]:
    """The common Hinglish spellings of ``word`` to try in the word list.

    One transformation at a time, so a word that is only a spelling
    away comes back quickly and a word far away does not come back as
    something else. Vowel length is the big one: the list writes a
    long vowel as ``aa``/``ee``/``oo`` and lyrics often write it short.
    """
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
    # Doubled letters written single (``mohabbat`` is in the list as
    # ``mohabat`` by some writers). Vowels are already above.
    add(re.sub(r"([bcdfghjklmnpqrstvwxz])\1+", r"\1", word))
    # A trailing ``h`` that is only aspiration or breath (``kuchh``).
    if word.endswith("h"):
        add(word[:-1])
    # And the other way: an aspiration the list writes (``kuchh``).
    add(word + "h")
    # ``hum`` for ``ham`` (the list writes the ``a`` of हम as ``a``).
    if "u" in word:
        add(word.replace("u", "a"))
    # Last, long vowels written out where lyrics write them short
    # (``hun`` for ``hoon``).
    for a, b in (("u", "oo"), ("i", "ee"), ("a", "aa")):
        if a in word:
            add(word.replace(a, b))
    return out


def _lookup(word: str) -> str | None:
    """The word list's spelling for ``word``, through its variants, or None."""
    book = _lexicon()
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


def _rule(word: str) -> str:
    """One unknown word in Devanagari, by the letter rules alone.

    The reverse of :mod:`spektr_audio.indic`: a consonant takes its
    vowel sign, a consonant with no vowel stands bare, and so on.
    See the code notes for what is guessed.
    """
    # A nasal at the end written as part of the vowel: ``mein``,
    # ``baatein`` (``ein``), the oblique plural ``baaton`` (``on``).
    # Any other final ``n``/``m`` is a consonant (``din``, ``kaam``).
    # A verb ending in ``aun`` is ``aa`` + ``u`` + nasal (``lagaun`` is
    # लगाऊँ, not लगौन): split in the loop below. Short words are
    # nouns (``kaun``, ``maun``) and keep the diphthong.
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
        if got is None:  # a letter with no rule (should not happen for a-z)
            out.append(core[at])
            at += 1
            first = False
            continue
        phoneme, letter = got
        after = at + len(phoneme)
        # An ``n``/``m`` between a vowel and another consonant is a
        # nasal on the vowel, not a letter of its own: ``sambhal``.
        # Not before ``y`` (``kanya``: a ``n`` joined to ``y``) or
        # ``h`` (``anhoni``), and not doubled (``kanna``).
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
                # ``lagaun``: the ``au`` is ``a`` + ``u`` (लगाऊँ),
                # not the diphthong (लगौन).
                vowel, sign = "a", "ा"
            # A final ``i``/``u`` in Latin is usually a long vowel in
            # Devanagari: ``meri``, ``tu``. The word list has the
            # exceptions (``kavi``, ``guru``).
            if after + len(vowel) == n and vowel == "i":
                sign = "ी"
            elif after + len(vowel) == n and vowel == "u":
                sign = "ू"
            elif after + len(vowel) == n and vowel == "a":
                # A final ``a`` is a long vowel too: ``laga`` is लगा,
                # not लग. A silent ``a`` is written with no letter
                # for it (``dil``).
                sign = "ा"
            out.append(letter + sign)
            at = after + len(vowel)
        else:
            joined = False
            if after < n:
                nxt = _match(_CONSONANT, core, after)
                nxt_phoneme = nxt[0] if nxt else ""
                # A halant in the middle when the consonant is doubled,
                # at the start of a cluster, or half of a known conjunct.
                # At the end of a word the letter stands bare, as the
                # word list writes it (``dil``, ``tum``, ``kaam``).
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
        # A verb's ``aun`` is a nasalised vowel (लगाऊँ), not an
        # anusvara: the chandrabindu.
        text += "ँ"
    elif nasal_tail:
        text += "ं"
    return unicodedata.normalize("NFC", text)


def _word_to_deva(token: str) -> str:
    """One token: the word list, then the rules. English stays English."""
    lower = token.lower()
    if lower in _ENGLISH or "'" in token:
        return token
    if lower in _EXCEPTIONS:
        return _EXCEPTIONS[lower]
    got = _lookup(lower)
    return got if got is not None else _rule(lower)


def to_devanagari(line: str) -> str:
    """One lyric line in Devanagari letters, from romanised Hindi.

    Punctuation, numbers, spaces and English words stay as they are.
    A word already in Devanagari stays as it is.
    """
    if not line:
        return ""
    return _WORD.sub(lambda m: _word_to_deva(m.group()), line)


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


def looks_hindi(lines) -> bool:
    """Whether ``lines`` read as romanised Hindi.

    Words in the word list count for Hindi, English words count
    against it, and words that are both (``hi``, ``do``, ``to``...)
    count for neither. A song is Hindi when most of its words are
    Hindi words and it has more of them than English ones: an English
    song is full of English function words even where its nouns are
    also Hindi loanwords in the list (``born``, ``wild``).
    """
    hindi = english = missed = 0
    for text in _texts(lines):
        for token in _WORD.findall(text):
            lower = token.lower()
            if "'" in token:
                english += 1
            elif lower in _AMBIGUOUS:
                continue
            elif lower in _ENGLISH:
                english += 1
            elif lower in _EXCEPTIONS or _lookup(lower) is not None:
                hindi += 1
            else:
                missed += 1
    total = hindi + english + missed
    if hindi < _LOOKS_HINDI_WORDS or total == 0:
        return False
    return hindi > english and hindi / total >= _LOOKS_HINDI_SHARE
