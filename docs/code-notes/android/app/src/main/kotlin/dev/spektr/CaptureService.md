# `android/app/src/main/kotlin/dev/spektr/CaptureService.kt`

## CaptureService

Foreground service doing AudioPlaybackCapture and feeding EngineManager.

Flow per the design: MediaProjection consent happens in MainActivity; the
result token travels here as extras; on start we enter the foreground FIRST
(Android 14 requires a running mediaProjection FGS before
getMediaProjection), then build the capture AudioRecord and read float PCM
into the engine's ring buffer until the projection dies or Stop is pressed.

A blocked source is not an error here: the app captures whatever the
system gives it, and silence reaches the engine like any other audio.
Naming the blocking app is v3 (notification-listener grant).

## enterForeground

Back to the running app, never a second copy of it on top: two MainActivity copies
fought over the one real-text view hook and the one on screen stopped drawing words
(2026-11-08). The manifest's singleTask says the same; this says it at the source.

## onDestroy

Not an unconditional stop: if the app is still on screen it goes on
previewing the mode, and only a backgrounded app with no capture
has nothing left to draw for.

## A read that fails

`AudioRecord.read` answers a dead record with a negative number, at once, for ever. The loop went round on it:
a core at full load and a still picture. A negative answer ends the thread and the service, and the home
screen says "capture broke off". While stopping, the same answer is expected and nothing is said.
