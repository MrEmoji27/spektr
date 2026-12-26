"""Linux: the display refresh rate, and MPRIS players over D-Bus."""
from __future__ import annotations

import asyncio
import re
import subprocess
import time

from .nowplaying import Track


def _parse_xrandr(text: str) -> float:
    """Highest rate among modes marked current with ``*``."""

    best = 0.0
    for line in text.splitlines():
        if "*" not in line:
            continue
        s = line.strip()
        if not re.match(r"^\d+x\d+", s):
            continue
        for m in re.finditer(r"(\d+\.\d+)(\*)?", s):
            if m.group(2):
                best = max(best, float(m.group(1)))
    return best


def _linux_hz() -> float | None:
    """``xrandr`` first, then ``wlr-randr`` for wlroots-based Wayland."""
    for argv, parse in (
        (["xrandr", "--query"], _parse_xrandr),
        (["wlr-randr"], _parse_wlr),
    ):
        try:
            out = subprocess.run(
                argv, capture_output=True, text=True, timeout=1.5, check=False
            )
        except (OSError, subprocess.SubprocessError):
            continue
        if out.returncode != 0:
            continue
        hz = parse(out.stdout)
        if hz > 1.0:
            return hz
    return None


def _parse_wlr(text: str) -> float:
    """``wlr-randr`` prints ``1920x1080 px, 144.000000 Hz (current)``."""

    best = 0.0
    for line in text.splitlines():
        if "current" not in line:
            continue
        m = re.search(r"([\d.]+)\s*Hz", line)
        if m:
            try:
                best = max(best, float(m.group(1)))
            except ValueError:
                pass
    return best


#: How long one player may take to answer: one that hangs must not hide the others.
PLAYER_TIMEOUT_S = 1.0

#: A song's length outside this is no length: a player that counts in the wrong unit, or a live stream.
#: Believed, it matched no lyrics at all, and it held the song's position at its end.
LENGTH_S = (5.0, 24 * 3600.0)

_PLAYER = "org.mpris.MediaPlayer2."


async def _linux() -> Track | None:
    """MPRIS over the session D-Bus: the player that plays, else the first one that has a title."""
    try:
        from dbus_next import BusType
        from dbus_next.aio import MessageBus
    except ImportError:
        return None

    bus = await MessageBus(bus_type=BusType.SESSION).connect()
    try:
        names = await _call(bus, "org.freedesktop.DBus", "/org/freedesktop/DBus",
                            "org.freedesktop.DBus", "ListNames")
        # A player that answers badly, or never, must not hide the others.
        answers = await asyncio.gather(
            *(asyncio.wait_for(_mpris_player(bus, n), PLAYER_TIMEOUT_S) for n in names if n.startswith(_PLAYER)),
            return_exceptions=True)
        found = [a for a in answers if not isinstance(a, BaseException) and a[0] is not None]
        return next((track for track, playing in found if playing), found[0][0] if found else None)
    finally:
        bus.disconnect()


async def _call(bus, dest: str, path: str, interface: str, member: str, *args: str):
    """Call a method that takes strings, and return its one answer.

    A bare message, not a proxy object: a proxy is built from the player's description of itself, and
    Chromium's leaves out ``org.freedesktop.DBus.Properties``, though it answers it.
    """
    from dbus_next import Message, MessageType

    reply = await bus.call(Message(destination=dest, path=path, interface=interface, member=member,
                                   signature="s" * len(args), body=list(args)))
    if reply.message_type != MessageType.METHOD_RETURN:
        raise RuntimeError(f"{dest} {member}: {reply.error_name}")
    return reply.body[0]


async def _mpris_player(bus, name: str) -> tuple[Track | None, bool]:
    """One MPRIS player's current track and whether it's actually playing."""
    async def get(what: str):
        value = await _call(bus, name, "/org/mpris/MediaPlayer2", "org.freedesktop.DBus.Properties",
                            "Get", _PLAYER + "Player", what)
        return value.value

    playing = await get("PlaybackStatus") == "Playing"
    fields = {key: value.value for key, value in (await get("Metadata")).items()}
    title = fields.get("xesam:title")
    title = title.strip() if isinstance(title, str) else ""
    if not title:
        return None, playing
    artist = fields.get("xesam:artist") or ""
    if not isinstance(artist, str):             # a list by the book, one string from some players
        artist = ", ".join(str(a) for a in artist)
    timing: dict = {"playing": playing, "at": time.monotonic()}
    try:
        length = float(fields.get("mpris:length") or 0.0) / 1e6
        if LENGTH_S[0] <= length <= LENGTH_S[1]:
            timing["duration"] = length
        timing["position"] = float(await get("Position")) / 1e6
    except Exception:  # noqa: BLE001 — many players do not expose a position
        timing.pop("position", None)
    return Track(title=title, artist=artist, **timing), playing
