# spektr on macOS

Plain truth first. **Nobody has run spektr on a Mac yet.** The author has no Mac and
knows nobody who does. What is written here comes from reading the code and how macOS
works, not from watching it run. If a step below is wrong on your machine, that is a bug
in this page. Please say so (see [Tell us how it went](#tell-us-how-it-went)).

## What works

| Part | On macOS |
|---|---|
| The picture, all modes, themes, settings | Should work. It is plain Python drawing in a terminal. |
| Hearing your music | **Needs a loopback driver.** macOS does not let a program listen to what your speakers play. See [Hear your music](#hear-your-music). |
| Song title at the top, and shuffle "each new song" | **No.** spektr cannot read macOS Now Playing yet. Shuffle by time or by bar works. |
| Matching your screen's refresh rate | Written, never tried. If it fails, spektr falls back to 60 fps. |
| A ready-made program (`spektr.exe`, the Linux binary) | **None for macOS.** You install from PyPI. |
| The Android app | Not related. Ignore it. |

## Install

You need Python 3.10 or newer. Check with `python3 --version`.

The one line. It installs [uv](https://docs.astral.sh/uv/), which brings its own Python,
then spektr from PyPI:

```bash
curl -fsSL https://raw.githubusercontent.com/MrEmoji27/spektr/main/install.sh | sh
```

Run it again to update. This script has been tested on Linux, not yet on a Mac. If it stops, use one
of the lines below and [tell us](https://github.com/MrEmoji27/spektr/issues) what it said.

Or by hand, with the tool you already use:

```bash
pipx install spektr-audio
uv tool install spektr-audio
pip install spektr-audio
```

The command is `spektr`. `spektr-audio` does the same thing.

If it says PortAudio is missing, install it with [Homebrew](https://brew.sh):

```bash
brew install portaudio
```

## Hear your music

This is the hard part. Windows and Linux hand spektr a copy of the sound going to your
speakers. macOS does not. So you build the copy yourself, with a free driver.

1. Install **BlackHole 2ch**. It is a fake sound card: whatever goes into it comes back
   out as an input. `brew install blackhole-2ch`, or download it from
   [existential.audio/blackhole](https://existential.audio/blackhole/). Restart after the
   install.
2. Open **Audio MIDI Setup** (Spotlight, type its name).
3. Click **+** at the bottom left, then **Create Multi-Output Device**.
4. Tick your speakers or headphones **and** BlackHole 2ch. Put your real speakers first.
   Tick **Drift Correction** on BlackHole, so the two stay in step.
5. In **System Settings, Sound, Output**, pick that Multi-Output Device. Now your music
   plays out loud *and* into BlackHole.
6. Tell spektr to listen to BlackHole:

   ```bash
   spektr --devices
   ```

   Find the line that says BlackHole and note its number. Then:

   ```bash
   spektr --device <number>
   ```

   Replace `<number>` with the number you noted.

Two things to know:

- **The volume keys stop working** while a Multi-Output Device is the output. That is a
  macOS limit, not spektr. Turn the volume down in your music app, or switch the output
  back when you are done.
- **The first run may ask for the microphone.** BlackHole shows up as an *input*, and
  macOS guards inputs. If the picture stays flat, open **System Settings, Privacy and
  Security, Microphone** and switch your terminal app on. Then restart the terminal.

Still flat? Run `spektr --diagnose`. It opens every source for two seconds and says
which ones carry sound. More in [docs/debugging.md](debugging.md#listens-to).

## Which terminal

- **Best:** iTerm2, WezTerm, Ghostty or kitty. They draw the small blocks spektr uses
  and have full colour.
- **Terminal.app** (the one that comes with the Mac) has no 24-bit colour, so gradients
  band and some colours come out wrong. It runs, but it is not pretty.
- The Fine and Ultra modes draw with rare characters (octants). If you see boxes or `?`,
  run `spektr --cells quadrant` once. It is saved.
- Give it room: most modes want at least 60 columns by 16 rows.

Run `spektr --doctor` when something looks off. It names what is wrong on this machine
and how to fix it.

## Tell us how it went

If you have a Mac and 5 minutes, you would be doing this project a real favour.

1. Run `spektr --doctor --save`. It writes `spektr-doctor.txt`.
2. Open an issue at [github.com/MrEmoji27/spektr/issues](https://github.com/MrEmoji27/spektr/issues).
   Say what worked, what did not, and attach that file.

A working report lets macOS graduate from "should work" to "works".
