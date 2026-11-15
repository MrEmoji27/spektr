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

## The first-time note (2026-11-15)

The user wanted a small pop-up when access is first allowed. `refresh` runs on start and on every
resume, so it sees the moment the user comes back from Settings with access on. If access is on
and the pref `access_note_seen` is not set, `firstNote` goes true. `AccessNote` (SpektrScreen.kt)
draws while it is true. The pref is set the moment the note is shown, not when it is closed: the
first cut set it on close, and an app closed with the note still up showed it again on every start
(the user, same day). `noteSeen` only takes it off the screen. Once per install. An install that
had access before this build sees it once too, on its next start.
