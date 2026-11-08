# Data files

`ja_kanji_readings.tsv.gz` reads Japanese kanji for `spektr_audio/kanji.py`: words, verb and
adjective stems, and single kanji, with their readings in hiragana. It is built by
`tools/build_kanji_readings.py` from JMdict and KANJIDIC2, see "Kanji readings" below.


`<lang>_latin_to_native.tsv.gz` are word lists for twelve languages:
`bn_latin_to_native.tsv.gz` (Bengali), `gu_latin_to_native.tsv.gz`
(Gujarati), `hi_latin_to_native.tsv.gz` (Hindi), `kn_latin_to_native.tsv.gz`
(Kannada), `ml_latin_to_native.tsv.gz` (Malayalam),
`mr_latin_to_native.tsv.gz` (Marathi), `pa_latin_to_native.tsv.gz`
(Punjabi), `sd_latin_to_native.tsv.gz` (Sindhi),
`si_latin_to_native.tsv.gz` (Sinhala), `ta_latin_to_native.tsv.gz`
(Tamil), `te_latin_to_native.tsv.gz` (Telugu) and
`ur_latin_to_native.tsv.gz` (Urdu). Each is one row per line, a Latin
word, a tab, and the native spelling it most often takes. The files
are gzip text, in UTF-8, sorted by the Latin word.

| File | Words | Compressed |
|---|---|---|
| `bn_latin_to_native.tsv.gz` | 106,075 | 570,004 bytes |
| `gu_latin_to_native.tsv.gz` | 116,657 | 529,705 bytes |
| `hi_latin_to_native.tsv.gz` | 49,090 | 294,234 bytes |
| `kn_latin_to_native.tsv.gz` | 58,602 | 345,212 bytes |
| `ml_latin_to_native.tsv.gz` | 66,320 | 402,518 bytes |
| `mr_latin_to_native.tsv.gz` | 64,856 | 361,294 bytes |
| `pa_latin_to_native.tsv.gz` | 74,864 | 378,096 bytes |
| `sd_latin_to_native.tsv.gz` | 44,479 | 216,838 bytes |
| `si_latin_to_native.tsv.gz` | 46,285 | 273,657 bytes |
| `ta_latin_to_native.tsv.gz` | 79,221 | 449,762 bytes |
| `te_latin_to_native.tsv.gz` | 68,197 | 400,752 bytes |
| `ur_latin_to_native.tsv.gz` | 110,169 | 501,753 bytes |

Total about 4.5 MB, so every language is kept whole; no table was
cut to its most frequent words.

## Source

They are derived from Google's Dakshina dataset (version 1.0),
transliteration lexicons for each language, e.g.
`dakshina_dataset_v1.0/<lang>/lexicons/<lang>.translit.sampled.train.tsv`,
`.dev.tsv` and `.test.tsv`, from
`https://storage.googleapis.com/gresearch/dakshina/dakshina_dataset_v1.0.tar`.
The tar was streamed and only those 36 files were extracted; nothing
else was kept. Each of those files gives a native word, a Latin
spelling, and a count of how often that pair was seen. Each table
keeps, for each lower-case Latin word, the native spelling with the
highest count. Ties go to the more common native spelling overall.
The Hindi table is the old `hi_latin_to_deva.tsv.gz` under its new
name: it is identical but for the gzip header.

## Licence

Derived from the Dakshina dataset, which is licensed under
Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0).
These derived tables are shared under the same licence, with attribution
to the Dakshina dataset as its source. See
`https://creativecommons.org/licenses/by-sa/4.0/`.
The Dakshina dataset paper is Roark et al., "Processing South Asian
Languages Written in the Latin Script: the Dakshina Dataset"
(NAACL 2020).

## How they are used

`spektr_audio/romantonative.py` reads each table at first use and
keeps it in memory. A word found here is used as it stands. A word
not found goes through the spelling variants and then, for the Indian
scripts with letter rules, the letter rules. Sinhala, Sindhi and Urdu
have no letter rules here: an unknown word stays in Latin.

## Kanji readings

`ja_kanji_readings.tsv.gz` is derived from JMdict and KANJIDIC2, the property of the Electronic
Dictionary Research and Development Group (EDRDG), used in conformance with the Group's licence
(`https://www.edrdg.org/edrdg/licence.html`): Creative Commons Attribution-ShareAlike 4.0. The
JSON used was jmdict-simplified 3.6.2 (dictionary of 2026-11-02,
`https://github.com/scriptin/jmdict-simplified`). Kept: each common word's written form and its
first common reading, the stems of its verbs and adjectives, and each kanji's first on and kun
reading. This derived table is shared under the same licence, CC BY-SA 4.0.
