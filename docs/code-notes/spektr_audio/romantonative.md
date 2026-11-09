# `spektr_audio/romantonative.py`

Written for this project. The converter moved here from
`spektr_audio/devanagari.py`, which is now a thin wrapper. Added for
every Dakshina language, 2026-11-08.

## Why

Many songs in every Indian language are only in Latin letters online:
lrclib, Kuwo and JioSaavn all carry them romanised. So on Android,
with the lyric script set to "native", the user still reads Latin.
This turns a Latin line into the song's own script. The terminal
cannot draw these scripts, so it is only used on Android, in the
native lyric path.

## What it does

Three steps, in order, for each word, per language.

- **The word list.** `data/<lang>_latin_to_native.tsv.gz` (see the README
  beside it): for each lower-case Latin word, the native spelling it
  most often takes in Google's Dakshina dataset (CC BY-SA 4.0). A known
  word is used as the list spells it, nukta and all.
- **The variants.** The common spellings of the list are tried against
  it: long vowels written short (`kahaan` for `kahan`), `w`/`v`, `z`/`j`,
  `ph`/`f`, `ch`/`chh`, a trailing `h`, doubled letters written single,
  `u` for `a` (`hum` for `ham`). One transformation at a time, so a word
  that is only a spelling away comes back and a word far away does not
  come back as something else.
- **The rules.** Only an unknown word goes through the letter rules,
  which are the reverse of `spektr_audio/indic.py`. The rules are written
  in Devanagari and then shifted to the target block by its offset, since
  every Indian block is laid out the same way as Devanagari. A consonant
  takes its vowel sign. A consonant with no vowel stands bare, as the word
  list writes it (`dil`, `tum`). A final `i`, `u` or `a` in Latin is a
  long vowel (`meri`, `tu`, `laga`). An `n`/`m` between a vowel and
  another consonant is a nasal on the vowel (`sambhal`), except before
  `y` or `h` (`kanya`, `anhoni`). A final `ein` or `on` is a nasal on the
  vowel (`mein`, `baaton`); a verb ending in `aun` is `aa` + `u` + a
  chandrabindu (`lagaun`), while a short noun keeps the diphthong (`kaun`).
  Doubled consonants and the onset clusters are conjuncts (`mohabbat`,
  `prem`); any other consonant before another stands bare. Retroflex and
  dental sounds share one Latin letter, so the dental is the default (`t`
  is त); the list has the exceptions.

  Tamil has no letters for aspirates and voiced stops: they map to the
  plain letter (`kh` and `gh` to `ka`, `ph`/`b`/`bh` to `pa`), its nukta
  is dropped, and its chandrabindu and anusvara share one letter. Malayalam's
  nukta slot is its circular virama, so a nukta is dropped there too.
  Bengali has no separate `va` letter, so `va` is `ba`.

  Sinhala, Sindhi and Urdu have no letter rules here: lexicon and variants
  only, and an unknown word stays in Latin. Their scripts are not in
  the Indian block layout (Sinhala) or are Arabic (Sindhi, Urdu).

A few core words the Hindi sampled list misses or spells as a rarer word
are fixed by hand (`_EXCEPTIONS_HI`: `hum`, `ab`, `kuch`, `sun`,
`karna`, `wahan`...), like the exceptions in `indic.py`.

## What stays in Latin

English words lyrics mix in stay as they are (`_ENGLISH`: `the`,
`love`, `baby`, `i`...). Only words that are clearly English are
here: a word that is also a word in the song's language in Latin letters
(`hi`, `do`, `to`, `na`, `us`, `is`, `man`, `sun`...) is not, or a line
would keep it in Latin. Punctuation, numbers and words already in the
song's own script pass through untouched. Words with an apostrophe
(`don't`) are English and stay.

## `guess_language`

Which word list covers the lines best, as a Dakshina code, or None.
Words in a list count for that language, English words count against
all of them, and words that are both (`_AMBIGUOUS`: `hi`, `do`,
`to`...) count for neither. A song is a language when its list covers
a good share of its words (0.4, from the Hindi bench) and beats
English. Hindi and Urdu share most romanised words, and Hindi with
Marathi and Punjabi the same way, so Hindi wins a close call: another
language must beat it clearly (at least two more words and half as
many again) before it is picked instead. An exact tie otherwise goes
to the first in `_GUESS_ORDER`, which starts Hindi.

`looks_hindi` is `guess_language(lines) == "hi"`.

## The wiring

`android/app/src/main/python/spektr_android.py`, `_Words`:
on a fetch, when the "native letters" setting is on and the script
is native, and the words found are in Latin letters, the language is
guessed and each line is converted with `to_native`. Line times and
word times are kept: the word times are re-keyed to the new text.
A song with a line already in its own script is left alone.
The setting is off by default, the stored preference `hindi_letters`
is migrated to `native_letters`, and the desktop never converts.

## How good it is

`tools/native_bench.py` finds songs on lrclib with both a native-script
and a Latin upload of the same track, lines them up by time, and scores
the converted words, language by language. `python tools/native_bench.py
--lang hi` gives the old Hindi numbers. The list does most of the
work; the rules are for words the list has not seen, and they guess.

## Not done

A larger English word list for `guess_language`, so an English line
made only of loanwords cannot read as a language; a better guess for
retroflex and aspirate spellings; feminine and oblique forms the
sampled lists happen to miss; letter rules for Sinhala, Sindhi and Urdu.

## Romaji is not Urdu (2026-11-08)

The user saw Lemon (Kenshi Yonezu) in romaji turned half into Urdu script on the tablet:
`guess_language` said "ur", because the 110,000-word Urdu list holds most short romaji (no, ni, wo,
ga, made). `romaji(tokens)` now stops the guess when 88% or more of the non-English words are
Hepburn syllables (`_HEPBURN`: each word a run of consonant(s)+y?+vowel or n). Measured on lrclib:
two romaji songs 97% and 100%; six romanised Hindi, Urdu and Punjabi songs 59-72% (their words end
in consonants: dil, hum, pyaar). Needs at least `_ROMAJI_WORDS` (12) words to judge.

## Packed word lists (2026-11-08)

Measured on the tablet: the app at 305 MB PSS while capturing, 112 MB of it native heap.
`guess_language` loads all twelve lists to score a song, and as `dict`s of Python strings they
were 136 MB (tracemalloc, desktop CPython). `_lexicon` now returns a `_Book`: the Latin words
joined in one string, the native spellings in another, `array("l")` offsets for each, and a binary
search over the sorted Latin words. 27 MB kept for all twelve (51 MB peak while loading one),
0.96 s for the first guess (it was about 3 s), about 80 us a lookup. 9,728 sampled lookups,
variants included, gave the same answers as the dict.

## One word list at a time (2026-11-09)

The twelve lists packed are about 27 MB together. `guess_language` now scores them one at a time,
`_lexicon.cache_clear()` after each, and loads only the winner again for the convert that follows:
Python after a guess went from 54 to 28 MB, its peak from 78 to 57 MB (desktop tracemalloc, the
lazy-load worker's numbers, checked). Same scores, same winner.

The cost: the lists are read from disk on every song guessed, about 1 s on the desktop, more on the
tablet, where before they were read once a session. It runs on the lyrics thread, so it delays the
words, not the picture.

`release_lexicons()` drops them all; the bridge calls it when native letters are turned off.

## Comments moved 2026-11-09 (fewer-comments sweep)

### (module)

Romanised lyrics in their own script, for every Dakshina language.

Many songs in Indian languages are only in Latin letters online: lrclib,
Kuwo and JioSaavn all carry them romanised, so in the "native" lyric
script the user still reads Latin. This turns a Latin line into the
song's own script.

First a word list (``data/<lang>_latin_to_native.tsv.gz``, from
Google's Dakshina dataset; see the README beside it): a known word is
used exactly as the list spells it. Then the common spelling variants
of that list are tried against it. Only an unknown word goes through
the letter rules, which are the reverse of :mod:`spektr_audio.indic`
(the Indian scripts to Latin), shifted from Devanagari to each
script's block. Sinhala, Sindhi and Urdu have no letter rules here:
lexicon and variants only, and an unknown word stays in Latin.

English words lyrics mix in (``the``, ``love``, ``baby``...) and
anything that is not a Latin word at all pass through unchanged. The
terminal cannot draw these scripts, so this is only used on Android,
in the native lyric path, and only when :func:`guess_language` says
which language the song is.

:func:`to_devanagari` and :func:`looks_hindi` are thin wrappers kept
for code that still uses them.

### _HEPBURN

Romanised Japanese: nearly every word is Hepburn syllables (a vowel, or n, at the end of each).
On lrclib (2026-11-08) Japanese songs in romaji came out 97-100% such words; Hindi, Urdu and
Punjabi songs 59-72% (dil, pyaar, hum, ishq). Short romaji (no, ni, wo, ga, made) is all over
the Urdu list, so Lemon in romaji was written half in Urdu letters. At this share or more the
song is left alone.

### _lexicon_path

The pre-global file: Hindi only, before the rename. Kept working
so an unmigrated checkout still converts Hindi.

### _Book

A word list packed small: the Latin words in one string, the native spellings in another, and
where each starts, looked up by binary search over the sorted Latin words.

It was a dict until 2026-11-08: guessing a song's language loads all twelve lists, about 900,000
words, and as a dict of Python strings that was 136 MB (most of the app's memory on the tablet).
Packed, the same lists take about a fifth of that, and a lookup is some twenty string compares.

### _lexicon

The word list: lower-case Latin word to its commonest native spelling.

Callers that need fewer than all twelve lists in memory at once must
call :func:`release_lexicons` between languages (``guess_language``
does, so the full twelve are never resident at once).

A word given twice keeps its first spelling, as the dict did with its last: there are none.

### release_lexicons

Drop every word list.

The twelve packed lists are about 27 MB together. Only the guessed
language's list is needed to convert a song, and nothing else needs
them at all: turn the convert setting off and they all go. For
``None``, no winner is resident either.

### _variants

The common spellings of ``word`` to try in the word list.

One transformation at a time, so a word that is only a spelling
away comes back quickly and a word far away does not come back as
something else. Vowel length is the big one: the list writes a
long vowel as ``aa``/``ee``/``oo`` and lyrics often write it short.

Doubled letters written single (``mohabbat`` is in the list as
``mohabat`` by some writers). Vowels are already above.

And the other way: an aspiration the list writes (``kuchh``).

``hum`` for ``ham`` (the list writes the ``a`` of हम as ``a``).

Last, long vowels written out where lyrics write them short
(``hun`` for ``hoon``).

### short

Long vowels written short, all together and one at a time.

### _rule_devanagari

One unknown word in Devanagari, by the letter rules alone.

The reverse of :mod:`spektr_audio.indic`: a consonant takes its
vowel sign, a consonant with no vowel stands bare, and so on.
See the code notes for what is guessed.

a letter with no rule (should not happen for a-z)

An ``n``/``m`` between a vowel and another consonant is a
nasal on the vowel, not a letter of its own: ``sambhal``.
Not before ``y`` (``kanya``: a ``n`` joined to ``y``) or
``h`` (``anhoni``), and not doubled (``kanna``).

``lagaun``: the ``au`` is ``a`` + ``u`` (लगाऊँ),
not the diphthong (लगौन).

A final ``i``/``u`` in Latin is usually a long vowel in
Devanagari: ``meri``, ``tu``. The word list has the
exceptions (``kavi``, ``guru``).

A final ``a`` is a long vowel too: ``laga`` is लगा,
not लग. A silent ``a`` is written with no letter
for it (``dil``).

A halant in the middle when the consonant is doubled,
at the start of a cluster, or half of a known conjunct.
At the end of a word the letter stands bare, as the
word list writes it (``dil``, ``tum``, ``kaam``).

A verb's ``aun`` is a nasalised vowel (लगाऊँ), not an
anusvara: the chandrabindu.

### aun_tail

A nasal at the end written as part of the vowel: ``mein``,
``baatein`` (``ein``), the oblique plural ``baaton`` (``on``).
Any other final ``n``/``m`` is a consonant (``din``, ``kaam``).
A verb ending in ``aun`` is ``aa`` + ``u`` + nasal (``lagaun`` is
लगाऊँ, not लगौन): split in the loop below. Short words are
nouns (``kaun``, ``maun``) and keep the diphthong.

### _shift

Devanagari ``text`` in ``lang``'s script, by the block offset.

The Indian blocks are laid out the same way as Devanagari (that is
how Unicode took them from ISCII; see :mod:`spektr_audio.indic`),
so a letter is its offset from the block start. Tamil has no
letters for aspirates and voiced stops: they map to the plain
letter (``kh`` and ``gh`` to ``ka``), and its nukta and
chandrabindu have no letters at all, so the nukta is dropped and
the chandrabindu is the anusvara. Malayalam's nukta slot is its
circular virama, so a nukta is dropped there too. Bengali has no
separate ``va`` letter, so ``va`` is ``ba``.

### to_native

One lyric line in its own script, from romanised words.

``lang`` is a Dakshina code (``hi``, ``ta``, ``ur``...). Punctuation,
numbers, spaces and English words stay as they are. A word already
in its script stays as it is. An unknown language, or an unknown
word in Sinhala, Sindhi and Urdu (letter rules only in the other
scripts), stays in Latin.

### guess_language

Which word list covers ``lines`` best, as a Dakshina code, or None.

Words in a word list count for that language, English words count
against all of them, and words that are both (``hi``, ``do``,
``to``...) count for neither. A song is a language when its list
covers a good share of its words and beats English. Hindi and Urdu
share most romanised words, and Hindi with Marathi and Punjabi the
same way, so Hindi wins a close call: another language must beat
it clearly (at least two more words and half as many again)
before it is picked instead.

The lists are scored one at a time and released as they go, so the
guess never has all twelve (about 27 MB packed) in memory at once;
only the winner's list stays, for the convert that follows.

One list at a time: all twelve packed are about 27 MB together, and
the counts for each language are independent, so score then release.
The winner is reloaded at the end, so the convert that follows does
not reload it line by line. Same counts as loading them all.

Hindi and Urdu, Marathi and Punjabi share most romanised
words, and a larger list covers more of the shared words, so
Hindi wins unless the other clearly wins: half as many again.

An exact tie the other way: the first in the order wins.

An exact tie the other way: the first in the order wins.

Keep only the winner's list: the eleven losers are not needed to
convert the song, and holding them costs another 25 MB.

### to_devanagari

── the old Hindi names, kept working ─────────────────────────────────────

One lyric line in Devanagari letters, from romanised Hindi.

Punctuation, numbers, spaces and English words stay as they are.
A word already in Devanagari stays as it is.

