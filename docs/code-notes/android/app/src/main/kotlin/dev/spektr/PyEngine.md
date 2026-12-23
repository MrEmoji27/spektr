# `android/app/src/main/kotlin/dev/spektr/PyEngine.kt`

## Palette

The colours of one theme, as Android ints.

A value class rather than fields on [PyEngine] so that switching theme is a
single assignment of a whole consistent set. The renderer reads the ramp and
the background on the same frame, and handing it a new ramp against an old
background — even for one frame — is a visible flash.

## equals

IntArray gives identity equals/hashCode, which would make every
recomposition see a "new" palette. Compare by content.

## PyEngine

The Kotlin side of the one boundary that matters in this port: a Chaquopy
`spektr_android.Engine` plus everything Kotlin reads out of Python.

Every call here must run on the single Python thread owned by
[EngineManager]; Chaquopy's API is not thread-safe and push, render and a
theme switch must serialise against each other.

The ramp colours come from Python, not from a hardcoded table: `Palette.hexes`
is what the desktop's renderers consume, so the APK draws the same colours
by construction.

## scenes

Which of [modes] are scenes rather than modes — the entries Python
answers with parameters instead of a picture, for the GLES view. Read
from the engine rather than listed here, so adding a scene is one edit
on the Python side and not two that can disagree.

## render

One frame of [mode] at this grid size.

The mode is a per-call argument rather than engine state because that is
how the Python side already works — and because it means switching mode
is not a state change that can fail or race a render. Python drops the
mode's scratch when the name changes, so no mode ever inherits another's
arrays.

## swatches

Every theme's colours, for painting the picker. Costs about 70 ms —
every ramp gets interpolated — so it is fetched once, off a frame.

## stats

`[fps, dt ms, energy, onsets/s, peak band, peak sample]` since the last
call. Debug builds only — see [EngineManager.startRendering].

## setBands

How many bars the meter modes draw; 0 fits the grid. Python clamps and
returns what it took, so the picker can show that instead of the ask.

## setMotion

The motion profile — desktop's settings-panel `motion` row. Python
validates against its own table and returns what it took, so an APK
naming a profile a newer engine dropped cannot wedge anything: the
old profile simply stays.

## lyricStage

The last frame's words for [LyricStage], encoded (spektr_android.Engine.lyric_stage); the
 lines only when their id is not [known]. "" when the grid has the words.

## create

Lists, and always via callAttr.

Chaquopy's `PyObject.get` is *attribute* access, so the previous
version's `BUILTIN.get("gruvbox")` asked a dict for an attribute
named gruvbox, got null, and the `!!` after it threw a
NullPointerException before the first frame. `callAttr` is
unambiguous — always a method call — so the whole class of
mistake is gone rather than fixed once.

## `Palette.softFloor`

Quiet text was `fg.copy(alpha = 0.45f)` and the like. One share cannot fit eighty themes: on black it is 4.4
to 1, on a light theme 1.8. `softFloor` is the least share that gives 4.5 to 1 on a card (the background with
6% of the text colour over it), worked out once per palette; `Palette.soft(want)` in ShellUi.kt takes the larger of
the two. Where even the whole foreground is under 4.5 (tokyo-night-day on a card) it is the whole foreground. A
Python copy checks every theme: `test_quiet_text_reads_in_every_theme`.
