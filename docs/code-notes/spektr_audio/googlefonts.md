# `spektr_audio/googlefonts.py`

Notes moved out of the code (see [the index](../README.md)).

## (module)

The free fonts, fetched when looked at. The way in is the one web pages use: ask
fonts.googleapis.com's CSS for the family with an old browser's name, it answers with a plain .ttf
on fonts.gstatic.com (a new browser's name gets .woff2, which GDI will not load). Only that host,
only HTTPS, only an upright face. The bytes are checked to read as a font (ownfonts.read) before
the file gets its name.

Three places. `fonts-preview` (beside the fonts folder): the font under the cursor, shown through
ownfonts.set_preview, never listed. The fonts folder: what Enter kept, one of the user's own fonts
from then on. `fonts/downloaded.txt`: the files that came from here; remove is offered for those
only, never for a file the user put there.

Tests never reach Google: conftest makes `_get` raise; tests/test_google_fonts.py fakes it with
shipped font files.

## `_get` and gzip

The limit was checked after `gzip.decompress`, so a small answer could fill the memory first. It now reads
`limit + 1` bytes out of the packed stream and stops there.
