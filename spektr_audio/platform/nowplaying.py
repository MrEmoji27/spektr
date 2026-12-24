"""Now-playing metadata, from the OS media session rather than the audio."""

from __future__ import annotations

import asyncio
import sys
import threading
import time
import unicodedata
from dataclasses import dataclass, field

#: Characters that reorder text on screen: a title can use them to spoof another.
_BIDI = frozenset("‎‏‪‫‬‭‮⁦⁧⁨⁩")

#: No title is longer than this on screen; a longer one is somebody's attack or accident.
MAX_TEXT = 200


def clean(text: str, limit: int = MAX_TEXT) -> str:
    """Make text from another program safe to draw.

    A song title is written by whoever made the song, the page or the player, so it is
    data from a stranger. Control characters (an escape starts a terminal command:
    clear the screen, set the window title, write the clipboard) and characters that
    reorder text become spaces, runs of white space become one, and the length is capped.
    """
    if not isinstance(text, str):
        return ""
    out = "".join(
        " " if unicodedata.category(c) in ("Cc", "Cs", "Co") or c in _BIDI else c
        for c in text
    )
    return " ".join(out.split())[:limit]


@dataclass(frozen=True)
class Track:
    """What is playing. Equality is the song: the timing never takes part."""

    title: str
    artist: str
    position: float | None = field(default=None, compare=False, repr=False)
    duration: float | None = field(default=None, compare=False, repr=False)
    playing: bool | None = field(default=None, compare=False, repr=False)
    at: float = field(default=0.0, compare=False, repr=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "title", clean(self.title))
        object.__setattr__(self, "artist", clean(self.artist))

    def __str__(self) -> str:
        return f"{self.artist} — {self.title}" if self.artist else self.title

    def now(self, when: float | None = None) -> float | None:
        """Seconds into the song at ``when`` (monotonic), or None when unknown."""
        if self.position is None:
            return None
        if not self.playing:
            return self.position
        moved = (time.monotonic() if when is None else when) - self.at
        pos = self.position + max(0.0, moved)
        return min(pos, self.duration) if self.duration else pos


def _reader(name: str):
    """The per-OS reader, through this module so a patched one is honoured."""
    import sys as _sys
    return getattr(_sys.modules[__name__], name)


def _os(name: str):
    """The per-OS reader, imported only on the OS it belongs to."""
    from importlib import import_module
    return getattr(import_module(f".{name}", __package__), f"_{'nowplaying' if name == 'macos' else name}")


def load_reader() -> None:
    """Import this system's reader file, and raise if it cannot be: ``--check-modes`` asks."""
    name = "macos" if sys.platform == "darwin" else (_backend() or "")[1:]
    if name:
        _os(name)


def available() -> bool:
    """Whether this platform has the optional now-playing backend installed."""
    try:
        if sys.platform == "win32":
            from winrt.windows.media.control import (  # noqa: F401
                GlobalSystemMediaTransportControlsSessionManager,
            )

            return True
        if sys.platform.startswith("linux"):
            from dbus_next.aio import MessageBus  # noqa: F401

            return True
    except ImportError:
        pass
    return False


#: How long one ask may take before it is set aside.
POLL_TIMEOUT_S = 3.0

#: The ask that took too long and has not ended, if there is one. See :func:`current`.
_stuck: asyncio.Future | None = None


def _backend() -> str | None:
    if sys.platform == "win32":
        return "_windows"
    if sys.platform.startswith("linux"):
        return "_linux"
    return None


def stuck() -> bool:
    """Whether an ask is still unanswered after its time ran out: the system is not replying."""
    task = _stuck
    return task is not None and not task.done() and not task.get_loop().is_closed()


def _forget(task: asyncio.Future) -> None:
    """Swallow whatever a set-aside ask ends with, so nothing is reported late."""
    if not task.cancelled():
        task.exception()


async def current() -> Track | None:
    """The track the OS says is playing right now, or ``None``.

    Windows can leave a media-session request unanswered for good, and cancelling one waits for
    an answer that never comes (``asyncio.wait_for`` would wait with it). So an ask that runs out
    of time is set aside, not awaited, and no new one starts until it ends: one stuck ask at most,
    where polling every second would pile up one a second.
    """
    global _stuck
    name = _backend()
    if name is None or stuck():
        return None
    try:
        ask = _reader(name)
    except Exception:  # the reader's own file is missing or broken: no title, not a crash
        return None
    task = asyncio.ensure_future(ask())
    try:
        done, _ = await asyncio.wait({task}, timeout=POLL_TIMEOUT_S)
    except BaseException:
        task.cancel()
        raise
    if not done:
        _stuck = task
        task.add_done_callback(_forget)
        task.cancel()
        return None
    _stuck = None
    try:
        return task.result()
    except Exception:
        return None


@dataclass(frozen=True)
class Probe:
    """What asking the system what is playing came to, for ``spektr --doctor``."""

    state: str                  # ok, idle, hung, error, missing or unsupported
    track: Track | None = None
    detail: str = ""


def probe(timeout: float = POLL_TIMEOUT_S) -> Probe:
    """Ask the system what is playing, once, in a thread that is given up on after ``timeout``.

    A thread, so that a system that never answers cannot hold the caller.
    """
    name = _backend()
    if name is None:
        return Probe("unsupported")
    if not available():
        return Probe("missing")
    box: dict = {}

    def ask() -> None:
        try:
            box["track"] = asyncio.run(_reader(name)())
        except Exception as exc:  # noqa: BLE001 — whatever the system threw
            box["error"] = f"{type(exc).__name__}: {exc}"
        box["done"] = True

    thread = threading.Thread(target=ask, name="nowplaying-probe", daemon=True)
    thread.start()
    thread.join(timeout)
    if not box.get("done"):
        return Probe("hung")
    if "error" in box:
        return Probe("error", detail=box["error"])
    track = box.get("track")
    return Probe("ok" if track else "idle", track=track)




def __getattr__(name: str):
    """``_windows`` and ``_linux`` still resolve, from their own modules."""
    if name in ("_windows", "_linux"):
        return _os(name[1:])
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
