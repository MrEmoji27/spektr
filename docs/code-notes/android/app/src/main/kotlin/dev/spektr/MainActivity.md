# `android/app/src/main/kotlin/dev/spektr/MainActivity.kt`

## MainActivity

Consent -> capture -> grid.

The activity owns only the permission dance and the projection consent;
mode and theme live in [EngineManager] and are picked from the screen, so
nothing about a switch comes back through here.

The foreground service runs regardless; the grant only controls
whether its notification is visible. Consent opens either way.

## onCreate

Draw under the status and gesture bars; [applyFullScreen] hides them.

## onResume

The home screen previews the selected mode, so frames are wanted
whenever this window is up — and only then, unless capture is running.

## applyFullScreen

Hides the status bar and the gesture bar, or brings them back. Hidden, a swipe from the
edge shows them for a moment and they go again on their own.

## onWindowFocusChanged

Some dialogs (the capture consent) bring the bars back; take them away again after.

## debugPick

Debug builds only: `adb shell am start -n dev.spektr.debug/dev.spektr.MainActivity --es mode Chladni
--ei fps 120` picks a mode or a rate without touching the screen, so it can be measured from a desk.

On a cold start the engine is still loading; the pick waits for it.

## onPause

Not optional, unlike the notification one: denied, AudioRecord
cannot be built at all, so opening the consent dialog would ask for
a screen we are never going to read.

## onStartCaptureClicked

RECORD_AUDIO first, then notifications, then the projection consent.

The audio permission is easy to leave out — the projection token is what
everyone associates with capture, and it genuinely is all you need to
capture the *screen*. Audio is different: an AudioRecord built from an
AudioPlaybackCaptureConfiguration is still an audio record, and the
platform refuses it without RECORD_AUDIO. Leave it out and the app
starts, draws, and shows a picture of silence with nothing to say why.

## stopCapture

The grace stop: the first tap lets the picture leave the way the "stop" setting says (morph
or fade, [CaptureController.beginStop]) before the service ends; a second tap ends it now.
A mode the engine cannot morph (a GPU scene, real-text lyrics) fades instead, at the fade's
own pace.

## finishStop

The application context: the wind-down outlives the activity if the user leaves meanwhile.


`--ez clean true` (2026-11-27): the picture alone, no controls, hero or access note
(`EngineManager.debugClean`), for recording a clip with scrcpy. Used for the Higanbana clip.

Debug extra `herointro` (2026-12-09): `flicker`, `streak` or `bars` pins the home name's launch intro (ShellUi `heroIntroKind`); anything else is ignored and the pick stays random.

## The microphone note goes when the permission is back

The note opens Android's settings. Whoever allows the microphone there and comes back must not find the note still
up, so `onResume` checks the permission and clears that one note. The other two notes stay until start is pressed.
Capture records what the device plays, not the room; Android files both under the one microphone permission, and
the note says whose rule it is.
