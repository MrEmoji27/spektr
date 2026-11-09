# `android/app/src/main/kotlin/dev/spektr/NowPlaying.kt`

## MediaAccessService

Android only lets an app read other apps' media sessions if it is a notification listener the
user has switched on. This service does nothing else: it exists so [NowPlaying] may ask.

## NowPlaying

What the tablet is playing, for the lyric modes: title, artist, length, and where the song is.

The desktop asks Windows; this asks Android's media sessions. Position comes with the time it was
read (`lastPositionUpdateTime`), so the engine places the words by the player's own clock rather
than by guessing.

## push

How long ago the player read that position, on the same clock it used.

