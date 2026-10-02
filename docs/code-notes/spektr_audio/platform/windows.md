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

## When it never answers (2026-10-03)

On the maintainer's laptop (Windows 11 build 26200) `SessionManager.request_async()` never returned,
and never failed. Checked from Python, from Windows PowerShell 5.1 calling the same WinRT class, and
with the tool sandbox off: the same, for 90 seconds. A plain WinRT call (`StorageFile`) answered in
40 ms and the shell, broker and cloud-clipboard services were all running, so it is the media
session service, not WinRT or spektr. A restart was the thing to try; not yet known to work.

What spektr does about it is in `platform/nowplaying.py`:

- `asyncio.wait_for` is no use: on timeout it cancels the ask and **waits for the cancel to finish**,
  and a stuck WinRT call takes the cancel without ending. The event loop itself stays alive
  (checked with a ticker beside it), but the poll never returns. With the app polling every 5 s, and
  every second with Lyrics open, that left a task behind per poll.
- `current()` uses `asyncio.wait` with a timeout and does not wait for the cancel. An ask that ran
  out of time is kept as `_stuck` (so it is not garbage collected), and no new ask starts while it is
  pending (`stuck()`). When the system comes back, the stale ask ends and polling resumes.
- `probe()` is the same ask for the doctor, in a daemon thread given up on after the timeout, so a
  doctor on such a PC takes about four seconds and exits cleanly (checked).
- The app shows one banner (`_np_warned`) the first time a poll finds `stuck()`.
