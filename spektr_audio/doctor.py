"""spektr --doctor: what this system is, what works on it, and what to do about what does not."""
from __future__ import annotations

import locale
import os
import platform
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

from . import __version__

OK, WARN, BAD, INFO = "ok", "warn", "bad", "info"
MARK = {OK: "[ok]", WARN: "[!!]", BAD: "[xx]", INFO: "[--]"}
GOOD_FONTS = ("cascadia", "jetbrains", "fira", "hack", "iosevka", "dejavu", "noto", "nerd")


@dataclass
class Check:
    area: str
    name: str
    value: str
    status: str = INFO
    advice: str = ""


def _redact(text: str) -> str:
    home = str(Path.home())
    return text.replace(home, "~") if home else text


def _windows_console() -> dict:
    """Code page, VT processing and console font, straight from the Windows console API."""
    import ctypes
    from ctypes import wintypes

    k32 = ctypes.windll.kernel32
    out = {"codepage": k32.GetConsoleOutputCP(), "vt": None, "font": None}
    handle = k32.GetStdHandle(-11)
    mode = wintypes.DWORD()
    if k32.GetConsoleMode(handle, ctypes.byref(mode)):
        out["vt"] = bool(mode.value & 0x0004)

    class _Coord(ctypes.Structure):
        _fields_ = [("X", wintypes.SHORT), ("Y", wintypes.SHORT)]

    class _FontInfo(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.ULONG), ("nFont", wintypes.DWORD),
                    ("dwFontSize", _Coord), ("FontFamily", wintypes.UINT),
                    ("FontWeight", wintypes.UINT), ("FaceName", wintypes.WCHAR * 32)]

    info = _FontInfo()
    info.cbSize = ctypes.sizeof(_FontInfo)
    if k32.GetCurrentConsoleFontEx(handle, False, ctypes.byref(info)) and info.FaceName:
        out["font"] = info.FaceName
    return out


def terminal_name(env: dict, system: str) -> str:
    if env.get("WT_SESSION"):
        return "Windows Terminal"
    program = env.get("TERM_PROGRAM", "")
    if program:
        return {"vscode": "VS Code", "Apple_Terminal": "Apple Terminal",
                "iTerm.app": "iTerm2"}.get(program, program)
    for var, name in (("KITTY_WINDOW_ID", "kitty"), ("ALACRITTY_WINDOW_ID", "Alacritty"),
                      ("WEZTERM_PANE", "WezTerm"), ("ConEmuANSI", "ConEmu"),
                      ("GHOSTTY_RESOURCES_DIR", "Ghostty")):
        if env.get(var):
            return name
    if system == "Windows":
        return "classic console window (conhost)"
    return env.get("TERM", "unknown")


def shell_name(env: dict, system: str) -> str:
    if system == "Windows":
        paths = env.get("PSModulePath", "")
        if env.get("POWERSHELL_DISTRIBUTION_CHANNEL") or "PowerShell\\7" in paths:
            return "PowerShell 7"
        if paths and "Documents\\WindowsPowerShell" in paths:
            return "Windows PowerShell 5.1 (or cmd started from it)"
        return "cmd or another shell"
    return Path(env.get("SHELL", "unknown")).name


def colour_support(env: dict, term: str) -> tuple[str, str, str]:
    if env.get("COLORTERM", "").lower() in ("truecolor", "24bit") or term in (
            "Windows Terminal", "VS Code", "iTerm2", "kitty", "WezTerm", "Alacritty", "Ghostty"):
        return "24-bit", OK, ""
    if term == "Apple Terminal":
        return "256 colours", WARN, ("Apple Terminal has no 24-bit colour, so themes look off. "
                                     "iTerm2, WezTerm, Ghostty or kitty draw spektr properly.")
    if term.startswith("classic console"):
        return "24-bit if escape codes are on", INFO, ""
    return "unknown", INFO, "If colours look banded or wrong, try a terminal with 24-bit colour."


def collect(env: dict | None = None, system: str | None = None, console: dict | None = None,
            audio: bool = True) -> list[Check]:
    env = dict(os.environ) if env is None else env
    system = system or platform.system()
    checks: list[Check] = []
    add = checks.append

    frozen = getattr(sys, "frozen", False)
    add(Check("spektr", "version", __version__))
    add(Check("spektr", "installed as", "spektr.exe (bundled)" if frozen else
              _redact(str(Path(__file__).resolve().parent))))
    add(Check("spektr", "python", platform.python_version()))
    from .render import direct
    add(Check("spektr", "fast writer", "on (C extension)" if direct._assemble else "off (Python)",
              INFO))

    add(Check("system", "os", f"{platform.system()} {platform.release()} ({platform.version()})"))
    add(Check("system", "machine", platform.machine()))

    term = terminal_name(env, system)
    status, advice = OK, ""
    if term.startswith("classic console"):
        status = WARN
        advice = ("The old console window has limited fonts and colours; spektr's modes can "
                  "come out broken. Windows Terminal is free in the Microsoft Store.")
    add(Check("terminal", "terminal", term, status, advice))
    add(Check("terminal", "shell", shell_name(env, system)))
    size = shutil.get_terminal_size((0, 0))
    small = size.columns and (size.columns < 60 or size.lines < 16)
    add(Check("terminal", "size", f"{size.columns} x {size.lines}" if size.columns else "unknown",
              WARN if small else (OK if size.columns else INFO),
              "Most modes need at least 60 x 16; make the window bigger." if small else ""))
    tty = sys.stdout.isatty()
    add(Check("terminal", "output is a terminal", "yes" if tty else "no", OK if tty else WARN,
              "" if tty else "Output is piped or redirected; spektr needs a real terminal."))
    enc = (getattr(sys.stdout, "encoding", None) or "unknown").lower()
    utf8 = enc.replace("-", "") in ("utf8", "utf8sig")
    add(Check("terminal", "output encoding", enc, OK if utf8 else BAD,
              "" if utf8 else ("Anything past plain ASCII will print as junk. Set the "
                               "environment variable PYTHONIOENCODING=utf-8, or use "
                               "Windows Terminal.")))
    if system != "Windows":
        loc = locale.getpreferredencoding(False)
        add(Check("terminal", "locale", f"{env.get('LANG', '-')} ({loc})",
                  OK if "utf" in loc.lower() else WARN,
                  "" if "utf" in loc.lower() else "Set LANG to a UTF-8 locale, e.g. en_US.UTF-8."))
    colour, status, advice = colour_support(env, term)
    add(Check("terminal", "colour", colour, status, advice))

    if system == "Windows":
        try:
            console = _windows_console() if console is None else console
        except Exception as exc:  # noqa: BLE001
            console = {}
            add(Check("console", "console api", f"unavailable: {exc}", INFO))
        cp = console.get("codepage")
        if cp is not None:
            add(Check("console", "code page", str(cp), OK if cp == 65001 else WARN,
                      "" if cp == 65001 else (f"Code page {cp} is not UTF-8, so block and braille "
                                              "characters can turn into junk. Run chcp 65001 "
                                              "before spektr.")))
        vt = console.get("vt")
        if vt is not None:
            add(Check("console", "escape codes", "on" if vt else "off", OK if vt else BAD,
                      "" if vt else ("Colour escape codes are off in this console, so spektr "
                                     "cannot draw. Use Windows Terminal.")))
        font = console.get("font")
        if font and term.startswith("classic console"):
            good = any(f in font.lower() for f in GOOD_FONTS)
            add(Check("console", "font", font, OK if good else WARN,
                      "" if good else (f"{font} may lack the braille and block characters the "
                                       "modes draw. Pick Cascadia Mono in the window's "
                                       "properties.")))

    if audio:
        from .audio import capture
        notes: list[str] = []
        src = capture.default_tap(notes)
        if src is not None:
            add(Check("audio", "listens to", src.label, OK))
        else:
            add(Check("audio", "listens to", "nothing found", BAD,
                      (notes[0] + ". " if notes else "") + "Run spektr --diagnose for detail."))
        from .platform import nowplaying
        np_ok = nowplaying.available()
        add(Check("audio", "now playing", "available" if np_ok else "not available",
                  OK if np_ok else INFO,
                  "" if np_ok else "Song titles and shuffle by song need it; the rest works."))
    return checks


def report(checks: list[Check]) -> str:
    worst = BAD if any(c.status == BAD for c in checks) else (
        WARN if any(c.status == WARN for c in checks) else OK)
    head = {OK: "Everything spektr needs looks fine here.",
            WARN: "spektr should run, with the notes marked [!!] below.",
            BAD: "Something here will break spektr; see the items marked [xx]."}[worst]
    lines = [f"spektr doctor  ({__version__})", "", head, ""]
    area = None
    for c in checks:
        if c.area != area:
            lines += ["" if area else "", f"{c.area}"] if area else [f"{c.area}"]
            area = c.area
        lines.append(f"  {MARK[c.status]} {c.name:<22} {c.value}")
        if c.advice:
            lines.append(f"       {c.advice}")
    lines += ["", "Share this with whoever is helping you: spektr --doctor --save"]
    return "\n".join(_redact(line) for line in lines)


def colour_bar(width: int = 48) -> str:
    cells = []
    for i in range(width):
        r = int(255 * i / (width - 1))
        cells.append(f"\x1b[48;2;{r};{64};{255 - r}m ")
    return "".join(cells) + "\x1b[0m"


def run(save: bool = False) -> None:
    from .cli import _glyph_test

    text = report(collect())
    print(text)
    print()
    print("colour test: one smooth band from blue to red, no stripes or grey")
    print("  " + colour_bar())
    _glyph_test()
    if save:
        path = Path.cwd() / "spektr-doctor.txt"
        path.write_text(text + "\n", encoding="utf-8")
        print(f"saved {path.name} in this folder")
