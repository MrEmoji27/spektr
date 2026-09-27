# `tools/build_catalog.py`

Notes moved out of the code (see [the index](../README.md)). Grouped by where they sit.

## `(module)`

Regenerate spektr_audio/catalog.py from the live mode registry.

The catalogue lets the picker, ``--list-modes``, loadouts and shuffle know
every mode's name, group and blurb without importing a single mode module —
which is what lets a mode's code load only when it is first used. Importing
all of them costs 659 ms and 12 MB at startup today.

Run it after adding, renaming or removing a mode:

    python tools/build_catalog.py

``tests/test_catalog.py`` fails if the file and the registry disagree, so a
forgotten run is caught rather than silently shipping a stale list.

## `rows`

*Line 59, above `import importlib`:*

Every module in the package, not just the ones the catalogue already
names: those are all ``load_all`` can reach, so a new mode module would
otherwise never make it into the catalogue that is the only way in.

*Line 68, above `return [`:*

A name still pending after every module has loaded is one the old
catalogue listed and no module registers any more: a removed mode. It
has to go, or the catalogue would offer a mode that cannot draw.
