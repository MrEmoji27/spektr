# `android/app/src/main/kotlin/dev/spektr/LyricOverlay.kt`

## LyricOverlay

Lyric lines in their own script, drawn over the grid with real shaping.

The grid holds one code point a cell. Many of the world's scripts do not fit: a conjunct is three
code points drawn as one shape, a vowel sign typed after its consonant is drawn before it, Arabic
letters join and run right to left. So the engine writes the Indian scripts in Latin letters and
refuses the rest, unless the lyric script is "native": then the Lyrics mode leaves those cells
empty and hands each line over as text ([EngineManager.overlayText], encoded
by spektr_android.Engine.overlay). This view lays each line on its cells with the platform's
text stack, which shapes Malayalam, Arabic, Thai, Khmer, Devanagari and the rest through the
system's Noto fonts, right to left where the script is.

The karaoke sweep is a clip, not a colour per character: the whole line in the low colour, then
again in the high colour clipped at the end of the last sung cluster. A colour change inside a
conjunct would break its shaping; a clip leaves the shapes whole. The sweep moves a whole cluster
at a time, and clusters are cut by the same rule as the engine's (lyrictext.clusters), so the
count it sends lands on the same letter here.

## onDraw

The engine's count of lit clusters, snapped here on the text drawn (the sweep setting).

Field 8 is the line itself; a 9th number after it is a height in rows: a big block.

## blockKey

Bootleg's native line: one big block, laid out once per line and size.

## drawBlock

A line in its own script as large as fits [w] x [h] in up to three rows, centred, the first
[sung] clusters in [hi] and the rest in [lo] (a clip per row, reaching past the row's box for
the marks above and below, as LyricStage does).

## blockFace

What each lit pass covered (left, right, bottom), to undo its reach into the next line.

The lit pass reaches half a line down for marks below (matras), and so lit the top of
the next line's own letters too (the top half of a big Japanese い, 2026-11-08): put its
unsung letters back in the low colour, drawn alone so the lit line's marks stay lit.

The engine wraps by an estimate of the width; a line that came out wider is narrowed to
its cells rather than run into the next column.

Right-to-left scripts (Arabic, Persian, Urdu) are read from the right: the sweep is too.

## litClusters

The char index where cluster number [n] ends, by the engine's rule (lyrictext.clusters):
a code point joins the cluster before it when it is a mark or a joiner, or a letter
after a virama.

How many clusters of [text] are lit at [frac] (a share of the line) under the sweep setting:
"smooth" as it comes; "line" all once begun; "word" the nearest word end, so a word is lit
whole or not at all. A line with no spaces goes on cluster by cluster.

Word ends as cluster counts: the count up to each space, and the end.

The word the sweep is in lights whole at once: the next word end at or past
the sweep. A share already on a word end (the engine snapped it) counts as on
it, within a third of a cluster, since the engine counts cells and the app
clusters. (Nearest end, until 2026-11-08, lit each word only half way through.)

