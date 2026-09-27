# `tools/realmusic/run.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

One song, live: the replay feeds the ring, the real analyser runs on its
own thread, and a reader takes the newest frame once per display tick, the
way the widget does. Every event is stamped with the tick it was first seen
at, mapped onto the recording's clock.
