# `tools/build_google_fonts.py`

Notes moved out of the code (see [the index](../README.md)).

## (module)

Builds the list of free fonts spektr offers to download, from a sparse checkout of the
google/fonts repository (only its METADATA.pb files; Apache 2.0). One line a family: name,
kind, licence, scripts. Families with no upright style are left out. Written twice, the same
bytes: spektr_audio/data/google_fonts.tsv for the desktop, the Android assets for the tablet.
tests/test_google_fonts_list.py holds them equal and every licence free. Rerun it when Google
adds fonts; nothing else needs a change.
