# `spektr_audio/fonts/__init__.py`

Written for this project (see [the index](../../README.md)). Added 2026-10-03 for the
fonts of [Lyric Line](../modes/lyric_line.md).

## What it is

Two small font readers and the 26 font files they read. No dependency: the FIGlet
reader is about a hundred lines, the TheDraw reader about fifty. pyfiglet exists, but it
reads only FIGlet, it is one more thing to install on every platform and in the APK, and
the whole job fits on two screens. The files sit beside the code and ship in the wheel
(`[tool.setuptools.package-data]` in `pyproject.toml`), the exe (`collect_data_files` in
`packaging/spektr.spec`) and the APK (the sync script copies the whole package).

`FONTS` (17 lyric fonts) maps a setting key to a label and a file. Its order is the order of the setting
(`config.LYRIC_LINE_FONTS`, which also has `pixel` first and `plain` last; a test keeps
the two lists in step). `BANNER_FONTS` (350 patorjk fonts) is a separate dict used only by
banner name cards; the name cards draw in `ui/namecard.py`'s CARD_FONTS (RubiFont, miniwi). `load(key)` reads
a font once and keeps it, checking both dicts. `render(key, text)` draws one row of words
and keeps the last thousand. Both return None rather than raise: a bad or missing file means
Lyric Line falls back to its pixel font, not a crash.

## The result: `Art`

Every font draws into the same thing.

- `chars`: the characters, an (h, w) array of code points, `SPACE` where empty.
- `ink`: the shade of each character, 0 to 1, which goes through the theme's ramp. Always 1
  for a FIGlet font.
- `owner`: for each column, which character of the text it belongs to. The sweep and the
  rise in Lyric Line read it.

Blank rows and columns are cut from every edge (`_trim`), so a block centres on what can
be seen.

## FIGlet (`.flf`) and TOIlet (`.tlf`)

The format is text. The first line is the header: `flf2a` (or `tlf2a`) and then, with no
space, the *hardblank* character; then the height, the baseline, the longest line, the old
layout, the number of comment lines, and optionally the print direction, the full layout and
the count of tagged characters. TOIlet files may have no hardblank at all.

After the comments come the glyphs, `height` lines each, for ASCII 32 to 126 and then
seven German letters (Ä Ö Ü ä ö ü ß). Every line ends with an *endmark*, usually `@`; the
last line of a glyph ends with two. `_take` reads the endmark off the first line, cuts one
from every line and a second from the last, and keeps the glyph's own trailing spaces.
Anything after the required glyphs is *code-tagged*: a line with a character code
(decimal, `0x` hex, or octal with a leading 0) and then the glyph. That is how fonts
carry Latin-1. Negative codes are skipped.

### Joining letters

FIGlet does not just put glyphs side by side. The layout says how close they go:

- **Full width** (old layout -1): side by side.
- **Kerning** (old layout 0, or full layout bit 64): slide the next glyph left until some
  row would touch.
- **Smushing** (full layout bit 128): one column further, where the two touching
  characters merge. Which pairs merge is set by six rule bits: 1 equal characters, 2 an
  underscore gives way to `| / \ [ ] { } ( ) < >`, 4 the later class in `| /\ [] {} () <>`
  wins, 8 opposite brackets make `|`, 16 `/\` makes `|`, `\/` makes `Y`, `><` makes
  `X`, 32 two hardblanks make one. With no rule bits it is *universal* smushing: the
  later letter wins, except over a hardblank.

With no full layout, the old one stands in: 0 means kerning, -1 full width, and a
positive value means smushing with `old & 31` as the rules. That `& 31` drops the
hardblank rule; FIGlet itself does the same. Glyphs one column wide never smush. A
hardblank prints as a space but never merges, which is how a font keeps a gap open.

`_overlap` finds how far the next glyph may slide: for each row, the left side's trailing
spaces plus the right side's leading spaces, plus one if the two edge characters smush;
the least over all rows; never more than the row so far. `render` then overlays the
columns, merging where both are drawn. Checked against pyfiglet on Slant Relief,
Cyberlarge, Def Leppard, Kban and Lean: the same, character for character. Colossal
differs only in the word gap, because patorjk widened the space in his copy of the font.

Vertical layout bits (256 and up) are ignored. Lyric Line stacks rows itself.

## TheDraw (`.tdf`)

TheDraw was a DOS ANSI editor; BBS artists drew fonts in it. A `.tdf` file is binary: 20
bytes of header (`\x13TheDraw FONTS file\x1a`), then fonts, each starting
`55 AA 00 FF`, a name, a type (0 outline, 1 block, 2 colour), a letter spacing, a data
size, and 94 two-byte offsets for `!` to `~` (`FFFF` means missing). A glyph is a width
byte, a height byte, then cells row by row: a character byte (code page 437), and for
colour fonts an attribute byte (low four bits the colour of the character, the next three
the colour of the cell). `\r` ends a row, `\0` ends the glyph. Only the first font in a
file is read; spektr's two files hold one font each, cut from patorjk's bundle. Outline
fonts are refused: their bytes are a drawing language, not cells.

The colours are the sixteen CGA colours, and they would fight every theme. So
`_shades` ranks the colours a font uses by brightness and spreads them from 0.45 to
1.0, black staying 0. A font made of dark blue, magenta and light blue becomes three
steps of the theme's ramp, in the same places. The darkest step is 0.45, not 0, so no
layer disappears.

A cell can have one colour in front and another behind. spektr cannot paint "the theme's
background" from a mode outside transparent themes (a background of 0 is the ramp's low
colour), so `_flatten` makes every cell one character and one shade when the font loads:
a blank with a colour behind becomes `█` in that colour; black ink over a colour turns the
block over (`▀` becomes `▄` in the colour behind, `░` becomes `▓`); `░` over a colour is
mostly that colour, so it becomes `▓` in it; anything else keeps its character and its ink.
The two-tone detail inside a half block is lost; the letter shapes and the light and dark
layers stay.

A space in a TheDraw font has no glyph. It is a third of the average letter width,
at least two columns. Letters are `spacing` columns apart.

## Spelling a line: `prepare`

A font lacks things. `prepare` walks the line and, for each character, tries the
character, then without its accent, then its capital, then the capital without the accent,
then its small letter. The first one the font can draw wins. A glyph that is all blanks
does not count as drawable (some fonts leave lower case empty). Punctuation the font
lacks is left out. A letter or digit it lacks means the font cannot spell the line, and
Lyric Line falls back. Both TheDraw fonts have letters only, so a line with a digit in it
goes to the pixel font.

## The fonts and who made them

All from patorjk.com's Text to ASCII Art Generator, as it served them on 2026-10-03.
Each FIGlet file keeps its header and comments, which carry the credits and any terms.
The TheDraw files carry no credits at all; the table says what is known.

| Font | File | Made by |
|---|---|---|
| Slant Relief | `slant-relief.flf` | Nick Bryant |
| Terrace | `terrace.flf` | AJN |
| Tmplr | `tmplr.flf` | Eugene Ghanizadeh Khoub |
| ANSI Compact | `ansi-compact.flf` | Loic Cressot (MIT) |
| Future Smooth | `future-smooth.tlf` | Sam Hocevar, smoothed by John Goodliff |
| Colossal | `colossal.flf` | Jonathon (jon@mq.edu.au), patorjk |
| Cyberlarge | `cyberlarge.flf` | Lennert Stock, converted by Kent Nassen |
| Def Leppard | `def-leppard.flf` | Hanspeter Niederstrasser |
| Kban | `kban.flf` | Randy Jae Weinstein |
| Lean | `lean.flf` | Glenn Chappell |
| Acidtronics | `acidtronics.tdf` | TheDraw font; the file names no author |
| Adome | `adome.tdf` | TheDraw font, the blue one of its five colourings; no author named |
| ANSI Shadow | `ansi-shadow.flf` | unknown |
| Delta Corps Priest 1 | `delta-corps-priest-1.flf` | CoSMiC cHiLD |
| DOS Rebel | `dos-rebel.flf` | Valerie Mates, after Ron Bliss |
| Bloody | `bloody.flf` | converted by patorjk |
| Electronic | `electronic.flf` | Derek Lemay |
| The Edge | `the-edge.flf` | after TheDraw's `THE_EDGE.TDF` |
| Shaded Blocky | `shaded-blocky.flf` | Jäger |
| RubiFont | `rubifont.flf` | RubixTW |
| Elite | `elite.flf` | unknown |
| Calvin S | `calvin-s.flf` | unknown |
| Pagga | `pagga.flf` | Sam Hocevar and pagga |
| Graffiti | `graffiti.flf` | Leigh Purdie and Tim Maggio |
| Sub-Zero | `sub-zero.flf` | Sub-Zero, converted by MEPH |
| Poison | `poison.flf` | Vinney Thai and David Issel |

To add a font: drop the file in this folder under a lowercase hyphenated name, add it to
`FONTS` and to `config.LYRIC_LINE_FONTS`. The tests read every bundled font and spell a
line in it, so a font that cannot do lower case or breaks the reader shows up at once.

## Constants

| Name | What it is |
|---|---|
| `FONTS` | key to (label, file); 17 lyric fonts; its order is the order of the setting |
| `BANNER_FONTS` | key to (label, file); 350 banner fonts from patorjk; kept for fonts.render; the name cards no longer pick from it |
| `_CGA` | the sixteen CGA colours as (r, g, b), for ranking a TheDraw font's colours by brightness |
| `_TWINS` | typographic marks folded to their plain twins before spelling |
| `_REQUIRED` | the characters every FIGlet font has, in file order: ASCII 32 to 126, then Ä Ö Ü ä ö ü ß |

## Banner fonts (2026-10-05)

BANNER_FONTS grew from the 17 lyric fonts to 353 patorjk fonts (downloaded 2026-10-04). They
are separate from FONTS so modes can pick unique fonts for name cards without affecting lyric
rendering. The test `test_every_font_file_is_registered_and_every_registered_font_is_a_file`
checks the union of both dicts.

KEY FIX: `fonts.load()` previously checked only FONTS; it now checks `FONTS.get(key) or
BANNER_FONTS.get(key)`. Without this fix, all 353 banner font lookups failed silently and
fell back to lyric fonts.

## Your own fonts (2026-10-03)

The user: "make it easier for people to add fonts for the lyric mode". Adding one used to mean
a file in the package and a line in `FONTS` and `config.LYRIC_LINE_FONTS`. Now a file dropped
into `user_dir()` (`fonts` beside config.json) is enough.

- `load_user_fonts(config_dir)` reads the folder: every `.flf`, `.tlf`, `.tdf` (any case), sorted
  by name. Key `user:<stem in lower case>`, so a user font never shadows a built-in one. A file
  is kept only if it parses and can draw "Lyrics"; otherwise it goes to `REJECTED` with a reason
  (not a font, no usable letters, a second file with the same stem, over `USER_MAX_BYTES`, 4 MB).
  It clears the `load` and `render` caches, so a changed file is read again.
- Called on mount and on `r` (`Spektr.action_reload`, which reports the count and any skipped
  file). `spektr --list-fonts` calls it too and prints both lists, the folder and the skips.
- `known(key)`, `label(key)` ("Retro Block (yours)" from `retro_block.flf`). `load` reads a user
  font from its path.
- `config.Settings.clamp` keeps any `user:<name>`, even one not loaded yet: the folder is read
  after the settings, and a deleted font must not rewrite the saved choice. Lyric Line draws an
  unknown key in pixel letters (`fonts.known` fails, the pixel path runs); the settings row shows
  it as Pixel.
- `ui.app.lyric_fonts()` is the row's list: pixel, the built-in fonts, the user's, plain last.
  The row's note names the folder.

Tests: `tests/test_user_fonts.py`.

## Checked against real files (2026-10-03, the same day)

The user: "check the newly added font feature". Run against a folder of awkward files:

- **A BOM** (Notepad, some editors) made the FIGlet header read as `﻿flf2a`, so the font was
  called "not a font". `Figlet` decodes `utf-8-sig` now, and strips the BOM before the latin-1
  fallback too.
- **Zip-compressed fonts.** The FIGlet format allows a font file to be a zip archive, and font
  packs ship them that way; they were rejected. `_parse` opens a file that starts `PK`
  and reads the first file inside, if that is under `USER_MAX_BYTES` (no zip bombs).
- **Parsed twice.** The scan parsed every file to check it, then `load` parsed it again on use,
  about 7 ms each. The scan keeps what it parsed (`_PARSED`) and `load` returns it. The scan builds
  its lists aside and swaps them in at the end, so a reader never sees them half full, and the
  app runs it in a worker thread at start (`Spektr.on_mount`): three hundred fonts no longer hold
  up the first frame. `r` still runs it in place, so its report is exact.
- Fine already: CRLF files, `.FLF` and `.TDF` in capitals, Japanese and accented file names,
  TOIlet fonts, a font too wide for the window (drawn in pixel letters until the line fits),
  a changed file (read again on `r`), a deleted one (gone on `r`; until then the parsed font is
  still in memory and keeps working). Subfolders and other files are ignored.
- A font that lacks a character the line needs (Elite has no digits) draws that line in pixel
  letters, exactly as a built-in font does.

## The folder is made at start (2026-12-09)

`load_user_fonts` runs at every start (a worker in `Spektr.on_mount`) and now makes
`<config>/fonts` if it is missing. The help sends people there for FIGlet files and their own
.ttf/.otf, and nothing made it: the user found no folder and had to make it by hand.
