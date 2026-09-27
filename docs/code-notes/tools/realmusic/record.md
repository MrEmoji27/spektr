# `tools/realmusic/record.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

Record what is playing while you tap along.

    python tools/realmusic/record.py <song-id> [--split tune|holdout]

space beat · b bar start · s section (type a label, enter) · n note · q stop

## `Session._seconds`

*Line 37, on `if not log:`:*

nothing has arrived yet: it is the start

## `Session.pump`

*Line 49, above `gap = np.zeros((n - len(block), 2), np.float32)`:*

Starved for longer than the ring holds: the oldest of it is
gone (window keeps only the newest ring's worth). Silence in
its place keeps the file on the sample clock the taps use.

## `main`

*Line 96, on `time.sleep(1.0)`:*

let the device settle
