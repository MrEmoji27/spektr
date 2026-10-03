# `spektr_audio/loadouts.py`

Notes moved out of the code (see [the index](../README.md)). Grouped by where they sit.

## `(module)`

Named sets of modes, saved next to config.json.

This replaces ``presets.py``, which stored named snapshots of mode + theme +
fps + bands + sensitivity + gate. Those were four kinds of thing in one file
and three of them were already settings you could see and change in the
panel, so recalling one moved things you had not asked it to move. A loadout
is one kind of thing: a name and the modes it offers. Everything about the
look stays where it is when you load one.

An old ``presets.json`` is left alone rather than migrated or deleted — the
entries carry a single ``mode``, not a set, so there is nothing in one that
answers "which modes should be offered", and silently inventing a one-mode
loadout out of each would be worse than ignoring them.

Same guarded shape as :mod:`spektr_audio.config`: a missing file, broken JSON or a
malformed entry all end at "no loadouts", never at a crash, because a file
you can hand-edit is exactly as disposable as the config beside it.

## `load`

Read the loadouts file, dropping anything malformed rather than failing.

Every entry is normalised the way :meth:`config.Settings.clamp` normalises
the active loadout — strings only, order kept, duplicates collapsed — so
the rest of the app can treat a loaded name as a clean list without
checking it again. An entry that survives that as empty is dropped: an
empty loadout means "no restriction", and a *named* one meaning that is
a trap rather than a feature.

``config_dir`` overrides where the file lives; None means the platform
default from :func:`palette.config_dir`.

## `save`

*Line 74, on `pass`:*

a read-only home should never take the visualiser down

## Safe writes (2026-10-03)

`load` reads through `config.read_json` (BOM-tolerant). `save` keeps an unreadable file aside
(`config.keep_unreadable`) before writing, and writes through `config.write_json`, all or
nothing. See `config.md`, "The file is never rewritten behind your back".
