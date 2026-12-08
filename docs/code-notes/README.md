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
| [`spektr_audio/__init__.py`](spektr_audio/__init__.md) | 7 |
| [`spektr_audio/api.py`](spektr_audio/api.md) | 33 |
| [`spektr_audio/app.py`](spektr_audio/app.md) | 10 |
| [`spektr_audio/audio/accent.py`](spektr_audio/audio/accent.md) | 48 |
| [`spektr_audio/audio/analysis.py`](spektr_audio/audio/analysis.md) | 949 |
| [`spektr_audio/audio/bars.py`](spektr_audio/audio/bars.md) | 150 |
| [`spektr_audio/audio/capture.py`](spektr_audio/audio/capture.md) | 271 |
| [`spektr_audio/audio/chroma.py`](spektr_audio/audio/chroma.md) | 40 |
| [`spektr_audio/audio/drums.py`](spektr_audio/audio/drums.md) | 70 |
| [`spektr_audio/audio/key.py`](spektr_audio/audio/key.md) | 125 |
| [`spektr_audio/audio/rates.py`](spektr_audio/audio/rates.md) | 19 |
| [`spektr_audio/audio/sections.py`](spektr_audio/audio/sections.md) | 102 |
| [`spektr_audio/bluenoise.py`](spektr_audio/bluenoise.md) | 40 |
| [`spektr_audio/catalog.py`](spektr_audio/catalog.md) | 9 |
| [`spektr_audio/cli.py`](spektr_audio/cli.md) | 94 |
| [`spektr_audio/config.py`](spektr_audio/config.md) | 185 |
| [`spektr_audio/devanagari.py`](spektr_audio/devanagari.md) | new |
| [`spektr_audio/romantonative.py`](spektr_audio/romantonative.md) | new |
| [`spektr_audio/kanji.py`](spektr_audio/kanji.md) | new |
| [`spektr_audio/dissolve.py`](spektr_audio/dissolve.md) | 415 |
| [`spektr_audio/loadouts.py`](spektr_audio/loadouts.md) | 29 |
| [`spektr_audio/lyrics.py`](spektr_audio/lyrics.md) | new |
| [`spektr_audio/modes/__init__.py`](spektr_audio/modes/__init__.md) | 243 |
| [`spektr_audio/modes/_shared.py`](spektr_audio/modes/_shared.md) | 104 |
| [`spektr_audio/modes/cosmos.py`](spektr_audio/modes/cosmos.md) | 604 |
| [`spektr_audio/modes/field_chladni.py`](spektr_audio/modes/field_chladni.md) | 313 |
| [`spektr_audio/modes/field_dither.py`](spektr_audio/modes/field_dither.md) | 136 |
| [`spektr_audio/modes/field_hearts.py`](spektr_audio/modes/field_hearts.md) | 392 |
| [`spektr_audio/modes/field_kaleidoscope.py`](spektr_audio/modes/field_kaleidoscope.md) | 427 |
| [`spektr_audio/modes/field_meters.py`](spektr_audio/modes/field_meters.md) | 30 |
| [`spektr_audio/modes/field_spectral.py`](spektr_audio/modes/field_spectral.md) | 80 |
| [`spektr_audio/modes/fields.py`](spektr_audio/modes/fields.md) | 5 |
| [`spektr_audio/modes/halftone.py`](spektr_audio/modes/halftone.md) | 491 |
| [`spektr_audio/modes/jp.py`](spektr_audio/modes/jp.md) | 348 |
| [`spektr_audio/modes/jp_music.py`](spektr_audio/modes/jp_music.md) | 149 |
| [`spektr_audio/modes/lyrics.py`](spektr_audio/modes/lyrics.md) | new |
| [`spektr_audio/modes/lofi.py`](spektr_audio/modes/lofi.md) | 282 |
| [`android/app/src/main/kotlin/dev/spektr/MaelstromGpu.kt`](android/app/src/main/kotlin/dev/spektr/MaelstromGpu.md) | new |
| [`spektr_audio/modes/maelstrom.py`](spektr_audio/modes/maelstrom.md) | 100 |
| [`spektr_audio/modes/particles.py`](spektr_audio/modes/particles.md) | 770 |
| [`spektr_audio/modes/scenes.py`](spektr_audio/modes/scenes.md) | 479 |
| [`spektr_audio/modes/scope.py`](spektr_audio/modes/scope.md) | 177 |
| [`spektr_audio/modes/gonio_beat.py`](spektr_audio/modes/gonio_beat.md) | new |
| [`spektr_audio/modes/spectrum.py`](spektr_audio/modes/spectrum.md) | 26 |
| [`spektr_audio/modes/terrain.py`](spektr_audio/modes/terrain.md) | 101 |
| [`spektr_audio/modes/tetris.py`](spektr_audio/modes/tetris.md) | 40 |
| [`spektr_audio/modes/wild.py`](spektr_audio/modes/wild.md) | 98 |
| [`spektr_audio/motion.py`](spektr_audio/motion.md) | 81 |
| [`spektr_audio/platform/display.py`](spektr_audio/platform/display.md) | 43 |
| [`spektr_audio/platform/linux.py`](spektr_audio/platform/linux.md) | 11 |
| [`spektr_audio/platform/macos.py`](spektr_audio/platform/macos.md) | 12 |
| [`spektr_audio/platform/nowplaying.py`](spektr_audio/platform/nowplaying.md) | 28 |
| [`spektr_audio/platform/power.py`](spektr_audio/platform/power.md) | 40 |
| [`spektr_audio/platform/windows.py`](spektr_audio/platform/windows.md) | 11 |
| [`spektr_audio/plugins.py`](spektr_audio/plugins.md) | 59 |
| [`spektr_audio/render/__init__.py`](spektr_audio/render/__init__.md) | 4 |
| [`spektr_audio/render/direct.py`](spektr_audio/render/direct.md) | 63 |
| [`spektr_audio/render/palette.py`](spektr_audio/render/palette.md) | 331 |
| [`spektr_audio/render/render.py`](spektr_audio/render/render.md) | 505 |
| [`spektr_audio/ui/app.py`](spektr_audio/ui/app.md) | 321 |
| [`spektr_audio/ui/pickers.py`](spektr_audio/ui/pickers.md) | 219 |
| [`spektr_audio/ui/settings.py`](spektr_audio/ui/settings.md) | 42 |
| [`spektr_audio/ui/governor.py`](spektr_audio/ui/governor.md) | 45 |
| [`spektr_audio/ui/warm.py`](spektr_audio/ui/warm.md) | 42 |
| [`spektr_audio/ui/widget.py`](spektr_audio/ui/widget.md) | 446 |
| [`spektr_audio/visualizer.py`](spektr_audio/visualizer.md) | 9 |
| `tools/analyser_equivalence.py` | `tools/analyser_equivalence.md` | new |
| [`tools/build_catalog.py`](tools/build_catalog.md) | 19 |
| [`tools/build_google_fonts.py`](tools/build_google_fonts.md) | new |
| [`tools/readme_table.py`](tools/readme_table.md) | new |
| [`tools/realmusic/__init__.py`](tools/realmusic/__init__.md) | 5 |
| [`tools/realmusic/clock.py`](tools/realmusic/clock.md) | 7 |
| [`tools/realmusic/datasets.py`](tools/realmusic/datasets.md) | 2 |
| [`tools/realmusic/import_dataset.py`](tools/realmusic/import_dataset.md) | 8 |
| [`tools/realmusic/metrics.py`](tools/realmusic/metrics.md) | 4 |
| [`tools/realmusic/record.py`](tools/realmusic/record.md) | 10 |
| [`tools/realmusic/replay.py`](tools/realmusic/replay.md) | 5 |
| [`tools/realmusic/review.py`](tools/realmusic/review.md) | 3 |
| [`tools/realmusic/run.py`](tools/realmusic/run.md) | 4 |
| [`tools/realmusic/score.py`](tools/realmusic/score.md) | 5 |
| [`tools/realmusic/taps.py`](tools/realmusic/taps.md) | 5 |
| [`spektr_audio/render/_runs.c`](spektr_audio/render/_runs.md) (and `setup.py`) | new |
| [`spektr_audio/render/_sixel.c`](spektr_audio/render/_sixel.md) | new |
| [`spektr_audio/modes/ascii_orb.py`](spektr_audio/modes/ascii_orb.md) | new |
| [`spektr_audio/render/_dots.c`](spektr_audio/render/_dots.md) | new |
| [`spektr_audio/termguard.py`](spektr_audio/termguard.md) | new |
| [`tools/term_stress.py`](tools/term_stress.md) | new |
| [`spektr_audio/ui/barcue.py`](spektr_audio/ui/barcue.md) | new |
| [`spektr_audio/audio/tempo.py`](spektr_audio/audio/tempo.md) | new |
| [`spektr_audio/audio/hits.py`](spektr_audio/audio/hits.md) | new |
| [`spektr_audio/react.py`](spektr_audio/react.md) | new |
| [`spektr_audio/termcaps.py`](spektr_audio/termcaps.md) | new |
| [`spektr_audio/termenv.py`](spektr_audio/termenv.md) | new |
| [`spektr_audio/render/sixel.py`](spektr_audio/render/sixel.md) | new |
| [`tools/acid_bench.py`](tools/acid_bench.md) | new |
| [`spektr_audio/doctor.py`](spektr_audio/doctor.md) | new |
| [`spektr_audio/presets.py`](spektr_audio/presets.md) | new |
| [`spektr_audio/ui/welcome.py`](spektr_audio/ui/welcome.md) | new |
| [`spektr_audio/ui/banner.py`](spektr_audio/ui/banner.md) | new |
| [`spektr_audio/modes/tetris_wide.py`](spektr_audio/modes/tetris_wide.md) | new |
| [`spektr_audio/lyrictext.py`](spektr_audio/lyrictext.md) | new |
| [`spektr_audio/indic.py`](spektr_audio/indic.md) | new |
| [`spektr_audio/romanise.py`](spektr_audio/romanise.md) | new |
| [`spektr_audio/rtl.py`](spektr_audio/rtl.md) | new |
| [`spektr_audio/modes/lyric_line.py`](spektr_audio/modes/lyric_line.md) | new |
| [`spektr_audio/modes/lyric_rain.py`](spektr_audio/modes/lyric_rain.md) | new |
| [`spektr_audio/modes/lyric_gonio.py`](spektr_audio/modes/lyric_gonio.md) | new |
| [`spektr_audio/modes/bootleg.py`](spektr_audio/modes/bootleg.md) | new |
| [`spektr_audio/modes/tty.py`](spektr_audio/modes/tty.md) | new |
| [`spektr_audio/fonts/__init__.py`](spektr_audio/fonts/__init__.md) | new |
| [`spektr_audio/modes/led_wall.py`](spektr_audio/modes/led_wall.md) | new |
| [`android/app/src/main/kotlin/dev/spektr/BoxArt.kt`](android/app/src/main/kotlin/dev/spektr/BoxArt.md) | new |
| [`android/app/src/main/kotlin/dev/spektr/CaptureController.kt`](android/app/src/main/kotlin/dev/spektr/CaptureController.md) | new |
| [`android/app/src/main/kotlin/dev/spektr/CaptureService.kt`](android/app/src/main/kotlin/dev/spektr/CaptureService.md) | new |
| [`android/app/src/main/kotlin/dev/spektr/CrashReports.kt`](android/app/src/main/kotlin/dev/spektr/CrashReports.md) | new |
| [`android/app/src/main/kotlin/dev/spektr/EngineManager.kt`](android/app/src/main/kotlin/dev/spektr/EngineManager.md) | new |
| [`android/app/src/main/kotlin/dev/spektr/FrameBuf.kt`](android/app/src/main/kotlin/dev/spektr/FrameBuf.md) | new |
| [`android/app/src/main/kotlin/dev/spektr/GoogleFonts.kt`](android/app/src/main/kotlin/dev/spektr/GoogleFonts.md) | new |
| [`android/app/src/main/kotlin/dev/spektr/GridRenderer.kt`](android/app/src/main/kotlin/dev/spektr/GridRenderer.md) | new |
| [`android/app/src/main/kotlin/dev/spektr/HeroPulse.kt`](android/app/src/main/kotlin/dev/spektr/HeroPulse.md) | new |
| [`android/app/src/main/kotlin/dev/spektr/LyricOverlay.kt`](android/app/src/main/kotlin/dev/spektr/LyricOverlay.md) | new |
| [`android/app/src/main/kotlin/dev/spektr/LyricStage.kt`](android/app/src/main/kotlin/dev/spektr/LyricStage.md) | new |
| [`android/app/src/main/kotlin/dev/spektr/MainActivity.kt`](android/app/src/main/kotlin/dev/spektr/MainActivity.md) | new |
| [`android/app/src/main/kotlin/dev/spektr/NowPlaying.kt`](android/app/src/main/kotlin/dev/spektr/NowPlaying.md) | new |
| [`android/app/src/main/kotlin/dev/spektr/PyEngine.kt`](android/app/src/main/kotlin/dev/spektr/PyEngine.md) | new |
| [`android/app/src/main/kotlin/dev/spektr/SceneRenderer.kt`](android/app/src/main/kotlin/dev/spektr/SceneRenderer.md) | new |
| [`android/app/src/main/kotlin/dev/spektr/ShellUi.kt`](android/app/src/main/kotlin/dev/spektr/ShellUi.md) | new |
| [`android/app/src/main/kotlin/dev/spektr/SpektrApp.kt`](android/app/src/main/kotlin/dev/spektr/SpektrApp.md) | new |
| [`android/app/src/main/kotlin/dev/spektr/SpektrScreen.kt`](android/app/src/main/kotlin/dev/spektr/SpektrScreen.md) | new |
| [`android/app/src/main/kotlin/dev/spektr/StartScreen.kt`](android/app/src/main/kotlin/dev/spektr/StartScreen.md) | new |
| [`android/app/src/main/kotlin/dev/spektr/ThemeEditor.kt`](android/app/src/main/kotlin/dev/spektr/ThemeEditor.md) | new |
| [`spektr_audio/googlefonts.py`](spektr_audio/googlefonts.md) | new |
