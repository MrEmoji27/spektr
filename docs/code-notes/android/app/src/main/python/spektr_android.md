# `android/app/src/main/python/spektr_android.py`

Notes moved out of the code (see [the index](../../../../../README.md)). Grouped by where they sit.

## `(module)`

The Python half of the Android port: one object Kotlin talks to.

Kotlin owns the audio and the view; everything between those two is the
desktop engine running unmodified. This module is the only new Python in the
port, and it exists to keep it that way — it adapts the engine's shape to a
single call per frame rather than forking anything to suit Android.

Three things it has to reconcile:

**The analyser pulls, Kotlin pushes.** ``Analyser`` runs its own thread and
reads from a ``RingBuffer`` whenever it likes. Android's ``AudioRecord`` hands
us buffers on its own schedule instead. Both sides agree on the ring, so the
adaptation is just ``push()`` here and the analyser thread on the other side,
exactly as on desktop where the capture thread does the same job.

**Modes may return two arrays or three.** A mode drawing through braille
returns ``(codes, cidx)``; one drawing through the half-block ``▀`` trick
returns ``(codes, cidx, bidx)`` and needs a background colour per cell too.
The design document predates the third array and describes a two-array
contract; packing only two would silently drop the background of every
half-block mode, which is now several of the best-looking ones. So the wire
format carries a plane count and Kotlin honours it.

**One crossing per frame, not three.** Every JNI crossing costs, and the port's
main measured risk is this boundary. Returning three Python lists would cross
three times and convert each element; instead everything is packed into one
``bytes`` that Kotlin wraps and reads directly.

*Line 51, above `WIRE_VERSION = 3`:*

Wire format version. Kotlin refuses a buffer it does not recognise rather
than reading a stale layout as though it were current. v3 replaces v2's
float *height* plane with the scene parameter block (``planes == 5``): the
port no longer ships a picture for its 3D view, it ships the music. The
glyph and index layouts are unchanged from v1.

*Line 58, above `SCENES = ("Metaball", "Wormhole", "Monolith", "Lattice")`:*

The scene family — raymarched solids the GLES view draws.

Deliberately *not* spektr modes. A mode is a function from a Ctx to a grid
of glyphs, and there is no grid of glyphs that is a raymarched metaball;
pretending otherwise would mean writing a second, flat, worse version of
each of these to satisfy a contract nothing needs them to keep. So the
scene lives in the fragment shader and Python's whole job is to describe
what the music is doing.

That also makes them nearly free. The height-mapped view this replaces cost
33 ms a frame on the tablet — a mode's worth of numpy, every frame, to
build a picture the GPU then had to be told about. A scene frame is 160
bytes and no numpy at all.

*Line 74, above `SCENE_HEAD = 16`:*

Scene parameter block: a fixed header of scalars, then the bands. Kotlin
reads the same layout by index, so these two halves are one definition in
two languages and have to move together.

 0 scene   1 t        2 energy   3 bass     4 mid      5 treble
 6 pulse   7 hardest  8 beat     9 tempo   10 flux    11 peak band
12 tilt   13 hits    14 silent  15 —      16.. bands

*Line 85, above `_PULSE_TAU = 0.28`:*

How fast a hit fades out of a scene, in seconds. Long enough that a shape
is still moving when the next beat lands at 120 bpm, short enough that it
is not simply always on.

*Line 90, above `_OLED_KNEE = 0.35`:*

How much of the ramp's low end OLED mode fades into true black, as a
fraction of the ramp. An OLED pixel showing #000000 is *off* — that is the
whole point of the panel — and a theme whose darkest step is #1d2021 lights
every cell of a mostly-dark picture to show something indistinguishable
from black at arm's length. Fading the bottom third rather than only index
0 is what makes the difference visible: the dim end is where nearly all the
area of a dark mode lives.

## `_blacken`

Fade the bottom of a ramp to true black, in linear light.

Linear rather than on the hex values: scaling sRGB bytes darkens the
midtones far more than it darkens the bottom, so the ramp loses its shape
instead of just losing its floor. The hues are untouched — this only takes
light away, and only where the ramp was nearly black already.

## `(module)`

*Line 124, above `_HEADER = struct.Struct("<4sHHHH")   # magic, version, planes, w, h`:*

``codes`` are Unicode codepoints and run past U+FFFF (braille sits at
U+2800, the block elements lower), so the grid is int32 rather than a
narrower type. ``cidx``/``bidx`` are ramp indices bounded by 64 (asserted in
tests/bench.py), so a byte each is enough and keeps the buffer small.

*Line 128, on `_HEADER = struct.Struct("<4sHHHH")`:*

magic, version, planes, w, h

## `Engine`

One per app. Holds the ring, the analyser and the mode's scratch state.

## `Engine.__init__`

*Line 142, above `self._ring = RingBuffer(samplerate * 2)`:*

Two seconds of stereo headroom. The analyser only ever asks for the
most recent window, so this is slack against scheduler jitter rather
than a queue — if Android stalls us we drop old audio, which is the
right failure for a visualiser.

*Line 149, above `self._bars_wanted = _clamp_bars(bars)`:*

How many bars to draw: the user's setting, with ``0`` meaning "fit
the grid" — exactly what ``config.bands`` means on desktop. The
analyser is asked for the same number, so a count past its native
resolution resolves into real FFT-bin ranges rather than as
interpolated copies of neighbouring bands.

*Line 170, above `self._pulse = 0.0`:*

Decays every frame, kicked to 1.0 by an onset. The scenes want a
hit as a shape over time rather than as the instant it happened,
and a fragment shader has no memory between frames to build one
from — so the envelope is integrated here and shipped as a number.

*Line 178, above `self._stats_t0 = self._t0`:*

Debug counters; see stats().

*Line 189, above `self._last_push = self._t0`:*

When audio last arrived. Capture can stop without anyone telling
the engine — see _feed_silence.

*Line 193, above `self._motion = "snappy"`:*

The motion layer, which is not in the analyser and not in the modes.

``Analyser`` publishes a raw ``Frame``: bands as measured, and no
peaks, energy or smoothed trace at all. Everything that makes the
picture move like the desktop app lives between the two, in the
widget — and a port that skips it does not fail, it just renders a
jittery version of the same modes and looks subtly wrong forever.
Same objects and same constants as ``AudioVisualizer.__init__``,
sized to the count the analyser actually resolved — the wanted
setting and the resolved count only agree at or below N_BANDS.
The motion profile starts on snappy, the default, and is switched
live by ``set_motion`` — same table as the desktop widget, so a
profile means the same feel on both platforms.

*Line 219, above `self._last_seq = -1`:*

Last analyser sequence the trace was stepped for. The wave is only
advanced on a genuinely new block, exactly as the widget does it.

*Line 222, above `self._last_onset_seq = 0`:*

Onset counter as of the previous rendered frame, for ``ctx.onsets``.

## `Engine`

*Line 225, above `def stats(self) -> list[float]:`:*

── what the engine is actually seeing ──

## `Engine.stats`

Counters since the last call, for the debug build's log line.

A port has no window onto itself. Everything about how a mode looks —
whether it launches too often, whether it moves too fast — is decided
by numbers that live on this side of the boundary, and on a tablet the
only way to read them is a log line. So they are collected here rather
than inferred from the picture.

``[fps, mean dt ms, mean energy, onsets/s, peak band, peak sample,
mean render ms, worst render ms]``. Resets on read, so each line
describes its own interval rather than the whole session — a burst
that only shows in the average of one second disappears into the
average of five hundred.

## `Engine`

*Line 265, above `_SILENCE_AFTER = 0.25`:*

How long the engine waits before deciding the audio has stopped. Long
enough to ride out a scheduler hiccup between AudioRecord buffers —
those arrive about every 43 ms — and short enough that a stopped
capture stops the picture rather than freezing it.

## `Engine._feed_silence`

Write silence when nothing is arriving, so the picture can settle.

The analyser pulls: it reads the most recent window out of the ring
whenever it likes. If capture stops, nothing overwrites that window,
so it keeps reading the same audio and publishing the same bands —
and every mode goes on drawing whatever level was playing at the
moment the audio stopped, indefinitely. Switching mode does not help,
because the new mode is handed the same frozen numbers.

That is what happens on Android whenever the projection ends: the
service tears down the AudioRecord and simply stops pushing. Nothing
in the pull model can distinguish "no new audio" from "the same audio
again", so the engine has to say so itself.

Silence rather than a reset, because silence is the truth — the
speakers are not playing — and it lets the springs and peak-holds
decay the way they do at the end of any quiet passage, instead of
snapping to zero.

*Line 294, above `n = max(1, int(self._sr * min(gap, 0.05)))`:*

One frame's worth, so the ring is refreshed at the rate it is being
read rather than all at once.

## `Engine`

*Line 300, above `def push(self, pcm: bytes, channels: int = 2) -> None:`:*

── audio in ──

## `Engine.push`

Hand one AudioRecord buffer to the analyser.

Float32 little-endian, interleaved, which is what
``AudioFormat.ENCODING_PCM_FLOAT`` gives us. Mono is widened rather
than special-cased downstream: the engine's stereo modes expect two
columns and would otherwise need an Android-only branch.

## `Engine`

*Line 321, above `def set_theme(self, name: str) -> bool:`:*

── configuration ──

*Line 330, end of block:*

── colours, as flat lists ──

Kotlin used to reach across and read ``BUILTIN[name]`` and
``Palette.hexes`` itself. It cannot: Chaquopy's ``PyObject.get`` is
*attribute* access, so ``BUILTIN.get("gruvbox")`` asked a dict for an
attribute named gruvbox, got null, and the ``!!`` after it threw a
NullPointerException before the first frame — which is exactly what the
tablet showed. Subscripting a dict from Kotlin needs an explicit
``__getitem__`` call, and code that has to know that to be correct is
code that belongs on this side of the boundary.

Both return plain lists of ``#rrggbb`` strings. Not dicts: reading a dict
from Kotlin lands on the same attribute-versus-item trap. A list crosses
as a list and is unambiguous.

## `Engine.colours`

``[bg, fg, *ramp]`` as Kotlin should draw them, OLED applied.

The modes never see this. They emit ramp *indices* and Kotlin turns
those into colours, so the whole OLED treatment is a remap of this one
list — no mode changes, no engine fork, and nothing for the desktop to
carry.

## `Engine.use_theme`

Switch theme and hand back every colour Kotlin needs, in one call.

``[bg, fg, *ramp]``, or ``None`` for a theme that does not exist —
which is what a config saved by a newer build looks like to an older
one. Combined rather than ``set_theme`` plus two reads because those
three can half-fail: a theme that switches and then fails to yield its
ramp leaves Kotlin drawing the old colours over the new background,
and nothing in the app would say so.

``oled`` rides along for the same reason: the toggle and the theme
both decide the same list, and applying them in two calls means one
frame drawn with the new theme and the old floor.

## `Engine.set_bands`

Change how many bars are drawn, live — desktop's band-count setting.

One control, two mechanisms, same as the widget: up to the analyser's
native resolution the modes simply draw fewer bars out of the same
analysis; past it, the analyser resolves more bands for real. ``0``
fits the grid. Returns what was taken, so Kotlin can show the clamped
value rather than the one it asked for.

## `Engine.set_sensitivity`

Manual trim on top of the analyser's autosens — desktop's ``[``/``]``.

Autosens normalises the bands to the loudest thing it has heard
recently, which is what stops a quiet track drawing a flat line. It
cannot know how *busy* you want the picture, and modes that trigger on
level rather than draw it — Fireworks launches at
``0.35 + energy * 7`` per second — turn that preference into a rate.
Same range as the desktop's, so a value means the same on both.

## `Engine.set_motion`

Switch the motion profile, live — desktop settings' motion row.

Same table and same conditioning as ``AudioVisualizer.set_motion``,
so ``glide`` feels identical on both platforms. Springs are retuned
in place rather than replaced, so position and velocity survive the
switch. Returns what was taken,
so Kotlin can show the settled value rather than the ask.

## `Engine.mode_names`

The modes the picker offers — everything except the hidden ones.

The twelve hidden variants draw through Unicode 16 octants (U+1CD00
and up), which landed in 2024 and which no font on Android carries
yet. Offering them would put twelve entries in the picker that render
as tofu, and tofu on a visualiser reads as a crash rather than as a
missing glyph. ``render`` still accepts them by name, exactly as
desktop keeps a hidden mode selectable from a config file.

## `Engine.theme_swatches`

``[name, bg, fg, *n ramp colours]`` per theme, for painting the picker.

Fifty-four theme names is a list, not a choice — nobody knows what
"ayu-mirage" looks like, and finding out by selecting each in turn is
the whole afternoon. The picker draws the colours instead.

Built once and cached: constructing a ``Palette`` interpolates the
whole ramp, and doing that for every theme is worth about a tenth of a
second. That is nothing on first open and everything at 30 fps, so it
never happens on a frame.

With true black on (2026-11-09) a swatch is what the screen will show: background black, the text
colour `_oled_fg` picks, the ramp's dark end blackened (`_blacken`), except for an animated theme,
which is never blackened. `set_oled` drops the cached swatches when the setting changes, and
`EngineManager.useOled` reads them again if the picker had them. Until then the picker showed every
theme as if true black were off, which is not how the user runs it.

*Line 472, above `step = max(1, len(hexes) // n)`:*

Spread across the ramp rather than taking the first n: the
low end of most ramps is near-background, so the first six
colours of a dozen themes are six near-identical smudges.

*Line 477, on `while len(picked) < n:`:*

very short ramps

## `Engine`

*Line 483, above `def render(self, name: str, w: int, h: int) -> bytes:`:*

── one frame ──

## `Engine.render`

Run one mode at this grid size and return the packed grid.

``w``/``h`` come from Kotlin's measured cell metrics every frame. The
engine is resolution-agnostic on desktop for exactly this reason, so
nothing here caches a size or objects to it changing mid-session — a
rotation is just a different pair of numbers.

*Line 499, above `if name != self._mode_name:`:*

Mode scratch is keyed to the mode, and switching mode must not hand
the next one the last one's arrays. This mirrors the desktop widget,
which drops the dict on a switch for the same reason.

*Line 511, above `f = self._analyser.frame`:*

``Analyser.frame`` is a property holding the newest published Frame —
there is no ``snapshot()``, and the Frame carries neither ``peaks``
nor ``energy`` nor ``bars``. This block is the widget's ``_tick``,
which is where those actually come from.

*Line 517, above `n = len(f.bands)`:*

The band count is settable at runtime, so the springs follow the
analyser rather than a constant fixed at construction — and the
mode's scratch goes with them: cached geometry can be sized to
the old count. The desktop widget drops the same dict on this
event (``_resize_bands``). Rebuilt under the current motion
profile, so a resize never silently resets the personality.

*Line 531, above `if self._motion == "glide":`:*

Motion profile conditioning, exactly as the widget's _tick does it:
glide spreads to neighbours; snappy feeds the raw spectrum straight through.

*Line 549, above `onsets = max(0, f.onset_seq - self._last_onset_seq)`:*

Differenced once here, not in every mode that wants beats. Clamped at
zero because a restarted analyser counts from nothing again, and a
negative delta is not a burst of beats played backwards.

*Line 562, above `self._pulse *= math.exp(-dt / _PULSE_TAU)`:*

Onset envelope, integrated here because the shader cannot keep one.

## `Engine._pack_scene`

One scene frame: ``planes == 5``, a flat block of float32.

No geometry crosses here and no picture does either. A raymarched
scene is defined entirely by its own shader; what it cannot know is
what the music is doing, and that is all of forty numbers. Kotlin
hands them straight to a uniform array.

The bands are resampled to a fixed [SCENE_BANDS] rather than shipped at
whatever count the analyser resolved. A shader indexing a uniform array
wants a constant bound, and the scenes read bands as *positions along a
spectrum* — a metaball's third orbit, a lattice's third rank — which is
a fraction of the way up, not an FFT bin. Resampling keeps that meaning
fixed while the band-count setting moves underneath it.

*Line 636, above `float(t % 3600.0),`:*

Wrapped, not raw. A float32 loses its fractional resolution as it
grows, and a scene left running overnight would drift from
smooth motion into visible stepping. An hour is longer than any
period in these shaders, so the wrap is invisible.

## `Engine.set_field_mode`

Draw as a picture rather than as glyphs.

The glyph grid is the terminal's constraint, not the mode's: Chladni
computes a smooth nodal field and then throws most of it away choosing
a half-block to stand for each cell. Android has a canvas and no such
constraint, so this returns the field itself and lets Kotlin scale it —
which is the difference between a 118x34 mosaic and a picture.

## `(module)`

*Line 675, above `FIELD_EMPTY = 255`:*

Ramp indices are 0..63, so 255 is free to mean "nothing here — paint the
background". A separate plane would double the buffer to carry one bit.

*Line 679, above `_BRAILLE_BITS = ((0, 0), (1, 0), (2, 0), (0, 1), (1, 1), (2, 1), (3, 0), (3, 1))`:*

Braille dot bits, in Unicode's order, as (sub-row, sub-col) in a 4x2 cell.
Dots 1-3 run down the left column, 4-6 down the right, and 7-8 are the low
pair added when braille went to eight dots — which is why the last two are
not where counting straight down would put them.

## `_field`

Unpack a glyph grid into the picture those glyphs would have drawn.

A cell is not a pixel. Braille carries eight, the half-block trick carries
two, and the mode computed its field at that finer resolution before
choosing a glyph to approximate it with. Drawing the glyph throws the
difference away; this puts it back, so the bitmap renderer can draw what
the mode actually computed instead of a 118x34 mosaic of it.

Sub-cell shape follows the geometry rather than being fixed: braille
modes give 4x2 a cell, block modes 2x1, and a mode drawing text gives 1x1
because there is nothing finer in it to recover.

*Line 712, above `solid = ~braille & (codes != 0) & (codes != 0x20)`:*

Cells that are not braille still have to say something. Anything
solid fills its whole cell; a blank leaves the background showing.

*Line 722, above `upper = codes == 0x2580`:*

The half-block plane: `▀` is the top half in fg over the bottom half in
bg, which is two rows of picture per row of cells and the reason these
modes look twice as tall as they read.

*Line 743, above `solid = (codes != 0) & (codes != 0x20)`:*

Nothing sub-cell to recover — text, box drawing, geometric shapes.

## `_pack`

Header then planes, each C-contiguous, no padding between them.

``tobytes`` on an already-contiguous array is a straight memcpy; the
``ascontiguousarray`` calls are there because a mode is free to return a
slice or a transpose and several do.

## The lyric stage (2026-11-08)

Step one of "Android is not a terminal". With the setting `lyric_text` "real" (`set_lyric_text`,
default), Lyrics, Lyric Line and TTY (`STAGE_MODES`) get `stage={}` in their Ctx. The mode fills it
(`modes/lyrics.py stage_sheet`) and draws no words in the grid: Lyrics draws nothing, Lyric Line
only its spectrum backdrop when that is on. `lyric_stage(known)` encodes the sheet for Kotlin:

    s1 | kind | id | message | track | index | progress | synced | exact | playing |
    position | duration | lead | align | gain | levels | lines

fields between ``, lines between ``. `levels` is the ramp index at 21 steps of 0..1, so the app
colours a brightness exactly as `ctx.ramp` would. The lines go only when their `id` is not the one
the app already holds (`known`); else the field is `=`. Lines are in the script the setting asks for:
`LT.native_text` in native, `safe_text` otherwise (Indian scripts in Latin letters, as the grid).

Kotlin: `EngineManager.publishStage` parses it on the render thread into an immutable `StageSheet`;
`LyricStage` (a View over the grid, like `LyricOverlay`) lays it out with `StaticLayout` in the
system sans (Noto fallbacks for every script), eases the list's scroll itself (0.16 s, the desktop's
`_SCROLL_TAU`), and sweeps with a clip at a cluster end (`LyricOverlay.clusterEnd`/`clusterCount`).
It takes `CaptureController.brightness()` as its alpha, so it dims at home like the grid. Each big
Lyric Line layout gets its own `TextPaint`: a layout reads its paint at every draw, and the line
rising out must not take the next line's size.

Seen on the tablet (2026-11-08): Lyrics with a Japanese song, paused, at home and in replay. NOT seen
yet: the sweep and the glide during a playing song (needs music on the tablet).

Hidden since the same day (user: keep the grid ones as a hidden feature): the row is "classic
lyrics", shown only after seven taps on "made by zemo" on the home screen
(`EngineManager.unlockClassicLyrics`, pref `classic_lyrics`). Locked, the app always starts in
"real", whatever was saved.

Script fonts (2026-11-08, the user asked for Japanese, Hindi, Telugu, Malayalam and Tamil):
`EngineManager.SCRIPT_FONTS`, files in the app's `fonts/script` asset folder (Google Fonts, OFL, licences in
`LICENSES-OFL.txt`), keyed `asset:<file>` in `stageFonts`; `EngineManager.typefaceFor` loads and
caches them (a system family otherwise). The picker lists them after the system faces, grouped by
script, each tile naming the font and showing a few words in its script. Minikin falls back to the
system fonts for any letter a font lacks (Latin in a Telugu font, say). About 9 MB of APK.

More script fonts (2026-11-08, the user asked for all supported native scripts and Latin): 43 more
Google Fonts families, OFL, in the same `fonts/script` asset folder, grouped by script in
`EngineManager.SCRIPT_FONTS` (Japanese, Korean, Chinese, Hindi, Bengali, Punjabi, Gujarati, Kannada,
Odia, Sinhala, Tamil, Telugu, Malayalam, Arabic with Urdu, Thai, Cyrillic, Greek, Latin).
Each script has two or three with different character; CJK faces are the smallest good ones (Yuji Syuku
skipped at 8.4 MB). `HERO_NAMES` now names a shipped font for every language there (Japanese still
Dela Gothic One). See FONTS_REPORT.md at the repo root for the per-font list and APK sizes.

The name's easter egg (2026-11-08, the user asked): `Engine.song_language` gives the playing
song's language by its letters (`lyrictext.language`: the words found, else the title; "" for
Latin, so a romanised song stays "spektr"), cached per found lyrics. `EngineManager` polls it
once a second (`songLanguage`); `heroOnStop` (from `CaptureController.home`) sets `heroLocal`;
`HERO_NAMES` in ShellUi.kt holds the name per language and its font (Japanese always Dela Gothic
One, the user's pick; Hindi Rozha One; Tamil Mukta Malar; Telugu Ramabhadra; Malayalam Manjari;
the rest the system's). Taps on the home name or the small capture name toggle it.

Sweep clip fix (2026-11-08, the user: "not all the words/characters are lit up ... only with native
scripts"): `LyricStage.drawSwept` clipped the lit copy to each layout line's box, and Indian scripts
draw marks above and below it (matras, bindu, the u-hook), so those stayed dim. The engine's
progress was right (every line of the test song reached 1.0 at its span's end). The clip now reaches
a line's height above the first line (a quarter into the gap otherwise) and half a line below
(0.15 for an already sung line above the sweep, so it does not light the next line's marks).

Frozen words (2026-11-08, on the tablet: the words stopped on an old song and turned Lyric Line big
while the engine drew Lyrics at 90 fps): the task held three MainActivity copies. The capture
notification's "open" intent had no flags, so each tap stacked a new copy (debug intents did the
same). `EngineManager.stageInvalidate` is one slot; the copy on screen stopped being nudged and
Android kept showing its last picture. Fixes: MainActivity is `singleTask`; the notification intent
adds SINGLE_TOP | CLEAR_TOP; `LyricStage` redraws itself every frame while it has a sheet and takes
the slot back when its window becomes visible. Checked: two plain launch intents leave the task at
one activity.

The lyric stage, second round (2026-11-08, the user asked for all five): the sheet is "s2" now,
three fields before the lines: `kick` (modes/lyrics.py `_stage_kick`: the hit detector's low band
or the onsets, easing over 0.2 s), `repeats` (`_repeats`: per line, how often the same words came
before) and the readings (`_reading`: `lyrictext.normalise(..., latin=True)`, "" for Latin lines
and for lines that stay in their own letters, sent only with `set_second_line(True)`; the id gains
an "r" then so the app refetches). Repeats, readings and lines travel only when the id changes.
LyricStage: `drawPop` (the word the sweep just reached, drawn again 12% of a line higher and
glowing, fading over POP_S), the chorus glow (`chorus`: a shadow layer on the lit part, 0.45 per
repeat, capped), the kick swell (KICK_SWELL, about the line's middle), the paused screensaver
(after SAVER_AFTER_S: the list drifts at SAVER_LINES_PER_S and wraps, the big line turns every
SAVER_LINE_S), and the reading under a line in small dim type. "s1" sheets still parse.

## TTY on the stage, wire s3 (2026-11-08)

The user asked for TTY as real text, like Lyrics. TTY joined `STAGE_MODES`. `modes/tty.py` calls
`stage_sheet(ctx, "tty")` and adds `band`: the rows between the prompt and the foot, as shares of
the height. The grid keeps the terminal (title bar, prompt, notes, foot, scan line) and drops the
history and the big line; Kotlin `LyricStage.drawTty` types the line in monospace and draws the
cursor and the three lines before it. The sheet went to `s3`: a `band` field (`top,bottom`, or "")
sits before the lines. `s1` and `s2` still parse.

`font_preview(key, text)`: a grid font's rendering of a word, rows between newlines, for the font
panel's tiles (Bootleg, TTY and Lyric Line in grid). "" when the font cannot draw it.

## Rainbow on Android (2026-11-08)

The user found rainbow broken on Android. The desktop turns an animated theme's loop every
`RAINBOW_SECONDS_PER_CYCLE` (10.7 s) and spreads one turn across the width (`widget._animate_ramp`);
the bridge did neither, so rainbow was a still stripe of hues by height. Now `render` shifts drawn
cells' indices by `_rainbow_shift()` plus a per-column spread (`_rainbow`), the same picture as the
desktop without rebuilding the palette, and `lyric_stage` turns the stage's levels by the same
shift. `colours()` no longer blackens an animated theme's ramp under true black: a hue loop has no
dark end, and blackening its bottom quarter put a black band in the loop.

## Loaded when needed (2026-11-09)

- The scene family is not imported at start for its one GPU-dots mode: `GPU_DOT_NAMES` is the name
  check, `_gpu_dots_fn()` imports `spektr_audio.modes.scenes` on the first Crosscurrent frame.
- `Engine.set_native_letters("off")` calls `romantonative.release_lexicons()`: with convert off no
  word list stays in memory.

## Comments moved 2026-11-09 (fewer-comments sweep)

### (module)

The analyser steps every 512 samples here, not 256: 94 times a second instead of 187, still above
the frame rate. On this tablet one step costs about 4 ms of Python, so 256 spent 84% of a core on
analysis and starved the drawing. Every time constant follows hop_seconds(), and on ten
hand-tapped songs the beat F-score is the same (0.732 against 0.734). The analyser module binds
HOP and ANALYSES_PER_SEC when it loads, so both are set on it as well as on rates.

Two Python threads share one core's worth of GIL: the analyser and the render. With the default
5 ms switch interval the render waited up to 5 ms for every handover, which showed as frame
spikes of 50-80 ms under load. 1 ms costs a little switching and takes the spikes out.

the terminal's own text, no art letters; then Geist (2026-11-05), real typefaces in braille dots

plain terminal faces (2026-11-05): the console's own Terminus first

### _tune_for_android

The hop and the GIL interval above. Called when an Engine is built, not at import, so that
importing this module (the tests do) leaves the desktop's analyser as it was.

### _big_cores

The cores with the highest top clock, read once from sysfs; empty if the chip is uniform.

On the tablet (MT8797: four A55 at 2.0 GHz, four A78 at 2.6) nice -8 alone still let the
scheduler move Python onto an A55 for seconds at a time, and every cost doubled while it sat
there. ``SPEKTR_PIN=0`` turns the pinning off.

### _uclamp

Ask the kernel to clock this thread's core as if it were at least ``floor``/1024 busy.

schedutil picks the clock from how busy the core looks, and a paced frame loop never looks
busy: a frame that fits its slot leaves the core idle for the rest. So the big cores sat at
700 MHz of 2.6 GHz, every frame took four times as long, pacing stepped the rate down, which
made the core look idler still. sched_setattr with UTIL_CLAMP_MIN is the floor ADPF hint
sessions set on phones that have them; this tablet has none. Linux arm64 only; anything
else, or a refusal, leaves the thread as it was.

KEEP_POLICY | KEEP_PARAMS | UTIL_CLAMP_MIN: change the floor and nothing else.

ctypes missing, odd libc: speed only

### _oled_fg

The chrome's text on a true-black background. A light theme's text is near black (the user,
2026-11-07: "with modus-operandi all the UI text goes black"), so it takes the theme's own pale
background instead, or a pale tint of its hot colour.

### _Words

The song the tablet is playing and its words: the desktop app's lyrics plumbing, without Textual.

Kotlin reads the media session and calls :meth:`set_track`; the lookup runs on a thread of its
own, so a slow server never costs a frame; :meth:`view` is what a lyric mode draws, built
exactly as the desktop's ``_lyrics_words``.

### _Words.__init__

The media session gives the player's own position, exact to the millisecond: no need to
let the clock wander 0.4 s (lyrics.JITTER_S, for the desktop's coarser sources).

### _Words.hindi_letters

the old name, kept working

### _Words._convert_native

Romanised words in their own script, when the setting asks for it.

Only in the native script, only when the words found are in
Latin letters and their language is guessed, and never when a
line is already in its own script. Line times and word times
are kept: only the text changes.

Arabic and Sinhala are native text too, but indic only knows
the Indian scripts: any line with a non-Latin letter stays.

### _convert_hindi

The old name, kept working for callers that still use it.

### set_hindi_letters

The old name, kept working for callers that still use it.

The old name, kept working for callers that still use it.

### _Words.view

The words wait ``delay`` behind the player: what it reports is what it decoded, and a
Bluetooth headset plays that a fifth of a second later.

### Engine.__init__

the last real audio block; _feed_silence moves _last_push

stop morph: (start, seconds)

home entrance: (start, seconds)

Every hit into the bars and the modes' effects, as on the desktop (spektr_audio/react.py).

### Engine._repin

Boost and pin the render thread (this one) and the analyser again, once a second.

Android moves an app between cpusets when it goes to the background and back (the capture
consent dialog does it), and a cpuset move overwrites every thread's affinity with the
set's cores. Seen live: after the dialog both threads were back on 0-7, and an analysis
hop cost 6 ms instead of 1.6.

### Engine.stats

analyser ms per second of wall time

the mode's own share of a render

### Engine.push

The glide stop: the music turned down evenly in decibels, so the picture sinks the
way it does when a song fades out, to silence at the end.

### Engine.doctor

The doctor's rows, as [area, name, value, status, advice] strings.

The engine half of ``spektr --doctor`` (``checkup.engine_checks``: speed at this grid,
analysis cost, fonts) and what only this side knows: the cores Python runs on, the
clock floor, and whether real audio is arriving. The app adds the device's own rows.
Takes about two seconds; the picture stutters while the modes are timed.

On fast cores is what matters, not on every one: Android keeps some out of an app's
cpuset (seen: 4, 5, 7 of 4-7).

### Engine.colours

An animated theme (rainbow) is a loop of hues with no dark end: blackening its bottom
quarter put a black band in the loop that every colour then rolled through.

### Engine.set_lyric_script

"original" (the Indian scripts in Latin letters, as on the desktop) or "native" (their own
letters, shaped by the app over the grid: ``overlay``).

### Engine.set_native_letters

"off" (romanised words stay in Latin letters) or "convert" (they are written in
their own script, in the native script only: ``_Words._convert_native``).

Migrate the old stored value: an engine made before the rename
still carries ``_hindi_letters``.

No convert, no word lists: the guessed language's list
from the last song goes too, and the next song on the
convert setting loads only what it needs again.

### Engine.wind_down

Stop, the glide way: from now the music the analyser hears is turned down to silence over
``seconds``, evenly in decibels, so the mode settles as if the song faded out. The app dims
the picture to the home screen's level meanwhile; at the end the picture is home's.

### Engine.stop_morph

Stop, the morph way: from now the picture dissolves into nothing over ``seconds``, the
mode running and hearing the music all the while, in its family's morph entrance played
out. It stays empty after, until ``home_entrance``.

### Engine._transit

255: no background (GridRenderer)

### Engine.set_lyric_text

"real" (Lyrics and Lyric Line drawn by the app as real text: ``lyric_stage``) or "grid"
(the engine draws them in the grid, as on the desktop).

### Engine.set_lyric_sweep

How the sweep lights a line: "smooth" (letter by letter), "word" (a word whole as soon as it
is reached) or "line" (the whole line at once). The app snaps its real text the same way.

### Engine._rainbow_shift

How far round its loop an animated theme has turned, in ramp steps: one turn every
RAINBOW_SECONDS_PER_CYCLE, as on the desktop (ui/widget.py).

### Engine.lyric_stage

The last frame's words for the app to draw as real text, or "" when the grid has them.

Fields between : "s3", kind (list, line, tty), id, message, track, index, progress,
synced, exact, playing (1, 0, -1 unknown), position, duration, lead, align, gain, levels
(ramp indices for 0..1, comma separated), kick (0..1), repeats (per line, comma separated),
readings (Latin under each line, between
, "" when the second line is off), band (TTY:
top and bottom of the words' band as fractions of the height, comma separated; else ""),
then the lines between
. Repeats, readings and lines go only when ``id`` differs from ``known``
(the app's copy); else each of those fields is "=". The id carries the second-line setting,
so turning it on sends the readings.

### Engine.overlay

The last frame's lines of native text, for the app to shape and draw over the grid.

One line per record (``
`` between), fields ```` between: row, col, cells, low colour,
high colour, sung clusters, align (l, c, r), text. Empty when the frame had none.

An item may carry a ninth number, its height in rows (Bootleg's native line: one big block).

### Engine.lyric_fonts

The fonts that draw every test line big in ``mode`` at ``w`` x ``h``; all of them with no size.

A font too wide for a line drops that line to small plain type, mid-song, which reads as the
font being broken. So the picker offers only the ones that fit this screen.

### Engine.font_preview

``text`` in the grid font ``key`` as the grid draws it, rows between newlines, for the
font picker's tiles; "" when the font cannot draw it. "plain" is the text itself.

### Engine.song_language

The playing song's language by its letters ("ja", "hi", "ml", "ru"...), "" for Latin:
the words found, else the title (``lyrictext.language``). For the home screen's name.

### theme_spec

-- the theme editor (Android's ThemeEditor.kt) --------------------------------------------

### Engine.look_alike

The theme these colours look like on screen, or "": compared over the ramp's visible part,
with true black applied when it is on (it hides the dark end, so more themes meet there).

### Engine.theme_swatches

``[name, bg, fg, *n ramp colours]`` per theme, for painting the picker. With true black
on, as the screen will show them: the ramp's dark end blackened and the background black
(until 2026-11-09 the picker showed every theme as if true black were off).

### Engine.render

The same smoothing as the desktop widget's _tick.

Modes hear accents and big hits, as on the desktop; the GLES scenes keep the raw onsets.

The accents alone for the beat-only families (react.py), counted apart so a switch
between a JP mode and any other never hands over a burst.

### Engine.set_listening

Whether capture is on. Off, the lyric modes say so instead of showing the player's words:
with nothing captured, the home screen's preview sang along to a song spektr was not hearing.
The words are still looked up, so they are there the moment capture starts.

### _rainbow

An animated theme on Android as on the desktop (``widget._animate_ramp``): the loop turned by
``shift`` steps and one full turn spread across the width, on drawn cells only. Until
2026-11-08 Android did neither, and rainbow was a still stripe of hues by height.


## GPU_FIELD_NAMES (2026-11-24)

Lanterns, while the GPU view is up (until 2026-11-29 not under an animated theme, which turned its
colours here, in the picture): `lanterns.lanterns_gpu` instead of the mode, sent as `planes == 7`.

`GPU_FIELD_NAMES` maps a mode to (shader id, module, function): Lanterns 1, Breakers 2. The
function is imported on first use, as Crosscurrent's is.

Lighthouse is 3.

## The home screen's idle drift (2026-11-25)

Before capture there is no sound. Measured on the desktop (every mode, 6 s of silence, picture
with colours): the meters, the scopes, VFD, VU, Needle and Warp stand dead still; the scenes,
Plasma, Kaleidoscope and the Chladni flows already move on their own. So only `IDLE_MODES`, on
home (`set_listening(False)`, no debug replay), have their ctx's sound replaced by
`spektr_idle`'s drift in `_idle_drift`, right after the ctx is built (cells and GPU alike):
bands between 0.04 and 0.11 in a slow swell across them, the wave 0.05 high, the stereo trace
0.22 (the scopes need that much to show a figure), energy the bands' mean, `silent` off, no
onsets, no tempo. It fades up over 1.5 s. Left out: Scatter and Stereo (it barely shows),
Maelstrom (a full plume, not subtle), Arc Storm (gone under the home dimming).

A first try fed every mode a synthetic groove through the analyser. The user: too much, wanted a
subtle drift on some modes. Reverted (0f6f57e).

Tests: `test_on_the_home_screen_a_few_flat_modes_breathe`, `test_the_drift_is_faint`,
`test_modes_outside_the_list_keep_their_own_quiet` in `tests/test_android_bridge.py`.

### Engine._gpu_turn (2026-11-29)

GPU frames under an animated theme. Until now the field path was skipped for them (CPU cells) and
the dot path took no turn at all. The header's ``h`` is 16 bits: the low byte the shader id (1 for
a dot frame), the high byte 0 for a still theme or ``1 + _rainbow_shift()``. Kotlin's colouring
passes (field, dots, the JP words) add it, spread one full turn across the width: the same picture
``_rainbow`` makes of a grid.

## Tree colours (2026-12-10)

`set_tree_colours(on)` and `tree_hexes()`: Christmas Tree in its own colours, as the desktop's
`christmas_colours`. On, its Ctx gets `paint="christmas"`, its GPU frame carries tints (float 7),
and the header's rainbow turn is 0 for it.
