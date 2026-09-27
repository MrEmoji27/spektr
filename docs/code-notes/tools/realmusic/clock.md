# `tools/realmusic/clock.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

Map the monotonic clock onto a recording's own sample clock.

A push log entry (written_after, t) says: by monotonic time t, the stream had
delivered written_after samples, so the last sample of that block arrived at
t. Between entries we interpolate; outside them we extrapolate at the sample
rate. Sample positions are relative to ``origin``, the ring's written count
when the recording began.
