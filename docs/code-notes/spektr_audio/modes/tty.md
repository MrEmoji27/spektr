# `spektr_audio/modes/tty.py`

Written for this project (see [the index](../../README.md)). Added 2026-10-09. The user asked for a
Bootleg rework that focuses on "the terminal and the lyric". A first try, Bootleg Shell (shell
history inside Bootleg's frame and font), was "too similar to bootleg" and was deleted. The user
then picked a bare green tty, and Small, the classic `figlet` font, for the line being sung. It is
a trial: desktop only, not synced to Android.

It reads the same `LyricsView` (`Ctx.lyric`) as the other lyric modes. No lookup, no clock. It only
draws.

## What it is

A real terminal, nothing dressed up. No frame, no boxes, no jack-in.

- **The title bar.** Rows one and two, from 10 rows tall up (`_TITLE_MIN_H`): a terminal
  emulator's title row and a `─` window edge that flares on the beat. Left, three window dots;
  centre, `zemo@spektr: ~ — play — 100×28`, the real cell count; right, one item of `_facts`,
  moving on every `_BEATS_PER_ITEM` beats (a bar). The user asked for it "niche and technical
  and about spektr itself or just ramble", so `_facts` alternates true live numbers (version,
  fps from `dt`, bpm, key and confidence, palette, onset count, lyric line, cells, modes
  registered) with rambles ("no gpu was harmed", "c++ rewrite: mid 2027"). Fixed order, so the
  same music draws the same picture. Too narrow: the ramble goes first, then the dots.
- **The command.** Row one: `zemo@spektr:~$ play tum_hi_ho.lrc`. The file name is the track's
  title (the part before ` - `), lower case, every run of other characters one `_` (`_slug`).
- **The output.** The lines sung while TTY was watching, at most `_HISTORY_MAX` (3), one row each
  (cut with `…`), oldest at the top. Each holds `_HOLD_S` (2.5 s) after it was sung, fades out
  over `_FADE_S` (1.5 s), and is gone (user, 2026-11-05: "dim out and disappear and not take
  unwanted space"). A line sung before TTY was on screen has no time in `st["entered"]` and is not
  shown. Brightness by rank, `_RANKS` (0.34, 0.25, 0.17), times the fade. Blank lyric lines print
  nothing.
- **The font.** Geist Pixel (`_FONT`), Vercel's pixel typeface as braille dots, four rows tall,
  since 2026-11-05. The same evening it was Terminus, Mono9 and Future Smooth first: too big, too
  big, and "oh hell nah"; the user asked for real fonts, Geist, "and try out the pixel one". A line that does not fit tries `_FALLBACK` (Small, then Mini)
  before plain type: big fonts failed on long lines, fell to plain type, and looked unloaded.
- **The animation.** When a line finishes it types itself into the output over `_TYPE_S`,
  its last letter bright like a cursor (`_TYPING_HEAD`). The older lines step down a rank over
  `_SHIFT_S`. `st["entered"]` keeps when each line went in, `st["last"]` the latest; a line
  never seen entering (a seek, the mode just picked) is shown whole at once.
- **The line being sung.** Big, in figlet's Standard (`_FONT`; Small, then Jazmine on 2026-10-09, then
  Standard on 2026-11-04 when the user left the pick to Claude: it is what `figlet` prints in a bare
  terminal, five rows, and fits most lines in one or two rows at 190 columns), wrapped by words by Lyric Line's
  `_art_fit`. It types in letter by letter when it arrives (`_STAGGER_S`), then is swept karaoke
  style with Bootleg's `_sung` and `_sweep`: the sung part burns, the rest waits at `_UNSUNG`.
  Unsynced lyrics burn whole. A letter Standard cannot spell, a word too wide, or a window too short: plain type,
  same sweep.
- **In the middle.** The big line is centred in the rows between the prompt and the status line.
  The lines already sung stack up directly above it, newest nearest, as many as fit under the
  prompt. The prompt stays on the top row. No lyrics (a `play:` error) stacks from the top as before.
- **Centred.** The lyrics, sung lines and the big line, sit in the middle of the width
  (`_centre`); the user asked. The shell's own text stays at the left margin like a terminal's:
  the `play` command, errors, `buffering`, the status row.
- **Scrolling.** Everything is a list of items, top to bottom. If they do not fit above the
  status row, items fall off the top, the `play` command first. That is what a terminal does.
- **The cursor.** A blinking `█` after the last letter drawn. Hidden while paused.
- **The foot.** `[ 00:47 / 04:22 ]` (position and length), then the spectrum as a one-row
  sparkline (`▁` to `█`, `_SPARK_BANDS` bands), then `II paused` when paused.
- **Before the first line.** `buffering` and up to `_DOTS` dots, filling until the first line.
- **No lyrics, lookup off.** A shell error, `play: no lyrics found for this song` (the message
  from `lyrics._MESSAGES`, first letter lower case), then an idle prompt and the cursor.
- **The beat.** The whole picture swells by `_GLOW` with `pulse`, and a scanline (`_SCAN` brighter)
  rolls from top to bottom once a beat, on `beat_phase`; with no tempo, twice a second.

## What it borrows

`bootleg._note` (what to say, the line index bookkeeping), `bootleg._sung` and `bootleg._sweep`
(the karaoke sweep), `lyric_line._art_fit` (the font, wrapped). Nothing of Bootleg's look.

## Invariants

- Nothing from the future: output holds only lines before `LyricsView.index`.
- Same music, same picture: no randomness.
- Below 20x6 it draws nothing, as the other lyric modes do.
- Loud and quiet differ: the sparkline and the sweep's gain read the music.

Tests: `tests/test_tty.py`.

## Trying fonts (2026-10-09)

`_font()` reads `SPEKTR_TTY_FONT` each frame. If it names a font `fonts.load` knows (built-in or banner), the
line is drawn in it; otherwise Standard. The user asked to test a few fonts; this lets them do it
without a code change or a setting. Shortlist given: Bootleg `ansi-compact`, `future-smooth`,
`rubifont`, `cybermedium`, `elite`; TTY `smslant`, `standard`, `mini`, `smshadow`, `rectangles`.

## The cursor types the line (2026-11-07)

The user: a finished line was drawn twice, once big and once typed into the history. Now `_block`
shows a letter once its singing starts (`sung > 0`), so the cursor types the line as it is sung,
placed by the whole line's width so it grows in place; plain lyrics come in whole. `_history`: the
finished line moves up whole, no retyping, no timeout; at most `_HISTORY_MAX` (3) above the current,
each a rank dimmer, the newest settling from HOT over `_SHIFT_S`. The cursor is solid while typing.
`_ticker`: the title bar's facts at the right end, each sliding in `_TICK_SLIDE` cells, holding
`_TICK_HOLD_BEATS` beats, fading out ("zemo is admin here" gone).

## Real text on Android (2026-11-08)

With `ctx.stage` set (Android, lyric text "real"), TTY fills the stage sheet (kind "tty", plus
`band`) and draws only the terminal round the words: no history rows, no big line, no cursor while
a line is up. Before the first line the grid still shows "buffering". The app draws the words; see
the bridge's notes (`spektr_android.md`, "TTY on the stage").

## Native lines (2026-11-24)

With lyrics script native, TTY wrote Devanagari straight into the cells (`BL._note` hands back
native text): broken on the terminal. Now the line being sung is a "native" block item, printed
by the renderer and typed a cluster at a time (`_draw_native`); the cursor leads it, on the left
for right-to-left. History lines in another script go over as text too, at their rank's level.
One row, not double: the cursor cannot follow a double-width row.

## Native lines in the terminal style, on Windows (2026-12-08)

With `ctx.stage_apart` (terminal style, pixels on sixel) TTY keeps the grid for the terminal and
hands each native line to spektr's drawing as a box (`stage_sheet(ctx, "items")`, `items`: row,
col, rows, cols, text, lo, hi, sung, cursor). The line being typed takes `_NATIVE_ROWS` (3) rows,
big like the figlet line; the full line is laid out and only the typed clusters shown (`lo`
None), so letters never shift while typing; the cursor is drawn with the words, after them, or
before them for a right-to-left script. Dim history lines: one row each. Windows Terminal crammed
these lines once they were rewritten (the user, about Tamil). Pixels off: the old path.
