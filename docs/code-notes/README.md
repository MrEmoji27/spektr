# Code notes

spektr's source used to carry long comments and docstrings. It was built in
debugging sessions with AI, where those comments served as in-depth, compact
descriptions of what each part does and why. They were moved here in 0.6.5 so
the code stays lean; each function keeps a one-line docstring.

One page per source file, grouped by function or class. Line numbers are
where the note sat when it was moved.

| Source file | Note lines |
|---|---|
| [`android/app/src/main/python/spektr_android.py`](android/app/src/main/python/spektr_android.md) | 311 |
| [`packaging/entry.py`](packaging/entry.md) | 12 |
| [`packaging/make_icon.py`](packaging/make_icon.md) | 48 |
| [`spektr/__init__.py`](spektr/__init__.md) | 7 |
| [`spektr/api.py`](spektr/api.md) | 33 |
| [`spektr/app.py`](spektr/app.md) | 10 |
| [`spektr/audio/accent.py`](spektr/audio/accent.md) | 48 |
| [`spektr/audio/analysis.py`](spektr/audio/analysis.md) | 944 |
| [`spektr/audio/bars.py`](spektr/audio/bars.md) | 150 |
| [`spektr/audio/capture.py`](spektr/audio/capture.md) | 266 |
| [`spektr/audio/chroma.py`](spektr/audio/chroma.md) | 40 |
| [`spektr/audio/drums.py`](spektr/audio/drums.md) | 70 |
| [`spektr/audio/key.py`](spektr/audio/key.md) | 125 |
| [`spektr/audio/rates.py`](spektr/audio/rates.md) | 19 |
| [`spektr/audio/sections.py`](spektr/audio/sections.md) | 102 |
| [`spektr/bluenoise.py`](spektr/bluenoise.md) | 40 |
| [`spektr/catalog.py`](spektr/catalog.md) | 9 |
| [`spektr/cli.py`](spektr/cli.md) | 51 |
| [`spektr/config.py`](spektr/config.md) | 174 |
| [`spektr/dissolve.py`](spektr/dissolve.md) | 405 |
| [`spektr/loadouts.py`](spektr/loadouts.md) | 29 |
| [`spektr/modes/__init__.py`](spektr/modes/__init__.md) | 243 |
| [`spektr/modes/_shared.py`](spektr/modes/_shared.md) | 104 |
| [`spektr/modes/cosmos.py`](spektr/modes/cosmos.md) | 604 |
| [`spektr/modes/field_chladni.py`](spektr/modes/field_chladni.md) | 313 |
| [`spektr/modes/field_dither.py`](spektr/modes/field_dither.md) | 136 |
| [`spektr/modes/field_hearts.py`](spektr/modes/field_hearts.md) | 392 |
| [`spektr/modes/field_kaleidoscope.py`](spektr/modes/field_kaleidoscope.md) | 427 |
| [`spektr/modes/field_meters.py`](spektr/modes/field_meters.md) | 30 |
| [`spektr/modes/field_spectral.py`](spektr/modes/field_spectral.md) | 80 |
| [`spektr/modes/fields.py`](spektr/modes/fields.md) | 5 |
| [`spektr/modes/halftone.py`](spektr/modes/halftone.md) | 491 |
| [`spektr/modes/jp.py`](spektr/modes/jp.md) | 348 |
| [`spektr/modes/jp_music.py`](spektr/modes/jp_music.md) | 149 |
| [`spektr/modes/lofi.py`](spektr/modes/lofi.md) | 282 |
| [`spektr/modes/maelstrom.py`](spektr/modes/maelstrom.md) | 100 |
| [`spektr/modes/particles.py`](spektr/modes/particles.md) | 770 |
| [`spektr/modes/scenes.py`](spektr/modes/scenes.md) | 479 |
| [`spektr/modes/scope.py`](spektr/modes/scope.md) | 177 |
| [`spektr/modes/spectrum.py`](spektr/modes/spectrum.md) | 26 |
| [`spektr/modes/terrain.py`](spektr/modes/terrain.md) | 101 |
| [`spektr/modes/wild.py`](spektr/modes/wild.md) | 98 |
| [`spektr/motion.py`](spektr/motion.md) | 81 |
| [`spektr/platform/display.py`](spektr/platform/display.md) | 43 |
| [`spektr/platform/linux.py`](spektr/platform/linux.md) | 11 |
| [`spektr/platform/macos.py`](spektr/platform/macos.md) | 12 |
| [`spektr/platform/nowplaying.py`](spektr/platform/nowplaying.md) | 28 |
| [`spektr/platform/windows.py`](spektr/platform/windows.md) | 11 |
| [`spektr/plugins.py`](spektr/plugins.md) | 51 |
| [`spektr/render/__init__.py`](spektr/render/__init__.md) | 4 |
| [`spektr/render/direct.py`](spektr/render/direct.md) | 63 |
| [`spektr/render/palette.py`](spektr/render/palette.md) | 321 |
| [`spektr/render/render.py`](spektr/render/render.md) | 505 |
| [`spektr/ui/app.py`](spektr/ui/app.md) | 323 |
| [`spektr/ui/pickers.py`](spektr/ui/pickers.md) | 199 |
| [`spektr/ui/settings.py`](spektr/ui/settings.md) | 42 |
| [`spektr/ui/warm.py`](spektr/ui/warm.md) | 42 |
| [`spektr/ui/widget.py`](spektr/ui/widget.md) | 446 |
| [`spektr/visualizer.py`](spektr/visualizer.md) | 9 |
| [`tools/build_catalog.py`](tools/build_catalog.md) | 19 |
