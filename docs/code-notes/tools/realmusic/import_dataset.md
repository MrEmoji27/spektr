# `tools/realmusic/import_dataset.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

Bring a public dataset song into the library.

    python tools/realmusic/import_dataset.py rwc  <audio.wav> <beats.csv> <song-id> [--split holdout]
    python tools/realmusic/import_dataset.py egmd <audio.wav> <file.midi> <song-id> [--split holdout]
    python tools/realmusic/import_dataset.py fmak <audio.wav> <fmak.csv> <track-id> <song-id>

Dataset labels count as reviewed. Audio is copied into the library, which is
outside the repo; it is never committed.
