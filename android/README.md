# spektr for Android

The Android port is part of spektr's main repository and is merged into `main`.
It puts the same audio visualiser engine on a tablet or another spare Android
screen. The APK carries its own version line: Android v0.5.0 ships inside the
spektr 0.6.5 release, and its derived Android `versionCode` is 500.

This is an ambient display for a big screen, not a tool. It is meant to sit on a
desk or stand and be watched while another device does the work. It visualises
the device it runs on: Android cannot read the audio playing on a different
computer, so a tablet running spektr can show the tablet's audio, not the audio
coming from your PC.

## What it looks like

<table>
<tr>
<td width="50%"><img src="https://raw.githubusercontent.com/MrEmoji27/spektr/main/assets/android-home.jpg"
     alt="the home screen, with the mode and theme pickers" width="100%"></td>
<td width="50%"><img src="https://raw.githubusercontent.com/MrEmoji27/spektr/main/assets/android-tablet.jpg"
     alt="spektr running on a tablet" width="100%"></td>
</tr>
<tr>
<td><sub>Retro on <code>hot-pink</code>. The picture behind the buttons is the
engine running, not a still.</sub></td>
<td><sub>Chladni Extreme on <code>ice</code>, on the kind of screen this is
for.</sub></td>
</tr>
</table>

The home screen renders a live preview of the selected mode before capture
consent, so choosing a mode does not require going through Android's permission
dialog first. The mode picker offers 74 of the engine's 91 modes, and the theme
picker contains all 55 themes. The twelve `(o)` mode variants are not offered:
they use Unicode 16 octants, which no Android font currently provides. Tetris,
Tetris Wide, Band, JP Stack and JP LED Wall stay on the desktop.

Modes and themes open in a panel on the right, grouped by family. Picking one
keeps the panel open, so you judge it live behind the panel. It closes on the
close chip, the back gesture or a tap on the picture, never on a scroll.

**The lyric modes** (Lyrics, Lyric Line, Bootleg, TTY) run here too. They need
to know what is playing, and Android only tells apps with notification access.
Switch it on once (the app shows a button when a lyric mode is picked, and
settings has a "song titles" row). spektr reads the title, artist, length and
position from the player's media session and reads no notifications. The words
are looked up online, the same sources as the desktop, on a thread of their own.

Lyric Line, Bootleg and TTY each remember a font you pick: the **font** chip shows when one
of them is on screen, and the panel lists 39 that can draw a line, plus the mode's own.

Box-drawing characters are not typeset. The grid centres every glyph in its cell, which
keeps braille on the grid but left a gap either side of a `─`; they are drawn as lines from
the cell's centre instead (`BoxArt.kt`), so frames join.

The settings panel: **full screen** (hides the status and gesture bars, on by default); **shuffle** (modes, themes or both, every 8 to 60 seconds);
**song titles**; **true black** (background `#000000`, the ramp's floor fades into
it, an OLED pixel switches off); **smooth**; **frame rate**; **glow**; **detail**
(how many rows of cells fit on the screen); **bars**, **motion** and
**sensitivity**, as on the desktop.

**Smooth** draws the field a mode computes as a picture instead of typesetting
its glyphs. It is right for modes that are maths, like Chladni, Plasma and the
Dither family, where more resolution only means a finer picture. It is wrong for
modes that lay out digits or meters for the grid, like VFD. So it is kept per
mode: the field modes start smooth, the rest as cells, and the smooth chip in
the top bar flips the mode on screen.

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
against 0.734). Both Python threads run at display priority, nice -8, and are
pinned to the fastest cores (the ones with the highest top clock in sysfs; the
tablet has four A55 at 2.0 GHz and four A78 at 2.6). Nice alone still let the
scheduler park Python on an A55 for seconds, and every cost doubled while it sat
there. `SPEKTR_PIN=0` turns the pinning off. Where the phone offers one, a
performance hint session tells the governor the render's budget (half a frame);
the tablet does not. The GIL switch interval is 1 ms, not 5, which took the
worst frames from 50 ms to 25. Pacing ignores a mode's first 30 frames, which
build caches, so a cold start no longer drops the rate for two seconds.

Measured on the Lenovo TB132FU with a song playing (debug replay, eight-second
averages). At 60: Bars, Boot, TTY, Plasma, Chladni, Locket and Crosscurrent all
hold 60. At 120: Bars, Boot, TTY, Plasma, Chladni, Matrix and VFD hold 120;
Locket runs an even 90 and Crosscurrent an even 60.

**Start screen.** While Python loads, thirty-two bars rise in the last theme's
colours, fall into the word, which wipes in under a scanline with glow, and the
tagline comes up. At least two seconds, then it fades into the home screen; a
tap skips it once the engine is up.

The home screen also has a `what's new` view backed by the repository's
`CHANGELOG.md`, so the changelog shown in the app is the same one shipped with
the release.

## Install

Download `spektr-android-*-arm64-v8a.apk` from the
[spektr releases page](https://github.com/MrEmoji27/spektr/releases) and
sideload it. The release APK is about 52 MB, targets 64-bit ARM only, and needs
Android 10 or newer (`minSdk 29`). The first install may require allowing the
browser or file manager to install an APK.

The APK reports `v0.5.0`, even when downloaded from the spektr 0.6.5 release.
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

The current port already has a field renderer: every mode can provide a scalar
field that Android draws as a bitmap when Smooth is enabled. The next technical direction is to move that existing field onto the GPU and
displace a mesh as a height field. That
would make the existing modes look three-dimensional without creating a
second, Android-only mode system. It is an exploration of the next renderer,
not a promise that the current APK is a 3D application.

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
