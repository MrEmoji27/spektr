# `spektr_audio/doctor.py`

Notes for `spektr --doctor` (see [the index](../README.md)). Added 2026-09-27.

## Why

A friend ran spektr in PowerShell and every mode and theme came out broken,
with the screen full of odd characters. Nobody could tell why without
guessing. The usual causes on Windows are the old console window (conhost)
instead of Windows Terminal, a non-UTF-8 code page or output encoding, colour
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
