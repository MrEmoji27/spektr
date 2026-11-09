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
