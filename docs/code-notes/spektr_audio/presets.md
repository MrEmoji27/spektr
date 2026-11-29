# `spektr_audio/presets.py`

The maker's setup (2026-11-07): the settings spektr's author runs every day, offered once to a
new user by the welcome panel (ui/welcome.py). `SETTINGS` is every row of the author's settings
panel as it was that day, not only the rows that differ from the defaults, so the preset does not
drift when a default moves. `SAYS` is what the panel lists: the five that differ (frame rate
unlimited, header + footer auto, eco off, banner style name, lyrics lookup on).
`differs(settings)` is what applying it would change.

Motion and react were glide and beat until 2026-11-29. Measured on 171 songs, that pair caught
about half the beats, about 60 ms late; snappy and hits caught .91, 6 ms late. The setup now says
snappy and hits, which are also the defaults, so the panel no longer lists them. They stay in
`SETTINGS`.

No theme and no mode in it: it is settings, not a look. The theme is the random dark one
`config.first_theme` picked, yes or no.

Lyrics lookup is on in the preset, so the panel says plainly that it asks lrclib.net for the words
of what is playing: a new user says yes knowing that.
