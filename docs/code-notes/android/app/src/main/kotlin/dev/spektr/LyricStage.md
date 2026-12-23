# `android/app/src/main/kotlin/dev/spektr/LyricStage.kt`

## StageSheet

One frame of the words, as the engine sent it (spektr_android.Engine.lyric_stage). Immutable: the
render thread makes a new one each frame and [LyricStage] reads whichever is newest.

## band

TTY: the words' band between the terminal's prompt and its foot, top and bottom as shares
 of the height; null for the other kinds.

## parse

s1: no kick, repeats or readings; s2 adds them; s3 adds the band before the lines;
s4 adds the line the list scrolls to, after the band (`lyrics.scroll_index`, 0.3 s early).

## drawLineAlone

One line of [l] drawn alone, none of its neighbours' marks: the visible text as one run, in
 the layout's paint. Used to put a line's unsung letters back after a lit pass reached into it.

The first letter's edge: its left in a left-to-right line, its right in a right-to-left one.

## LyricStage

Lyrics and Lyric Line drawn as real text, not grid cells.

The grid draws a line as one code point a cell, in one size, and moves a whole row at a time.
Here the platform's text stack does it: every script shaped by the system's Noto fonts, right to
left where the script is, sizes free, and the list glides up at the display's own rate between
the engine's frames. The engine still decides what is shown (which line, how far it is sung, the
brightness from the beat); this view only lays it out and moves it.

- "list" (Lyrics): the lines in a column, the one being sung at 40% down the screen, bright and
  swept; the rest dimmer with distance. A new line glides the column up (the desktop's 0.16 s ease).
- "line" (Lyric Line): only the line being sung, as big as fits in up to three rows; the old line
  rises out and fades while the new one rises in.

The sweep is a clip, as in [LyricOverlay]: the line in the low colour, again in the high colour
clipped at the end of the last sung cluster, so a conjunct is never cut in two.

TTY: a terminal's letters, monospace, the line being typed heavier than the lines above it.

The faces in use, rebuilt when the picked font changes (EngineManager.stageFonts).

## useFaces

lay the lines out again in the new face. The key is EngineManager.stageFaceKey: the pick, TTY's
pixel when none, a style keyed with the song's language.

## disp

The list's scroll, eased here at the display rate (the engine's index jumps a whole line).

## lineIndex

The big line: which one, since when, and the one it replaced (rising out).

## cacheKey

Laid-out lines, kept while the words, width, size and alignment hold.

## popKey

The word that pops as the sweep reaches it: which, and since when.

## ttyKey

TTY: the typed line's layout and what it was laid out for, and when the line last changed.

## pausedNs

The paused screensaver: since when the player is paused, and the drift through the song.

## onWindowVisibilityChanged

the one on screen is the one the engine nudges

## onDraw

The grid's own brightness: 0.35 at home, rising on start, dimming on stop. Without it the
words sat at full light under the home controls.

Sized by the screen, never by the grid's rows: one "row" here is the auto row for this
screen and orientation (EngineManager.autoRowsFor), whatever detail the grid is set to.

Paused a while: the words drift through the song on their own, a screensaver.

The grid draws the terminal round the words (title, prompt, notes, foot): only the
words here, and nothing while the terminal has a note up instead.

Draw again at the next screen refresh while there are words, whatever the engine says:
a missed engine nudge (a second activity copy, a return from the background) used to
leave the last picture standing, words frozen on an old song.

## drawTty

TTY's words in the band between the prompt and the foot: the line being sung typed out big in
monospace, letter by letter as it is sung, a block cursor after the last letter; the three lines
sung before it above, one row each, each older one dimmer. A line done moves up whole and the
ones above step down a rank (modes/tty.py _history, _RANKS, _SHIFT_S).

The cursor: after the last letter typed, solid while typing, blinking when the line is out.

Nothing typed yet: where the line's first letter will be (it is centred).

At a wrapped line's end the offset reads as the next line's start: use this line's right.

The lines already sung, newest at the bottom, just above the typed line.

Slides up one row as the new line comes in.

## drawHalo

The layout with the paint stroked slightly bigger at low alpha: the chorus glow without a
shadow mask. ``setShadowLayer`` caches a mask per glyph, size and radius (a distinct
radius every frame the word pop is easing), tens of megabytes on the tablet; stroked
there is nothing cached, the letters just draw a second time underneath, wider and
fainter. Style, stroke and alpha go back as they were. Clipping and colour are the
caller's.

the layout keeps its own paint; colour it there

What each lit pass covered: its left, right and bottom edge, per line.

Indian scripts draw marks above and below the line box (matras, bindu, the ु hook):
clipped to the box they stayed in the low colour however far the sweep got. The clip
reaches into the gap above (up to the line before, already lit, or the top) and half
a line below, where the next line's own marks rarely reach.

A chorus come back: the lit part glows, brighter each time (the sheet's
repeats), stroked underneath as [drawHalo].

A lit pass reaches into the next line's box (for marks below) and lit the top of that
line's own letters too: put its unsung letters back in the low colour, drawn alone so
the lit line's marks stay lit.

The word alone, as one run shaped in its line: no neighbour is drawn again. Its glow stops
halfway into the spaces either side and at the line's own box, so no other letter lights.

The word's glow without a shadow mask (cached per radius, and the pop eases through
twenty): the word again, slightly larger and faint, then the word itself. One short
run, so scaling about its middle is safe.

## kickSwell

The line being sung swells up to 3.5% on each kick, under word pop "jump" only. Until
2026-11-09 it swelled under every setting, so "glow" and "off" still looked like popping.

## drawSweptPop

The word the sweep has just reached hops up a little ("jump") or only burns brighter ("glow"),
then settles in 0.32 s. The word is cut out of the swept line (drawSwept's `holes`, a
clipOutRect each) and drawn once on its own: dim where not sung yet, lit where sung, with a
faint larger copy of the sung part for the glow. Before 2026-11-09 it was drawn over the line,
so a hopping word showed twice, and "smooth" lit the whole word for a moment.

Which word: popNow. Lines without spaces (Japanese, Chinese) pop a character at a time. Under
the "line" sweep the whole line pops once, as it starts. The pop runs out its time even after
the line's progress reaches 1: the last word of a line pops too (under "word" the engine jumps
to 1 the moment the last word is reached).

## readingLayout

The "lyric size" setting scales the words, their readings and the room between lines;
the margins top and bottom stay the grid's.

Paused a while: the list drifts down the song on its own and wraps round (saver >= 0).

The kick: the line being sung swells a touch about its middle, and settles (word pop "jump" only; see kickSwell).

## bigLayout

Its own paint: a layout reads its paint at every draw, and the next line resizes bigPaint
while this one may still be rising out.

## drawLine

The old line rises out and fades.


## Lyric size in Lyric Line (2026-11-24)

Lyric size did nothing in Lyric Line: `bigLayout` fits the line to the screen and
never read `lyricScale`. Now the scale raises the ceiling: cap 0.32 of the height times the
scale, rows 3 + round(scale - 1), room 0.7 to 0.92 of the height. Normal is as before. Dots and
the reading under the line grow with it.

## drawHalo

The chorus glow: the line stroked at 6 % of the letter size (12 % until 2026-12-09), each line
clipped to its own box, so the glow never reaches the words above or below (it leaked into the lines
under it). The pop glow scales the sung word 3 % (was 6 %), inside the word's box.

## drawDots (2026-12-22)

No `sheet.gain`: the beat swell made a waiting dot blink, 118 to 141 of 255 in one frame on a screen
recording. A waiting dot is `DOT_WAIT`, a filled one full. Why: the lyrics.md note, `dot_light`.

## `quiet`

A message (no song, no lyrics, capture off) took a colour from the ramp at 0.8, and the home screen's dimming on
top. On ruby that is 2.6 to 1. It is the theme's accent now (`Palette.quietAccent`), let down only as far as 4.5 to 1
allows, and the home screen's dimming passes it by (`CaptureController.messageBrightness`); at rest, as a
screensaver, it dims as before. The theme's text colour was no answer: next to the red name it read as grey.
