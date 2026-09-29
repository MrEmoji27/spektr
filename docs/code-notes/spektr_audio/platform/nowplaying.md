# `spektr_audio/platform/nowplaying.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

Now-playing metadata, from the OS media session rather than the audio.

spektr taps raw samples off a loopback device — it has no idea what's making
the sound, only that something is. Track title/artist has to come from
somewhere else entirely: the operating system's own media session, which
whatever player is running (Spotify, a browser tab, VLC...) already reports
to for lock-screen widgets and hardware media keys. Windows exposes this as
System Media Transport Controls; Linux media players mostly speak MPRIS over
D-Bus. Both are optional in every sense — an unsupported platform, a missing
backend package, or nothing playing all end at the same ``None``, not an
error, because a header line is not worth taking the visualiser down over.

## `Track`

*Line 23, above `artist: str`:*

May be empty — not every source reports one (a browser tab playing a
podcast, for instance), and a title alone is still worth showing.

## `_reader`

The per-OS reader, through this module so a patched one is honoured.

Tests replace ``nowplaying._windows``; resolving the name here rather than
importing the OS module directly means such a patch is still what runs.

## `current`

The track the OS says is playing right now, or ``None``.

Every reason there might not be an answer — unsupported platform, the
backend package isn't installed, no media session is active, the active
session declined to report anything, or the call simply took too long —
collapses to the same ``None`` here, so the one caller in app.py never
needs to know which.

## `__getattr__`

``_windows`` and ``_linux`` still resolve, from their own modules.

They moved to platform/windows.py and platform/linux.py; tests and any
caller that reached for them here keep working.

## Timing (2026-09-29)

`Track` now carries `position`, `duration`, `playing` and `at` (when it was read,
monotonic), none of which take part in equality, so "the same song" still means the
same title and artist. `Track.now()` gives the position extrapolated to the present:
frozen when paused, capped at the length. Windows fills them from the session
(`platform/windows.py::_timing`: playback status 4 is playing, 5 is paused; the
timeline's position plus the time since the player last reported it, when playing;
nothing at all when the timeline has no length, or when the extrapolated position
runs more than 5 s past the end, which is a player that never updates). Linux reads
MPRIS `Position` and `mpris:length`. A player with no timeline leaves the fields
empty and lyrics fall back to their own clock. macOS has no reader.
