# `android/app/src/main/kotlin/dev/spektr/ThemeEditor.kt`

## ThemeEditor

The theme editor, made for a touch screen: the desktop's editor (settings, theme editor) nudges
HSL a key press at a time; here each colour is a chip and three sliders, and the picture behind
follows as you drag.

A theme is six colours: the ramp's low, mid and high, the accent, and the background and text,
which follow from the ramp (palette.derive_bg / derive_fg) until "set background and text"
unlocks them. The engine holds the colours ([EngineManager.previewTheme]), so the picture is
drawn by the same code as a saved theme; while you edit, it also says which theme yours looks
like ([EngineManager.lookAlike]), true black taken into account, because two themes that look
the same on the screen are one theme with two names.

preview and look-alike at once, not on the first drag

Leaving any way but save (cancel, the sheet's ✕, back) puts the theme on screen back.

The theme as it stands: low to high, the way the picture climbs it.

Which colour the sliders move: one joined control, each choice with its swatch.

A switch, not a chip: the background and text either follow the colours or are picked here.

A note, not a heading: it is advice about the colours, quiet beside them.

Save is the theme's accent, the one strong button; the rest quiet, delete last.

deleting switches theme itself

