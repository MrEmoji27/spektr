# `spektr_audio/ui/warm.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

Pay for a mode's first frame before it is on screen.

Loading a mode lazily is cheap: its module imports in a few milliseconds. What
is not cheap is the first frame. A mode builds its geometry, look-up tables
and grids into scratch the first time it draws at a size, and for the heaviest
that is 20 to 35 ms at 200x50, twice the whole frame budget, on exactly the
frame a morph starts. So the widget names the modes it expects to draw next
(see ``AudioVisualizer._mode_window``) and this draws each of them once, on a
background thread, into the same scratch the render path will use.

**What a warm-up draws.** A silent-level frame with ``dt`` of zero: the bands
are all zero and no time passes, so the mode builds what it builds at this
size and advances no animation. Its first real frame is the frame it would
have drawn cold, only without the setup in it.

**Never two threads in one mode.** A mode's scratch is not built for
concurrent use, so the render path calls :meth:`ModeWarmer.claim` before it
draws: a warm-up still queued for that mode is dropped, and one already
running is waited for. The wait is at most what the mode would have cost cold,
which is the cost this exists to remove, so it is never worse than before.

**Built-ins only.** A plugin's code has made no promise to be safe off the
main thread, and a plugin that is slow to start is the plugin's to fix.

A warm-up that raises is swallowed. The render path owns failure: it
quarantines, it tells the user, and it would do both again on the first real
frame. Warming a broken mode must not be what takes the app down.

*Line 40, above `IDLE_S = 30.0`:*

How long the thread waits for more work before it exits. It is started
again by the next request, so an idle app is not holding a thread open.

*Line 44, above `SETTLE_S = 0.75`:*

How long after it is first asked the thread starts, and the pause between
one warm-up and the next. The first request comes as the app mounts, and a
warm-up then competes with the first paint for the interpreter -- the one
frame nobody should wait on for the sake of one that may never be shown.

## `ModeWarmer.__init__`

*Line 72, above `self._tasks: list = []`:*

One-off jobs that are not a mode, run before any mode is: the
morph's blue-noise mask, which takes a sixth of a second to build
and used to be built on the first frame of the first morph.

## `ModeWarmer`

*Line 80, end of block:*

── the render path's side ───────────────────────────────────────────────

## `ModeWarmer.claim`

Make ``name`` safe to draw: drop its queued warm-up, or wait out
the one that is running.

## `ModeWarmer.wait`

Block until ``name`` has no warm-up pending. True if it finished.

## `ModeWarmer`

*Line 138, end of block:*

── the thread ───────────────────────────────────────────────────────────

## `ModeWarmer._run`

*Line 168, above `self._cv.wait_for(lambda: self._stopped, timeout=self.gap)`:*

Leave the render path a breath between two warm-ups.

## `request(..., seen=None)` (2026-11-16)

`seen(name, picture)` is called on the warmer's thread with what the mode drew. The widget uses it
to learn that a mode is not dots before it is on screen (widget.md, the stutter section).
