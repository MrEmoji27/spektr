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

## Keys that did nothing (fixed 2026-10-10)

Textual focuses the first focusable widget when a screen mounts. Here that was the label box, the
`Input` that `on_mount` hides. Hidden but focused, it swallowed every printable key: `q`, space
(beat taps), `b`, `s` and `n` went into it and never reached `BINDINGS`. Only Ctrl+Q, Textual's own
quit, got through, and a recording made that way saved no taps. `Recorder.AUTO_FOCUS = None`: the
box takes focus only when `s` or `n` asks for it, and gives it back on enter. Proved with a minimal
pilot app: before, two spaces and `q` gave 0 taps and no exit; after, 2 taps and an exit.
