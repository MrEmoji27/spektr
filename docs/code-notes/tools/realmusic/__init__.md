# `tools/realmusic/__init__.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

Real-music evaluation: developer tools, never imported by spektr.

See docs/superpowers/specs/2026-09-26-real-music-evaluation-design.md.

*Line 6, above `SCORING_VERSION = 1`:*

Bumped whenever a window, threshold or matching rule changes, so two
reports are only compared when they were scored the same way.
