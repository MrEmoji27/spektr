# `spektr_audio/cli.py`

Notes moved out of the code (see [the index](../README.md)). Grouped by where they sit.

## `__getattr__`

*Line 12, above `if name.startswith("__"):`:*

Python itself asks modules for dunder names -- ``from .cli import main``
checks for ``__path__`` -- and forwarding those imported the whole UI
toolkit for ``spektr --version``.

## `(module)`

*Line 77, above `_OPTIONS = {`:*

Every option, and whether it takes a value. Anything else on the command
line is a mistake worth saying out loud: a mistyped flag used to be ignored,
and spektr started as if nothing had been asked.

*Line 84, above `"--check-modes": False,`:*

for the release builds: loads every mode's code (see below)

## `_plugins_installed`

True when the plugins folder holds anything at all.

``spektr --list-modes`` answered in 390 ms, and none of it was printing: it
imported the mode registry, which imports the renderer, which imports numpy.
The catalogue the registry is built from already says every name, blurb and
hidden flag the listing prints, because the registry is seeded from that same
file. So with nothing in the plugins folder the catalogue is the answer, and
numpy never has to load.

Anything in the folder means the slow path, even a file that registers
nothing: the price of a wrong listing is higher than the price of an import.
That is why this is a directory listing and not a call into
``plugins.discover()``, which would have to import the registry to answer.

It needs the config folder, which is why ``config_dir`` lives in
``spektr_audio/config.py`` and not in the palette: the palette imports numpy
and rich, and asking it where the settings live is exactly the cost this is
trying to avoid.

## `_catalogue_rows`

Every built-in mode as ``(name, blurb, hidden, plugin)``, or None when the
catalogue cannot be trusted.

The plugin column is None on this path because a plugin mode can only exist
once the registry has been loaded, and getting here means it was not.

None means "ask the registry instead", and there are two ways to earn it. The
file may be missing or unreadable: a source checkout without the generated
catalogue, a partial install, a half-copied tree. Or the registry may already
be in this process and disagree, which is what a mode registered at runtime
looks like. The catalogue cannot be checked against the mode modules without
importing them, so drift between the two is caught by ``tests/test_catalog.py``
instead, and in the process the registry is seeded from the very rows being
compared, so agreeing is the normal answer.

## `_list_modes`

Print every mode, the catalogue unless a plugin may have added one to it.

The formatting is unchanged on purpose: the fast path and the slow path print
the same bytes, and ``tests/test_cli_compat.py`` pins them without an
``--update``.

Hidden modes are listed here and nowhere else in the UI. They are
still selectable by name, so a listing that omitted them would make
them unfindable rather than merely unoffered.

``_registry_rows`` is the old listing: the registry imported, the
plugins loaded through ``_load_plugins`` so one that fails is still
reported on stderr, then every registered mode. That code moved out of
``main`` only so both paths can reach it, and ``_load_plugins`` is now
called from the app path too rather than written out twice.

## `_glyph_test`

Show whether this terminal can draw the modes that need octants.

There is no way to ask a terminal "do you have a glyph for U+1CD1E". A
missing one renders as a replacement box, not as an error, and the modes
that use them are perfectly happy — so the only reliable detector is a
person looking at a row of characters. Hence this: print the ones that
matter beside a reference row everything can draw, and say plainly what to
conclude.

The three rows are three different questions. Block Elements have been in
every terminal font for decades and are the control. The octant block is
Unicode 16 (2024) and is what the ``Fine`` and ``Ultra`` modes are built
on. The last row is the handful of patterns Unicode did *not* put in the
octant block, which fonts ship least reliably — spektr already avoids
those in what it draws, and they are here because seeing which of them
work says how far ahead of the standard a font actually is.

## `_plugins_cli`

*Line 272, above `found = P.load_all()`:*

load_all() does the discovery itself and returns the *loaded* records

## `main`

*Line 370, above `for stream in (sys.stdout, sys.stderr):`:*

A console inherits whatever code page the terminal happens to be in.
spektr prints braille and the → between theme colours, so force UTF-8
before anything writes — otherwise --list-themes and --diagnose raise
UnicodeEncodeError on a default Windows console. The frozen exe already
does this in packaging/entry.py; this covers the pip-installed script.

*Line 381, above `if "-h" in argv or "--help" in argv:`:*

The three that need nothing, answered before anything heavy is imported:
--help, --version and --list-modes. The first two print a string. The
third reads a tuple of tuples, and stays out of the audio libraries for
the same reason the other two do.

*Line 387, on `and "--check-modes" not in argv:`:*

--check-modes loads every mode's code on purpose, and it is the flag that
says the frozen build still has all of them. Both flags together used to
print the mode count, so the order is kept: the listing waits until the
check has had its say, and costs 390 ms only then.

It also loads this system's own file (`platform/windows.py`, `linux.py` or `macos.py`) through
`nowplaying.load_reader`. That file is loaded by a computed name too, so a packed program can miss it,
and then it dies on the first ask for a song title, seconds after every other check has passed.
Both installers run this flag before they put a new copy in place.

*Line 391, above `from .capture import install_shutdown_filter`:*

Before anything touches the audio libraries: their destructors can raise
during interpreter shutdown, and the traceback lands on screen after the
UI is gone, which reads as a crash on exit.

*Line 420, above `mode_registry.load_all()`:*

Loads every mode's code, which is the one thing --version and
--list-modes do not: they read the catalogue. A frozen build that is
missing a mode module passes those two and dies on its first frame,
which is exactly how 0.5.5 first shipped. The release builds run
this, so that cannot happen quietly again.

*Line 470, above `from .render import set_cell_mode`:*

Set before any mode draws: the subcell packers read it, so a mode never
has to know which geometry it is being rendered into.

*Line 473, above `fps_raw = _arg(argv, "--fps")`:*

``unlimited`` spelled out, and 0 as its numeric form. ``if fps:`` would
have quietly dropped the sentinel on the floor, since 0 is falsy.

*Line 494, above `atexit.register(config.save, app.settings, app._config_dir)`:*

Flush the session's settings at interpreter exit as well as on a clean
unmount. Closing the terminal or Ctrl+C can skip Textual's teardown on
some platforms, and a preference that only commits on a well-behaved quit
resets on every exit path people actually use. atexit fires on normal
shutdown and on KeyboardInterrupt; it is registered here, not in the
class, so a test constructing a Spektr never writes the real config.

## `--glow` (2026-11-05)

`_glow()` prints the two shaders in `spektr_audio/shaders/` and the settings line for each
terminal: Windows Terminal's `experimental.pixelShaderPath` (the path through `json.dumps`, so the
backslashes come out doubled and paste straight into settings.json) and Ghostty's `custom-shader`
(a forward-slash path). Runs before the capture filter and the terminal check: it touches nothing
but stdout. See `shaders.md`.

## `--list-fonts` (2026-10-03)

Every Lyric Line font: pixel, the built-in ones by key and name, plain; then the user's folder
(`fonts.user_dir()`), the fonts found in it and every file skipped with its reason. Calls
`fonts.load_user_fonts()` itself. See `fonts/__init__.md`, "Your own fonts".


## `--reset-terminal` and the terminal guard (2026-11-07)

Before `app.run()`: `termguard.save`, and when it saved, `glow.start_watcher`. `app.run()` sits in
a `try` whose `finally` calls `termguard.done`. `--reset-terminal` writes the reset and sane console
modes by hand (`termguard.reset_now`), before any other flag is looked at.
