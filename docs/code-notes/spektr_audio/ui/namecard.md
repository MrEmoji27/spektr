# `spektr_audio/ui/namecard.py`

The banner picture when the mode cannot be drawn small: the mode's name in a block font,
moving in a way that belongs to that mode alone. Called from `Banner.render` (see
`ui/banner.md`). Pure: numbers in, rich `Text` rows out, no state.

## The plan

`plan()` gives every registered mode an `(effect, variant, font)`. No two modes share the
same (effect, variant) pair, and font assignment uses semantic grouping. Built once per mode
list (`_plan`, cached on the list).

- `PICK` names the effect for every mode: Maelstrom whirls, Snow snows,
  Tetris drops its letters in, ECG gets a heartbeat line, JP LED Wall lights pads, Boot types.
- A mode not in `PICK` (a new one) takes an effect from its group's `PREFER` list, the least used one first, so
  the 21 effects spread out (3 to 6 modes each) instead of piling onto one.
- The variant counts how many modes took that effect before. It turns the direction
  (`dir`), the speed (`speed`), the spatial frequency (`k`), the colour axis (across,
  down, diagonal) and the font rotation, so two whirls never look the same.
- **Fonts (2026-12-01, second pass).** One look for every card, the user's pick from rendered
  previews: pixel blocks. `CARD_FONTS` = RubiFont, then miniwi (the same quarter-block letters,
  smaller) for a name too long for it; `font_of(name)` is the first that fits 7 x 50 (80 names
  RubiFont, 25 miniwi). A family's members share it and tell apart by their effects (`FAMILIES`,
  each member its own effect). The first pass that day, a hand-picked font per mode from 370
  FIGlet faces, was called hideous: looks go by the user's eye, not by fit rules.
- A plugin added later is not in the cached plan; `look_of` hashes its name instead.

## The letters

`_art(text, max_h, max_w, start)` looks up the font from MODE_FONTS (it may be in `fonts.BANNER_FONTS`
or `fonts.FONTS`; before 2026-12-01 a font from `FONTS` was skipped) and renders the text in it.
If the font cannot draw a character (e.g., a digit), or if the result doesn't fit, fallback
is pixel letters. Effects that need room to move (`ROOMY`: bob, snow, drop, fire, scope, beat)
ask for two spare rows when the picture has five or more. The text is first checked against
what the chosen font can spell (`fonts.prepare`); if it cannot spell the full name, pixel is
used as a fallback.

` (o)` is dropped from the name; the bottom border still says which variant it is.

## The effects

Each takes the namespace `g` (grid, mask, letter owner per column, time, audio, variant
knobs) and returns `(chars, level, kind)`: kind 0 blank, 1 drawn in the theme ramp at
`level`, 2 drawn in a faint card colour (`paper` mixed halfway to the ramp's middle).

whirl (spiral arms over the letters), meter (letters filled from the floor by the bands),
bob (columns ride a sine), scope (the waveform through the name), sparkle, rain (drops
light the letters they pass), glitch (rows tear on the beat), scan (a CRT line), shine (a
diagonal glint), ripple (rings from the centre), assemble (letters fly in, hold, scatter),
type (typed with a cursor), marquee (scrolls), fire (heat rising, flames above the tops),
dissolve (ordered dither in and out), strobe (solid on the beat), stars (a drifting
starfield behind), snow (flakes, white caps on the letter tops), drop (letters fall in one
by one, flash, clear), pads (pad shapes stepped on 16ths), beat (an ECG trace sweeping under).

Every effect moves on time alone, so a card is alive in silence; the music adds to it.

## Cost

About 0.4 ms a frame at 50 x 5 (median over all 88 modes, p95 0.55 ms). The first call for a
font reads it from disk; `fonts.render` caches the art.

## Readable first (2026-12-03)

User: "names to be readable and unique animations". Measured first (each effect, 3 s, the share
of the name's letter cells shown as their own glyph and lit): eleven effects broke the name. pads
lit letters as pads; marquee scrolled the word off; meter and dissolve dimmed or hid parts; strobe
turned letters to blocks; type, drop and assemble looped their entrance every few seconds; glitch
tore and noised the letters; bob bent them per column; scan dimmed rows to 0.25.

Now: every effect keeps each letter's glyph and lights it at READ_FLOOR (0.45) or more, after an
entrance played once from the banner's birth (TYPE_S, DROP_S, ASSEMBLE_S). Motion goes to the
light on the letters and to the cells round the word (`_outside`): inside the word's box there is
nothing but letters, so rain, stars, lines and dots pass behind it. bob moves whole letters a row
at most; glitch tears for a tenth of a second on a beat; strobe flashes the letters and an outline;
marquee runs bulbs round a frame. Test: `test_every_name_card_effect_keeps_the_name_readable`.

Names are drawn in capitals (`_shown_name`): miniwi's small mixed-case letters (Twin Storms,
Crosscurrent) were hard to read; in capitals all the long names fit (44 wide at most).

Two modes on one effect differed only in speed and direction. The variant now also picks the dot
glyph (DECO), the scan line (SCAN), and a shine's slant, width and second beam. Every DECO glyph
is in Cascadia Mono, so no font fallback is needed.
