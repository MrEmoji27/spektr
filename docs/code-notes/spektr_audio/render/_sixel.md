# `spektr_audio/render/_sixel.c`

Notes for the second optional C extension (see [the index](../../README.md)).
Build, switches and Android rules are the same as
[`_runs.c`](_runs.md); this page says only what differs.

## Why it exists

Pixels at double detail (`render/sixel.py`) send one sixel image a frame. The
numpy encoder made it in about 32 ms for a dense frame (Scatter, 190x50,
double detail): two frames of budget gone before the terminal sees a byte. The
work is band by band, colour by colour, run by run. That is a loop. Loops
belong in C.

## What it does

`encode(codes, cidx, y0, y1, x0, x1, h, w)` returns the image body as bytes,
from the first band to the last `-`. Python still does the header, the colour
registers and the geometry: `sixel._spans` gives the pixel span of every dot
row and column, so the mapping from dots to pixels lives in one place.

Per band of six pixel rows: every lit dot reaching into the band ORs its bits
into its colour's byte row over its pixel columns. Then each colour present,
lowest register first, is written as `#n` with its bytes run-length coded
(`!n` past three), up to its last non-empty column. `$` between colours, `-`
after the band.

Measured 2026-11-07: 3.5 ms for that dense frame, 3-9x faster than numpy
across the modes. Byte-identical: `tests/test_sixel.py` holds the C output to
the numpy one.

## Fallback and build

- Not built: `sixel.image` uses `image_numpy`, unchanged output.
- `setup.py` lists it with `optional=True`, next to `_runs`.
- Build it with `pip install -e . --no-deps`. Bare `python setup.py build_ext`
  fails: `pyproject.toml` uses a PEP 639 license string, which needs
  setuptools 77, and the global Python has 70. pip builds in an isolated
  environment with the new one, so the normal build is fine.
- PyInstaller: hidden import in `packaging/spektr.spec`, or the frozen build
  silently uses numpy.
- Android never gets it: the sync script strips `*.c` and `*.pyd`.

## A colour's empty lead in one run (2026-11-24)

Each colour kept its last lit column, and its scan of a band started at column 0. A colour seen
only at the right walked the whole band. Now it keeps its first lit column too: the empty lead
is one run, and runs of empty bytes are skipped eight at a time. Same bytes (`tests/test_sixel.py`;
also checked against the old encoder on every frame of six modes). At 380x100: Scatter 6.33 ->
4.83 ms, Flame 6.32 -> 4.77, Radial 6.88 -> 3.80, Pulse 2.17 -> 1.23, Orbit 1.58 -> 0.91.
