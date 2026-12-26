# `spektr_audio/platform/linux.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `_parse_xrandr`

Highest rate among modes marked current with ``*``. 0.0 if none.

*Line 18, above `if not re.match(r"^\d+x\d+", s):`:*

mode rows start with a resolution; the header and connector rows
can also contain '*' in some locales, so this is not optional

## `_linux_hz`

``xrandr`` first, then ``wlr-randr`` for wlroots-based Wayland.

Wayland has no standard way to query this — there is no protocol for it
and each compositor differs — so a Wayland session outside wlroots will
correctly fall through to the default rather than guessing.

## `_linux`

MPRIS over the session D-Bus. Several players can be registered at
once (a browser tab, a music app); the first one actually *playing* wins
— a paused player from yesterday shouldn't outrank what's live now.

Every player is asked at once and has `PLAYER_TIMEOUT_S`. Asked one after the other, a player that hangs used up the
whole ask and hid the rest.

## `_call`: no proxy objects (2026-12-26)

dbus-next's proxy object is built from the XML a player returns for `Introspect`, and refuses an interface that is not
in it. Chromium answers `org.freedesktop.DBus.Properties.Get` but does not list the interface: `InterfaceNotFoundError`,
no title. So nothing here introspects. `ListNames` and `Get` are fixed by the D-Bus and MPRIS specifications, and a bare
`Message` is all they need. Read on Arch with Chromium 159, Firefox 162, mpv with mpv-mpris, and VLC 3.
`tests/test_nowplaying.py` has a bus that only answers messages.

## `LENGTH_S`

`mpris:length` is microseconds. A player that sends milliseconds makes every song 0.2 s long, nanoseconds make it 55 hours,
a live stream sends the largest number there is. `lyrics.fetch` drops every answer of another length, and `Track.now` stops at the length,
so one wrong number took the words and the position. Outside `LENGTH_S` the length is unknown, which both handle.
