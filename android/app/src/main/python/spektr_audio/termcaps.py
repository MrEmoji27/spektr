"""What the terminal can do that spektr cannot guess: its cell size in pixels, and sixel.

Asked once, before Textual starts reading the keyboard: Textual's input parser does not know the
cell-size reply, and would replay it as key presses (``[``, ``6``, ``;``...), which bindings act
on. So spektr writes two questions and reads the answers itself:

- ``CSI 16 t``: "cell size in pixels", answered ``CSI 6 ; height ; width t`` (Windows Terminal,
  xterm, kitty, WezTerm, foot, Ghostty, mintty...);
- ``CSI c``: "device attributes" (DA1), answered by every terminal, ``CSI ? 61 ; 4 ; ... c``. A 4
  among the numbers means sixel graphics. It also ends the wait: a terminal that ignores the first
  question still answers this one, so there is no timeout to sit through.

Probed 2026-11-07 on Windows Terminal: ``ESC[6;20;10t`` (20 px tall, 10 wide: exactly 2:1) and DA1
``61;4;6;7;14;21;22;23;24;28;32;42;52`` (sixel). Skipped when stdin or stdout is not a terminal,
under ``SPEKTR_NO_PROBE``, or after ``PROBE_S`` with no answer.
"""
from __future__ import annotations

import os
import re
import sys
import time
from dataclasses import dataclass

PROBE_S = 0.25
_CELL = re.compile(r"\x1b\[6;(\d+);(\d+)t")
_DA1 = re.compile(r"\x1b\[\?([\d;]*)c")
_KITTY = re.compile(r"\x1b_Gi=31[^;]*;OK")
_KITTY_MEMORY = re.compile(r"\x1b_Gi=32[^;]*;OK")


@dataclass(frozen=True)
class TermCaps:
    cell_px: tuple[int, int] | None = None     # (width, height) of one cell, in pixels
    sixel: bool = False
    kitty: str | None = None                   # kitty's pictures: "memory" (shared), "text", or None

    @property
    def cell_aspect(self) -> float:
        """Cell height over width; 2.0 when unknown (what the modes were drawn for)."""
        if self.cell_px is None or self.cell_px[0] <= 0:
            return 2.0
        return self.cell_px[1] / self.cell_px[0]


UNKNOWN = TermCaps()


def multiplexer(env=None) -> str | None:
    """The terminal multiplexer in the environment, if any: ``tmux``, ``screen`` or ``zellij``
    (termenv.py reads it)."""
    from . import termenv

    return termenv.multiplexer(os.environ if env is None else env)


def double_lines(env=None) -> bool:
    """Whether the terminal draws a row at twice the height and width (DECDHL, ``ESC # 3`` and
    ``ESC # 4``), so a lyric line in another script can be printed big. Windows Terminal does
    (checked by eye 2026-11-24, Hindi, Arabic, Japanese, Thai); many others ignore it or draw it
    half, so only there, and not through a multiplexer or over ssh. ``SPEKTR_DOUBLE_LINES`` 0 or 1
    overrides."""
    env = os.environ if env is None else env
    forced = env.get("SPEKTR_DOUBLE_LINES")
    if forced in ("0", "1"):
        return forced == "1"
    ssh = env.get("SSH_CONNECTION") or env.get("SSH_TTY") or env.get("SSH_CLIENT")
    return bool(env.get("WT_SESSION")) and multiplexer(env) is None and not ssh


def takes_pixels(caps, how: str = "sixel") -> bool:
    """The terminal said it draws pictures this way (``sixel``, ``kitty``) and how big a cell is,
    and a picture can get to it."""
    from . import termenv

    if not getattr(caps, how, None) or getattr(caps, "cell_px", None) is None:
        return False
    here = termenv.detect()
    return here.sixel_through if how == "sixel" else here.multiplexer is None


def _asks_kitty(env=None) -> bool:
    """Whether to ask about kitty's pictures: only terminals known to have them, off Windows. One
    that does not know the question could print it."""
    env = os.environ if env is None else env
    if os.name == "nt" or multiplexer(env):
        return False
    term, program = env.get("TERM", "").lower(), env.get("TERM_PROGRAM", "").lower()
    return bool(env.get("KITTY_WINDOW_ID")) or "kitty" in term or "ghostty" in term or program in ("ghostty", "wezterm")


def parse(reply: str) -> TermCaps:
    """The two answers, from whatever came back (in any order, with anything around them)."""
    cell = _CELL.search(reply)
    da1 = _DA1.search(reply)
    px = None
    if cell:
        h, w = int(cell.group(1)), int(cell.group(2))
        if 2 <= w <= 200 and 2 <= h <= 400:
            px = (w, h)
    sixel = bool(da1) and "4" in da1.group(1).split(";")[1:]
    kitty = "memory" if _KITTY_MEMORY.search(reply) else "text" if _KITTY.search(reply) else None
    return TermCaps(px, sixel, kitty)


def probe(timeout: float = PROBE_S) -> TermCaps:
    """Ask the terminal. ``UNKNOWN`` when it cannot be asked or does not answer."""
    if os.environ.get("SPEKTR_NO_PROBE"):
        return UNKNOWN
    try:
        if not (sys.stdin.isatty() and sys.stdout.isatty()):
            return UNKNOWN
    except (AttributeError, ValueError):
        return UNKNOWN
    try:
        reply = _ask_windows(timeout) if os.name == "nt" else _ask_posix(timeout)
    except Exception:  # noqa: BLE001 — a probe never stops spektr starting
        return UNKNOWN
    return parse(reply) if reply else UNKNOWN


_QUESTION = "\x1b[16t\x1b[c"


def _done(reply: str) -> bool:
    return _DA1.search(reply) is not None


def _ask_windows(timeout: float) -> str:
    import ctypes
    import msvcrt

    k = ctypes.windll.kernel32
    h_in = k.GetStdHandle(-10)
    old = ctypes.c_uint32()
    if not k.GetConsoleMode(h_in, ctypes.byref(old)):
        return ""
    # Virtual-terminal input on, line input and echo off, for as long as the question takes.
    k.SetConsoleMode(h_in, (old.value | 0x0200) & ~0x0002 & ~0x0004)
    try:
        while msvcrt.kbhit():                      # nothing typed before us is an answer
            msvcrt.getwch()
        sys.stdout.write(_QUESTION)
        sys.stdout.flush()
        reply, end = "", time.monotonic() + timeout
        while time.monotonic() < end and not _done(reply):
            if msvcrt.kbhit():
                reply += msvcrt.getwch()
            else:
                time.sleep(0.002)
        return reply
    finally:
        k.SetConsoleMode(h_in, old.value)


def _ask_posix(timeout: float) -> str:
    import select
    import termios
    import tty

    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    pixel, question = None, _QUESTION
    if _asks_kitty():
        # Shared memory only works when the terminal is on this machine: put one pixel there and see.
        from pathlib import Path

        from .render import kitty

        pixel = kitty.SHM / f"spektr-{os.getpid()}-0"
        try:
            pixel.write_bytes(b"\0\0\0")
        except OSError:
            pixel = None
        question = kitty.question(f"/{pixel.name}" if isinstance(pixel, Path) else None) + _QUESTION
    try:
        tty.setcbreak(fd)
        sys.stdout.write(question)
        sys.stdout.flush()
        reply, end = "", time.monotonic() + timeout
        while time.monotonic() < end and not _done(reply):
            ready, _, _ = select.select([fd], [], [], max(0.0, end - time.monotonic()))
            if not ready:
                break
            reply += os.read(fd, 256).decode("latin-1", "replace")
        return reply
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
        if pixel is not None:
            pixel.unlink(missing_ok=True)
