"""Give the terminal back after spektr dies hard.

Textual turns the terminal into an app: the other screen (``?1049h``), mouse reports, the cursor
hidden, focus reports, bracketed paste, kitty keys; on Windows it also changes the console's input
mode, and spektr itself holds frames with ``?2026h``. A clean exit undoes all of it. A native crash,
or spektr killed, undoes nothing: the shell comes back blind, mouse moves type garbage, no echo.

So before Textual starts, ``save`` writes what the terminal was (``term.json`` in the config
folder): the console modes and the processes on the console (Windows), or the tty and its termios
(POSIX). ``done`` deletes it on a clean exit. The watcher (glow.py ``watch``, started every run)
calls ``after`` once spektr's process is gone: if the file is still there and names that spektr,
the exit was not clean, and it attaches to the console (or opens the tty), puts the modes back and
writes ``RESET``. ``spektr --reset-terminal`` writes the same by hand.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

# Every mode Textual or spektr turns on, turned off; sync first so the rest is seen at once, the
# main screen last, then the cursor.
RESET = ("\x1b[?2026l"           # frames held (spektr)
         "\x1b[<u"                # kitty keyboard, popped
         "\x1b[?1004l"            # focus reports
         "\x1b[?2004l"            # bracketed paste
         "\x1b[?1000l\x1b[?1002l\x1b[?1003l\x1b[?1006l\x1b[?1015l"   # mouse
         "\x1b[0m"                # colours
         "\x1b[?1049l"            # back to the main screen
         "\x1b[?25h")             # cursor shown

# Windows console modes a fresh cmd window has: input processed, line, echo, insert, quick edit,
# extended flags, auto position; output processed, wrap, VT.
WIN_IN_DEFAULT = 0x1E7
WIN_OUT_DEFAULT = 0x0007
_VT = 0x0004                     # ENABLE_VIRTUAL_TERMINAL_PROCESSING

NAME = "term.json"


def _path(config_dir: Path | None) -> Path:
    from . import config

    return Path(config_dir or config.config_dir()) / NAME


def snapshot() -> dict | None:
    """What the terminal is now, or None when spektr is not on one."""
    try:
        if not (sys.stdin.isatty() and sys.stdout.isatty()):
            return None
    except (AttributeError, ValueError):
        return None
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        k = _kernel32()
        modes = []
        for std in (-10, -11):                                   # STD_INPUT, STD_OUTPUT
            mode = wintypes.DWORD()
            if not k.GetConsoleMode(k.GetStdHandle(std), ctypes.byref(mode)):
                return None
            modes.append(mode.value)
        pids = (wintypes.DWORD * 64)()
        n = k.GetConsoleProcessList(pids, 64)
        mine = os.getpid()
        return {"in": modes[0], "out": modes[1],
                "console": [p for p in pids[:min(n, 64)] if p and p != mine]}
    import termios

    try:
        attrs = termios.tcgetattr(sys.stdin.fileno())
        tty = os.ttyname(sys.stdin.fileno())
    except (termios.error, OSError):
        return None
    attrs[6] = [c[0] if isinstance(c, bytes) else int(c) for c in attrs[6]]
    return {"tty": tty, "termios": attrs}


def save(config_dir: Path | None = None) -> bool:
    """Note the terminal as it is, before Textual changes it. False when there is none."""
    held = snapshot()
    if held is None:
        return False
    held["pid"] = os.getpid()
    try:
        path = _path(config_dir)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(held), encoding="utf-8")
    except OSError:
        return False
    return True


def done(config_dir: Path | None = None) -> None:
    """A clean exit: Textual gave the terminal back itself."""
    try:
        path = _path(config_dir)
        held = json.loads(path.read_text(encoding="utf-8"))
        if held.get("pid") == os.getpid():
            path.unlink()
    except (OSError, ValueError):
        pass


def after(pid: int, config_dir: Path | None = None) -> bool:
    """The watcher, spektr ``pid`` gone: put the terminal back if it did not exit cleanly."""
    path = _path(config_dir)
    try:
        held = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if held.get("pid") != int(pid):
        return False                       # a newer spektr's, or nothing of ours
    try:
        path.unlink()
    except OSError:
        pass
    try:
        return _restore_windows(held) if "console" in held else _restore_posix(held)
    except Exception:  # noqa: BLE001 - best effort, the watcher must never fail loudly
        return False


def _kernel32():
    """kernel32 with handle-returning calls typed, so a 64-bit handle is not cut to 32 bits."""
    import ctypes
    from ctypes import wintypes

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.restype = wintypes.HANDLE
    k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                              wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    k.GetStdHandle.restype = wintypes.HANDLE
    k.SetConsoleMode.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k.GetConsoleMode.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    k.WriteConsoleW.argtypes = [wintypes.HANDLE, wintypes.LPCWSTR, wintypes.DWORD,
                                ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
    return k


def _restore_windows(held: dict) -> bool:
    k = _kernel32()
    k.FreeConsole()                        # the watcher's own hidden console
    for pid in held.get("console", []):
        if k.AttachConsole(int(pid)):
            break
    else:
        return False                       # the window was closed: nothing to fix
    try:
        gen, share, existing = 0xC0000000, 0x3, 3
        conin = k.CreateFileW("CONIN$", gen, share, None, existing, 0, None)
        conout = k.CreateFileW("CONOUT$", gen, share, None, existing, 0, None)
        if {conin, conout} & {None, 0, -1, 2 ** 64 - 1}:          # INVALID_HANDLE_VALUE
            return False
        k.SetConsoleMode(conin, int(held.get("in", WIN_IN_DEFAULT)))
        out = int(held.get("out", WIN_OUT_DEFAULT))
        k.SetConsoleMode(conout, out | _VT)
        _write_console(k, conout, RESET)
        k.SetConsoleMode(conout, out)
        k.CloseHandle(conin)
        k.CloseHandle(conout)
        return True
    finally:
        k.FreeConsole()


def _write_console(k, handle, text: str) -> None:
    import ctypes
    from ctypes import wintypes

    written = wintypes.DWORD()
    k.WriteConsoleW(handle, text, len(text), ctypes.byref(written), None)


def _restore_posix(held: dict) -> bool:
    import termios

    fd = os.open(held["tty"], os.O_RDWR | os.O_NOCTTY)
    try:
        termios.tcsetattr(fd, termios.TCSANOW, held["termios"])
        os.write(fd, RESET.encode("ascii"))
        return True
    finally:
        os.close(fd)


def reset_now() -> int:
    """``spektr --reset-terminal``: give this terminal back sane modes, by hand."""
    sys.stdout.write(RESET)
    sys.stdout.flush()
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        k = _kernel32()
        k.SetConsoleMode(k.GetStdHandle(-10), WIN_IN_DEFAULT)
        mode = wintypes.DWORD()
        out = k.GetStdHandle(-11)
        if k.GetConsoleMode(out, ctypes.byref(mode)):
            k.SetConsoleMode(out, mode.value | WIN_OUT_DEFAULT)
    else:
        try:
            import termios

            fd = sys.stdin.fileno()
            attrs = termios.tcgetattr(fd)
            attrs[0] |= termios.ICRNL | termios.BRKINT
            attrs[1] |= termios.OPOST
            attrs[3] |= termios.ICANON | termios.ECHO | termios.ISIG | termios.IEXTEN
            termios.tcsetattr(fd, termios.TCSANOW, attrs)
        except Exception:  # noqa: BLE001
            pass
    print("terminal reset")
    return 0
