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

The music playing, while this name is on screen (HeroPulse).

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

## Modifier

Measured as big as it likes, laid out as taking no room, drawn centred on its slot: a glow
 spreads past the word without pushing what is under it.

Where each tab sits along the row, so the lit one can be scrolled into view.

## PanelTabs

A panel's section tabs: one joined row that scrolls sideways when it does not fit, the tab in view
filled. [extra] goes after the row (a "+ new" chip, say).

