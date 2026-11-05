# `ui/tips.py`: tips in the footer

The user asked for occasional suggestions, on by default, switched in settings (2026-11-05). The
first version was a two-row amber LED board over the foot of the picture; the user found it big,
annoying and out of the design, and wanted it subtle. So now:

- `TipBoard`: one row on the `banners` layer, docked at the bottom, placed by `app._tip_spot` in
  the footer's empty right end: from three cells past the last `FooterKey` to the footer's edge,
  `MIN_WIDTH`..`MAX_WIDTH` cells. Its background is the footer's; the text is the footer's own
  text colour moved `MUTE` toward the background, and fades the rest of the way over `EDGE` cells
  at each end of the window (`line`). It drifts at `SPEED` cells a second.
- No footer (chrome hidden) or too little room (an 80-column window): no tip. A tip never covers
  the picture.
- `app._maybe_tip` (every 2 s): only with tips on, no panel open, not in barebones, after
  `FIRST_AFTER_S`, then a random `GAP_S` between tips.
- `TipPicker`: a tip only while it is worth saying (each has a test on the app), each once before
  any comes round again. A test that raises counts as no.
