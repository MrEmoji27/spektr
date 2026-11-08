"""Romanised Hindi in Devanagari letters. Thin wrapper over romantonative.

The converter now lives in :mod:`spektr_audio.romantonative`, for every
Dakshina language. These names are kept working for old code.
"""
from __future__ import annotations

from .romantonative import (  # noqa: F401
    _AMBIGUOUS,
    _CONJUNCT,
    _CONSONANT,
    _ENGLISH,
    _EXCEPTIONS_HI,
    _VOWEL,
    _VOWEL_ALONE,
    to_devanagari,
    to_native,
)
from .romantonative import guess_language as looks_any

# The old flat Hindi table.
_EXCEPTIONS = _EXCEPTIONS_HI


def guess_language(lines) -> str | None:
    return looks_any(lines)


def looks_hindi(lines) -> bool:
    return guess_language(lines) == "hi"


# The internals tools and tests used to reach for.
def _lexicon():
    from .romantonative import _lexicon as hi_lexicon

    return hi_lexicon("hi")


def _lookup(word: str):
    from .romantonative import _lookup as hi_lookup

    return hi_lookup(word, "hi")


def _rule(word: str):
    from .romantonative import _rule_devanagari

    return _rule_devanagari(word)


def _variants(word: str):
    from .romantonative import _variants

    return _variants(word)


def _word_to_deva(token: str):
    from .romantonative import _word_to_native

    return _word_to_native(token, "hi")


def _texts(lines):
    from .romantonative import _texts

    return _texts(lines)
