# spektr for Android

The Android port is part of spektr's main repository and is merged into `main`.
It puts the same audio visualiser engine on a tablet or another spare Android
screen. The APK carries its own version line: Android v0.6.0 ships inside the
spektr 0.7.0 release, and its derived Android `versionCode` is 600.

This is an ambient display for a big screen, not a tool. It is meant to sit on a
desk or stand and be watched while another device does the work.

**Tested on one device:** a Lenovo Tab P11 Pro Gen 2 (TB132FU): an 11.2-inch 2560x1536 OLED at 120 Hz, MediaTek Kompanio 1300T with a Mali-G77 MC9 GPU, Android 14, 320 dpi. Every
screenshot, benchmark and frame rate in this file comes from it. The app is landscape only and
looks its best on a big screen held sideways, like that one. Smaller screens and other GPUs
work, with the scenes fitted to them, but have not been seen. It visualises
the device it runs on: Android cannot read the audio playing on a different
computer, so a tablet running spektr can show the tablet's audio, not the audio
coming from your PC.

## What it looks like

<p align="center">
  <img src="https://raw.githubusercontent.com/MrEmoji27/spektr/main/assets/android-hero.avif" alt="spektr starting on a tablet: the intro, then the home screen on Lanterns, ember" width="100%">
  <br><sub>Cold start on the Lenovo Tab P11 Pro Gen 2 (11.2", 2560x1536): the intro, then home on Lanterns, drawn by the GPU, <code>ember</code>.
  The picture behind the buttons is the engine running, not a still.</sub>
</p>

The home screen renders a live preview of the selected mode before capture
consent, so choosing a mode does not require going through Android's permission
dialog first. There is no sound yet, and on silence a few modes lie flat: the
meters, the scopes, Warp's stars, Twin Storms. Those fourteen (`IDLE_MODES`) breathe a little
instead, on a faint slow drift (`spektr_idle.py`: low bands swelling, a small
turning stereo figure, no beats). The rest keep their own quiet, which already
moves. Capture starts and the drift is gone.

**The home screen is a screensaver.** It keeps the tablet awake, and left
untouched for 20 seconds with no panel open, the name, the deck and the hint fade
out over a second and the mode rises from 35% to 70% brightness: nothing stays
still on an OLED for hours. The first touch only wakes it (it presses nothing),
and home is back. Settings, screensaver: off, and the tablet sleeps on its own
timeout as before.

**OLED protection.** Everything on screen, the picture, the controls and the words,
drifts a few pixels (3 dp each way) on a slow orbit, a pixel every several seconds,
two periods of 431 and 307 seconds so the path does not repeat soon. Nothing sits on
the same pixels for hours, and it is too slow to see. The GL renderers draw to the
screen offset (`OledShift`); Compose moves the controls and the lyric overlays by
the same amount, so the words stay on the grid's cells. Settings, oled protection:
off holds everything still. The mode picker offers 87 of the engine's 106 modes (86 visuals, and None), and the theme
picker contains all 80 themes, and your own, filtered by all, dark, light or yours: "new" opens an
editor (a strip of the colours being made, a joined control to pick which colour, three sliders
for it with the picture following, a switch for your own background and text, and a note when
yours looks like a theme that exists). On Christmas Tree the picker also offers `christmas (this
mode)`, the tree's own colours, on unless another theme is picked on it. The twelve `(o)` mode variants are not offered:
they use Unicode 16 octants, which no Android font currently provides. Falling Bricks,
Falling Bricks Wide, Band, Boombox, ASCII Orb, JP Stack and JP LED Wall stay on the desktop.

Lyrics can come in the song's own script (settings, lyrics script: native): Japanese, Arabic,
Thai, Malayalam and the rest, drawn by Android's own text engine over the grid, right to left
where the language is. Settings also hold lyrics align (left, centre, right) and lyrics timing
(50 ms a press). 0 ms is right for most songs. A few were timed a little early or late: move it, then
put it back to 0 for the next song. For a Bluetooth headset's delay, set it later and leave it.

**Flashing light.** Some modes flash more than three times a second with fast music. The app says so
once, on the first home screen, and names them; the note stays in settings, about.

**Easy to read, and to hear.** Quiet text takes as much of the theme's colour as it needs for 4.5 to 1
on that theme, light ones too. Every switch, choice and tile tells a screen reader what it is and
whether it is on. This was checked by reading what the app reports to Android, not yet with TalkBack
running.

**The deck stays centred.** Its width goes with the mode, so its buttons move when a chip comes or
goes. A quick second tap where "next" just was is another "next".

**Native letters.** Many songs in every Indian language are only in Latin letters online, so even
in native they came back in Latin. With **native letters** set to convert (off by default, right
under lyrics script, and only with native), romanised words are written in their own script
instead, for Hindi, Bengali, Punjabi, Tamil, Telugu, Malayalam, Kannada, Marathi, Gujarati,
Urdu, Sindhi and Sinhala: a word list first, then the common spellings, then letter rules. The
song's language is guessed from the words, English words in the line stay in Latin, a song
already in its own script is left alone, and the timings do not move. A stored **hindi letters**
value is carried into the new setting. The desktop has the same setting.

The controls sit in one floating **deck** at the bottom of the screen, where a thumb reaches:
the mode with arrows either side (its group under it when the group is not just its own name),
the theme with a swatch, shuffle, font (for the lyric modes that take one), smooth while
capturing, settings, and stop or start in the theme's accent. Settings, **deck**, picks the look:
"flat" (the default) is one surface with the controls bare on it and settings as an icon; "boxed"
puts each control in its own box, settings labelled. While capturing, a tap on the picture shows
the deck and it hides itself four seconds after the last touch (the thin line under it counts
down). Any open panel hides it, home or capturing: the panel used to cover half of it. On a narrow
screen the controls keep their icons and drop their words.

The home screen's "spektr" is set in Orbitron (weight 800) in the theme's own ramp
(`HeroWordmark`). Inside its letters soft blobs of the theme's colours drift like a lava lamp, and
the letters breathe a slow bloom. Home listens to nothing: no capture runs there, so the glow
keeps its own time. The glow needs Android 12.

An easter egg: play a song whose words or title are in another script, from home or while
capturing, and as soon as the song is found the name turns into that language (スペクトル in Dela
Gothic One for Japanese, спектр, स्पेक्ट्र...): a soft edge sweeps across it, left to right, new name
behind it. A tap on the name, or on the small one at the top left while capturing, swaps it back
and forth.

Modes and themes open in a panel on the right. Modes is just the groups and their tiles, every
tile one height, opened at the group of the mode in use. Picking one keeps the panel open, so you
judge it live behind the panel. It closes on the close button, the back gesture or a tap on the
picture, never on a scroll. The font panel's real-text faces have tabs that jump to each script.

**The lyric modes** (Lyrics, Lyric Line, Lyric Gonio, Lyric Gonio Hollow, Lyric Rain, Bootleg, TTY) run here too. They need
to know what is playing, and Android only tells apps with notification access.
Switch it on once (the app shows a button when a lyric mode is picked, and
settings has a "song titles" row). spektr reads the title, artist, length and
position from the player's media session and reads no notifications. The words
are looked up online, the same sources as the desktop, on a thread of their own.

**Lyrics, Lyric Line and TTY draw real text.**
The words are set by Android's own text stack, not in grid cells: every script shaped, any size,
and the list glides up at the screen's own rate between frames. Lyric Line shows the line being
sung as big as fits in three rows; the old line rises out as the new one rises in. The engine still
picks the line, how far it is sung and how bright it is; the app only lays it out (`LyricStage.kt`).
TTY keeps its terminal in the grid (title bar, prompt, the time and sparkline at the foot) and
types the line being sung big in monospace, letter by letter as it is sung, a block cursor after
it, the three lines before it dimming above. The old grid look is hidden, not gone: tap "made by zemo" on the home screen seven times and
settings gains a "classic lyrics" row (real or grid; grid brings back the Lyric Line fonts).

The **font** chip shows only with a lyric mode on screen. In real text (Lyrics, Lyric Line, TTY) it lists
the system's own faces, each tile set in its face: sans in four weights, condensed, small caps,
serif, monospace, serif monospace, casual and cursive, remembered per mode; then fonts for the songs'
own scripts, each tile showing a few words in its script, across Japanese, Korean, Chinese,
Hindi, Bengali, Punjabi, Gujarati, Kannada, Odia, Sinhala, Tamil, Telugu, Malayalam, Arabic (with
Urdu), Thai, Cyrillic, Greek and Latin. They ship in the app's `fonts/script` asset folder
under the SIL Open Font License (`LICENSES-OFL.txt` beside them); a letter a font lacks falls back
to the system's.
In grid, Lyric Line, Bootleg and TTY each remember a font you pick: the **font** chip shows when one
of them is on screen, and the panel lists those of the 51 that fit this screen (for TTY, a long line too), plus the mode's own.
Those are grid letters, so each tile shows the font drawing a word in cells, in the grid's own
monospace face, sized to fit: picked by eye, not by name.

Box-drawing characters are not typeset. The grid centres every glyph in its cell, which
keeps braille on the grid but left a gap either side of a `─`; they are drawn as lines from
the cell's centre instead (`BoxArt.kt`), so frames join.

The settings panel is wide, with a menu down the left (lyrics, picture, motion, device, about;
the release at its foot) and one page at a time on the right; on a phone the menu is a row of
tabs. Each setting shows one line about itself and "more" for the rest, its choices to the right
in one joined control; on/off settings are switches. **About** shows the release, the Android
app's own version (a DEBUG badge on dev builds), when it was installed and the device, with
what's new, the font licences and a "copy info" button. In it: **full screen**
(hides the status and gesture bars, on by default); **shuffle** (off, or modes, themes or both,
then every 8 to 60 seconds; the interval shows only while it is on); **stop** (glide, morph,
fade); **deck** (flat or boxed); **lyric size** (normal, large, larger, huge: 1x to 2x, Lyrics and Lyric Line); **lyric sweep** (smooth, word, line); **word pop** (jump, glow, off); **song titles**; **true black**
(background `#000000`, the ramp's floor fades into it, an OLED pixel switches off; the theme
picker's swatches show it too); **smooth**;
**frame rate**; **glow**; **detail**
(how many rows of cells fit on the screen; "auto", the default, follows the screen's height and
the way it is held: 40 rows across and 72 upright on a 10-inch tablet, as many rows of that size as
any other screen holds; the real-text lyrics ignore it); **bars**, **motion** and
**sensitivity**, as on the desktop.

**Smooth** draws the field a mode computes as a picture instead of typesetting
its glyphs. It is right for modes that are maths, like Chladni, Plasma and the
Dither group, where more resolution only means a finer picture. It is wrong for
modes that lay out digits or meters for the grid, like VFD. So it is kept per
mode: the field modes start smooth, the rest as cells, and the smooth control on
the deck while capturing flips the mode on screen.

**Frame rate** is 60 by default, up to 120, which is what the tablet's panel
shows. A mode too heavy for the rate runs the highest even step under it (120,
90, 60, 40, 30, 24, 20 frames a second, each a whole number of the panel's
refreshes) instead of lurching between two: down at once when frames run late,
back up after two calm seconds.

## How it draws

The grid is drawn by the graphics chip (`GridRenderer.kt`). Every glyph a mode
uses is drawn once into an atlas texture; braille, the block elements and the
box-drawing lines are drawn there as shapes, so they fill their cells and join
their neighbours. Each frame uploads one small texture saying, per cell, which
glyph and which two colours, and one shader paints the screen. Smooth frames take
a second shader that looks the palette up per texel and blends between texels.
**Glow** is a quarter-size copy of the picture, blurred twice and screen-blended
on top. The old Compose painter typeset every run of glyphs with its own text
call, about 12 ms of the UI thread a frame on a braille mode; it is kept as the
fallback if the GPU path fails to start.

The engine is Python, and one Python thread draws while another analyses. Here
the analyser steps every 512 samples (94 a second), not 256: on this tablet one
step costs about 4 ms of Python, and 256 spent 84% of a core on analysis and
starved the drawing. On ten hand-tapped songs the beat F-score is the same (0.732
against 0.734).

**Who sets the clock.** On this tablet (MediaTek MT8797) the CPU clock is chosen
by MediaTek's FPSGO, and FPSGO looks at one thread: the one that hands frames to
the screen. When Python drew on its own thread and passed the grid over, that
thread did a quarter of a millisecond a frame, so FPSGO held the fast cores at
700 MHz of 2.6 GHz and Python ran four times slow. So the grid is rendered on the
GL thread itself: the render loop keeps the timetable and queues each frame there
as one job (render, hand over, draw), and the real work sits where FPSGO looks.
FPSGO also clocks for the rate it sees, so a mode that stepped down to 40 got
clocked for 40 and never looked fast enough to climb back. Pacing therefore tries
the next step up every five seconds, gives the clock a second to follow, and steps
back down only if frames really do not fit. A slow frame counts as one slot at
most; a stray 27 ms frame costs a frame, not the rate.

**Where Python runs.** Both Python threads run at display priority, nice -8, and
are pinned to the fastest cores (highest top clock in sysfs; this tablet has four
A55 at 2.0 GHz and four A78 at 2.6). Android rewrites a thread's cores when the app
moves between its foreground and background groups (the capture consent dialog
does it), so the pin is put back once a second. `SPEKTR_PIN=0` turns it off. On a
phone with ADPF a hint session gives the governor half a frame as the budget, and
on a kernel with uclamp the threads get a clock floor (`SPEKTR_UCLAMP`, 600/1024);
this tablet has neither, its kernel still uses schedtune. The GIL switch interval
is 1 ms, not 5, which took the worst frames from 50 ms to 25.

**Audio in.** Captured audio goes into the ring on the capture thread. It used to
hop onto the render thread, which spins out the end of each frame's wait without
yielding, so at a tight rate the hops queued for seconds, the engine took the
quiet for silence, and the analyser chewed 150 to 370 hops a second of real music
with made-up silence between. Replay testing never saw it: replay pushes from its
own thread.

**Frames, not recompositions.** The GPU view takes frames straight from the
render job. Through Compose every frame was a state write and a recomposition on
the UI thread before the draw was even asked for.

Measured on the Lenovo TB132FU (debug replay, eight-second averages, after an
hour of testing had warmed it). At 60: Bars, Boot, TTY, Chladni and Locket hold
60, and so does Crosscurrent. At 120: TTY, Chladni, Matrix, Locket and Crosscurrent
hold 119 to 120, Bars 110.

**Crosscurrent is drawn by a shader.** On the CPU it spent 6 to 11 ms of Python a
frame gathering index lists of dots and held 40 to 90 at the 120 setting. Now
Python runs only its music (`crosscurrent_gpu`, 56 numbers a frame, 1 to 2 ms) and
GridRenderer's `XC_FS` asks every dot itself whether it is on a spoke or in a ring,
into a texture one texel a dot; `DOTS_FS` draws that as braille cells, glow and
all. The same dots to 99.9%, held by `tests/test_crosscurrent_gpu.py`. It holds
120. It is worked out on 3 times the tablet's dots each way (lines a third as thick, discs a
third the size): on the tablet's own dots it looked coarse.

**44 modes are drawn by the GPU.** The same split for the fourteen lo-fi scenes (Lanterns, Breakers, Lighthouse, Skyline, Night Train, Accelerando, Spider Lily, Higanbana, Christmas Tree, Static Shooting Star, Vinyl, Snow, Rain, Ember), the cosmos family (Shooting Star, Constellations, Star Trails, Supernova), the fields (Plasma, Chladni, Chladni Flow, Chladni Extreme, Kaleidoscope, Valentine, Locket, Locket Beat, Maelstrom), the tunnels, Warp, Auroras, Retro, Radial, Arcs, Riptide, Twin Storms, Needle, the JP machines (Bars, Drift, Pulse, Sequencer, Chords, Tracker) and Crosscurrent. Python
advances the music exactly as for the terminal and hands over its numbers; a shader works out
every pixel. Each mode's `<name>_gpu` sits beside its terminal drawing, and a numpy copy of
each shader in `tests/test_<mode>_gpu.py` is checked against the terminal's picture. Four ways:

- **Formula scenes** (most): one fragment shader, the numbers as uniforms (GridRenderer).
- **Textures sent once**: Skyline's town, Constellations' stars, Kaleidoscope's glass cuts,
  the hearts' outlines; then a few bytes a frame.
- **Finer than the cells**: Crosscurrent and the four new scenes are worked out on 3x the
  tablet's dots; Constellations keeps its sky and draws its lines a third as thick.
- **Points** (`PointsGpu`): Snow, Rain, Ember, Warp, Twin Storms. A background pass, then every
  particle as a shaped point or a fading line, the brighter kept.
- **A kept exposure** (`TrailsGpu`): Star Trails. The GPU fades its own picture and draws each
  star's newest arc into it.

**Detail fits the device.** A scene starts at about 2.2 million dots for the screen, then a GPU
timer steers its dot size: bigger when it costs over 40% of a frame, smaller while it costs under
half that. On this tablet most run at 1 to 1.7 screen pixels a dot at 60 fps; the engine's share
fell from 2 to 6 ms a frame to under 1. Settings, picture, scene detail fixes the size (sharp 1,
balanced 1.6, light 2.5). The app is landscape only: these scenes are laid out wide.

**Start screen.** While Python loads: a beam opens across the middle, thirty-two
bars rise off it in the last theme's colours and jump on three kicks that throw
sparks, then rush to the middle as "spektr" lands a letter at a time, and the
tagline types itself in. At least 2.2 seconds; still loading after that, a small
equaliser keeps dancing. Then the word zooms through into the home screen; a tap
skips it once the engine is up.

Settings, about, has **what's new**, backed by the repository's `CHANGELOG.md`, so the changelog
shown in the app is the same one shipped with the release: one version at a time behind version
tabs, each change folded to its headline, the file's own heading and note to developers left out.
Under device: the **doctor**, which measures how spektr runs here.

## Install

Download `spektr-android-*-arm64-v8a.apk` from the
[spektr releases page](https://github.com/MrEmoji27/spektr/releases) and
sideload it. The release APK is about 80 MB, targets 64-bit ARM only, and needs
Android 10 or newer (`minSdk 29`). The first install may require allowing the
browser or file manager to install an APK.

**GPU.** OpenGL ES 3.0 is required: the app draws with it. Beyond that:

| what | needs | without it |
|---|---|---|
| the 44 GPU-drawn modes | ES 3.0 | the mode is drawn in cells |
| Star Trails on the GPU | ES 3.2, or `GL_EXT_color_buffer_float` / `_half_float` | Star Trails in cells |
| auto detail | `GL_EXT_disjoint_timer_query` | each scene stays at about 2.2 million dots for the screen |

**The GPU test.** Settings, device, gpu test: every GPU mode plays a few seconds at your frame
rate (2 s to let the detail settle, 1.5 s measured), then a row each: holds the rate at full
detail (up to 1.5 screen pixels a dot), holds it coarser, or drops frames, with the GPU's own
time and worst time. A drop with the GPU well inside its share is blamed on the engine, not the
chip. A summary names the graphics chip and the scene detail that suits it. Your mode comes
back after. On the tablet at 60 fps all 37 that existed when it was last run held it, most at full
detail.

Tested on one GPU only, the Mali-G77 MC9 in the Lenovo Tab P11 Pro Gen 2 (11.2", 2560x1536): 60 fps at 1 to 1.7
screen pixels a dot. A weaker GPU steers to coarser dots, up to 3 screen pixels a dot; slower
still, the frame rate drops, and Settings, picture, scene detail: **light** fixes it. A shader a
driver refuses costs that mode its GPU path, not the app: GridRenderer tells the engine, which
draws it in cells.

The APK reports `v0.6.0`, even when downloaded from the spektr 0.7.0 release.
Those numbers are intentionally separate: the desktop release and the Android
port do not move at the same pace.

## How it works

Android owns audio capture and drawing; the Python visualiser remains the
engine. Chaquopy hosts CPython and numpy in the APK and runs the desktop engine
package unmodified. Importing CPython and numpy takes about 0.5 seconds. After
startup, Kotlin feeds captured audio to the Python analyser, and one JNI call
per frame carries a packed grid of Unicode codepoints and colour indices back
to the Compose renderer. The packed frame keeps the bridge from passing one
object per cell.

Capture runs in a foreground service using `AudioPlaybackCapture`. The audio is
read as the device's playback stream, sent to the engine's ring buffer, and
discarded after analysis. The Kotlin renderer then draws either the packed cell
grid or the field frame produced by the Android adapter. This keeps mode logic,
analysis, and palette data shared with the desktop build while the Android side
handles the platform-specific audio and screen.

## Permissions and privacy

Starting a session requires both Android's screen-capture consent and the
`RECORD_AUDIO` permission. This is not a request to record the display: Android
uses the screen-capture consent for `AudioPlaybackCapture`, and it has no
separate audio-only consent. The foreground service also keeps an ongoing
notification while capture is running; on Android 13 and newer, Android may ask
for notification permission for that notification.

The app captures only what the same device is playing. An app that opts out of
playback capture produces silence rather than audio that spektr can inspect.
The capture is consumed by the analyser; spektr does not save or upload the
audio, and nothing leaves the device.

Android shows `RECORD_AUDIO` as the **microphone**: it files every kind of sound capture under that one
name. spektr never opens the microphone. Refuse the permission and the app stays up: a line over the
deck says so and opens Android's page for it. Allow it there, come back, and the line is gone. Refuse
twice and Android stops asking, so that page is the only way back.

Nothing else listens. Until you press capture, spektr does not touch the sound path.

Two things go online, and only when you ask. One is a free font: tap **get** on it and Google Play
services fetches it by name. The other is the lyric modes, and only if you allow notification access.
With it spektr reads the playing song's title, artist and position from the player, and no other
notification. To find the words it sends the title, artist and length to lyric sites: lrclib.net,
NetEase, QQ Music, Kugou, Kuwo and JioSaavn. No account, no id. The first time access is on, a
small note says exactly this, once. Turn it off in settings, lyrics, song titles.

## Build it

From the repository root, build a debug APK with the Gradle wrapper:

```text
cd android && ./gradlew :app:assembleDebug
```

The Android module uses Gradle, Kotlin, Jetpack Compose, and Chaquopy. The
Python package under `app/src/main/python/spektr_audio/` is a vendored copy of the
engine used by the APK. When the engine changes in the repository root, update
that copy with `scripts/sync-python.ps1` before building so the Android bridge
and the engine stay in step.

Release builds are produced by the repository's Android workflow and attach an
arm64-v8a APK to the matching spektr release. The Android version is read from
`gradle.properties`; its `versionCode` is calculated from that version rather
than maintained as a second hand-edited number.

## Where it is going

Most of the picture modes now draw on the GPU (above), Maelstrom's fluid too. Left are the modes whose
look is the cells: the spectrum and stereo ones, Boot, Keys, Matrix, the Dither group. Further out: displace a
mesh by a field so the existing modes read in 3D, without a second, Android-only mode system.

## Directory layout

The Android project is intentionally a small platform shell around the shared
engine:

```text
android/
  app/src/main/kotlin/dev/spektr/  Capture service, engine bridge, and Compose UI
  app/src/main/python/spektr_audio/ Vendored Python engine package
  app/src/main/python/spektr_android.py
                                  Android entry point and packed-frame adapter
  app/src/main/res/font/            Bundled DejaVu Sans grid fonts
  scripts/sync-python.ps1           Refreshes the vendored engine copy
  font-license/                     License for the bundled font
  gradle.properties                 Android port version
  gradlew                            Gradle wrapper used for builds
```

The design and implementation notes live in [`docs/android-port.md`](../docs/android-port.md). The release history, including the Android-specific
version sections, is in [`CHANGELOG.md`](../CHANGELOG.md).

## Grace stop

Stop does not cut, and the mode plays on while it leaves: the audio keeps flowing until the
service ends. Settings, "stop", picks how (`EngineManager.stopStyle`, `MainActivity.stopCapture`,
`CaptureController.beginStop`):

- **glide** (default, 2026-11-08): stop and home in one motion. The engine turns the music the
  analyser hears down to silence over `GLIDE_STOP_MS` (2.2 s), evenly in decibels (`Engine.wind_down`,
  `WIND_DB` 60), so the mode settles the way it does when a song fades out; the light eases from full
  to `IDLE_DIM` on a smootherstep over the same time; the home screen (name, deck) crosses in over
  0.9 s at the start. When the service ends the picture is already the home picture: nothing jumps.
  Start tapped during the glide calls the stop off (`CaptureController.resume`); capture starting
  puts the music back at full volume (`wind_clear`).
- **morph**: the engine dissolves the picture out (`Engine.stop_morph`,
  `_transit`: `dissolve.blend` from the live frame to an empty one, the mode group's morph
  entrance) at full light over `MORPH_STOP_MS` (1.2 s). Home then snaps the light to `IDLE_DIM`
  on the empty screen and the engine morphs the mode back in (`home_entrance`). A mode that is not a
  grid frame (a GPU scene, the GPU dots, the real-text lyrics) fades instead (`canMorphOut`).
- **fade**: the picture fades to black over `FADE_STOP_MS` (4 s) on a smootherstep, which lingers
  at full light and settles into black; home rises back in over `HOME_RISE_MS`.

A second tap ("stop now"), or the notification's stop, ends it at once; the light settles over
`SETTLE_MS` and a morph that was running is replaced by the home entrance.

Brightness is `CaptureController.brightness()`, a smoothstep fade that is a function of the clock.
Setting `state` aims it: up to 1 over `RISE_MS` on capture, held or faded on stop (above), and
home's level on idle. `GridRenderer` and `SceneRenderer` read it on the GL thread
each frame (`uDim`); no Compose state moves, so nothing recomposes during a fade. There is one
`GridView` for home and capture, in `SpektrScreen`, under a `Crossfade` of the controls: a view per
screen meant a new GL surface at the end of every fade.
