"""Crash reports: when spektr dies, a plain text file that says why, ready to send.

``install()`` runs first thing in ``cli.main``. From then on:

- an exception that ends the app (Textual's ``_handle_exception``, wired in ``ui/app.py``), one
  that kills a background thread (capture, analysis: ``threading.excepthook``) and one outside
  both (``sys.excepthook``) each write a report;
- a hard crash in native code (numpy, the sound libraries, the C writer) is caught by
  ``faulthandler``, which writes the Python stacks of every thread to ``native.log`` beside the
  reports; the next start turns that into a report too;
- a mode that keeps failing and is switched off writes a short report, because the user sees
  only a banner and the traceback is gone with it.

A report holds: the time, spektr's version, Python, the OS, the terminal, how spektr was
started, the settings file, the mode and theme on screen, the traceback, and the last lines of
spektr's own log. The home folder is written as ``~`` (``doctor._redact``). Nothing is sent
anywhere: the user decides whether to share the file. The ten newest are kept.
"""

from __future__ import annotations

import atexit
import faulthandler
import json
import os
import platform
import sys
import threading
import time
import traceback
from collections import deque
from pathlib import Path

KEEP = 10
ISSUES = "https://github.com/MrEmoji27/spektr/issues"
#: The last lines spektr itself logged (``note``), newest last: what it was doing before.
_LOG: deque[str] = deque(maxlen=60)
#: What is on screen, set by the app as it changes.
_SCENE: dict[str, str] = {}
_written: list[Path] = []
_native = None


def folder(config_dir: Path | None = None) -> Path:
    """Where reports go: the app's own config folder when it has one (a test, a tool that starts
    the app with a folder of its own), else the user's. A script that ran the app in a temp folder
    once wrote two false reports into the user's real one."""
    from . import config

    return Path(config_dir or config.config_dir()) / "crashes"


def note(line: str) -> None:
    """One line into the log a report carries: a mode switch, a source opened, a warning."""
    _LOG.append(f"{time.strftime('%H:%M:%S')} {line}")


def scene(**what: str) -> None:
    """What is on screen now (mode, theme, size), for the report."""
    _SCENE.update({k: str(v) for k, v in what.items()})


def _settings_text() -> str:
    from . import config

    try:
        raw = json.loads(config._path().read_text(encoding="utf-8-sig"))
        return json.dumps(raw, indent=1, sort_keys=True)
    except Exception as exc:  # noqa: BLE001
        return f"(could not be read: {type(exc).__name__})"


def _terminal() -> str:
    try:
        from . import termenv

        where = termenv.detect()
        return f"{where.terminal_name}, {where.shell_name}" + (
            f", in {where.multiplexer}" if where.multiplexer else "") + (", over ssh" if where.ssh else "")
    except Exception:  # noqa: BLE001
        return "unknown"


def report_text(kind: str, detail: str) -> str:
    from . import __version__
    from .doctor import _redact

    lines = [
        f"spektr crash report ({kind})",
        "",
        f"when      {time.strftime('%Y-%m-%d %H:%M:%S')}",
        f"spektr    {__version__}{' (spektr.exe)' if getattr(sys, 'frozen', False) else ''}",
        f"python    {platform.python_version()}",
        f"system    {platform.system()} {platform.release()} ({platform.version()}), {platform.machine()}",
        f"terminal  {_terminal()}",
        f"started   spektr {' '.join(sys.argv[1:])}".rstrip(),
    ]
    lines += [f"{k:<9} {v}" for k, v in sorted(_SCENE.items())]
    lines += ["", "what went wrong", "", detail.rstrip(), "", "spektr's log, newest last", ""]
    lines += list(_LOG) or ["(empty)"]
    lines += ["", "settings", "", _settings_text(), "",
              f"Send this file to the developer: {ISSUES}", "It holds no audio, no song names unless a "
              "lyric mode was on screen, and your home folder is written as ~."]
    text = "\n".join(_redact(line) for line in lines)
    return text.encode("ascii", "replace").decode("ascii")


def write(kind: str, detail: str, config_dir: Path | None = None,
          this_run: bool = True) -> Path | None:
    """Write a report and return its path. Never raises: a crash report must not crash.

    ``this_run`` False: a report about an earlier run (made at start-up from what it left
    behind). It is not one of this run's crashes, so it is not said again on the way out: the
    app's "crashed last time" banner says it."""
    try:
        where = folder(config_dir)
        where.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        # Same second: the next counter after the highest used, padded, so names sort in the
        # order written even after the oldest have been culled.
        used = [p.name[len(f"spektr-crash-{stamp}-"):].split("-")[0] for p in where.glob(f"spektr-crash-{stamp}-*.txt")]
        n = 1 + max((int(u) for u in used if u.isdigit()), default=0)
        path = where / f"spektr-crash-{stamp}-{n:02d}-{kind}.txt"
        path.write_text(report_text(kind, detail) + "\n", encoding="utf-8")
        if this_run:
            _written.append(path)
        for old in sorted(where.glob("spektr-crash-*.txt"))[:-KEEP]:
            old.unlink(missing_ok=True)
        return path
    except Exception:  # noqa: BLE001
        return None


def from_exception(kind: str, exc: BaseException, config_dir: Path | None = None) -> Path | None:
    return write(kind, "".join(traceback.format_exception(type(exc), exc, exc.__traceback__)), config_dir)


def written() -> list[Path]:
    """Reports written in this run."""
    return list(_written)


def latest() -> Path | None:
    try:
        found = sorted(folder().glob("spektr-crash-*.txt"))
    except OSError:
        return None
    return found[-1] if found else None


def _thread_hook(args) -> None:
    if args.exc_type is SystemExit:
        return
    name = getattr(args.thread, "name", "thread")
    write("thread", f"in thread {name}:\n" + "".join(
        traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback)))
    _prev_thread_hook(args)


def _sys_hook(exc_type, exc, tb) -> None:
    if not issubclass(exc_type, KeyboardInterrupt):
        path = write("crash", "".join(traceback.format_exception(exc_type, exc, tb)))
        _prev_sys_hook(exc_type, exc, tb)
        if path is not None:
            print(told(path), file=sys.stderr)
        return
    _prev_sys_hook(exc_type, exc, tb)


# faulthandler on Windows hooks every SEH exception, the ones a library raises and handles itself
# too (COM does, in the audio capture). For each it dumps every thread's stack, and dumping a
# thread caught mid-call can fault inside the dump: on 2026-11-07, after a reboot, a handled COM
# RPC_E_WRONG_THREAD became an access violation in faulthandler and killed spektr six seconds in,
# leaving the terminal in mouse-tracking mode. A crash logger that causes crashes is worse than
# none, so on Windows native crashes go unlogged; Python errors are still reported.
_NATIVE_STACKS = os.name != "nt"

_prev_thread_hook = threading.excepthook
_prev_sys_hook = sys.excepthook


def _collect_native() -> None:
    """A native crash last run left faulthandler's stacks behind: make them a report.

    Only when that run never reached a clean exit (its ``running`` mark is still there). On
    Windows faulthandler also logs exceptions a library catches and handles itself (COM does
    this), so a stack in the log alone proves nothing."""
    path = folder() / "native.log"
    mark = folder() / "running"
    try:
        died = mark.exists()
        text = path.read_text(encoding="utf-8", errors="replace").strip() if path.exists() else ""
    except OSError:
        return
    if died and text:
        write("native", "spektr stopped inside native code (a library, not Python). The last "
                        "Python stacks of every thread:\n\n" + text, this_run=False)
    try:
        path.write_text("", encoding="utf-8")
    except OSError:
        pass


def install() -> None:
    """Hook every way spektr can die. Safe to call twice."""
    global _native
    threading.excepthook = _thread_hook
    sys.excepthook = _sys_hook
    try:
        folder().mkdir(parents=True, exist_ok=True)
        _collect_native()
        if _native is None:
            _native = open(folder() / "native.log", "w", encoding="utf-8")  # noqa: SIM115
            if _NATIVE_STACKS:
                faulthandler.enable(file=_native, all_threads=True)
            mark = folder() / "running"
            mark.write_text(str(os.getpid()), encoding="utf-8")
            atexit.register(_clean_exit, mark)
    except Exception:  # noqa: BLE001
        pass


def _clean_exit(mark: Path) -> None:
    try:
        faulthandler.disable()
        mark.unlink(missing_ok=True)
    except Exception:  # noqa: BLE001
        pass


def told(path: Path) -> str:
    from .doctor import _redact

    return _redact(f"spektr crashed. A report is saved at:\n  {path}\nSend that file to the developer "
                   f"({ISSUES}); spektr --crash-report prints it again.")


def since(stamp: float) -> list[Path]:
    """Reports newer than ``stamp`` (seconds since the epoch)."""
    try:
        return [p for p in sorted(folder().glob("spektr-crash-*.txt")) if p.stat().st_mtime > stamp]
    except OSError:
        return []


def unseen() -> list[Path]:
    """Reports written since the last start that asked, newest last; marks them seen."""
    mark = folder() / "seen"
    try:
        stamp = mark.stat().st_mtime if mark.exists() else 0.0
        found = since(stamp)
        folder().mkdir(parents=True, exist_ok=True)
        mark.write_text(time.strftime("%Y-%m-%d %H:%M:%S"), encoding="utf-8")
        return found
    except OSError:
        return []


def show_latest() -> int:
    """``spektr --crash-report``: the newest report, printed whole, and where it is."""
    from .doctor import _redact

    path = latest()
    if path is None:
        print("No crash reports. spektr has not crashed here (or the reports were deleted).")
        return 0
    print(path.read_text(encoding="utf-8", errors="replace"))
    print(_redact(f"(this report is the file {path}; the folder keeps the {KEEP} newest)"))
    return 0
