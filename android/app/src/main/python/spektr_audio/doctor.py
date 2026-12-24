"""spektr --doctor: what this system is, what works on it, and what to do about what does not."""
from __future__ import annotations

import locale
import os
import platform
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

from . import __version__, termcaps

OK, WARN, BAD, INFO = "ok", "warn", "bad", "info"
MARK = {OK: "[ok]", WARN: "[!!]", BAD: "[xx]", INFO: "[--]"}
CODEPAGES = {437: " (US, DOS)", 850: " (Western Europe, DOS)", 1252: " (Windows Western)"}
GUIDE = "https://github.com/MrEmoji27/spektr/blob/main/docs/debugging.md"
SECTION = {"terminal": "terminal", "output encoding": "output-encoding",
           "code page": "code-page", "escape codes": "escape-codes", "font": "font",
           "colour": "colour", "locale": "locale", "size": "size",
           "output is a terminal": "output-is-a-terminal", "listens to": "listens-to",
           "now playing": "now-playing", "multiplexer": "multiplexer",
           "lyric faces": "lyrics", "letter fonts": "lyrics", "real text": "lyrics",
           "lyrics lookup": "lyrics"}
PSEUDO_HOST = "PseudoConsoleWindow"
GOOD_FONTS =("cascadia", "jetbrains", "fira", "hack", "iosevka", "dejavu", "noto", "nerd")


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
    out = {"codepage": k32.GetConsoleOutputCP(), "vt": None, "font": None, "host": None}
    hwnd = k32.GetConsoleWindow()
    if hwnd:
        name = ctypes.create_unicode_buffer(64)
        if ctypes.windll.user32.GetClassNameW(hwnd, name, 64):
            out["host"] = name.value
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


def terminal_name(env: dict, system: str, host: str | None = None, parents=()) -> str:
    """The terminal's name as people know it (termenv.py works it out)."""
    from . import termenv

    return termenv.detect(env, system, host, parents).terminal_name


def shell_name(env: dict, system: str, parents=()) -> str:
    from . import termenv

    return termenv.detect(env, system, None, parents).shell_name


def colour_support(env: dict, term: str, where=None) -> tuple[str, str, str]:
    if env.get("COLORTERM", "").lower() in ("truecolor", "24bit") or term.startswith(
            "Windows Terminal") or term in (
            "VS Code", "iTerm2", "kitty", "WezTerm", "Alacritty", "Ghostty"):
        return "24-bit", OK, ""
    if term == "Apple Terminal":
        return "256 colours", WARN, ("Apple Terminal has no 24-bit colour, so themes look off. Fix: use "
                                     "iTerm2, WezTerm, Ghostty or kitty.")
    if term.startswith("classic console"):
        return "24-bit if escape codes are on", INFO, ""
    if where is not None and where.truecolor:
        return "24-bit", OK, ""
    fix = where.set_var("COLORTERM", "truecolor") if where is not None else "set COLORTERM=truecolor"
    return "unknown", INFO, ("If colours look banded or wrong, the terminal lacks 24-bit colour. "
                             f"Fix: {fix} if it has it, or use a newer terminal.")


def collect(env: dict | None = None, system: str | None = None, console: dict | None = None,
            audio: bool = True, deep: bool = False) -> list[Check]:
    """Every check. ``deep`` adds the measured ones (checkup.py): speed, a second of listening,
    the files. They take about two seconds, so the start-up check leaves them out."""
    injected = env is not None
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
    if deep:
        from . import checkup
        add(checkup.packages())

    add(Check("system", "os", f"{platform.system()} {platform.release()} ({platform.version()})"))
    add(Check("system", "machine", platform.machine()))

    console_note = None
    if system == "Windows" and console is None:
        try:
            console = _windows_console()
        except Exception as exc:  # noqa: BLE001
            console = {}
            console_note = Check("console", "console api", f"unavailable: {exc}", INFO)
    host = (console or {}).get("host")

    from . import termenv
    # The parent processes only for this process: a test's made-up env has none.
    parents = () if injected else termenv.parent_names()
    where = termenv.detect(env, system, host, parents)
    term = where.terminal_name
    status, advice = OK, ""
    if term.startswith("classic console"):
        status = WARN
        advice = ("This is the old Windows console window. It draws spektr slowly, with "
                  "fewer characters, and colours can come out wrong. Fix: install Windows "
                  "Terminal (free, Microsoft Store) and run spektr there.")
    add(Check("terminal", "terminal", term, status, advice))
    add(Check("terminal", "shell", where.shell_name))
    add(_multiplexer(env))
    if where.ssh:
        add(Check("terminal", "remote", "over ssh", INFO,
                  "spektr hears this machine's audio, not the one you sit at, and the glow "
                  "switch is off (its settings file is on your machine). Fix: run spektr on "
                  "the machine that plays the music."))
    size = shutil.get_terminal_size((0, 0))
    small = size.columns and (size.columns < 60 or size.lines < 16)
    add(Check("terminal", "size", f"{size.columns} x {size.lines}" if size.columns else "unknown",
              WARN if small else (OK if size.columns else INFO),
              "Most modes need at least 60 x 16. Fix: make the window bigger or the font smaller." if small else ""))
    tty = termenv._is_terminal(sys.stdout)
    add(Check("terminal", "output is a terminal", "yes" if tty else "no", OK if tty else WARN,
              "" if tty else "Output is piped or redirected, and spektr needs a real terminal. Fix: run it directly."))
    enc = (getattr(sys.stdout, "encoding", None) or "unknown").lower()
    utf8 = enc.replace("-", "") in ("utf8", "utf8sig")
    add(Check("terminal", "output encoding", enc, OK if utf8 else BAD,
              "" if utf8 else (f"Python writes to this terminal as {enc}, not UTF-8, so "
                               "every mode prints ? or junk where its blocks should be. "
                               f"Fix: {where.set_var('PYTHONIOENCODING', 'utf-8')}, or use Windows "
                               "Terminal.")))
    if system != "Windows":
        loc = locale.getpreferredencoding(False)
        add(Check("terminal", "locale", f"{env.get('LANG', '-')} ({loc})",
                  OK if "utf" in loc.lower() else WARN,
                  "" if "utf" in loc.lower() else "The locale is not UTF-8, so characters print as junk. Fix: "
                  + where.set_var("LANG", "en_US.UTF-8") + "."))
    colour, status, advice = colour_support(env, term, where)
    add(Check("terminal", "colour", colour, status, advice))
    renderer = _wt_renderer(env, system, term)
    if renderer is not None:
        add(renderer)
    if deep:
        glow = _glow(env, system, term)
        if glow is not None:
            add(glow)

    if system == "Windows":
        console = console or {}
        if console_note:
            add(console_note)
        if host:
            add(Check("console", "console host", host))
        cp = console.get("codepage")
        if cp is not None:
            legacy = bool(env.get("PYTHONLEGACYWINDOWSSTDIO"))
            bad = cp != 65001 and legacy
            add(Check("console", "code page", str(cp), WARN if bad else (OK if cp == 65001 else INFO),
                      f"Code page {cp}{CODEPAGES.get(cp, '')} is not UTF-8, and "
                      "PYTHONLEGACYWINDOWSSTDIO makes Python write through it, so the block and "
                      "braille characters the modes draw show as ? or random letters. Fix: "
                      "remove that variable, or run chcp 65001 in this window before spektr."
                      if bad else ""))
        vt = console.get("vt")
        if vt is not None:
            add(Check("console", "escape codes", "on" if vt else "off", OK if vt else BAD,
                      "" if vt else ("This console ignores colour escape codes, so the picture "
                                     "shows as raw text like [38;2;... Fix: in the window's "
                                     "Properties untick 'Use legacy console', or use Windows "
                                     "Terminal.")))
        font = console.get("font")
        if font and term.startswith("classic console"):
            good = any(f in font.lower() for f in GOOD_FONTS)
            add(Check("console", "font", font, OK if good else WARN,
                      "" if good else (f"The console font {font} most likely has no braille or "
                                       "octant characters, so most modes show boxes or ?. Fix: "
                                       "right-click the title bar, Properties, Font, and pick "
                                       "Cascadia Mono.")))

    if audio:
        from .audio import capture
        notes: list[str] = []
        src = capture.default_tap(notes)
        if src is not None:
            add(Check("audio", "listens to", src.label, OK))
        else:
            add(Check("audio", "listens to", "nothing found", BAD,
                      (notes[0] + ". " if notes else "") + "Fix: run spektr --diagnose to see which source carries sound."))
        if deep and src is not None:
            from . import checkup
            add(checkup.listen())
        add(_now_playing())
    if deep:
        from . import checkup
        settings = None
        try:
            from . import config
            settings = config.load()
        except Exception:  # noqa: BLE001
            pass
        cols, rows = size.columns or 120, size.lines or 30
        checks.extend(checkup.speed(cols, rows, getattr(settings, "mode", "Bars"),
                                    int(getattr(settings, "fps", 60) or 60)))
        add(checkup.analyser())
        add(checkup.settings_file())
        add(checkup.fonts())
        add(checkup.lyric_faces())
        add(checkup.letter_fonts())
        add(checkup.real_text())
        add(checkup.lyrics_lookup(settings))
        add(checkup.plugins())
        add(checkup.crashes())
    return checks


#: Windows Terminal settings that slow spektr down, and what each one costs. Global since 1.19;
#: older builds kept them under "experimental." and some put them in profiles.defaults.
_WT_SLOW = (
    (("rendering.graphicsAPI",), lambda v: str(v).lower() == "warp",
     "draws on the processor (WARP), not the graphics chip"),
    (("rendering.software", "experimental.rendering.software"), lambda v: v is True,
     "draws on the processor, not the graphics chip"),
    (("rendering.forceFullRepaint", "experimental.rendering.forceFullRepaint",
      "rendering.disablePartialInvalidation"), lambda v: v is True,
     "repaints the whole window every frame, so spektr's changed-cells-only writing saves nothing"),
    (("experimental.useAtlasEngine",), lambda v: v is False,
     "uses the old text renderer"),
)


def _multiplexer(env: dict) -> Check:
    """The terminal multiplexer spektr is running inside, and what it means for pixels.

    Inside GNU screen and zellij, sixel does not reach the real terminal, even
    when DA1 still says sixel, so pixels are off there. tmux answers DA1 for
    itself, so its answer is trusted: pixels are on in tmux only if tmux says
    so, and only in a tmux built with sixel (3.4+).
    """
    mux = termcaps.multiplexer(env)
    if mux is None:
        return Check("terminal", "multiplexer", "none", INFO)
    if mux == "tmux":
        return Check("terminal", "multiplexer", "tmux", INFO,
                     "Pixels (sixel) need tmux built with sixel (3.4+), and are on only "
                     "if tmux says so in its DA1 answer. If pixels look wrong, check "
                     "that tmux is 3.4 or newer.")
    return Check("terminal", "multiplexer", mux, WARN,
                 f"Pixels are off inside {mux}: sixel does not reach the real terminal "
                 f"through {mux}, even when DA1 still says sixel, so the dot modes stay "
                 f"text. Fix: run spektr directly in your terminal, not inside {mux}.")


def _wt_renderer(env: dict, system: str, term: str) -> Check | None:
    """Windows Terminal renderer settings that cost spektr frames. Only asked of Windows Terminal."""
    if system != "Windows" or not term.startswith("Windows Terminal"):
        return None
    from . import glow
    try:
        path = glow.wt_settings(env)
        data = glow._read_wt(path) if path is not None else None
    except Exception:  # noqa: BLE001 — unreadable settings are not spektr's problem to report
        return None
    if not isinstance(data, dict):
        return None
    profiles = data.get("profiles")
    defaults = profiles.get("defaults", {}) if isinstance(profiles, dict) else {}
    found = []
    for keys, slow, why in _WT_SLOW:
        for key in keys:
            for where in (data, defaults if isinstance(defaults, dict) else {}):
                if key in where and slow(where[key]):
                    found.append(f'"{key}": {str(where[key]).lower()} ({why})')
    if not found:
        return Check("terminal", "renderer", "graphics chip, partial repaints", OK)
    return Check("terminal", "renderer", "slow settings", WARN,
                 "Windows Terminal " + "; ".join(found) + ". Fix: remove "
                 + ("that line" if len(found) == 1 else "those lines")
                 + " from its settings.json (Settings, Open JSON file), or set Rendering back to "
                 "the defaults in Settings, Rendering.")


def _glow(env: dict, system: str, term: str) -> Check | None:
    """Whether Windows Terminal loads spektr's glow shader. Only asked of Windows Terminal."""
    if system != "Windows" or not term.startswith("Windows Terminal"):
        return None
    local = env.get("LOCALAPPDATA")
    if not local:
        return None
    root = Path(local) / "Packages"
    files = sorted(root.glob("Microsoft.WindowsTerminal*/LocalState/settings.json")) if root.is_dir() else []
    if not files:
        return None
    try:
        text = files[0].read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    on = "glow.hlsl" in text and "pixelShaderPath" in text
    return Check("terminal", "glow shader", "on" if on else "off", OK if on else INFO,
                 "" if on else "Optional: the Android app's glow, drawn by Windows Terminal. spektr --glow shows the line to add.")


def _now_playing() -> Check:
    """Ask the system what is playing, for real: being installed is not being answered."""
    from .platform import nowplaying

    got = nowplaying.probe()
    if got.state == "ok":
        return Check("audio", "now playing", f"answers: {got.track}", OK)
    if got.state == "idle":
        return Check("audio", "now playing", "answers, nothing is playing right now", OK)
    if got.state == "hung":
        windows = platform.system() == "Windows"
        secs = f"{nowplaying.POLL_TIMEOUT_S:.0f}"
        return Check("audio", "now playing", f"installed, but {'Windows' if windows else 'the system'} does not answer", WARN,
                     f"The {'Windows' if windows else 'system'} media service did not reply in {secs} seconds, so spektr "
                     "cannot see song titles: no title at the top, no Lyrics, no shuffle by song. Everything else "
                     "works. Fix: restart the PC, or sign out and back in; the media service can get stuck. "
                     "Windows Update has fixed it for some people.")
    if got.state == "error":
        return Check("audio", "now playing", "failed", INFO,
                     f"The system answered with an error ({got.detail}). Song titles are off; everything else works.")
    return Check("audio", "now playing", "not available", INFO,
                 "Song titles and shuffle by song need it; everything else works. Nothing to fix.")


def link(c: Check) -> str:
    return f"{GUIDE}#{SECTION[c.name]}" if c.name in SECTION else GUIDE


def problems(checks: list[Check]) -> list[Check]:
    return [c for c in checks if c.status in (WARN, BAD)]


def startup_text(bad: list[Check]) -> str:
    lines = ["spektr checked this terminal before starting and found a problem that will",
             "break the picture:", ""]
    for c in bad:
        lines += [f"  {MARK[c.status]} {c.name}: {c.value}", f"       {c.advice}",
                  f"       more: {link(c)}", ""]
    lines += ["spektr --doctor shows everything it checked, and the guide explains each",
              f"problem: {GUIDE}",
              "This check can be turned off in settings (check on start) or skipped once",
              "with --no-check."]
    return "\n".join(_redact(line) for line in lines)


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
        if c.status in (WARN, BAD) and c.name in SECTION:
            lines.append(f"       more: {link(c)}")
    lines += ["", f"The guide to every check: {GUIDE}",
              "Share this with whoever is helping you: spektr --doctor --save"]
    return "\n".join(_redact(line) for line in lines)


def colour_bar(width: int = 48) -> str:
    cells = []
    for i in range(width):
        r = int(255 * i / (width - 1))
        cells.append(f"\x1b[48;2;{r};{64};{255 - r}m ")
    return "".join(cells) + "\x1b[0m"


def run(save: bool = False) -> None:
    from .cli import _glyph_test

    text = report(collect(deep=True))
    print(text)
    print()
    print("colour test: one smooth band from blue to red, no stripes or grey")
    print("  " + colour_bar())
    _glyph_test()
    if save:
        print(save_report(text))


def save_report(text: str) -> str:
    """Write the report where it can be written and say where. Never raises.

    An administrator's prompt starts in ``C:\\Windows\\System32``, and a lab PC may allow
    writing almost nowhere, so this tries the current folder, then the home folder, and if
    both refuse it says so: the report was already printed, so nothing is lost.
    """
    name = "spektr-doctor.txt"
    try:
        here = Path.cwd()
    except OSError:                                    # the folder it was run in is gone
        here = None
    refused = ""
    for folder in (here, Path.home()):
        if folder is None:
            continue
        path = folder / name
        try:
            path.write_text(text + "\n", encoding="utf-8")
        except OSError as exc:
            refused = refused or (exc.strerror or type(exc).__name__)
            continue
        if folder == here:
            return f"saved {name} in this folder"
        return f"could not save it in this folder ({refused}); saved {path} instead"
    return f"could not save {name} ({refused or 'no writable folder'}). Copy the report above instead."
