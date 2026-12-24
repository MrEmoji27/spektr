# `spektr_audio/termcaps.py`

Asks the terminal what spektr cannot guess (2026-11-07): the cell size in pixels and sixel. Two
questions, `CSI 16 t` and `CSI c` (DA1), read by spektr itself before Textual starts: Textual's
parser does not know the cell-size reply and replays unknown sequences as key presses. DA1 is
answered by every terminal, so it also ends the wait; `PROBE_S` (0.25 s) only applies when nothing
answers at all. Windows: virtual-terminal input on, line input and echo off, for the question
only. POSIX: cbreak and `select`. Skipped when stdin or stdout is not a terminal (tests, pipes) or
under `SPEKTR_NO_PROBE`.

`cli.main` sets `app.termcaps` before `app.run()`; the widget passes `cell_aspect` to every `Ctx`
(`_cell_aspect`, 2.0 when unknown or outside 1..4). Live in Windows Terminal: `cell_px=(10, 20)`,
sixel, no stray keys reached the app.

Which modes use it (`ctx.cell_aspect`, `ctx.dot_aspect` = cell aspect / 2): the ones whose shape
must be round, not fill the screen: Gonio and Gonio Beat (vertical offsets / dot aspect, radius fit
both ways), Needle (cells to heights), Swell (removed in 0.7.0; the field's width in heights). The polar modes
(`polar_grid`) and the hearts stretch to the window on purpose and do not. At 2:1 cells every one is
bit for bit as before (the goldens). On Windows Terminal with Cascadia Mono the cells are exactly
2:1, so this matters on other fonts and terminals, not that one.

## Multiplexers (2026-11-07)

`multiplexer(env)` is the one place that names a terminal multiplexer: `TMUX` → tmux, `STY` →
screen, `ZELLIJ` → zellij, or a `TERM` starting `screen` or `tmux` when those are missing. The
doctor (`doctor._multiplexer`) and the widget (`_sixel_wanted`, False in screen and zellij) share
it, so the two never disagree about which multiplexer spektr is inside.

## `double_lines` (2026-11-24)

Windows Terminal (`WT_SESSION`), no multiplexer; `SPEKTR_DOUBLE_LINES=0/1` overrides. Checked by
eye: Hindi, Bengali, Arabic (joined), Japanese and Thai at double size. Tamil stays tight.

## kitty's pictures

`_asks_kitty`: only kitty, Ghostty and WezTerm are asked, off Windows and outside a multiplexer, because a
terminal that does not know the question could print it. Two questions ride in front of the usual ones: a
pixel as text, a pixel in shared memory. The second one's answer says whether the terminal is on this
machine, which no variable says reliably. `TermCaps.kitty` is `"memory"`, `"text"` or None.
