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
