"""Windows: the display refresh rate, and the system media session."""
from __future__ import annotations

from .nowplaying import Track


def _windows_hz() -> float | None:
    """``EnumDisplaySettingsW`` over every attached display."""
    try:
        import ctypes
        from ctypes import wintypes

        class POINTL(ctypes.Structure):
            _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

        class _DMDisplay(ctypes.Structure):
            _fields_ = [
                ("dmPosition", POINTL),
                ("dmDisplayOrientation", wintypes.DWORD),
                ("dmDisplayFixedOutput", wintypes.DWORD),
            ]

        class _DMUnion(ctypes.Union):
            _fields_ = [("display", _DMDisplay), ("_pad", ctypes.c_byte * 16)]

        class DEVMODEW(ctypes.Structure):
            _anonymous_ = ("u",)
            _fields_ = [
                ("dmDeviceName", wintypes.WCHAR * 32),
                ("dmSpecVersion", wintypes.WORD),
                ("dmDriverVersion", wintypes.WORD),
                ("dmSize", wintypes.WORD),
                ("dmDriverExtra", wintypes.WORD),
                ("dmFields", wintypes.DWORD),
                ("u", _DMUnion),
                ("dmColor", ctypes.c_short),
                ("dmDuplex", ctypes.c_short),
                ("dmYResolution", ctypes.c_short),
                ("dmTTOption", ctypes.c_short),
                ("dmCollate", ctypes.c_short),
                ("dmFormName", wintypes.WCHAR * 32),
                ("dmLogPixels", wintypes.WORD),
                ("dmBitsPerPel", wintypes.DWORD),
                ("dmPelsWidth", wintypes.DWORD),
                ("dmPelsHeight", wintypes.DWORD),
                ("dmDisplayFlags", wintypes.DWORD),
                ("dmDisplayFrequency", wintypes.DWORD),
                ("dmICMMethod", wintypes.DWORD),
                ("dmICMIntent", wintypes.DWORD),
                ("dmMediaType", wintypes.DWORD),
                ("dmDitherType", wintypes.DWORD),
                ("dmReserved1", wintypes.DWORD),
                ("dmReserved2", wintypes.DWORD),
                ("dmPanningWidth", wintypes.DWORD),
                ("dmPanningHeight", wintypes.DWORD),
            ]

        class DISPLAY_DEVICEW(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("DeviceName", wintypes.WCHAR * 32),
                ("DeviceString", wintypes.WCHAR * 128),
                ("StateFlags", wintypes.DWORD),
                ("DeviceID", wintypes.WCHAR * 128),
                ("DeviceKey", wintypes.WCHAR * 128),
            ]

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.EnumDisplaySettingsW.argtypes = [
            wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(DEVMODEW)
        ]
        user32.EnumDisplaySettingsW.restype = wintypes.BOOL
        user32.EnumDisplayDevicesW.argtypes = [
            wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(DISPLAY_DEVICEW), wintypes.DWORD
        ]
        user32.EnumDisplayDevicesW.restype = wintypes.BOOL

        current = ctypes.c_ulong(-1).value
        attached = 0x00000001

        best = 0.0
        i = 0
        while True:
            dd = DISPLAY_DEVICEW()
            dd.cb = ctypes.sizeof(DISPLAY_DEVICEW)
            if not user32.EnumDisplayDevicesW(None, i, ctypes.byref(dd), 0):
                break
            if dd.StateFlags & attached:
                dm = DEVMODEW()
                dm.dmSize = ctypes.sizeof(DEVMODEW)
                if user32.EnumDisplaySettingsW(dd.DeviceName, current, ctypes.byref(dm)):
                    best = max(best, float(dm.dmDisplayFrequency))
            i += 1

        if best <= 1.0:
            dm = DEVMODEW()
            dm.dmSize = ctypes.sizeof(DEVMODEW)
            if user32.EnumDisplaySettingsW(None, current, ctypes.byref(dm)):
                best = float(dm.dmDisplayFrequency)
        return best if best > 1.0 else None
    except Exception:
        return None


async def _windows() -> Track | None:
    """System Media Transport Controls — what the lock screen's media overlay and the keyboard's play/pause key already talk to."""
    try:
        from winrt.windows.media.control import (
            GlobalSystemMediaTransportControlsSessionManager as SessionManager,
        )
    except ImportError:
        return None

    manager = await SessionManager.request_async()
    session = manager.get_current_session()
    if session is None:
        return None

    info = await session.try_get_media_properties_async()
    title = (info.title or "").strip()
    if not title:
        return None
    return Track(title=title, artist=(info.artist or "").strip(), **_timing(session))


#: ``GlobalSystemMediaTransportControlsSessionPlaybackStatus``: 4 plays, 5 is paused.
_PLAYING, _PAUSED = 4, 5


def _timing(session) -> dict:
    """The session's own position, length and play state, when it reports them."""
    import datetime
    import time

    out: dict = {"at": time.monotonic()}
    try:
        status = int(session.get_playback_info().playback_status)
    except Exception:  # noqa: BLE001 — a player with no playback info
        status = None
    if status in (_PLAYING, _PAUSED):
        out["playing"] = status == _PLAYING
    try:
        line = session.get_timeline_properties()
        length = (line.end_time - line.start_time).total_seconds()
        pos = line.position.total_seconds()
        if length <= 0.0:
            return out
        if out.get("playing"):
            updated = line.last_updated_time
            if updated is not None:
                pos += max(0.0, (datetime.datetime.now(datetime.timezone.utc) - updated).total_seconds())
        if pos > length + 5.0:
            return out
        out["position"], out["duration"] = min(pos, length), length
    except Exception:  # noqa: BLE001 — no timeline: the caller falls back to its own clock
        pass
    return out
