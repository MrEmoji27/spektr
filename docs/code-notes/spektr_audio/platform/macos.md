# `spektr_audio/platform/macos.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

macOS: the display refresh rate.

Now-playing has no implementation here yet, and system-audio capture still
needs a loopback driver; both are 0.6.5 work. This module exists so that
work has an obvious home instead of being threaded back through the
shared modules.

## `_macos_hz`

CoreGraphics ``CGDisplayModeGetRefreshRate``.

Returns 0.0 for a great many built-in Apple panels, which is why a zero
result is treated as unknown rather than as a rate. On ProMotion displays
this reports the top of the variable range, which is the correct bound for
a frame cap.
