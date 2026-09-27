# `tools/realmusic/replay.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

Feed a recording into a RingBuffer exactly as a capture device would:
in fixed blocks, each pushed when its last sample would have arrived.

Paced against the monotonic clock from the start time, not by sleeping a
block at a time, so small sleep overshoots do not accumulate into drift.
