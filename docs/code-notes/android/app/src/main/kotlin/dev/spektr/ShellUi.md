# `android/app/src/main/kotlin/dev/spektr/ShellUi.kt`

## ChipKind

The shell's own look, one place (2026-11-08, mockup D: "same look, polished" + "cinematic").

Chips stay text chips, in the theme's own colours, but grow a little: 44 dp tall (a thumb),
12 dp corners, a faint fill, an icon beside the word. The controls live in one floating bar at
the bottom of the screen, not across the top: a thumb reaches the bottom, and the picture keeps
its head. Panels float in from the right with the same corners and the same chips inside.

## ChoiceRow

Several choices as one control: a single rounded box, the picked one filled, the rest quiet. The
chips inside are ordinary [Chip]s; they read [LocalChoiceGroup] and drop their own borders.

## Chip

One control. [label] may be empty for an icon alone (then [description] names it for TalkBack).
[emphasis] is the old two-state call and maps to [ChipKind.Filled].

## ControlBar

The deck: "flat" is one surface with bare controls on it; "boxed" gives each control its own box.

## HERO_NAMES

The home screen's "spektr": the theme's own ramp across the letters, from its middle up to its
accent, so the word changes with the theme like everything else; and a glow behind it, two
blurred copies of the word, breathing in and out every few seconds. Blur needs Android 12;
older phones get the word without the glow.

## heroLatin

"spektr" in Orbitron at weight 800 (a variable font, 400 to 900; OFL, bundled with the script
 fonts). DejaVu Sans Bold until 2026-11-09, if Orbitron cannot be read.

## HeroWordmark

A tap swaps the name between spektr and the song's language, when the song has one.

The launch flicker (2026-11-25): once a process, when the intro hands over (`heroIntroDone`, set
by SpektrScreen's StartScreen `onDone`), the name strikes like a neon sign. Until then it waits
dark under the intro. `heroBands` cuts the name into its characters as the script counts them
(ICU grapheme clusters, placed by their real boxes, so Arabic and the Indic conjuncts split
cleanly), and each band is dimmed on its own with a DstIn rect: `heroFlickerLevel` gives each
character a turn in a fixed shuffle, a blip, dark, a dim try, dark, on, about 150 to 200 ms a
step; then the middle character buzzes, the word dips once, and it holds. About 3.5 s. The bloom
draws the same ink, so it flickers with the letters. Back from a capture it does not play again.
Debug: `--es herolang ja` shows the name in that language from launch (any HERO_NAMES key).

The morph: a soft edge sweeps left to right; behind it the new name, ahead of it the old.
No line marks the edge: the two names simply give way to each other across it.

The lava's clock, read only while drawing: the letters redraw, nothing recomposes. Loud
music runs it faster.

The new name, kept left of the edge, fading out across the feather.

The old name, kept right of it.

The lava, on the letters only: soft blobs of the theme's colours drift through the
strokes, swelling on a hit.

The name's slot eases from the old name's size to the new one's: snapped, the line below
jumped when a taller script left. The drawing itself is bigger and spills out centred.

The bloom: the same lit letters, blurred. Quiet, it breathes; with music it follows the
loudness, brighter and wider, and flares on each hit.

### Three intros, three idles (2026-12-09)

`heroIntroKind` is picked once a process from `HERO_INTROS`: "flicker", "streak", "bars". Debug
builds pin one with `--es herointro streak` (MainActivity). The same `flickMs` clock runs all
three; each is done by HERO_FLICKER_MAX_MS. After it, each has its own idle: the lava only follows
the flicker.

- **streak**, for a name with a stroke table (`HERO_STROKES`: s p e k t r in Orbitron 800): the
  N of a splash the maker drew for another project, ported. Each letter's strokes are centrelines in shares of the glyph's ink box,
  run in writing order with one pen easing (`PEN`). Nine ribbons (`HERO_LANES`, seeded, in the
  ramp's top colours) race along each stroke clipped to the real outline, a glint ahead of each;
  the ink (`traceInk`, a thick stroke clipped to the glyph) closes in behind; a spark rides the
  head; the plain glyph fades in as the letter ends (the seal), so a stroke the table misses
  never leaves a hole. The outline comes from `Paint.getTextPath` with the Orbitron face
  (`heroLatinFace`) at the pen positions Compose laid out: Compose's `getPathForRange` is the
  selection box, not the letter. The table was fitted by drawing it over the glyphs at 300 px:
  every pixel of ink lies under a mask 1.35 stems wide. A new hero font needs a new table.
  Idle (`traceIdle`): every 7 s a soft light runs one letter's strokes again.
  A name with no table (another script) gets the old column streak (`streakMask`, `streakLight`)
  and a faint beam now and then (`streakIdle`).
- **bars**: the word is a spectrum of thin columns that bounce (`barLevel`), then lock left to
  right (`barLock`), each locked column showing its slice of the letters; faint bars and bright
  caps fade as they lock. Idle (`barsIdle`): every 7 s a wave drops black LED cells, whole square
  cells a column wide, through the columns to a depth new each pass, and they climb back. Black cells,
  no lit edge, nothing drawn outside the word.
- The light everywhere is the ramp's brightest colour, never white.

## Modifier

Measured as big as it likes, laid out as taking no room, drawn centred on its slot: a glow
 spreads past the word without pushing what is under it.

Where each tab sits along the row, so the lit one can be scrolled into view.

## PanelTabs

A panel's section tabs: one joined row that scrolls sideways when it does not fit, the tab in view
filled. [extra] goes after the row (a "+ new" chip, say).


## SearchField, PanelTabs options (2026-12-09)

`SearchField` takes `edge` (a border colour; the font card uses the accent), `focus` (a
FocusRequester, so a search opened by a button gets the keyboard at once) and `clearable` (off
where a close button sits beside it). `PanelTabs` takes `rule = false` when its row carries other
things and the caller draws the line under the whole row.

## MediaStepper (2026-12-09)

The player's previous, play or pause, next, in a 44 dp pill drawn like `ModeStepper`'s, so the
deck reads as two steppers: modes, then songs. Icons `SkipBack`, `SkipAhead`, `Pause` (filled,
like `Play`). In the deck, not in a pill under the title.

## Right to left (2026-12-10)

`heroRtl(name)`: true when a letter of the name is of a right-to-left script. It replaced
`getParagraphDirection(0)` on the measured layout, which came back left to right for the Arabic
name, so the streak lit from its last letter. The bars lock in reading order too: `barLock(c, cols,
rtl)` counts columns from the right. Checked by recording all three arrivals on the tablet in
Japanese, Hindi and Arabic (debug `--es herolang`, `--es herointro`).

## The streak for every script (2026-12-10)

`heroOutlineLetters(text, layout, fontPx, bands, rtl)`: for a name with no stroke table. It takes
the whole name's outline (`Paint.getTextPath` with the face `heroName` kept in `heroLocalFaces`,
at the layout's line left and baseline), walks its contours (`PathMeasure`), gives each to the
letter band (`heroBands`) its centre sits in, and orders letters by reading order. Each contour is
sampled into a `HeroStroke` (a point every 0.03 font sizes; width 2.4 x the letter's stroke
thickness, 2 x area / perimeter by the shoelace, held to 0.12..0.6 font sizes, so the ink
centred on the edge reaches right across the stroke and the letter never shows hollow; contours of a
letter starting 0.3 s apart in share, longer ones longer). The existing `traceInk`, `traceLight`
and `traceIdle` draw them unchanged: ribbons round the outline inside the glyph, the ink behind,
the glyph sealing at the end. The plain beam (`streakMask`, `streakLight`, `streakIdle`) is left
for a name whose face is unknown.

## `StepRepeat`

The deck is centred and as wide as its chips. The font chip is there on some lyric modes only, so stepping from
TTY to Lyric Gonio moves "next mode" 45 dp, and a second tap in the same place opened the theme sheet. Pinning
the deck's left end cured it and left the deck off centre, which looks like a mistake. So the deck moves, and the tap
is read for what it means: a press within 24 dp of the last step, less than 0.9 s after it, is that step again.
`repeatSteps` sees it before the chips do and keeps it from them.

## What a screen reader hears

`Chip` in a `ChoiceRow` is a radio button, picked or not; with `on` it is a switch; `step` marks the chips that
only move a value (earlier, later). `Toggle` is a switch. The tiles, the font rows and the settings pages carry
their state the same way. Colour and weight alone said it before.
