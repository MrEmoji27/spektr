# `spektr_audio/fontstyles.py`

The font system, remade (2026-12-01). The user: fonts did not work properly and were hard to use,
for them and for anyone else. Two lists, switched by a third setting; fonts picked by language but
stuck to a mode.

Now: a few styles by name. `FACES` gives each a face per script; `face()` picks by the line's
script. `REFUSED` is the limits, each with its reason, shown in the settings row. A refused style
draws as clean. Handwritten is too thin at list size, pixel too wide for a list, TTY is a terminal.
Bold Japanese in Lyrics is clean: Dela Gothic runs into blobs there.

Faces are Android's own files, copied to `spektr_audio/fonts` (`OFL-faces.txt`). About 17 MB,
13.9 of it Japanese: the user kept them whole, with desktop under 50 MB and Android under 100.
Not in non-Windows builds, not in the APK's Python.

Gaps: rounded has no Hindi, pixel only Latin, other scripts show clean in every style.

Still to come: the user's own .ttf files, a picker with a live preview, the same styles on Android
with all its Google fonts below them.
