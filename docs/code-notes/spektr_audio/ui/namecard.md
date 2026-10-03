# `spektr_audio/ui/namecard.py`

The banner picture when the mode cannot be drawn small: the mode's name in a block font,
moving in a way that belongs to that mode alone. Called from `Banner.render` (see
`ui/banner.md`). Pure: numbers in, rich `Text` rows out, no state.

## The plan

`plan()` gives every registered mode an `(effect, variant)`. No two modes share both, so no
two cards move alike. Built once per mode list (`_plan`, cached on the list).

- `PICK` names the effect for modes with an obvious one: Maelstrom whirls, Snow snows,
  Tetris drops its letters in, ECG gets a heartbeat line, JP LED Wall lights pads, Boot types.
- The rest take an effect from their group's `PREFER` list, the least used one first, so
  the 21 effects spread out (3 to 6 modes each) instead of piling onto one.
- The variant counts how many modes took that effect before. It turns the direction
  (`dir`), the speed (`speed`), the spatial frequency (`k`), the colour axis (across,
  down, diagonal) and the font rotation, so two whirls never look the same.
- A plugin added later is not in the cached plan; `look_of` hashes its name instead.

## The letters

`_art(text, max_h, max_w, start)` tries the readable block fonts (`FONT_ORDER`: RubiFont,
Pagga, Elite, ANSI Compact), rotated by the variant, then the thin ones (`FONT_SPARE`), and
takes the first that fits. Nothing fits: the name spaced out in capitals on one row. Effects
that need room to move (`ROOMY`: bob, snow, drop, fire, scope, beat) ask for two spare rows
when the picture has five or more. The thin box-line fonts were first in the list and read
badly on a real screen; block fonts first fixed it (checked on rendered PNGs).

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
