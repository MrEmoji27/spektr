# `spektr_audio/fontstyles.py`

The font system, remade (2026-12-01). The user: fonts did not work properly and were hard to use,
for them and for anyone else. Two lists, switched by a third setting; fonts picked by language but
stuck to a mode.

Now: a few styles by name. `FACES` gives each a face per script; `face()` picks by the line's
script. `REFUSED` is the limits, each with its reason, shown in the settings row. A refused style
draws as clean. TTY is a terminal: one width a letter. Lyrics refused handwritten ("too thin at list
size") and pixel ("too wide for a list") until 2026-12-09: my guesses, never the user's ask. The
user expects it to take most fonts; it takes all now. Your eye on the list is the judge.
Bold Japanese in Lyrics is clean: Dela Gothic runs into blobs there.

Faces are Android's own files, copied to `spektr_audio/fonts` (`OFL-faces.txt`). About 17 MB,
13.9 of it Japanese: the user kept them whole, with desktop under 50 MB and Android under 100.
Not in non-Windows builds, not in the APK's Python.

Rounded Indian scripts (2026-12-09, user's pick from a preview sheet): Baloo 2 (Hindi), Baloo
Da 2 (Bengali), Baloo Bhai 2 (Gujarati), Baloo Paaji 2 (Punjabi), Baloo Chettan 2 (Malayalam),
Baloo Bhaina 2 (Odia). Variable files at 600: the weight the user saw (a static 400 file asked for
700 in GDI inks like the variable one at 600). Tamil keeps Mukta Malar and Urdu Cairo: the user
left Tamil out, and Baloo Bhaijaan 2 drew Urdu's ھ and ے wrong. Pixel Japanese: DotGothic16
(kana and kanji on a dot grid). Faces are 25.7 MB unpacked now.

Gaps: pixel has no Indian or Arabic face; other scripts show clean in every style.

Own fonts (2026-12-08): a style can be `file:<family>`, one of the user's files in
`<config>/fonts` (ownfonts.py). `refusal` takes any in Lyrics and Lyric Line, only monospaced
ones in TTY, none elsewhere; a file that is gone is refused, so `effective` gives clean and the
setting waits for it. `face` gives the file's family and weight for every script; stage falls back
to the system face where the file has no letters. `offered` lists the styles, then the files.

Still to come: the same styles on Android with all its Google fonts below them.

## `NATIVE` (2026-12-08)

One free face for each script `romantonative` writes, copied from the tablet's assets (its first
pick in EngineManager.kt `SCRIPT_FONTS`). `script` tells the Indian blocks apart (U+0980 to
U+0DFF, 0x80 each). `stage.styled` tries the style's face, then `native`, then the system's. The
terminal style has no faces, so its real-text lines are exactly the `NATIVE` ones. CJK stay on the
system faces: 5 MB and more each. Licences appended to fonts/OFL-faces.txt.

## Windows' own faces for the other scripts (2026-12-08)

`SYSTEM` gives a face to each script with none shipped: Odia and Ol Chiki Nirmala UI, Thai, Lao
and Khmer Leelawadee UI, Burmese Myanmar Text, Tibetan Microsoft Himalaya, Ethiopic Ebrima,
Thaana MV Boli, Georgian and Armenian Segoe UI. All ship with Windows 10 and 11; `stage.styled`
still checks each has the letters. `script` tells them apart (`_OTHER`); Arabic presentation forms
count as Arabic (the byte-order mark does not). `native` returns `NATIVE`, else `SYSTEM`.
Checked by hand on 26 scripts and by `test_every_native_script_*` (tests/test_native_lyrics.py).
A false alarm on the way: Arabic looked unjoined, dots gone; the check picture cut rows at 60 px.
Cairo draws right in GDI.
