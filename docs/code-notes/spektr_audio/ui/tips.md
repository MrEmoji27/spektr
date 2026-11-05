# `ui/tips.py`: the LED board of tips

The user asked for it (2026-11-05): an occasional suggestion, "try this, keep this on", drawn like
the moving LED signs of 80s and 90s shop windows, on by default, switched in settings.

- `TipBoard`: two rows on the overlay layer, docked at the foot, lifted one row when the footer
  shows (`app._maybe_tip` sets the offset). Each LED is a braille dot, 8 tall; letters are
  Lyric Line's 3x5 `_GLYPHS` on dot rows 1..5. Unlit cells are a dim `⣿`, lit dots amber. The text
  enters at the right and leaves at the left at `SPEED` LEDs a second, then the board hides.
- `app._maybe_tip` (every 2 s): only with tips on, no panel open, not in barebones, and after
  `FIRST_AFTER_S` then a random `GAP_S` between tips.
- `TipPicker`: a tip is said only while it is worth saying (each has a test on the app: "try the
  glow" only while it is off in a terminal that has one), and each once before any comes round
  again. A test that raises counts as no.
- Every tip must be drawable in the LED font (a test checks): no `+`, `=`, `;` or lower-case-only
  symbols.
