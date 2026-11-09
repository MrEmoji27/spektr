# `android/app/src/main/kotlin/dev/spektr/HeroPulse.kt`

## HeroPulse

The music playing, for the home name's glow, while nothing is being captured.

Home has no capture running, so this listens to the phone's output mix through Android's
Visualizer (audio session 0). It needs the RECORD_AUDIO permission the capture already asks
for; without it, or on a phone that refuses session 0, it stays silent and the glow only
breathes. Only the loudness is kept: one number and a kick, twenty-odd times a second.

It runs only while the home name is on screen and the app is in front ([want] and [resume]);
the capture has its own, far better ears.

