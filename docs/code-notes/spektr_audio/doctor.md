# `spektr_audio/doctor.py`

Notes for `spektr --doctor` (see [the index](../README.md)). Added 2026-09-27.

## Why

A friend ran spektr in PowerShell and every mode and theme came out broken,
with the screen full of odd characters. Nobody could tell why without
guessing. The usual causes on Windows are the old console window (conhost)
instead of Windows Terminal, a non-UTF-8 output encoding, colour
escape codes switched off, and a console font without the braille and block
characters. On macOS, Apple Terminal has no 24-bit colour.

## What it reports

`collect()` returns `Check`s (area, name, value, status, advice) about spektr
(version, where it runs from, Python, whether the C writer is on), the system,
the terminal (which one, from environment variables such as `WT_SESSION` and
`TERM_PROGRAM`; the shell; size; whether output is a terminal; output
encoding; locale off Windows; colour support), the Windows console (code
page, VT processing and font, from `GetConsoleOutputCP`, `GetConsoleMode` and
`GetCurrentConsoleFontEx`), and audio (the default loopback device, the
now-playing service). `--diagnose` stays the deep audio probe.

`report()` is plain ASCII (`[ok]`, `[!!]`, `[xx]`, `[--]`) so it reads even in a
terminal that mangles Unicode, and replaces the home folder with `~` so it can
be shared. `run()` prints it, then a 24-bit colour band and the existing glyph
test (`cli._glyph_test`), which show by eye what the terminal draws.
`--save` writes the text part to `spektr-doctor.txt` in the current folder.

## Next

Once a real broken report comes in, spektr could fix some of it itself at
start-up (for example switch the console to UTF-8 output), and the app could
warn once when the doctor would say `[xx]`.

## The check before every start (2026-09-28)

`cli._startup_check` runs `collect(audio=False)` (fast: no audio probe) before
the app starts, unless `settings.startup_check` is off (settings: "check on
start") or `--no-check` is given. Anything `BAD` would garble the screen, so
the app could not show it: it is printed in plain ASCII first
(`doctor.startup_text`) and spektr waits for Enter (or quits on Ctrl+C). `WARN`
items go to the app as `startup_notes` and appear as one warning toast two
seconds after it opens. A failure inside the check itself never stops spektr.

Each advice line says what is wrong on this machine, what the user will see,
and the exact fix (for example the code page's name, `chcp 65001`, the
"Use legacy console" box, the font to pick).

## Which window draws the screen (2026-10-02)

`WT_SESSION` alone was the test for Windows Terminal, and a screenshot from the
maintainer's machine showed it wrong: `spektr.exe` opened straight from Start
or Run, in a window that was plainly Windows Terminal, got the "old console
window" note and a font note. Windows hands such a console to Windows Terminal
and the child process does not get `WT_SESSION`. The font it reports there
(`GetCurrentConsoleFontEx`) is a stand-in, Consolas, not the real one.

Now `_windows_console()` also reads the class of `GetConsoleWindow()`:
`PseudoConsoleWindow` is a pseudo-console (ConPTY) host, which is Windows
Terminal or something like it; `ConsoleWindowClass` is the real old console.
`terminal_name()` takes it as `host` and answers "Windows Terminal or similar"
for the first. `WT_PROFILE_ID` counts like `WT_SESSION`. The old-console font
check only runs when the terminal is judged classic, so it goes away with the
false alarm. The class is shown as the **console host** line in the report.

Confirmed 2026-10-02 on the maintainer's Windows Terminal: `--doctor` showed
`PseudoConsoleWindow` as the console host. That run had `WT_SESSION` set, so the
direct-launch path (no variable) is covered by the tests, which stub the class,
and by the same class value, not by a separate run. If another terminal shows a
different class, change `PSEUDO_HOST`.

## The code page check

Code page 437 is not a problem by itself. Textual writes through Python's
console stream, which sends UTF-16 to the console and ignores the code page
(PEP 528). Flagging 437 as a warning was a false alarm on every default
Windows Terminal, found on the maintainer's own machine on 2026-09-29. The
check is now `INFO` for any non-UTF-8 page, and `WARN` only when
`PYTHONLEGACYWINDOWSSTDIO` is set, the one switch that makes Python use the
code page again.

## The now-playing line asks for real (2026-10-03)

It used to print "available" when the library imported, which said OK on a laptop where the Windows
media service never answered. `_now_playing` calls `nowplaying.probe()` (a thread, three seconds,
see `platform/windows.md`) and reports `ok` (with the track), `idle` (answers, nothing playing),
`hung` (a warning with a Fix: restart, sign out, Windows Update), `error`, or the old "not available"
for a system without the library. Only `--doctor` does this; the check before every start does not,
so starting spektr never waits three seconds for it.

## Deep checks: measured, not guessed (2026-11-05)

`collect(deep=True)` adds the rows in `checkup.py`; only `run()` (`spektr --doctor`) asks for them,
so the check before every start stays instant (a test holds that). They take about two seconds:

- **speed**: the user's mode (from settings) and three reference modes (Bars, Pulse, Crosscurrent)
  drawn at the terminal's real size on a test beat, 24 frames after 8 warm ones, median. A share of
  the frame budget at the user's fps. Only the user's own mode can warn (over 80% of a frame).
- **music analysis**: a second of a pulsed 110 Hz tone through a real `Analyser`, offline. ms a hop
  and the share of a core at the device rate.
- **hears**: opens the source spektr would use and listens for a second, after waiting up to three
  for the first samples. Digital silence is INFO ("play something"), not a failure.
- **glow shader**: in Windows Terminal only, whether its settings.json names `glow.hlsl`.
- **settings**, **your fonts**, **plugins**, **libraries**: the files and versions the numbers
  depend on.

`checkup.engine_checks` is the part that needs neither terminal nor sound card. The Android app
runs it through its bridge (`spektr_android.doctor`) and adds its own device rows.

## `_wt_renderer` (2026-11-07)

In Windows Terminal, reads its settings.json (`glow.wt_settings`, `glow._read_wt`, comments
allowed) and warns on settings that cost spektr frames (`_WT_SLOW`): `rendering.graphicsAPI`
"warp" or `rendering.software` (drawn on the processor), `forceFullRepaint` or
`disablePartialInvalidation` (the whole window repainted each frame, so the direct writer's
changed-cells-only output saves nothing), `experimental.useAtlasEngine` false (the old renderer).
Global keys and `profiles.defaults` both, current and `experimental.` names. Not deep: it is one
small file read, so the start-up check gives the tip too.

Asked of Windows Terminal 2026-11-07 by a probe in a fresh window: `CSI 16 t` answers 20x10 px
cells (exactly the 2:1 the modes assume), `CSI 14 t` the window in pixels, `?2048` (in-band resize)
unsupported, `?2026` on, and its DA1 lists 4: sixel.

## Multiplexers (2026-11-07)

`_multiplexer(env)` adds a **multiplexer** line to every report (none, tmux, screen or zellij),
from `termcaps.multiplexer(env)`: `TMUX` → tmux, `STY` → screen, `ZELLIJ` → zellij, with a
`TERM` starting `screen` or `tmux` when those variables are missing. Inside screen and zellij,
sixel does not reach the real terminal even when DA1 says sixel, so the check warns and the
widget's `_sixel_wanted` is False there. tmux answers DA1 for itself, so its answer is trusted
instead: the note says pixels need tmux built with sixel (3.4+) and are on only if tmux says so.
Test: `tests/test_multiplexer.py`.

## Lyric font rows (2026-12-09)

`collect` adds `checkup.lyric_faces`, `letter_fonts`, `real_text` after the FIGlet row; SECTION
sends all three to `#lyrics` in debugging.md, which explains each.
