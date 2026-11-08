# `spektr_audio/romanise.py`

Written for this project, not moved out of code (see [the index](../README.md)). Added 2026-10-03.

## Why

The **lyrics script** setting (`config.Settings.lyrics_script`: `original` or `english`, shown as "Original letters" and
"English letters") lets the user
read other languages in English letters (romanised, not translated). This module holds the rules for
everything except the Indian scripts, which are in [`indic`](indic.md).

## What is covered

- **Cyrillic** (`cyrillic`): Russian first, with the Ukrainian (і ї є ґ) and Serbian and Macedonian
  letters. A capital gives a capital: Ж is Zh, Щ is Shch, and ЩИ is SHCHI.
- **Greek** (`greek`): accents dropped, ELOT-style digraphs (αι ai, ου ou, γγ ng), ς and σ both s.
- **Korean** (`hangul`): the Revised Romanization, syllable by syllable from the Unicode block
  (initial, vowel, final). A final consonant moves to a following vowel (한국어 is hangugeo, 음악 eumak),
  k, t, p before n or m are said through the nose (감사합니다 gamsahamnida), and l/n meet as ll
  (신라 silla, 설날 seollal). It reads the spelling, not the full set of Korean sound changes.
- **Japanese kana** (`kana`): Hepburn. Katakana is shifted to hiragana first, っ doubles the next
  consonant (ch becomes tch), ー repeats the vowel (koohii), ん is n' before a vowel or y, は and へ
  are wa and e only as a word of their own, and こんにちは and こんばんは are spelt out as words.
  Long vowels are doubled, not macroned (arigatou), which is how lyrics are usually romanised.
  **A line with kanji in it is left whole** unless the caller passes `kanji=True` (lyrics in Latin
  letters, and the Android second line): then [`kanji`](kanji.md) reads the kanji first, and a line
  with a kanji it does not know is still left whole. Half romaji and half kanji is worse than either.

## What is not, and why

- **Chinese characters** need a dictionary to be read. `pypinyin` would do it; not built. They stay
  native, and spektr draws them. Japanese kanji have a word list now ([`kanji`](kanji.md));
  `pykakasi` was passed over because it is GPL and spektr is MIT.
- **Arabic, Hebrew and Thai** leave their vowels out (or, for Thai, need word breaking and a lexicon),
  so rules cannot read them. They keep the "cannot draw yet" message.

## `to_latin(text, native)`

The one entry point. The Indian scripts are always written in Latin letters (`indic`). With
`native=False` the rest are too. `lyrictext.normalise(text, latin)` calls it, and caches the answer
(`lru_cache`), so a line is read once, not every frame.
