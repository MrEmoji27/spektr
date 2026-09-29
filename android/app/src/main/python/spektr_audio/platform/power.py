"""What this machine is doing: on battery or not, and how busy it is."""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Power:
    """Power state. ``None`` means the system did not say, and counts as plugged in."""

    on_battery: bool | None = None
    percent: int | None = None
    saver: bool = False


def cores() -> int:
    """Logical processors, at least one."""
    return max(1, os.cpu_count() or 1)


def power() -> Power:
    """Battery state right now. Never raises: unknown is a valid answer."""
    try:
        if sys.platform == "win32":
            return _windows_power()
        if sys.platform.startswith("linux"):
            return _linux_power()
    except Exception:  # noqa: BLE001 — a status read must not stop the picture
        pass
    return Power()


def _windows_power() -> Power:
    import ctypes
    from ctypes import wintypes

    class Status(ctypes.Structure):
        _fields_ = [
            ("AC", ctypes.c_ubyte), ("Flag", ctypes.c_ubyte), ("Percent", ctypes.c_ubyte),
            ("Saver", ctypes.c_ubyte), ("Life", wintypes.DWORD), ("Full", wintypes.DWORD),
        ]

    status = Status()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status)):
        return Power()
    return parse_windows(status.AC, status.Flag, status.Percent, status.Saver)


def parse_windows(ac: int, flag: int, percent: int, saver: int) -> Power:
    """``SYSTEM_POWER_STATUS`` bytes: AC 0 is battery, 1 is mains, 255 unknown."""
    has_battery = not (flag & 128) and flag != 255
    on_battery = (ac == 0) if ac in (0, 1) and has_battery else None
    return Power(on_battery, percent if percent <= 100 and has_battery else None, saver == 1)


def _linux_power() -> Power:
    root = Path("/sys/class/power_supply")
    if not root.is_dir():
        return Power()
    mains_on = discharging = False
    percent = None
    for entry in sorted(root.iterdir()):
        kind = _read(entry / "type")
        if kind == "Mains" and _read(entry / "online") == "1":
            mains_on = True
        elif kind == "Battery":
            if _read(entry / "status") == "Discharging":
                discharging = True
            if percent is None and _read(entry / "capacity").isdigit():
                percent = int(_read(entry / "capacity"))
    return parse_linux(mains_on, discharging, percent)


def parse_linux(mains_on: bool, discharging: bool, percent: int | None) -> Power:
    """Mains online means plugged in; a discharging battery with no mains is on battery."""
    if mains_on:
        return Power(False, percent)
    return Power(True if discharging else None, percent)


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="ascii", errors="replace").strip()
    except OSError:
        return ""


class MachineLoad:
    """How busy the whole machine has been since the last call, 0 to 1."""

    def __init__(self) -> None:
        self._last: tuple[int, int] | None = None

    def sample(self) -> float | None:
        """The busy share since the previous call, or None on the first call or if unknown."""
        try:
            now = _windows_times() if sys.platform == "win32" else (
                _linux_times() if sys.platform.startswith("linux") else None
            )
        except Exception:  # noqa: BLE001 — unreadable counters
            now = None
        last, self._last = self._last, now
        if now is None or last is None:
            return None
        return busy_share(last, now)


def busy_share(before: tuple[int, int], after: tuple[int, int]) -> float | None:
    """Busy share between two ``(idle, total)`` counter readings."""
    idle, total = after[0] - before[0], after[1] - before[1]
    if total <= 0:
        return None
    return min(1.0, max(0.0, 1.0 - idle / total))


def _windows_times() -> tuple[int, int]:
    import ctypes
    from ctypes import wintypes

    idle, kernel, user = (wintypes.FILETIME() for _ in range(3))
    if not ctypes.windll.kernel32.GetSystemTimes(
        ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)
    ):
        raise OSError("GetSystemTimes")

    def whole(t) -> int:
        return (t.dwHighDateTime << 32) | t.dwLowDateTime

    return whole(idle), whole(kernel) + whole(user)


def _linux_times() -> tuple[int, int]:
    first = Path("/proc/stat").read_text(encoding="ascii", errors="replace").splitlines()[0]
    fields = [int(v) for v in first.split()[1:]]
    idle = fields[3] + (fields[4] if len(fields) > 4 else 0)
    return idle, sum(fields[:8])
