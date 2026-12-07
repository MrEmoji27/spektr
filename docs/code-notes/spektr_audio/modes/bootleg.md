# `spektr_audio/modes/bootleg.py`

Written for this project (see [the index](../../README.md)). Added 2026-10-08, redesigned the
same day. The brief: lyrics in the centre, Boot behind, blended so nobody says "it is just
Boot plus Lyric Line". Then: the spectrum bar to a side panel like Boot's, a boot of its own,
only the word being said lit (not a karaoke sweep; reverted 2026-10-09, see below), a terminal look, and Cyberpunk 2077 /
netrunner / Akira as the vibe.

It reads the same `LyricsView` (`Ctx.lyric`) as the other lyric modes. No lookup, no clock.
It only draws.

## The two acts

1. **Jack-in** (`_jack`, own to this mode, not Boot's POST). A full-screen start-up:
   `NETWATCH // BOOTLEG ICEBREAKER <version>`, then rows revealed two a beat (`_ROWS`):
   neural link, target (the song), ICE layers (the lyric lookup: lines, scanning, locked),
   sync, clock, display, runner (`boot.ADMIN`). Then a Breach Protocol: a 5x5 hex code
   matrix (`_matrix`) whose cells light along a seeded path as the buffer fills, a loader
   bar, `ACCESS GRANTED`, a short hold. About three and a half seconds. The `boot` state
   goes back to `None` and the terminal flashes in. A new, non-empty track after that boots
   again. A bare frame (banner snapshots) skips it. A resize starts it again, because
   `Ctx.scratch` drops state on a resize.
2. **The terminal.** `_layout` splits the window: the main window on the left (a double
   frame, a title bar with the song, a prompt line) and, from 76x12, a side panel.

## The terminal

- **The log.** One left-aligned line per beat (`_push`), scrolling up. Lines are what the
  analyser hears, in netrunner words (`_chatter`): daemons uploaded, ICE breached on an
  onset, band peaks, drums, key, tempo. Every `_AUTH_EVERY` lines the runner `zemo [ADMIN]` is
  granted a session. Dim, new lines glow, the whole log swells with `pulse`.
- **The letters: one fixed font.** `_FONT = "pagga"` (FIGlet, via `fonts` and Lyric Line's
  `_art_fit`): three rows tall, about four cells a character, and it keeps its size whatever
  the window. The user asked for "a fixed kind of font for this mode" after seeing the pixel
  letters scale to fill a 190x50 window and swallow the log. The first fixed font, ANSI
  Shadow (six rows), was "too big": the user wanted "small and compact like plain text".
  Pagga is the smallest face we ship that still reads as solid lettering. Others tried:
  `cyberlarge` (3 rows, ASCII, 154 wide for the same line), `ansi-compact` (111 wide),
  `future-smooth` (63 wide, thin lines, closest to plain text but weak on stand-out).
  Pagga fills the gaps between its letters with `░`. Drawn, that paper put every word in a
  grey box, and the burning word lit its whole box, not its letters. `_inked` turns `_PAPER`
  to blank and trims the art again, so centring sees only the letters. The underline starts
  and ends under ink, not under the gap before the word.
  `_art` draws it row by row, centred, a gap of two rows (one when short of room) so the
  underline fits. The word being said is hotter (`_BURN`, with the beat swell) and underlined
  with `━`; the other words sit at `_NEUTRAL`. The underline is a cue that does not depend on
  the theme's colours. Letters appear one by one (`_STAGGER_S`).
- **Fallbacks.** A word the font is too wide for (about sixteen letters in a 70-column window), or
  a character it cannot spell, drops to Lyric Line's pixel font at Bootleg's own `_fit`
  (scales 6 to 1, bold strokes from scale 2, `▓` shade blocks and solid `█` for the word being
  said), then to plain type. The fall is
  always downward.
- **The band.** The rows the letters use, plus `_PAD` (two) above and below, are cleared of log across
  the whole window. This is what makes the letters readable. The log runs above and below it.
- **The sweep (karaoke, again since 2026-10-09).** For a while only the word being said burned.
  The user had not asked for that and wanted karaoke back. `_sung` gives each character how
  much of it has been sung, 0 to 1, by cell width across the wrapped rows; `_sweep` turns that
  into a level, `_UNSUNG` (0.45) to `_BURN`, the sung part swelling with `_gain` so it flashes
  on the beat. Pixel letters turn solid `█` once sung, `▓` before. A line with no word timing
  (plain lyrics, `synced` false) burns whole.
- **The word.** `_hot` still finds the one word being said: it gets the underline `━`, and the
  prompt echoes it, `exec "WORD"`. The drawers keep a word-only path (`sung=None`) that nothing
  calls now.
- **The side panel** (`_side`). Boot's htop meters (`boot._meter`), a double frame, then a
  separator and info: BREACH TIME (the song's time left, from `duration` and `position`),
  tempo, key, ICE ARMED / BREACHED, the runner, and a hazard stripe stepping on the beat.
- **The alarm.** Both frames sit at `DIM` and flare to `HOT` with `pulse`.
- **Plain type.** A line the font cannot spell, or one too long for even the smallest letters:
  wrapped plain type on the same band, the word burning the same way (`_plain`). Notes
  (`[ WARN ] No lyrics found...`) use it too. The wait before the first line is `_loading`.
- A paused song dims everything and the prompt says `II paused`.

## Why it looks like this

The palette is a heat ramp: colour, not brightness. A dim log is not dim, it is olive. So
legibility comes from shape and from rank on the ramp, not from shade. Three tries failed
before this one: a log on every row (letters vanished into it), letters only where the
spectrum was low (worked, but ties the layout to the audio), a thin moat round the letters
(not enough). The band is what holds. The user tested it three times and said "the lyrics don't
stand out". First fix: bold strokes, dense glyph fill, solid blocks for the word being said.
Second fix: shade blocks for every word (glyph noise did not read as lyrics) and a line with
no word timing burns whole. `found.synced` in `ui/app.py` is whether the lyric file has
timestamps, so plain lyrics from lrclib, or lines spread evenly over the song, have no word
timing and used to burn nothing at all.

Bootleg ignores `lyric_line_font` (art fonts, user fonts and `plain`) and the backdrop
setting: the font is always `_FONT`, and the log is the backdrop. It used to
obey `plain`. A user with `plain` saved for Lyric Line then got tiny type in Bootleg, on a
red-only theme (ruby) where it was one colour. Brightness is the cue on such themes, so the
words not being said sit at 0.62 on the ramp and the word being said at the top.

## State

`ctx.scratch("bootleg")`: `grid` and `born` for the log, the `boot._ticks` clocks,
`stamp`, `daemons`, `n`, `steps`, `flash`, `index`, `track`, `age`, `boot`, and a seeded `rng`
(65; the matrix uses 2077). The same music draws the same picture.

## Tests

`tests/test_bootleg.py`: the jack-in and its reads of the lookup, a new song booting again,
the fixed font, the burning word moving along and underlined, an unsynced line burning whole, the side panel, the log
scrolling a row a beat, notes, plain type, loader bar, paused prompt, wide characters, every
size. Goldens are in `tests/golden/modes.json`. On Android too since 2026-11-04,
with the song read from the tablet's media sessions.

## Trying fonts (2026-10-09)

`_font()` reads `SPEKTR_BOOTLEG_FONT` each frame. If it names a font `fonts.load` knows (built-in or banner), the
line is drawn in it; otherwise Pagga. The user asked to test a few fonts; this lets them do it
without a code change or a setting. Shortlist given: Bootleg `ansi-compact`, `future-smooth`,
`rubifont`, `cybermedium`, `elite`; TTY `smslant`, `standard`, `mini`, `smshadow`, `rectangles`.

## Alphabet (2026-10-09)

The user tested fonts on a private preview page drawn by spektr's own engine and picked
**Alphabet** for Bootleg. `_FONT = "alphabet"`, a banner font, five rows, each letter drawn out of
copies of itself (an H of H's). It has lower case, so the line keeps its case. `fonts.load` finds it
in `BANNER_FONTS` (`fonts.known` would not, so the mode checks `load`). Pagga's notes above stay as
history; `_inked` still strips `░` for any font that has paper.

## Geist Mono, and plain (2026-11-05)

`_FONT` is `geist-mono` (was `alphabet`): Geist Mono in braille dots, see the fonts note. A font
key of `plain` (`PLAIN`, also read by TTY) is not a font: the line goes straight to `_plain`, the
terminal's own text, with no `bigify` letters and no warming of the next line. On Android it is the
picker's "terminal text" tile, offered on every screen since it always fits.

## Three zones (2026-11-05)

From `_ZONES_MIN_H` (18) rows of window, `_layout` cuts the main window into three: the log's
zone at the top (`log_h`, a fifth of the rows, the newest lines only, raised by `_LOG_ZONE` to be
readable), a `[ PAYLOAD ]` divider and the words' band (`lay["lyric"]`, a layout dict of its own
that every word drawer takes), a `[ SIGNAL TRACE ]` divider and the trace (`trace_h`, a fifth): the
waveform in braille, brighter on the beat. The user: "the bootleg visuals are being overshadowed by
the song lyrics". Before, the log filled the window and the words were drawn over it.

A line that does not fit the chosen font in its band tries `_FALLBACK` (Geist Pixel) before the
big letters and plain type. The Android picker tests fit against the band, not the window.
Under 18 rows nothing changes: one area, the log behind the words.


## Lines in another script (2026-11-08, Android)

With lyrics script "native" and an overlay to fill (the Android bridge), `_note` keeps a line that
has native letters, or is mostly CJK, Cyrillic or Greek (`_APP_SCRIPTS`: the grid could draw those,
but the app sets them in the picked font), in its own script (`st["native_line"]`, `LT.native_text`) and skips the
"cannot draw" refusal. `_native_band` cuts a dark band, `_NATIVE_BAND` (0.62) of the lyric zone's
height, out of the log and appends one overlay item with a ninth number, its height in rows; the
app's LyricOverlay draws such an item as one big block (`drawBlock`: as large as fits in up to three
rows, the sung clusters in the hot colour), in the font picked for Bootleg's native lines
(`EngineManager.stageFonts["Bootleg"]`) or the song's language's (`HERO_NAMES`). The desktop never
takes this path (no overlay). Tests: `test_a_native_line_goes_to_the_app_as_one_big_block`,
`test_a_grid_script_line_also_goes_to_the_app_in_its_font`.

## Faster (2026-11-08)

The user asked to optimise Bootleg. Measured with a song playing (scratch bl_prof.py): 1.51 ms a
frame at 190x50, 2.79 ms at 400x100. A third of it was the side panel's forty htop meters, one
Python call each (`boot._meter`, `_put`). `boot.meter_column` draws the whole stack in one numpy
pass, the same cells and levels (fuzzed against `_meter` over 5,000 random shapes, no mismatch); it
falls back to `_meter` for a tail of another length. The signal trace's per-column loop in `_zones`
became one comparison against a row index. After: 0.78 ms at 190x50, 1.18 ms at 400x100.
Goldens did not move. Boot's own meter grid uses `meter_column` too.

## `_native_band` on the desktop (2026-12-08)

With `ctx.stage` and `ctx.stage_apart` (Windows, pixels on sixel), a native-script line is not
handed to the terminal: `stage_sheet(ctx, "line")` plus `box` (row, col, rows, cols in the grid's
cells), no track, no backdrop, no paused tag. The box is the big band (62 % of the payload)
whatever `overlay_big` says: real text takes any size. The widget draws the line at the box's size
and paints only those cells; the frame, log and side panel go out as text round it. Reason: Windows
Terminal crams Tamil and the other Indian scripts once the sweep starts rewriting the line.
