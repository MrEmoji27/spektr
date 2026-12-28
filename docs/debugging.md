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
| The rainbow theme looks different in Plasma than in Bars | on purpose: the flowing modes run the loop through the picture, the rest keep their light | [Colour](#colour) |
| Everything is slow, flickers, or tears | the old Windows console window | [Terminal](#terminal) |
| The modes marked `(o)` show boxes, the rest are fine | the font has no octant characters | [Font](#font) |
| The picture is squashed or modes say they have no room | the window is too small | [Size](#size) |
| Nothing moves, or it moves without music | spektr is not hearing your audio | [Listens to](#listens-to) |
| 0.7.0 starts, then dies in seconds: `No module named 'spektr_audio.platform...'` | the download is missing a file | [Now playing](#now-playing) |
| No song titles, shuffle by song does nothing | no now-playing service | [Now playing](#now-playing) |
| Lyrics never show anything, or say one thing when another is wrong | the lookup setting, the song title, or no match | [Lyrics](#lyrics) |
| spektr will not install, or will not start at all | the PC, the network, or the Python | [Installing](#installing) |
| "settings file could not be read", your settings are back to defaults | the file has a typo in it | [Settings file](#settings-file) |
| Dense music (acid, drum and bass) and the picture does not react, or reacts too much | the hits | [Hits](#hits) |
| A banner shows the mode's name, not its picture, or a warning has no box | the banner style, or a lyric mode | [Banners](#banners) |
| Android: a line over the deck says capture needs a permission, did not start or broke off | a permission, or Android ended the capture | [Android app](#android-app) |
| Android: a control or "what's new" is not where it was, or stop goes to black | the app's own settings | [Android app](#android-app) |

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

**A dark strip down the right edge, outside the picture?** That is Windows
Terminal's scrollbar gutter. spektr has nothing to scroll, and no escape code
can hide it, so only the terminal can. Settings, your profile, Appearance,
**Scrollbar visibility**, **Hidden**. Or add `"scrollbarState": "hidden"` to
`profiles.defaults` in `settings.json`.

**Ctrl+S does nothing?** Old terminals use Ctrl+S to freeze the screen. It is called
XOFF. spektr runs the terminal raw, which turns that off, so Ctrl+S normally gets through.
If yours keeps it (tmux, screen and some ssh sessions do), run `stty -ixon` before spektr.
Or press `s`: it turns shuffle on, which does the same job on a timer.

**Told you have the old window, but you are in Windows Terminal?** That was a
bug. Opening `spektr.exe` straight from Start or Run left the check blind to
Windows Terminal. It is fixed. `spektr --doctor` prints a **console host** line.
`PseudoConsoleWindow` means a modern terminal. `ConsoleWindowClass` means the
old window. If the line says the first and the warning still shows, open an
issue and paste the line.

**How spektr tells which terminal it is in.** One place, `termenv.py`. First the variables
terminals set for the programs in them (`WT_SESSION`, `TERM_PROGRAM`, `KITTY_WINDOW_ID`,
`KONSOLE_VERSION`, `VTE_VERSION`, `TERM`...). When those say nothing, the programs spektr was
started from: `WindowsTerminal.exe`, `Code.exe`, `wezterm-gui.exe`, `mintty.exe` above a shell.
On Windows, a pseudo console opened from the desktop is Windows Terminal as the default terminal
(only Windows Terminal takes that hand-off); a pseudo console under a program spektr does not know
is "a terminal on a pseudo console". The **shell** line comes from the nearest shell above spektr
(`pwsh`, `powershell`, `cmd`, `bash`, `zsh`, `fish`, `nu`), so the fixes the doctor prints are in
that shell's syntax. If the doctor names the wrong terminal, paste its **terminal**, **shell** and
**console host** lines into an issue.

**Over ssh?** The doctor says **remote: over ssh**. spektr hears the audio of the machine it
runs on, not the one you sit at, and the glow switch is off there (the terminal's settings file
is on your machine). Run spektr where the music plays.

**Modes change or the picture jumps for no reason, over SSH or on a slow start?** spektr asks
the terminal two questions before it starts and stops listening after 0.25 s. An answer that
arrived later used to be replayed as key presses (`[`, `6`, `;`, `t`...), which hit spektr's
bindings. Both answers are swallowed for the whole run now; a late cell-size answer still
updates the cell size. If a key still looks like a terminal answer, note the exact characters
you see and report them with the terminal's name.

## Multiplexer

**What it is.** A program that keeps terminal sessions alive inside your terminal: GNU screen,
tmux or zellij. `spektr --doctor` prints a **multiplexer** line: none, tmux, screen or zellij.

**What you see.** Inside screen or zellij the dot modes stay text even though the terminal draws
sixel: sixel does not reach the real terminal through them, even when DA1 still says sixel.
Inside tmux, pixels need a tmux built with sixel (3.4+); they are on only if tmux says so.

**Fix.** Run spektr directly in your terminal, not inside screen or zellij, for pixels. Inside
tmux, upgrade to 3.4 or newer if pixels stay text.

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

**Does it matter?** Almost never. Python talks to the console in UTF-16 and
skips the code page. So on a normal setup, `spektr --doctor` shows 437 as a
plain note, not a problem, and spektr draws fine.

**When it does.** Only if the environment variable `PYTHONLEGACYWINDOWSSTDIO`
is set. That switch tells Python to write through the code page like it did in
2015. Then you see `?` and junk, the same as a bad
[output encoding](#output-encoding), and the doctor flags it.

**Fix.** Remove the variable. Or, in the window, before you start spektr:

```
chcp 65001
```

To make that stick in PowerShell, add this line to your profile (run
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

**The rainbow.** It is the one theme that moves. In most modes it keeps each cell's light (a dim
star dim, the moon bright) and gives it its column's colour, the colours sliding sideways: 16 hues
of 15 steps each. In the flowing modes (Plasma, Kaleidoscope, Maelstrom, Chladni, Dither, the
hearts, the wild rides) it runs the whole loop through the picture instead, as it always did. Both
move in whole steps, so the screen repaints only what changed. Up to 0.7.0 it repainted the whole
screen every frame; if the rainbow was slow in text before, that is why.

## Locale

**What it is.** On Linux and macOS, the locale tells programs which character
set to use. It must be UTF-8.

**Fix.** `export LANG=en_US.UTF-8` (or your language's `.UTF-8` locale) in your
shell's startup file, then open a new terminal. `locale -a` lists what you have.

## Size

**What it is.** How many columns and rows the window has. Most modes want at
least 60 by 16.

**Fix.** Make the window bigger, or make the font smaller. Full screen is the
right answer. This is a visualiser. The panels (settings, help, the lists) shrink to fit down to 40
columns.

## Output is a terminal

**What it is.** spektr must draw into a real terminal, not a file or a pipe.

**What you see.** spektr refuses to start with "its output is piped or redirected" or "its
input is piped or redirected", or `--doctor` says "no".

**Fix.** Do not redirect spektr's output (`spektr > file.txt` and `spektr | ...`
do not work). Run it directly. Some IDE "run" panels are not real terminals
either; use their terminal tab instead.

**"mintty (Git Bash) gives Windows programs pipes"?** An old Git Bash window hands Windows programs
pipes, not a console, so no key would reach spektr. Run `winpty spektr-audio`, update Git for
Windows (its mintty has a pseudo console now), or use Windows Terminal. On Windows `isatty` also
says yes for `NUL`, so spektr asks the console itself.

## Listens to

**What it is.** The audio device spektr listens to. By default it taps whatever
your computer is playing (the "loopback" of your default output).

**What you see.** Nothing moves, or it moves without music.

**Fix.** Run `spektr --diagnose`. It opens every source for two seconds and
tells you which ones actually carry sound, and how loud. Then:

- `spektr --devices` lists every device, `spektr --device <number>` picks one.
- Check the music plays through the device Windows or macOS calls the
  **default output**. On the default, spektr asks once a second which device
  that is and follows a change (the status line says "following it"). If you
  picked a device by name on the source page, it stays on that one.
- Settings (`c`), **source**, →: the source page. **listen to** system audio
  or a microphone, **device** the default or one by name, **now** what it
  hears this moment.
- On macOS, the system does not let programs hear its output directly. Install
  a loopback driver (BlackHole is free) and route your music through it. The
  steps are in [docs/macos.md](macos.md#hear-your-music).
- `spektr --mic` lets the microphone in as a last resort. To listen to a
  microphone on purpose, pick it on the source page.
- On the microphone the picture rests between sentences: the gate sits 2.5x
  over the room's hum, which it learns (it falls at once, climbs over about
  10 s). A loud fan raises that floor. There is no tempo on the microphone, so
  the modes that play the beat run on their own clock.

**It said "lost ... opening it again"?** The device stopped sending sound. Even with nothing
playing a loopback sends silence, about 48,000 samples a second, so 2 s of nothing means the
device went away: a USB DAC reset, Bluetooth headphones off, the laptop slept. spektr opens it
again by itself. "no audio source, looking again" means there was nothing to open; it looks again
every 2 s and picks the device up when it comes back. If it keeps saying "lost", the driver is
resetting the device: check its power saving and the USB cable.

**Is it hearing everything?** Measured live on 2026-11-25, sixel and glow on,
190x50: sound arrived in blocks every 10 ms, Windows dropped none, the analyser
skipped none, each block was analysed 4 ms after it landed and drawn 6 ms after.
If you see beats missed, the capture is not the first suspect.

## Now playing

**What it is.** The part of the operating system that knows the song title
(Windows media controls, macOS Now Playing, MPRIS on Linux).

**What you see.** No song name at the top. Shuffle "each new song" never
changes.

**Fix.** Nothing is broken; spektr just cannot read titles on this system, or
your player does not publish them. Everything else works. On Linux, use a player
that supports MPRIS (most do). Chromium does, and older programs could not read it: see [Lyrics](#lyrics).

**0.7.0 dies seconds after it starts.** The last line says `No module named
'spektr_audio.platform.windows'` or `.linux`. The first 0.7.0 programs for Windows and Linux were packed
without the file that asks for the title, and the first ask ended them. Not your machine. The files were
replaced on 24 December 2026 at 10:28 UTC, under the same version number, so the install line sees 0.7.0 and
stops. Make it install again:

- Windows: `$env:SPEKTR_FORCE = 1; irm https://raw.githubusercontent.com/MrEmoji27/spektr/main/install.ps1 | iex`
- Linux: `curl -fsSL https://raw.githubusercontent.com/MrEmoji27/spektr/main/install.sh | SPEKTR_FORCE=1 sh`
- `spektr.exe`, the setup or the zip, taken by hand: download it again.

Your settings stay. pip, macOS and Android never had this. A pip install gets today's code, fixes included, with
`pip install --force-reinstall --no-deps https://github.com/MrEmoji27/spektr/archive/refs/heads/main.zip`.

**Android: no previous / play / next in the deck.** They show only while a player reports a
song, the same thing that puts the title at the top. No title, no buttons: switch on notification
access for spektr (Settings, Notifications, Device and app notifications). A player that offers no
next (some radio apps) ignores that button; spektr cannot do more than ask.

**Windows does not answer.** `spektr --doctor` asks for real, and says "installed, but
Windows does not answer" if the media service takes more than three seconds. The same
thing shows once, as a banner, when spektr is running. It is Windows, not spektr: the
call spektr uses to ask what is playing never returns, whatever program makes it,
PowerShell included. The volume overlay's song card and the media keys die with it: they ask
the same service. Restart the PC, or sign out and back in. Restarting Windows Explorer does not
clear it (tried 2026-12-09). If it keeps happening, run Windows Update. Until it answers, spektr keeps asking quietly, one ask at a time, so it
costs nothing.

## Flashing light

Some modes flash a large part of the picture more than three times a second on fast music. That is the
limit WCAG 2.3.1 sets for people whose seizures light can start. The list is in the
[README](../README.md#modes), on the first page of help (`h`), and in the mode list: `v`, the box under it
says "Flashes fast". It was measured from the numbers a mode draws with, on real songs, not certified.
**react to: beat** does not calm them. Make a loadout (`l`) without them and shuffle stays inside it.

## Lyrics

**The words run a line or more ahead for the whole song.** Check the lyrics are timed (untimed
words are spread evenly and drift). Some songs have one timed copy, made for one cut: another
cut of the song starts its words elsewhere. `[` moves the words half a second earlier, `]` half a
second later, for this song.

**The words under the sung line flicker (smooth sweep), or under a break's dots.** Fixed
2026-12-09: a picture band of a 20 px row went out as 24 px and wiped the row below. If you still
see it, set **lyric sweep** to word and send `spektr --doctor --save` with your Windows Terminal
font size (the bug hangs on how tall a row is in pixels).

**The first line comes far too early, or the words stop long before the singing.** The uploaded copy
was bad. Since 2026-12-22 spektr compares the uploads of the same length and drops one the others
disagree with. It needs four different timings to do that: with fewer it cannot know who is right.

**The words are a little off.** Look at how many songs do it.

| What is off | Why | What to do |
|---|---|---|
| nothing, on most songs | 0 ms is the right setting | leave **lyrics timing** at 0 |
| one song, every line by the same bit | the upload was tapped in early or late, or the player gave its position once, badly | pause and play, so the player reports again. Still off: `[` earlier, `]` later, half a second a press, this song only. Finer: **lyrics timing**, 50 ms a press, then back to 0 for the next song |
| one song, only some lines | the upload: hands differ by 0.2 s a line at best | nothing moves one line alone |
| every song, words early | the sound reaches you late: a Bluetooth headset, 150 to 250 ms | **lyrics timing** later, and leave it |

**Lyrics timing** is on the lyrics page of the settings (`c`), and in the settings on Android. It holds
for every song and is saved. Android has no `[` and `]`: use lyrics timing there. Plus is later, minus
is earlier. Until 2026-12-23 the two keys ran backwards, `]` earlier; an old development build still does.

**The three dots of a break blink on the beat.** Fixed 2026-12-22, update spektr (and the Android
app): they took the words' beat swell. A waiting dot holds still and changes once, when it fills.

**The doctor's lyric rows.** `spektr --doctor`, under files:

- **lyric faces**: the fonts spektr ships for real-text lyrics (29 files). "missing" means the
  install is damaged; those styles fall back to clean. Install spektr again.
- **letter fonts**: your own .ttf and .otf in the fonts folder, dropped in or got from Google
  Fonts in Shift+F. "none yet" is fine: it only shows where the folder is.
- **real text**: whether this machine can write the words as real letters. "no" is not a fault:
  off Windows the words are drawn in dots, and fonts and lyric size do not apply.
- **figlet fonts** is something else: FIGlet fonts for the grid-drawn lyric styles.

**Real text or grid?** Lyrics, Lyric Line and TTY write real text only when all hold: Windows,
**pixels** on sixel, the style is not **terminal**, no pop-up notice up, not mid-morph. Otherwise
the grid draws the words. Words wrong or slow: set the style to terminal and compare. The grid's
letter font (Shift+F, **letters**, on Lyric Line) is used by terminal only. One exception: Lyric Line in terminal with lyrics
script native. A line in an Indian script, Arabic or Japanese is drawn as real text in that
script's own face (no style); Latin lines stay in the grid's letters.

**Tamil (or another Indian script) squeezed, letters on top of each other, in Lyric Line, Lyrics
or Bootleg.** Fixed 2026-12-08. Such a line was handed to Windows Terminal as text, and once the
sweep colours it part by part, Windows Terminal crams the letters (a paused line looked fine). Now
spektr draws it itself when pixels are on sixel: Lyric Line and Lyrics in the terminal style,
Bootleg in a box inside its frame, the Gonios in a box at the foot, TTY's typed line in a box.
Which face a script gets: `fontstyles.native` (`NATIVE` shipped, `SYSTEM` Windows' own).
Pixels off, the line goes to the terminal: its colour splits only at spaces (`direct.text_over`), so
the sweep moves word by word there.
Lyric Rain romanised a song during a morph: fixed (`lyric_rain._rain_native`). With pixels off it still goes to the terminal: turn pixels on.

**Big lyric line cut at the top or bottom, or the reading under it bigger than the line.** Fixed
2026-12-08 (`render/stage.py` `_fit`, `_ink`, `_line`). If it comes back, draw the sheet with
`Stage().draw` at that size and look at the first and last inked rows.

**Spaces between every letter of a Japanese line.** The file timed each letter (`<mm:ss.xx>`
inside a word). Fixed 2026-12-08 in `lyrics.parse_lrc_marked`.

**Which face a script gets.** Each script the lyrics are turned into has one free face shipped
with spektr: Devanagari Mukta, Bengali Hind Siliguri, Gurmukhi Mukta Mahee, Gujarati Hind
Vadodara, Tamil Mukta Malar, Telugu Baloo Tammudu 2, Kannada Baloo Tamma 2, Malayalam Manjari,
Sinhala Noto Sans Sinhala, Arabic script Cairo. A style with its own face for the script (bold,
serif...) wins; else that one. Japanese, Chinese, Korean and the rest take Windows' own.

**Changing the font.** On Lyrics, Lyric Line or TTY press `Shift+F` (plain `f` is full screen). A list opens, and the words change
font as you move through it. Enter keeps the one on screen; Esc puts the old one back. Lyric Line
also lists its grid letter fonts (`letters: ...`): picking one sets the style to terminal. Lyrics
does not offer pixel; TTY offers its own three. On any other mode `Shift+F` only says which modes take a
font: the rest draw their own letters. The same settings sit in `c` as before.

**I pick a font and nothing changes.** Read the top of the list: it says why. Fonts are real text in a
sixel picture. That takes Windows, **pixels** on sixel (`c`, settings; it starts on text), a terminal
that draws sixel (Windows Terminal 1.22 and later) and **background** on theme colour, not see-through.
The pick is kept, and shows when all four hold.
Without them only **terminal** changes the words, and on Lyric Line the **letters** too.

**Panel text comes out double size, at the left edge.** Fixed 2026-12-01. A big lyric line in
the terminal style makes its two rows double size, and the size belongs to the whole row: a
panel opened over it, or a switch to smooth real text, left the rows double, so the panel's text
on them was doubled and shoved left. Rows now go back to single size first.

**My own font is not in the list.** The file goes in the `fonts` folder inside spektr's config
folder (`%APPDATA%\spektr\fonts` on Windows), and must be .ttf or .otf (.ttc and .woff are not
read). The help says where the folder is (`h`, last page, "your own fonts") and lists what it
found there. Press `Shift+F` again after you drop it in: the folder is looked at when the list opens. A file
that does not read as a font is skipped without a word. Two files of one family (Regular, Bold)
show once, as the one nearest regular. TTY lists only fonts with every letter the same width: a
font that is refused says "not monospaced" in the settings row. Real text only: Windows, pixels
on sixel.

**"get more fonts" says no connection.** The free fonts come from Google Fonts over HTTPS
(fonts.googleapis.com, then the file from fonts.gstatic.com). Offline, behind a proxy or with
Google blocked, nothing comes; the styles and your own files still work. A font already kept is in
the fonts folder and needs no network. "no font by that name": Google renamed or dropped it; the
list is rebuilt with `tools/build_google_fonts.py`. Delete in the font list removes only fonts that
came from Google Fonts (they are listed in `fonts/downloaded.txt`); a file you put there yourself
stays until you delete it.

**A font I was looking at in "get more fonts" is gone.** That is the preview: the font under the
cursor is fetched into `fonts-preview` beside the fonts folder and shown, and dropped when the list
closes without Enter. Only Enter keeps it.

**Ctrl+X did nothing in the font list.** It asks first: a notice says to press it again, and a
second Ctrl+X within 3 seconds removes every downloaded font. Fonts you put in the folder yourself
are never removed there; Ctrl+O opens the folder to take them out by hand.

**Ctrl+O opened nothing.** It hands the fonts folder to the system's file manager (Explorer;
`xdg-open` on Linux, `open` on macOS). With no file manager, the folder is `fonts` in spektr's
config folder (`%APPDATA%\spektr\fonts` on Windows).

**Rounded Tamil or Urdu looks like clean, not round.** By choice: Tamil keeps Mukta Malar and
Urdu keeps Cairo in the rounded style. Hindi, Bengali, Gujarati, Punjabi, Malayalam and Odia are
Baloo. If those look square too, the face files are missing: a build for Linux or macOS ships
none (no text rasteriser there), and a source copy needs `spektr_audio/fonts` whole.

**My own font shows a plain face for some lines.** The font has no letters for that script
(most Latin fonts have no Hindi or Japanese): those lines are written in clean. Delete or move the
file and the setting stays; the words are in clean until the file is back.

**A line shows in a plain face though a style is picked.** The style has no face for that script
(rounded has no Hindi, pixel only Latin), or the face lacks one of its letters, or the mode
refuses the style (the row says why).

**A line leaves while it is still being sung.** The file gives a line's start, not its end: spektr
guesses how long singing it takes (at least six seconds), and calls a long wait after that a
break. A very slow, drawn-out line can be taken for one.

**No spectrum behind Lyric Line.** The backdrop is drawn in the terminal style only, so far.

**What it is.** The Lyrics mode draws the words of the song. There are none
inside the music, so spektr asks [lrclib.net](https://lrclib.net) for them,
using the title and the artist your system already knows. The words that come
back are timed, so the mode can show the line being sung and sweep through it.

**What you see.** One line in plain words, and that line is the diagnosis.

| It says | What that means |
|---|---|
| Lyrics lookup is off | nobody has asked for it yet. Press `c`, open the **lyrics** row with →, turn **lyrics lookup** on |
| Waiting for the song title | the system has not told us what is playing. See [Now playing](#now-playing) |
| Looking for the lyrics... | we asked lrclib.net (and Kugou, Kuwo, NetEase, QQ Music and JioSaavn, if needed) and they have not answered yet |
| No lyrics found for this song | none of lrclib.net, Kugou, Kuwo, NetEase, QQ Music and JioSaavn has that title and artist |
| Could not reach the lyrics site | lrclib.net did not answer, or refused, or a filter answered in its place: no network, a DNS blocker, a firewall, a login page, a wrong clock, or it is busy. It asks again every 20 seconds. `spektr --doctor` says which, under **lyrics lookup** |

**"No lyrics found" for every song.** One song without words is normal. Every song is not: something is in the way.
The programs up to 26 December 2026, 06:19 UTC, also say it when the site refuses to answer or a filter answers in its
place. The first ones, and the 0.7.0 on PyPI, say it for any failed connection. The files since 28 December 2026 at 15:50 UTC say "Could not reach the
lyrics site" for all of these. Find out which it is:

- `curl -sS -o /dev/null -w '%{http_code}\n' 'https://lrclib.net/api/search?q=queen'` must print `200`. Anything else is
  the network: a VPN, a DNS blocker, a filter.
- `lyrics-misses.txt` in spektr's settings folder lists the songs the site knew nothing about: the time, the title, the
  artist and the length in seconds, as your player gave them. A strange title or length there is the reason.
  Every song fails and there is no such file: the site never answered.
- An old program says 0.7.0 too, and the install line skips it. Install with `SPEKTR_FORCE=1`, see [Now playing](#now-playing).

**The music plays on YouTube Music, and no song has lyrics.** Look in `lyrics-misses.txt`: titles ending in
`| YouTube Music` are this. The player hands over the tab's name, and spektr up to 26 December 2026, 06:19 UTC, and the
0.7.0 on PyPI, look for a song called that. The files since 28 December 2026 at 15:50 UTC take the site's name off.

**Linux, and the music plays in Chromium.** spektr says "Waiting for the song title" and stays there. The Linux programs
up to 26 December 2026, 06:19 UTC, and the 0.7.0 on PyPI do this. The files since 28 December 2026 at 15:50 UTC read the song.
Firefox, mpv (with mpv-mpris) and VLC work in all of them. To see what your player tells the system, run
`playerctl -a metadata`: a title there and none in spektr is a bug worth reporting. Nothing there means the player says nothing.

**A video in the browser.** The player gives the video's name and the channel, not the song and the artist.
spektr reads `Queen - Bohemian Rhapsody (Official Video)` by `QueenVEVO` as the song by Queen. A film with
a story round the song is longer than the song: its words come without times.

**Fix.** Almost always one of three things. The setting is off, so nothing is
sent at all. The system does not say what is playing, so there is no title to
send; that works on Windows and Linux, and on a Mac it never will, because the
system does not tell programs. Or the service simply has no match, which is
common with local files and with anything renamed.

**If the words are late, early, or stuck.** spektr reads the song's position
from your system's media session once a second while Lyrics is showing, so it
follows seeks and pauses on its own. The picture tells you which case you are in.
A thin bar and a time (`1:12 / 3:45`) at the bottom mean the position comes from
the player and the words are locked to it. A dim note, *timing estimated*, means
your player does not report a position, so spektr started a clock when it first
saw the song; a song that was already playing then will be behind. Press `[` to
pull the words half a second earlier and `]` half a second later, as often as
you like. Those keys are the sensitivity keys everywhere else; they only mean
this in the Lyrics mode. *II paused* means the player says it is paused.

If the words never move, check the note at the bottom. Browsers and some
players report no position at all; the media player that ships with your
system, Spotify and most desktop players do.

**A famous song has no lyrics.** spektr writes each song that ended with none into
`lyrics-misses.txt` (next to the settings on a computer, in the app's own files on Android; it
never leaves the machine). Send that file, or the names in it: each one is a case to fix. To see
how the finder does on known songs, run `python tools/lyrics_bench.py` (add `--native` for the
song's own script).

**Native script in the terminal looks wrong.** Lyrics script: Native script prints those lines
as text and lets the terminal shape them, so the terminal's font decides. Tamil and Malayalam
come out tight in Windows Terminal: it gives a letter cluster one cell. A box means the font has
no such letters; set a fallback font in the terminal. Lines sit a little off centre: spektr
guesses the width, the terminal knows it. With a panel, banner or transparent theme up, the lines
go back to Latin letters until it closes. Lyric Line prints those lines double size in Windows Terminal, one row elsewhere
(`SPEKTR_DOUBLE_LINES=1` forces double, `0` turns it off). Arabic at normal size shows small gaps
between letters: the terminal's fallback font, squeezed into a cell each.

**Lyrics in the song's own script (Android).** Settings, lyrics script: native. If a song stays in
Latin letters, nobody has uploaded its words in its own script; spektr keeps timed words over
untimed ones, whatever the script.

**Lyric Line ignores the font I picked.** It did not ignore it; the line did not fit.
Lyric Line never cuts a font in half. If the line is too wide or too tall for the
font in this window, it draws the line in the pixel letters instead, and in plain
type if even those do not fit. Big fonts (Colossal, Def Leppard, Slant Relief,
Acidtronics) need a big window and a short line; make the window bigger or the
terminal font smaller, and short lines will show in them first. Small fonts (Calvin S,
Tmplr, Future Smooth, Pagga, ANSI Compact) fit almost anything. Two more reasons: the
font lacks a letter or digit in the line (Acidtronics and Adome have letters only, so
a line with a number drops to pixel), or the line is in an alphabet the fonts do not
have (Cyrillic, Greek, Chinese, Japanese, Korean), which is always drawn in plain type.
Punctuation a font lacks is simply left out.

**"No lyrics" for a song that has them.** First try it again: a network miss is not
remembered, the next lookup asks fresh. lrclib.net's busy answers (503) are asked again twice
by themselves now. A title the player shortens ("Oo Antava") is found inside the catalogue's
longer one only when the artist also matches, so a wrong or empty artist makes it miss. An
artist in another script (米津玄師) is matched by title and length, so a player that reports no
length cannot match it.

**The lyric sweep crawls, or a word stamp shows up as text.** A line before a long break
is swept in the time it takes to sing (0.15 s a cell, at least 6 s), then waits. If the
words run early or late by the same amount all song, the file may carry `[offset:]`, which
is obeyed; `[` and `]` nudge on top of it. Text like `<00:12.50>` on screen means an old
build: enhanced-LRC word stamps are cut out now.

**Trying another font in Bootleg or TTY.** Set `SPEKTR_BOOTLEG_FONT` or `SPEKTR_TTY_FONT` to a
font's key before starting spektr (PowerShell: `$env:SPEKTR_TTY_FONT = "smslant"`). Any built-in or
banner font works; an unknown name is ignored and the mode keeps its own (Alphabet, Standard). This is
for testing; it is not a setting and nothing is saved.

**TTY shows the line in plain type, not big letters.** The big line is figlet's Standard font,
five rows tall, so it needs a window about 9 rows high. It falls back to plain type when a word is too wide for the window,
the window is too short, or the line has a letter Standard cannot spell (Chinese, Japanese, Korean, Indian scripts drawn as they are). The lines
already sung are always plain type, like a terminal's output, stacked dim above the big line in the
middle; the oldest drop off when there is no room under the prompt. The first line has none above it.

**Bootleg's letters are hard to read, or the log is thin.** The letters sit on a dark band
across the window, with the log above and below. The letters are Alphabet, one fixed font, five rows tall, each letter drawn out of copies of itself. The
word being said is the brightest colour of the theme and underlined, the other words one step
cooler, the log cooler still. Lyrics with no word timing (plain lyrics, not synced ones) light
the whole line, since there is no word to pick. A theme whose colours are close
together at the low and high end blurs that. Try another theme. A word too wide for the font
(about sixteen letters in a 70-column window) drops to pixel letters, then plain type. Bootleg ignores the lyric line font and
backdrop settings (even a saved `plain`); the font is always Alphabet (`SPEKTR_BOOTLEG_FONT` overrides it for testing). Grey `░` boxes around
the words mean an old build with Pagga, whose paper is left out since 2026-10-09. The side panel needs a window 76 columns wide and 12 rows tall; below that
the terminal fills the window. The jack-in plays on every new song, and again after a resize.

**Which languages.** Latin with accents, Cyrillic, Greek, Chinese, Japanese and Korean draw
as they are written. Hindi, Punjabi, Gujarati, Bengali, Odia, Tamil, Telugu, Kannada and
Malayalam come out in Latin letters (Hindi as Hinglish), because they cannot be drawn in their
own letters yet. Press `c` and set **lyrics script** to **English letters** to also have
Russian, Greek, Korean and Japanese kana in Latin letters. Arabic and Thai do not draw and say so ("These lyrics
are in a script spektr cannot draw yet."). The Latin spelling of the Indian scripts comes from
rules, so a word can be off ("Kesriya" for Kesariya); when LRCLIB has a Latin version of the
same recording, spektr uses that instead. If a character shows as a box, your terminal font has
no glyph for it: pick a font with one, such as Noto Sans CJK or a Nerd Font with CJK fallback.
If a Japanese or Korean line looks one cell off from the rest, tell me which terminal it is.

**No lyrics at all?** Two things look like this. spektr asks for the song under the name your
player gives it, so a title full of extras can miss: it tries a second, cleaned-up search
before giving up. And a song that LRCLIB only has in an Indian script used to show "cannot draw
yet"; it is drawn in Latin letters now.

**What leaves your machine.** The song title and the artist name, to
lrclib.net, and nothing else, and only while a lyric mode is on the screen. If the first
answer is missing, or is in an Indian script, one more request goes to the same server with the
title cleaned of its extras and the first artist: still only those two strings. If lrclib.net
has no timed words, the same two strings go to Kugou (krcs.kugou.com and lyrics.kugou.com),
then to Kuwo (search.kuwo.cn and www.kuwo.cn), NetEase (music.163.com) and QQ Music (c.y.qq.com),
with the song's length if your player reports it. If none of them has any words, the last ask is
JioSaavn (www.jiosaavn.com), for plain words. All of it over HTTPS. NetEase and QQ Music refuse
connections from India; there they fail at once and cost nothing. A whole lookup gives up after 12 seconds.
The setting is off until you turn it on, or take the maker's settings at the first start. The answers are kept in memory while
spektr runs, so a song is not sent twice in one session, and they are gone when it
quits. Only a miss is written down, in `lyrics-misses.txt`, and it stays on your machine. To ask again for a song that
had no lyrics, restart spektr.

## Settings file

**Where it is.** `%APPDATA%\spektr\config.json` on Windows, `~/.config/spektr/config.json`
elsewhere. Your loadouts sit next to it in `loadouts.json`, your themes in `themes/`.

**What spektr promises about it.** An update never rewrites it. spektr writes only the
settings you change while it runs, onto the file as it is on disk at that moment, and leaves
every other line alone: a value this version does not know, a value it would not have
chosen, a key from a newer version. If you change nothing, the file is not touched at all.
A write goes to a temporary file first and replaces the old one in one step, so a crash
halfway leaves the old file whole. The installers and uninstallers never touch this folder.

**What you see when it goes wrong.** A warning, "settings file: ... could not be read, so
spektr started with its defaults". The file has something JSON cannot read, usually a typo
from editing it by hand: a missing comma or quote, or a comment.

**Fix.** spektr has already kept your file as `config.json.unreadable`, next to it, before
writing anything. Open that one, fix the typo, and copy it back over `config.json` while
spektr is closed. A file saved by Notepad with a byte-order mark is fine; spektr reads it.

## Speed

`spektr --doctor` draws your mode, and three others for comparison, at your window's size and
times them. "3.1 ms a frame at 200 x 50 (19% of a frame at 60 fps)" means the mode itself takes
3.1 of the 16.7 ms a frame has. The writer and the terminal take more on top, so anything under
half is comfortable. Over 80% for your own mode is marked [!!]: lower the frame rate, leave eco on
auto, or make the window smaller (a smaller font is a bigger grid).

"music analysis" is the part that runs all the time, picture or not. Under 20% of a core is normal.
"hears: digital silence" means audio arrives but nothing is playing on that device.

**The picture lags further and further behind, at unlimited fps?** The terminal is drawing slower
than spektr sends frames. spektr now holds a frame back when more than 2 writes are waiting, so the
lag stops growing; the picture just moves a little less often. If it still lags, lower the frame
rate in settings (`c`), or leave eco on auto.

**A mode switch hitches?** The modes likeliest next are drawn once in the background so their
first frame on screen is cheap: the next few in the list and the last one you left. A jump to a
mode further away was not drawn ahead and can hitch once. The classic morph (settings, "morph") costs more than clean: about 13 ms a
frame with pixels at double detail, against 1 for clean. On a slow machine pick clean or swarm:
swarm never draws the old mode during the switch (its last picture flies), so it costs the new
mode's frame and about 1 ms more. Swarm looks like a clean morph on a switch to or from a text or
block mode: only dot pictures fly.

**A freeze of about a second right after start?** Fixed on 2026-12-08. The blue-noise mask that
Night Train's moonlight, the postcards and the morphs use was made at start by thousands of small
FFTs, about a second of solid work, while the first frame waited for it. It now ships ready-made
(`spektr_audio/_bluenoise_table.py`). If a start still hitches, the first frame of a scene mode
builds its land for the window's size once: about 75 ms for Night Train at 190x50 with pixels at
double. That is one dropped frame, and again after a resize, not a freeze.

## The frame rate changes by itself

**What it is.** The **eco** setting is on **auto** by default. spektr looks at the
machine it is running on and eases its own frame rate to fit, so it stays out of the
way of whatever else you are doing.

**What you see.** A short message ("easing off to 30 fps: running on battery"), and the
picture moves a little less often. The eco row in settings (`c`) says what it is doing
right now and why.

**Why it happens.**
- On battery it draws at up to 30 frames a second. With a low battery, or battery
  saver on, 20.
- If the whole machine is busy, or spektr is a heavy guest on a machine with few
  processors, it steps down one level at a time, at most once every eight seconds.
- It comes back the same way, one step at a time, after twenty calm seconds. Plugging
  in does not bring it back at once, on purpose.

Eco only changes the frame rate and the bars. To also take away the extras (morphs between
modes, banner animations and the postcard's shrunk copy of the screen, the lyric modes easing a
line in), turn on **barebones** in settings. It is a separate switch, so eco's auto mode never
does it for you. To keep the motion but drop the banner's picture, set **banner style** to
**minimal**; **name** keeps an animated name but never draws the live mode. See
[Banners](#banners).

**Fix.** Nothing is broken. To stop it, set eco to **off** in settings, or start with
`spektr --eco off`. **on** keeps 30 fps and fewer bars all the time. A frame rate you set
yourself is the ceiling: it never draws faster than you asked, only slower when needed.
On a desktop on mains power with processors to spare it does nothing at all.

**Separate from eco, always on:** if a frame takes more than half the time between two frames,
spektr ticks a little slower (6 fps at a time) and climbs back once frames fit again. With pixels
pictures have their own rate: 30 a second through a mode switch, climbing toward 60 once a mode
has held the screen for a second and a half and a picture takes under half the time between two.

**Some modes do not run at the rate you set.** A mode can hold its own band whatever the frame
rate setting says (`MODE_FPS` in the widget): Night Train holds 40 to 60 pictures a second, its
ticks capped at 60 even on unlimited, and draws at double detail, because at fine detail it gave
22. The fine-detail scenes (Lanterns, Skyline, Lighthouse, Breakers, Vinyl, Accelerando, Spider
Lily, Higanbana) cost the most to draw and send: on a 190 x 50 window with sixel they hold 30
pictures a second, ticking at 30 (measured 2026-12-03; it was 15 to 30 before a double cut was
fixed), however high the setting. A mode that cannot hold 30 steps down a detail instead.
A heavy mode (Scatter) stays near 30, Flame and Pulse near 40; that is the rule working, not a
fault. When a
picture gets too slow, the picture rate comes down first and the ticks only after. Press `p` to
see the frame time and the rate it runs at now.

## Banners

The banner is the card that says which mode came up, and the notes and warnings. **banner style**
in settings (`c`) picks its look: **postcard**, **name** or **minimal**.
Opening a panel folds a plain card lying over it. A warning stays, and a card that comes later still lies
on top until it closes.

**postcard** shows the screen shrunk into the card, live, whatever the mode draws with: text,
blocks or sixel pixels all come out as braille dots, so it always fits the card. A thin line stays
one dot thin; a soft stipple stays sparse dots; a painted background stays solid. The card is as
tall as the screen's shape asks at its width, up to a quarter of the window (12 rows at 190 x 50).
A card is rebuilt at most 20 times a second. The card
follows where the picture is busiest and glides there, so a scene with its action at the bottom
shows the bottom. The words ride the top edge of the box: they sit where a title would for
under a second, then slide left and come back round from the right. The bottom edge is the time
left. Words too long for the edge stay inside, under the picture. Lyric modes are the exception: they write their words small instead, because
a shrunk line of text is unreadable. The card shows the animated name instead when there is no
picture yet (the first frame of a mode) or **barebones** is on.

**name** is the mode's name in pixel letters, in capitals, with an animation of its own. Every
animation shows the whole name lit after a short entrance (under half a second); the motion is
round the word, not through it. Two modes that share an animation differ in their dots, lines and
light. A name that reads half drawn for more than a second is a fault: say which mode.

**minimal** has no card. A note is glass: dark cells under the letters only, the picture right up
to them. Warnings and errors are glass too, since 2026-12-03 (before, they still popped up as the
big box). They show their sign (`▲` warning, `■` error) and a stripe down the left edge in their
colour. The stripe is the time left: its rows go dim from the top until it leaves. An error's
heading flashes as it arrives.

**The banner draws over pixels as text.** With pixels on, the cells under a banner are text for
as long as it is up; the rest stays pixels. While it unfolds or folds, the whole picture is text
for that moment. Minimal hands over only the cells under its letters.

**A banner's letters or bar stay on the lyrics after it closed** (fixed 2026-12-09). Lyrics, Lyric
Line and TTY with a real-text style draw their words as one picture. Windows Terminal draws text
over a picture, so the cells a banner wrote stayed visible through it until something blanked
them, and the picture blanked cells only the first time it went out. Now the rows a banner leaves
are blanked first. Still there? Say which mode, which banner style, and whether it goes when the
next line comes.

## Installing

`spektr --doctor` cannot help if spektr never starts. These are the ways it does
not get that far. Find the words you see, then go to the section.

| You see | Go to |
|---|---|
| `'irm' is not recognized as an internal or external command` | [Wrong window](#wrong-window) |
| `Method invocation is supported only on core types in this language mode` | [Locked PowerShell](#locked-powershell) |
| `The download failed`, `Unable to connect`, `Could not establish trust relationship` | [No download](#no-download) |
| `Windows protected your PC` | [SmartScreen](#smartscreen) |
| `Access is denied`, `spektr.exe` is gone, `Failed to load Python DLL`, `contains malicious content` | [Blocked by the PC](#blocked-by-the-pc) |
| spektr was installed yesterday, today it is gone | [Lab PCs forget](#lab-pcs-forget) |
| `spektr is not recognized`, `spektr: command not found`, an old spektr starts | [Not on PATH](#not-on-path) |
| `The download does not match the release` | [Changed on the way](#changed-on-the-way) |
| The installer says `spektr is running` | [Still running](#still-running) |
| `IPersistFile::Save failed; code 0x8007007B` | [The 0.6.0 setup bug](#the-060-setup-bug) |
| pip says `from versions: none` | [Python too old](#python-too-old) |
| `metadata-generation-failed` while pip builds numpy | [Free-threaded Python](#free-threaded-python) |
| `No module named spektr_audio` | [No module named spektr_audio](#no-module-named-spektr_audio) |
| `error: externally-managed-environment` | [pip not allowed](#pip-not-allowed) |
| `pip` or `py` is not recognized, `No module named pip`, `Python was not found` | [No pip](#no-pip) |
| `GLIBC_2.28 not found`, `Exec format error`, `Permission denied`, `failed to map segment` | [Linux binary](#linux-binary) |
| The installer says PortAudio or libpulse is missing | [Linux audio libraries](#linux-audio-libraries) |
| `running scripts is disabled on this system` | [Scripts disabled](#scripts-disabled) |
| The installer's name is boxes, plain letters, or does not move | [The installer looks wrong](#the-installer-looks-wrong) |
| You want another folder, an older version, or no PATH change | [Installer settings](#installer-settings) |

A failed update never costs you the spektr you had. The installer puts the new one
beside the old one, runs it, loads every mode, and only then swaps them. If it stops, it says so and the old one still works. Not so where it goes
through uv (a Mac, an ARM Linux, an old Linux): uv replaces first, and the check comes after.

Two things are true of almost all of these. First, nothing is wrong with spektr
or the download; the machine said no. Second, there are three ways in, and a PC
that blocks one often allows another:

1. The one-line install. A folder with `spektr.exe` in it, or a single `spektr` on Linux.
2. Python: `py -m pip install --user spektr-audio` on Windows, then
   `py -m spektr_audio`.
3. uv, which brings its own Python and needs no admin: install
   [uv](https://docs.astral.sh/uv/), then `uv tool install spektr-audio`.

### Installer settings

The installers ask no questions about the install. They read these from the environment. Set one in the same window, then
paste the line.

| Setting | What it does | Where |
|---|---|---|
| `SPEKTR_VERSION` | installs that release, like `v0.6.0`, not the latest | all |
| `SPEKTR_DIR` | installs there. Default: `%LOCALAPPDATA%\spektr`, or `~/.local/bin` | Windows, Linux |
| `SPEKTR_FROM` | installs a file you already have, no download | all |
| `SPEKTR_FORCE` | installs again when you already have that version | Windows, Linux |
| `SPEKTR_NO_LAUNCH` | does not offer to start spektr at the end | all |
| `SPEKTR_NO_PATH` | leaves PATH alone | Windows |
| `SPEKTR_NO_SHORTCUT` | no Start Menu entry | Windows |
| `SPEKTR_USE_UV` | uses the Python package through uv, not the binary | Linux |
| `NO_COLOR` | plain text, no animation | all |

Where the install goes through uv, uv picks the folder and always installs again.

Any value turns a switch on:

```
$env:SPEKTR_NO_PATH = 1; irm https://raw.githubusercontent.com/MrEmoji27/spektr/main/install.ps1 | iex
curl -fsSL https://raw.githubusercontent.com/MrEmoji27/spektr/main/install.sh | SPEKTR_DIR=~/bin sh
```

On Windows the setting stays until you close that window.

### The installer looks wrong

**What you see.** The logo coarse, or made of boxes, or no blue and nothing moving.

**What it is.** Coarse: the old Windows console and the Linux text console have no quarter blocks
and no braille in their fonts, so the installer draws the logo in half blocks there. Boxes: your
terminal's font has none of those and the installer could not tell. No blue: `NO_COLOR` is set, or
the output goes to a file. The movement is a drum loop, not your music; spektr does the listening once it runs.

**Fix.** None needed. The install is the same. For plain text, set `NO_COLOR` to 1 first.

### Wrong window

**What you see.** `'irm' is not recognized as an internal or external command`.

**What it is.** You pasted the Windows one-liner into Command Prompt. `irm` and
`iex` are PowerShell words. Command Prompt does not know them.

**Fix.** Open **PowerShell** (Start, type PowerShell) or Windows Terminal, and
paste it there.

### Locked PowerShell

**What you see.** The one-liner stops before it prints anything useful, with
`Cannot invoke method. Method invocation is supported only on core types in this
language mode.`

**What it is.** Constrained Language Mode. Locked-down PCs switch PowerShell to a
cut-down version of itself that cannot call most of .NET, and the installer
needs .NET to download and check the file. Check with:

```
$ExecutionContext.SessionState.LanguageMode
```

`FullLanguage` is normal. `ConstrainedLanguage` is this.

**Fix.** You cannot switch it off; the PC's owner set it. Use the Python way, or
download `spektr.exe` from the release page in a browser. On a PC this locked,
expect [Blocked by the PC](#blocked-by-the-pc) next.

### No download

**What you see.** `The download failed`, with a reason under it: `Unable to
connect to the remote server`, `The remote name could not be resolved`, or
`Could not establish trust relationship for the SSL/TLS secure channel`. On
Linux, curl says the same in its words.

**What it is.** The network will not let you reach GitHub. School and office
networks block sites, or send everything through a proxy, or open every secure
connection to look inside it. The last one is what "trust relationship" means.

**Fix.** Try another network: a phone hotspot is enough. Or download `spektr.exe`
(or the Linux `spektr`) on any machine that can, and carry it over. Then just
run it. It does not need installing. If you want it installed properly, on
PATH and in the Start Menu, carry `install.ps1` (or `install.sh`) across too,
and run it from the folder holding both:

```
$env:SPEKTR_FROM = "$PWD\spektr.exe"; Get-Content -Raw .\install.ps1 | iex
SPEKTR_FROM="$PWD/spektr" sh install.sh
```

`spektr-windows.zip` works there in place of `spektr.exe`, and what it installs starts faster.

pip behind a proxy takes `--proxy http://host:port`; ask whoever runs the
network for the address.

### Changed on the way

**What you see.** `The download does not match the release.`

**What it is.** GitHub publishes a checksum for every file. The installer works out
its own from what came down, and the two differ. Something between GitHub and you
changed the file: a proxy that rewrites downloads, or a cache holding a broken copy.

**Fix.** Run it again. If it says so twice, use another network. Do not run the file
you got.

### Still running

**What you see.** `spektr is running`, and the installer waits.

**What it is.** Windows does not let anyone replace a program while it runs.

**Fix.** Press `q` in spektr. The installer sees it close and goes on. No spektr on
screen? Look for `spektr.exe` in Task Manager and end it.

### SmartScreen

**What you see.** A blue box: `Windows protected your PC`, when you open
`spektr.exe` or the setup.

**What it is.** A warning, not a block. Windows has not seen this program many
times before, and it is not signed, because signing costs money.

**Fix.** **More info**, then **Run anyway**. If there is no Run anyway button,
the PC's owner removed it; see the next section.

### Blocked by the PC

**What you see.** Any of these:

- The one-line install stops at **Checking it starts** and says Windows
  would not let `spektr.exe` run (`Access is denied`), or that something deleted
  it. Older copies of the installer crash here with a raw `Start-Process` error.
- `spektr.exe` was there and now is not in `%LOCALAPPDATA%\spektr`.
- `Failed to load Python DLL`, naming a file in a `_MEI` folder in your temp
  folder.
- PowerShell: `This script contains malicious content and has been blocked by
  your antivirus software.`

**What it is.** The PC is locked down. School labs and work laptops often do not
let you run programs from your own user folder (AppLocker or a similar policy),
and antivirus often deletes a program it has never seen before. The single
spektr.exe unpacks itself into your temp folder each time it starts, and that
folder is blocked too; the one-line install and the setup do not do that. The last message is antivirus refusing the idea of "download a
script and run it", whatever the script is. To such a policy spektr is a
stranger. Nothing is wrong with spektr and nothing is wrong with the download.
The PC said no.

**Fix.** On your own PC: let it through your antivirus, then install again. On a
PC someone else runs: ask them. Or skip the .exe. If Python 3.10 or newer is
installed, it is already allowed to run, and spektr is plain Python:

```
py -m pip install --user spektr-audio
py -m spektr_audio
```

Use `py -m spektr_audio` and not `spektr`. The `spektr` command pip makes is
also a small .exe in your user folder, and the same policy will refuse it.

### Lab PCs forget

**What you see.** spektr worked yesterday. Today `spektr` is not found and the
folder is empty.

**What it is.** Many lab PCs put themselves back the way they were at every
restart (Deep Freeze, Reboot Restore, and friends). Everything you installed is
thrown away. Your settings too.

**Fix.** Nothing to fix. Install again each session, or keep `spektr.exe` on a USB
stick and run it from there, if the PC lets you.

### Not on PATH

**What you see.** Install said it worked. Then `spektr` gives `The term 'spektr'
is not recognized` on Windows, or `spektr: command not found` on Linux.

**What it is.** PATH is the list of folders your terminal searches for commands.
The installer adds spektr's folder to it, for the window you pasted the line into and for
new ones. Any other window that was already open read PATH before the change. On Linux, the
installer puts spektr in `~/.local/bin`, and some systems leave that folder off
PATH; the installer tells you when, and prints the one line that fixes it for your shell.

**An old spektr starts instead?** Two copies, and the first one on PATH wins. Usually the
other one came from pip. The installer names it. `py -m pip uninstall spektr-audio` removes
it on Windows; `where.exe spektr` (or `command -v spektr` on Linux) shows which one runs.

**Fix.** Open a new terminal. With the setup (spektr-...-setup.exe), a terminal opened from the
Start menu or Explorer sees the new PATH at once since 2026-12-09; an older setup needed a
sign-out. Uninstalling takes spektr's folder back off PATH. If it is still not found, run it by its full path:
`%LOCALAPPDATA%\spektr\spektr.exe` on Windows, `~/.local/bin/spektr` on Linux.
On Linux, to fix it for good, add this line to `~/.bashrc` (or your shell's own
file), then open a new terminal:

```
export PATH="$HOME/.local/bin:$PATH"
```

If the file is not there at all, it was never installed or something took it:
see [Blocked by the PC](#blocked-by-the-pc).

### The 0.6.0 setup bug

**What you see.** `spektr-0.6.0-setup.exe` stops while making shortcuts with
`IPersistFile::Save failed; code 0x8007007B. The filename, directory name, or
volume label syntax is incorrect.`

**What it is.** A bug. The 0.6.0 installer names a Start Menu shortcut
"what am I listening to?", and Windows does not allow `?` in a file name. It
fails on every PC. Fixed in 0.7.0.

**Fix.** Until 0.7.0 is out, use the one-line install or `spektr.exe` on its own. Both
are in the README.

### Python too old

**What you see.**

```
ERROR: Could not find a version that satisfies the requirement spektr-audio (from versions: none)
ERROR: No matching distribution found for spektr-audio
```

**What it is.** spektr needs Python 3.10 or newer. pip hides every version your
Python is too old for, then says there are none. Older pip does not tell you
why. Ubuntu 20.04 ships Python 3.8, so this is what it says there. Check with
`python3 --version`.

**Fix.** On Linux, do not use pip at all. The one-line install gets the Linux
binary, which needs no Python:

```
curl -fsSL https://raw.githubusercontent.com/MrEmoji27/spektr/main/install.sh | sh
```

Elsewhere, get a newer Python, or use uv, which brings its own.

### Free-threaded Python

**What you see.** pip downloads numpy as source, tries to build it, prints a long error and ends with
`metadata-generation-failed`. The words `This is an issue with the package mentioned above` are
about numpy.

**What it is.** Python 3.13 comes in two builds. The second, `3.13t`, is an experiment that runs
without the global lock. numpy ships no ready file for it, so pip tries to compile one. With
both installed, plain `py` can pick the experiment. Look:

```
py -0p
```

A star on `3.13t` is this. `py -m venv` makes the same kind of environment, so pip fails in there too.

**Fix.** Name the normal one:

```
py -3.13 -m pip install --user spektr-audio
py -3.13 -m spektr_audio
```

Or `py -3.13 -m venv` for a new environment; the old one cannot be changed over.

### No module named spektr_audio

**What you see.** `py -m spektr_audio` says `No module named spektr_audio`.

**What it is.** One of two things. Your spektr is 0.6.0 or older: the module was called `spektr`
then, and there was no `spektr-audio` command and no `--doctor`. Or pip put spektr in one Python and
`py` started another.

**Fix.** Ask the Python you are using what it has:

```
py -m pip show spektr-audio
```

`Version: 0.6.0` means update it, `py -m pip install -U spektr-audio`. If that is still the newest
there is, start it with `py -m spektr`. `Package(s) not found` means the other Python has it:
`py -0p` lists them all, and `py -3.13 -m spektr_audio` picks one.

### pip not allowed

**What you see.** `error: externally-managed-environment`, and a long note about
the system Python.

**What it is.** Newer Linux (Ubuntu 23.04 and later, Debian 12 and later, and
others) does not let pip put things into the Python the system itself runs on.
That is a good rule. Do not break it with `--break-system-packages`.

**Fix.** Use the one-line install, or `pipx install spektr-audio`, or uv. Each
gives spektr a place of its own.

### No pip

**What you see.** One of these:

- Linux: `pip: command not found`, or `No module named pip`.
- Windows: `'py' is not recognized`, or `Python was not found; run without
  arguments to install from the Microsoft Store`.
- Windows, after pip worked: `WARNING: The scripts spektr-audio.exe and
  spektr.exe are installed in '...\Scripts' which is not on PATH`.

**What it is.** Ubuntu ships Python without pip. Windows ships no Python at all;
typing `python` there opens a shortcut to the Store, not Python. The warning
means pip worked and put the `spektr` command where your terminal does not look.

**Fix.** Linux: use the one-line install or uv; neither needs pip or sudo.
Windows: install Python 3.10 or newer from python.org (tick **Add python.exe to
PATH**), or use the one-line install and never touch Python. After the warning,
start spektr with `py -m spektr_audio` (`py -m spektr` on 0.6.0 and older).

### Linux binary

**What you see.** Running the Linux `spektr` says one of these:

- ``version `GLIBC_2.28' not found``
- `cannot execute binary file: Exec format error`
- `Permission denied`
- `error while loading shared libraries` with `failed to map segment from
  shared object`

**What it is.** In order:

- Your Linux is older than the binary. It needs glibc 2.28: Ubuntu 18.10,
  Debian 10, Fedora 29, or newer.
- The binary is for x86-64 PCs. Yours is something else, a Raspberry Pi or an
  ARM laptop. The one-line install knows this and uses uv instead; a hand
  download does not.
- The file was not marked as a program. Downloads never are.
- spektr unpacks itself into `/tmp` each time it starts, and your `/tmp` does not
  allow programs to run from it (`noexec`). Locked-down machines do this.

**Fix.** In order:

- Use uv. Its Python runs on much older systems. The one-line install goes that way by
  itself when the binary does not start.
- Use the one-line install, or uv.
- `chmod +x spektr`, then `./spektr`.
- Point it at a folder you own:

```
mkdir -p ~/.cache/spektr-tmp
TMPDIR=~/.cache/spektr-tmp spektr
```

### Linux audio libraries

**What you see.** The installer says `PortAudio missing` or `libpulse missing`,
with a command. Or spektr starts and nothing moves.

**What it is.** spektr talks to your sound system through two libraries the
system provides: PortAudio and libpulse (PipeWire gives you libpulse through
`pipewire-pulse`). The binary cannot carry them; they must match your system.

**Fix.** Run the command the installer printed. On Ubuntu and Debian it is
`sudo apt install libportaudio2 libpulse0`. No sudo, on a lab PC? Then only the
person who runs it can add them. Ask.

### spektr will not quit on Linux

**What you see.** You quit, the screen comes back, but the process sits there, or ends with
`Aborted`. Fixed 2026-12-01.

**What it is.** The audio library's own exit step waited for a lock that an open recorder
held. spektr now closes every recorder before that step runs. If you still see it, run
`spektr --doctor` and send the output.

### Scripts disabled

**What you see.** `uninstall.ps1 cannot be loaded because running scripts is
disabled on this system.`

**What it is.** Windows refuses `.ps1` files by default. The install still
worked, because it was pasted, not run from a file.

**Fix.** Run `spektr-uninstall` (it is a `.cmd`, which Windows allows), not
`uninstall.ps1`.

## Hits

Settings (`c`), **react to**: hits (the default) reacts to every hit in five bands, low to
air; beat pops once a beat, on the hit that lands with the beat clock. If the picture looks busier than you like
on a song, try beat; if a dense song looks dead, check it is on hits. Gonio Beat shows the
kicks it hears: each one punches the trace and leaves an echo of its shape.

**Beat pops in the wrong place, or hardly at all?** With react beat the picture trusts the beat
clock: a pop needs a hit within 0.12 of a beat of it. A song where the clock sits half a beat out
(rolling-bass EDM is the known case) pops rarely or off the beat. Use hits for that song.

Said yes to the maker's setup before 2026-11-29? It set motion glide and react beat. Both were
remade that day. Glide catching a little less than snappy is expected: it holds a body between
beats.

**Kicks and drops (2026-11-25).** With hits, three things in the engine, for every mode:

- The bars are cut from long windows (170 ms for the bass), which smear a kick flat: on a
  156 BPM EDM track the bass bars moved 0.1 dB from before a beat to after it. Each bar now
  carries how far the last 21 ms stand over its own window, so a kick pops and the bars fall
  between kicks.
- With a tempo the bars fall fast enough to show the next kick: snappy in at most half a beat,
  glide inside 0.9 of one. The old glide's 0.75 s fall held them up through a 385 ms beat.
- A drop is the bass back at full after seconds away. Every mode gets it as a full-strength
  beat with a flash. It finds the drops in the test EDM track 70 to 150 ms late, and fires
  about once in two minutes on pop (a chorus coming in on the bass). A drop that fades in
  over seconds is not one it hears.

The auto-gain also climbs slower (about 2.5x), so a quiet build does not fill the bars before
the drop lands. With beat the bars are sharpened and lifted on the beat only; the fall cap and the drop
work as with hits.

**Beat first (2026-11-26).** With a tempo, the hits between the beats (hats, bass notes) light the
modes at a third of their strength, and only a big hit near a beat fires a mode's effects. A
mode that flickers between the beats on a steady song, while the beat itself looks flat: the
tempo may be wrong (the beat clock is then off the music), so the dimming lands on the real
beats. Tap along and compare with the tempo spektr shows. No tempo yet (the first seconds, or
free time): every hit at full strength, as before. Retro's floor and sun stripes move in a step on each
beat and rest between, by design; with no tempo they slide.

**Fires on the way up (2026-11-27).** A hit fires when its rise clears the threshold, about 6 ms
into a kick, and its light grows to the peak's over the next hop or two. Before, it waited for the
peak and a hop more: 18 ms, a 60 fps frame late. Both react settings use these hits. A song whose
tempo spektr reads at half (a 227 BPM song read as 114) catches fewer beats: the bars fall in half a beat of the
tempo it believes, which is a whole real beat. Known, left alone: the fixes cost more than they
gave (`docs/code-notes/spektr_audio/react.md`).

**Double or half tempo (2026-11-27).** The off-beats flash as hard as the beats and the tempo spektr
shows is twice what you tap: it read the eighths as the beat. A fast reading (140 BPM or more) is
halved only when nothing pulses under it, every other pulse is at least 1.25x taller, and the
shorter ones are steady; it takes about 2 s of music to decide. Stays double on purpose when the
two halves are about as loud: which one is the beat would be a coin toss, and double still lights
every beat. Shows half of what you tap on a fast song (a 167 BPM song read as 84): every other beat
is dim. That is the rule misfiring; it happens on 3 of 100 tapped pop songs. A tempo a third
fast (120 on a 90 BPM song) was a dotted-eighth lag winning; the score now counts the eighths
under a beat, and no tapped song reads 4:3 any more. The beat half a beat off all song, tempo right:
the off-beat is louder than the beat on that song (offbeat guitar or keys); known, not fixed. The synthetic cases
are in `tests/test_tempo.py`: a kick-snare backbeat at 150 and 174 must stay, eighth hats at 76 and
88 must halve.

What fools it: a filter sweep with high resonance (a 303 after an accent) can read as extra hits
in the mid and high bands, about one in four on synthetic acid. `python tools/acid_bench.py`
scores the detector on tracks where every hit is known.
## Learned beat detector

A personal build can keep time on a small trained network (code-notes audio/learned.md). It runs
only when `learned_beats.npz` is in the config folder (`%APPDATA%\spektr` on Windows,
`~/.config/spektr` elsewhere, next to `config.json`).
Beats worse with it? Set `SPEKTR_NO_LEARNED=1`, or delete the file: spektr goes back to its
hand-made detector. A file from another build or a damaged one is ignored without a word. A model
too slow for the machine (2 ms a hop, three in a row) is switched off for the session.

## Wild modes

Retro, Tunnel, Tunnel In or Warp bounce on every beat: fixed 2026-11-29, update spektr. They
were filed with the wild modes for a few days; they are scenes and are not slammed.

The wild group (Riptide, Twin Storms, Arc Storm, Shatter, Falling Bricks, Falling Bricks Wide) and Crosscurrent
slam on every beat: a punch out from the middle, a jolt for the storms, a bump for the block
boards, a flare of colour. Slams land a beat apart
on a song and on every other beat of some very fast ones: the beat clock runs at half their
tempo (it does on 2 of 115 tapped songs), and the slam follows the clock. No slams at all: no
tempo yet (the first seconds of a song, or music with no steady beat); then it goes by the
onsets. The slam is motion and a few colour steps, never a whole-screen flash.

The beat takes some seconds to come right after a break? The clock waits 4 s before it will jump
half a beat (since 2026-11-29), so that a few bars of loud off-beats cannot move it. A clock that
really was half a beat out is put right that much later.

Slams land between the beats for a stretch of a song? The beat clock has locked the off-beat:
right tempo, half a beat out. It happens on rolling basslines (a bass note on every off-beat
eighth). The slam only follows the clock; the fix is in the tracker (audio/tempo.py).

## Christmas Tree

A short pause the first time it comes up at a size: the tree is built then (about 125 ms at fine
detail, 50 ms at double), and kept. Then a frame only lights it, about 4 ms at fine. The bulbs
stay dark: they light with melody notes and the chord, so a song with no clear tune leaves them
softly on, and silence puts them out after a second and a half. They come in only as the tree
is lit from the star down, in the first six seconds. A bulb reads as a block: it should not, its
colour cells hold only the bulb; report the size and detail.

A dark tree on the terminal is the tree waiting for music: it lights from the star down when
the music starts and goes dark again after a second and a half of silence. The app keeps an ember
in silence on purpose (the preview before capture). A shooting star comes only on a strong
downbeat or a drop, at most one every seven seconds; a quiet song may show none.

No trunk up the middle, only a solid mass of needles? Before 2026-12-09 the trunk stopped under the
lowest boughs. Update spektr.

The tree is in your theme, not green and red? Its own colours (`christmas`, top of the `t` picker
while the tree is up) were turned off when another theme was picked on it: pick `christmas`. Other
modes are never in it. During the second a morph takes, the tree is in the theme like the others.

## Rainbow on the tablet

Coarse blocks, or no rainbow at all on Crosscurrent, under an animated theme: update the app
(2026-11-29). Part of the screen black under rainbow, cut straight down: a shader working in 16
bits; report the tablet and the mode.

## Pixels

Settings (`c`), **pixels**: sixel. Nothing changes? The terminal has to draw sixel and say so when
spektr starts: Windows Terminal 1.22 or later, WezTerm, foot, xterm started with `-ti vt340`.
`SPEKTR_NO_PROBE` set, or output not a terminal, means spektr never asks and stays text.

**kitty and Ghostty do not draw sixel.** They have a picture protocol of their own: pick **pixels**: kitty.
Not inside tmux, screen or zellij. Alacritty and GNOME Terminal draw no pictures at all: the dot modes stay
braille there, and nothing is broken. The settings row says "not in this terminal" when that is the reason.

kitty pictures slow or in steps over ssh? There they go as text, 50 to 500 KB each. On one machine they go
through shared memory (`/dev/shm/spektr-*`, deleted by the terminal as it reads them).

Only the dot modes go as pixels. Bars, Readout, meters and anything else with text or blocks in
it stays text; that is the design, not a fault. So does a lyric line printed as the terminal's own
text (lyrics script native, a script spektr cannot draw in dots).

A dot mode looks coarse with pixels on? It could not hold 30 pictures a second (30 ms a frame, half
a second running) and stepped down: fine to double, double to single. If other programs had the
machine then (a third of it or more), it climbs back a step at a time: ten seconds on, once the
load is down to 60% of what it was, after two seconds of quick pictures. Falls again soon after?
The wait doubles, up to 80 s. A mode slow on an idle machine stays down; switch away and back and
it tries full detail again. The fine scenes (Lanterns, Skyline, Lighthouse, Breakers, Vinyl,
Accelerando, Night Train, Spider Lily, Higanbana, Christmas Tree) step down from fine first; one that always looks
like the others at double has too few pixels a cell (under 8 x 16, a small font). A step down
starts the scene over: the lanterns in the air go. A notice unfolding or folding draws the picture
as text for that moment; once it is up, only its own cells are text.

Lanterns turns coarse now and then at full screen with pixels, on an idle machine: fixed
2026-12-10, update spektr. Its pictures sat at 28 ms against the 30 ms line.

Vinyl jerks or turns coarse at full screen with pixels: fixed 2026-12-22, update spektr. A picture
took 22 to 31 ms and one over 33 leaves a 100 ms hole. It takes about 12 now.

Higanbana turns coarse (it looks like text) a few seconds into its opening, every time it comes
up: fixed 2026-12-09, update spektr. Its open redrew on every picture at fine detail, too slow.

Fine scenes drop to the coarse picture and stay there, even after choosing pixels again: fixed
2026-11-29, update spektr. The limit was 20 ms, which Breakers needs on an idle machine, and a step
down lasted until pixels were chosen again.

Lyric Line, Lyric Gonio or Lyric Gonio Hollow show no words with pixels on: fixed 2026-11-29,
update spektr. A line handed to the terminal as text was drawn under an image, which has no text.

A scene jumps to a different picture (other lanterns, another moon) as a morph ends, or freezes
for a fifth of a second there: fixed 2026-11-26, update spektr. The morph drew it from a second
copy at double detail and handed over to the fine copy when it ended.

The picture turns to text while a picker, settings or help is open: fixed 2026-11-26, update
spektr. A side panel handed the whole screen back to Textual; now only the panel's box is
Textual's and the picture stays pixels round it.

A strip of the picture blinks or tears while a banner slides in or out (worst with glow on): fixed
2026-11-14, update spektr. Text written over a sixel image erases it, and Textual was rewriting
the whole row for one changed banner cell. Still there? Run `python tools/term_stress.py` and
report the terminal's name and version.

The picture jumps down a line, or the screen scrolls: the terminal is drawing the image taller
than the cell size it reported. Report it with the terminal's name and version.

## Glow

Settings (`c`), glow, needs a terminal that runs a pixel shader: Windows Terminal on Windows,
Ghostty on Linux and macOS. Anywhere else it says "no glow here", and that is not a fault to fix:
Kitty, Alacritty, WezTerm, GNOME Terminal, Konsole, iTerm2, Terminal.app and the old Windows
console cannot load one. If a crash left a shell glowing, `spektr --glow-off` takes it out.

The glow shrinks in a lyric mode? That is on purpose: in Windows Terminal the lyric modes get a
7 px glow, not 16, so the big line does not glow into the lines under it (`glow.tighten`). The
terminal reloads the shader when the mode changes, so the screen may blink once. Ghostty keeps the
full glow: it reads its shader only at start.

The fine scenes look soft or foggy with glow on? Each of thousands of tiny dots spills a little
light, and summed it fills the dark between them. `FLOOR` in `shaders/glow.hlsl` (glow.glsl for
Ghostty) drops glow fainter than it; raise it for crisper fine scenes, at the cost of the faint
halo round sparse dots (Scatter). `STRENGTH` is how bright the rest glows. The terminal reloads
the shader by itself; spektr copies the package's shader over its own copy at every start.

The terminal glows before spektr even starts? The PC froze or lost power while spektr had glow
on. Glow is a shader path written into the terminal's own settings, and spektr takes it out when
it closes; a watcher process takes it out if spektr itself dies. A frozen PC kills both, so the
path stays and the terminal glows from boot. Run `spektr --glow-off`, or open and close spektr
once: either takes it out. If it keeps happening, make Windows run `spektr --glow-off` at
sign-in (Task Scheduler, trigger "At log on"); with no glow left behind it does nothing.

Ghosts or wrong colours round a mode that fills the screen (Chladni, Plasma) with glow on: an
older glow did that, glowing every colour into its neighbours. Update spektr; the shader file is
rewritten when glow turns on.

## Broken terminal after spektr

**What you see.** spektr is gone but the window is wrong: no cursor, nothing you
type shows, every mouse move prints junk like `[<35;12;8M`, or the old output is
gone.

**Why.** spektr turns the terminal into an app: another screen, mouse reports,
no cursor. A clean exit turns it back. A hard death (a crash in native code,
`taskkill /F`, killed from Task Manager) cannot. Since 0.7.0 a small watcher
process sees spektr die and turns it all back within a second.

**Fix.** Type `spektr --reset-terminal` and Enter, even if you cannot see it.
Still wrong: close the tab and open a new one.

## Android app

The one device it has been tested on: a Lenovo Tab P11 Pro Gen 2 (TB132FU), 11.2-inch 2560x1536
OLED at 120 Hz, Kompanio 1300T, Mali-G77 MC9, Android 14, in landscape. Every number below comes
from it. On anything else, say so in a report: the doctor's device rows give the model and GPU.

**"Android wants the microphone permission for capture: allow it".** The permission was refused. Android
files every kind of sound capture under "microphone". spektr takes what the device plays and never
opens the microphone. Tap the line, then Permissions, Microphone, allow, and come back: the line is
gone. Refuse twice and Android stops asking, so pressing start only brings the line back.

**"capture did not start" or "capture broke off".** Android gave no recording, or ended one that ran.
Press start again. If it comes back, `adb logcat -s spektr` has the reason.

**The name on the home screen arrives a different way each launch.** On purpose: neon flicker,
light streak or equaliser, picked at random, each with its own quiet loop after. Nothing to fix.
A name in another script than Latin gets a plain beam in place of the traced streak (the strokes
are mapped for "spektr" only). Debug builds pin one: `--es herointro streak` (or `bars`,
`flicker`).

**The name is already there, still, when the start screen ends.** Fixed 2026-12-09: on a second
launch with the app still in memory, the arrival was marked as played and armed under the start
screen. Each launch resets it now. Still skipped? The arrival counts frames, at most 50 ms a step,
so a stall cannot eat it: look at `adb logcat | grep Choreographer` for skipped frames at launch.

**A free font in the font list says Google Play services could not be reached.** The download goes
through Play services' font provider. A device without them (some Chinese-market tablets, de-
Googled phones) cannot fetch; the styles, faces and script fonts still work. "no connection":
the device is offline or Google is blocked on the network. A font that was fetched stays in the
app and needs neither.

**"what's new" is gone from the home screen.** It moved: settings, about, what's new.

**The controls at the bottom look different.** That is the deck. Settings, picture, deck:
"flat" is one surface, "boxed" puts each control in its own box. The deck hides while a panel is
open; close the panel and it comes back.

**Stop goes to black, or the picture vanishes and comes back.** Settings, picture, stop: "fade"
goes to black, "morph" dissolves the picture and brings it back, "glide" lets the music fade out
and settles straight into the home screen.

**A word hops when the sweep reaches it.** On the tablet that is word pop "jump". The desktop
has no jump since 2026-12-08: it lifted the whole line, not the word. A config that still says
"jump" is read as "glow" (the word burns brighter in place). "off" drops it.

**The start screen wears the wrong colours.** It wears the theme that was on screen when you
left, a shuffled one too. Pick the theme, leave and come back.

**The words wait on the dots for minutes, or run past the end.** The upload was timed for another
cut of the song. Since 2026-11-09 words timed more than 10 s past the song's end are not trusted:
spektr asks the other catalogues, and failing them shows the words untimed. If it still happens
the upload's last line falls inside the song; note the title, artist and length.

**A scene looks coarser on one device than another.** 44 modes are drawn by the GPU (the
lo-fi scenes, the cosmos skies, the fields but Dither, the tunnels, Warp, Auroras, Retro, Radial,
Arcs, Riptide, Twin Storms, Needle, the JP machines, Crosscurrent), and each picks its own detail: it starts at
about 2.2 million dots for the screen, then the app times what the scene really costs the GPU and
makes dots bigger when it costs over 40% of a frame, smaller while it costs under half that. The
stats line in `adb logcat -s spektr` shows it: `[gpu field 1.53px 5.0 ms]` is 1.53 screen pixels a
dot and 5 ms of GPU. A higher frame rate leaves each frame less, so the dots grow. To compare,
force a size: the debug build's `--ef dotpx 1.0` (native pixels) to `3.0`.

**Every mode slows down at once, after a switch, until a restart.** The GL renderer gave up.
`adb logcat -s spektr` says `grid renderer failed: N frames in a row`. Since 2026-11-25 one bad
frame is skipped (`grid renderer: a frame failed`, once) and only 30 in a row stop it; before,
one frame did. The stats line losing its `[gpu field ...]` tag on GPU modes is the same sign.

**Home goes bright and the controls vanish after a while.** The screensaver: 20 s untouched on
home, the name, the deck and the hint fade out and the mode rises from 35% to 70%. A touch brings
them back and presses nothing. Settings, picture, screensaver: off, and the tablet
sleeps on its own timeout instead (it stays awake on home while the screensaver is on).

**The picture sits a few pixels off, a thin strip at one edge.** OLED protection: everything
drifts up to 3 dp on a slow orbit so nothing burns in. Settings, picture, oled protection: off
holds it still. The lyrics move with the grid, so they stay on their cells.

**The spektr name flickers at launch.** On purpose, once a launch, character by character.

**Which modes can this device's GPU take?** Settings, device, gpu test. Each row: the frame
rate held, the detail it settled at, the GPU's time (`untimed` with no GPU timer). "drops" with
"the engine is what falls behind" means Python, not the chip: lower the frame rate. Debug builds:
`--ez gputest true` starts it, and the rows go to `adb logcat -s spektr` as `gpu test:`.

**A GPU-drawn mode shows cells on one phone.** Its shader did not build there, or the GPU lacks
what it needs: `adb logcat -s spektr` says `GPU scene N failed to compile` with the driver's
reason, or `points path failed to build`. Star Trails needs ES 3.2 or float colour buffers. The
doctor's graphics row names the GPU and its GL version, and a GPU scenes row lists the ids
drawn in cells. A dot size stuck where it started means no
`GL_EXT_disjoint_timer_query`: pick scene detail by hand.

**The app will not turn upright.** On purpose since 2026-11-24: landscape only, both ways round.
(A terminal pane taller than wide still works: towers, moons, hills and buildings keep the size a
3:2 screen gives that width, `scene_height`, and the scene gains sky.)

**I want the scenes finer, or easier on the battery.** Settings, picture, scene detail. "auto" is
the timing above; "sharp" one pixel a dot; "balanced" 1.6; "light" 2.5.

**My saved mode Swell opens Breakers.** Swell was removed in 0.7.0; Breakers is the other sea.

**The words are too small.** Settings, lyrics, lyric size: up to 2x, in Lyrics and Lyric Line (real text). In Lyric Line it raises the
ceiling the line fits under: a very long line is held by the width and grows less.

**The home name's glow does not react to the music.** On purpose: it breathes on its own. Following the
music meant hooking into every sound the tablet played, and that broke playback. Until you press start,
spektr does not listen.

**The home name stays "spektr" during a song in another language.** It changes once the language
is known: from the title at once when the title is in its own script, else after the words are
found. A Latin title with words only in romaji stays "spektr".

## The browser preview

The [site](https://mremoji27.github.io/spektr/) runs spektr's engine inside the page. A browser is a
locked box. It hears only what you hand it. That explains nearly everything here.

| It says | What it is |
|---|---|
| No audio came with the share | The browser shared a picture and no sound. Try again and tick **Share audio**. For all the sound of the machine, share the whole screen, not a window. |
| This browser cannot share audio | Use Chrome or Edge on a computer. Or take the demo beat, or a file: those work without sharing. |
| Permission refused | You, or a setting, said no. Allow it in the browser's settings for the site. Nothing was captured. |
| could not load https://cdn.jsdelivr.net/... | Python comes from jsDelivr, one library from PyPI. A blocker or a work network stopped it. |
| engine zip missing (404) | Only on your own copy of the site: run `python site/build_engine.py` first. |

**It is slow.** The page has one thread for everything, and the C helpers are not in it. The line at the
bottom says how many milliseconds Python takes for a frame. Make the window smaller. The app on your
machine is much faster.

**Only seven modes.** On purpose. The rest are in the app. Bars and Chladni Extreme can flash fast on
fast music: see [Flashing light](#flashing-light).

## Crash reports

When spektr crashes it writes a report and says where: a plain text file in spektr's settings
folder, under `crashes` (`%APPDATA%\spektr\crashes` on Windows, `~/.config/spektr/crashes`
elsewhere). The next start says so too. `spektr --crash-report` prints the newest one; send it with
the bug. It holds the version, the system, the terminal, the mode on screen, your settings, what
went wrong and the last things spektr logged. Your home folder is written as `~`, and it holds no
audio. Nothing is sent anywhere by itself. The ten newest are kept.

A crash inside native code (a library, not Python) leaves the stacks of every thread behind,
and the next start turns them into a report. Not on Windows: there the stack logger fires on
exceptions libraries handle themselves, and once crashed spektr doing it.

spektr died and the shell now types `[555;77;33M` and the like when the mouse moves: the terminal
is still in mouse mode, because spektr had no chance to put it back. Close that tab, or in
PowerShell run ``Write-Host -NoNewline "`e[?1000l`e[?1002l`e[?1003l`e[?1006l`e[?1049l"``.

On Android: settings, doctor, **crash report**, copy.

## Still stuck

1. Run `spektr --doctor --save`. It writes `spektr-doctor.txt`. Your home
   folder is replaced with `~`. It does name your audio output device (for
   example your headphones, which can carry your name), your Windows version
   and your terminal. Nothing else personal is in it. Read it before you send
   it anyway. That is good practice. If it cannot write the file in the folder
   you are in (an administrator prompt starts in `C:\Windows\System32`), it
   saves to your home folder and says so.
2. Open an issue at <https://github.com/MrEmoji27/spektr/issues> and attach it.
   Say what you see, and which mode and theme. A screenshot is worth a thousand
   words and costs nothing.

Keep it simple. Most problems here are one setting. Fix the setting.
