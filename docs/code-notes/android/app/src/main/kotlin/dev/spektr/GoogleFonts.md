# `android/app/src/main/kotlin/dev/spektr/GoogleFonts.kt`

## (object)

Free fonts from Google Fonts, fetched when the user picks one. The way in is Android's own:
Google Play services' font provider (FontsContractCompat, the certificates in
res/values/font_certs.xml, Google's sample file, Apache 2.0). The provider hands back a file; it
is copied to `files/fonts/<family>.ttf` so the stage draws it offline, at once, with no
provider round trip at start. Keys are `gf:<family>`.

The list is `fonts/google-fonts.tsv` in the app assets (`android/app/src/main/assets`) (tools/build_google_fonts.py): name, kind, licence,
scripts. Every family is OFL, Apache 2.0 or the Ubuntu Font Licence. The app ships no font of
it: the device asks Google for the one picked, by name. Google sees the device's address, as
when a web page loads a font. The browser says so over the list.

## fetch

Regular weight, upright, best effort. A short reason comes back when it fails: no Play
services, no connection, no such font, a broken file. The file is written to a `.part` first,
checked to load as a typeface, then renamed: a cut download never shows up as a font.

## remove

One tap, as fetching is (user, 2026-12-09). Every mode drawing in the font goes back to its
own default (EngineManager.dropStageFont), the face is let go, the file is deleted. No
confirmation: getting it back is one tap too.
