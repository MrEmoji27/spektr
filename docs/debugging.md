# Debugging spektr

spektr is a program that draws a picture of your music in a text terminal. A
terminal is a very old machine. It was built to print letters. We are making it
print light. Most of the time that works. When it does not, it is almost never
spektr's fault and almost always one of a small number of settings on your
machine. This page is the list. Read it top to bottom once. Then you will know.

You do not need to guess. spektr checks itself.

```
spektr --doctor          what this machine is, what works on it, and what to fix
spektr --doctor --save   the same, written to spektr-doctor.txt so you can send it
```

Every time spektr starts, it runs the quick half of that check. If something
will wreck the picture, it tells you before it opens. You can switch that off in
settings (**check on start**) or skip it once with `--no-check`. I would leave it
on. It costs nothing.

The marks mean this:

| Mark | Meaning |
|---|---|
| `[ok]` | Fine. |
| `[--]` | A fact about your machine. Nothing to do. |
| `[!!]` | spektr will run, but something will look wrong. Read the fix. |
| `[xx]` | This will break the picture. Fix it first. |

Every line spektr prints points back to a section here, by name.

## What you see, and what it is

Start here if you do not want to read the whole thing.

| You see | It is | Go to |
|---|---|---|
| A screen full of `?`, boxes, or random letters and digits | the terminal is not speaking UTF-8, or the font has no characters for the blocks | [Output encoding](#output-encoding), [Code page](#code-page), [Font](#font) |
| Raw text like `[38;2;255;0;0m` everywhere | the terminal ignores colour codes | [Escape codes](#escape-codes) |
| The picture works but colours are wrong, banded, or grey | the terminal has no 24-bit colour | [Colour](#colour) |
| Everything is slow, flickers, or tears | the old Windows console window | [Terminal](#terminal) |
| The modes marked `(o)` show boxes, the rest are fine | the font has no octant characters | [Font](#font) |
| The picture is squashed or modes say they have no room | the window is too small | [Size](#size) |
| Nothing moves, or it moves without music | spektr is not hearing your audio | [Listens to](#listens-to) |
| No song titles, shuffle by song does nothing | no now-playing service | [Now playing](#now-playing) |

## Terminal

**What it is.** The program that shows the text. On Windows there are two. The
old one is the console window that has shipped since 1993 (its name is
conhost). The new one is Windows Terminal. They look similar. They are not.

**Why it matters.** The old window draws each character slowly, knows fewer
characters, and gets colours wrong on some machines. spektr draws thousands of
characters sixty times a second. The old window cannot keep up.

**Fix.** Install **Windows Terminal**. It is free, it is in the Microsoft Store,
and on Windows 11 it is probably already there. Open it, run spektr in it. To
make it the default for everything, open Windows Terminal, Settings, Startup,
**Default terminal application**, choose Windows Terminal.

On macOS and Linux, any modern terminal works: iTerm2, WezTerm, Ghostty, kitty,
Alacritty, GNOME Terminal, Konsole.

## Output encoding

**What it is.** How Python turns the characters spektr draws into bytes for the
terminal. It must be UTF-8. If it is something like `cp1252` or `cp437`, every
character past plain English letters has no bytes to become.

**What you see.** `?` or garbage where the blocks and braille dots should be.
Every mode. Every theme. This is the most common reason for "everything is
broken" on Windows.

**Fix.** Tell Python to use UTF-8. Pick one:

- For one PowerShell window: `$env:PYTHONIOENCODING = "utf-8"`, then run spektr.
- For cmd: `set PYTHONIOENCODING=utf-8`
- For good, on Windows: Settings, Time and language, Language and region,
  Administrative language settings, Change system locale, tick **Beta: Use
  Unicode UTF-8 for worldwide language support**, restart.
- Or use Windows Terminal, which usually has this right already.

On Linux and macOS, see [Locale](#locale).

## Code page

**What it is.** Windows consoles have a "code page": the table that says which
number is which character. 65001 is UTF-8. 437 is the character set of the
original IBM PC from 1981. It has no braille and very few blocks.

**What you see.** The same as a bad [output encoding](#output-encoding): `?`
and junk.

**Fix.** In the window, before you start spektr:

```
chcp 65001
```

To make it stick in PowerShell, add this line to your profile (run
`notepad $PROFILE` to open it):

```
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
```

## Escape codes

**What it is.** spektr colours every character by sending small invisible
commands called escape codes. The terminal must understand them. Windows 10 and
11 do, unless the console is in legacy mode.

**What you see.** The picture replaced by raw text like `[38;2;255;120;0m`.

**Fix.** Right-click the console window's title bar, **Properties**, **Options**,
untick **Use legacy console**, close and reopen the window. Or use Windows
Terminal, which has no legacy mode.

## Font

**What it is.** The typeface the terminal uses. spektr draws with block
elements, braille dots, and (for the modes marked `(o)`) octant blocks, which
are new in Unicode 16. A font that does not have those characters shows boxes or
`?` instead.

**Check.** `spektr --glyph-test` prints every character spektr uses, in rows.
Look at which rows are broken.

- Row 1 broken: the font is ancient. Change it.
- Rows 1 and 2 fine, row 3 broken: run `spektr --cells quadrant`. The `(o)` modes
  then draw with older characters every font has. The setting is saved.

**Fix.** Use **Cascadia Mono** (ships with Windows Terminal), JetBrains Mono,
Iosevka, Fira Code, Hack, DejaVu Sans Mono, or a Nerd Font. In the old console
window: right-click the title bar, Properties, Font. In Windows Terminal:
Settings, your profile, Appearance, Font face.

## Colour

**What it is.** spektr's themes use 24-bit colour: sixteen million colours.
Some terminals only have 256.

**What you see.** Colours that are close but wrong, visible banding in smooth
gradients, or grey where there should be colour. `spektr --doctor` prints a
colour band from blue to red; if it has stripes or steps, this is it.

**Fix.** Apple's Terminal.app has no 24-bit colour. Use iTerm2, WezTerm,
Ghostty or kitty on macOS. Elsewhere, any terminal made in the last ten years
has it. If yours does and spektr still guesses wrong, set `COLORTERM=truecolor`.

## Locale

**What it is.** On Linux and macOS, the locale tells programs which character
set to use. It must be UTF-8.

**Fix.** `export LANG=en_US.UTF-8` (or your language's `.UTF-8` locale) in your
shell's startup file, then open a new terminal. `locale -a` lists what you have.

## Size

**What it is.** How many columns and rows the window has. Most modes want at
least 60 by 16.

**Fix.** Make the window bigger, or make the font smaller. Full screen is the
right answer. This is a visualiser.

## Output is a terminal

**What it is.** spektr must draw into a real terminal, not a file or a pipe.

**What you see.** spektr refuses to start, or `--doctor` says "no".

**Fix.** Do not redirect spektr's output (`spektr > file.txt` and `spektr | ...`
do not work). Run it directly. Some IDE "run" panels are not real terminals
either; use their terminal tab instead.

## Listens to

**What it is.** The audio device spektr listens to. By default it taps whatever
your computer is playing (the "loopback" of your default output).

**What you see.** Nothing moves, or it moves without music.

**Fix.** Run `spektr --diagnose`. It opens every source for two seconds and
tells you which ones actually carry sound, and how loud. Then:

- `spektr --devices` lists every device, `spektr --device <number>` picks one.
- Check the music plays through the device Windows or macOS calls the
  **default output**. Headphones plugged in after spektr started are a
  different device; restart spektr.
- On macOS, the system does not let programs hear its output directly. Install
  a loopback driver (BlackHole is free) and route your music through it.
- `spektr --mic` listens to the microphone instead.

## Now playing

**What it is.** The part of the operating system that knows the song title
(Windows media controls, macOS Now Playing, MPRIS on Linux).

**What you see.** No song name at the top. Shuffle "each new song" never
changes.

**Fix.** Nothing is broken; spektr just cannot read titles on this system, or
your player does not publish them. Everything else works. On Linux, use a player
that supports MPRIS (most do).

## Still stuck

1. Run `spektr --doctor --save`. It writes `spektr-doctor.txt`. Your home
   folder is replaced with `~`; nothing else personal is in it. Read it before
   you send it anyway. That is good practice.
2. Open an issue at <https://github.com/MrEmoji27/spektr/issues> and attach it.
   Say what you see, and which mode and theme. A screenshot is worth a thousand
   words and costs nothing.

Keep it simple. Most problems here are one setting. Fix the setting.
