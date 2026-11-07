# `spektr_audio/termguard.py`

Gives the terminal back when spektr dies hard (see [the index](../README.md)).

## The problem

Textual makes the terminal an app. On Windows 8.0.2 writes `?1049h` (other
screen), mouse reports (`?1000h ?1003h ?1015h ?1006h`), `?25l` (no cursor),
`?1004h` (focus), `>1u` (kitty keys), `?2004h` (paste), and changes the
console input mode. spektr adds `?2026h` around each frame. A clean exit undoes
all of it. A native crash, or `taskkill /F`, undoes nothing.

Measured 2026-11-07 in Windows Terminal, spektr killed hard, then DECRQM asked
the modes: the other screen on, mouse any-motion on, SGR mouse on, cursor
hidden, paste on. The shell is blind and every mouse move types garbage.

## What it does

- `save(config_dir)`, before `app.run()` (cli.py): writes `term.json` with the
  pid and what the terminal was. Windows: the input and output console modes
  and `GetConsoleProcessList` (who else is on the console). POSIX: the tty path
  and its termios.
- `done(config_dir)`, after `app.run()` returns, in a `finally`: deletes the
  file, only if it is this spektr's.
- `after(pid, config_dir)`, from the watcher (`glow.watch`) once spektr's
  process is gone: file still there and naming that pid means the exit was not
  clean. Windows: `FreeConsole`, `AttachConsole` to the first process on the
  list still alive (the shell), open `CONIN$`/`CONOUT$`, set the saved modes,
  write `RESET` with VT on, `FreeConsole`. POSIX: open the tty, `tcsetattr`,
  write `RESET`. Never raises.
- `reset_now()`: `spektr --reset-terminal`, by hand, for when even the watcher
  could not (no watcher under `SPEKTR_NO_GLOW_WATCH`, or it was killed too).

The window closed with spektr: nothing on the console list is alive,
`AttachConsole` fails, nothing to fix.

Handles go through `_kernel32()`, typed: ctypes returns `int` by default and a
64-bit handle would be cut to 32 bits.

## The watcher

There is one watcher, glow.py's, now started every run (`glow.start_watcher`
from cli.py when `save` succeeded), glow or not. It waits on spektr's process,
calls `termguard.after`, then the glow cleanup (which does nothing when the
glow was never on).

Live after the change, same kill: every mode back to what it was before.
`tests/test_termguard.py` covers the file logic and the POSIX restore on a pty.
