# `spektr_audio/kanji.py`

Written for this project (see [the index](../README.md)). Added 2026-11-08.

## Why

The Android second line puts a Latin reading under each line in another script. Japanese lines
nearly all have kanji, and kanji need a dictionary: before this, a kanji line got no reading, so a
Japanese song showed one reading (a kana-only line) and then none. The user filed that as a bug.

## How

`to_kana(text)` walks the line. At a kanji it takes the longest thing the table knows:

1. a word as written (`w` rows: 君, 夜空, 美しい) and its reading;
2. a stem (`s` rows): a verb or i-adjective up to its ending, with the kana that may follow it.
   Godan verbs list their row (歩 + かきくけこい is ある), ichidan verbs and adjectives take any
   kana (食べ, 美し). The kana after a stem ride along as the ending: 歩いて is あるいて. When two
   stems fit, the narrowest ending list wins (行 before っ is 行く, not 行う);
3. one kanji alone (`k` rows, KANJIDIC2): its kun stem before kana, else its on reading.

Words come out apart; kana right after a noun lose a leading particle to a word of their own
(の, を, が, は, に...), so `romanise.kana` writes は as "wa". 々 repeats the reading before it.
A kanji in none of the three makes the whole line `None`.

## The table

`data/ja_kanji_readings.tsv.gz`, about 214 KB, built by `tools/build_kanji_readings.py` from
JMdict and KANJIDIC2 (EDRDG, CC BY-SA 4.0) as jmdict-simplified JSON. Common words only (about
18,000): the full dictionary is ten times the memory on a phone for words songs rarely use. A
prefix or suffix reading loses to the word (街 is まち, not がい), and a short hand-picked list
(`PREFER`) puts song readings first (空 is そら, not から). Loads in about 25 ms, once.

## How good

Measured 2026-11-08 on ten J-pop songs from lrclib (local run, words not kept): 468 of 468 kanji
lines got a reading; 24 of 1,009 kanji lookups fell back to a single kanji's reading, the weak
case. Readings were not checked against a romaji reference: none was at hand. Expect wrong
readings where a kanji has several and the word is not in the common set.
