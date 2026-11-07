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

Later the same day, after the late-answer filter and the backlog guard: PASS. 0 leaked keys; the
queue 6 at start (was 22), 1-3 when steady, 6-22 in storms (Textual's own full repaints on mode
switches, theme changes, resizes, zooms; `STORM_QUEUE_MAX` 30), 0 when the picture stops. Windows
Terminal answers a fixed virtual 10x20 cell however far it is zoomed (120 -> 92 columns, still
10x20) and scales sixel with the font, so there the check is that the size does not change.
