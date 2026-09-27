"""Display refresh-rate detection."""

from __future__ import annotations

import sys

FALLBACK_HZ = 60


def _probe(name: str):
    """The per-OS probe, imported only on the OS it belongs to."""
    from importlib import import_module
    return getattr(import_module(f".{name}", __package__), f"_{name}_hz")


def refresh_hz() -> float | None:
    """Highest active display refresh rate, or ``None`` if it can't be found."""
    if sys.platform == "win32":
        return _probe("windows")()
    if sys.platform == "darwin":
        return _probe("macos")()
    if sys.platform.startswith("linux"):
        return _probe("linux")()
    return None


def refresh_hz_or(default: int = FALLBACK_HZ) -> int:
    """``refresh_hz()`` rounded to an int, or ``default`` when unknown."""
    hz = refresh_hz()
    if hz is None or hz <= 1.0:
        return int(default)
    return int(round(hz))


_UNLIMITED: tuple[int, int | None] | None = None


def unlimited_fps(cap: int) -> tuple[int, int | None]:
    """Resolve "unlimited" to a real frame rate."""
    global _UNLIMITED
    if _UNLIMITED is None:
        try:
            hz = refresh_hz()
        except Exception:
            hz = None
        detected = int(round(hz)) if hz and hz > 1.0 else None
        _UNLIMITED = (max(15, min(detected or FALLBACK_HZ, int(cap))), detected)
    return _UNLIMITED


_MOVED = {
    "_windows_hz": "windows",
    "_macos_hz": "macos",
    "_linux_hz": "linux",
    "_parse_xrandr": "linux",
    "_parse_wlr": "linux",
}


def __getattr__(name: str):
    """The probes and their parsers still resolve from here."""
    where = _MOVED.get(name)
    if where is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from importlib import import_module
    return getattr(import_module(f".{where}", __package__), name)
