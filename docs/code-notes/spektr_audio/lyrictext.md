# `spektr_audio/lyrictext.py`

Written for this project, not moved out of code (see [the index](../README.md)).
Added 2026-10-03. Planned in `docs/superpowers/specs/2026-09-30-lyric-engine-and-now-line-design.md`.

## Why

The screen is one code point per cell, and the writer decodes the whole grid as one UTF-32
string, so cell index equals string index. The lyric modes used `len(text)` as a width
everywhere. That is right for Latin and wrong for Chinese, Japanese and Korean, whose
characters take two columns: one such character slid every cell after it out of place. So the
modes turned them all into `?`.

## What a wide character is

A character whose `east_asian_width` is `W` or `F` is **wide**. It is drawn in its own cell and
the next, and the next cell holds U+200B (a zero-width space, `ZWSP`). A terminal draws the wide
glyph over two columns and the space as nothing, so the cell model and the terminal agree on
where the cursor is. This was checked by hand in the user's Windows Terminal on 2026-09-30
(Japanese, Chinese and Korean, plus decomposed accents). It is not checked on any other
terminal.

## What is in it

- `normalise(text, latin=False)`: NFC; the Indian scripts become Latin letters (`indic`), and with
  `latin` Russian, Greek, Korean and Japanese kana do too (`romanise`); control, bidi and other
  format characters, and accents that did not compose, are dropped; every run of spaces (an ideographic space too) is one space; wide
  symbols such as emoji are dropped; a letter in a script spektr cannot draw becomes `?` (one
  cell), so a stray Arabic word in an English song cannot throw the row out of line.
  `lyrics.safe_text` is this.
- `script_of(ch)`, `classify(text)`: LATIN, CYRILLIC, GREEK, CJK (kana, han, hangul, bopomofo),
  INDIC (the nine Indian scripts), OTHER (anything else that is a letter) and NONE. By Unicode
  name, cached.
- `undrawable(lines)`: the message `UNDRAWABLE` when more than half the letters in a song are
  OTHER (Arabic, Thai...), else `None`. The Indian scripts are not OTHER: they are
  written in Latin letters. The modes ask once per song.
- `width(text)`, `layout(text)`, `clip(text, cells)`: display width in cells, the cells (a code
  each, with the partner after a wide character), and the start of a string that fits.
- `wrap(text, cells, rows)`: word wrap by width. A word longer than the row breaks wherever it
  fits, which is how a line with no spaces wraps. A wide character is never split from its
  partner. For Latin it is the old algorithm with `width` for `len`: a test compares the two on
  random text.
- `put(codes, cidx, row, col, text, colours)`, `centre(...)`: write one row. `colours` is one
  entry per cell.

## The rules that matter

1. **The cell count is the width**, always (a test on random text).
2. **A wide character's partner has the same colour index.** The writer merges runs by colour
   key; two keys would split the pair, and the second run's `MOVE` would land inside a wide glyph
   and erase half of it. `put` forces the partner to the colour of the first cell. A test runs a
   real frame through `render.direct.Screen` and checks that no colour escape ever sits between
   a wide character and its partner.
3. **Nothing wide is cut at an edge.** A pair cut by the left or right edge of the grid is
   dropped whole (a test, over random text and positions).
4. **Latin, Cyrillic and Greek behave as before.** The goldens did not move. The one change:
   runs of spaces in a track title now collapse to one.

## What still does not work

- **Drawing Indian scripts, Thai and any script where marks ride on a base letter in their own
  letters**: needs a cell that holds more than one code point, which is a change to the render
  core. Not in 0.6.5. The C++ rewrite should have it from the start. The Indian scripts are
  written in Latin letters instead; Thai shows the message.
- **Arabic**: not predictable per cell (the terminal shapes and reorders by itself), and probably
  worse still when every character has its own colour. It shows the message.
- **Emoji** are dropped.
- **Linux and macOS terminals** are untested.
- **The Textual path**: while a panel or a banner is open, or on a transparent theme, the frame
  goes through Textual's strips instead of the direct writer (`widget._painting_directly`).
  Rich counts a wide character as two columns and U+200B as none (checked), so a pair is two
  cells there too. Not yet looked at in a terminal.

## Speed (2026-10-03)

The Lyrics mode spent most of its frame here, in Python loops over every character of every
line, every frame. Now: `is_wide`, `width` and `layout` are cached (`lru_cache`), an all-ASCII
string skips the per-character width check in `width`, `layout` and `clip` (no ASCII
character is wide), and `put` runs its per-cell pair check only when the line holds a wide
character. `layout` hands back a read-only array, because the cache shares it. Same cells,
same colours: the goldens did not move. Lyrics went from about 1.2 to 0.6 ms a frame at 140x40.

## Native script (2026-11-07)

For a renderer that shapes text itself (Android, lyric script "native"). `has_native`: letters the
grid cannot draw (Indian scripts and every OTHER script not in `_NOT_NATIVE`).
`native_text`: NFC, joiners kept. `clusters`: a base, its marks and joiners, and a letter a virama
ties on; Android's `LyricOverlay.clusterEnd` cuts by the same rule, so the sweep's cluster count
lands on the same letter. A ZWNJ does not pull the next letter in (Persian). `native_width`
(`NATIVE_CELLS` 1.6 a cluster, an estimate the renderer corrects), `native_wrap`, `native_progress`.
`own_script_share`: letters not Latin, for the lookup's "the song's own script" (kana count).

## `language` (2026-11-08)

The song's language by its letters, a short code ("ja", "zh", "ko", "hi", "ta", "te", "ml", "ru",
"el", "ar", "th"...) or "" for Latin. Counts letters per Unicode block over the words; the
title only when the words have no letters at all. Kanji with any kana is Japanese. Latin wins
when there are more than twice as many Latin letters as any other kind, so a romanised song is "".
Used by the Android app's name easter egg.

## Bounded caches (2026-11-09)

`_normalise` holds 512 entries and `width` 2048, both keyed by a lyric line's text. A song's lines
fit many times over; a long session no longer keeps every line of every song it ever showed.

## `mend_wide` (2026-11-24)

The stray kana of 2026-11-21 (Lyric Line, a Japanese song, letters left on screen for seconds).
Cause: the morph (`dissolve.blend`) moves cells one by one, so a wide character can land without
its ZWSP partner (65 in one frame, measured). The terminal then draws it two columns wide and
pushes the rest of its run one cell right; the writer believes the old cells, so ghosts stay
until those cells change. `mend_wide` blanks a wide character with no partner and a partner
with no character. One compare when a frame has no wide character (braille and blocks are below
the test); about 40 us on a Japanese frame. The widget runs it on every frame.

## `term_width` (2026-11-24)

How far a terminal moves for text it shapes itself (`render.direct.Screen.text_over`): every code
point but Mn, Me and Cf, two for a wide one. Windows Terminal was asked where the cursor landed
after 39 lines in 17 scripts (a probe that printed each and asked for the cursor): 35 exact, the rest one cell
out. Counting clusters was 2 to 5 cells short on a Hindi line, so native lines sat off centre.
