# `tools/term_stress.py`

The real app in a real Windows Terminal window, tortured, PASS or FAIL (see
[the index](../README.md)).

`python tools/term_stress.py` writes a temporary settings folder (pixels sixel,
unlimited fps, no glow), opens a maximized WT window running `--inner`, waits
for the report, judges it. About 45 s. Made-up music (`music()`: 140 BPM kick,
hats, saw bass), the same every run.

Phases: a mode tour (dots, text, Chladni), pixels flipped 8 times, 6 themes, 5
banners over the picture, a resize storm (16 sizes, `SetWindowPos`), zoom in
twice and back (`ctrl+=`, `ctrl+0`), then the picture stops.

Fails on: any error or quarantined mode; any key press reaching the app (none
are pressed: a leak means a terminal answer became keys); the write queue over
`QUEUE_MAX` in any phase, or not drained `DRAIN_S` after; the cell size the
same after a zoom as before; under 300 frames.

Resize and zoom go only to the window that was in front when it started, and
only while it still is. Click away and they are skipped, never sent elsewhere.

First run, 2026-11-07, before the late-answer filter and the text backlog
guard: FAIL with 45 leaked keys (`[ 6 ; 2 0 ; 1 0 t`, the cell-size answer),
queue up to 29, cell size unchanged after zoom. Exactly what it is for.
