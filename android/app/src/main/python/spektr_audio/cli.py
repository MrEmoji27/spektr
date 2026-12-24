"""Command-line entry point and compatibility access to the UI shell."""

from __future__ import annotations

import atexit
import difflib
import sys

from . import __version__, config


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    from .ui import app as shell

    try:
        return getattr(shell, name)
    except AttributeError:
        raise AttributeError(f"module 'spektr_audio.app' has no attribute {name!r}") from None


_USAGE = """spektr: a terminal spectrum analyser for system audio

usage: spektr [options]
       spektr plugins <command>

start up
  --mode <name>        start in a given mode (see --list-modes)
  --theme <name>       start with a given theme (see --list-themes)
  --motion <m>         snappy or glide: reactive or smooth bars
  --react <r>          hits or beat: react to every hit in the sound, or once a beat
  --pixels <p>         text, sixel or kitty: dot modes as characters, or as real pixels
  --morph <m>          clean, classic or swarm: how one mode changes into the next
  --bands <n>          how many bars: 8 to 64, or 0 to fit the terminal
  --fps <n>            frame rate cap, 15 to 240, or unlimited for the
                       display's own refresh rate (experimental)
  --eco <auto|on|off>  auto eases the frame rate for battery or a busy
                       machine; on is 30 fps and fewer bars, always
  --shuffle <what>     modes, themes, both, or off
  --cells quadrant     draw the (o) modes with block elements only: half the
                       detail, works in every font (see --glyph-test)
  --background terminal
                       leave empty cells to the terminal, so its opacity or
                       acrylic shows through; --background theme undoes it

  Everything above is saved, so set it once.

audio
  --devices            list every audio device and exit
  --device <n>         use this device, by its number in --devices
  --mic                allow the microphone as an automatic source
  --diagnose           probe every source and report what it delivers: which
                       device the system calls the default, and which one
                       spektr chose. Start here if the picture is flat
  --monitor            run the capture headlessly and print level, gate and
                       bars once a second, for when --diagnose looks fine but
                       nothing moves

look it up
  --list-modes         every mode, including the opt-in ones
  --list-themes        every theme
  --list-fonts         every Lyric Line font, and the folder to drop your own into
  --glyph-test         can this terminal draw the (o) modes?
  --glow               the glow shaders for Windows Terminal and Ghostty, and the
                       line that turns each one on
  --glow-off           take out a glow spektr left in the terminal (after a crash)
  --reset-terminal     give the terminal back if spektr left it broken (no echo,
                       mouse garbage, no cursor); spektr also does it by itself
  --doctor             what this system is and what works on it; --save writes a report
  --crash-report       print the newest crash report, to send to the developer
  --no-check           skip the terminal check spektr runs before it starts
  --no-plugins         skip loading plugins this run
  --version            print the version
  -h, --help           this text

plugin commands:

  spektr plugins list            what is installed, and whether it is trusted
  spektr plugins trust <name>    review and approve a plugin's contents
  spektr plugins untrust <name>  revoke approval
  spektr plugins remove <name>   delete it from disk
  spektr plugins doctor          why is mine not loading?
  spektr plugins path            print the plugins folder
"""

_OPTIONS = {
    "--mode": True, "--theme": True, "--motion": True, "--react": True, "--pixels": True, "--morph": True,
    "--bands": True, "--fps": True, "--eco": True, "--shuffle": True,
    "--cells": True, "--background": True, "--device": True,
    "--devices": False, "--mic": False, "--diagnose": False, "--monitor": False,
    "--list-modes": False, "--list-themes": False, "--list-fonts": False, "--glyph-test": False, "--glow": False, "--glow-off": False, "--reset-terminal": False, "--crash-report": False,
    "--no-plugins": False, "--version": False, "-h": False, "--help": False,
    "--check-modes": False, "--doctor": False, "--save": False, "--no-check": False,
}


def _glow() -> None:
    """Where the glow shaders are, and the one line of each terminal's settings that loads them."""
    import json
    from pathlib import Path

    here = Path(__file__).resolve().parent / "shaders"
    print("A glow over the picture, drawn by the terminal on the GPU. spektr itself is unchanged.")
    print("The easy way: settings (c), glow. spektr puts the line below in while it runs and takes")
    print("it out when it quits. Set by hand, it stays: then every window of that profile glows.")
    print()
    print("Windows Terminal: settings.json, in a profile or in profiles.defaults:")
    print(f'  "experimental.pixelShaderPath": {json.dumps(str(here / "glow.hlsl"))}')
    print()
    print("Ghostty: in its config file:")
    print(f"  custom-shader = {(here / 'glow.glsl').as_posix()}")
    print()
    print("Reach, strength and what glows are #defines at the top of each file. Light themes: leave it off.")
    print()
    print("Other terminals cannot load a shader, so no glow there: Kitty, Alacritty, WezTerm,")
    print("GNOME Terminal, Konsole, iTerm2, Terminal.app and the old Windows console.")


def _list_fonts() -> None:
    from . import fonts

    fonts.load_user_fonts()
    print("built in:")
    print(f"  {'pixel':<22} spektr's own letters, sized to fit")
    for key, (name, _file) in fonts.FONTS.items():
        print(f"  {key:<22} {name}")
    print(f"  {'plain':<22} plain text")
    folder = fonts.user_dir()
    print()
    print(f"yours, from {folder}:")
    for key, (name, path) in fonts.USER.items():
        print(f"  {key:<22} {name}  ({path.name})")
    if not fonts.USER:
        print("  none yet: drop .flf, .tlf or .tdf files into that folder, then press r in spektr")
    for name, why in fonts.REJECTED:
        print(f"  skipped {name}: {why}")


def _fail(message: str) -> None:
    print(f"spektr: {message}", file=sys.stderr)
    raise SystemExit(2)


def _suggest(word: str, choices) -> str:
    """``   (did you mean X?)`` for the closest of ``choices``, or ``""``."""
    lowered = {str(c).lower(): str(c) for c in choices}
    near = difflib.get_close_matches(word.lower(), list(lowered), n=1, cutoff=0.6)
    return f"   (did you mean {lowered[near[0]]}?)" if near else ""


def _check(argv: list[str]) -> None:
    """Refuse anything on the command line that spektr does not understand."""
    i = 0
    while i < len(argv):
        token = argv[i]
        if token in _OPTIONS:
            if _OPTIONS[token]:
                if i + 1 >= len(argv) or argv[i + 1] in _OPTIONS:
                    _fail(f"{token} needs a value   (see: spektr --help)")
                i += 1
        elif token.startswith("-"):
            _fail(f"unknown option {token}"
                  + (_suggest(token, _OPTIONS) or "   (see: spektr --help)"))
        else:
            _fail(f"unexpected {token!r}   (see: spektr --help)")
        i += 1


def _choice(argv, flag: str, choices) -> str | None:
    """The value given for ``flag``, checked against ``choices``, any case."""
    raw = _arg(argv, flag)
    if raw is None:
        return None
    for choice in choices:
        if raw.lower() == str(choice).lower():
            return str(choice)
    names = [str(c) for c in choices]
    listed = ", ".join(names[:-1]) + f" or {names[-1]}" if len(names) > 1 else names[0]
    _fail(f"{flag} takes {listed}, not {raw!r}{_suggest(raw, choices)}")


def _mode_named(name: str, registry) -> str:
    """The registered name for ``name``, whatever its case, or a clear no."""
    if registry.get(name) is not None:
        return name
    names = registry.names()
    for known in names:
        if known.lower() == name.lower():
            return known
    _fail(f"no mode called {name!r}"
          + (_suggest(name, names) or "   (see: spektr --list-modes)"))


def _theme_named(name: str) -> str:
    """The theme called ``name``, whatever its case, or a clear no."""
    from .palette import AUTO, all_themes

    names = [AUTO, *all_themes()]
    for known in names:
        if known.lower() == name.lower():
            return known
    _fail(f"no theme called {name!r}"
          + (_suggest(name, names) or "   (see: spektr --list-themes)"))


_TRUST_WARNING = """
  This is Python. It runs with your privileges — it can read your files
  and reach the network. spektr cannot sandbox it. Read it first.
"""


_Row = tuple[str, str, bool, str | None]


def _plugins_installed() -> bool:
    """True when the plugins folder holds anything at all."""
    try:
        return any((config.config_dir() / "plugins").iterdir())
    except OSError:
        return False


def _catalogue_rows() -> list[_Row] | None:
    """Every built-in mode as (name, blurb, hidden, plugin), or None if unusable."""
    try:
        from .catalog import CATALOG
    except Exception:  # noqa: BLE001
        return None
    live = getattr(sys.modules.get("spektr_audio.modes"), "MODES", None)
    if live is not None and [m.name for m in live] != [row[0] for row in CATALOG]:
        return None
    return [(row[0], row[2], row[3], None) for row in CATALOG]


def _load_plugins(argv: list[str]) -> None:
    """Load the installed plugins, saying out loud about any that failed."""
    if "--no-plugins" in argv:
        return
    from .plugins import load_all

    for p in load_all():
        if p.error:
            print(f"plugin {p.name}: {p.error.splitlines()[-1]}", file=sys.stderr)


def _registry_rows(argv: list[str]) -> list[_Row]:
    """Every registered mode as (name, blurb, hidden, plugin), plugins and all."""
    from . import modes as mode_registry

    _load_plugins(argv)
    return [(m.name, m.blurb, m.hidden, m.plugin) for m in mode_registry.MODES]


def _list_modes(argv: list[str]) -> None:
    """Print every mode, the catalogue unless a plugin may have added one to it."""
    rows = _catalogue_rows() if "--no-plugins" in argv or not _plugins_installed() else None
    if rows is None:
        rows = _registry_rows(argv)
    width = max(len(row[0]) for row in rows)
    for name, blurb, hidden, plugin in rows:
        tag = f"  [{plugin}]" if plugin else ""
        mark = "  (opt-in: settings, or --mode)" if hidden else ""
        print(f"  {name:<{width}}  {blurb}{tag}{mark}")


def _glyph_test() -> None:
    """Show whether this terminal can draw the modes that need octants."""
    import os

    from .render import OCTANT_BASE, OCTANT_LUT

    def row(codes):
        return " ".join(chr(int(c)) for c in codes)

    print()
    print("  terminal:")
    for var in ("TERM_PROGRAM", "TERM", "COLORTERM", "WT_SESSION", "KITTY_WINDOW_ID"):
        val = os.environ.get(var)
        if val:
            print(f"    {var:<16} {val if len(val) < 40 else val[:37] + '...'}")
    print()

    print("  1. block elements — decades old, every font has them:")
    print("     " + row((0x2580, 0x2584, 0x258C, 0x2590, 0x2596, 0x2597, 0x2598,
                         0x2599, 0x259A, 0x259B, 0x259C, 0x259D, 0x259E, 0x259F, 0x2588)))
    print()
    print("  2. quadrants alone — the safe fallback renderer, 2x2 per cell:")
    print("     " + row((0x2596, 0x2597, 0x2598, 0x259D, 0x2580, 0x2584, 0x258C, 0x2590)))
    print()

    print("  3. the octant block, U+1CD00..U+1CDE5 — what the Fine modes draw.")
    print("     Say which ROWS are broken; a font can ship part of this block.")
    for i in range(0, 230, 16):
        end = min(i + 16, 230)
        print(f"     {OCTANT_BASE + i:05X}  " + row(range(OCTANT_BASE + i, OCTANT_BASE + end)))
    print()

    print("  4. outside the octant block — spektr never draws these; they only")
    print("     say how complete the font is:")
    print("     " + row((0x1CEA8, 0x1CEAB, 0x1CEA3, 0x1CEA0, 0x1FBE6, 0x1FBE7, 0x1FB82, 0x1FB85)))
    print()
    print("  Row 1 broken -> nothing here will work; the font is very old.")
    print("  Rows 1-2 fine, row 3 broken or patchy -> run spektr --cells quadrant.")
    print("     The Fine and Ultra modes then draw with row 2's characters: 2x2")
    print("     subcells instead of 2x4, still twice what the plain modes get,")
    print("     and nothing outside Block Elements. The setting is saved.")
    print(f"  ({len(OCTANT_LUT)} patterns total, 230 in the block plus block elements)")
    print()


def _plugins_cli(argv: list[str]) -> int:
    from . import plugins as P

    cmd = argv[0] if argv else "list"
    arg = argv[1] if len(argv) > 1 else None
    folder = P.plugins_dir()

    if cmd == "path":
        print(folder)
        return 0

    if cmd == "list":
        found = P.load_all()
        if not found:
            print(f"no plugins in {folder}")
            print("drop a .py file there — see docs/plugins.md")
            return 0
        width = max(len(p.name) for p in found)
        for p in found:
            modes = ", ".join(p.modes) if p.modes else "—"
            print(f"  {p.name:<{width}}  {p.status:<9}  {modes}")
            if p.error:
                print(f"  {'':<{width}}  {p.error.splitlines()[-1]}")
        return 0

    if cmd == "doctor":
        found = P.load_all()
        if not found:
            print(f"no plugins in {folder}")
            return 0
        for p in found:
            print(f"\n{p.name}  [{p.status}]")
            print(f"  path    {p.path}")
            print(f"  sha256  {p.digest[:16]}…  ({p.lines} lines)")
            if not p.trusted:
                print("  not approved — run: spektr plugins trust " + p.name)
            if p.modes:
                print(f"  modes   {', '.join(p.modes)}")
            if p.error:
                print("  error:")
                for line in p.error.splitlines():
                    print(f"    {line}")
        return 0

    if cmd in ("trust", "untrust", "remove"):
        if not arg:
            print(f"usage: spektr plugins {cmd} <name>")
            return 2
        if cmd == "trust":
            p = next((x for x in P.discover() if x.name == arg), None)
            if p is None:
                print(f"no plugin named {arg!r} in {folder}")
                return 1
            print(f"\n  plugin  {p.name}")
            print(f"  source  {p.path}")
            print(f"  sha256  {p.digest}")
            print(f"  size    {p.lines} lines")
            print(_TRUST_WARNING)
            if "--yes" not in argv:
                try:
                    reply = input("  Trust this plugin? [y/N] ").strip().lower()
                except (EOFError, KeyboardInterrupt):
                    reply = ""
                if reply not in ("y", "yes"):
                    print("  not trusted")
                    return 1
            ok, msg = P.trust(arg)
        else:
            ok, msg = (P.untrust if cmd == "untrust" else P.remove)(arg)
        print(f"  {msg}" if ok else msg)
        return 0 if ok else 1

    print(f"unknown plugin command: {cmd}")
    print(_USAGE.split("plugin commands:")[1])
    return 2


def _arg(argv, flag, cast=str):
    if flag not in argv:
        return None
    try:
        return cast(argv[argv.index(flag) + 1])
    except (IndexError, ValueError):
        print(f"{flag} needs a value")
        raise SystemExit(2)


def _startup_check(settings, argv) -> list[str]:
    """Run the quick doctor checks; stop on anything that breaks the picture."""
    if not settings.startup_check or "--no-check" in argv:
        return []
    from . import doctor

    try:
        found = doctor.problems(doctor.collect(audio=False))
    except Exception:  # noqa: BLE001
        return []
    bad = [c for c in found if c.status == doctor.BAD]
    if bad and sys.stdin.isatty():
        print(doctor.startup_text(bad))
        try:
            input("\nPress Enter to start anyway, or Ctrl+C to quit. ")
        except (KeyboardInterrupt, EOFError):
            raise SystemExit(1) from None
    return [f"{c.name}: {c.advice}" for c in found if c.status == doctor.WARN]


def main() -> None:
    argv = sys.argv[1:]

    if "--reset-terminal" in argv:
        # A terminal left in app modes (spektr killed, or crashed natively): give it back.
        from . import termguard

        raise SystemExit(termguard.reset_now())
    if "--glow-watch" in argv:
        # Not for people: the process spektr starts to take its glow out when it ends (glow.py).
        from pathlib import Path

        from . import glow

        i = argv.index("--glow-watch")
        try:
            pid = int(argv[i + 1])
        except (IndexError, ValueError):
            raise SystemExit(2) from None
        folder = Path(argv[i + 2]) if len(argv) > i + 2 else None
        raise SystemExit(glow.watch(pid, folder))
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass

    if argv and argv[0] == "plugins":
        raise SystemExit(_plugins_cli(argv[1:]))
    _check(argv)

    if "-h" in argv or "--help" in argv:
        print(_USAGE)
        return
    if "--version" in argv:
        print(f"spektr {__version__}")
        return
    if "--glow-off" in argv:
        from . import glow

        print(glow.cleanup() or "spektr had not turned the glow on; nothing to take out.")
        return
    if "--glow" in argv:
        _glow()
        return
    if "--crash-report" in argv:
        from . import crash

        raise SystemExit(crash.show_latest())
    if "--list-modes" in argv and "--check-modes" not in argv:
        _list_modes(argv)
        return

    from .capture import install_shutdown_filter

    install_shutdown_filter()
    from . import crash

    crash.install()

    if "--doctor" in argv:
        from .doctor import run

        run(save="--save" in argv)
        return

    if "--diagnose" in argv:
        from .capture import diagnose

        print(diagnose())
        return
    if "--monitor" in argv:
        from .capture import monitor

        monitor()
        return
    if "--devices" in argv:
        from .capture import describe_devices

        print(describe_devices())
        return

    from . import modes as mode_registry

    _load_plugins(argv)

    if "--check-modes" in argv:
        mode_registry.load_all()
        broken = [m.name for m in mode_registry.MODES if m.fn is None]
        if broken:
            print(f"modes that failed to load: {broken}", file=sys.stderr)
            raise SystemExit(1)
        from .platform.nowplaying import load_reader

        try:
            load_reader()
        except Exception as exc:
            print(f"this system's own file failed to load: {exc}", file=sys.stderr)
            raise SystemExit(1) from None
        print(f"{len(mode_registry.MODES)} modes loaded")
        return

    if "--glyph-test" in argv:
        _glyph_test()
        return
    if "--list-themes" in argv:
        from .palette import AUTO, all_themes

        print(f"  {AUTO:<18} follow the terminal theme")
        for name, th in all_themes().items():
            print(f"  {name:<18} {th.low} → {th.high}")
        return

    if "--list-fonts" in argv:
        _list_fonts()
        return

    settings = config.load()
    mode = _arg(argv, "--mode")
    if mode:
        settings.mode = _mode_named(mode, mode_registry)
    theme = _arg(argv, "--theme")
    if theme:
        settings.theme = _theme_named(theme)
    cells = _choice(argv, "--cells", ("octant", "quadrant"))
    if cells:
        settings.cells = cells
    background = _choice(argv, "--background", ("theme", "terminal"))
    if background:
        settings.transparent_background = background == "terminal"
    for flag, name, choices in (
        ("--motion", "motion", config.MOTION_CHOICES),
        ("--react", "react", config.REACT_CHOICES),
        ("--pixels", "pixels", config.PIXELS_CHOICES),
        ("--morph", "morph", config.MORPH_CHOICES),
        ("--eco", "eco", config.ECO_CHOICES),
    ):
        value = _choice(argv, flag, choices)
        if value:
            setattr(settings, name, value)
    shuffle = _choice(argv, "--shuffle", (*config.SHUFFLE_SCOPES, "off"))
    if shuffle:
        settings.shuffle = shuffle != "off"
        if shuffle != "off":
            settings.shuffle_scope = shuffle
    bands = _arg(argv, "--bands")
    if bands is not None:
        if not bands.isdigit() or not (int(bands) == 0 or 8 <= int(bands) <= 64):
            _fail(f"--bands takes 8 to 64, or 0 to fit the terminal, not {bands!r}")
        settings.bands = int(bands)
    from .render import set_cell_mode

    set_cell_mode(settings.cells)
    fps_raw = _arg(argv, "--fps")
    if fps_raw is not None:
        if fps_raw.strip().lower() in ("unlimited", "max"):
            settings.fps = config.FPS_UNLIMITED
        else:
            try:
                settings.fps = int(fps_raw)
            except ValueError:
                _fail(f"--fps takes a number from 15 to 240, or unlimited, not {fps_raw!r}")
    settings.clamp()

    # No console to draw in or read keys from (mintty without winpty, output piped): say so and
    # stop, instead of an app nobody can see or quit (termenv.py).
    from . import termenv

    why = termenv.no_console_reason()
    if why:
        _fail(why)
    notes = _startup_check(settings, argv)

    from .ui.app import Spektr

    last = crash.unseen()
    app = Spektr(
        device=_arg(argv, "--device", int),
        settings=settings,
        allow_mic="--mic" in argv,
        startup_notes=notes,
        last_crash=last[-1] if last else None,
    )
    # Cell size and sixel, asked before Textual reads the keyboard (termcaps.py says why).
    from . import termcaps

    app.termcaps = termcaps.probe()
    atexit.register(config.save, app.settings, app._config_dir)
    # The terminal as it was, so a hard death can be undone by the watcher (termguard.py).
    from . import glow, termguard

    if termguard.save(app._config_dir):
        glow.start_watcher(app._config_dir)
    try:
        app.run()
    finally:
        termguard.done(app._config_dir)
    if crash.written():
        print(crash.told(crash.written()[-1]), file=sys.stderr)


if __name__ == "__main__":
    main()
