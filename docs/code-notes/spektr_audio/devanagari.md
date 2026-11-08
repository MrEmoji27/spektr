# `spektr_audio/devanagari.py`

Written for this project. Added 2026-11-08. The converter moved to
`spektr_audio/romantonative.py` for every Dakshina language; this file
is now a thin wrapper and the notes below describe the Hindi path
inside it. See [`romantonative.md`](romantonative.md) for the full
note.

## Why

Many Hindi songs are only in Latin letters online: lrclib, Kuwo and
JioSaavn all carry them romanised. So on Android, with the lyric
script set to "native", the user still reads Latin. This turns a
Latin line into Devanagari. The terminal cannot draw Devanagari, so
it is only used on Android, in the native lyric path.

## What it does

Three steps, in order, for each word.

- **The word list.** `data/hi_latin_to_deva.tsv.gz` (see the README
  beside it): for each lower-case Latin word, the Devanagari spelling
  it most often takes in Google's Dakshina dataset (CC BY-SA 4.0).
  A known word is used as the list spells it, nukta and all.
- **The variants.** The common Hinglish spellings of the list are
  tried against it: long vowels written short (`kahaan` for
  `kahan`), `w`/`v`, `z`/`j`, `ph`/`f`, `ch`/`chh`, a trailing `h`,
  doubled letters written single, `u` for `a` (`hum` for `ham`).
  One transformation at a time, so a word that is only a spelling
  away comes back and a word far away does not come back as something
  else.
- **The rules.** Only an unknown word goes through the letter rules,
  which are the reverse of `indic.py`. A consonant takes its vowel
  sign. A consonant with no vowel stands bare, as the word list
  writes it (`dil`, `tum`). A final `i`, `u` or `a` in Latin is a
  long vowel (`meri`, `tu`, `laga`). An `n`/`m` between a vowel and
  another consonant is a nasal on the vowel (`sambhal`), except
  before `y` or `h` (`kanya`, `anhoni`). A final `ein` or `on` is a
  nasal on the vowel (`mein`, `baaton`); a verb ending in `aun` is
  `aa` + `u` + a chandrabindu (`lagaun` is लगाऊँ, not लगौन), while a
  short noun keeps the diphthong (`kaun`). Doubled consonants and
  the onset clusters are conjuncts (`mohabbat`, `prem`);
  any other consonant before another stands bare, its `a` silent
  but the letter on its own (`kitna`). Retroflex and dental sounds
  share one Latin letter, so the dental is the default (`t` is त);
  the list has the exceptions.

A few core words the sampled list misses or spells as a rarer word
are fixed by hand (`_EXCEPTIONS`: `hum`, `ab`, `kuch`, `sun`,
`karna`, `wahan`...), like the exceptions in `indic.py`.

## What stays in Latin

English words lyrics mix in stay as they are (`_ENGLISH`: `the`,
`love`, `baby`, `i`...). Only words that are clearly English are
here: a word that is also Hindi in Latin letters (`hi`, `do`, `to`,
`na`, `us`, `is`, `man`, `sun`...) is not, or a Hindi line would
keep it in Latin. Punctuation, numbers and words already in
Devanagari pass through untouched. Words with an apostrophe
(`don't`) are English and stay.

## `looks_hindi`

Whether lines read as romanised Hindi. Words in the word list count
for Hindi, English words count against it, and words that are both
(`_AMBIGUOUS`) count for neither. A song is Hindi when most of its
words are Hindi words and it has more of them than English ones.
An English song is full of English function words even where its
nouns are also Hindi loanwords in the list (`born`, `wild`), so
counting list hits alone would call it Hindi. The share is 0.4,
picked from the bench.

## The wiring

`android/app/src/main/python/spektr_android.py`, `_Words`:
on a fetch, when the "hindi letters" setting is on and the script
is native, and the words found are in Latin letters and
`looks_hindi` says Hindi, each line is converted. Line times and
word times are kept: the word times are re-keyed to the new text.
A song with a line already in an Indian script is left alone.
The setting is off by default, and the desktop never converts.

## How good it is

`tools/hindi_bench.py` finds songs on lrclib with both a
Devanagari and a Latin upload of the same track, lines them up by
time, and scores the converted words. On the last run, about two
thirds of the words match exactly and seven in ten match leniently
(ignoring nukta and the nasal). The list does most of the work;
the rules are for words the list has not seen, and they guess:
retroflex for dental, bare for conjunct, long for short at the end
of a word. A word like `chaiyya` for छैय्या, spelled with a single
`ch`, comes out as चैय्या. Spelling variants of the same word
(`jaaye`/`jaye`, आये/आए) also count against it. Some pairs are
hard for the bench itself: uploads of one song can put its sections
in different orders, and some uploads have another song's words.

## Not done

A larger English word list for `looks_hindi`, so an English line
made only of loanwords cannot read as Hindi; a better guess for
retroflex and aspirate spellings; feminine and oblique forms the
sampled list happens to miss.
