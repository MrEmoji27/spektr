# `spektr_audio/render/stage.py`

The desktop twin of Android's `LyricStage.kt` (2026-11-30). The user: the terminal's lyrics lacked
what the tablet's had; make it one to one.

The engine half was already there. A lyric mode handed `Ctx.stage` fills a sheet
(`modes/lyrics.py` `stage_sheet`) and leaves the words out of the grid. Here the sheet becomes
pixels. `Stage` keeps what moves between frames: scroll, rise, pop, paused drift. `Canvas` is an
indexed picture, 8 shades of up to 31 colours, so it goes straight to sixel (`sixel.indexed`).

The numbers (scroll ease, anchor, pop time, ranks) are the Kotlin ones. Change both.

Text is shaped by Windows (`textraster.py`). No dependency. A row is one mask; the sweep cuts it
at the width of the sung letters, from the right for right-to-left lines.

The widget sends only the rows of cells that changed (`_paint_stage`). A still line costs nothing.
Measured at 190x48, 10x20 cells: draw 1 ms (Lyric Line 8-12), changed rows encoded in 2-25 ms.

Not matched yet: the tablet's per-mode font picker, word pop "jump" and its kick swell.
