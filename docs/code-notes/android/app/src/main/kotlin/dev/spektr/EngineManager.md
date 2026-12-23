# `android/app/src/main/kotlin/dev/spektr/EngineManager.kt`

## EngineManager

App-scoped owner of the Python engine and the frame pipeline.

One thread ("spektr-py") carries every Python call: construction, pushes
from the capture thread, the theme switch and one render per frame tick.
That serialises the engine's only shared mutable state (its ring buffer,
palette and mode scratch) without locks, and it keeps the JNI crossing off
the main thread.

The render loop is paced at ~30 fps — the design's target rate, half the
desktop's, because every frame costs a JNI crossing and the panel is
watched from across a room. Frames are produced even while the user has not
consented yet, so the first post-consent picture is not a blank grid.

## DEFAULT_SMOOTH

Modes that look right smooth out of the box: the ones that compute a continuous field
(a plate, a plasma, a dither) where more resolution is only a finer picture. Modes that
lay out digits, meters or text for the grid (VFD, Bars, Readout) stay as cells. The
user can flip any mode either way; the choice is kept per mode.

## KEY_ROWS

"rows2", not "rows": auto came in as the new default (2026-11-08), so a row count saved
before it is not carried over; a count picked since is.

## frameSink

Set by the GPU grid view: takes a frame straight from the render thread, true if it took it.

Through [lastFrame] every frame was a Compose state write, a recomposition on the UI thread
and only then a requestRender: 37% of a core spent on bookkeeping. On a tablet capping its
power budget that came out of the Python threads' clock. [lastFrame] still changes when the
kind of frame does (grid or scene), which is what picks the view.

## glRunner

Set by the GPU grid view: runs a job on its GL thread, false if it cannot.

MediaTek's FPSGO sets the CPU clock from the work of the thread that hands frames to the
screen. With Python rendering on its own thread the GL thread did a quarter millisecond a
frame, so FPSGO held the big cores at 700 MHz of 2.6 GHz and Python ran four times slow.
Rendering on the GL thread puts the real work where FPSGO looks.

## mode

The selected mode. Read by the render loop every tick and by the chrome,
so it is Compose state rather than a plain field.

Switching is a pure assignment: Python takes the mode name per render
call and drops the previous mode's scratch itself. Nothing has to be
torn down, so a switch cannot half-apply and cannot race a frame.

## oled

True black. An OLED pixel showing #000000 is off, so this is the
difference between a dark theme and a dark *screen* — and on this panel
it is most of the picture.

## BAND_CHOICES

How many spectrum bars the meter modes draw - desktop's band-count
setting, with 0 meaning "fit the grid". The engine re-resolves its
springs and drops mode scratch on a change, so applying one is a single
frame of new geometry and nothing else.

## MOTION_CHOICES

The motion profile — desktop's `motion` row.

The names are Python's (`spektr_audio.motion.PROFILES`); this list only
decides what the settings screen offers, and Python re-validates
whatever it is handed, so a name that drifts out of sync degrades to
"the engine kept the old one" rather than a crash.

## smoothModes

Draw the picture rather than the glyphs.

A cell is not a pixel: Chladni computes a smooth nodal field and then
picks one half-block to stand for each cell, which on this screen means
a 118x34 mosaic of a thing that had far more detail in it. With this on
the mode is run at a higher grid and the field it computed is sent
whole, to be blitted and filtered — smooth curves instead of stairs.

## scenes

The scene family: entries the picker offers that are not modes at all.

Python names them, rather than this list being written twice — the
engine is the authority on what it can render, and a hardcoded copy
here is a thing to forget when one is added. Empty until the engine is
up, which is fine: nothing can be selected before then.

Selecting one costs nothing to set up. A scene needs no grid, no field
scale and no smooth toggle; Python answers with forty floats and the GL
surface draws the frame itself.

## ROW_CHOICES

How many rows of cells to fit on the screen — the app's resolution.

This is the single number that decides how coarse everything looks. At
40 rows the tablet gets a 118x34 grid, and the modes that draw at cell
resolution rather than into braille dots — Needle's dial and pointer,
VU's meters — are working with 21x42 pixel pixels. Needle's shaft is
about two cells wide whatever the grid, so at 40 rows it is a 42-pixel
bar, and it reads as a broken mode rather than a coarse one.

More rows means smaller glyphs and a finer picture, at the cost of more
cells to compute and draw. Which trade is right depends on the screen
and on how far away it is, so it is a setting rather than a constant.

## ROW_DP_LANDSCAPE

One row's height in dp, by orientation, taken from the tablet the app is tuned on (Lenovo
TB132FU, 2x density): landscape 768 dp / 40 rows, portrait 1280 dp / 72 rows. Any other
screen gets as many rows of that height as its own height holds, so a phone in portrait gets
fewer, a bigger tablet more, and each looks as fine-grained as the tablet does.

## FIELD_CELL_BUDGET

Cells the field path may ask a mode for, whatever the screen. A ceiling
against an enormous display, not the working limit — [fieldScale] is
what actually decides, and it decides by timing the renders.

## FIELD_SHARE_HIGH

The field multiplier adapts, because the right one is per mode.

Measured at 4x the tablet's grid: Chladni costs 1.4 ms a frame, Tunnel
In 11.5. Same cell count — the difference is that Chladni's half-blocks
carry two picture rows per cell where braille carries eight, so the
braille modes are filling four times the pixels and doing more work per
pixel to do it. A fixed multiplier is therefore either wasted detail on
one or a dropped frame on the other.

So it is a control loop on the measured render time instead: climb while
frames are cheap, back off when they are not. The gap between the two
thresholds is hysteresis — without it the scale oscillates every frame
around whatever value happens to sit on the boundary.

Shares of one frame at the chosen rate: 14 and 6 ms were these at the old 30 fps.

## loadSwatches

Fetches the picker's colours, once, on the Python thread.

Called when the theme picker opens rather than at startup: it is 70 ms
of ramp interpolation that most sessions never need, and 70 ms added to
a launch is 70 ms of black screen.

The picker falls back to plain names; it is not worth an
error screen over, and the names still select correctly.

## introRamp

The colours last on screen (a picked or a shuffled theme), kept so the start screen can wear
 them before Python is up.

## rememberIntro

In memory too: reopening the app often reuses the running process, where start() does not
read the stored colours again, and the intro wore the theme of the process's first launch.

## start

Nice and pinning choose the core; the hint session sets its clock. Without it
schedutil read two half-busy threads as light load, and the analyser's cost
doubled for seconds at a time on a big core at a third of its top clock.

A saved name is not trusted to still exist: modes get
renamed and themes get dropped, and a build that starts on a
name the engine no longer has would fail on the first render
with nothing on screen to explain it.

The class name and the first frame inside our own code, not
bare `t.message` — which is null for a NullPointerException,
so the screen read "java.lang.NullPointerException" and said
nothing whatever about where. With no device on adb, this
string is the entire diagnosis, so it has to carry its own
location.

## selectMode

`selectMode`/`selectTheme`, not `setMode`/`setTheme`: `var mode` already
compiles to a JVM `setMode(String)`, and a function of the same name is
a platform declaration clash rather than an overload.

## switchMode

Back to a scale the next mode is certain to afford. Climbing again
takes a few frames; inheriting a cheap mode's 6x into an expensive
one costs a visible stall on the very first frame of the switch.

and a second more, for the governor to clock up to it

## themeNames

Switches theme on the Python thread and adopts its colours.

[theme] is set optimistically so the chrome names the theme the moment
it is tapped, but [palette] only changes when Python has actually
switched — a tap that fails leaves the old colours and reverts the name
rather than showing a theme the grid is not drawn in.

## saveTheme

so switchTheme takes it even if the name came back the same

## switchTheme

The start screen wears whatever was on screen last, a shuffled theme too.

## useOled

`useOled`/`useSensitivity` for the same reason as `selectMode`: the
properties already compile to JVM setters of those names.

The picker's swatches follow true black: read again if they were read already.

## adaptScale

One step of the control loop described on [fieldScale].

Driven by a running average rather than the last frame. Individual
renders scatter — Chladni at 4x measured 5.7 ms one frame and 10.7 the
next — so a per-frame rule steps up and down constantly, and every step
changes the field's shape and reallocates the bitmap. The average is
cleared after a change because the frames either side of it are
measurements of different things.

Only climb if the next step is actually available on this grid,
or a capped scale reads as "still cheap" forever and the counter
runs away from what is being drawn.

## useRows

The grid is about to change shape, so whatever the control loop had
learned about render cost at the old one is no longer about this.

## songLanguage

The easter egg: the playing song's language by its letters ("" for Latin), and whether the
name shows in it. When a song in another language is found, and again on stop, "spektr"
comes up in the song's language; a tap on the name
(home's big one, or the small one at the top left while capturing) swaps it back and forth.

## classicLyrics

The hidden "classic lyrics" row: grid-drawn Lyrics and Lyric Line, as on the desktop.
 Unlocked by tapping "made by zemo" on the home screen [CLASSIC_TAPS] times.

## steady

The rate the loop actually runs: the chosen [fps], or the highest steady step under it that
this mode can hold. Every step is a whole number of the 120 Hz panel's refreshes, so a mode
that cannot make 60 runs an even 40 rather than lurching between 25 and 60.

## runDoctor

The desktop's `spektr --doctor`, here: the device's own rows, then the engine's (speed at
this grid, analysis cost, the cores, the audio). The engine half runs off the main thread
and off the render thread; it times modes, so the picture stutters for about two seconds.

One heading each: the device's audio rows and the engine's sit together.

## heldRate

What [m] held over the last minute: the median of the once-a-second readings, or null with
fewer than five. The doctor used to read the rate at the moment it was asked, and asking
means opening settings and scrolling, which slows frames for a few seconds: a mode that had
held 60 all along came out as "40 of 60".

## paceWarm

a cold start: 30 frames plus a second and a half

## pace

A slow frame counts as one full slot, no more. Only a run of them can step the rate down:
a stray 27 ms frame (a collection, the analyser holding the lock) costs one frame at 60,
but counted at its size a few of them held a 10 ms mode at an even 40.

Try the next step up anyway. The governor clocks for the rate it sees, so at 40 the
cores slow to fit 40 and the frames never look fast enough for 60. Asked for 60, they
speed up; if that is still not enough, the rule above steps back down at once.

a second for the governor to raise the clock

## profile

Let the replay settle into the music first.

## STAGE_FONT_CHOICES

Real-text fonts for Lyrics and Lyric Line ([LyricStage]): the system's own families, which
carry Noto fallbacks for every script. "" is the stage's default (sans, medium for the list,
black for the big line). Per mode, remembered.

## STYLE_FACES

The desktop's named styles (fontstyles.FACES), the same faces from the assets. A style is a
chain: its Latin face first, then its faces for other scripts, then Android's own fallback for
every script it has no face for. One typeface, built once (CustomFallbackBuilder, API 29). Keyed
"style:<name>"; "|ja" joins the Japanese face for a Japanese song only, else its kanji would draw
a Chinese song's hanzi. Clean is "" and terminal is "monospace": no entry. TTY's "" is pixel, as
the desktop's TTY. `styleChoices` is what each mode offers (TTY: pixel, clean, terminal, as
fontstyles.offered). Guard: tests/test_android_font_styles.py.

## dropStageFont

A downloaded font is about to be deleted (GoogleFonts.remove): every mode drawing in it goes
back to its default, the pick is cleared from the store, the face leaves the cache. A key
`gf:<family>` counts as known (knownStageFont) only while its file is there.

## ScriptFont

Fonts for the songs' own scripts, shipped in the app's assets, under fonts/script (SIL Open Font License,
LICENSES-OFL.txt beside them), offered for the real-text lyrics next to the system's faces.
Keyed "asset:<file>". Each has a sample word in its script for the picker.

## pruneFaces

Drop every loaded script typeface except the chosen ones. Opening the font panel loads
dozens of faces to show the tiles in their own type (one per slot held in [faces]),
and they stay for the session; closing the panel ([SpektrScreen] calls this) lets them
go. A face the stage is drawing with is in [stageFonts] and is kept; the home
wordmark's face is held by its own FontFamily until the song changes, so it is kept
there too and simply re-read if asked for again.

## lyricSweep

Read by LyricStage and LyricOverlay at every draw. Compose state, so the settings chip lit
follows a tap (a plain var left the old chip lit: "can't switch", 2026-11-08).

## DECKS

How the controls at the bottom (the deck) look: "flat", one surface, or "boxed", each
 control in its own box (the look before 2026-11-08).

## secondLine

Under each line in another script, its reading in Latin letters (romaji, Latin Hindi...): an
 experiment, off by default.

## stopStyle

How stop leaves: "glide" (the music fades out and the picture settles into the home screen,
 one motion), "morph" (the picture dissolves out, then morphs back in at home) or "fade" (a
 slow cinematic fade to black, the mode playing on).

## canMorphOut

Whether the engine can morph the mode on screen out: grid modes only. A GPU scene, the GPU
 dots and the real-text lyrics are not grid frames, so they fade instead.

## push

Called from the capture thread, and pushed right there: the ring has its own lock.

It used to hop onto the render thread. The frame loop spins out the last of each wait without
suspending, so at a tight rate the hops queued for whole seconds; the engine took the quiet
for silence and wrote 50 ms of zeros a frame. Live, the analyser ran 150 to 370 hops a second
(94 is real time), 60% of a core, half of it on made-up silence with holes in the music.

The grace stop keeps the sound flowing: the mode goes on playing while it leaves.

## setUiVisible

Whether the app's own window is on screen.

The home screen previews the selected mode, so frames are wanted while
the UI is up and not only while capturing — but a loop that ran on
whichever of those started first would also keep running after both had
finished, burning a core in the background for a picture nobody can
see. Both conditions are held here and the loop follows their union.

## startRendering

A timetable, not "sleep what is left": frame k is due at start + k periods. Sleeping
the remainder in whole milliseconds rounded 16.67 down to 16 and lost the rest to
wake-up lag, so a 3 ms mode ran at 58. A late frame does not drag the rest with it.

A scene ignores the grid entirely, so it must not
feed the field-scale control loop either: its render
is a fraction of a millisecond, which would ratchet
the multiplier to its ceiling and leave it there for
whatever mode is picked next.

A GPU dot mode draws from numbers, at the grid's own size: smooth's finer
grid would only cost Python time for dots the GPU already finds itself.

Render and hand over inside one job: on the GL thread the draw follows in
the same pass, and only the Python time counts, not a wait behind a swap.

How the picture is behaving is decided by numbers that
never leave the Python side, and on a tablet logcat is
the only way to read them. Once a second, debug builds
only — a release build should not narrate itself.
The song's language, for the home screen's name (HeroWordmark): any mode.

A song in another language: the name speaks it at once, home or
capturing (until 2026-11-09 only on stop, so a song started from
home never changed it). A tap still swaps it back.

more than a frame behind: start the timetable again

delay() sleeps whole milliseconds; sleep most of it, then spin the last bit.


## `FontKind` (2026-11-24)

One answer to "which fonts does the mode on screen take": REAL (on the stage: the app draws real
text), BOTH (Bootleg: grid letters for Latin, real type for other scripts), GRID (FONT_MODES drawn
by the engine), null (no words). `hasFontChoice` and the font sheet read only this.

## The lo-fi scenes are smooth (2026-11-24)

The scenic modes looked wrong on the tablet. Set beside the terminal with the
same audio (the tablet's replay.wav fed to the desktop), the same Python drew both; the tablet
drew a third of the dots (grid 113x34 in cells, the terminal 190x50 at double detail under
pixels) as separate round discs, so the stars' dither read as noise and a lantern as a blob.
`LOFI_SMOOTH` puts the nine lo-fi scenes in the smooth set (one solid glowing field, as the
desktop's pixels are), added once to a set saved before (`KEY_SMOOTH_LOFI`). The control loop
still holds them at x1 at 60 fps: at x2 they cost about four times their 4-7 ms render on this
CPU. Shots: the moon and hills solid, the glow reads.

## GPU field modes (2026-11-24)

`GPU_FIELD_MODES` (Lanterns): while the GPU view is up the engine works on a design grid at
`GPU_FIELD_SCALE` (2, inside the cell budget), for where things go and how big they are, and the
shader draws at the screen's detail. No scale loop for them: the GPU's cost does not grow with the
design grid. The debug log tags them `[gpu field]`.

## runGpuTest (2026-11-25)

The GPU test. Plays each of `GPU_FIELD_MODES` the engine has (`switchMode(save = false)`), waits
`GPU_TEST_SETTLE_MS` (2 s) for the renderer to steer its detail, then samples for
`GPU_TEST_SAMPLE_MS` (1.5 s), every 100 ms: `GridRenderer.lastGpuMs` (its timer; 0 untimed),
`lastDotPx`, `steady` (the rate held), and whether the GPU path drew it (`gpuDotsOn`). Verdicts:
drops (held under 95% of the rate), full detail (up to 1.5 px a dot, or Skyline's own scale), or
coarser. A drop with the GPU under 60% of its share (`GPU_SHARE`) is blamed on the engine. A
summary row names the chip and a scene detail. Results in `gpuTestRows` (doctor rows), shown under
the doctor; `gpuTestAt` is the progress; calling it again cancels, and the mode comes back. Debug:
`--ez gputest true`, rows logged as `gpu test:`.


## The tree's own colours (2026-12-10)

`TREE_THEME` ("christmas") heads `pickerThemes` only while `TREE_MODE` is up; `shownTheme` marks it
while `treeColours` holds. `selectTheme` on the tree turns the tree's colours on (christmas) or off
(any other, which also becomes the theme). Shuffle calls `switchTheme` and leaves them alone.
Saved as `tree_colours`; `treePalette` comes from the bridge once at start.

## `captureNote` and `error`

`error` is for an engine that cannot run: it replaces the whole screen. A capture that did not start is no such
thing, so it has its own field, `captureNote`: no microphone, did not start, broke off. The home screen and every
mode keep working under it.
