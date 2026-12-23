# `spektr_audio/plugins.py`

Notes moved out of the code (see [the index](../README.md)). Grouped by where they sit.

## `(module)`

Plugin discovery, trust, and loading.

A plugin is a Python file (or a directory with ``__init__.py``) in
``~/.config/spektr/plugins/`` that calls :func:`spektr_audio.api.mode`. That is the
whole contract — the same decorator the built-in modes use.

**On sandboxing, plainly.** These are Python files and they run with your
privileges. There is no VM to isolate them the way cliamp isolates Lua, and
pretending otherwise in Python is security theatre: ``import`` is ``import``.
So instead of a fake sandbox, spektr makes the trust decision explicit and
visible. A plugin does not run until you have approved its exact contents, the
approval records a SHA-256, and any edit invalidates it. You are trusting the
author, and spektr makes sure you know that you are.

What *is* contained is failure. A plugin that raises gets quarantined rather
than taking the app down, and one that renders too slowly has its previous
frame reused rather than stuttering the whole UI.

*Line 33, above `FAILURE_LIMIT = 3`:*

How many consecutive exceptions before a mode is disabled for the session.

## `plugins_dir`

*Line 40, above `root = config_dir if config_dir is not None else palette.config_dir()`:*

resolved through the module rather than a bound name, so the config root
can be redirected (tests, and eventually a --config-dir flag) — and the
root itself can be handed in directly by a caller that knows it

## `(module)`

*Line 67, end of block:*

── hashing ──────────────────────────────────────────────────────────────────

## `_digest`

SHA-256 over the plugin's source, plus a line count for the prompt.

A directory hashes every ``.py`` it contains, sorted, with the relative
path mixed in — so adding, renaming or removing a file changes the digest
just as editing one does.

## `(module)`

*Line 94, end of block:*

── trust store ──────────────────────────────────────────────────────────────

## `write_trust`

*Line 115, on `pass`:*

windows, or a filesystem without unix modes

## `trust`

Approve a plugin's current contents. Returns ``(ok, message)``.

## `(module)`

*Line 157, end of block:*

── discovery ────────────────────────────────────────────────────────────────

*Line 206, end of block:*

── loading ──────────────────────────────────────────────────────────────────

## `_alias_legacy_package_name`

Point the package's old name at this one, for plugins.

Up to and including 0.6.0 this package was named ``spektr``; it became
``spektr_audio`` because PyPI already has an unrelated ``spektr``. Plugins
written for 0.6.0 and earlier open with ``from spektr.api import mode``,
which would otherwise fail and leave the plugin loaded but registered no
modes. Aliasing the old names right before a plugin file runs lets those
plugins keep working without renaming anything the plugin itself sees.

## `_load_one`

*Line 262, above `registry.unregister_plugin(p.name)`:*

never leave a half-registered plugin in the mode list

## `load_all`

Load every trusted plugin. Safe to call once at startup.

## `(module)`

*Line 292, end of block:*

── quarantine ───────────────────────────────────────────────────────────────

## `Quarantine`

Tracks misbehaving modes so one bad plugin can't ruin the session.

A mode that raises is retried a couple of times — a transient failure at an
awkward terminal size shouldn't be a death sentence — and then disabled,
with the traceback kept so ``spektr plugins doctor`` can show it.

## `(module)`

*Line 335, end of block:*

── output validation ────────────────────────────────────────────────────────

## `validate`

Check and coerce what a plugin returned.

Built-in modes skip this — they're covered by the test suite. Plugins get
it because the alternative is a shape mismatch surfacing as a crash deep
inside the strip builder, where the traceback says nothing useful about
which plugin caused it.

*Line 366, above `a = np.where(`:*

Codepoints in the UTF-16 surrogate range are not decodable, and
neither is anything past U+10FFFF. Substitute rather than clamp:
clamping a surrogate to 0xD7FF would silently draw an unrelated
Hangul glyph, where U+FFFD visibly says "this cell is wrong".

## What a plugin may not do to the start

`_load_one` runs before the first frame, so whatever gets out of it stops spektr from starting. `SystemExit`
is no `Exception`, and a script ending in `sys.exit(main())` raises it on import. `SPEKTR_API` is read as a
number, and a word or a list there raised outside the `try`. Both are the plugin's error now, reported as any
other. `KeyboardInterrupt` still gets out: that is the person, not the plugin.
