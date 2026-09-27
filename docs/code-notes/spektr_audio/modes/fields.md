# `spektr_audio/modes/fields.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

Compatibility surface for the field-mode families.

The implementations live in focused modules. Attribute access stays live so
tests, plugins, and embedders that patch an old private path still reach the
object the renderer uses.
