# `spektr_audio/platform/windows.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `_windows_hz`

``EnumDisplaySettingsW`` over every attached display.

``dmDisplayFrequency`` is an integer field, so 59.94 Hz panels report 59 or
60 — close enough for a frame cap. It also reports 0 or 1 to mean "whatever
the hardware default is" on some drivers, which is why those are rejected
below rather than taken literally.

*Line 84, on `current = ctypes.c_ulong(-1).value`:*

ENUM_CURRENT_SETTINGS

*Line 85, on `attached = 0x00000001`:*

DISPLAY_DEVICE_ACTIVE

*Line 101, on `if best <= 1.0:`:*

0 and 1 both mean "driver default", not a real rate

## `_windows`

System Media Transport Controls — what the lock screen's media
overlay and the keyboard's play/pause key already talk to.
