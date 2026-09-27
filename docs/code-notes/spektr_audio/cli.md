# `spektr_audio/cli.py`

Notes moved out of the code (see [the index](../README.md)). Grouped by where they sit.

## `__getattr__`

*Line 13, above `if name.startswith("__"):`:*

Python itself asks modules for dunder names -- ``from .cli import main``
checks for ``__path__`` -- and forwarding those imported the whole UI
toolkit for ``spektr --version``.

## `(module)`

*Line 78, above `_OPTIONS = {`:*

Every option, and whether it takes a value. Anything else on the command
line is a mistake worth saying out loud: a mistyped flag used to be ignored,
and spektr started as if nothing had been asked.

*Line 88, above `"--check-modes": False,`:*

for the release builds: loads every mode's code (see below)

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

*Line 239, above `found = P.load_all()`:*

load_all() does the discovery itself and returns the *loaded* records

## `main`

*Line 318, above `for stream in (sys.stdout, sys.stderr):`:*

A console inherits whatever code page the terminal happens to be in.
spektr prints braille and the → between theme colours, so force UTF-8
before anything writes — otherwise --list-themes and --diagnose raise
UnicodeEncodeError on a default Windows console. The frozen exe already
does this in packaging/entry.py; this covers the pip-installed script.

*Line 334, above `if "-h" in argv or "--help" in argv:`:*

The two that need nothing, answered before anything heavy is imported.

*Line 342, above `from .capture import install_shutdown_filter`:*

Before anything touches the audio libraries: their destructors can raise
during interpreter shutdown, and the traceback lands on screen after the
UI is gone, which reads as a crash on exit.

*Line 375, above `mode_registry.load_all()`:*

Loads every mode's code, which is the one thing --version and
--list-modes do not: they read the catalogue. A frozen build that is
missing a mode module passes those two and dies on its first frame,
which is exactly how 0.5.5 first shipped. The release builds run
this, so that cannot happen quietly again.

*Line 389, above `width = max(len(m.name) for m in mode_registry.MODES)`:*

Hidden modes are listed here and nowhere else in the UI. They are
still selectable by name, so a listing that omitted them would make
them unfindable rather than merely unoffered.

*Line 440, above `from .render import set_cell_mode`:*

Set before any mode draws: the subcell packers read it, so a mode never
has to know which geometry it is being rendered into.

*Line 445, above `fps_raw = _arg(argv, "--fps")`:*

``unlimited`` spelled out, and 0 as its numeric form. ``if fps:`` would
have quietly dropped the sentinel on the floor, since 0 is falsy.

*Line 465, above `atexit.register(config.save, app.settings, app._config_dir)`:*

Flush the session's settings at interpreter exit as well as on a clean
unmount. Closing the terminal or Ctrl+C can skip Textual's teardown on
some platforms, and a preference that only commits on a well-behaved quit
resets on every exit path people actually use. atexit fires on normal
shutdown and on KeyboardInterrupt; it is registered here, not in the
class, so a test constructing a Spektr never writes the real config.
