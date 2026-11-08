# Data files

`hi_latin_to_deva.tsv.gz` is a word list for Hindi: one row per line,
a Latin word, a tab, and the Devanagari spelling it most often takes.
The file is gzip text, in UTF-8, sorted by the Latin word.

## Source

It is derived from Google's Dakshina dataset (version 1.0), Hindi
transliteration lexicons: `hi/lexicons/hi.translit.sampled.train.tsv`,
`hi.translit.sampled.dev.tsv` and `hi.translit.sampled.test.tsv`,
from `https://storage.googleapis.com/gresearch/dakshina/dakshina_dataset_v1.0.tar`.
Each of those files gives a Devanagari word, a Latin spelling, and a
count of how often that pair was seen. This file keeps, for each
lower-case Latin word, the Devanagari spelling with the highest count.
Ties go to the more common Devanagari spelling overall.

## Licence

Derived from the Dakshina dataset, which is licensed under
Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0).
This derived table is shared under the same licence, with attribution
to the Dakshina dataset as its source. See
`https://creativecommons.org/licenses/by-sa/4.0/`.
The Dakshina dataset paper is Roark et al., "Processing South Asian
Languages Written in the Latin Script: the Dakshina Dataset"
(NAACL 2020).

## How it is used

`spektr_audio/devanagari.py` reads it at first use and keeps the
whole table in memory (about 49,000 words, well under a megabyte
compressed). A word found here is used as it stands. A word not found
goes through the spelling variants and then the letter rules.
