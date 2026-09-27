# `spektr_audio/api.py`

Notes moved out of the code (see [the index](../README.md)). Grouped by where they sit.

## `(module)`

The stable surface for plugin authors.

Everything a visualiser plugin needs is re-exported here, and nothing else is
promised. Import from ``spektr_audio.api`` and the internals stay free to move::

    from spektr_audio.api import mode, pack_braille, cell_max

Importing from ``spektr_audio.modes`` or ``spektr_audio.render`` directly will usually work
and may break on any release.

A mode is a function taking a :class:`Ctx` and returning two ``(h, w)`` int
arrays: Unicode codepoints, and indices into the active palette ramp
(``0..RAMP_STEPS-1``, cool to hot). Optionally a third array of background
ramp indices, for modes that colour whole cells.

    @mode("Heartbeat", blurb="pulses on the kick")
    def heartbeat(ctx):
        level = ctx.range(0.0, 0.15)
        codes = np.full((ctx.h, ctx.w), ord("*"), dtype=np.int32)
        cidx = np.full((ctx.h, ctx.w), ctx.palette.index(level), dtype=np.int32)
        return codes, cidx

See ``docs/plugins.md`` for the longer version.

*Line 28, above `API_VERSION = 1`:*

Bumped when anything below changes incompatibly. A plugin may declare
``SPEKTR_API = 1`` at module level; the loader refuses to run it if the
major version no longer matches, rather than letting it fail obscurely.

*Line 66, above `"mode",`:*

registration

*Line 71, above `"Palette",`:*

palette

*Line 74, above `"pack_braille",`:*

dot-grid primitives

*Line 81, above `"pack_octant",`:*

octant cells — dot-grid resolution with two colours a cell

*Line 86, above `"blocks_from_levels",`:*

block characters

*Line 92, above `"resample_bands",`:*

band layout

*Line 97, above `"polar_grid",`:*

polar layout, for modes drawn about a centre
