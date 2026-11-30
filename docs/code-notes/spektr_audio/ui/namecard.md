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
- **Fonts (2026-12-01):** `MODE_FONTS` names one font per mode, picked by hand to suit it.
  Rules, each held by a test in `tests/test_banner.py`:
  - Every mode's name fits its font at the full card, 7 rows by 50 columns. A font that did
    not fit fell back silently to the first one in `fonts.FONTS` that did, so many modes ended
    up in the same face. That was the "fonts repeat" bug.
  - No two modes share a font, unless both are in one of the `FAMILIES` (variations of one
    mode: the Chladni six, the Kaleidoscopes, the Dithers, the (o) twins, the lyric modes...).
    `FONT_TWINS` lists font files that draw the same letters; they count as one font.
  - Inside a family each member has its own effect, so they still tell apart.
  - A roomy effect never gets a font over 5 rows.
  The maker's own picks are kept where they fit; the few that do
  not fit (DOS Rebel, Epic, Broadway, Fire Font-k) or are not shipped got the nearest one.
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
