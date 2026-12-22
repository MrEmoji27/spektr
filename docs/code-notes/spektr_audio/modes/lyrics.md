# `spektr_audio/modes/lyrics.py`

Written for this project, not moved out of code (see [the index](../../README.md)).
Rebuilt 2026-09-29 to look like the lyric views of Spotify, Apple Music and YouTube
Music: a list that scrolls, not three lines.

## What it draws

The mode gets one `LyricsView` (`Ctx.lyric`, built by `app.lyrics_view`) and never
touches the network or the clock. In the `ready` state:

- **A scrolling list.** Every line is word-wrapped to a column (up to 72 wide,
  centred on the screen, text left-aligned like the apps) with one blank row
  between lines. The line being sung sits at 40% of the height. The lines around
  it fade with their distance (`_lit`: 1.0, then 0.4, then a floor of 0.2) and
  the ones already sung are a shade dimmer than the ones to come.
- **A smooth scroll.** The display index chases the real one with a
  `_SCROLL_TAU` (0.16 s) ease, so a new line glides up instead of jumping.
  It leaves `SCROLL_LEAD_S` (0.3 s) before the line is sung (`lyrics.scroll_index`), so the line
  has nearly arrived when its first word lights; only the scroll is early, never the light.
  A waiting line is never brighter than an unsung one: it would dim as its turn came. A jump
  of more than `_SNAP` (6) lines is a seek and snaps. Rows are whole cells, so the
  glide is a few row steps, not a pixel slide; a terminal cannot do better.
- **The sweep.** The current line's characters up to `progress` are fully lit,
  the rest lit less (the karaoke fill), and the whole line breathes with the beat
  and the level (`_gain`).
- **Gaps.** A timed blank line in the lyric is an instrumental break. While it is
  current the mode draws three dots `● ● ●` that fill as it passes, like the apps
  do; the intro before the first line is the same dots, filling toward the first
  line, with that line dim below.
- **A header and a footer** when the terminal is 8 rows or more: the song at the
  top, `II paused` at its right when the player is paused; at the bottom a thin
  bar (`▬`) and `m:ss / m:ss` when the position comes from the player
  (`exact`), else a dim note (`timing estimated: [ and ] to adjust`), and for plain
  lyrics `plain lyrics, scrolled by the song's length`.

Plain (untimed) lyrics use the same list. The app spreads the lines evenly over
the song's length when it is known (else one line every 4 seconds), so they
scroll roughly with the song and are labelled as plain.

## The other states

`off`, `waiting`, `searching` and `none` draw one short sentence, centred
(`_MESSAGES`), with the song name on the top row when there is room. Unknown
states read as `off`; a view of `None` reads as `off`. A terminal under 20x6 draws
nothing. Wide characters (CJK) are drawn: see [`lyrictext`](../lyrictext.md). A song in
a script spektr cannot draw gets one sentence (`_undrawable`, worked out once per song).

## Cost and audit

The wrapped lines are cached in the mode's scratch by (words, width). A frame is
mostly `numpy` ramp lookups per visible row. The audit's "moves on steady input"
check passes because the sweep and the glide never settle in its window; the mode
is desktop only (`modes.DESKTOP_ONLY`) because it needs the media session, which
Android does not have.

## Lyrics script (2026-10-03)

`ctx.lyric_script` (`original` or `english`, from `settings.lyrics_script`, handed over by the widget) is
read by `_latin(ctx)` and passed to `safe_text` for every line, the song title and the messages.
`_wrapped` keys its cache on it too, so flipping the setting redraws at once. Both lyric modes
share this. See [`lyrictext`](../lyrictext.md), [`indic`](../indic.md) and [`romanise`](../romanise.md).

## Barebones

With `ctx.bare`, the display jumps to the new line instead of gliding (`_SCROLL_TAU`).

## The lyric family, and its guards (2026-10-09)

The four lyric modes (Lyrics, Lyric Line, Bootleg, TTY) are one group, `lyric` (it was `lyrics`):
the picker label, the loadout label, `dissolve.ENTRANCES`, the name-card kinds and one name-card
font (`alligator2`) all key on it. `LYRIC_MODES` still says which modes need the lookup;
`tests/test_lyric_family.py` checks the two agree.

- `_finite(value, default)`: every progress, position and duration a lyric mode reads goes through
  it. A player can report NaN; `int(nan)` crashed Lyrics' clock, Bootleg's breach timer and TTY's
  buffering dots, and a NaN progress reached the colour ramp. Found by fuzzing all four with
  hostile views (NaN, infinities, out-of-range indexes, emoji, combining marks, control characters,
  300-letter words, resizes): 480 runs, 0 problems after.
- `_words_key(lines)`: the caches (`_undrawable`, `_wrapped`) key on the words, `(len, hash)`, not
  on `id(lines)`. The app built a new tuple every frame, so those caches never hit and the whole
  song was rescanned 60 times a second. The app side is fixed too: `Spektr._lyric_rows` builds the
  words, times and pairs once per song and length.

## Native overlay, align, no foot note (2026-11-07)

`ctx.overlay` (a list, from the Android bridge when lyric script is "native"): a line with
`LT.has_native` is not drawn into the grid; `_overlay` appends `(row, col, cells, text, lo, hi,
sung, align)` and the app shapes it (LyricOverlay.kt): low colour whole, high colour clipped at
`sung` clusters, from the right in a right-to-left script. Nothing is refused in native.
`ctx.lyric_align` (`_align`, `_x`): left (as always), centre, right, for the lines, the dots and the
song's name; "II paused" takes the far side. The foot note ("plain lyrics...", "timing
estimated...") is gone: it was noise. The time and the bar stay.

## What the app had and the terminal did not (2026-11-14)

The Android app grew a lyrics page: sweep, word pop, second line, timing, a chorus that glows.
What cells can do is in; what they cannot is not.

- **The sweep** is not this file's business. The app snaps `progress` before the mode sees it
  (`lyrics.snap_sweep`, setting `lyric_sweep`). So every lyric mode follows it for free.
- **Levels.** Unsung 0.40, sung 0.82 (`_UNSUNG`, `_SUNG`). Sung used to be 1.0. It came down so
  two things have somewhere to go: the pop and the chorus.
- **Chorus.** `_repeats` counts how often the same words came before. Each time adds 0.06, three
  times at most (`_CHORUS`). The fourth chorus is at full light.
- **Word pop** (`_pop`, `ctx.lyric_pop` "glow" or "jump": cells cannot hop, so jump glows here). A word pops once, the moment the sweep's head
  reaches it: its sung cells at full light, its unsung cells lit 0.35 ahead. It cools in 0.32 s
  (`_POP_S`, the app's number). Under the line sweep the whole line pops once. A row with no
  spaces (Japanese, Chinese) pops a character at a time (`_word_cells`). State is per line:
  `st["pops"]`, cleared when the line changes.
- **Second line** (`ctx.lyric_reading`). `_song_notes` wraps `_reading(line)` to the column, once
  a song. `_offsets` counts those rows, so the list scrolls right. Drawn under the line, dim,
  never swept. A Latin line has none. Off under the Android overlay: the app draws its own.
- **Not here:** the hop ("jump"), the kick swell, the lyric size. Cells do not move or scale.

## The pop and the reading, for the other lyric modes (2026-11-14)

The pop and the reading went to the other lyric modes the same day. Two
helpers here do it, so six modes do not each grow their own.

- **`pop_sweep(ctx, row, chars, sung)`**. Every mode already has `sung`: per letter of a row, 0
  to 1. This hands back the same shape with the pop on it. A sung letter rests at 0.70 of the
  sweep (`_SUNG_SHARE`: the 0.82 level, said as a share). The word the head has just reached is
  at 1, its unsung letters lit to 0.58. It cools in 0.32 s. A word pops once. The mode lights by
  what comes back, with its own formula. Pop off, or no timing: `sung` comes back untouched, the
  same object. That is why no golden moved.
- It keeps its state in `ctx.scratch("lyric_pop")`, keyed by the line's index and the row.
- A mode that counts in cells, not letters, passes `cells_of(row)`: a wide character twice.
- Lyric Gonio and Lyric Rain's dot path count one extra letter number for each row's end. They
  pad the words to match (`big.ljust(chars)`, `" ".join(rows) + " "`).
- What the modes still use raw `sung` for: TTY's typing (a letter shows once its singing starts)
  and Bootleg's solid-or-shade glyph. The pop only moves the light.

- **`reading_for(ctx, lines, index)`** is the reading of the line being sung, or "". Empty when
  the setting is off, when the script setting already writes Latin, or when the reading is the
  line itself (Indian scripts, which are drawn in Latin anyway). Kept per song.
- **`reading_row`** puts it on one row, centred, the row cleared.
- Where each mode puts it: Lyric Line two rows under the last drawn row; Bootleg on the last
  row of the words' window, on a cut strip; TTY as a `"reading"` item after the block, which
  the cursor ignores; Lyric Gonio under its foot text; Lyric Rain on the last row.
- Not in the dot paths (Rain in dots, Gonio writing the line). A row of type in a frame of dots
  stops it going out as pixels. And a line with a reading is in a script the dot font does not
  have, so those paths do not draw it anyway.

## `dot_light`, `DOT_WAIT` (2026-12-22)

A break's dots do not take `_gain`. The gain jumps from its lowest to its highest in one frame, on the
beat, then falls away. On a line of words that reads as breathing. On a dim dot it moved the light a
step or two of the stage's 21, with nothing between: a blink. 0.36 is the middle of where the swell
used to carry a waiting dot. Pause still dims them in Lyric Line and Lyric Rain. `render/stage.py` and
`LyricStage.kt` hold the same number; `tests/test_lyric_parity.py` checks all three.
