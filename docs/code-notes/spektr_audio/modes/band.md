# `spektr_audio/modes/band.py`

Written for this project (2026-10-04). The user: "create a new mode that can visualize the new onset
detector spektr has, so each kick, snare or whatever can be visually shown, kinda like a mini band".

**Band**, in the scenes after Keys, desktop only (`modes.DESKTOP_ONLY`). Two parts:

- **The stage**, the top two thirds, in braille dots. A drum kit in the middle: the kick drum (a ring
  with a beater spot) swells 8% and throws a ring outward on a kick; the snare (a flat ring on a stand)
  lights and throws four stick sparks on a snare; the hi-hat (two flat rings on a stand) snaps shut on a
  hat and eases open over 0.12 s (`hat_gap`); the crash (a tilted line) flares on the first beat of a
  bar in a groove or a peak, and on the drop; a rack tom glows a little with the kick. Every drum fades
  over `FLASH_S` (0.16 s). On the left, twelve keys (`KEYS`, one a pitch class, the black ones shorter)
  lit by `ctx.chroma`, so the keys show the notes. On the right a bass amp whose speaker pumps with the
  bottom 12% of the spectrum, with a level line along its top.
- **The lanes**, the bottom third, in text: KICK, SNARE and HAT, a `●` for every hit the detector named,
  scrolling left over the last `WINDOW_BEATS` (8) beats, with a faint `┊` on every beat and a dot row
  between. A fresh hit is brighter for 0.3 s.

What counts as which drum is `conductor.conduct`: the analyser's drum guess, an unnamed hit counted as a
kick. Under 40 x 12 it draws nothing. Kick drum radius is the smaller of a quarter of the stage's dot
rows and 7.5% of its dot columns, and everything on the stage is placed from it.
