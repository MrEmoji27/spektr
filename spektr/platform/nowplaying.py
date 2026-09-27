"""Now-playing metadata, from the OS media session rather than the audio."""

from __future__ import annotations

import sys
from dataclasses import dataclass


@dataclass(frozen=True)
class Track:
    title: str
    artist: str

    def __str__(self) -> str:
        return f"{self.artist} — {self.title}" if self.artist else self.title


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
