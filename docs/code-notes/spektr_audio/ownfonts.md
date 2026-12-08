# `spektr_audio/ownfonts.py`

The user's own font files. Drop a .ttf or .otf in `<config>/fonts`; press F on a lyric mode.

## Why read the file by hand

Three facts are wanted: the name Windows knows the face by, its weight, its pitch. A font file is
a directory of tables; each fact is a few bytes in one of them. fontTools would be a 4 MB
dependency for that. So: the table directory, then

- `name` record 1 (the family, as GDI's CreateFont wants it; record 16, the "typographic"
  family, is the wrong one for GDI: "Roboto Condensed Light" lives under 1, not 16). Windows
  records first, US English first among them.
- `OS/2` usWeightClass at byte 4. A Bold-only file asks for 700, so GDI picks that face.
- `post` isFixedPitch at byte 12, or every advance in `hmtx` the same. Press Start 2P never sets
  the flag; its widths are all one.

A file that does not parse is skipped. No error on screen: a stray file in a folder is not news.

## `scan`

One entry a family, the weight nearest 400: Regular and Bold files are one font to the user.
`fontstyles.effective` runs every frame, so the folder is listed at most every `STALE_S` (2 s);
the picker and the settings rows ask `fresh`. Files are read again only when the listing (folder,
names, sizes, times) changes.

## Loading

`textraster.load` adds the file with FR_PRIVATE (this process only, nothing installed) the first
time a style names it, then forgets every font made and every cached mask: a family asked for
before its file was loaded was matched to another face, and GDI keeps that match.

## `folder` imports config late

config imports fontstyles, fontstyles imports this. A top-level `from . import config` here
breaks `import spektr_audio.fontstyles` run first.

## `set_preview`

A font shown for a look before it is kept (googlefonts.py). `find` gives it for its style first;
`scan` never lists it, so the list and the limits stay the folder's.
