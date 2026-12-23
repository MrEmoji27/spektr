# `android/app/src/main/kotlin/dev/spektr/SpektrScreen.kt`

## rememberChangelog

The changelog, as shipped in the APK's assets.

Read once and remembered: it is a few kilobytes, and re-reading it every
recomposition to draw the same text would be work for nothing.

## reflow

The changelog is wrapped at 100 columns in the file; on screen each of those breaks showed as a
line ending mid-sentence. A line that is not blank, not a heading, bullet or table row, joins
the line before it, unless that one is a heading or blank.

## markdownLine

Just enough Markdown to read a changelog, and no more.

Headings, bullets and `**bold**` are what this document is made of. A real
Markdown renderer would be a dependency and a lot of surface area to display
one file that we also write.

Split on ** and alternate plain/bold; backticks become plain text, since
a monospace run inside a proportional paragraph reads worse than none.

## SpektrScreen

The v2 screen: loading, idle (pick and start), or the grid with chrome.

Mode and theme are pickable now. The chrome is tap-to-toggle over the grid:
the panel is meant to be watched, and a permanent row of controls across a
visualiser is the thing you notice instead of the picture.

One picture for home and capture alike, outside the branch that swaps the controls. It was
inside each screen, so start and stop tore the GL surface down and built a new one (a
fresh context, the glyph atlas again, a black frame) right where the fade should land.
Its brightness is CaptureController.brightness(): 0.35 at home, up on start, down on stop.

Lyric lines in their own script, shaped by the platform over the grid (LyricOverlay).

The controls cross over in a moment instead of swapping in one frame; only the
controls, the picture under them is the one GridView above and never moves.
A glide stop shows home while the picture is still settling, over a slower cross.

## ModeControls

Only with a lyric mode on screen: real-text faces for Lyrics and Lyric Line, the art fonts
for the grid ones (Bootleg, TTY, classic grid lyrics).

## IdleView

The mode draws behind this too (SpektrScreen's GridView), dimmed, before any consent has
been given: home shows the mode you are about to pick instead of describing it by name.
The wordmark sits high, so the mode's own message in the middle stays clear of it; the
controls sit in the bar at the bottom, where a thumb reaches.

Out of the way while a panel is open: the panel covered half of it.

## CaptureView

The grace stop dims the picture (CaptureController.brightness) to the home screen's level,
and the same view goes on at that brightness under the home controls: no cut.

Any touch on the bar starts its clock again; a panel open, or a stop winding down, keeps it up.

A tap anywhere on the picture shows or hides the controls. No ripple
and no indication: the target is the whole visualiser, and a ripple
across it is a flash of grey over the thing being watched.

Bare text, no backing: the name is quiet and the picture shows round it.

Smooth draws the grid's picture; real text has none to smooth.

While it winds down, a second tap ends it now, and the label says so.

How long until the bar hides itself.

## Pickers

A panel on the right, not a bottom sheet.

A bottom sheet reads a fling on its list as a swipe down, so scrolling the mode list closed it.
This one closes only on purpose: the close chip, the back gesture, or a tap on the picture
beside it. Picking keeps it open, so the mode or theme can be judged live behind it.

The panel that loaded dozens of faces to show its tiles is shut: those faces go too,
except the ones chosen (EngineManager.pruneFaces).

opaque: the bar under it showed through

## SettingsPages

Since 2026-11-09: one page at a time, a menu down the left on a panel
wider than 640 dp, tabs along the top below that. It replaced one long list with tabs that only
jumped within it: "about" landed on a nearly black page (a spacer the height of the panel). The
panel is 64% of the screen for settings (Pickers), 42% for the other sheets, and settings draws
its own header.

## SettingsPage

key(page) gives each page its own scroll, so a page opens at its top.

## appVersion

Two versions: the spektr release (the Python package's `__version__`) and the Android app's
own (gradle.properties spektrAndroidVersion, "-debug" on dev builds). "updated" is the install
time; the APK carries no build date.

## AboutPage

Mockup "About, reworked" (2026-11-09). Licences opens LicenceList: fonts/script/LICENSES-OFL.txt,
every bundled OFL font's notice and the licence text.

## ModeGrid

Every mode in tiles, one section per family, opened at the family of the mode in use. Kept bare on
purpose: no search, no tabs, just the families.

Each section's title as a flattened index: one title per section, then its tiles.

Opens at the family of the mode in use; nothing above the grid, nothing that reads the scroll.

Light by its background's luminance; a theme not measured yet counts as dark.

## StageFontList (2026-12-09, replaced StageFontGrid and GoogleFontBrowser)

The real-text font sheet. It is the desktop's card (one search over everything) with each font named in
its own face: a name says more than a sample line. One LazyColumn, in sections: styles
(sub line: the Latin face),
yours (downloaded, "remove ✕" on the row), faces (system), each script's fonts (their own
sample), then free Google Fonts. A free font not fetched yet has no face, so its name shows in
the app's font with "get ↓"; a tap fetches it and uses it. The search matches names, kinds,
scripts and the style's face. TTY lists the monospaced faces and free fonts only (a terminal:
one width a letter). Faces load while the
list is open; `pruneFaces` lets them go when it closes (DisposableEffect).

Top row (2026-12-09): a search button, then the tabs (PanelTabs, no rule: styles, yours,
faces, each script, free). A tab jumps to its section's title (`starts`, the title indexes); the
lit tab follows the scroll. The search button opens the field in the tabs' place, focused, the
keyboard up; the list filters as you type and goes back to the top. Its close button or Back
shuts it and clears it (the field's own clear button is off: two crosses side by side). The card
is 46 % of a wide screen, 440 to 620 dp (590 on the tablet). `FontRow`,
`RowAction` (44 dp tall tap target), `ListHead` are its parts.

The sheet around it is a card when it shows fonts (`Pickers`, `card`): 46 % wide (440-620 dp), 90 %
tall, centred on the right edge, accent border 1.5 dp, title "font  <mode>" centred in the accent.


## FontGrid

The fonts the mode on screen can draw its words in; "default" is the mode's own.

Bootleg, TTY and grid Lyric Line draw in cells, like a terminal: each tile shows the font as the
grid would draw it, in the grid's own monospace face, so the pick is made by eye, not by name.

Bootleg draws a line in another script as real text (lyrics script native): its font here.

DejaVu Sans Mono's advance is 0.602 em; rows sit flush, as on the grid.

## GridFontTile

One grid font: its name, then a small screen of cells with the font's rendering of a word, sized
so the widest row fits. Filled when it is the one in use, like [Tile].

## releases

Splits the changelog into its versions.

Everything before the first `##` is the document's own preamble and belongs
to no release, so it is returned separately rather than folded into the
first one — collapsing the newest version should not hide the explanation
of what the file is.

## ChangelogList

The newest is open and the rest are shut. What people want from a
changelog is what changed *this* time; the older entries are there to
be looked up, not to be scrolled past on the way.

Paragraphs opened by hand, as "release:line"; all start folded.

The file's own heading and its note to developers are left out: the panel says what it is.

"spektr 0.7.0" is "0.7.0"; "Android v0.6.0 — ships in spektr 0.7.0" is "android 0.6.0".

Only when there is a count worth showing: a release
written as plain paragraphs has no `###` headings, and
"0 sections" reads as an empty release rather than as
one that simply is not subdivided.

A paragraph that opens with a bold headline folds to that headline; a tap opens
it. Everything else (headings, bullets, tables) shows as it is.

## ChangelogLine

`##` never reaches here — those are the collapsible release headers,
drawn by ChangelogList itself.

A table row would wrap into nonsense at this width, and the
changelog's tables are all "measurement | number" pairs that
read fine as one line. The |---|---| separator carries nothing.

## SettingsList

Native script: an experiment, Android first (LyricOverlay says how it is drawn).

One control: off, or what it shuffles (picking that turns it on).

Bars keep their width and gutters only appear where there is room
for them, so a high count thins the picture out instead of ruling
dark lines between the bars — which is what a fixed one-column
gutter per band did once counts could be pushed past the screen.

Seven short choices: one joined control, as the other rows.

Motion is how the bars move, not what they measure: the analysis is
upstream of it and identical under both profiles. "glide" is the
centred character: pop on a big hit, swell on a small one, float down.

Log scale: the useful range is multiplicative — 0.5 and 2.0 are the
same size of change in opposite directions — and a linear slider
over 0.15..8 puts everything under 1.0 in the first eighth of it.

## DoctorSection

The first sentence says what it is; the rest is behind "more", so the list reads as a list.

Side by side only where there is room. In portrait the sheet is about
420 dp wide and a row of seven chips took all of it: the explanation got
a column one letter wide and ran down the sheet (2026-11-07). Narrow, the
explanation goes on top and the control under it.
A hairline between rows, so each setting reads as its own thing.

## CellMetrics

Cell geometry: how wide/tall one grid cell is, and how far the glyph has to
be squeezed horizontally to fill it. See where this is built for why the
cell is forced to 2:1 rather than taken as the font gives it.

## MONO_END

Grid font, a fallback for what it does not have, and one cell of tracking.

Two separate problems, both invisible from the Python side.

**Coverage.** DejaVu Sans has braille, the block elements and box drawing —
nearly everything the modes emit — but not halfwidth katakana, and Matrix is
built entirely out of it. A custom Typeface carries no system fallback, so
those cells draw as tofu. Anything DejaVu lacks goes to a MONOSPACE Paint,
which resolves through the platform chain and reaches Noto Sans CJK.

**Advance.** This is what made a dozen modes look broken. The renderer
measures one cell from U+2588 and draws a whole run as a single string —
which only lands on the grid if every glyph advances by exactly one cell,
and in DejaVu almost none of them do. Braille is 0.7324 em against the full
block's 0.7690: every braille glyph in a run lands 4.8% of a cell to the
left of the one before it, so a hundred-cell row finishes five cells adrift
and the picture shears. Every braille mode was affected — Locket, Tunnel,
Dither Storm, Gonio, Valentine — and the block-element modes were not, which
is why Kaleidoscope looked perfect in v1 and hid the bug.

The fix is tracking, not scaling: `letterSpacing` pads each glyph's advance
out to exactly one cell without touching its shape, and Minikin splits that
padding either side, so the glyph also ends up centred in its box. One
drawText per run still, and the run stays on the grid however wide the
glyph is.

## firstSentence

Cached per codepoint: hasGlyph and measureText both allocate a String,
and the alternative is doing that per cell per frame.

One builder for the whole frame rather than one per run.

## run

A run of [n] copies of [glyph], built into the shared scratch.

appendCodePoint would be wrong here even though the glyph is one
codepoint: [Glyph.text] already holds the surrogate pair for the astral
codepoints some modes emit, so appending the string is both correct and
cheaper than re-encoding it.

## glyphFor

Letters go in the monospace face, sized so one fills one cell: in the
squeezed proportional face an i sat in a sea of padding and lyrics
read "I t h  e n  p a a t h a" (2026-11-07, portrait). Braille,
blocks and other scripts keep the main face, whose shapes the modes
were tuned on.

Measured with tracking off, or the measurement includes the tracking
left over from whichever run was drawn last.

## GridView

The Compose renderer. Measures its own cell metrics from the grid font,
reports the resulting cell counts to [EngineManager] (which renders at
exactly that size), and draws each frame run-length-encoded: one rect per
background run, one drawText per foreground run — the same idea
make_strips uses on desktop, reimplemented against the wire format.

Glyph size derives from the view height and the chosen row count; the
cell metrics are the measured glyph box. U+2588 (full block) is
measured: it is the widest glyph the modes emit, so nothing ever
overflows a cell.
Auto: as many rows as the screen holds at the tablet's row height for this orientation;
a rotation is a new view size, so the count follows the way the screen is held.

The cell is forced to 2:1, and the glyphs are squeezed to fit it.

Every mode in the engine assumes a terminal cell: about twice as
tall as it is wide. That assumption is load-bearing — it is why
Radial's rings are round, why Fireworks' bursts are spherical,
and why the modes that halve a vertical velocity or a dx do so.
DejaVu Sans in a Compose line box is 1.57:1, not 2:1, so every
one of those corrections was over-correcting by 27%: bursts came
out two and a half times wider than tall, and a rocket climbing
a given number of dot rows rose 21% less far up the screen than
the mode intended.

Squeezing horizontally rather than padding vertically, because a
block element has to keep tiling: U+2588 fills its advance box,
so scaling the box scales the fill and solid areas stay solid.
Adding leading instead would put a gap between every row.

One Paint for the whole grid, not a TextStyle per run.

The first version called Compose's drawText once per run with a freshly
built TextStyle. Every one of those is a full text layout — measure and
shape — and the new style object each time meant nothing could be cached
between them. On the tablet that was 93 ms a frame at the 50th
percentile against a 33 ms target, with the GPU idle at 5 ms: all of it
was text layout on the CPU.

A grid renderer does not need layout. Every cell is one glyph in a known
box, so this is a direct Skia draw with a reusable Paint — set the
colour, draw the run, move on.

MONOSPACE rather than a second bundled font: it resolves through the
platform's fallback chain, which reaches Noto Sans CJK, so the app
does not carry a CJK font to draw forty-five katakana.

Monospace letters, scaled so the advance is exactly one cell: no
padding, so text reads as it does in a terminal.

One bitmap and one pixel buffer for the whole session, resized only when
the field's shape changes. Allocating a 470x270 Bitmap per frame at 30
fps is 130k ints of garbage a frame, and the collector notices.

Held explicitly: GLSurfaceView exposes setRenderer but no getter, so
the update path talks to this instance directly.

The surface size the scene view was last scaled for. Held so the clamp
is applied once per layout rather than on every recomposition — a
setFixedSize call tears the surface down and builds it again.

The scene branch is the port's exclusive: when a scene is selected,
Python ships parameters rather than a picture and a fragment shader
draws the frame. The frame itself is the switch — no separate view
toggle exists.

Asked for rather than inherited: the default chooser
takes 565 colour, and a scene shaded through a
64-entry ramp bands visibly at five bits of blue.
No depth buffer — a raymarcher sorts along its own
ray and never needs one.

Render below native and let the display scale up. A
raymarcher is fill-bound and this panel is four
megapixels — the whole frame is one shader, so the cost
is exactly the pixel count.

Applied here rather than at construction because the
view has not been measured when the factory runs: doing
it there read zeroes, skipped the clamp, and rendered
every frame at full resolution.

The GPU path: one textured draw per frame, see GridRenderer.

Frames go from the render thread to the GL view directly (EngineManager.frameSink);
composition only carries what the frame is drawn with: palette, cell, glow. Brightness
the renderer reads itself, each frame.

The first frame, and redraws for a new palette or glow while the engine is
between frames; after that the sink delivers. Redraw what is on screen, not
`frame`: lastFrame only changes with the kind of frame, so it can be minutes
old, and drawing it flashed an old picture on every recomposition.

The captured frame, not a fresh read: the draw lambda runs after
recomposition, and re-reading lastFrame there could hand the
glyph path a planes == 5 frame whose codes array is empty —
which is exactly the crash this once produced.

Every frame recomposes this path (no frame sink here), so the brightness read in
composition follows the start and stop fades.

## FieldBlitter

Draws a field frame as one filtered bitmap.

The picture arrives at whatever resolution the mode's own geometry has —
for Chladni's half-blocks that is two rows per cell, and rendered at 4x the
grid it is 472x272 — and is stretched to the view. Bilinear, deliberately:
the nodal lines of a Chladni figure are smooth curves, and the whole
complaint about the glyph renderer was that it drew them as staircases.

256 entries so the byte index needs no bounds check per pixel,
with everything past the ramp — FIELD_EMPTY included — reading
as the background.

A float-field frame carries no glyphs at all; it belongs to the GL
branch. Guarded here too, so a stale hand-off can never index an
empty codes array.

Background plane first, run-length over same-coloured cells per row.

Only when there is one. A two-plane mode has no per-cell background, so
every rect this pass drew was the surface's own colour painted over
itself — one wasted rect per row, every frame, for nothing visible.

Foreground plane: runs of same glyph + same colour, one drawText each.

Tracking is set per run, not once: two codepoints sharing a
Paint want different padding, and whichever ran last would
otherwise decide it.

The run is one glyph repeated. A run of one — much the commonest
case on a mode with fine detail, where a whole row can be
hundreds of one-cell runs — draws the cached string directly;
building a StringBuilder to hold a single character was
thousands of allocations a frame for nothing.

## `AccessNote` (2026-11-15)

A Compose `Dialog`, 380 dp at most, in the theme's own colours. Three short paragraphs: what is
read, what is sent and to whom, where to turn it off. One button. Drawn from `SpektrScreen` after
the intro, so it never sits on the start screen. The site list must match `lyrics.py`: if a
source is added or dropped there, change the text here and in android/README.md.

## The font sheet (2026-11-24)

`FontGrid` asks `EngineManager.fontKind`, says the kind in a line at the top (`FontKindNote`) and
shows `StageFontList` (real text) or `GridFontGrid` (grid letters, plus Bootleg's real type).

## The screensaver (2026-11-25)

`IdleView` rests: `REST_AFTER_MS` (20 s) after the last press, with `EngineManager.screensaver`
on and no sheet open, `resting` turns on. The wordmark column and the lyric hint fade out by a
`graphicsLayer` alpha (1.2 s; they stay composed, so the name's launch flicker is not replayed),
the deck leaves through its `AnimatedVisibility`, and `CaptureController.homeRest(true)` raises
the picture. A pointer watcher on the whole view, Initial pass, counts every press (`poke`) and
restarts the timer; while resting it consumes the press, so the touch that wakes home presses
nothing under it. `keepScreenOn` is `capturing || screensaver` (it was `capturing` only, so the
tablet slept on home). Leaving the view calls `homeRest(false)`, a no-op once a capture owns the
brightness.

## Media buttons in the deck (2026-12-09)

`ModeControls` puts `MediaStepper` right after the mode stepper when `NowPlaying.canControl`:
at home and while capturing alike. No player, no buttons, and the deck is as before.

## The panel swallows taps without being a button

Taps on a panel must not reach the scrim behind it. That was an empty `clickable`, which made the panel one
button with all its text as the name. `detectTapGestures { }` eats the tap and says nothing.

## `CaptureTrouble`, and the words about flashing

`CaptureTrouble` is one line over the deck, a live region, from `EngineManager.captureNote`; pressing start clears it.
A refused microphone used to set `error`, which replaces the whole screen and cannot be left.
`FLASHING_MODES` is on the about page only. A dialog on the first home screen lay over the start animation and
the hero text, and came back until it was answered.
