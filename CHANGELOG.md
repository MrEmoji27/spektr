# Changelog

What changed, and why — kept in the same spirit as the commit log: the reason
matters more than the list, because the reason is what tells you whether a
change applies to you.

Dates are the day the work landed. The Android port keeps its own version
line because it moves at its own pace, and ships inside a spektr release: the
APK carries the release's version number, and the heading below says which
port version that is.

## Unreleased

**Bar timing (2026-12-29, #5).** A held note or a wash of noise could keep an old downbeat alive indefinitely.
After two bars without a hit on the grid, confidence now fades over one bar. If the beat
tracker loses its position, the bar reading clears immediately so the phase cannot jump.
Fixed by Andy Edmonds (andyed).

**Lyrics for songs playing on YouTube Music (2026-12-28, #3).** YouTube Music names its tab "Song | YouTube Music", with
a bar. spektr only knew the dash, "Song - YouTube Music". So where a player hands over the tab's name as the song's, the
bar and the site's name went into the question, and no song is called that: "No lyrics found", every time. Now the bar
counts too, but only right before YouTube: "A Song | Part II" keeps its name.

**Linux: song titles and lyrics from Chromium browsers (2026-12-26).** Music playing in Chromium had no title in spektr,
so no lyrics either: "Waiting for the song title", for good. spektr first read how a player describes itself, and
Chromium's description leaves out the part the song is read from. spektr now asks for the song and skips the
description. Every browser built on Chromium that answers the same way is covered. A player that hangs no longer hides
the others, and an artist given as plain text is no longer spelled out letter by letter.

**"No lyrics found" only when that is true (2026-12-26).** When the lyrics site refused to answer, or a filter or a login
page answered in its place, spektr said "No lyrics found for this song", for every song. Now it says it could not reach
the site, and `spektr --doctor` says why. On Linux a player that reports an impossible song length had the same
effect: no lyrics had that length. Under 5 seconds or over a day is now read as "length unknown".

**Leaving Christmas Tree no longer ends spektr (2026-12-26).** Open the tree, let it stand for a second, press **m**:
spektr was gone. The tree has 170 colours of its own, a theme has 64, and the change to the next mode painted the
tree's numbers with the theme's list. Now the tree goes into the change in the theme's colours. The same mix-up had two
smaller ways in: a flash of wrong colours as the tree came up, and a repaint right after leaving an animated theme.

**Changing the sound source quickly no longer kills spektr (2026-12-26).** Two sources could be opening at once, and the
late one took the other's place without closing it. The sound driver then called into memory that was gone, and the
whole program died without a word. Now every source that is opened is closed once, by whoever opened it.

**Tiny windows (2026-12-26).** With a list or the settings open, a window six columns wide or less ended spektr. So did
pixels in a window too short to leave the picture a row. Twin Storms was switched off in a tall, narrow window.

**Nothing covers the welcome question (2026-12-26).** On a first start the "listening" note came up just as the
question did, and warnings stacked on top of it. Now every notice waits until the question is answered, then shows.

**Five small bugs (2026-12-26).** A notice that came up while spektr was closing ended it with an error. A
song called Brave or a title ending in Vivaldi lost that word before its lyrics were looked up: it was taken
for the browser's name on a tab. Now those names only count after "YouTube". A wrong **lyric style** or **tty
style** in the settings file put every other setting back to its default; now only that one. **q** quits from
the welcome question. The line shown while waiting for a song title no longer says Windows and Linux on
Android.

**Fonts say when they cannot show (2026-12-25).** A font other than terminal is drawn as a sixel picture, so it
shows only on Windows, with **pixels** on sixel, in a terminal that draws sixel. A fresh install starts with pixels
on text, and a font picked with Shift+F or in the settings changed nothing and said nothing. The font list and
the free fonts now open with why, the style rows read "(not shown: needs sixel)", or "Windows only" off Windows,
and keeping a font says it is kept for later. On Lyric Line the list says its grid letters still work. A
see-through background hides fonts and pixels too; the list and the background row say that now.

**Real pixels in kitty and Ghostty (2026-12-24).** They have no sixel; they have their own picture protocol.
**pixels**: kitty (`--pixels kitty`) draws the same dots that way. Pictures go through shared memory on one
machine, 132 bytes of commands each, and as packed text over ssh. Panels and notices cover the picture.

**Lyrics for videos in a browser (2026-12-24).** A player shows `Queen - Bohemian Rhapsody (Official Video)` by
`QueenVEVO`, and the lookup found nothing, because no song has that artist. Now the song and the artist are
read out of the video's name, also when a lyric channel uploaded it.

**No answer is not "no lyrics" (2026-12-24).** With no network, a blocked site or a busy one, the screen said
"No lyrics found for this song" and never asked again. Now it says it could not reach the site and asks
again every 20 seconds, and `spektr --doctor` has a **lyrics lookup** row with the reason.

**Pixels says when the terminal cannot (2026-12-24).** Picking sixel in Alacritty or GNOME Terminal
did nothing and said nothing. The settings row now reads "sixel (not in this terminal)" and its text says why.

**The Linux binary: lyrics and Google Fonts work outside Fedora (2026-12-24).** The binary is built on
AlmaLinux, and its OpenSSL looked for certificates only where AlmaLinux keeps them. On Debian, Ubuntu and
Arch every https call failed and nothing said why. Now it uses the system's own list, wherever that is. The
binary's older libraries also leaked into the programs it starts, so "open the fonts folder" could do
nothing, because the file manager died on an old libstdc++. They start clean now. Installs from pip never
had either. And one music player that answers badly no longer hides the title of the others.

**Hotfix: the first 0.7.0 downloads died seconds after they started (2026-12-24).** The 0.7.0 spektr.exe,
setup.exe, Windows zip and Linux binary, so both one-line installs too, stopped with `No module named
'spektr_audio.platform.windows'` (or `.linux`) the first time they asked the system what is playing. Those
files are loaded by a computed name, the packer cannot see that, and nobody told it. 0.6.0 had the same
hole and hid it: no song titles, no error. Now the files are packed, so titles work and "unlimited"
frames follow the real display instead of 60. A reader that cannot load means no title, never a crash.
`--check-modes` loads it too, so the build and both installers refuse a program without it. The files on the
0.7.0 release page were replaced on 24 December 2026 at 10:28 UTC, with this fix and the Linux one above. The
version did not change: if you have the old one, the README says how to install over it. Installs from pip were
never affected.

**A site, and spektr runs on it (2026-12-24).** <https://mremoji27.github.io/spektr/>. One page. The
preview on it is not a video: it is this engine, the same Python, on WebAssembly in your browser, with
seven modes and all eighty themes. Give it the demo beat, a shared tab, a microphone or a file. The
sound stays on the page. Its engine is packed from `main` each time that changes, so the two cannot
drift apart. The app itself did not change.

## spektr 0.7.0

**A warning about flashing light (2026-12-23).** Nineteen modes flash a large part of the picture more
than three times a second on fast music, the limit WCAG 2.3.1 sets for photosensitive people. Nothing said
so. Now the README, the welcome panel, the first page of help and the mode list do, and on Android
settings, about. Measured on real songs, not certified.

**Android: easier to read, and to use without seeing it (2026-12-23).** Small text was a fixed share of
the theme's text colour: fine on black, under 2 to 1 on a light theme. It now takes as much as the theme
needs for 4.5 to 1. Switches and choices tell a screen reader what they are and which one is on, and an
open panel is no longer one big button to it.

**Android: tap, tap, tap is next, next, next (2026-12-23).** The deck is centred, so a chip that came or
went with the mode (font, the player's keys) moved every button 45 dp, and the next tap opened a list.
A quick tap where "next mode" just was now means next mode.

**Android: capture says why it is not running (2026-12-23).** Refusing the microphone replaced the whole
app with "engine failed to start" until it was closed. Now the home screen stays, with a line that opens
the app's permissions, and it goes once the permission is given. Android calls it the microphone because
it files every kind of sound capture there; spektr takes what the device plays. A capture that cannot start, or breaks off, says so too; a broken one used to spin
a core behind a still picture.

**Fixed in the terminal (2026-12-23).** Panels fit a terminal under 48 columns: their left side, the
setting names, was cut off. Opening a panel folds a plain banner lying over it, on a slow machine too;
warnings stay. Quitting just before the first-start question opened ended in a traceback; it just quits now. A trusted
plugin that calls `sys.exit()` or gives an API version that is no number is reported, where it stopped
spektr from starting. A free font's download is measured while it unpacks.

**The one-line install, rebuilt (2026-12-21).** `install.ps1` shipped the single exe, which unpacks
itself on every start: 2.4 to 2.7 s before anything happens, measured on `--version`. The folder
build takes 0.15 s. It is now a release file of its own, `spektr-windows.zip`, no bigger to
download, and the installer takes it; a release without one (0.6.0) still gives the exe. Both
installers now put the new copy beside the old one, check it against GitHub's checksum, run it and
load every mode, and swap last, so a bad download leaves the spektr you had. They skip the download
when you are up to date and offer to start spektr at the end.

Two faults went with it. The Windows one wrote PATH through .NET, which turns `%USERPROFILE%\bin` in
your own entries into a fixed folder and the whole value into plain text; it edits the registry
value as stored now. And `spektr-uninstall` removed its whole folder, other people's files in a
shared `SPEKTR_DIR` included; it removes its own files. The logo is drawn in solid pixels, white
on `#0000f2`, and plays while it works: its five pieces drop in, slab first, and hop over a spectrum,
the slab to the kick, the middle to the snare, the top to the hat. A finished step is a hit, the
download's speed is the loudness, and a failure stops the music. It is a drum loop from the clock, not
your sound: listening would take compiled code in a pasted script. The floor keeps playing at the end
until you press Enter to start spektr, or `n` to stop. A console with no quarter blocks in its font
gets the logo in half blocks; `NO_COLOR` draws it without colour or motion, and output sent to a file
gets one line of text.
Every setting they take is listed in `docs/debugging.md`, and so is pip failing to build numpy on
Python 3.13t, the free-threaded build. Tests in `test_installers.py`; both release
builds install themselves with their script before they upload.

**Lyrics: `[` is earlier and `]` is later, as written (2026-12-23).** The keys ran the other way: `]`
moved the clock on, so a line lit half a second sooner, while the help, the guide and **lyrics
timing** all call that way later. The notice now says which way the words went. The timing row, on the
desktop and Android, and the guide say when to touch it: 0 ms is right for most songs, a few were
uploaded a little early or late, and a Bluetooth headset wants it later for good.

**Lyrics: the uploads vote on the timing (2026-12-22).** lrclib's first answer was taken as it came,
and some are bad: one had its first line 55 s early and stopped 50 s before the singing did. Now the
other uploads of the same length are asked too. With four different timings or more, a copy the rest
clearly agree with takes over. Of twelve well-known songs four got a better copy and eight kept
theirs. One more request a song, at most 2.5 s; if it fails the first answer stays. A player can send the
length after the title: the words are looked up again then, on the tablet and the desktop. Before,
the lookup without a length was the only one, and its answer was kept for the session.

**Words inside a line land closer (2026-12-22).** Uploads time lines, not words, and some join two
sung lines into one: the second half was a guess by syllables, up to 1.4 s late. Copies that split
the line know when the second half starts, so two that agree now time it. Tested by hiding an upload
and timing its words from the rest, 77 words in 12 songs: off by 0.92 s before, 0.23 after. The
median of the uploads now counts a timing once however often it was uploaded, and is used in every
script, not only native.

**Lyric Line: no stall as a line starts (2026-12-22).** Finding the biggest size a line fits at took up
to 90 ms, in the very picture the line started in. It is now worked out a little at a time while the
line before is sung, and drawing very large letters is three times cheaper. The picture is the same.

**Words keep up with the voice to the end of a line (2026-12-22).** A line was swept over all the time
to the next one, but singers stop and breathe: the words fell further behind with each one. The sweep
now takes 85% of that time. Checked against the voice in two songs: words inside a line were 0.25 and
0.43 s late, now 0.01 and 0.20. A line with a time for every word follows them to the last.

**The last words before a pause no longer trail (2026-12-22).** A line with a pause after it was swept
over 6 s or more, however short, so its last words lit up to 2 s after they were sung. It now takes
3 s and a bit for each letter, 4 at least: fitted to the uploads that mark where a line stops, 616
lines in 26 songs, typically 1.2 s off where it was 1.6. The line stays on screen as long as before.

**A lyric line is in place when it is sung (2026-12-22).** The list started moving when the line
started, and took a third of a second to get there: the first words lit on a moving line, and read as
late. It now starts 0.3 s before, less for a short line. The light keeps its time.

**A break's dots hold still (2026-12-22).** The three dots of an instrumental break and of the intro
took the words' beat swell. On a small dim dot that is a blink: 118 to 141 of 255 in one frame, on
every beat, measured on the tablet. A dot that waits keeps one light now and changes once, when it
fills. Android and desktop, Lyrics, Lyric Line and Lyric Rain.

**Faster: Vinyl (2026-12-22).** It took a sine for every groove dot, some 800,000 a picture at fine
detail. A groove's light goes by its radius alone. So one table of light by radius, and every dot
looks its own up, in one pass of C. Live at 190x50 with pixels the drawing fell from 16 ms to 5 and
the whole paint from 22 to 12. Under one cell in a hundred differs, by a dot on a groove's edge.
Without C it is faster than before too.

**Faster: Lyric Line and Lyrics as real text (2026-12-21).** All 106 modes were timed live in
Windows Terminal at 190x50, and Lyric Line came last. Turning a picture of big letters into sixel
was numpy work, 19 ms of a 31 ms picture. It is C now, 1.6 ms, the same bytes, and the numpy way
stays for a build without C. The colour lookup skips rows with no ink.

**Christmas Tree (2026-12-09).** A new scene: one giant fir in 3D, drawn as
lines. Twenty-eight whorls of drooping boughs (the top ones reach up), each with three twigs a side,
needles on every spine and twig, the back half left out and the sides fainter. A string of lights
and a bead garland swag round it in spirals, front halves only; 26 shaded baubles, some banded or
dotted; a faceted star; five wrapped presents (stripes, dots, ribbon, bow); a starry sky and snow
falling. It is lit from the star down over 6 s when it comes up, then a wave runs up it. The music
as Lanterns hears it: a melody note lights the bulbs of its pitch class (they go round the circle
of fifths along the string, so a chord lights neighbours), flaring with a glow and fading over a
second; the chord and loudness warm the tree and keep the bulbs softly on; every beat runs a wave
up to the star, which flares and throws rays, the downbeat hardest; a drop lights every bulb.
Silence puts the bulbs and the sky out. Built once a size (about 125 ms at fine detail), then only
lit: 4 ms a frame at fine. A bulb's colour cells hold only the bulb, or it read as a square. On
Android it is on the points path (id 44): segments, solid discs, shaded balls and dithered glows,
three new point kinds in `PointsGpu`.

**Changed: the light streak traces every script (2026-12-10).** The Japanese streak did not compare with
the English one. "spektr" has a hand-drawn stroke table, so its
pen runs each stroke with ribbons, ink and a spark; every other name only got a plain beam wiping
across. Now any name without a table is traced round its outline (`heroOutlineLetters`): the whole
name's outline from its own face in one go (joined scripts keep their shapes), its contours given
to the letter they sit over, letters in reading order, each contour a stroke for the same pen.
Recorded on the tablet in Japanese, Hindi and Arabic. First cut drew the ink as a thin band on
the edge, so letters showed hollow until they sealed; the ink is now as wide
as each letter's own stroke, measured as 2 x area / perimeter of its outline.

**Fixed: the Android name's arrival in Arabic ran backwards (2026-12-10).** The three arrivals were
checked in other languages. Recorded on the tablet in Japanese, Hindi and Arabic:
all draw, character by character in the script's own clusters, but in Arabic the streak started
at the last letter and the equaliser locked from the left. The direction came from the text
layout, which said left to right; it now comes from the name's letters (`heroRtl`), and the
equaliser's columns lock in reading order too.

**Changed: Christmas Tree's backdrop, and it stands dark without music (2026-12-10).** The background
looked like Space and Snow pasted together, and the tree should not light up with
no music (terminal; the app's preview before capture keeps its ember). The starfield is gone, and
so is the speckled ground that read as static. Now: a snow bank stippled by blue noise, thick at the crest and round the tree
(`_ground`), snow in three depths (`SNOW_*`: far small, dim, slow; near bigger, brighter, faster),
and a shooting star on a strong downbeat or a drop, one at most every seven seconds (`METEOR_*`).
The terminal draws the whole tree once and only lights it: silent, it stands dark (no bulbs, no
star, the boughs at the bottom step); music lights it from the star down, and the lights grow only
while music plays. The tree's colours start darker at the bottom (0.07, was 0.16), so unlit reads
unlit. The string of lights starts at the tree's left edge as it comes round to the front: begun
round the front already, its top was two lone bulbs and a gap. The baubles
step round the bulbs, so some moved with it. `_spend` keeps the draws the old sky took.

**New: Christmas Tree's own colours, the `christmas` theme (2026-12-10).** Green boughs, red bulbs, a
gold star, presents in different colours, for this mode only. The tree
paints from a table of its own (10 colours x 17 steps: modes/christmas.py `paint_table`), each part
in its colour group (`KIND_TINT`, `GIFT_TINTS`, `BAUBLE_TINTS`), each cell at its own light; glows
take their bulb's red or the star's gold. The theme is listed in the picker only on Christmas Tree
and is on by default (`christmas_colours` in the settings); the deck, banners and other modes keep
the picked theme, and shuffling themes leaves the tree's colours alone. Through a morph the tree
uses the theme like everyone else. Android too: the theme sheet offers `christmas (this mode)` on
the tree; its GPU frame carries each light with its tint (`tint * 4 + light`, float 7 says so) and
PointsGpu keeps the brightest step and its tint a pixel (`level * 10 + tint` in R8, 170 codes).

**Faster: the fine scenes with pixels (2026-12-10).** Measured live in Windows Terminal at
190x50 with sixel: a Lanterns picture went from a median 28.5 ms (stepped down to coarse in one
run of four; the line is 30 ms) to 13-22 ms, fine detail held in every run. The scenic swell
(`hit_post`) lifts by a table by colour instead of float maths over every cell (4.5 ms to about
1.5 at fine detail, every scene); Lanterns keeps its whole-screen arrays between frames (9.6 ms
to 5.3 headless). Pictures identical: old and new code compared frame by frame, and a test holds
the table to the per-cell sum.

**Fixed: Higanbana dropped to coarse pixels while it opened (2026-12-09).** With sixel on, the
flower's open redrew its drawing on every picture at fine detail (40-60 ms each), and fifteen slow
in a row step a mode down for the visit; every visit opens it again. The redraw now works in the
flower's box only and never runs two frames in a row. Same picture, and it keeps fine detail.

**Christmas Tree: the trunk shows (2026-12-09).** It runs up the middle from the snow to the top
shoot, the needles over it cleared so the boughs grow out of it; the presents stand apart so its
foot shows.

**Fixed: the Windows setup and PATH (2026-12-09).** With "Add spektr to PATH" ticked, the setup
never told Explorer, so a terminal opened from the Start menu missed spektr until the next
sign-in (`ChangesEnvironment`); and uninstalling left the folder on PATH. Uninstall now takes it
back off, that entry only. Checked by a silent install into a temp folder and uninstall: the
user PATH came back exactly as it was.

**Fixed: Android, the name's arrival skipped on a second launch (2026-12-09).** Launched again
while the app was still in memory, the start screen played but the name was already "done": it was
armed under the start screen and marked as played, so it went straight to its idle. The flags
lived for the process; each launch resets them now (`heroIntroArm`), with a fresh pick of the
three arrivals. Its clock also counts frames, at most 50 ms a step, so a stall just after the
hand-over pauses the arrival instead of playing it unseen.

**Doctor and help catch up with the fonts (2026-12-09).** `spektr --doctor` has three new rows
under files: **lyric faces** (the 29 shipped faces, all there or which are missing), **letter
fonts** (your own .ttf/.otf, where the folder is) and **real text** (whether the lyric modes can
write real letters here). The old "your fonts" row is "figlet fonts", which is what it counts.
The help's keys page has the font card's keys; its fonts page counts the free fonts live and
names the rounded and pixel faces for Indian scripts and Japanese.

**Android: three ways for the name to arrive (2026-12-09).** Each launch picks one at random.
The neon flicker, as before, then the lava. A light streak: each letter of "spektr" is drawn along
its own strokes in writing order, ribbons of the theme's colours racing ahead of the ink with a
spark on the head (the stroke reveal from a splash of the maker's other project, with a stroke
table fitted to Orbitron); now and then the pen runs one letter again. An equaliser: the word
bounces as a spectrum, then locks into the letters left to right; now and then a wave of black
LED cells drops through the columns and climbs back. The light is the theme's, never white. A
name in another script has no stroke table, so its streak is a beam that crosses the word.

**Fixed: words flickered under a changing lyric line (2026-12-09).** With real-text lyrics in
Windows Terminal, the line being swept (smooth sweep) and the dots in a break are sent every frame,
and each send wiped the top few pixels of the row under it: sixel draws six pixel rows at a time
and a 20 px row is not six. A band now carries the next rows' own pixels to a whole strip.

**Fixed: clicking "get more fonts…" did nothing (2026-12-09).** The font card ignored clicks;
a click moved the cursor and showed the font, and that row has nothing to show. A click on a row
now picks it, as Enter does.

**Night Train: houses stand on the hills (2026-12-09).** Each house is seated on the lowest
ground under it, not on the height at its centre, so none floats or sinks on a slope, and its
walls are drawn, so it is a house against the night sky, not a roof and two windows. Terminal
and tablet.

**Settings: the lyric line font row is gone (2026-12-09).** Lyric Line's FIGlet and TheDraw
fonts are picked on the Shift+F card, under letters; one place, previewed. The setting itself
stays, so a saved pick carries over.

**Android: the deck drives your player (2026-12-09).** Previous, play/pause and next sit beside
the mode while a player reports a song, in a pill like the mode stepper's. Through the media
session spektr already follows; no new permission.

**Rounded Indian scripts, pixel Japanese (2026-12-09).** The rounded style had no face of its
own for Indian scripts; it now draws Hindi, Bengali, Gujarati, Punjabi, Malayalam and Odia in the
Baloo family (weight 600), picked by eye from a preview sheet. Tamil and Urdu keep their faces.
Pixel draws Japanese in DotGothic16. Desktop and Android. Faces: 20.8 -> 25.7 MB unpacked.

**Release notes: fonts have their own section (2026-12-09).** Picking, sections, free fonts,
your own files, removing them, FIGlet fonts and Android, in one place, with a picture of the
desktop card and the tablet sheet side by side (`assets/fonts.webp`).

**Shift+F looks after your fonts (2026-12-09).** The card is 80 % tall, in sections (styles,
yours, free) with titles; Tab jumps between them. Yours shows each font's size; the footer counts
them; Ctrl+O opens the folder; Ctrl+X twice removes every downloaded font. A removed font leaves
the lyrics before it is unloaded. Fixed: opening the list could preview a font other than the one
in use (Textual ran Picker's mount too).

**Android: the font sheet is a card with one list (2026-12-09).** A card at the right, accent
border, one search over styles, faces, script fonts and the free Google Fonts; each font is
named in its own face, the one in use ticked; TTY offers monospaced faces only. Tabs along the top jump to each section; the search is a button that opens
into a field and filters as you type. Your downloads sit under "yours" with remove.
Replaces the tile grid and the separate "get more fonts" page.

**A tighter glow in the lyric modes (2026-12-09).** In Windows Terminal the glow reaches 7 px, not
16, while a lyric mode is on, so the big line no longer glows into the lines under it. The picture
modes keep the full glow. The terminal may blink once going into or out of a lyric mode.

**Android: lyric glow stays on its own line (2026-12-09).** The chorus glow is half as wide and
clipped to each line's box; the word pop grows 3 %, not 6 %. It leaked into the lines below.

**The font list is a card (2026-12-09).** Shift+F opens a rounded card floating at the right, as
tall as what it holds, with a boxed filter and short descriptions; the lyrics it previews stay in
sight beside it.

**Desktop: free fonts, previewed before you keep them (2026-12-09).** Shift+F's last entry, "get
more fonts…", lists all 2,041 Google Fonts families. The one under the cursor is fetched after a
short rest and shown on the lyrics; Enter keeps it in the fonts folder, Esc drops it and puts your
font back. Delete removes a downloaded one, in either list; a file you put there yourself is never
touched. The list's filter finds names whole first ("Anton" before "Alumni Sans..."). Windows lets
go of a font before it is moved or deleted (textraster.unload).

**Android: free fonts, downloaded in the app (2026-12-09).** The font sheet's "get more fonts"
lists all 2,041 Google Fonts families: search, filter by kind, tap to get one and use it. It
comes through Google Play services and is kept in the app, so it works offline after. Every one
is free (OFL, Apache 2.0, Ubuntu licence). Downloaded fonts sit under the styles, each with a
remove button: one tap, as getting is. TTY lists the monospaced ones. Google is asked for the
font by name and sees the device's address, as when a web page loads a font; nothing else goes.
The styles and faces are named in the app's own font now, every tile one height.

**Android: the desktop's font styles (2026-12-09).** The tablet's font sheet opens on the same
named styles as the desktop: clean, bold, rounded, serif, handwritten, pixel, terminal, the same
faces. A style picks its face by the line's script; Android's own fonts draw what it has none
for. TTY offers pixel, clean, terminal and draws in pixel by default, as on the desktop. Every
Google font stays below them.

**Lyrics takes every font (2026-12-09).** It left out handwritten and pixel as too thin or too
wide for its list. Your call now, not a rule. TTY still takes only fonts with every letter one
width: it is a terminal.

**Lyrics: no leftovers from banners, no lines over the song's name (2026-12-09).** With real-text
lyrics a notice that closed left its bar and letters on screen (Windows Terminal draws text over
the picture, and nothing blanked those cells). And Lyrics drew a line scrolling out the top over
the song's name. Both fixed.

**The fonts folder is there when you look for it (2026-12-09).** spektr makes `fonts` beside
config.json at start. The help sent you to it, but you had to make it yourself.

**JP Stack's peak lamps wait for the bar (2026-12-09).** They followed the music, so they stood
at each bar's full height before a single brick had landed. Now a lamp marks where the built bar
topped out, and shows only once it falls.

**JP meters: unlit bulbs gone on Android, fainter in the terminal (2026-12-09).** On Android,
JP Bars, JP Drift and JP Pulse filled every unlit bulb in a colour picked by ramp position, and on
red themes that was the lit bars' own colour: the whole panel read red. They are not drawn there
now. In the terminal the unlit dots stay (without them the meters were just bars) but fainter:
the theme's colour nearest 1.5:1 against the background, not 2.2.

**JP Bars and JP Drift do what they say again (2026-12-09).** Drift never dropped a bulb: each one
landed the frame it broke off, so every column wore a full cap and nothing fell. Now a falling
bar's top bulb holds up where the bar was, then falls after it and joins it again. Bars shed a bulb every
frame and stacked striped trails up the ladder until the bar was lost; now each fall sends the
bar's top three bulbs up as one block that dies in half a second.

**The help covers your own fonts (2026-12-08).** A "your own fonts" section on its last page: where
the folder is, Shift+F on a lyric mode, TTY monospaced only, what it found. Capital keys now read
"shift F", "shift T" in the help, not "F" beside "f".

**Lyric Gonio's messages keep their end in a small window (2026-12-08).** Three rows at the
foot, not two.

**Lyric Rain keeps native letters through a mode switch (2026-12-08).** It romanised the song
while a morph ran or the theme was see-through: it waited for a terminal overlay it never uses.

**The font list says what a mode leaves out (2026-12-08).** Shift+F on TTY (or Lyrics) shows a warning
over the list: not every font fits, which ones are left out and why, your own fonts by name (TTY
takes only monospaced ones). The TTY style setting says the same.

**Pixels off: native lines change colour only between words (2026-12-08).** A line the terminal
prints splits its sung colour at the last space, not inside a word: Windows Terminal shaped each
colour run apart and crammed Tamil mid-sweep. Checked as well: 22 scripts x every font style in
Lyric Line, Lyrics and TTY, plus Bootleg and Lyric Rain, all drawn by spektr with pixels on.

**TTY draws native lines itself; every script gets a face (2026-12-08).** TTY in the terminal
style types a native line in a big box of real text, the cursor after it (before it for Urdu and
Arabic), the dim history in one-row boxes; the rest stays the terminal. Scripts with no face
shipped now take Windows' own (Thai, Lao, Khmer, Burmese, Tibetan, Amharic, Odia, Santali,
Dhivehi, Georgian, Armenian), and the big line grows a face whose letters sit small (Tibetan).
Checked: 22 scripts through Lyric Line, Lyrics, Bootleg, TTY, Lyric Gonio and Lyric Rain.

**Lyric Rain waits for the line, and rains in native script (2026-12-08).** The line being sung
stays on the middle row until it has been sung, then the stream glides on; it used to fall at one
speed, half off the screen before the sweep was done. The song time comes from the player's
position, not the sweep. With lyrics script native on Windows, Tamil, Hindi, Urdu and the rest
fall in their own letters, as dots drawn from the script's face.

**The word sweep lights whole words in Tamil and in kanji-with-Latin lines (2026-12-08).** The
engine paced Indian scripts in clusters but snapped words in cells; the real-text drawing counted
clusters where the engine gave cells ("I love 東京"). One measure now, each script its own.

**Lyric Gonio and Gonio Hollow draw native lines themselves (2026-12-08).** As Bootleg: a box of
real text at the foot (three rows, line and reading) instead of the swept line handed to Windows
Terminal. A frame with a box is drawn at the plain size, not double detail.

**Big lyric lines stay whole; stamped words stay whole (2026-12-08).** At large to huge size in a
short space the big line's marks and the reading under it ran off the top and bottom, and the
reading came out bigger than the line. The line now fits by its ink and the reading is at most
60 % of it. Word-timed LRC with a stamp inside a word put spaces in it ("夜 の 電車"); not now.

**Bootleg and Lyrics draw native lines themselves too (2026-12-08).** After Lyric Line: Lyrics in
the terminal style sends the whole list to real text when the song has native-script lines, and
Bootleg puts a native line in a box of real text in its payload (`sheet["box"]`, painted in those
cells only; the frame, log and side panel stay text). Windows Terminal crammed the Tamil once the
sweep rewrote it. Also fixed on the way: the painter refused a staged sheet in the terminal style
(Lyric Line showed no words), and the Lyrics mode was briefly registered as a helper.

**No word jump on the desktop (2026-12-08).** The jump lifted the whole lyric line, not
the word, and looked worse than on the tablet. Word pop is glow or off now; glow is the default
and a saved "jump" reads as glow. The kick swell under jump went with it. Android keeps its jump.

**A face for every native script; Lyric Line stops handing them to the terminal (2026-12-08).**
A Tamil line in Lyric Line (terminal style, ansi-compact letters) came out squeezed,
letters on letters: it went to Windows Terminal as text at double size, and WT crams Indian
scripts. With pixels on sixel, Lyric Line in the terminal style now sends only those lines to the
real-text stage (`Ctx.stage_apart`); Latin lines stay in the grid's letters. And each script the
lyrics are turned into has one free face, shipped (`fontstyles.NATIVE`, the tablet's first pick):
Mukta, Hind Siliguri, Mukta Mahee, Hind Vadodara, Mukta Malar, Baloo Tammudu 2, Baloo Tamma 2,
Manjari, Noto Sans Sinhala, Cairo. 3.4 MB. A style's own face for a script still wins. Android
unchanged.

**Your own fonts (2026-12-08).** Put a .ttf or .otf in the `fonts` folder of spektr's config
folder and press Shift+F on Lyrics, Lyric Line or TTY: it is listed under the styles by its family name,
read from the file (`ownfonts.py`, no font library). Lyrics and Lyric Line take any; TTY only one
with every letter the same width. A line in a script the font lacks is written in clean. The
file loads for spektr only; nothing is installed. A setting naming a file that is gone draws clean
and waits for it. Desktop on Windows (real text needs it); Android to follow.

**No freeze at start (2026-12-08).** There was a short freeze right after spektr started.
Measured in a maximised terminal on their settings: a 979 ms stall on the first frame. The
blue-noise mask (Night Train's moonlight, the postcards, the morphs) was made at start by about
4,400 small FFTs, under a lock the first frame waited on. The two sizes spektr uses now ship
ready-made in `_bluenoise_table.py` (`tools/build_bluenoise.py` makes it; a test checks it
against the algorithm) and load in 0.1 ms. Night Train's firs are built only where each one
stands, same picture. After: no stall over 60 ms in the first 10 s; at most one ~75 ms frame
while Night Train builds its land for the window's size.

**A new logo (2026-12-07).** Roshan (RRDOJ) drew a new one: a white S cut into five pieces, on
blue, or on black. It replaces the prompt mark everywhere: the README (black in dark mode), the
site and its tab icon (they follow the page's light or dark switch), the Windows program and
installer icon, the Android launcher icon on blue, its themed-icon layer and the status-bar
icon. `packaging/make_icon.py` makes all of them from the two pictures in `assets/`, tracing the
mark into vectors for the SVGs and the Android shapes.

**Minimal warnings, and a font picker (2026-12-03).** In the minimal banner style, warnings and
errors still came as the full framed box, out of place among glass notes. Now they are glass too:
the words on the mode, a stripe down the left in the warning or error colour, the sign by the
heading, an error's heading flashing once on arrival; the stripe dims from the top as its time
runs out, since minimal has no bar. **F** opens the font of the mode on screen in a list that
previews as you move, as the tablet's font sheet does: the styles that mode takes, each with its
faces by script; Lyric Line's grid letters too. Enter keeps it, Esc puts the old one back. Before,
a font was three rows deep in the settings panel and showed only after you closed it.

**The JP modes print no words (2026-12-07).** Meters do not need words. Gone: the display strip over JP
Bars, JP Drift and JP Stack
(the mode word, the clock, the L and R meters), JP Pulse's reading and meters in the hub, JP
Panel's TEMPO, key, beat lamps, L and R meters, BAR counter and the drum letters under its pads,
JP LED Wall's section name, clock and meters, JP Chords' line of past chords and its key, JP
Tracker's HAT, SNR and KCK. The scale at the bottom was text too, so the
frequency scale under the bars, Panel's step numbers and the note names in Tracker and Chords
went too. No JP mode prints a letter or a digit; Chords' chord name, drawn in big block letters,
is its picture and stays. The ladders run the whole height, as on the tablet; LED Wall's pads
fill the screen. Goldens moved for the eight modes.

**Postcards sharp and bigger (2026-12-07).** The postcard's picture came
out blurry: half blocks, two pixels a cell, smeared a thin line and washed out a stipple. Now it is
braille, eight dots a cell, four times the pixels. A line on screen stays an unbroken line one dot
thin (a lit dot with five more touching on in one direction counts as a line); everything else is
lit by its share of light against a blue-noise dither, so stipple stays fine dots, not dashes or a
wash. Painted backgrounds stay solid blocks. The card takes the screen's shape too: 12 rows at
190 x 50, where it had 7, never over a quarter of the window. A card costs about 15 ms at sixel 2x,
so a new one is built at most 20 times a second. The JP modes' postcards came out a solid
block: their unlit `·` pads and `▆` LEDs each counted as a lit cell. Now a glyph lights the dots
of its own shape, and a panel's unlit pads are a faint even grid of dots, not noise. A card
closes in, up to twice, on where its mode draws: JP Chords' letters fill it.

**Postcard words ride the edge (2026-12-07).** A postcard used to stack the picture, a line of
text and a time bar. Now the picture fills the box and the words go on its top edge, where a title
sits: they hold a moment so you can read them, then slide left along the edge and come back in
from the right, lap after lap. The bottom edge is the time left. A note that does not name the
mode carries the mode and theme after its words. Words too long for the edge, or many lines, stay
inside under the picture. A loop round the whole edge was tried first: the words read backwards
along the bottom. Minimal banners are locked as they are.

**Banners: names you can read, postcards that fit (2026-12-03).** Name cards: eleven of the
twenty-one effects broke the name (letters turned to pads, scrolled off, dissolved, flashed into
blocks, typed out slowly); now every effect shows the whole name, lit, once its quick entrance is
over (typing 0.45 s, dropping 0.55 s, flying in 0.4 s), and all the motion goes to the light on
the letters and the space round the word. Names are in capitals: the small pixel letters of long
names read far better. Cards that share an effect differ more: each gets its own dot glyph, scan
line, beam angle and width. Postcards: before, the mode was drawn a second time at the banner's
size, 48 x 7 cells; eleven modes could not and fell back to the name, and many came out as a line
or a few specks. Now the postcard is the picture on screen shrunk into the card, in half blocks,
two colour pixels a cell, cropped toward where the light is: every mode, any detail, text or
sixel, about 1.3 ms a frame.

**A spell of load no longer leaves a scene coarse (2026-12-03).** A busy machine stepped Lanterns
down from fine dots to double, then single, and it stayed there for the rest of the visit. Now
spektr reads how much of the machine other programs took during the slow pictures. A third or
more and it was the load, not the mode: ten seconds on, once their share has eased and two seconds
of pictures came quick, the detail climbs back a step. Falling again soon after doubles the wait.
The paint's own CPU time was no use as the sign: under full load this laptop's cores slow down,
and a 20 ms picture took 40 ms on the CPU itself. Measured live: down at 11.6 s, back to fine at
21.6 s, 30 pictures a second after. **Glow** drops its faintest light (`FLOOR`): the fine scenes'
thousands of tiny dots summed to a grainy fog between them. **Lanterns:** the far hills' specks are
single dots again, as fine as the sky's; as 2 x 2 blocks they read twice as thick.
**The JP meters wear a deck's face (2026-12-03; the words, clocks and meters went 2026-12-07,
see above).** JP Bars, JP Drift and JP Stack print what a
head unit prints: a frequency scale (63 to 16k) with a tick ruler under the bars, and a display
strip above them with a mode word, an elapsed clock and two segmented left and right channel
meters. JP Stack also gets peak lamps that hold and drop. JP Pulse shows a two digit reading in its
hub, with two small channel meters (no words since 2026-12-07: the `PEAK`, `L` and `R` were
clutter on the dial). JP Panel gets a bar counter and two eight
bulb channel meters, sampled on the beat. JP LED Wall gets a two row display with the song's
section, a clock and channel meters, and its unlit pads take the family's measured recede
colour. The strips cost the terminal's ladders four rows; the tablet's GPU ladders keep the whole height. Goldens moved for the six modes.

**Night Train: moonlit land, a train with parts (2026-12-07).** The mountains and hills were
shaded with ruled lines every few rows and the ground with four rows of dashes: stripes across
the whole view. Now the land is moonlit in a fine stipple that rides with it, densest at the ridge,
brighter on the slopes facing the moon, with snow on the high peaks; the ground is gravel drawn out
by the speed. The train a drop sends past has an engine (sloped nose, lit cab, headlamp, grilles,
pantograph) and carriages with lit windows and people in some, doors, a belt, bogies and wheels,
bellows between them and a tail lamp. It takes 3 seconds to go by instead of 1.8, so you see it.
The tablet draws the same.

**The fine scenes hold 30 pictures a second (2026-12-03).** With pixels on, Vinyl, Accelerando,
Spider Lily, Higanbana and Breakers came out at 15 a second, Lanterns and Lighthouse at 18 to 26,
with the computer two thirds idle. Two rules cut the rate twice: a slow mode painted only every
other tick, on top of the picture schedule that already decides when a picture goes; and the
frame pacer came down six frames at a time, so after a switch it took seconds to settle, and in
between the ticks came too fast for the picture and skipped. Now all of them hold 30. Profiled
on a maximised 190 x 50 window with sixel at fine detail.

**Arc Storm flashes (2026-12-01).** The lightning hung on screen like neon and jumped every half
bar. Now a strike flashes and dies away, and the arcs crawl between strikes. **Night Train** holds
40 to 60 pictures a second whatever the frame rate setting (it gave 22 at fine detail), drawn at
double detail. The settings note and the debugging guide say which modes keep their own rate.

**Accelerando by the tempo (2026-12-01).** A day a minute to ordinary music, racing up to eight
times on songs of 180 BPM and over; builds and drops hurry it only on fast music. A pause no longer
sends the sky back to dawn. **Skyline:** no dark dot in the moon, and the plane is a plane, not a
block. **Lanterns:** the moon keeps its size under the scenic swell.

**Mode tuning by family (2026-12-01).** The scenic modes (the lofi group) follow the music's own
level, so a quiet piece moves them as a loud one does: a swell rises, holds, and fades over a
second or two, and a kick breathes in and out within its beat, where before every hit flickered
and was gone. The wild modes slam harder the faster the song: calmer at 100 BPM, hardest from 160.

**Minimal banners are glass (2026-12-01).** In the minimal style a note is the words alone on the
mode, bottom right: no box, no countdown bar, no strip. The picture runs up to every letter; each letter's
cell takes the picture's own colour under it, darkened only as far as the letter needs to read. Warnings and errors keep their box. Name cards are pixel blocks, one look for all.

**Word pop "jump" on the desktop (2026-12-01).** As on the Android app, and the default on both:
the word the sweep reaches hops up and glows, and a kick swells the sung line a touch. Smooth
text only; the terminal style glows.

**Linux: no hang or abort at exit (2026-12-01).** With audio recorders still open at exit, the
process could wait forever or abort: the audio library's exit step needed a lock an open
recorder held. Every recorder is closed first now. The Linux test run exits again.

**Lyric Line's spectrum backdrop works with real text (2026-12-01).** The setting did nothing
once the words were drawn as smooth text: the faint bars now sit under them.

**Panels read better (2026-12-01).** Every panel's key line shows its keys as small caps in the
theme's accent, on a row of its own. The blank row above each explanation is gone, short panels
end where their words end, and a long explanation is no longer cut off.

**No more double-size panel text (2026-12-01).** With a big lyric line on screen, opening a panel
or switching lyrics to smooth left two rows double size: the panel's text there came out doubled
and shoved left.

**Every name card has its own font (2026-12-01).** A mode's name card font had to fit the card,
or it quietly fell back to a shared one, so many modes looked alike. Each mode now has a font
that fits, and no two modes share one. Variations of one mode (the Chladnis, the Kaleidoscopes,
the lyric modes) share a font and each moves its own way.

**The words leave during an instrumental (2026-12-01).** A sung line stays a moment, then three
dots fill until the next words. Before, the last line sat there for the whole break.

**Font styles (2026-12-01).** Real-text lyrics take a style by name: clean, bold, rounded, serif,
handwritten, pixel, terminal. The face follows the song's script. A mode that a style does not
suit says so and shows clean. TTY has its own, pixel by default. The **lyric text** setting is
gone: **terminal** is what grid was.

**TTY's real text is a pixel face (2026-12-01).** On the desktop TTY now types in Press Start 2P.
Lines in letters it does not have are typed in Consolas.

**Timed words win, whatever their script (2026-12-01).** In lyrics script **original**, a song
whose only timed copy was in Hindi letters showed untimed Latin words instead, spread evenly over
the song, lines ahead of the singer. The timed copy is taken now and written in Latin letters.

**Real text for lyrics on the desktop (2026-11-30).** Lyrics, Lyric Line and TTY now write as the
Android app does: smooth text in the system's fonts, every script shaped (Urdu and Arabic joined
and right to left), a sweep to the pixel, the word and chorus glow, the dots, the progress bar and
the paused drift. Needs pixels on sixel, on Windows. New setting **lyric size** (normal to huge);
which letters are used is set by **lyric style** (see above).

**The beat clock holds its place through loud off-beats (2026-11-29).** The clock re-read where
the beat sits four times a second and followed most of whatever it read, so a few bars of loud
off-beats could throw it half a beat out. A jump bigger than 0.4 of a beat must now be asked for
16 times running, four seconds, before the clock moves. On 171 songs beats lit went from .818 to
.830: 18 songs better, 4 worse. Where the clock really is half a beat out, putting it right can
take those four seconds longer.

**Maelstrom on the tablet's GPU (2026-11-29).** The tablet now keeps the fluid itself: every step
of the sim is a shader pass over float pictures, on the same 96 x 54 grid in the same order, and
Python sends only the music, a hundred-odd numbers a frame. Its share of a frame went from about
7 ms to 0.3, the mode holds 120 fps, and the dye is drawn smooth at the screen's own detail
instead of in dots. The terminal is as it was.

**Rainbow on the tablet's GPU (2026-11-29).** Under an animated theme every GPU mode fell back
to the CPU's cells, and Crosscurrent, drawn by the GPU, showed no rainbow at all. Now the shader
that colours the frame turns the loop itself, so rainbow looks as sharp and runs as fast as any
theme. Found on the way: the tablet's GPU works some of that sum in 16 bits, where the column
times 64 overflows at column 1024 and the rest of the screen went black. Divide first.

**The mode families are gone (2026-11-29).** Folding the groups into nine families was a bad
trade: it moved modes about and changed how some drew. The picker, and the tablet's, list and
label the modes by group again. Tunnel, Tunnel In and Warp stop slamming on every beat; the wild
group and Crosscurrent still do. The rainbow lies on each mode as before.

**Needle on react beat (2026-11-29).** The new beat lifted the left and right levels, and
Needle's biggest move came 80 ms after the beat. It takes them as they come now.

**React to beat remade: once a beat, on time (2026-11-29).** The old one fired the modes on loud
accents, which landed near about one beat in four, late, and left the bars as they came. Now the
hit that lands with the beat clock pops the bars and fires the effects, once, and the picture is
calm in between. Bars on 32 songs: jumps on .92 of hand-tapped beats against .89, 5 ms after
against 36, and the beat stands out about three times as sharply. Effects fire on most beats now,
several times as often as before. It trusts the beat clock, so a song the clock reads half a beat
out pops rarely.

**Glide remade: pop, swell, float (2026-11-29).** The old glide smoothed the rise twice and fell
for most of a second: a kick showed half its height, late, and was still up when the next one
came. Now a big hit is up on the first frames at full height, a small one swells softly, and a
bar holds, then drops under gravity in about half a second, sooner on a fast song. The shape of
the fall is cava's. The wait for an accent is gone. Judged by eye against the old one. Measured
on 32 songs with react beat it catches more beats than before (.54 to .66 hand tapped, .42 to
.53 on pop playlists); with react hits about the same share, 8 to 13 ms later, and the picture
now moves more between beats. Android too.

**The maker's setup reacts to hits (2026-11-29).** It handed a new user motion glide and react beat.
On 171 songs that pair caught about half the beats, about 60 ms late. snappy with hits caught nine
in ten, 6 ms late. The setup now says snappy and hits. Your own settings are not touched.

**Pixels keep their detail, and the lyric modes show their words (2026-11-29).** Three faults, all
with pixels on. Fine scenes fell to the coarse picture and stayed: a paint over 20 ms for half a
second stepped a mode down until pixels were chosen again, and Breakers needs 20.4 ms on an idle
machine. The limit is 30 ms (what 30 pictures a second allows) and a step down lasts one visit.
Lyric Line, Lyric Gonio and Hollow showed nothing in native script: the line is printed as the
terminal's text, and the frame went out as an image. Such a frame goes as cells now. And Retro,
filed with the wild rides since the families, slammed on every beat: it is a night scene.

**Constellations on the tablet with fine lines (2026-11-28).** It was coarse, as Crosscurrent was.
Its lines were a design dot thick (11 px on the tablet) and a line's end stars lit a square cell.
Now the lines are a third as thick, the stars smaller and always round (`GPU_THIN`, head slot 4).
The chart is the same: Constellations places its stars by the grid's area, so a 3x grid would have
been a different sky, eight times the stars. Star Trails needed nothing: its exposure is already
drawn at the screen's own detail.

**A learned beat detector, for a personal build (2026-11-28).** spektr can keep time on a small
network as well as its hand-made onset signal: `spektr_audio/audio/learned.py`, trained by
`tools/learnbeat/` against Beat This! on your own songs. It runs only when `learned_beats.npz` sits
in the config folder; releases ship none, so for everyone else nothing changes (the analyser's
frames are bit for bit the same). On 41 held-out songs, mixed 3 to 7 with today's signal, beat F
against hand taps went from 0.75 to 0.87; two songs got worse, so it is not on by default.
`SPEKTR_NO_LEARNED=1` switches it off.

**The wild modes stop bouncing to the tempo (2026-11-28).** Some wild modes only bounced, tied to the
high BPM. Measured on five songs: the slam held the whole picture zoomed
for about 240 ms of a 385 ms beat, and Twin Storms' spin was set by the BPM, so a fast song was one
fast blur. The slam now lasts 45 ms at most (was 70): whole-picture zoom time down by about 45%
(Void: 68% of frames to 39%). Twin Storms spins by the song's section, not the tempo. Arc Storm's
arcs nobody struck hold their shape for half a bar (a bar when calm), not an eighth. Sizing each
beat by the kick heard at it was tried the same day and reverted: on a rolling bassline the low
band fires every 16th at one strength, so the size was noise and slams shrank. The beats missed on Into
the Void are the beat clock locking the off-beat; that is the tracker's job.

**Crosscurrent on the tablet at 3x detail (2026-11-28).** It was coarse. Its shader worked out one
dot per tablet braille dot and drew each as a big disc. The bridge now builds it on 3x the dots
(GPU_FINE, as the new scenes); lines stay a dot wide, so a third as thick, and the lengths it keeps
in dots (the hole, the strobe's dashes, the inner spokes) grow with it, so the tunnel keeps its
shape. Discs a third the size.

**Accelerando runs at the song's tempo, smoothly (2026-11-27).** It moved time a step on every
beat, eased in 70 ms: the sun, moon and stars jumped. Now the same
step a beat is spread evenly over the beat, so the sky turns at a speed set by the BPM, a fast song
fast and a slow one slow; with no tempo, as at 100 BPM. Builds, drops and the new dawn after a rush
are as before.

**The four new scenes on the Android GPU (2026-11-27).** Night Train, Accelerando, Spider Lily and Higanbana were desktop-only; on the tablet each now
runs in a shader at the screen's own detail, 60 fps, 1.8 ms a frame, Python's share down to 0.5 ms.
Accelerando's stars turn round the pole with whole trails, each read from its own ring. Spider
Lily's flowers go as strokes over a riverbank shader, all of them drawn at once (19 ms a frame
one by one, 4 ms together). Higanbana's 3D flower goes as lines, kept once open, each end lit by
the beat's wave as its dots are. All four at 60 fps on the tablet; the dot pictures are unchanged. On
the tablet the lines came out big and thick. Built on the tablet's own dots (226 x 136) a dot is 11 px.
The bridge now
builds these four on three times the dots each way (`GPU_FINE`): about what the terminal draws
them at, lines a few pixels thin, the far lilies and the stars fine. Still 60 fps. Higanbana, which only glows with the music,
goes to 5x and 16 segments a curve: every petal's rims and veins drawn as separate fine lines. And
Lanterns' ridgelines on the tablet go from 22 px bands to about 7 px.
Wires and roofs are smooth curves and lines are a few pixels thin, where the dot picture made them
11 px bands.

**Swarm: a morph where the dots fly (2026-11-27).** Instead of drawing two pictures and dissolving one
into the other, move half the old picture's dots and draw only the
rest. Settings, morph: swarm (`--morph swarm`). At the switch, half the old picture's dots (an even
half, in blue-noise order) take off left to right, arc, and land on the new picture's dots, the
leftmost ink on the leftmost ink, so the shape travels across. The other half fade where they
stand, and the new mode draws in around the arrivals. The old mode is not drawn at all during the
morph: its last picture is read once at the switch, so a switch costs one mode's frame, not two
(1.2-3.8 ms a frame at double detail, the same as clean). Dot pictures only; a switch to or from a
text or block mode morphs the clean way. Clean stays the default.

**The name card and the splash turn in the rainbow again (2026-11-27).** Since the rainbow stopped
rebuilding the palette every frame, the cards drawn outside the picture read the paint table as a
plain ramp and stood still in a few fixed colours. They go through `Palette.lit` now: a hue per
column, turning with the picture's.

**Slow songs are no longer read at double speed (2026-11-27).** A third of the tapped pop songs
came out at double tempo: an 80 BPM ballad with hats on the eighths read as 160. Double time still
lights every beat, so the score hid it, but with beat first every off-beat hit got through too, and
the beat stood barely twice as tall as the off-beat. Now a fast reading (140 BPM or more) is halved
when nothing pulses under it (half its period is the sixteenths of a slow song, not the eighths of
a fast one), every other pulse stands clearly taller, and the shorter pulses are steady. On the 22
songs that changed, the beat stands out of the off-beat 3.9x, was 2.0; 1-4% fewer beats show,
because fewer off-beat hits punch. The same idea went into the tempo score itself: a beat has its
eighths under it, a dotted-eighth pulse has nothing there, so a 90 BPM song is no longer read as
120 (4:3; it was on 5 songs). 100 pop songs: right tempo on 79, was 61; double on 18, was 32 (the
4:3 songs went to double, which lights every beat); 4:3 on none, was 5; beat F 0.70 -> 0.81.
Notes in `docs/code-notes/spektr_audio/audio/tempo.md`.

**The beat lands a frame sooner (2026-11-27).** The hit detector waited for each attack to peak
and then a hop more to be sure: a kick came out 18 ms late, just past a 60 fps frame, so the
picture showed it at 33 ms. cliamp showed it at 17. Now a band fires the moment its rise clears the
threshold, and its light grows to the peak's a hop or two later. Same hits (F within 1% on the acid
bench), 10-13 ms sooner at every sample rate. On 24 real songs against hand taps the picture
answers the beat in 3 ms (median, was 11.5; cliamp 10), the beat stands out of the off-beat 6.4x
(was 4.3; cliamp 1.9), and the bass catches 84% of kicks (was 81%; cliamp 73%, cava 62%).

**spektr knows where it runs (2026-11-27).** Four bits of code each guessed the terminal on their
own: the doctor, the glow, the double-size lyric rows, the sixel tricks. Now one module does it
(`termenv.py`): the terminal (Windows Terminal, Windows Terminal as the default terminal, the old
console, VS Code, WezTerm, kitty, Ghostty, mintty, Konsole and more), the shell, tmux or screen,
and ssh. It reads the variables terminals set, then the processes spektr was started from. The
shell used to be read off `PSModulePath`, which every child of PowerShell inherits, so cmd opened
from PowerShell was called PowerShell. Under tmux the terminal was called "tmux". Over ssh the
glow tried to edit a settings file on the wrong machine. All fixed. The doctor now writes its fixes
in your shell's own syntax (`$env:X='1'`, `set X=1`, `export X=1`, `set -x X 1`), and says when you
are on ssh. And spektr refuses to start, with a sentence saying why, when it has no console to
draw in or read keys from (output piped away, or an old mintty without a pseudo console), instead
of an app nobody can see or quit.

**The rainbow keeps the light (2026-11-27).** A mode says how bright a cell is with its colour
index. The rainbow put the hue on that index, so the brightness was gone: the stars shone as bright
as the moon, a fading trail changed colour instead of going dark. And it rebuilt the palette and
repainted the whole screen every frame. Now the rainbow paints through a table of 16 hues, each in
15 steps from dark to pale, the way every other theme's ramp runs: a cell keeps its brightness and
takes its column's hue, the hues sliding sideways in time. The fields (Plasma, Chladni, Dither,
the hearts) and the wild rides keep the old flowing loop, which is their look, but in whole steps.
No more full repaints: with text, 117-136 KB a frame went to 20-42 KB, the main thread from 41% to
25%, measured live at 190 x 50 and 144 frames a second. Android keeps the old rainbow for now.

**Audio comes back by itself (2026-11-27).** If the device under spektr died (a USB DAC reset,
Bluetooth headphones switched off, the laptop asleep) and came back with the same name, spektr sat
on the dead stream for good, saying "nothing playing". A loopback pushes sound even in silence
(47,600 samples a second, measured), so a stream that pushes nothing for 2 s is dead: spektr says
so and opens the device again. With no device to open at all it looks again every 2 s, instead of
giving up once. Also fixed: the "manual pick" status printed `{self._skip + 1}` instead of the
number.

**Scenes no longer forget themselves on their first frame (2026-11-26).** A mode's scratch
(`ctx.scratch`) drops what was built for another size when it builds something new. Its test for
"another size" also caught the modes' own named state, so the first new scratch key (the hit lights'
on a mode's first live frame) threw away Lanterns', Skyline's, Lighthouse's whole scene and the
music it had heard: every switch into a scene rebuilt it on its second frame, 50-80 ms at fine
detail, and lanterns already in the air vanished. Only size-keyed scratch goes now. Measured switch
into Lanterns, worst frame: 80 ms -> 13 ms.

**Smaller fixes (2026-11-26).** Each detail (plain, double, fine) keeps its own copy of a mode's
working memory. Morphs run at double detail at most: the morph's tables at fine detail were 30 MB and 90 ms of work for a second of morph.
Lighthouse's beam is worked out only where it shines (21% faster; behind the lamp a width below zero
divided by zero). Vinyl lights its grooves band by band (49% faster) and keeps only what a frame reads (54 MB -> 22 MB at fine detail); Crosscurrent lets go of the tunnel geometry it is built from (7 MB) and Lanterns turns its water
rows as slices (25-30% faster); both pictures are the same to the dot.

**A steadier beat clock (2026-11-26).** Beat first dims what falls between the clock's beats, so
a clock off the beat dims the real ones. Scored on 117 hand-tapped songs (the tracker replayed on
what it heard, tuned on half, checked on the other half): the phase comb now looks back 8 s with a
slower fade (was 4 s), and the clock follows it more closely (gain 0.7, was 0.3). Pop, share of
tapped beats the clock lights: median 0.885 -> 0.931, mean 0.77 -> 0.82, songs under half lit
18 -> 12; beat F 0.655 -> 0.700. The held-out half moved as much as the tuned half. Left: a few
songs locked half a beat off all song, and a few at 4:3.

**Scenes at the tablet's detail (2026-11-26).** On the tablet the GPU draws the scenes at 1 to
1.7 screen pixels a dot; in the terminal, with pixels on, they stopped at double detail, 4 x 8
dots to a cell, about 2.5 pixels a dot. Lanterns, Skyline, Lighthouse, Breakers and Vinyl now go
to 8 x 16 dots to a cell where the cell has the pixels for it (8 x 16 or more): smooth ridges,
thin glass, finer haze and grooves. Cost at 190 x 48: 5-15 ms to draw, 3-5.5 ms to encode, frames
70-100 KB (Vinyl 210 KB) against 45-60 KB before. A scene slow at that steps down to double, then
single. Snow, Rain, Ember and Static Shooting Star stay at double: their flakes, drops, sparks and
stars are sized in dots and shrank to specks; the GPU keeps them their size.

**The slam no longer bends thin lines (2026-11-27).** Under pixels Crosscurrent's spokes broke
into stair-steps on every slam: the punch moved whole braille cells, doubling and dropping them.
Now it moves dots (render.zoom_braille, one pass in C with a numpy twin that gives the same
dots), and the colour flare is a table by colour when the whole picture lifts alike (hit_lift,
same steps). The slam costs 1 ms a frame at double detail, 4-5 at fine.

**The wild family slams on every beat (2026-11-27).** For rave, EDM, acid and metal. Measured
first on three synthetic loops (rave 150, acid 135, metal 175): most wild modes caught under
half the beats on acid and metal, Crosscurrent and Warp under a third anywhere, several peaked
40-67 ms late. Now a slam laid over every wild mode (``wild_slam``) on the family's beat
(``wild_beat``): the picture punches out from the middle and its lit cells flare up the ramp,
downbeat harder, drop hardest, spent within a third of a beat. Sub-families slam their own way:
storms punch and jolt sideways, rides surge with a bigger punch, games keep their grid (no zoom)
and flare and bump. Crosscurrent, the flagship, punches hardest and also takes the beat into its
own motion: a surge, a spin kick, a sweep round the spokes (a sweep, still never a strobe).

The beat is the beat clock's. Against 115 hand-tapped songs a kick-chasing lock built on the
synthetic loops lost badly on real music (0.30 recall, 0.41 precision on the 200 BPM songs,
against the clock's 0.56 / 0.97); the clock gives 0.84 / 0.69 overall, 0.84 / 0.83 at 125-170
BPM. Doubling when the clock halves a very fast song was tried and dropped: the half-beat drums
could not tell those two songs from busy 100-125 BPM ones, and precision there fell 0.77 -> 0.63.
Whole cells move, not dots: 2.4-3.4 ms a frame at fine detail.

**Families and sub-families (2026-11-26).** Eleven groups had grown up one mode at a time, some
small, some grab-bags. Now nine families, each split into sub-families (modes/families.py):
meters, traces, particles, fields, wild, night, lyric, jp, toys. The picker sorts by them and
labels each mode with its family and sub-family; the tablet sections its modes by family. How a
mode reacts is unchanged: that still goes by its old group, until a family is tuned.

**Pixels stay pixels with a panel open (2026-11-26).** Opening the mode picker, settings or help
turned the picture to text until it closed: any panel handed the whole screen to Textual, a rule
from the first direct writer, before pixels and before banners learned to share the screen. Now
an open panel's box is cut out of the picture like a banner's (``banner_regions``), the picture
is written round it as pixels, and ``_direct_region`` no longer takes a full-height side panel
for chrome along the top (that shrank the picture to nothing).

**Higanbana (2026-11-26).** One big red spider lily, built in 3D (seven florets, 42 crinkled
petals drawn as rims, midrib and veins, 49 stamens with crescent anthers, a tubular stem, bracts)
and projected, the far side fainter. It opens from a bud over 8 s when it comes up, and again
each time it is come back to; then the music is its light: loudness from ember to full red, a
wave of light up the stem and out to the anthers on every beat. Once open its dots are kept and
only the light is worked out: 2.6 ms a frame at fine detail; while opening it redraws 15 times a
second at 12.6 ms. Desktop only.

**A spider lily scene (2026-11-26).** Spider Lily: red spider lilies on a riverbank at night
under a big moon. Twelve buds, one a note: a melody note unfurls its flower, petals curling back
and stamens sweeping out, open for 24 s, then it folds. Every beat rolls a sway across the field
and pulses the stamens; a drop throws a gust that bends the field and lifts 70 petals into the
sky; the current carries a fallen flower past now and then; the chord warms the moon and the far
bank. Drawn as strokes laid brightest-last, 11 ms at fine detail at 190 x 48. Desktop only.

**Two new scenes: Accelerando, Night Train (2026-11-26).** Accelerando makes the music the clock: every
beat moves time a step, eased in 70 ms,
so the sun jumps along its arc and a pillar's shadow ticks round a dial; a build hurries time, a
drop sends days past, the sun drawn into its arc and the stars into rings, then time settles on a
new dawn. Each frame is a 0.35 s exposure, light averaged, so it never flashes. Night Train: a
window with rounded corners on moonlit hatched hills, a black fir wood, a village whose windows
the notes light, a pole through the middle on every beat and a rail-joint jolt, a train past on
the drop, a stop in silence. Both draw at fine detail (10-14 and 11 ms at 190 x 48) and are
desktop only until they have GPU shaders.

**Scenes no longer jump when a morph ends (2026-11-26).** Each detail keeps its own copy of a
mode, and a morph ran at double, so a fine scene morphed in from its double copy and then handed
over to its fine copy: a different lake, other lanterns, the moon somewhere else, and on Wave to
Breakers a 202 ms freeze while the cold copy built. Now under pixels every mode is drawn at its own
detail in a morph too and brought down to the morph's; a scene stepping down from fine for being
slow starts over instead of waking an old double copy. No second copy of a scene is kept or
warmed: 23 MB less with scenes as neighbours. The fold from fine to double (``sixel.halve``) goes
by table, 12.7 ms to 2.3, the same dots. A morph frame into a scene costs what a fine frame of it
does, about 20 ms, against 8 before.

**Stars stay stars at fine detail; Lanterns' night waits for music (2026-11-26).** Stars were
picked one dot in so many, so fine detail drew four times as many, each a quarter the size: the
sky turned to dust. Now Lanterns, Skyline, Lighthouse and Breakers pick their stars (and Lanterns'
moonlit range, Breakers' sand) on a block grid, one dot a block up to double detail, 2 x 2 at
fine, each block lit whole. Double detail draws the same picture as before, dot for dot. And
Lanterns puts its night out after 1.5 s of silence: the moon, its halo, the stars and the moonlit
range fade over a second; the ridges stay. Sound brings them back in half a second. The tablet's
shader does the same.

**Retro plays the beat (2026-11-26).** Retro barely moved on the beat (live, 156 BPM EDM: 1.13x
more motion just after a beat than before; cliamp's Retro 1.67x) and peaked 110-150 ms late: the
sun's stripes slid and the floor scrolled at a steady speed, and a kick only sped the scroll up a
little. Now, with a tempo, both move in a step on each beat, eased in 70 ms, and rest between; a
kick adds to the step; a drop lurches the floor two lines at once. Live: 1.53x, beats hit 84%
(was 63%); on the acid track 1.93x and 99%. Without a tempo it slides as before. A flash on the
kick was tried and left out: its fade blurred the step. Modes can now see drops (`ctx.drops`).

**On the beat, not between them (2026-11-26).** The engine fix made the EDM test songs hit hard,
but an offline probe over every mode (three hand-tapped pop songs plus the two EDM tracks; how much
more the picture changes just after a beat than just before) showed the hits path flickering the
modes between the beats: 28 of 80 modes were worse on pop than 0.6.0. Two causes, neither the kick
boost: big hits fired mode effects on off-beat hats and snares, and the modes' hit lights (kick
pump, hat glitter, heat, needle shine) lit just as bright between the beats as on them. Now, when
there is a tempo, a big hit fires effects only within 15% of a beat, and every band's light keeps
all of it near the beat and fades to 30% between beats. Median beat contrast, pop: 1.34 at 0.6.0,
1.24 before, 1.48 now; EDM 1.20, 1.17, 1.31. Beats with a clear jump: 49% at 0.6.0, 65% now.
Modes worse than 0.6.0: 4 of 80 (pop). Detail stays; it is just second to the beat.

**The beat and the drop, in the engine (2026-11-25).** A friend watched spektr and said it missed
the beats and the drop. Measured side by side with cava and cliamp, same songs, same speakers,
same maximized terminal: on a 156 BPM EDM track, cliamp's Bars moved 3.3x more just after a beat
than just before; spektr's Bars 1.05-1.27x, and less after the drop than before it. The cause was
the engine, not the modes. The bass bars come from a 170 ms window, which smears a kick to
0.1 dB of swing (a 21 ms window shows 10 dB); the auto-gain doubled the gain through a quiet build;
glide's 0.75 s fall was longer than a beat; and no drop reached any mode. Now, with react hits:
each bar carries how far its last 21 ms stand over its own window (`Frame.transient`); the bars
fall within half a beat when there is a tempo; a drop detector (the bass back at full after
seconds away, `BassReturn`) gives every mode a full-strength beat and a flash; and the auto-gain
climbs 2.5x slower. Offline, glide, bass bars: beat swing 0.28 -> 0.48, rise across the drop
1.54x -> 1.69x. It finds the test track's three drops 70-150 ms late and fires about once in two
minutes on pop. React beat is the old picture, as before.

**Listening checked (2026-11-25).** Live, sixel and glow, 190x50: blocks every 10 ms, none
dropped by Windows, no analysis skipped, analysed 4 ms after landing, drawn 6 ms after. One bug
found: on the default output spektr never noticed the default change (headphones to speakers)
and kept listening to a silent device. It checks once a second now and follows.

**New: the source page, and the microphone on purpose.** Settings, **source**, →: listen to
system audio or a microphone, the default device or one by name. The microphone is for a
podcast or a room, spektr as the picture behind people talking. On it the bars span the voice
(80 Hz to 6 kHz), the gate learns the room's hum, and there is no tempo, beat clock or drop.
It opens only when picked there. Two new settings: `source`, `source_device`.

**New: ASCII Orb.** A ringed globe turning in space, all in ASCII, and it never stops moving. The
face is shaded by a density ramp, the edges by characters picked by their shape. A kick swells it,
flares the rim, shoves the spin and throws a shock ring; the spectrum bulges the rim; the bass
widens the ring. About 4.5 ms a frame at 190x50. Desktop only for now.

**Pixels: the heavy modes are faster.** Live at 190x50, sixel at double detail, glow on:
Scatter 31 -> 38-41 pictures a second, Radial 49 -> 56, Arcs 51 -> 55, Pulse 41 -> 41-45. Two
changes, both proved to draw the same picture: the dot kernels every dot mode ends in (braille
packing, the colour per cell, the sparkle hash) are in C now (`render/_dots.c`, numpy where there
is no compiler), and the sixel encoder no longer scans a colour's empty lead pixel by pixel (same
bytes). Flame is unchanged (36-41 across runs): its cost is its own float maths.

**Lyrics in the song's own script, on the desktop too.** Settings (`c`), **lyrics script** has a
third choice: **Native script**, as on Android. The words come in the song's own letters, and the
scripts a cell cannot hold (Hindi, Tamil, Malayalam, Bengali, Arabic, Persian, Urdu, Thai,
Georgian...) are printed by the terminal itself as real text, over cells the mode left empty. The
terminal joins Indian letters. It does not join Arabic or turn it round, so spektr does both:
each letter becomes its joined form and the line is printed turned (`rtl.py`). Lyrics, Lyric Line
(double size), TTY and Bootleg draw it; the sung part lights as it is sung. **Native letters** (convert) writes romanised Indian
songs in their own script, as on Android. Original letters stays the default; going in or out of
native looks the song up again. Limits: Windows Terminal draws Tamil and Malayalam tight (a
letter cluster gets one cell); while a panel or banner is open the native lines fall back to
Latin letters; Lyric Rain and the two Lyric Gonios draw in dots, so Latin.

**Lyrics: the stray letters are gone.** A Japanese, Chinese or Korean song could leave letters
scattered over the screen for seconds after a mode switch. The morph moved a wide letter without
the empty cell that goes with it, the terminal pushed the rest of the row one cell over, and
spektr's idea of the screen went wrong. Every frame is mended now; it costs about 40 us.

**Lyric Line: Japanese, Chinese and Korean big.** No font has those letters, so the line came out
in small plain type in the middle of the screen. Now the terminal prints it as text at double
size (Windows Terminal), swept as it is sung. In native script, Hindi, Arabic, Thai and the rest
go the same way instead of "cannot draw yet".

**TTY in native script.** The line being sung in Hindi or Arabic was written into the cells,
which a terminal cannot show; now the terminal types it out, letter group by letter group.

**Native lines sit where they should.** spektr asked Windows Terminal how wide its lines are in
17 scripts and counts the same way now: right on 35 of 39, a cell out on the rest. Hindi lines
were up to five cells off centre.

**Android: Lanterns, Breakers, Lighthouse, Skyline, Static Shooting Star, Vinyl and the whole cosmos family at the screen's own detail.** The tablet drew Lanterns with a third of the
terminal's dots and spent 4 to 7 ms of Python a frame on it. Now the engine only follows the music
(0.4 ms) and the tablet's GPU draws the lake from the same formulas at two screen pixels a dot:
crisp ridges, a round moon, small soft lanterns and their trembling reflections, at 60 fps.
Breakers and Lighthouse too: the rollers, the moon's path, the tower, the beam and the ships at
the screen's detail. Skyline's town is built once at five times the grid and kept on the GPU; only
the windows' light and the moving parts cross each frame. Static Shooting Star's trails are
thin straight lines now, worked out on the GPU from twelve numbers a meteor; Shooting Star shares
that. Supernova's flash and shell, Constellations' stars and lines, and Star Trails' long exposure
(kept by the GPU itself, faded and added to every frame) are drawn at the screen's detail too.
Snow falls as particles drawn by the GPU: six-armed crystals near, soft flakes behind, dots far
off, each between dots where it really is, over drifts that lie smooth. Rain too: fine streaks,
splashes, and the glows behind the glass as soft gradients. And Ember: a smooth coal bed, its
haze, sparks with a halo. All nine lo-fi scenes are now the GPU's. Then the fields: Plasma, the
three Chladni plates (smooth glowing nodal lines where the cells rounded them) and Kaleidoscope,
whose glass the GPU cuts itself, so its edges are straight at any detail. Valentine's hearts and the
Lockets' rings are smooth curves.

The tunnels, Warp, Auroras and Retro draw on the GPU too: the pipe and its ribs per pixel, stars
with streaks, a ribbon that sways smoothly, a sunset floor that scrolls smoothly; Radial's spokes and Arcs' rings;
Riptide's currents and Twin Storms' streams.

**Locket Beat: the rings fly off the screen.** They ended at 1.3 heart radii and faded out before
the edge; now they run past the farthest corner (terminal and app). The other lo-fi scenes follow the same way.

**Android: GPU scenes fit the screen they are on.** The dot size starts from the screen's pixel
count and then follows what the scene costs the GPU, timed every frame: finer on a fast GPU, coarser
on a slow one or at a high frame rate. Settings, picture, scene detail: "auto" does that; "sharp"
(one pixel a dot), "balanced" and "light" fix it.

**Android: a GPU test.** Settings, device, gpu test: every GPU mode plays a few seconds, and a
row each says whether it held the frame rate, at what detail, what it cost the GPU, and, when it
drops frames, whether the chip or the engine is the limit; then the scene detail that suits the
device. On the tablet at 60: all 37 hold it. At 120: three coarser, one (JP Drift) dropping, and
the engine's fault, not the GPU's.

**JP Panel back in cells.** As styled cells it lost its details; it is drawn as the terminal draws
it again.

**Android: JP Chords and JP Tracker drawn by the GPU.** Their glyphs become shapes at
the screen's own detail: lamps and blocks merge into solid rounded shapes with a bright core,
the lines are thin rules, notes are long rounded bars; the words (lane names, chords) are drawn
over them in the app's own font. Six of the seven JP machines are on the GPU; Panel stays in cells.

**Android: JP Sequencer drawn by the GPU.** Sixty-four rounded pads lit like a controller's:
full with a bright core, half from the foot, a glowing foot bar, a dim dot; the playhead's lamps
above. The pads' states are the glyphs' own, checked frame by frame. Python 1.9 to 0.9 ms.

**Android: JP Pulse drawn by the GPU.** The ring of spokes at the screen's own detail: each
band's bulbs ring segments lit in their zone, the peaks thin glowing arcs, the unlit bulbs dark
lenses, smooth spoke edges. Python's share fell from 2.6 to 0.8 ms a frame.

**Android: JP Bars and JP Drift drawn by the GPU.** Every bulb is a lamp now, at the screen's
own detail: rounded, lit in its zone with a brighter core, unlit ones dark lenses, the peak lamps
and caps slim bars. Python sends a byte a bulb, exactly the terminal's glyphs (tested frame by
frame), and its share fell from about 2.5 to 1.3 ms a frame.

**Android: OLED protection.** The picture, the controls and the words drift together a few
pixels (3 dp) on a slow orbit, a pixel every several seconds, so the still parts of a mode never
sit on the same pixels for hours. The renderers offset their draw to the screen (the Kotlin
scenes through a shader offset); Compose moves the deck and the lyric overlays the same amount.
Measured on the tablet: town and deck moved the same (-2, +4) px in a minute. Settings, oled
protection, on by default.

**Android: Needle drawn by the GPU.** The meter was typeset from dots, bars and blocks; now a
shader draws it at the screen's own detail from the same numbers: a thin arc, the red zone
bolder, the six ticks and finer ones between, a tapered needle, the peak flag, the pivot. The
ballistics stay in Python (`_needle_advance`), shared with the terminal, whose picture did not
move. 60 fps on the tablet, 3.4 ms of GPU, 0.4 ms of Python.

**Android: the home screen is a screensaver.** It keeps the screen awake (it did only while
capturing, so the tablet slept on home), and after 20 seconds untouched the name, the deck and
the hint fade out and the mode rises from 35% to 70%: nothing still on an OLED for hours. The
first touch wakes it and presses nothing. Settings, screensaver, on by default.

**Twin Storms: the left storm is as bright as the right.** It sat at 0.22 against 0.45 and all
but vanished on the dimmed home screen; now 0.38 against 0.45, a shade apart. Golden prints for
Twin Storms updated (tests/golden.py --update; no other mode moved).

**Android: the flat modes breathe on the home screen.** Before capture there is no sound, and
Bars, Bricks, Columns, Ladder, Mirror, VFD, VU, Needle, Gonio, Gonio Beat, Warp, Twin Storms, JP Bars
and JP Drift lay dead still. On home they get a faint slow drift instead of silence (spektr_idle): the
bands swell a little, a small stereo figure turns, no beats. The other modes keep their own
quiet. (A first try played every mode a whole groove; too much, reverted.)

**Twin Storms: a fast song makes an infinity loop.** At 124 bpm or more the two storms join
into one figure-eight, the infinity sign, in about a second, and ride it at the beat's speed: a
beat still whips it round, a fling still throws it wide. When the tempo falls under 114 the loop
lets go over a couple of seconds and each particle peels back into its own storm. Terminal and
app alike.

**Android: one bad frame no longer turns the GPU off for the session.** Switching from a
grid mode to a scene could hand the renderer one frame with no cells; it threw, and the renderer
stopped for good, so every mode after it fell back to slower drawing until the app restarted.
That frame is skipped now, and the renderer gives up only after 30 bad frames in a row. Found
by sweeping all 85 modes at 60 and 120 fps with the theme changing under them.

**Android: the name strikes like a neon sign at launch.** Once the intro hands over, each
character of "spektr" flickers on in its own turn, slow enough to see, one buzzes, then it holds:
about three and a half seconds, once a launch. Characters as each script counts them, so the name
in Japanese, Hindi, Tamil, Arabic or any of its fifteen languages flickers the same way.

**Android: tested on one device, said everywhere.** The README, the Android README, the release
notes and the debugging guide name it: Lenovo Tab P11 Pro Gen 2, 11.2-inch 2560x1536, landscape,
where it looks its best.

**Android: what the GPU needs.** OpenGL ES 3.0, now declared in the manifest. A scene whose
shader a phone's driver refuses is drawn in cells by the engine, where before it went blank; the
doctor lists it. Tested on a Mali-G77 MC9; README and android/README say what a weaker GPU gets.

**Android: landscape only.** The app turns with the device between the two landscape ways, never
upright: the scenes are laid out for a wide screen.

**Swell is gone**, from the terminal and the app, and the terrain family with it. A saved Swell
opens Breakers, the other night sea. On a phone held upright the towers, moons, hills and
buildings keep their landscape proportions and the scene gains sky, where before they stretched
out of the picture (the terminal in a tall, narrow pane too). Vinyl's record stays round on a tall screen instead of standing on its edge.

**Android: the lo-fi scenes draw as one solid field.** Lanterns, Skyline, Lighthouse, Breakers and
the rest drew their dots as separate discs at a third of the desktop's detail, so the sky's dither
read as noise. They are smooth now, like the desktop's pixels: the moon is a disc, the hills are
lines. Turn smooth off for a mode to get the dots back.

**Android: one font picker that knows who draws the mode.** The font sheet opens with what kind
of font the mode takes: real text (drawn by the app, any script), grid letters (drawn by the
engine, Latin) or both (Bootleg). It offers only that kind.

**Analysis runs on 32-bit machines.** The band sums handed `np.take` int64 indices. Where numpy's
index type is 32 bits (WebAssembly, 32-bit ARM), it refused the cast, every hop failed quietly and
the bands stayed at zero. The indices are numpy's own index type now. 64-bit machines do the same
work as before. Found running the engine in a browser.

**Pixels: the dotted strip along the bottom is gone (Windows Terminal).** The terminal's last row
was drawn as text under a picture of pixels. It is pixels now, like the rest.

**Pixels: Textual's repaint and the picture are one frame now.** When a banner, a toast or a
panel made the screen repaint, the picture showed for an instant as text before the pixels came
back. The picture now goes back inside the same frame the repaint is in. Measured on Windows
Terminal: 12 broken frames in 390 before, none in 400 after. First step of a rework of how the
picture reaches the terminal.

**Pixels: a mode switch no longer stutters.** Two causes, both ours. The morph mixed the two
pictures dot by dot; it now mixes a byte per cell and is the same picture for a fifth of the
work. And the next mode was warmed up at the wrong size for pixels, so its first frame on screen
built everything again. Live in Windows Terminal with the glow on, 16 switches: 11 now run with
no long frame, 4 did before. After a second pass 12 do: the old picture is drawn at half rate when
the two modes are heavy, and not at all once the morph has let go of it. Third pass: the first
frame of a switch draws only the new mode (the old one's last picture is still on hand), and a
dots mode next to a text mode is warmed at both sizes, so neither side of that switch starts
cold. The classic morph is twice as fast at double detail (27 ms a frame to 13), same picture.

**Pixels: the frame rate no longer sinks after a few mode switches.** spektr slows its own
clock when a frame takes more than half the time between frames. With pixels it measured that
against the clock's tick, 7 ms at 144 fps, while a picture of pixels only goes out 30-odd times a
second anyway. So a 12 ms frame looked too slow, the clock fell to about 48 ticks a second and
never came back, and pixels, which go out on a tick, went out every other one: 24 a second. Now
pixels are judged against their own pace, a mode change no longer counts against the mode after
it, and the clock climbs back as soon as a frame fits. Live in Windows Terminal, 19 switches:
18 with no gap over 50 ms between pictures, 10 before.

**Pixels: up to 60 pictures a second once a mode is held.** The cap was 30, a guess from the day
pixels went in. Measured, Windows Terminal took 90 a second with glow on and never fell behind; the
limit is the time spektr spends drawing a picture. So through a switch pictures stay at 30, giving
the morph room, and once a mode has held the screen for a second and a half they climb in steps of
6 while a picture still takes under half the time between two. Pictures keep a schedule, so the
cap is the real rate: light modes (Gonio Beat, Orbit, Fireworks, Sonar, Bubbles, Dune) go from 29
to 60 a second, Arcs and Radial to about 50, Flame and Pulse about 40, Scatter stays at 30. A
picture that gets too slow brings the rate back down before the clock is touched. Live, 19
switches: all 19 with no gap over 50 ms between pictures.

**Android: a note the first time lyrics are allowed.** When notification access is first on, a
small pop-up says what spektr reads (the playing song's title, artist and position, nothing else),
what it sends to find the words (title, artist and length, to the lyric sites it names), and
where to turn it off. Shown once.

**New scene: Breakers.** A beach at night, the moon half out of the sea, in the lofi group. A
roller leaves the horizon on every downbeat and takes four bars to reach the sand, so it breaks on
a downbeat; the foam runs up the sand and slides back. Each melody note is a glint on the water,
placed by its pitch. The chord lights the moon's path. With no bar the sea comes in on its own.

**New scene: Static Shooting Star.** The Shooting Star sky over a ridge of hills, in the lofi
group. It listens like Lanterns and Lighthouse. Every melody note sends a meteor across, high
notes high and low notes just over the hills. The chord glows behind the ridge, and the beat
swells that glow. Big hits still throw a cluster.

**Shooting Star takes its time.** The meteors were too fast and too many. Now they fly at about
half the speed, live twice as long so they still cross the sky, leave a longer trail, and wait
three to four times longer between them. Same sky, still in the cosmos group.

**A rare meteor that twinkles.** In both Shooting Star modes about one meteor in eight is special.
Its trail is brighter and lasts longer. It does not fly off the screen: it burns out in the sky,
and where it stops a small four-point star blinks three times and is gone. Fragments never do it.

**Pixels: no more split picture after a mode switch (Windows Terminal).** Switch from a text
mode to a pixel mode and the top of the screen kept the old mode: a red wash, stray dots, a seam
that moved up and down with the music. Cause: Windows Terminal builds a sixel image only from
the first row that has a lit pixel. Above that the cells stayed text cells and kept whatever was
there. Inside the image an unlit pixel came out black, not the theme's background, so even a
clean screen had a two-tone seam. Now every band of the image starts with a run of the
background colour, its whole width. Every pixel is drawn, every frame. About nine bytes a band.

**New mode: Boombox, ASCII art that plays.** A boombox drawn in plain characters. Play music and
it moves: a kick punches the cones, hops the box and sends arcs of sound out of its sides; the
tape turns, faster when it is loud; four dials follow volume, bass, treble and balance; the
tuner's needle sits on the loudest note; the level display shows the spectrum. Stop the music
and it is a still picture. Nothing on it moves by the clock, only by the sound. 3 ms a frame at
190x50. Desktop only for now.

**Under it, a new way to draw: characters picked by their shape** (`render/asciiart.py`). A
character is not a pixel: `_` is ink at the bottom, `'` at the top, `/` runs corner to corner. A
cell is cut in six, the picture gives six numbers, and the character whose own six numbers are
nearest wins. Two contrast passes keep edges sharp. Alex Harri's method ("ASCII characters are
not pixels"). The shapes were measured from Cascadia Mono by `tools/build_ascii_shapes.py`. Any
picture can go through it; Boombox is the first.

**The app's lyric settings, on the terminal.** Settings (`c`) has a **lyrics** row now. Press →
and it opens a page of its own; esc goes back. On it, new:

- **lyric sweep**: smooth (letter by letter), word (each word whole as it is reached), or line.
  Every lyric mode follows it.
- **word pop**: the word the sweep reaches burns at full light, lit a little ahead, then cools.
  In every lyric mode: Lyrics, Lyric Line, Bootleg, TTY, both Lyric Gonios, Lyric Rain. Off
  leaves the sweep alone. The app can hop the word; cells cannot move.
- **A chorus that comes back is lit brighter** each time, up to three times, in Lyrics. No setting.
- **second line**: a reading in Latin letters under a line in another script. Romaji under
  Japanese, Latin under Korean, Russian, Greek. Lyrics puts it under every line. The other lyric
  modes put it under the line being sung: two rows below the big line in Lyric Line, in the
  words' window in Bootleg, after the typed line in TTY (the cursor stays with the words), at
  the foot in Lyric Gonio and Lyric Rain.
- **lyrics timing**: moves the words against the music, 50 ms a press, and it is saved. For a
  Bluetooth headset. `[` and `]` still shift one song by half a second.

The old rows moved there too: lookup, script, align, Lyric Line backdrop and font. Not ported,
because a terminal cannot do them: the hopping word, the swell on a kick, the lyric size, and
Indian scripts in their own letters.

**Starts 28 ms sooner.** The network code (http, ssl, email: 1 MB) is loaded on the first lyric
lookup, not at start. A session with no lyrics never loads it.

**New mode: Lighthouse, a third scene for music with no words.** A light on a headland over a
night sea. The lens turns once a bar: a beam swings through you on the downbeat and again half
way, and the lamp flares each time. With no bar to follow it turns once in eight seconds. Every
melody note puts a ship's light on the horizon, low notes far out and high notes close in, its
light lying on the water in a trembling line. The downbeat throws spray off the rocks. Loud music
raises the sea. The chord warms the horizon. All dots, so it goes out as pixels. 3.2 ms a frame
at double detail.

**New mode: Skyline, a second scene for music with no words.** A city at night, seen from the
road. (0.4.0 had a Skyline: bars as buildings. This is not that one. This is a scene.) Three rows
of buildings under a thin moon: a far row of pinprick lights, the towers in the middle, low
houses in front, with flat, stepped, slanted, domed and spired roofs. Every melody note lights
windows, low notes on the left of town and high notes on the right. A window keeps every dot
while it fades; only its colour goes down. A few stay on all night. The beat blinks the lamps on
the four tallest roofs, the downbeat hardest, and shoves the traffic along the road; loud music
drives it faster. A plane crosses every fifty seconds. The chord warms the sky behind the roofs.
All dots, so it goes out as pixels. 2.1 ms a frame at double detail.

**Lyric Rain: the words are dots now, and they glide.** Type can only move a whole row at a time,
so the stream stepped. The lines are now drawn in a 5x7 dot font and fall one dot at a time, a
quarter of a row, an eighth with pixels on. Bigger letters, the same size with pixels on or off,
and the whole frame goes out as pixels. A song in a script the dot font does not have keeps the
old type.

**Lyric Gonio Hollow: big hollow letters that read.** The words were small, came out half the size
with pixels on, and W read as H. Now the line is set as big as the screen allows (up to three
rows), in the new 5x7 font, with rounded hollow letters the beam runs round. The figure dims next
to a letter so it never drowns the words, and it is drawn as one unbroken line at any detail.

**Banners unfold.** A banner used to slide in from the right and fade. Now it sits in its place
from the first frame and unfolds upward from its bottom edge; it leaves by folding back down. An
error snaps open and its edge blinks; it no longer shakes. Made for pixels: a slide hands cells
back to the picture on every step and a fade blends to the background, not to the picture. Nothing
slides and nothing fades now, so text and pixels never fight over a cell.

**Pixels: no more torn band under a banner.** With pixels on in Windows Terminal, a strip of the
picture the height of a banner went blank and came back, over and over, while the banner slid in or
out. With glow on it showed worst: the glow went out with the strip. Cause: Textual repaints a
changed cell by writing its whole row from the left edge, and text written over a sixel image
erases the image. One banner cell moving wiped the row. spektr now cuts that repaint to the cells
that changed. It also stopped blanking the cells before every image in Windows Terminal: an image
replaces the one under it whole, and a blank sent every frame is a blank the terminal can show.
Measured at 190x50, pixels and glow on, banners every 2.5 s: a blank band in every one of 8 runs
before, none in 3,000 screenshots after.

**Android: settings, one page at a time.** The panel is wider, with a menu down the left
(lyrics, picture, motion, device, about) and only that page's settings on the right, each with
its choices beside it. Before, the tabs only jumped about one long list, and "about" landed on
an almost empty page. About now shows the release, the Android app's own version (DEBUG on dev
builds), when it was installed and the device, with what's new, the font licences and a button
that copies it all. On a phone the menu is a row of tabs.

**Android: word pop fixed.** The hopping word was drawn over the line without hiding the word
under it, so it showed twice, one copy up and one copy down. The last word of a line never
popped, the "line" sweep never popped at all, and under "smooth" the word lit whole for a moment
before the sweep got there. Now the word is cut out of the line and drawn once, lit only as far
as it is sung; the last word pops; under "line" the whole line hops as it starts. And "glow" and
"off" now keep the words still: the line being sung used to swell on every kick whatever the
setting, which read as popping. Only "jump" moves them.

**New mode: Lanterns, for music with no words.** Classical, instrumentals, lofi beats: a lake at
night, mountains against a glowing horizon, a moon, the water giving it back. Each new melody note
(the note rising above what has been sounding a while) sends a paper lantern up from the shore,
placed by its pitch, C on the left to B on the right, as big and bright as it was loud. The chord
under it warms the horizon, a clear beat swells the water, silence lets the lanterns drift off. In
the lofi group, on the desktop and on Android. 2.9 ms a frame at 400x100.

**Android: the theme picker shows true black.** With true black on, each theme's swatch now shows
its colours as the screen will: the dark end blackened, the background black. It showed them as
if true black were off.

**Five new one-colour themes.** forest, ultramarine, ultraviolet, fuchsia and cerulean, each a
single hue from dark to bright, like ruby. Of some 500 tried across the colour wheel these are the
only ones that look like no theme already there, nor each other, with true black on or off.

**Android: the home name glows like a lava lamp.** "spektr" is set in Orbitron (weight 800).
Inside its letters soft blobs in the theme's colours drift, meet and part, and the lit letters
breathe a slow bloom. For a few days the bloom followed the music through Android's Visualizer on
the output mix (session 0). That hooked spektr into every sound the tablet played, beside Dolby's
own effect, without the user ever pressing capture, and music came out choppy and mechanical. It
is gone, and `MODIFY_AUDIO_SETTINGS` with it. Home listens to nothing; only capture does.

**Android: lyric size.** A setting under song and lyrics makes the Lyrics mode's words bigger:
normal, large (1.3x), larger (1.6x) or huge (2x). The readings and the room between lines grow with
them; the line being sung stays at its place on the screen. Lyric Line obeys it too: the size
raises the ceiling its big line fits under (up to twice as tall, one more row, 92% of the height),
so normal looks as before.

**The Android app's comments moved to `docs/code-notes/`** too, as the desktop's did in 0.6.0, and
nine Python files that had grown long comments back were trimmed the same way. The code keeps one
line per function; the rest is on that file's page, word for word. No code changed.

**Lyrics timed for another cut are not trusted.** Some uploads carry the timings of a longer
version of the song: one 3:24 song had every copy timed from 2:01 to 5:41, so the words waited two
minutes on the dots and then ran past the end. Timed words whose last line comes more than 10 s
after the recording ends are now treated as untimed, and the other catalogues are asked for words
that fit; for that song they found them.

**Android: more fonts for the songs' own scripts, and for Latin.** The real-text lyrics' font picker
now offers script fonts across Japanese, Korean, Chinese (Simplified), Hindi, Bengali, Punjabi,
Gujarati, Kannada, Odia, Sinhala, Tamil, Telugu, Malayalam, Arabic and Urdu, Thai, Cyrillic,
Greek and Latin, each tile showing a few words in its script, with ten display faces for Latin for
big lyrics. All are free fonts under the SIL Open Font License; a letter a font lacks falls back to
the system's.

**Android: a Japanese song in romaji is no longer written in Urdu letters.** With native letters on,
Lemon in romaji came out half in Urdu script: short romaji words (no, ni, wo, ga, made) are all over
the Urdu word list. A song whose words are nearly all Japanese syllables (88% or more; romaji songs
measured 97-100%, Hindi, Urdu and Punjabi 59-72%) is now left as it is.

**Android: native letters.** Many songs in every Indian language are only in Latin letters online,
so even with the lyric script set to native the words came back in Latin. A new setting,
**native letters** (off by default, under lyrics script), writes romanised words in their own
script instead — Hindi, Bengali, Punjabi, Tamil, Telugu, Malayalam, Kannada, Marathi, Gujarati,
Urdu, Sindhi and Sinhala: a word list first (derived from Google's Dakshina dataset, CC BY-SA 4.0;
see `spektr_audio/data/README.md`), then the common spellings, then letter rules that are the
reverse of the native-to-Latin rules, shifted from Devanagari to each script's block. The song's
language is guessed from the words, Hindi winning a close call with Urdu, Marathi and Punjabi.
It only works with native, English words in the line stay in Latin, a song that is already in its
own script is left alone, and timings are untouched. A stored **hindi letters** value is carried
into the new setting. Measured on real native/Latin pairs from lrclib (tools/native_bench.py):
about two thirds of the Hindi words come back exactly right, seven in ten counting the nukta and
the nasal as the same; the other languages are barely measured yet: lrclib rarely has a native and a Latin copy of
the same song outside Hindi, and the four Punjabi pairs found (English-heavy pop) came out at
about one word in five. Desktop only in
Latin, as before: a terminal cannot draw these scripts.

**Less tearing and flicker in Windows Terminal.** Each Textual frame now reaches the terminal as one
write, like spektr's own frames; it used to go out in three to five pieces that could straddle a
screen refresh. Switching mode or theme while drawing directly no longer paints one extra frame
at the wrong detail first. At 190x50 with pixels and glow, the stress test's worst queue went from
20 writes to 2.

**Android: Bootleg in every script.** With lyrics script set to native, a line in another script no
longer turns into Latin letters or a refusal in Bootleg: a dark band is cut out of the log and the
line is set there as real text, big, in a native font, burning as it is sung, the netrunner frame,
log and panel around it as before. Bootleg's font panel has a section for those lines: a font of
your own, or one picked by the song's language (Japanese in Dela Gothic One). Japanese, Korean,
Chinese, Russian and Greek go there too, so the font picked applies to them; the panel names its two
picks, "latin lines" and "lines in another script".

**Android: words can light whole.** A new setting, **lyric sweep**: "smooth" lights the words letter
by letter as before; "word" lights each word whole the moment it is reached; "line" lights the
whole line as soon as it starts. Japanese and Chinese, which have no spaces, still light a
character at a time under "word". Every lyric mode follows it, grid and real text.

**Android: about 100 MB less memory with native letters on.** Guessing a song's language loads all
twelve Indian word lists, about 900,000 words; held as Python dictionaries they took 136 MB, most
of the app's memory. They are packed now (the words in one string, looked up by binary search):
27 MB, the same answers, and the guess is quicker.

**Android: less memory kept between songs.** Guessing a song's language no longer holds all
twelve word lists at once: they are scored one at a time and let go as they go, and only the
guessed language's list stays, so the song can be converted; turning native letters off lets
that one go too. Measured on the desktop with the same steps before and after (import the
bridge, make the Engine, render Lyrics, Bars, Bootleg, Chladni, TTY and Lyric Rain 120 frames
each at 160x40, then a language guess on made-up romanised Hindi lines): what is held after
the guess went from 54.1 MB to 28.3 MB, and the peak during the guess from 78.3 MB to 56.8 MB.
The chorus glow and the word pop no longer use the paint's shadow layer, which cached a mask
per glyph and size (about 28 MB of glow masks on the tablet): the sung words are now drawn a
second time underneath, faint and a little bigger. The script typefaces the font panel loads
to show its tiles are let go when the panel closes, instead of staying loaded. The guesses
are the same as before.

**Android: calmer settings, panels and deck.** Settings has tabs (lyrics, picture, motion,
device, about) that jump to their section and light while it is on screen; each setting shows one
line about itself, with "more" for the rest; choices sit in one joined control and on/off settings
are switches. Shuffle reads true at a glance: off, or what it changes (picking one turns it on),
and how often only while it is on.

The deck (the controls at the bottom) gets out of the way while a panel is open, the mode name no
longer repeats under itself, and "what's new" moved into settings, about. A new setting, **deck**,
picks its look: "flat" (the default) is one surface with the controls bare on it and settings as
an icon; "boxed" gives each control its own box, as before.

The other panels match: modes is the families and their tiles, nothing else, every tile one
height; themes filter by all, dark, light or yours, with "new" beside them; real-text fonts jump by
script; what's new shows one version at a time behind version tabs, without the file's note to
developers; the theme editor shows the colours being made as a strip, picks the colour to move in
one control, has a switch for its own background and text, and a strong save.

**Android: stop glides into home.** A new stop style, **glide**, now the default: tapping stop
fades the music out as a song's ending would, the picture settles and dims to the home screen's
light in one motion, and the home screen comes in over it, so there is no empty screen or black
between the end of a session and home. Tap start during it to change your mind. Morph and fade are
still in settings.

**Android: rainbow moves.** The rainbow theme turns through its colours and spreads them across
the screen, as it always has on the desktop; on Android it was a still stripe of hues by height,
with true black cutting a dark band into the bottom of it. The real-text lyrics turn with it.

**Android: a livelier start.** The intro opens with a beam across the middle, CRT style; the bars
rise off it with a dim reflection, jump on three kicks that throw sparks and punch the picture in;
then they rush to the middle and "spektr" lands a letter at a time with a bounce, its colours split
and closing, a ring running out from it. The tagline types itself in. If Python is still loading,
a small equaliser keeps dancing under it; then the word zooms through into the home screen. It wears
the theme that was last on screen, a shuffled one too (it used to keep the last one picked by
hand), across its whole bright range: bars climb the ramp with height, a light runs along the word.

**Android: TTY in real text.** With lyric text on "real" (the default), TTY types the line being sung
in real monospace type, as big as fits, letter by letter as it is sung, with a block cursor after
it; the three lines before it dim above. The terminal round it (title bar, prompt, the time and
sparkline at the foot) is still drawn in the grid. The font chip offers the real-text faces for it.

**Android: grid fonts picked by eye.** For Bootleg, TTY in grid and Lyric Line in grid, each font
tile now shows the font drawing a word in cells, as the grid would, instead of just its name.

**Bootleg is about twice as fast:** 0.8 ms a frame at 190x50 (was 1.5), 1.2 ms at 400x100 (was 2.8),
the same picture. Its side panel's meters are drawn in one pass instead of one call each.

**Android: the real-text lyrics come alive.** In Lyrics and Lyric Line on Android:
- each word hops up and burns brighter as the sweep reaches it (a character at a time in Japanese
  and Chinese, which have no spaces); settings, "word pop": jump, glow (lights in place) or off;
- the sweep and the pop light only their own letters: a line that wrapped no longer lit and glowed
  the top half of the line under it (Bootleg's big lines in another script too);
- a chorus coming back glows, a little brighter every time;
- the line being sung swells a touch on each kick;
- paused for four seconds, the words drift through the whole song on their own;
- an experiment, off by default (settings, "second line"): under each line in another script, the
  same line in Latin letters, romaji under Japanese, Latin under Hindi or Malayalam. Kanji are read
  too, from a word list built from JMdict and KANJIDIC2 (EDRDG, CC BY-SA 4.0): a Japanese song used
  to show one reading, under a line of kana alone, then none. On ten J-pop songs every kanji line
  got a reading; a rare word can come out wrong. On the desktop, Japanese lines in "English
  letters" are read the same way instead of staying in kanji.

**Android: words no longer freeze.** Coming back to the app from its notification stacked a second
copy of it, and the words on screen could stop on an old line. The app is one copy now, and the
real-text words redraw themselves every frame.

**Android: the sweep lights every mark.** In real text, the sung part of a line in an Indian script
left its marks above and below the letters dim (the vowel signs, the bindu); they are lit with the
rest now.

**Android: the name speaks the song's language.** An easter egg: play a song whose words or title are
in another script, from home or while capturing, and "spektr" comes up in that language as soon
as the song is found (a soft edge sweeps across it, left to right, the new name behind it and the old ahead), スペクトル for a Japanese
song in Dela Gothic One, спектр for a Russian one, स्पेक्ट्र for Hindi, and so on. A tap on the name
swaps it back and forth; while capturing, so does a tap on the small name at the top left.

**Android: fonts for the songs' own scripts.** The real-text lyrics' font picker now offers fonts
made for Japanese (Zen Maru Gothic, Dela Gothic One), Hindi (Mukta, Kalam, Rozha One), Telugu
(Ramabhadra, Mallanna), Malayalam (Manjari, Gayathri) and Tamil (Mukta Malar, Pavanam), each tile
showing a few words in its script. All free fonts under the SIL Open Font License.

**Lyric Rain.** The words are the rain: every line of the song falls down the screen in one
steady stream, spaced by when it is sung, and crosses the middle as it is sung, bright and swept
letter by letter; earlier lines fall on out below, later ones wait above. Lines sung close together
are kept two rows apart. Pausing the song stops it. Desktop and Android.

**Lyric Gonio Hollow.** Lyric Gonio turned inside out: the words are hollow, the beam runs round
their outlines, and Gonio's figure plays big all around them, so the words read as holes cut in the
light. Desktop and Android.

**Lyric Gonio, a fifth lyric mode.** The goniometer writes the words. Gonio is an XY scope, and
here its beam is steered along the letters of the line being sung, carrying the music's own
wobble, so the words shimmer like the trace does. A new line pulls the figure into the letters;
between lines the letters melt back into the figure. A kick sends out a ghost of the words. The
part sung so far burns brighter. Desktop and Android alike.

**Android: stop leaves in style.** Stop no longer cuts the sound and dims. The mode plays on while
it leaves, one of two ways (settings, "stop"): **morph** dissolves the picture out the way a mode
change does, then the home screen morphs it back in; **fade** lets it slowly fade to black, like
the end of a film. Tap stop twice to end at once. The home screen's "spektr" now wears the
theme's colours, with a glow that breathes behind it.

**Android: detail follows the screen.** "auto" is the new default for detail: rows come from the
screen's height and turn with it, 40 across and 72 upright on the 10-inch tablet, and as many rows
of that size as any other screen holds. A fixed count still overrides it. The real-text lyrics no
longer change size with the rows.

**Android: the controls moved to the bottom.** One floating bar at the bottom of the screen, where a
thumb reaches, instead of a row across the top: the mode with its family, the theme with a swatch,
shuffle, smooth, settings, and stop or start in the theme's accent. Chips are taller and carry
icons. While capturing the bar hides itself four seconds after the last touch. Panels float in
from the right with the same chips; settings come in groups; a ticked tile is the one in use. The
changelog reads as paragraphs, not as lines broken mid-sentence. The font chip shows only with a lyric mode on screen;
for real-text Lyrics and Lyric Line it offers the system's faces (serif, condensed, cursive and
more), each tile set in its own face.

**Android: Lyrics and Lyric Line in real text.** The words are no longer grid cells. Android's own
text stack sets them: every script shaped, any size, the list gliding up at the screen's rate.
Lyric Line shows the sung line as big as fits; the old one rises out as the new one rises in. The
engine still picks the line, the sweep and the brightness. The grid look is a hidden setting:
tap "made by zemo" on the home screen seven times for a "classic lyrics" row.

**Two-script song names find timed words.** A player that names a song "少年期 - Shounenki" used
to get plain words: the catalogues were asked with the whole name and found nothing. They now hear
only the half in the song's own script. The finder bench has the case: 37 of 37 timed.

**Terminal multiplexers, and pixels off where they cannot work.** `spektr --doctor` now names a
terminal multiplexer it sees in the environment: none, tmux, screen or zellij. Inside screen and
zellij pixels (sixel) are off, because sixel does not reach the real terminal through them even
when DA1 still says sixel. tmux answers DA1 for itself, so its answer is trusted: pixels need a
tmux built with sixel (3.4+) and are on only if tmux says so.

**Late terminal answers are not key presses any more.** spektr asks the terminal how big a cell is
and whether it draws sixel, then stops listening after 0.25 s. An answer that arrived later, over
SSH or on a slow first start, used to reach Textual and come out as keys like `[`, `6`, `;`, `t`,
which hit spektr's bindings. Both answers are now swallowed for the whole run, wherever they
arrive, and a late cell-size answer still updates the cell size. Keys, mouse, paste, the sync-mode
answer and in-band resize are untouched.

**Text frames wait when the terminal is behind.** Pixel frames already skipped a tick when more
than 1 write was waiting for the terminal. Text frames now wait too, when more than 2 writes are
waiting: at unlimited fps on a slow terminal, text frames used to pile up without end, and the lag
grew with them. What is drawn has not changed; a skipped tick still hands its time on, so modes
keep their speed.

**Android, made its own.** The pickers are a panel on the right now, not a bottom sheet: a
bottom sheet took a fling on its list for a swipe down and closed, so scrolling the modes threw
you out. Modes come grouped by family, themes as swatches, and picking keeps the panel open so
you judge the choice live. Shuffle is here (modes, themes or both, 8 to 60 seconds). It draws
at 60 frames a second, up to 120, where it drew 30. A GPU glow sits over the picture, drawn by
the graphics chip, not the engine. Smooth is kept per mode: on for the modes that are maths,
like Chladni and Plasma, off for the ones that lay out digits, like VFD. The four lyric modes
run here too: give spektr notification access once and it reads the song from the player.
Boot types out its own source again; the build shipped only bytecode, so it had none to type.
Frame lines (`─ │ ┌ ═ ║ ╔` and the rest) are drawn as lines now, edge to edge; typeset, each was
centred in its cell with a gap either side, so every frame came out dashed. Lyric Line, Bootleg
and TTY each take a font you pick on the tablet, from 55: the Geist family first (Geist Pixel,
Geist Pixel Large, Geist, Geist Mono: real typefaces turned into braille-dot fonts by
`tools/ttf_to_flf.py`, under the SIL Open Font License; also in the desktop's Lyric Line setting),
then twelve plain terminal faces (Mono9, Terminus, Digital, Thin and more). "terminal text" is
there too: the line in the terminal's own font, no art letters. Bootleg draws in Geist Mono now
(it was Alphabet), and its window is three zones: the log at the top, the words in a band of their
own, and a signal trace (the waveform in braille dots) at the foot. The words used to be drawn over
the log and covered it. TTY offers only the fonts a long line fits: tested on
short lines, the picker offered fonts most real lines could not use, and they looked as if they
never loaded. Crosscurrent is drawn by a shader: Python ships its state, 56 numbers a frame, and
the GPU decides every dot (the same dots, 99.9% to the dot). It holds 120 on the tablet; on the
CPU it ran 40 to 90. With capture off, the lyric modes say so instead of singing along to the
player's song. And a lookup checks the song's length now: lrclib was asked by title and artist
alone, so a composer's two songs of one name could come back as each other's words. Full screen hides the status and gesture
bars, on by default.

**Android: stop winds down.** Tapping stop no longer cuts the picture: the sound stops feeding the
modes, so the bars fall and everything settles the way it does in a silence, while the picture dims
over two seconds to the home screen's brightness, and the home screen takes over from there. Tap
stop again ("stop now" while it winds down) to end it at once. The first cut of this was jerky,
and for three reasons: every step of the dim rebuilt the screen and redrew a frame seconds old,
so the picture flickered back and forth; the home screen built a new picture view of its own,
with a black frame where the fade should land; and the 3D scenes never dimmed at all. Now there
is one picture view for home and capture, its brightness is read from the clock on the graphics
thread every frame, scenes dim too, starting capture brings the picture up in half a second
instead of a jump, and the controls cross over instead of swapping.

**Desktop: the startup screen plays, smooth, and longer.** Opening the audio devices holds the
app for about 0.4 s right after the first frame (it has to happen on that thread, see capture.md).
The logo's sweep took 0.45 s on the wall clock, so it was over before the second frame: a still
screen, then the name jumped in whole. Now the first frame is the whole name in the quiet colour,
on screen through that stall, and the sweep starts when the devices are open. It eases in and out
over 0.7 s with a short afterglow behind its head; the meter under the name grows with it and the
tagline comes up. Then one glint runs across the name, and the screen cuts to
the picture, which has been drawing under it for the last frames. Each beat lifts the letters a
little all the way through. About 1.8 s in all, 2.5 s at most, any key skips it. Measured in a
real Windows Terminal: 60 frames a second through the whole animation, about 1.5 ms a frame. It
used to fade out, but Textual fades toward the flat background, not the picture, so it went to an
empty screen and the picture popped in. Nothing under it builds a picture while it covers the
screen, and the glow is switched on after it is gone.

**The doctor checks Windows Terminal's renderer.** If its settings draw on the processor (WARP,
software) or repaint the whole window every frame (force full repaint, partial invalidation off),
spektr's frames cost far more, and the doctor names the line and how to undo it.

**No late frames in the startup screen.** The start-up status no longer draws during the glint,
and the sweep waits for the first sound, past the moment the analyser catches up: two traces in a
real terminal, every frame of the animation on time.

**A first start of its own.** A new install no longer opens on classic: spektr picks one of the
dark themes at random (never a light one, which would flood a dark terminal with white) and keeps
it. Then it asks, once, whether to try the maker's setup: the settings spektr's author runs every
day (unlimited frame rate, header and footer that hide themselves, eco off, banners that just say
the name, lyrics looked up online). Yes or no, it is never asked again, and
`c` changes any of it.

**NO_COLOR and a resize.** With `NO_COLOR` set, going full screen crashed spektr: Textual's
grey-only filter cannot take a blank line with no style. spektr swaps in one that can.

**Windows: the crash logger no longer crashes spektr.** Python's native crash logger hooks every
Windows exception, the ones the audio library raises and handles itself too, and dumps every
thread's stack for each. After a reboot one such dump faulted and killed spektr six seconds in,
and the terminal was left typing mouse moves into the shell. On Windows it is off now; Python
errors still get a crash report.

**Star Trails, longer trails.** Trails last 7 s instead of 3.2 and may run two and a half star
gaps along their ring instead of stopping short of the next star; motion blur is lighter so long
trails stay lines. On the acid track 28% of the sky is lit, was 11%. (A packed sky and a disc of rings
were tried first.)

**Pixels, faster and steadier.** The sixel encoder is now C: 3.5 ms for a dense frame at 190x50
double detail, was 32. A banner sliding in no longer flips the picture from pixels to braille for
up to a second, and spektr no longer sends a frame while the terminal is still drawing the last.

**Your own themes on Android.** The theme picker starts with "+ new theme": it opens on the theme
on screen, each of its colours a chip with hue, saturation and lightness sliders over the colours
they reach, and the picture follows as you drag. It says which theme yours looks like, true black
counted, until it looks like none. Saved themes sit in the picker marked (yours), in the same file
format as the desktop's editor writes.

**The song finder finds more.** Measured on 36 famous songs named the way players name them
(tools/lyrics_bench.py): 36 found, 36 timed. A title with two names ("残酷な天使のテーゼ - The Cruel
Angel's Thesis") is looked up by each; "<TV.Size Version>" and full-width brackets are cleaned; a
TV size or an edit skips the length check; a music video's longer cut takes the closest timed copy
within 30 s; a timed copy a few seconds off beats untimed words of the exact length; several
artists are each searched; a "Title - Artist" heading is dropped; sped-up and slowed copies get
the original's words, their times stretched. A song that still ends with no words is noted in
lyrics-misses.txt, on the machine only, so it can be fixed later.

**Gonio Beat on Android.** It was held to the desktop until it was kept; it is kept.

**True black keeps text readable.** A light theme with true black on had near-black text on a
black page; it now takes the theme's own pale colour.

**Small things in the lyric modes.** The Lyrics mode's song name follows the alignment, and the
note at its foot ("plain lyrics...", "timing estimated...") is gone. TTY's typed line grows in
place instead of creeping left, and the title bar's facts sit at the right end again, each one in
and out quickly.

**Eight new colours.** lemon, peach, coral, magenta, lavender, olive, mocha and pearl. Each was
set beside its nearest theme, with true black on too, and kept only if it looks like no other; six
that were too close (crimson to ruby, azure to ice, cobalt to sapphire, gold to citrine, orchid to
magenta, teal to deep-sea) were cut. 75 themes now.

**Lyrics in the song's own script (Android).** A new setting, lyrics script native: the lookup
prefers the copy in the song's own letters (JANE DOE in kana and kanji, Adholokam in Malayalam),
and the scripts a terminal cannot draw (Arabic, Persian, Thai, Khmer, the Indian scripts and
more) are drawn by Android's own text engine over the grid: joined letters whole, right to left
where the language is, the karaoke sweep a whole letter at a time. Native lyrics are timed by the
median of every upload of the song, not one person's tapping. Lyrics mode only, for now.

**Lyrics align and timing.** The Lyrics mode puts its lines left, centre or right (desktop and
Android). On Android the lyric clock now follows the player within 0.06 s (was 0.4), and lyrics
timing moves the words 50 ms a press for a headset's delay.

**TTY types its line.** The cursor types the line being sung as it is sung; when it ends it moves
up whole instead of being typed out a second time. Four lines at most, each older one dimmer. The
title bar's ramble drifts through like a tip, and "zemo is admin here" is gone.

**Android looks like Android.** Letters in a monospace face that fills its cell (lyrics no longer
read "I t h  e n"); the settings stack their text over their buttons in portrait instead of
squeezing it into one letter a row; the Lyrics dots are round and whole, and no glyph has an edge
cut off any more.

**A hard death no longer breaks the terminal.** Killed or crashed in native code, spektr used
to leave the window on its other screen, cursor hidden, every mouse move typing junk. A watcher
process now sees it die and turns all of that back; `spektr --reset-terminal` does it by hand.

**Zoom keeps pixels the right size.** spektr asks the terminal its cell size again after every
resize, so after ctrl+scroll the pixel picture is cut to the new cells instead of the old ones.

**Tunnel rests, it does not stop.** In silence the rings of Tunnel and Tunnel In froze in place.
They now drift slowly, about one ring every twelve seconds; music drives them as before.

**Shooting Star, with trails.** Meteors no longer blaze past: each leaves a trail that lingers
and thins out behind it, the oldest end first. A hard hit throws a cluster, a lead with a spray of
small ones flying beside it; lo-fi gets one gentle meteor every few seconds; silence one now and
then.

**Glow: gone when spektr is.** A crash, or spektr being killed, left the terminal glowing until
spektr next started. A small watcher now takes the glow out the moment spektr's process ends,
however it ends.

**A crash is said once.** The report spektr makes at start-up about the last run's crash was
printed again on the way out, as if this run had crashed too. Now only the "crashed last time"
notice says it.

**Glow: no more ghosts on Chladni.** With glow on, modes that fill the screen with colour glowed
into themselves: the field washed out and faint copies of every line sat beside it. A colour now
only spills onto what is darker than itself.

**Real pixels (sixel), at double detail.** Settings (c), pixels: sixel, or `spektr --pixels
sixel`. Where the terminal draws sixel (Windows Terminal 1.22 and later, WezTerm, foot, xterm),
the dot modes are drawn on a grid twice as wide and twice as tall and painted as real pixels: four
times the dots braille gives, at up to 30 frames a second. A banner no longer sends the picture
back to text; only the rows it sits on go as text. A mode too slow for double detail keeps pixels
at single. Modes with text or blocks in them stay text. Off by default.

**Round on any font.** spektr asks the terminal how big a cell is, in pixels, and Gonio, Gonio
Beat, Needle and Swell draw round for that cell shape. Most fonts are near 2:1, where nothing
changes; on a taller or squatter one the circles stop being ovals. It asks before it starts reading
the keyboard, so the answer never arrives as a key press.

**Desktop: c closes settings too.** The key that opens the panel closes it, as Esc and Enter do.

**Every hit, on every mode.** The picture used to react to the beat. On dense, fast music, acid
above all, that was a fraction of what was going on: on a 160 BPM acid track the modes' effects
fired 1.3 times a second, under half the beats, and the bars sat as a still wall. There were three
reasons. The onset detector read the bars' own spectrum, made from windows of 85 and 170 ms, longer
than a sixteenth at 128 BPM (117 ms). It had one threshold for the whole sound, set by the loudest
recent hit, so a 303 note never crossed it next to a kick. And a slide or a filter sweep makes
nothing louder, so it heard nothing at all.

Now a second detector, the hits, listens on a 21 ms window in five bands: low (kick), bass, mid
(the 303's bite, claps), high (snare) and air (hats). Each band has its own threshold, from its own
last half second, so a note is judged against notes and a hat against hats. A new pitch counts as
a hit (the rise is taken against the neighbouring bands, so a pitch moving a little is not one).
It also says how bright the sound is and how fast that moves (a filter sweep), and when the
arrangement changes: a band going loud or quiet, or starting or stopping hitting.

On synthetic acid where every hit is known (`tools/acid_bench.py`: a 303 line with accents,
rests and slides, kick, claps, hats, a breakdown), the old detector heard 12 to 36% of the hits.
The new one hears 90 to 99%: every kick and clap, 93 to 99% of the 303's notes, 93 to 100% of its
slides. About one in four of what it finds is extra, mostly the 303's resonance sweeping down
after an accent. It costs 79 µs a hop, 1.5% of one core.

And the picture uses it, in every mode, desktop and Android. Each hit lifts the bars in its own
band and the bars rise three times faster for the next 60 ms, so a bassline, the hats and the
kick each show as they land. A hit in the low band or across three bands, at two thirds strength
or more, fires the modes' own effects too (flashes, rings, sparks), on top of the accents. On the
acid track: bars moving twice as much from frame to frame, effects 4 to 6 times a second instead
of 1.3. Settings (c), react to: hits (the default) or beat, the old way. `spektr --react beat`.

**The spectrum modes play every hit.** Bars, Bricks, Columns, Ladder, Mirror and Readout: where a
hit lands its bars flare hotter, the kick on the left, a bassline in the middle, the hats on the
right; a kick pumps the whole picture a little; snares and hats thicken the peak caps over their
bars; a change in the arrangement lifts everything for a quarter second. The floor keeps your
theme's colour. Readout's tape jumps on the kick. With react on beat they draw as before. The
other families follow.

**The stereo modes play every hit.** Stereo's rows heat in their own band and pump on the kick.
Helix throws its strands wide on the kick, spins on with a bassline and glints on the hats. Gonio
punches out on the kick and burns brighter on every hit. Needle jolts on the kick, lights its arc on
snares and hats, and flashes on a change; VU throws both bars up on the kick and flares its peak
markers on the hats. Both meters are rescaled so they swing instead of sitting in the red.

**The scope modes play every hit.** Wave and Scope throw their trace wider on the kick and burn
brighter on snares and hats. ECG writes each big hit into its scrolling trace as a bright tick, the
way a heart monitor shows each beat. Strings are plucked by their own band: the kick plucks the low
strings, the hats the high ones.

**The particle modes play every hit.** Scatter thickens and Flame leaps where a hit lands; Dune
still only grows with the song (sand per hit made it collapse 24 times a second; taken out). Pulse swells on the kick and its halo sparkles on the
hats; Arcs pushes each band's ring out on its hit; Bubbles blows a burst on the kick and pops the
highest on a hat. Radial swells on the kick, Sonar's echoes linger after one, and a bassline whirls
Orbit. Fireworks and Murmuration launch and scatter on every big hit.

**The field modes play every hit, and keep their look.** Spectro, Plasma, the Chladni family, VFD,
Kaleidoscope, Dither and its storms, the hearts and Maelstrom draw exactly what they drew, from the
music without the hits' lift, and the hits are laid over the picture: the kick pumps its colours, the
hats glitter a sprinkle of its brightest cells, a change in the arrangement lifts it a moment.

**Every other family plays every hit too.** The scenes, the night skies, the lo-fi rooms, Swell,
the wild storms and the JP modes keep their own motion and get the hits over the picture, each in
its own measure: the stars twinkle on the hats, the storms pump hardest on the kick, the scenes stay
calm. The JP modes keep playing the beat: their pads fire on the beat, not on every hit between.
The lyric modes are left as they are, so the words stay readable.

**Gonio Beat (desktop).** Gonio on the beat. It looks like Gonio: the same trace, phosphor and
colours, and nothing around it. A kick punches the trace out, holds the glow a moment longer and
leaves an echo of the trace's own shape that swells outward and fades; a bass note punches a
little. A change of section sends out one big echo. (An earlier cut hung rings, sparks, a rim, a
readout and a meter around it. It was busy, and it did not look like Gonio.)

**Gonio keeps its brightness at any frame rate.** The trail faded by the clock but took its ink by
the frame, so at 120 fps it drew brighter and at 30 dimmer than at 60. Eco now starts on auto and
drops to 45 or 30 under load or on battery, so this showed. Ink is per second now. At 60 fps it is
the 0.6.0 picture to the bit.

**A livelier installer.** The one-line Windows install draws its logo in a sweep with a glint
running across it, turns a spinner while it asks GitHub for the release instead of sitting still,
says "Updating from 0.6.0" when spektr is already there, and ends on a second of the spectrum.

**A guide, and tips.** Help (h) is a guide in pages now, turned with the arrow keys: start here
(the keys to know and the features worth trying), every key, what things are, the state of things
now, and where the files live. And now and then a short tip drifts through the empty end of the
footer, in the footer's own colours: a setting worth trying, a key worth knowing, picked from what
you have not tried yet, minutes apart. It covers no picture. Settings (c), tips, turns it off.

**Star Trails, fuller and calmer.** More stars, spread over the whole sky instead of bunched
toward the middle, with longer arcs. Every ring now brightens with its own part of the spectrum,
bass at the pole and treble at the edge. And the beat no longer flings the sky round: hard hits
spun it up to 1.34 radians a second, so the outer stars shot past like meteors; now the turn stays
slow and the beat shows in light. With the glow on it looks like a real long exposure, best on an
OLED and good on any panel.

**Crash reports.** If spektr crashes, it writes a plain text report saying why and tells you where,
and the next start reminds you. `spektr --crash-report` prints the newest, to send with the bug.
On Android: settings, doctor, crash report, copy. Nothing is sent anywhere on its own.

**Your settings stay yours.** A benchmark or a tool that started spektr with settings made in code
wrote every default over your settings file when it quit. It cannot now: only settings read from
the file are ever written back to it.

**The doctor measures.** `spektr --doctor` now draws your mode at your window's size and says how
much of a frame it takes, times the music analysis, listens to a second of the audio (sound or
digital silence), and reads your settings, fonts, plugins and the glow shader. Two seconds. The
check before every start is unchanged and instant.

**Faster.** Against 0.6.0, timed back to back on one machine at 400 x 100: all 82 shared modes
together take 25% less, the 20 heaviest 35% less. Swell 12.3 to 2.2 ms a frame, Pulse 8.5 to 3.3,
Sonar 7.4 to 2.7, Riptide 7.4 to 3.3, Locket and Locket Beat 6.5 to 2.4, Valentine 5.2 to 2.0,
Radial 5.0 to 2.1; Arcs, Vinyl, Plasma (o) and the octant Chladni modes 20 to 35%. Every braille
mode packs its dots a third faster. The picture comes up 0.3 s sooner: the audio devices are found
after the first frame, not before. Same pictures: the goldens match bit for bit, except Swell's and
Plasma's, which moved by rounding (Swell: 10 cells of 2.4 million, one colour step).

**A glow on the desktop, too.** `spektr --glow` prints the paths of two glow shaders, one for
Windows Terminal (`glow.hlsl`) and one for Ghostty (`glow.glsl`), and the settings line that loads
each. The terminal draws the glow on the GPU, the same look as the tablet's: the bright colours
blurred and screened over the picture. Or switch it in settings (c), glow: spektr puts that line into the
terminal's settings for the profile it runs in while it runs, and takes it out when it quits, so
your shell never glows. It backs the file up first and never touches a shader that is not its own.
After a crash the next start takes it out, or `spektr --glow-off`.

**Android, fast.** The grid is drawn by the graphics chip now, one draw a frame from a glyph
atlas, so the UI thread went from about half a core to a quarter. The analyser steps every 512
samples on the tablet (same beat accuracy on ten hand-tapped songs, half the cost), both Python
threads run at display priority, and the frame clock keeps a timetable instead of sleeping what
is left, which had held a 3 ms mode at 58. Python is pinned to the fast cores, since the scheduler kept
parking it on the slow ones and doubling every cost, and the grid renders on the GL thread,
because MediaTek's clock governor only looks at the thread that hands frames to the screen and
held the cores at a quarter clock while Python worked elsewhere. Live capture had a bug the replay
tests never hit: audio queued behind renders, the engine took the gap for silence and wrote
zeros into the music. Fixed, along with the start screen never leaving on its own and the TTY's
underscores falling off the bottom of their cells. Every mode measured holds 60, the heaviest
included; most hold 120 at the 120 setting, and a mode too heavy for the rate runs an even step
under it (Locket 90, Crosscurrent 60) instead of lurching. And there is a start
screen of its own, in the last theme's colours, while Python loads.

**The analyser does less Python.** On numpy 1.x the FFT goes straight to pocketfft, the call
`rfft` makes underneath; the windows are applied in place; the onset window and the stereo trace
are built in C. The output is the same to the bit on 38,600 frames of five songs.
And the modes now hear the same beat, drums and bar as on the desktop; before, the tablet fed
them raw onsets and left the bar out, so the beat-driven ones were half blind.

**Why 0.7.0 and not 0.6.5.** This release was planned as 0.6.5, a half step after 0.6.0, and was
built and tested under that name. It stopped being a half step. The beat tracker was rebuilt (the
beat found on 33 of 40 unheard songs, was 2). There are nine new visuals and a rebuilt Boot.
Lyrics arrived, in many languages and your own fonts. Banners, a startup screen, twelve light
themes and eco mode all landed, and almost every mode was touched. A ".5" says "a few things
changed". This is a different spektr from 0.6.0, so it takes the next minor number. 0.6.5 was
never released, so nothing is skipped.

**The beat.** spektr used to find the beat by the gaps between hits it heard.
On real songs that fell apart: on 40 songs it had never heard, the tempo
tracker in 0.6.0 caught the beat on almost none (median beat F 0.15). It now
tracks the beat the way beat trackers do, by autocorrelation of an onset
signal built for the job, with a clock locked to it, and counts bars on that
same clock. Same 40 songs: median 0.65; 7 songs still mostly miss, against
38. Beats reach the screen within a few tens of milliseconds of the real one.
Measured with a new real-music test bench (`tools/realmusic/`) on labelled RWC
songs; see `docs/code-notes/spektr_audio/audio/tempo.md`.

**The pads.** JP Sequencer now plays a show on every beat the tracker finds, reacts
to soft hits, and breathes with the spectrum between hits. It used to sit still for
up to four frames in ten. The **JP LED Wall** grew out of the same work; it was held back
once, redesigned as a DJ pad grid, and is in this release (see below).

**JP Stack.** A new JP meter that stands on the floor, but whose bars are
built by bulbs dropping in from the top and stacking up.
The bar still follows the music; the fall is how it grows. Desktop only for
now.

**Falling Bricks.** A new wild mode: a board of falling blocks that plays itself. A piece falls into
view over a whole beat and lands exactly on the next one, sliding smoothly instead
of hopping a cell at a time. Kicks, snares and hats choose the shape. The player
keeps the right-hand column open and drops an I piece in for four lines at once,
which sweeps away in a shower of sparks, and it leaves about a third as many holes
as the first version did. Cells are bevelled, the walls are bass and treble meters,
and when the board fills it greys, wipes away and waits before starting again.
Desktop only for now.

**Falling Bricks Wide.** Four boards merged into one well, forty columns wide, the cells the
size of the single board's own. Four pieces are in the air at once, each player with its own piece
sequence and its own part of the beat (on it, half a beat after it, a quarter either side), so
the landings ripple across the screen; a line clears only when it is full all the way across.
The walls are bass on the left, treble on the right. A narrower window gets three lanes, or
two, or one. Desktop only for now.

**Band.** A new scene: a little band on stage playing what the onset detector hears. Every kick
swells the kick drum and throws a ring, every snare lights the snare and throws stick sparks, every
hat snaps the hi-hat shut, and the crash flares on the bar; the drums are drawn with depth, with
two toms and a floor. A keyboard lights with the notes being played, a bass amp's cone pumps with
the low end, and three lanes along the bottom mark each kick, snare and hat the detector named over
the last two bars, up to a playhead. Desktop only for now.

**Lyrics.** A new mode that shows the words of the song the way the streaming
apps do: a list that scrolls, the line being sung bright and lit as far as the
song has got, the lines around it fading away, three dots that fill through an
instrumental break, a progress bar and the time at the bottom. It is live: spektr
reads the song's real position from your system's media session once a second,
so it follows a seek, a pause or a new song by itself; if your player reports no
position it says "timing estimated", and `[` and `]` move the words half a
second at a time there (they are the sensitivity keys everywhere else). Words
with no times scroll along the song's length and say they are plain. It has
nothing to show until you ask: press `c`, turn on **lyrics lookup**, and the mode
sends the song title and the artist name to lrclib.net (and to Kugou, Kuwo, NetEase and
QQ Music when lrclib.net has no timed words, and to JioSaavn when nobody has any), and nothing
else, and only
while that mode is on the screen. Off until you turn it on. It needs the system
to say what is playing, which is Windows and Linux. Answers are kept in memory for
the session only, so a song is not looked up twice while spektr runs, and nothing
about the songs you played is left on disk when it quits. On Android too.

**JP LED Wall.** A DJ controller's pad grid, after a Launchpad: eight rows of square
pads with dark gaps between them, as many columns as fit (up to sixteen), unlit pads
showing faintly the way real pads do. Every pad is lit from the beat clock, so the whole
grid moves together, in step, sixteenth by sixteenth, and always in a clean shape: a
square ring opening out, a frame closing in, a diamond, a cross, an X, a wipe, a riser,
a checker. Each bar plays the next shape; a snare stamps a cross, hats tick the border,
and the first beat of a bar in a peak strobes the whole grid for a sixteenth. Under it
all, a level meter per column in the theme's cool colours, so the shapes, in its hot
colours, always stand out. The wall follows the song: calm, build (a riser climbs and the
shapes double their speed), groove, peak and break (only the frame, breathing). Two
earlier walls were built and withheld; this one replaces them. Desktop only.

**Lyric Line.** A second lyrics mode, and nothing like the first. It shows only the line
being sung, and draws it as big as the screen allows. The line rises into place when it
changes, lights up as it is sung, swells on the beat and dims when the music pauses. Same
lookup, same setting, same privacy line as Lyrics, and shuffle skips it until the lookup is
on. The **lyric line font** setting in `c` picks the letters, 27 fonts in all. **Pixel**, the
default, is spektr's own block letters built from half blocks, as big as the line allows.
The other 26 are FIGlet and TheDraw fonts from patorjk.com's ASCII art generator: Slant
Relief, Terrace, Tmplr, ANSI Compact, Future Smooth, Colossal, Cyberlarge, Def Leppard,
Kban, Lean, Acidtronics, Adome, ANSI Shadow, Delta Corps Priest 1, DOS Rebel, Bloody,
Electronic, The Edge, Shaded Blocky, RubiFont, Elite, Calvin S, Pagga, Graffiti, Sub-Zero
and Poison. spektr reads the font files itself, smushing letters together by each font's
own rules. The two TheDraw fonts are colour fonts from the BBS days; their colours become
light and dark steps of your theme, so they still match it. A big font needs a big window:
a line that does not fit, or has a letter the font lacks, drops to Pixel, then to plain
type. **Plain text** is also a choice. Accents the font has are drawn; the rest are dropped
(plain type keeps them). Other alphabets are drawn in plain type. The **lyric line
backdrop** setting is black (the default, just the words) or spectrum: faint bars that move
with the music behind them, drawn only where the words are not. On Android too.

**Lyrics in other languages.** The two lyric modes used to show every Chinese, Japanese
or Korean character as `?`, and refused Hindi. A new text engine (`spektr_audio/lyrictext.py`)
knows how wide each character is, wraps by width, and draws a wide character in its own cell and
the next, which the terminal shows as one wide glyph. Chinese, Japanese, Korean, Cyrillic, Greek
and accented Latin are drawn as they are written. A line with no spaces wraps anywhere, and a wide
character is never cut in half at an edge.

**Lyrics in Latin letters.** The Indian scripts cannot be drawn as they are, so Hindi (and
Marathi), Punjabi, Gujarati, Bengali, Odia, Tamil, Telugu, Kannada and Malayalam are written out
in Latin letters: Hindi as Hinglish, "tum hi ho" for तुम ही हो. A new setting in `c`, **lyrics
script**, chooses for the rest: **Original letters** (the default) draws each language in its
own letters, and **English letters** also writes Russian, Greek, Korean and Japanese kana in
English letters (romanised, not translated). The rules are in `spektr_audio/indic.py` and
`spektr_audio/romanise.py`: no dictionary and no extra download, so they are good, not perfect.
Chinese characters, Japanese kanji, Arabic and Thai have no rules to read them by, so
they stay as they are, and a song in Arabic or Thai says "These lyrics are in a script
spektr cannot draw yet." Tested by hand in Windows Terminal; Linux and macOS terminals are untested.

**More sources.** When lrclib.net has no timed words for a song, spektr asks Kugou,
a big music service, for the same title and artist (and the length, when the player gives
it, so the right recording comes back). Its words are taken only if the singer, the title
and the length match, with Kugou's credit lines ("Drums：…", "作词：…") taken out. A whole
lookup gives up after 12 seconds. If Kugou has nothing either, spektr asks Kuwo, another
big music service, the same way; Kuwo adds a Chinese machine translation after every line
of a song that is not Chinese, and those lines are left out. A title written only in
Chinese characters can now be matched at all, by any source. lyrics.ovh was tried and left
out: its certificate has expired. NetEase was tried and left out: it does not answer from
every network.

**Finding more lyrics.** In a test of 16 Hindi songs, LRCLIB's exact lookup missed 4 and its
search found 3 of those. When the exact lookup finds nothing, spektr now asks LRCLIB's search once, with the title
cleaned of `(From "Film")` and `- Remastered` and the first artist, and takes a result only if it
is really the same song. When the lyrics it found are in an Indian script, it looks for a Latin
version of the same recording (about the same length, so the timing still fits) and uses that,
because lyrics a person spelled beat ones a rule spelled. The same server, the same two strings
(cleaned), at most two requests.

**Finding even more lyrics.** On 20 Indian hits and some Japanese and Korean ones, spektr found
timed words for 17 of 20. Every miss was a song the catalogues had and spektr turned away. Now:
a busy lrclib.net (it says "503, try again in a second" to about a third of searches) is asked
again, up to twice, instead of counting as no lyrics. A short title inside the catalogue's long one
("Oo Antava" in "Oo Antava Oo Oo Antava") is the song when the artist matches too. An artist
written in another script (米津玄師 for Kenshi Yonezu) is the same when the title and the length
agree. Kuwo's `-《Unnatural》日剧主题曲` decoration is cut from titles. Same 10 songs checked after:
10 of 10 timed.

**Three more places to look.** After Kuwo, spektr asks **NetEase Cloud Music**, then **QQ
Music**, two of the biggest catalogues of timed Chinese, Japanese and Korean lyrics. If nobody
has any words at all, it asks **JioSaavn** last: plain words, not timed, in Latin letters, for
Indian songs. Same two strings, same matching (title, singer, length). NetEase and QQ Music
refuse connections from India, so there they fail at once and cost nothing; elsewhere they were
built to their known answers and not yet tried live. A miss now costs at most 17 requests
(plus a busy server asked again), still inside the 12-second budget. Musixmatch was tried and
left out: it hands an unofficial client the same made-up lyric for every song.

**Song titles on a PC where Windows does not answer.** On one laptop the Windows call that says what
is playing never returned, and never gave up when cancelled either. spektr asked again every
5 seconds (every second with Lyrics open), so each ask left a stuck task behind, and nothing
said why there was no song name. Now an ask that runs out of time is set aside and no new one
starts until it ends. `spektr --doctor` asks for real (it used to say "available" because the
library was installed) and says "installed, but Windows does not answer" with what to try, and
the app says so once in a banner.

**Locket Beat** sends its rings out about a quarter slower.

**The wild modes go wild on the beat.** Riptide, Twin Storms, Arc Storm and Shatter used to
answer every hit the same way and follow only how loud the music was; two of them went quieter
in the drop. Now Arc Storm strikes its low arcs on every beat and Shatter breathes on every beat;
Riptide, Arc Storm and Shatter give a kick, a snare and a hat each their own move, the first beat
of a bar sets off the big moments, and they build with the song and break open at the drop. Twin
Storms is kept simple: every beat whips both storms round and sends streams across the middle,
harder on the first beat of a bar.

**Bootleg.** A third lyrics mode, made from Lyric Line and Boot, and not like either. It looks
like a netrunner's terminal, in the spirit of Cyberpunk 2077's Breach Protocol and Akira's
control rooms. Pick it and it jacks in first: a start-up screen of its own, not Boot's. The
song is the target, the lyric lookup is the ICE, a Breach Protocol code matrix fills on the
beat, then ACCESS GRANTED. A new song jacks in again. Then the terminal: a double-framed
window with a title bar, a live log scrolling one line per beat, and a prompt
(`zemo@netwatch:~#`) that echoes the word being said. The line being sung is cut out of the
log in one fixed font of its own, Alphabet (five rows, each letter drawn out of copies of itself), so the lettering keeps its size whatever
the window and the log stays in view. The line is swept as it is sung, karaoke style: the sung part burns in the brightest
colour of your theme, the rest waits dim, and the word being said is underlined. A line with no word timing
(plain lyrics) burns whole. Only the letters are drawn: a font's shaded `░` paper between
them is left out, so a word is not a grey box. The
spectrum is a side panel of meters with a breach timer (the song's time left), tempo, key and
a hazard stripe. The frame flares on the beat like an alarm. A line the blocks cannot draw is
plain type on the same dark band. No lyrics, or lookup off: you get the log and the reason.
Same lookup, same setting and same privacy line as the other two. Shuffle skips it until the
lookup is on. On Android too.

**Lyric timing, stronger.** Three fixes to how the words are read and timed, for all three
lyric modes. An LRC file's own `[offset:]` is obeyed now. Enhanced-LRC word stamps (`<00:12.50>`)
are cut out instead of drawn as words, and a line stamped word by word in square brackets
keeps all its words, not only the last. A short line before a long instrumental break is
swept in the time it takes to sing, then waits whole. It used to crawl across the whole
break, and Bootleg's burning word sat on the first word for most of it.

**TTY.** A fourth lyrics mode: the song played in a bare terminal. No frame, no netrunner, no
jack-in. It opens with `zemo@spektr:~$ play tum_hi_ho.lrc`, prints each line as it is sung (each types itself in as it finishes,
stays dim for a moment, then fades out and is gone, so old lines never pile up and take the screen;
three at most). The line being sung is big, in Geist Pixel, Vercel's pixel typeface drawn in braille
dots (a dot-matrix sign of it), small and compact, in the middle of the screen; a line too long for the font drops to Small, then Mini, never to plain type, swept karaoke style: the sung part burns, the rest waits dim. The cursor
blinks after it. At the foot, the song's time and the spectrum as a one-row sparkline. The beat
swells the glow and rolls a scanline down the screen. No lyrics is a shell error, `play: ...`. On top, a terminal window's title bar:
`zemo@spektr: ~ — play — 100×28`, and on its right a new item every bar, true things about spektr
(fps, bpm, key, palette, onsets, the line you are on) between short rambles ("no gpu was harmed").
On Android too.

**Bootleg is karaoke again.** A rework had it light only the word being said. That was not asked
for. The line is swept as it is sung once more, the sung part burning and the rest dim; the word
being said keeps its underline and the prompt still echoes it.

**The song recorder hears its keys.** `python -m tools.realmusic.record` put its focus on a hidden
box, so `q`, space and the other keys did nothing; only Ctrl+Q stopped it, and taps were lost. Fixed.

**Lyrics that keep time.** When a lyric file times every word (enhanced LRC), the karaoke sweep and
Bootleg's burning word now follow those times exactly. When it does not, the sweep shares a line's
time by syllables, not letters: a short word no longer flashes past and a long one no longer drags.
When lrclib.net has no timed words, Kugou, Kuwo, NetEase and QQ Music are asked together instead of
one after another: a song nobody has now costs about 3.5 seconds, not 7, and Kugou's answer still wins
when several come back. And Lyric Line, Bootleg and TTY draw the next line's big letters a moment
early, so a new line arrives without a hitch (the worst frame at a line change went from about 4 ms
to about 2).

**The lyric family.** Lyrics, Lyric Line, Bootleg and TTY are one family now, `lyric`, in the mode
picker and the loadouts, with one name-card font between them and the family morph when you move
from one to another. All four were gone over: a player that reports its position as "not a number"
used to crash Lyrics, Bootleg and TTY; now every time they read goes through one guard. The app
rebuilt the song's words every frame, which defeated every cache the lyric modes keep; it builds
them once a song now. Bootleg's side panel and frame are drawn a column at a time instead of a cell
at a time. Measured at 190x50: Lyrics 0.80 -> 0.57 ms a frame, Lyric Line 1.13 -> 0.82, Bootleg
1.76 -> 0.95, TTY 0.70 -> 0.62. Boot is faster too: it shares Bootleg's meters.

**The Chladni plates are 0.6 again.** Chladni, Chladni Flow and Chladni Extreme were reworked
twice for this release: Extreme to snap on every beat, then Chladni and Flow to hold a figure for
the bar. Both took the life out of them. The plate figure now follows the music every frame
again, exactly as in 0.6.0.

**Boot knows its admin.** The process list runs as `zemo`, the kernel and X as `root`. BIOS lists
an Administrator, the log starts a session for `zemo`, and the reboot stops it.

**Boot's htop has a control room.** The empty space under its summary now streams spektr's own
source code, typed out line by line, faster when the music is loud and in bursts on the beat (an
easter egg), over a sync ratio with a harmonics graph, a psy level that climbs to CRITICAL, and a
hazard stripe that steps on the beat.

**The scenes play the drums too.** Retro, Auroras, Keys, Tunnel, Tunnel In, Warp and Crosscurrent
read the same drums, beat and song as the wild family. Retro's grid runs on the beat and surges on
the kick, and stars twinkle on the hats; its sun does not react, its stripes slide down it all the
time. The tunnels' ribs pass in time and travel all the way into the middle before they vanish.
Warp jumps to hyperspace at the drop. Keys strikes its low, middle and top keys on the kick, snare
and hats. Matrix was tried and put back as it was.

**Changing mode.** The wild family has its own morph: two jagged fronts clash in from the
sides. The lyric modes draw themselves in instead of diving like the scenes.

**When something looks wrong.** `spektr --doctor` says what this machine is,
what works on it, and what to do about what does not, and every problem links
to its section of the new `docs/debugging.md`. spektr runs the quick half of
that check before it starts and warns you first; turn it off in settings
(**check on start**) or with `--no-check`. The doctor used to call Windows
Terminal "the old console window" when `spektr.exe` was opened straight from
Start or Run, because Windows does not set `WT_SESSION` for a window it hands
to Windows Terminal that way. It now asks the console which window class draws
it (`--doctor` prints it as **console host**), and no longer warns about the
font in that case.

**Banners.** spektr draws its own pop-up notes now, and they belong to what is on
screen. Each one wears the current theme: its paper, text and edge colours come from
the theme, and switching theme repaints a banner already showing. Along the top runs
a mini view of the mode you are watching: the real mode, three rows tall, in your theme,
moving with the music, with its name and the theme's beside the title. A mode that cannot
draw that small gets a strip in its family's style instead (bars, a trace, sparks, a
shifting shade, running dashes, lightning, notes). No two banners are the same:
each kind arrives its own way (a note glides in, a warning overshoots and settles, an
error lands with a shake), the text types itself in, two banners over the same mode
draw their strips differently, the edge pulses on the beat, and a banner shows the time
it has left as a shrinking line before it slides out and fades. It stays
4 seconds, 6 for a warning, 10 for an error, never under 3, longer for long text.
Hover to hold it; click to send it away.

**Every panel reads like settings.** The mode, theme, loadout and help panels lay out one
line a row, with the highlighted item explained underneath.

**One theme for the whole app.** The header, the footer, the settings panel and every picker
now wear the theme you picked, not a fixed dark grey and orange. The **auto** theme still
follows your terminal app's theme.

**Banner styles.** A new setting in `c`: **postcard** (the default, the mode playing live and
small), **name** (the mode's name, animated, never the live mode) or **minimal** (no picture,
just the framed words and the countdown). When a mode cannot draw small, a postcard shows its
name instead, in a block font, and every one of the 89 modes moves its own way: Maelstrom
whirls, Snow snows, Falling Bricks drops its letters in, ECG gets a heartbeat line. Warnings and
errors are plain framed letters with no picture, so they read cleanly.

**Mode name cards redesigned with 353 unique fonts.** The banner fonts were separated from
lyric fonts and expanded from 17 to 353 patorjk fonts. Mode names are assigned using semantic
grouping: modes are sorted by visual behaviour (spiral, scope, particle, chaotic, geometric,
liquid, tech, JP, energy, organic, abstract, bars, column, misc), and each group gets fonts
from contextually appropriate ranges within the 353 collection. The result: 86 modes mapped to
61 unique fonts, with no two visually different modes sharing a font (except modes with the
same name prefix, e.g. JP modes may share). A critical fix in this release: `fonts.load()`
now checks both the lyric-font dict and the banner-font dict; before this fix, all banner font
lookups failed silently and fell back to lyric fonts, which is why users saw the same few fonts
repeated in every mode name card.

**A startup screen.** spektr's name in a big block font, built in and then filled by the
music, with the audio device under it, for about a second while the audio opens. It goes as
soon as sound flows, or on any key, and that key still does its job. Off in settings
(**startup screen**) and never shown with barebones on.

**Twelve light themes.** `solarized-light`, `rose-pine-dawn`, `github-light`, `one-light`, `everforest-light`, `ayu-light`, `kanagawa-lotus`, `dayfox`, `modus-operandi`, `papercolor-light`, `light-owl`, `alabaster`. Sixty-seven themes, sixteen of them light.

**Boot, rebuilt.** It boots a PC to the music now: a BIOS whose memory count runs with the
energy and whose device lines are the live tempo, key and drums; a boot menu that counts
down on the beat; a service log that prints the analysis; then an htop whose CPU meters are
the bands and whose processes are the kick, the snare, the bands and the twelve notes,
re-sorting as the music moves. A big drop reboots it.

**Barebones.** A new setting in `c`, off by default: the plain app. A mode change cuts
instead of morphing, banners are plain cards (no mini view, no motion, no typing, no
pulse), and the lyric modes put a new line in place instead of easing it in. It is its
own switch, apart from eco, so eco's auto easing on battery never takes the extras away. Pressing `m` ten times gives one banner that
changes, not ten. The structured ones (the startup check, the audio status, a mode
that stopped) keep the panel layout: a bold title, a tag column with the text hanging
under it, and a dim line at the end for where to read more.

**Installing.** The 0.6.0 Windows installer stopped on every PC with
`IPersistFile::Save failed; code 0x8007007B`: a Start Menu shortcut had a `?`
in its name, and Windows does not allow that in a file name. Gone. The one-line
install used to crash with a bare PowerShell error when a locked-down PC (a
school lab, a work laptop, antivirus) refused to run `spektr.exe` or deleted
it; it now says which one happened and how to get spektr through Python
instead. `docs/debugging.md` has a new **Installing** section: every way we know
the install can fail (locked PCs, blocked networks, old Python, pip refusing,
the Linux binary, PATH), each with the words you see and what to do.

**Banners cost a third of what they did.** With a banner up, spektr used to hand the whole
screen to Textual every frame, which tripled its CPU (12% of a core to about 40%). Now it keeps
drawing the picture itself and leaves only the banner's own cells to Textual: about 14% with a
banner up. Plain cards (warnings, errors, the minimal style) redraw only when something on them
changes.

**Faster.** Busy, colourful frames are written about 2.5 times faster, through
an optional C extension; without it spektr uses its Python writer, as before.

**Eco is automatic now.** spektr looks at the machine it is running on and eases
its own frame rate to fit. On battery it draws at up to 30 frames a second, on a
low battery or with battery saver on it goes to 20, and when the whole machine is
busy or spektr is a heavy guest on a machine with few cores (its share of all the
processors above about 30%) it steps down one level at a time, at most one step
every eight seconds, and only after the pressure has lasted four seconds. It
comes back the same way, one step at a time, after twenty calm seconds, so it
never flaps. A machine that is fine, such as a desktop on mains, stays at full
quality and spektr does nothing at all. It only moves the frame rate, never the
bar count, so nothing on screen resets. A short message says when it eases off
and why, and the eco row in settings shows what it is doing right now. The choice
is **auto** (new, and the default), **on** (always 30 fps and fewer bars, as
before) or **off**. Configs that still hold the old default "off" become "auto"
once; a real "off" or "on" you chose is kept. Battery and load are read on
Windows and Linux; elsewhere spektr assumes mains power and looks only at how
hard it is working.

Fixed on the way: a saved eco **on** did nothing after a restart (it only applied
when you toggled it in settings); eco **on** did not hold its 30 fps, because the
speed-up ramp climbed back to your frame rate within seconds; leaving idle or setting
a frame rate by hand could step over eco's ceiling; and quitting while eco had cut the
bars saved 12 for good, losing the bar count you chose.

**Your own Lyric Line fonts.** Drop a FIGlet (`.flf`, `.tlf`) or TheDraw (`.tdf`) file into
the `fonts` folder beside your settings and press `r`: it is listed under **lyric line font**,
named after the file; zip-compressed files and files with a byte-order mark work too.
`spektr --list-fonts` shows every font, the folder, and any file it skipped and why.

**Your settings survive updates.** spektr writes only the settings you change, onto the
file as it is, and leaves everything else in it alone; changing nothing leaves the file
untouched. A settings file it cannot read (a typo from editing by hand) used to be replaced
with defaults on quit; it is now kept as `config.json.unreadable` and spektr says so. A file
saved with a byte-order mark loads. Writes are all or nothing. The same for `loadouts.json`.

**Fixed after a screenshot.** With the header showing, the picture was drawn one row too low
and jumped up a row whenever a banner appeared; it now sits in the same place either way.

**Fixed in the final review.** A song title from another program could carry terminal
escape codes to your screen (a web page playing media can set one); titles are cleaned
now, control characters and text-reordering characters become spaces and the length is
capped at 200. One NaN or infinite value in the chroma, which a glitchy audio driver can
produce, used to poison the key detector for the rest of the session; a bad reading is
skipped now. `spektr --doctor --save` crashed with a traceback in a folder it could not
write to (an administrator prompt in `C:\Windows\System32`); it saves to the home folder
and says so, and the debugging guide now says the report names your audio device. The
lyrics lookup task is kept alive until it finishes (Python may drop a task nobody holds)
and an answer over 2 MB is refused. Every one of these has a test, and the new
`tests/test_robustness.py` throws seeded random input at the governor, config files,
lyrics parsing, timing, the key detector and every new mode at fifteen window sizes.

**Lighter while it plays.** Profiling the whole app with a song playing found
that the modes were never the cost (1 to 2 ms of a 16 ms frame); the audio
capture thread was. Its library asked the sound card for the same number about
560 times a second, and the key detector re-judged the key on every 5 ms
analysis step. Both now do it as often as it can matter. The analyser itself
then got about 30% cheaper (0.83 ms a step down to 0.58 ms), by doing the same
work out of buffers that stay put and summing only the bins the bars actually
reach. Measured against the 0.6.0 release, on the same test song, the same window
and the same machine (two runs each, about 4 points of noise): Bars went from about
55% to about 40% of a processor core and JP Sequencer from about 52% to about 41%,
the analyser thread alone from about 36% to about 25%, and the capture thread from
about 5% to about 2%. The same song made 0.6.0 report its tempo as anything from
119 to 153 beats a minute; it says 120 or 121 now. Memory was already small (38 MB private, 54 MB with every mode
loaded) and starting up is unchanged.

Every frame the analyser publishes is now bit for bit what it was before any of
this, checked on 38600 frames of real music by
`tools/analyser_equivalence.py`.

**Faster listing.** `spektr --list-modes` reads the prebuilt mode catalogue
instead of the whole registry when no plugins are installed, so it answers
about five times quicker (415 ms down to 83 ms) and never imports numpy.

**Shuffle.** A new timing, "on the bar": a due switch waits for the next bar to
start, or for the fourth beat when spektr is not sure where the bar begins.
Shuffle no longer overwrites the mode and theme you saved. **Ctrl+S** is shuffle on
demand: one press takes one shuffle step right now, the next mode and, if the shuffle scope
says so, the theme, whether or not shuffle is on. It does not turn shuffle on or off or touch
what you saved, and with shuffle on its clock starts over so the next step does not come
straight after. Like shuffle itself it skips the lyric modes until the lookup is on.

**The package is `spektr_audio` now.** PyPI has an unrelated `spektr` package,
and installing both into one environment overwrote files. The commands
(`spektr`, and new `spektr-audio`), settings and `spektr.exe` are unchanged;
only code that imports spektr sees the new name, and old plugins that import
`spektr.api` still load.

**macOS.** New [docs/macos.md](docs/macos.md): what works, what does not, and
how to route audio through BlackHole. It is honest that nobody has run spektr
on a Mac yet.

**The code's comments** moved to `docs/code-notes/`, one page per source file.
spektr was built in debugging sessions with AI, where long comments served as
in-depth, compact descriptions; the code now keeps one-line docstrings.

## spektr 0.6.0

The release where spektr listens to the music rather than its level: which
drum hit, where the bar starts, what the chords are, and which hits are the
ones that matter. Nine new modes are built on it.

### The main hits, not every sound

The most common complaint was that spektr reacted to the quiet things: a
shaker, a ghost note, a reverb tail. Modes are now handed only the main hits,
judged by how far a hit jumps above what came just before it. On the test
tracks, a background part at -28 dB went from triggering almost every beat to
almost none. The raw detector still sees everything, because the tempo, the
drums and the bar need it.

Glide motion smooths between hits, and that made it feel late. A main hit now
punches through it for a moment at snappy's speed.

Songs above 150 BPM were read at half their tempo, which halved every motion
tied to the beat. The tempo range was folded the wrong way; it is right now.

### Drums, bar, harmony

- Kick, snare and hi-hat come as likelihoods, and a hit is named by its
  strongest drum. A clean kick reads about 0.2 on its own, so a fixed
  threshold missed every real one.
- The downbeat is found from the pattern the drums make, or from the
  harmony when the drums cannot tell, and reported as unknown when neither
  can.
- The twelve pitch classes every frame, and a key once enough has been
  heard. It says when it has not heard enough, and when nothing fits.
- Build, drop and breakdown detection is written but not switched on. It
  was tuned on one synthetic track and needs real music first.

### Nine new modes

- JP Sequencer, JP Chords, JP Panel and JP Tracker: music machines played
  by the song, built on the drums, the bar and the chords.
- Riptide, Twin Storms, Arc Storm and Shatter, a new wild family: as wild as
  Crosscurrent without the tunnel.
- Locket Beat: a steady stream of rings, bright on the beat.

JP Bars, Drift and Pulse gained colour zones, peak lamps that drop, caps on
the bars and a beat ring. Two rounds of other JP designs were tried and cut.

### On the beat

Fireworks sends a salvo up ahead of each beat, timed on the beat clock to
burst on it, within about 20 ms on the test tracks. The beat used to fire
bursts with no rocket under them, which looked like misfires. Pulse and
Shooting Star answer the beat more sharply.

### Changing mode

The new default morph, clean, gives each family its own entrance and fades
the old picture out ahead of it. It is under half the old morph's cost. The
0.5.5 morph stays as classic. The modes likeliest next are drawn once in the
background, so a first switch no longer stutters.

### Lighter

- NumPy capped to one thread: committed memory from 527 MB to 45 MB.
- The analyser reads both channels in one pass and sleeps until audio
  arrives, instead of polling a thousand times a second.
- The direct writer finds changed runs in one pass: 27 to 40% cheaper on
  colourful modes, byte-identical output.
- In silence with nothing moving, 15 fps until the music is back.

### Using it

- One-line installers for Windows, Linux and macOS.
- `pip install spektr-audio`.
- `--version` and `--help` without loading the interface; `python -m
  spektr`; a suggestion for a mistyped flag, mode or theme; flags for
  motion, morph, eco, bands and shuffle.
- The settings panel shows one line per setting and explains only the one
  you are on. The help says what every key does, and shows how many modes
  are held in memory.

### Fixed

- A visualiser that was built but never shown started a thread nobody
  stopped, which rebuilt the morph's mask. The test suite builds dozens, and
  twenty rebuilding at once froze the one on screen for ten seconds.

## spektr 0.5.5

A foundations release. No new modes and no new themes: this one is about what
happens underneath, plus the two things you see every time you change mode.

### Lighter to run

The picture now goes straight to the terminal instead of through the interface
framework a cell at a time, and only the cells that changed are sent. Measured
here at a large terminal size, that is about a third off the processor time,
and the light modes stopped dropping frames altogether.

There is also an **eco** setting: 30 frames a second, fewer bars, and shuffle
staying away from the visuals your machine has been measured struggling with.
(0.7.0 made it automatic: see below.)

### Modes change by morphing

A mode change used to cut. Now each column of the picture slides and stretches
into the shape of the new one before handing over, so one picture becomes the
other. Within a family it is quick and the outgoing picture keeps moving to the
music while it changes; between families it takes longer and gathers in on
itself on the way. Every switch morphs, including the ones you make yourself.

### It hears the first beat

A track's first hit used to be invisible, because the detector compares each
moment with the one before it and at the start there is nothing before. It is
found now, and so is the first hit after a pause.

The analyser also stopped assuming every sound card runs at 48 kHz. On a 96 kHz
device every timing inside the beat detector meant half as long as it should;
on the test corpus, accuracy there rises from 0.888 to 0.905.

### The JP meters

**JP Bars** sheds on the way down: the bulbs a falling bar leaves keep their
shape, detach, and climb. **JP Drift** is rebuilt from scratch. It was a
sandpile that tipped sideways on a beat, which took a paragraph to explain and
looked like the panel arguing with itself. Bulbs now break off a falling column
and drop down the ladder, piling at the foot.

**Terra** is gone.

### Smaller things

* The header and footer have an **auto** setting: they hide when you stop
  pressing keys and come back when you press one.
* Settings written by a newer version are no longer erased by an older one.
* Running the tests from a checkout no longer overwrites your own settings.
* Dither Storm drew five times its documented density in silence. Fixed.
* The visualiser never shows a scrollbar over the picture.
* The Linux binary is built against glibc 2.28, so it starts on Ubuntu 18.10
  and newer. The previous build needed a glibc newer than Ubuntu 22.04 had.

### Inside

The package is split into layers: `audio/`, `platform/`, `render/`, `modes/`,
`ui/` and `cli.py`, with every old import path still working. Modes load when
they are first used rather than all at startup, and at most five keep their
working memory. Every one of the 73 modes is pinned by a recorded fingerprint
that the tests check on every push, so a change that alters a picture cannot
pass unnoticed.

## spektr 0.5.0

Four new modes, and a release mostly about making the pictures that already
existed look the way they were meant to: themes that are the theme's colour
in any terminal, a tunnel drawn as lines rather than bands, a night sky that
stays dark until the music says otherwise, and frames that are never shown
half-painted. And, if you want it back, the see-through terminal.

57 modes to 61. Themes stay at 55.

### Crosscurrent

A new tunnel, next to Tunnel In. Round rings travel out toward you and
eight-sided rings travel in toward the vanishing point, in the same wireframe
at the same time, and the whole wireframe turns.

The streams are told apart by shape, not colour, and the crossing is the
mechanic: wherever a round ring and an octagon coincide the round stroke
flares, and because a circle and an octagon only meet at some angles, a
crossing is a spark sliding round the ring. The lower half of the spectrum
pushes the outbound stream and the upper half pulls the inbound one, each
against its own recent level — absolute levels do not work on real music,
where the bottom quarter of the bands had a median level of 0.00 and 0.02
across a minute of each of two tracks.

The turn follows the music. A detected tempo sets the pace at about a spoke
gap a beat (96 bpm without one), and activity scales it on a curve, from a
sixth of that for a steady pad to three and a half times it when everything is
going. It eases toward its target over half a second, so the tunnel visibly
accelerates into a busy passage and coasts out of it, and silence settles it
to a slow turn. A band that jumps pulses the spokes in its sector, and a
pulsing spoke strobes on the beat's sixteenth notes between a solid line and a
dashed one whose gaps move every strobe, so the light stutters along the line
instead of only changing colour. A strong hit sends the pulse sweeping out from
the sector that jumped most.

A turning stroke cannot be cached, and computing the whole grid every frame
cost two thirds more than a static tunnel at 400x100. Each frame works only on
the dots that can be on a stroke, found from sorted angle and depth indices,
with output identical frame for frame to the whole-grid form; it is now
cheaper than the static version was.

### The JP family

Three modes inspired by Japanese car audio hardware — the segmented LED level
meters on in-dash head units and equalisers — drawn as that panel: one shared
LED ladder, with the unlit bulbs drawn as well as the lit ones, which is the whole
difference between these and `Bars` — a bar chart with gaps in it against a
panel with the power on. Each is that ladder blended with a mechanic already
somewhere else in the app, and the family is held to that rule: a JP mode that
cannot be named "Bars × something that exists" is a clone and does not ship.

* **JP Bars** takes the note roll: the crest of a rising bar sheds bulbs
  that climb the ladder and fade, so the panel holds the level and the last
  couple of seconds of it at once. A held note sheds nothing.
* **JP Drift** takes `Dune`'s sandpile. Columns fill with the square of
  the level, and past the angle of repose they wait for a beat strong enough
  to topple them, then pour into their neighbours over a fifth of a second — so
  bass-heavy music brings columns down on the kicks and a cascade steps across
  the spectrum in time.
* **JP Pulse** bends the ladder into a dial, a spoke of bulbs per band,
  with a chaser launched on onsets.

The panels are drawn in four ink weights — lit bulb, peak, trail, unlit dot —
with the unlit colour chosen by measured contrast against the theme's
background, because on a theme like gruvbox the bottom of the ramp is the
brightest colour it has. In silence they go properly dark.

Two earlier members were cut before release rather than kept to make up the
number: a Sweep that was a scan light over a bar chart, which `Sonar` already
does, and a Keys whose piano laid 32 log-spaced bands out on a keyboard, where
a lit key never meant that note.

The family is not final. Any of the three may be changed, improved, reworked
or removed, and more modes will join it in the next major release.

### The theme's background, in every cell

In 0.4.5 the visualizer never actually drew the theme's background. Textual
draws a line-API widget's cells exactly as they are handed over, the widget's
background only fills padding, and every cell went out as a bare foreground
colour — so the terminal painted its own scheme behind them. Logged at the
byte level on Windows Terminal running Catppuccin Mocha: gruvbox rendered on
`#1e1e2e`, and flexoki-light on a dark ground instead of cream. Every contrast
decision a mode made was made against a colour that was not on screen. Every
cell now carries the theme's background.

### A see-through background, if you want it

That fix is what makes a translucent terminal look solid, because a terminal
only draws a cell translucent when the cell names no background of its own.
So it is a setting: the settings panel's **background** row, or
`--background terminal`, leaves empty cells to the terminal and lets Windows
Terminal's opacity or acrylic show through. `theme (solid)` stays the default,
because it is the only way the theme is guaranteed to be what you see. The
cost is stated in the setting: a light theme over a dark terminal is pale
lines on a dark ground, and modes still judge contrast against the theme's
background.

Two-colour modes paint the floor of their ramp where there is nothing — the
dark between Radial's wedges, the plate between Chladni's lines — so those
cells are cleared too, and a run of cells is never allowed to carry a colour
across a cleared one. Real field colours keep their backgrounds, and the
header, footer and panels stay solid. It applies live, with no restart.

### Tunnel and Tunnel In, redrawn

In a real terminal the sixteen spokes broke up exactly where they should read
cleanest, converging on the centre, and at larger sizes the whole corridor
read as a mess. Measured on the rendered braille, it was built from bands of
stretched polar coordinates rather than from lines: an undocumented depth
twist bent the spokes up to 18 degrees near the centre, their width stepped
between one and four dots, a loud ring was a filled annulus with 79% of its
dots in solid blocks, and a per-frame dither punched holes in everything and
left sixty-odd specks near the centre.

Both are now a wireframe of strokes with half-widths in real dots. The
distance to a ring comes from its depth error over the local gradient, so an
elliptical ring is the same weight all the way round, and the distance to a
spoke is an exact perpendicular. Rings thicken with their band's level but
never more than a seventh of the way to the next; a ring too close to its
neighbour to resolve is not drawn. There is no dither — depth is carried by
colour. The spokes run on into the vanishing point as hairlines that stop in a
hierarchy, each where it would touch its neighbour, and fade to near the
background as they go, so sixteen lines read as meeting at one dim point
rather than as a starburst or a ring of stubs. At 188x50 the picture went from
63-71 connected pieces to one and from 60-65 specks to none, and both modes got
cheaper.

### The cosmos family, reworked

The family's bargain is a mostly dark sky with the music arriving as events,
and inspected live every mode broke it. Faintness was a low ramp index, and a
theme's ramp is a hue gradient, so faint stars and fading trails came out as
loud as meteors. The sky is now coloured by measured contrast against the
theme's background, so faint recedes on every theme.

* **Shooting Star**: a hard hit always breaks a cluster loose, a medium one
  sometimes throws a single meteor, quiet onsets throw nothing — no meteors
  in a pad or after the music stops, where there had been. A cluster's
  trailing fragments had been culled on their first frame.
* **Constellations** grows a figure only to one of its nearest unused stars
  and ends it at six lines, instead of tangling into a knot that outlived the
  track.
* **Star Trails** stopped being a wall of arcs: no blur at rest, and arcs
  capped against the gap to the next star. About half the screen coverage and
  half the cost.
* **Supernova** waits for a hit to ask for one. The first nova had come off a
  four-to-eight-second timer and landed in the quiet opening.

### No more torn frames on Windows

Breaks that looked like rendering bugs in Tunnel's fastest ring were the
terminal showing a frame half-painted: a 60 fps capture matched back to the
recorded renders had 95 of 720 frames stitched from two. Textual only brackets
a repaint in synchronized-output markers after the terminal answers a query,
and its Windows driver never sends the query. spektr now asks on Windows;
Windows Terminal answers, every repaint is bracketed, and captures show no
stitched frames. A terminal without the mode never answers and nothing
changes.

### Under it

* `Pulse` and `Chladni (o)` came off the benchmark's over-budget list; neither
  was over budget by design, and one bad run recording them there is how a
  real regression hides.
* New test files hold each of these to what it promises: the JP family,
  the cosmos family, the tunnels, Crosscurrent, synchronized output, and the
  theme background in both its solid and see-through forms. 729 tests.

## spektr 0.4.5

Five new modes, a new mark, and a change to how you get at the modes at all:
`l` now picks which of them the app offers you, because fifty-seven is more
than anyone wants to cycle through to reach their four.

### One line to install on Windows

```powershell
irm https://github.com/MrEmoji27/spektr/releases/latest/download/spektr.exe -OutFile spektr.exe; ./spektr.exe
```

`releases/latest/download/<asset>` is a GitHub redirect that always resolves
to the newest published release, so the line does not carry a version and
does not go stale on the next tag. It fetches the portable build rather than
the installer: nothing is registered, nothing is written outside the working
directory, and deleting the exe is the uninstall — which is the right default
for a one-liner someone pastes to try a thing once.

`irm` rather than `curl.exe` because `Invoke-RestMethod` is a PowerShell
builtin on every supported Windows and needs no aliasing, and rather than
`iwr` because `Invoke-WebRequest` builds a parsed response object it then
throws away. Both work; this is the shortest that is also honest about what
it does.

Not a `pip install`, which is still pending: `spektr` on PyPI belongs to an
unrelated project, so that one arrives with a package name to announce.

### A new logo

spektr has a proper mark, drawn by **Roshan (RRDOJ)**. It is a terminal
prompt — `>` over `_` — built out of spectrum bars, with the gradient running
cyan through violet to red the way the frequency range does. The old icon was
the Bars mode in a rounded square, which said "audio meter" and nothing about
where it runs; this one says both halves of what spektr is in one shape.

It ships everywhere the old one did and in a few places it did not: the
README, the Windows `.ico`, and a full Android adaptive icon set — every
density, plus the monochrome layer Android 13 themes the launcher with.
`packaging/make_icon.py` was rewritten to generate them from the one source.

### Loadouts replace presets

`l` now opens a loadout: a checklist of every mode, where what you pick is
what `v`, `m` and shuffle will offer you from then on. Spektr ships fifty-odd
modes and nobody wants all of them in one rotation — cycling past the
forty-six you did not want to reach the four you did was the whole problem.
Picking everything is the same as picking nothing, so it does nothing until
you narrow it, and an existing config is unaffected.

Press `s` in that panel to name what you have picked and keep it. Saved
loadouts appear as `★` rows in the same list; `space` loads one into the
ticks so you can adjust it before applying, `d` deletes it. They live in
`loadouts.json` and hold modes only.

This replaces the `l`/`L` preset pair, which is a removal, so: a preset
bundled mode, theme, frame rate, bands, sensitivity and gate into one named
snapshot, which meant loading one moved four things you could already see and
change in the settings panel and had not asked it to touch. Splitting "choose
a set" from "name the set you just chose" across two keys did not help either
— you had to know both, and neither showed you what the other had done. A
loadout is one kind of thing on one key. Your `presets.json` is left on disk
rather than migrated or deleted: an entry holds a single `mode`, not a set,
so there is nothing in one that answers "which modes should be offered", and
inventing a one-mode loadout out of each would be worse than ignoring them.

`h` was reworked alongside it. It now explains what the things *are* — what a
loadout is, what shuffle actually swaps, what the `(o)`/`(q)` suffixes and the
`·plugin` marker mean, why a mode sometimes disappears — instead of only
listing keys, and every panel's own keys are spelled out. A key and a
two-word description do not tell you what the thing does.

### Five modes, and the terrain family

`Swell` and `Terra` render a height field rather than a bar chart — the band
plan becomes a landscape and the music moves it. `Constellations`, `Star
Trails` and `Supernova` join the cosmos family: one draws a figure that grows
with the beat, one is a long exposure of a turning sky, and one spends its
whole budget on a single event and waits for it.

`Shooting Star` was reworked at the same time — fragments now enter at the
edge of the display and cross it, rather than appearing partway through their
own run, and how near a meteor is decides its speed, tail and brightness
together instead of three independent rolls. Vertical separation in the band
columns got an adaptive gutter, so a wide terminal no longer smears
neighbouring bars into each other.

52 modes to 57. Nothing was removed.

### Star Trails stopped flooding the screen

Three compounding errors, all reading as a screen of solid white. The motion
blur weighted four neighbours at half each, so the kernel summed to more than
one and a single lit dot filled the field in ten seconds with no stars drawn
at all. The exposure length was fixed while the spin was not, so on ordinary
percussive material every star swept a 110-degree arc and they fused into a
disc; the exposure is now cut short against the measured spacing between
stars, which is what a photographer does anyway. And the blur was applied per
frame rather than per second, so the same passage came out twice as dense at
240 fps as at 24.

`Maelstrom` had the same per-frame bug in its dissipation, left behind when
its forcing terms were converted: the dye kept 93% of itself per second at 24
fps against 49% at 240, so the smoke lingered nearly twice as long on a slow
display.

### Motion profiles

The settings panel has a new `motion` row with two stops. `snappy` is the
tuning everything was calibrated against and stays the default; `glide` is
the slower, cava-like character — bars rise lazily, sink for most of a
second, energy leans into neighbouring bars, and transients arrive already
softened. Side by side on the same track, `glide` is the one that reads as
"busier in the centre": cava's smoothing rounds off bass hits while
sustained mids accumulate, which is most of why cava looks centre-weighted
next to spektr's faster attack.

None of it touches the analysis. The band plan, the EQ tilt, autosens and
the onset detector are upstream of the switch and identical under both
profiles — this changes how a measurement is animated, never what was
measured. And it is dt-correct throughout, deliberately not a port of
cava's gravity/integral filters: those are framerate-dependent by
construction (`framerate_mod = 66/framerate`), which is the exact bug
`motion.py` exists to keep out. `glide` reproduces the feel — slower spring
constants, a temporal pre-blend standing in for noise reduction, and a
monstercat-style neighbour spread standing in for cava's filter of the same
name — without importing the frame-rate coupling.

The Android engine takes the same row in its own settings screen, driven by
the same Python profile table, so both platforms move the same way.

## spektr 0.4.0

First release with a prebuilt binary for every platform: Windows exe and
installer, Linux binary, Android APK. macOS still runs from source.

44 modes → 65. 49 themes → 55. Two things underneath the app are new — onset
detection and subcell rendering — and most of the rest follows from them. The
Android port lives here too; it has its own version line and its own section
below.

### Onset detection

Anything that reacted to a beat before this release was reacting to bass
energy, because that was the only thing available. A kick and a sustained low
note look the same to a level meter, and modes built on one were driven by the
other about as often.

`spektr/analysis.py` now carries a real detector: half-wave rectified spectral
flux, log compression, adaptive median-plus-MAD thresholding, peak picking per
sub-band, a refractory period, adaptive whitening, two region gates, and a
rescue arm for hits masked by the drum before them.

`tests/onset_eval.py` is an 11-scenario
MIREX-style corpus with ±50 ms one-to-one matching, written against the
problem rather than against the implementation, and `tests/onset_score.py`
fails the build if the score drops:

```
scenario               P       R       F
click              1.000   0.875   0.933
four_on_floor      1.000   0.938   0.968
kick_snare         1.000   0.938   0.968
breakbeat          1.000   0.938   0.968
pad_under_kick     1.000   0.938   0.968
swing              1.000   0.938   0.968
tempo_ramp         1.000   0.974   0.987
quiet              1.000   0.938   0.968
silence            1.000   1.000   1.000
noise              1.000   1.000   1.000
note_stream        1.000   1.000   1.000
total              1.000   0.940   0.969
```

Precision is 1.000 everywhere, which matters more than recall here: flashing
on a beat that did not happen is worse than missing a quiet one. Most
remaining misses are the first event of a track, where there is no history to
compare against yet.

Breakbeat took the longest. It sat at F 0.720, and every missed hit died in
the flux peak test below the track's own median flux — the kick owned the
single scalar peak picking ran on, so no threshold could have found them. The
fix was to peak-pick per sub-band and merge.

Modes read this through four fields on `Ctx`:

* `onsets` — beats since this mode's previous frame. Differenced once, so a
  mode that skips a frame does not miss a beat or see it twice.
* `onset_strength` — how hard the hit was, which is a different question from
  how loud the track is. They come apart exactly where it matters: a quiet
  track with a crisp snare.
* `pulse` — a beat-locked swell, 1.0 on the beat and decaying through the
  bar. Onsets are discrete and only exist on the frames the peak picker
  committed on, so a mode driven only by them coasts in between; on a slow
  track that reads as a still picture jerking four times a bar. This fills the
  gaps, and returns 0.0 rather than a permanent full swell when there is no
  tempo — which is the trap the raw beat phase sets.
* `drive` — how percussive the signal is right now, per hop, safe to read at
  any frame rate. Answers "how much attack is in the signal" rather than "was
  there a hit this frame", so it is the one to drive rates with.

### New: sub-cell rendering

A terminal cell is one character in one colour. Everything spektr draws has
had to fit that, and the usual escape is braille — 4×2 dots in a cell, but all
eight the same colour.

The octant block (U+1CD00–1CDE5) gives 2×4 lit regions with a foreground and a
background colour, so a cell can hold two colours and eight sub-regions at
once. Twelve modes now have an `(o)` variant that uses it: the same mode,
drawn as a surface instead of as a lattice.

* `Scope (o)`, `ECG (o)` — the trace as a continuous stroke rather than a
  column of dots.
* `Radial (o)`, `Sonar (o)`, `Maelstrom (o)`, `Plasma (o)` — solid fields.
* `Chladni (o)`, `Chladni Extreme (o)`, `Chladni Flow (o)` — the plate figures
  at dot-grid resolution.
* `Kaleidoscope (o)`, `Kaleidoscope Ultra (o)` — the latter antialiases the
  seams between facets.
* `Valentine (o)`.

Fonts are the catch, and the reason this is opt-in rather than automatic. The
octant block is new enough that most fonts have part of it or none of it, and
a missing glyph draws as a tofu box, which is worse than the staircase it
replaced. So:

* spektr never emits the eight octant patterns fonts most often lack. Each
  is widened to the nearest shape that is a Block Element or a safer octant —
  an isolated subcell grows to its quadrant, three-quarters fills. Growing
  rather than dropping, because at a 4x4-pixel subcell the difference is
  invisible where a hole in an outline is not.
* `Quadrant` cells (2×2, from a much older Unicode block) are the fallback for
  fonts without octants at all.
* `spektr --glyph-test` prints every glyph the app can emit, so you can see
  what your font has before choosing.
* The variants are off the menu by default. Turn them on in settings.

The base modes are unchanged and still the default. `(o)` and `(q)` name the
geometry — octant and quadrant — rather than claiming to be "Fine", which the
earlier naming did and could not always deliver.

### New modes

Nine, plus the twelve variants above.

* **Shooting Star** — a night sky, mostly empty and mostly still, with meteors
  thrown from a drifting radiant on the beat. Built on the opposite bargain
  from every other mode here: the music arrives as events rather than as a
  level being redrawn, which is only possible now that events are detected.
* **Snow** — Rain's sibling and deliberately its opposite. Three depth planes
  of crystals, no radiant, nothing in the background.
* **Valentine** — a heart with a seamless interior depth built from a radius
  table.
* **Locket** — a heart-shaped tunnel that emits pulses from its outline, each
  on a path of its own.
* **Kaleidoscope** — a mirrored tube. `Kaleidoscope Ultra (o)` antialiases the
  seams.
* **Tunnel In** — Tunnel with the rings travelling the other way. Rings are
  visible from the frame they spawn on.
* **Dither** — a one-bit field with directional waves and absolute-tiled Bayer
  ordering.
* **Dither Storm** — the reactive one.
* **Dither Storm Extreme** — the saturating variant, kept on purpose.

**Removed: Flipbook.** It was a frame sequencer rather than a visualiser and
never earned its slot.

### New themes

Six saturated single-hue ramps: `emerald`, `sapphire`, `amethyst`, `citrine`,
`tangerine`, and `indigo`.

They fill measured gaps rather than crowding the set. There was no saturated
violet at all; the greens were muted or scientific; the blues were all
atmospheric and cold where sapphire is jewel-bright; and no theme was a plain
vivid orange, only heat ramps passing through it on the way to yellow.
`indigo` was the last hole — bucketing every theme's mid anchor by hue leaves
240–269° the only empty range, with sapphire stopping at 216 and amethyst
starting at 271.

The theme editor can now pick a colour rather than only nudge one.

### Performance

The frame budget is 16.7 ms at 60 fps and the whole app has to fit in it.

* `make_strips` run-length encodes the whole grid in one pass instead of row
  by row.
* Ten modes were rewritten around what was actually costing rather than what
  looked expensive: Radial, Dune, Ember, Vinyl, Arcs, Pulse, Auroras, Tunnel,
  Scatter and Kaleidoscope. Most were rebuilding something every frame that
  does not move.
* Four modes moved to float32.
* The colour block coarsens sooner, so a large terminal stays playable.
* `tests/bench.py` can now fail. It ratchets each mode's cost against a
  recorded multiple of the median mode, and it gates on the statistic that
  survives a second run — the earlier one drifted with machine phase and was
  red on a clean tree. It printed every number needed to catch a mode sitting
  at 10.8 ms for the whole of the project's life. Nothing read them.

### Fixed

* **The analysis hop rate was tied to the capture block size.** Change the
  device and the rhythm reading changed with it. Decoupled, and pinned by a
  test.
* **Non-finite samples reached the FFT.** Zeroed at the ring buffer instead.
* **`d` leaked a settle thread on every press.** Reopening the device now
  cleans up after itself.
* **The status line's audio gate disagreed with the analyser's**, so the app
  could report silence while drawing, or the reverse.
* **The goniometer's geometry was wrong**, along with three claims in comments
  around it that described what it was supposed to do.
* **A 1-D stereo buffer crashed the scope and stereo modes.** Rendered as mono
  now.
* **`make_strips` divided by a zero-width grid**, and **Flame divided by a
  zero flame width**.
* Edge cells are cut rather than stippled, coloured by each side's mean rather
  than by its extremes, and only dithered when there is actually an edge in
  them.

### The app

* **`h` opens a help panel**, generated from the key bindings so it cannot go
  stale. It shipped broken twice — first taking the app down on a `[` in a key
  label, then opening an invisible panel because it appeared in no CSS rule —
  and the tests now check that rows actually paint rather than that a widget
  mounted.
* The mode picker lists names rather than prose.
* Each ramp index drifts as far as its own colours allow, rather than every
  index sharing one limit.
* The settings panel is held to the invariants that keep it openable.
* `spektr --glyph-test`.

### Under it

* The engine/frontend boundary is written down, and the config directory is
  handed in rather than reached for. This is what made the Android port
  possible: the port supplies its own frontend and runs the same engine
  unmodified.
* Modes can declare which mode they belong behind, so the picker orders itself.
* The shared polar geometry lives in `modes/__init__.py` rather than being
  re-derived in each mode that needs it.
* Tests run on every push and pull request, and the whole suite runs rather
  than four files out of fifteen.
* Tagging a release now builds and attaches the Windows exe, the Windows
  installer, the Linux binary and the Android APK from one tag.

## Android v0.6.0 — ships in spektr 0.7.0

### The engine, two releases on

The port runs spektr's engine unmodified, so it carries everything since the
0.4.0 build: the music analysis (drums, bars, the chords and the key), the
rewritten beat tracker, the wild family's own morph, and the package rename to
`spektr_audio`. Synced again on 2026-10-09, so it also has the Chladni plates that
hold their figure, Boot's faster meters and the banner fonts. Modes that only make sense
on a desktop terminal are hidden from the picker: **JP Stack**, **JP LED Wall**, **Falling Bricks**,
**Falling Bricks Wide**, **Band** and **Boombox**. The lyric family is in, read from Android's own
media session once notification access is on.

The version moves because the APK's contents did, and this is the fix for a slip:
spektr 0.6.0 shipped a new engine under the 0.4.0 number, so a phone that had the
0.5.0 build installed saw the same `versionCode` (400) and would not update over
it. It is 600 now (0.5.0 builds went round as dev builds), so this one installs over
all of them.

Not yet tried on a device: the renamed package and the new beat tracker have run
in the tests and on a desktop, not on the tablet.

## Android v0.4.0 — ships in spektr 0.5.0

### The new engine

The port runs spektr's engine unmodified, so everything in 0.5.0 that is
drawn rather than terminal-specific arrives here too. The picker offers
**Crosscurrent** and the three **JP** modes, 62 of the engine's 74, and
Tunnel, Tunnel In and the cosmos family draw with their reworked geometry and
contrast.

The terminal-only changes do not apply: the see-through background and
synchronized output are about how a terminal paints cells, and the app paints
its own.

The version moves because the APK's contents did: a different engine under
the same `versionCode` (300) could not be told apart from the last build. It
is 400 now.

## Android v0.3.0 — ships in spektr 0.4.5

### The scene view

The height-mapped terrain renderer is gone and four raymarched scenes have
taken its place — **Metaball**, **Wormhole**, **Monolith** and **Lattice** —
drawn entirely in a fragment shader. This is a change of kind, not of degree.

The old renderer asked Python for a picture: a float per pixel, every frame,
about 33 ms of numpy on the tablet, and then displaced a grid mesh by it. What
it could ever be was therefore one thing — a lit sheet — and on a device it
read as a strip of landscape floating in a black frame, which is exactly what
it was.

The scene view ships no picture at all. A frame is forty floats: energy, bass,
mid, treble, an onset envelope, the beat phase, and twenty-four bands. The
shader builds the world from them. Three things follow. It fills the screen by
construction, because there is no mesh to frame and no camera distance to
solve — every pixel is in the scene, and the ray through it either hits
something or hits the sky, which is drawn in the theme's colours too. It costs
almost nothing on the Python side: 172 bytes and no arrays, against a mode's
worth of numpy per frame. And shape is free — fusing metaballs, an infinite
tunnel, a fractured solid and a lattice running to the horizon are four `map`
functions rather than four geometry pipelines.

Colour still comes from spektr's 64-entry ramp, uploaded as a texture, so all
fifty-odd themes work here unchanged. The surface renders at reduced
resolution and is scaled up by the display hardware: a raymarcher is
fill-bound and the panel is 1536x2560, so at native resolution the cost is
four megapixels of sphere tracing, which no phone GPU does at thirty frames.
Half is invisible on an organic scene and four times cheaper.

### The launcher icon

The new mark, as a proper adaptive icon: every density, a foreground and
background layer, and the monochrome layer Android 13 uses to theme the
launcher with the wallpaper. The old build shipped a single flat drawable.

### Also

The motion row from the desktop settings panel is here too, driven by the same
Python profile table, so both platforms move the same way.

## Android v0.2.0 — ships in spektr 0.4.0

### The picker release

**Modes and themes are pickable on the device.** v1 shipped one hardcoded mode
and one hardcoded theme, because the risk worth retiring first was whether the
engine ran at all, not whether the menu was nice. It runs, so: 52 modes and 54
themes, chosen from the screen, remembered across launches.

The theme picker draws colours rather than names. Fifty-four names is a list,
not a choice — nobody knows what `ayu-mirage` looks like, and finding out by
selecting each in turn is the whole afternoon.

The picker offers 52 of the engine's 64 modes. The twelve `(o)` variants draw
through Unicode 16 octants (U+1CD00 and up), which no font on Android has yet;
listing them would mean twelve entries that render as tofu. They are still
selectable by name, so a saved setting naming one keeps working.

**A settings sheet**, behind a button on the home screen:

- **true black** — background goes `#000000` and the ramp's bottom third fades
  into it, in linear light. An OLED pixel showing black is switched off, so on
  that panel this is not a darker theme, it is less screen.
- **smooth** — draws the picture instead of the glyphs (see below).
- **sensitivity** — the same 0.15–8 trim as the desktop's `[` and `]`.

**The home screen previews the selected mode**, live, before any capture
consent. Better for picking a mode, and it is also the reason the renderer
could be tested at all — the grid previously drew nothing until the OS
screen-capture dialog had been accepted.

Also: prev/next mode buttons, chrome that hides on a tap over the picture, and
a "made by zemo" footer.

### New mode: Shooting Star

The first of a cosmology family, and built on a different bargain from
everything else: the picture is mostly empty and mostly still, and the music
arrives as events rather than as a level being redrawn. A mode that is 98%
dark has to earn its reactivity from timing, so the onset detector *is* the
mode here rather than a garnish on it.

The meteors come from a **radiant** — the one point a real shower appears to
diverge from, because meteors travel parallel and only look otherwise. It
drifts, so a long session does not put every streak on the same diagonal. A
harder onset throws a brighter, longer, faster one from further out; that is
`onset_strength` rather than `energy`, because a fireball should answer to how
sharp the hit was and not to how loud the bed under it is.

The base spawn rate is deliberately low. There is one, so silence is not a
still image, but a mode built on events is ruined by a steady supply of them.

Written into `spektr/modes/cosmos.py`, which the family will share.

### New mode: Snow

Rain's sibling, and deliberately its opposite in how it moves. A raindrop
falls fast enough that its own motion is the shape, which is why Rain draws
each drop as a streak. A snowflake has almost no terminal velocity and a great
deal of air resistance, so it hangs, sways and arrives — drawn as a crystal
that drifts on its own sine and is pushed around by a shared wind.

Three depth planes: a five-dot crystal in front falling fastest and swaying
widest, a diagonal speck in the middle, a single dim dot far back. Without
that parallax a screen of white dots is noise; with it, it is depth.

No bokeh behind the glass. Rain's blurred circles are lights seen through a
wet window — a thing that happens indoors looking out — and snow is the
weather itself.

Snow also lies: flakes reaching the bottom add to a per-column depth that
slumps sideways and melts back slowly, so a loud passage leaves drifts along
the floor for a while after it has gone. Mid band sets how thickly it falls,
energy how fast, and `ctx.drive` gusts the wind sideways, so percussive
material blows the fall about rather than only thickening it.

### Fixed: the cell was the wrong shape, so nothing round was round

Every mode in the engine assumes a terminal cell — about twice as tall as it
is wide. That assumption is load-bearing: it is why Radial's rings are round,
why Kaleidoscope's symmetry is symmetric, and why the modes that halve a
vertical velocity or a horizontal delta do so at all.

DejaVu Sans in a Compose line box is **1.53:1**, not 2:1. So every one of those
corrections was over-correcting by a quarter, on every mode, since v1.

The cell is now forced to exactly 2:1 and the glyph squeezed horizontally to
fill it (measured on the tablet: 14.5×29.0 px, squeeze 0.763). Squeezing
rather than padding, because a block element has to keep tiling — U+2588 fills
its advance box, so scaling the box scales the fill and solid areas stay
solid. Adding leading instead would put a gap between every row.

### Fixed: Fireworks burst low and sideways

Two faults, both measured rather than guessed, and both in the mode rather
than the port.

**Bursts were 2.4 to 3.6 times wider than tall.** The shower's vertical
velocity was being halved, which reads as an aspect correction and is not one:
a terminal cell is twice as tall as it is wide and braille puts four dot rows
and two dot columns in it, so a dot is already square. Halving it a second
time made every shell an ellipse. Now isotropic, and only gravity bends it —
measured at 1.20–1.77, the remainder being the fall, which is real.

**Rockets never used the top of the screen.** Burst height was mapped from
`ctx.energy`, which is the mean over every band — and with the analyser's
autosens normalising the loudest band to about 1.0, a busy track means a mean
of 0.25 to 0.35, not 0.8. The old mapping wanted 0.77 before it would send a
shell high, so in practice rockets burst at 56–65% of the screen height and
the sky above them was never used. Recalibrated: 75–89% across the range music
actually produces.

Both apply to the desktop too — the mode was mis-calibrated on both, and the
tablet's wide screen is only what made it obvious.

### The changelog is in the app

On the home screen, behind **what's new**, with each version collapsible —
the newest open, the rest shut, because what you want from a changelog is what
changed *this* time. It is the same `CHANGELOG.md` you are reading now, copied
into the APK at build time rather than kept as a second copy, so the shipped
one cannot quietly fall behind.

### New: a detail setting

How many rows of cells fit on the screen — the app's resolution, and the one
number that decides how coarse everything looks.

It matters most for the modes that draw at cell resolution rather than into
braille dots. Needle's dial and pointer are built from whole cells, so at 40
rows on a 2560-wide tablet one cell is a 21×42 pixel pixel and the meter reads
as broken rather than as coarse. At 72 rows the same dial is a fine arc.

24 to 72 rows, in the settings sheet. More rows is a finer picture and more
cells to compute and draw; which trade is right depends on the screen and on
how far away you are sitting, which is why it is a setting.

### Fixed: ECG drew a rule across the middle of itself

Its scroll buffer starts as zeros, and zero is the centre line — so every
column the trace had not reached yet drew a dot exactly halfway up, and a
screen's worth of them drew a hard horizontal line through the middle of the
mode. It reads as part of the display rather than as an absence of data, and
it appeared every time the mode was selected, on every resize, and for the
whole of any silence — which is exactly when there is nothing else to look at.

Unwritten columns now draw nothing. Measured before and after through the full
Android engine: the centre dot-row went from covering 100% of the width on
every single frame to covering only what the arriving signal actually puts
there.

### Fixed: a dozen modes drew sheared

The bug was in the renderer, not in any mode. It measures one cell from U+2588
and draws a whole run of identical glyphs as a single string — which only
lands on the grid if every glyph advances by exactly one cell, and in DejaVu
Sans almost none of them do. Braille is 0.7324 em against the full block's
0.7690, so each braille glyph in a run sits 4.8% of a cell left of the one
before it and a hundred-cell row finishes five cells adrift.

Locket, Tunnel, Dither Storm, Gonio, Valentine, Vinyl, Radial and the rest
were all affected. The block-element modes were not — which is exactly why
Kaleidoscope looked perfect in v1 and hid this for a whole version.

Fixed with tracking rather than scaling: `letterSpacing` pads each glyph's
advance out to a cell without touching its shape. Measured afterwards on the
tablet, the dot lattice has period 13.474 px at the left edge and 13.474 px at
the right — 0.00% drift across 1968 px.

### Fixed: Matrix would have shipped as tofu

`Matrix` draws entirely in halfwidth katakana (U+FF71–FF9D) and DejaVu Sans,
the only font the APK carries, has none of it. Invisible from the Python side,
which was perfectly happy. Anything the bundled font lacks now goes to a
second Paint on the platform's fallback chain, and `tests/test_android_font.py`
renders every offered mode and checks its codepoints against the shipped
font's cmap, so the next one fails in CI instead of on a tablet.

### New: smooth rendering

A cell is not a pixel. Chladni computes a smooth nodal field and then picks
one half-block to stand for each cell, so on a 118×34 grid you see a mosaic of
something with four times the detail in it. With **smooth** on, the mode runs
at a higher grid and the field it actually computed is sent whole, blitted and
filtered — continuous curves and thin streaks of light instead of staircases.

Same renderer, not a second one: the field is exactly what the braille dots
and half-block halves would have shown. Work is capped by total cells rather
than by a fixed multiplier, so a bigger screen gets a smaller multiplier
instead of a dropped frame. Measured at 29.5 fps on the tablet at 4×.

### Performance

Measured on the tablet rather than guessed at. The Python render turned out to
be 3.5 ms a frame against a 33 ms budget — the cost was all on the UI thread,
which is not where anyone would have looked first.

- **Spectro's draw: 16 ms → 10 ms** at the 50th percentile (90th 17 → 11, jank
  87% → 24%). Two causes. The foreground pass built a `StringBuilder` per run
  to hold what was usually a single character — thousands of allocations a
  frame on any mode with fine detail. And the background pass ran for
  two-plane modes, which have no per-cell background, so every rect it drew
  was the surface's own colour painted over itself.
- **The field multiplier adapts to the mode.** At 4x the tablet's grid Chladni
  costs 1.4 ms a frame and Tunnel In 11.5 — same cell count, but braille
  carries eight picture pixels per cell where half-blocks carry two. A fixed
  multiplier is wasted detail on one or a dropped frame on the other, so it is
  a control loop on the measured render time, driven by a running average
  because individual frames scatter too much to steer on.
- The grid renderer built a fresh `TextStyle` per run and called Compose's
  `drawText`, which is a full measure-and-shape pass each time. Replaced with
  one reusable `android.graphics.Paint` drawing to the native canvas:
  **93 ms → 19 ms** at the 50th percentile, 125 → 25 at the 90th.
- The render loop slept a whole frame *after* the work, making the period
  render + 33 ms. Paced by deadline instead: **10.7 fps → 29.7 fps**.

### Removed

- **Flipbook**, and with it `spektr/asciiart.py`, the `ascii_reel` and
  `ascii_fx` settings, its two settings rows and its tests.

### Diagnostics

Debug builds log fps, frame time, energy, onsets/s, peak band and raw sample
peak once a second. A port has no window onto itself, and every number that
decides how a mode behaves lives on the Python side of the boundary.

## Android v0.1.0 — the first build that ran on hardware

First build that ran on hardware. Chaquopy hosting CPython and numpy
(~0.5 s to import the whole engine), `AudioPlaybackCapture` feeding the
analyser, and a Compose renderer drawing the engine's own glyphs and colours.
One mode, one theme, deliberately.

Fixed on the way: a `NullPointerException` before the first frame — Chaquopy's
`PyObject.get` is *attribute* access, so `BUILTIN.get("gruvbox")` asked a dict
for an attribute of that name and returned null. `RECORD_AUDIO` was missing
from the manifest, without which `AudioPlaybackCapture` cannot be built at
all. And the Python bridge had rotted 101 commits behind the engine it wrapped,
calling an `Analyser.snapshot()` that never existed.
