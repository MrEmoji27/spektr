# `spektr_audio/render/stage.py`

The desktop twin of Android's `LyricStage.kt` (2026-11-30). The terminal's lyrics lacked what the
tablet's had; now they match.

The engine half was already there. A lyric mode handed `Ctx.stage` fills a sheet
(`modes/lyrics.py` `stage_sheet`) and leaves the words out of the grid. Here the sheet becomes
pixels. `Stage` keeps what moves between frames: scroll, rise, pop, paused drift. `Canvas` is an
indexed picture, 8 shades of up to 31 colours, so it goes straight to sixel (`sixel.indexed`).
The widget's compare with the last picture looks up colours only on rows of cells that hold ink
(2026-12-21).

The numbers (scroll ease, anchor, pop time, ranks) are the Kotlin ones. Change both.

Text is shaped by Windows (`textraster.py`). No dependency. A row is one mask; the sweep cuts it
at the width of the sung letters, from the right for right-to-left lines.

The widget sends only the rows of cells that changed (`_paint_stage`). A still line costs nothing.
Measured at 190x48, 10x20 cells: draw 1 ms (Lyric Line 8-12), changed rows encoded in 2-25 ms.

Styles (2026-12-01): `styled()` asks `fontstyles` for the line's face and takes it only if it has
every letter. A new song or style lays everything out again.

TTY's face (2026-12-01): Press Start 2P. Shipped in
`spektr_audio/fonts` (SIL OFL), loaded for this process only. It has no Indian, Arabic or Japanese
letters, so such a line is typed in Consolas (`tty_face`). The tablet still types in its system
monospace until the font system is redone.

First live look (2026-12-01): the romanised line showed with **second line** off, because
the sheet always carries it for the tablet, which filters it itself (`_stage_words`). And an open
settings panel covered the right end of the words (`_stage_width`).

Second live look (same night). The halo round the sung word and round a chorus is gone: "weird
glow". They brighten instead (`_lift`), which also costs nothing; the halo was a blur of the whole
big line every frame. A new big line is sized from one reference measure (`_fit`), not a fresh
measure at every size tried. Picking a **lyric line font** switches lyric style to terminal, or it
changed nothing on screen. The app froze once while fonts were being changed; not reproduced
headless.

Review (same night): a leaving line faded along the ramp, whose low end is still a colour, so on a
light or rainbow theme the old words sat on top of the new. Both now fade through the background
(`_mix`). Rainbow stood still: the words took the painter's table; they now turn the ramp as the
tablet does (`_stage_turn`).

**The spectrum backdrop (2026-12-01).** The real text is one picture over the whole mode, so the
grid's bars under Lyric Line were never seen: the setting did nothing. `draw_line` now puts
`backdrop`, `bands` and `pulse` in the sheet and `Stage._backdrop` lays the same bars into the
canvas before the words: one every 2 or 3 cells, floor up, the ramp's dim end (through
`_rgb`, so the rainbow turns), at a quarter strength like the grid's `░`. The tablet ignores the
new keys: its grid still draws the bars under its own stage.

TTY keeps its terminal (2026-12-01). The first cut painted the picture over the whole screen and
lost the prompt, title and foot the tablet keeps. Now only the band's rows are pixels; the rows
round it go out as text (`_paint_stage(grid=...)`). With a note up, or before the first line, the
sheet is not used at all and the grid draws everything (`_stage_takes`).

**Word pop "jump": built 2026-12-01, taken out 2026-12-08.** It cut the reached word out of its
line and drew it raised, and a kick swelled the line by 3.5 %. On the desktop it read as the whole
line jumping, worse than the tablet's, so it went: `_block` lost `jump` and `swell`,
`Canvas.clear` and `KICK_SWELL` went with them, `config.WORD_POPS` is glow and off, and a saved
"jump" clamps to glow. The tablet keeps its own (LyricStage.kt). Glow: the word's sung part burns
brighter in place, eased (1-t)^2 over `POP_S` = 0.32 s.

Not matched on purpose: the tablet still draws a halo round the sung words (taken off here,
user 2026-12-01); the tablet's per-mode Google fonts (the agreed plan, docs font system: the
tablet gets the named styles on top and keeps its fonts below).

## The big line stays on the canvas (2026-12-08)

`_fit` measured rows by the font's line box. Indian vowel signs and kana reach past it, so at big
sizes in a short canvas (Bootleg's box) the ink ran off the top and the bottom. Now `_ink` finds
where the ink really goes, `_fit` shrinks until it fits, and `_line` centres the ink, not the box.
The reading under the line was sized at least `0.7 * ch`, with `ch` already scaled by the lyric
size: 28 px under a 12 px line at huge. Now it is at most 60 % of the line; the line refits to
leave room for it, and when nothing fits the reading goes.

`sung_clusters` (2026-12-08): progress is in cells for all but Indian scripts and Arabic; the
clusters are counted by their widths, cached on the block as `_widths`. Android's LyricStage.kt
still counts clusters (left as it is for now).

## Kind "items" (2026-12-08)

A mode lays out lines in the grid's cells; `_items` draws each in its box: one row of text, as big
as the box holds (shrunk to its width, then to its ink), centred by ink, `lo`/`hi` levels, `lo`
None hides what is not sung yet, `cursor` a block after the shown part. TTY uses it. The widget
paints only the boxes' cells (`_paint_stage`, the `outside` mask) and writes the grid round them.

`_fit` also grows now: a face whose letters sit small in a tall line (Microsoft Himalaya for
Tibetan) grows up to 2x while it fits the width and its row count.


## The list stays under the song's name (2026-12-09)

`_list` draws a line when any of it is inside ``first..last``, so a line scrolling out the top was
drawn whole and its upper part ran into the song's name. After the list, every row above ``first`` is
blanked; `_head` draws the name after.
tests/test_text_stage.py ``test_the_list_never_reaches_into_the_song_name``.


## The coming line is sized ahead (2026-12-22)

`_fit` tries sizes and draws masks to find the biggest that fits: up to 90 ms, and it ran in the picture
a line started in. `_fitting` is the same work as a generator; `_ahead` runs it for `AHEAD_S` (4 ms) a
picture while the line before is up, and `_fit` finishes whatever is left. No thread: GDI has one drawing
handle here. One big mask is one piece and can pass 4 ms. Of 69 line starts, 19 took over 33 ms before, 1
after (190x50 cells of 10x20).

Most of a big mask was numpy, not Windows: `textraster._draw` averaged with `reshape(...).sum(axis=(1, 3))`,
60 ms on 4000 x 700. Adding the slices gives the same pixels in a few.
