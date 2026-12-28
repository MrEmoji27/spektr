# Contributing to spektr

Fixes are welcome. Small ones most of all: one bug, one change, one test.

## Before you write code

- **A bug.** Open an issue, or go straight to a pull request if you already have the fix.
- **A new mode, or anything big.** Open an issue first. A no costs you one line there, not a weekend.
- **A mode of your own** needs no permission. Write it as a [plugin](docs/plugins.md): same decorator, same
  contract as the built-in ones.
- **A security hole.** Not a public issue. Read [SECURITY.md](SECURITY.md).

## Setup

Python 3.10 or newer.

```bash
git clone https://github.com/MrEmoji27/spektr
cd spektr
pip install -e ".[dev]"
python -m spektr_audio
```

There are three small C files. With a compiler they get built. Without one, Python does the same work, slower.

A checkout uses the same settings folder as the spektr you have installed. To keep yours safe, give it another:

```powershell
$env:APPDATA = "$env:TEMP\spektr-dev"; python -m spektr_audio
```

```bash
XDG_CONFIG_HOME=/tmp/spektr-dev python -m spektr_audio
```

## Where things are

- [docs/architecture.md](docs/architecture.md): the line between the engine and the screen. Read it first.
- [docs/code-notes](docs/code-notes/README.md): every file, what it does and why. The code itself has few comments;
  the reasons live there.
- [docs/debugging.md](docs/debugging.md): from what you see to what it is.

## The rules

1. **Test what it does.** A fix comes with a test that fails without it. Check behaviour, not shape: a mode can
   return the right arrays and draw the wrong picture.
2. **Both copies of the engine.** Android ships its own copy of `spektr_audio/`. After any change there, run
   `pwsh android/scripts/sync-python.ps1` and commit the result. Never edit the copy by hand. A test compares
   the two. No PowerShell? Say so in the pull request and I will sync it.
3. **Pictures do not change by accident.** `tests/golden/` holds what every mode draws. If you meant to change one, run
   `python tests/golden.py --update` and say so in the commit message.
4. **Write it down.** Behaviour changed: add an entry under "Unreleased" in [CHANGELOG.md](CHANGELOG.md) and update the
   file's code note. Say what was wrong and why. Short sentences.
5. **Keep it small.** No new dependency without a good reason. No reformatting of lines you did not come for.

## Check it

```bash
python -m pytest tests/ -q              # everything; about ten minutes
python -m pytest tests/test_lyrics.py -q   # one file, while you work
pip install ruff && ruff check spektr_audio tests
```

No sound device needed. The tests bring their own sound.

## The pull request

Say what was broken, what you changed, and how you know it works. For something you can see, add a picture, and name your
terminal and system.

GitHub runs the tests on Linux. On your first pull request it waits until I press a button, so no result for a while
is normal.

Used AI to write it? Fine, parts of spektr were made that way. Say so. You still ran it, you still understand it, and
you can answer for every line.

Your work goes out under the [MIT licence](LICENSE), like the rest. Your name stays on your commit.
