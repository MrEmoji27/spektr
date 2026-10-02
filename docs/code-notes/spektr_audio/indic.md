# `spektr_audio/indic.py`

Written for this project, not moved out of code (see [the index](../README.md)). Added 2026-10-03.

## Why

The Indian scripts cannot be drawn in a cell grid: a letter takes a base and marks that ride on it
and change its shape, and a cell holds one code point. So the lyric engine writes them in Latin
letters. This is the engine for that. The user asked for Hindi as Hinglish ("tum hi ho"), and then
for the same across the languages.

## One engine for nine scripts

Every Indian script sits in its own 128-code-point block laid out the same way as Devanagari (Unicode
took them from ISCII). So `_prepare` maps a letter in any block to its Devanagari twin by its offset
from the block's start (`cp & 0x7F`), and one table and one set of rules read it. What the script
changes is `_STYLE`: whether a final a goes silent (Devanagari, Gurmukhi, Gujarati, Bengali and Odia:
yes; Tamil, Telugu, Kannada and Malayalam say it), what the inherent vowel is written as (`o` for
Bengali and Odia), and what a nasal is (`n`, `ng` in Bengali, `m` in the southern four).
The digits sit at the same offset in every block, so one table (`_DIGITS`) does them all.

The marks with no Devanagari twin are handled before the mapping: Gurmukhi's tippi (a nasal) and
addak (doubles the next consonant), and Malayalam's chillu letters (a final consonant in one code
point). Two Tamil letters get Devanagari slots they share in ISCII (ऩ ऱ ऴ).

## The rules

- **Schwa.** A consonant carries an a. It is not said at the end of a word, and in the middle of one
  when the syllable before has a vowel and the one after has one that is said (`_keep_schwa`, right to
  left): kitna, apna, sapna, not kitana. Not first in a word, and not after a conjunct (patthar) or
  next to a nasal (zindagi). Only for the scripts that drop it.
- **Long vowels.** aa, ee, oo inside a word, and a, i, u at the end of one with no nasal: mera, meri,
  tu, but saath, kahaani. With a nasal: kahaan, nahin, hoon, mein, hain (`_FINAL_NASAL`).
- **Nasal.** `n`, or `m` before p, b, m, and nothing before the same letter (maine, not mainne).
- **Glide.** `y` between a/aa/i and a following e/i: bataaye, liye, kiye. Not after o: koi, hui.
- **Nukta.** The dot under a letter picks the borrowed sound: z, f, q, gh, kh, r, rh.
- **Visarga** is an h at the end of a word and silent inside one (dukh).
- **Habit.** `_SPELT`: हम is hum, यह yeh, वह and वो woh, whatever the rule says.
- A line that starts in an Indian script gets a capital letter, like the Latin lines near it.

## How good it is

Checked on real lyrics from LRCLIB (Kesariya, Ae Dil Hai Mushkil, Kaun Tujhe): "Kaise tujhse dil na
lagaaye koi?", "Junoon hai mera, banoon main tere qaabil", "Main har roz guzarti hoon". It is not
perfect, and cannot be without a dictionary. Known misses: केसरिया comes out "Kesriya" (the rule
cannot tell it from kitna), Sanskritised words, and Marathi, Nepali and the other languages that
share Devanagari are read by Hindi's habits. Bengali's s/sh, Tamil's k/g and the long e and o of the
southern scripts lose a distinction. The Punjabi, Tamil, Telugu, Kannada, Malayalam, Gujarati,
Bengali and Odia samples in `tests/test_romanise.py` are recognisable; none has been read by a native
speaker. When LRCLIB has a Latin version of the same recording, `lyrics.fetch` prefers it.

## Not done

Tamil's separate letters for the sounds it writes with one; Bengali's inherent vowel after a
conjunct; Sinhala (a different block layout); a dictionary of the common exceptions, which would
fix Kesariya and its kind.
