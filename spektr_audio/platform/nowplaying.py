"""Now-playing metadata, from the OS media session rather than the audio."""

from __future__ import annotations

import sys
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


async def current() -> Track | None:
    """The track the OS says is playing right now, or ``None``."""
    import asyncio

    try:
        if sys.platform == "win32":
            return await asyncio.wait_for(_reader("_windows")(), timeout=3.0)
        if sys.platform.startswith("linux"):
            return await asyncio.wait_for(_reader("_linux")(), timeout=3.0)
    except Exception:
        pass
    return None




def __getattr__(name: str):
    """``_windows`` and ``_linux`` still resolve, from their own modules."""
    if name in ("_windows", "_linux"):
        return _os(name[1:])
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
