# Lazy-load report

Load only what the current mode/setting needs, to cut RAM while capturing. Measured on the
desktop with `tracemalloc`, same steps before and after (Python 3.13, numpy 2.1.3): import
the Android bridge; `Engine(samplerate=48000)`; push audio and render Lyrics, Bars, Bootleg,
Chladni, TTY and Lyric Rain 120 frames each at 160x40; then run
`romantonative.guess_language` on made-up romanised Hindi lines. Android side verified by
reading the code paths and by `cd android && ./gradlew -q :app:assembleDebug` (compiles);
no tablet, so Kotlin numbers below are the brief's PSS split, not re-measured.

## Before / after (desktop `tracemalloc`, current blocks held unless said peak)

| Step | Before | After |
|---|---|---|
| After bridge import | 22.38 MB, peak 24.53 | 22.20 MB, peak 24.10 |
| After `Engine(samplerate=48000)` | 23.25 MB | 23.06 MB |
| After 6 modes x 120 frames @160x40 | 27.20 MB, peak 29.83 | 27.00 MB, peak 29.62 |
| After `guess_language` (returned `hi` both times) | **54.12 MB, peak 78.29 MB**, `_lexicon` currsize 12 | **28.34 MB, peak 56.76 MB**, `_lexicon` currsize 1 |

So after the guess Python holds 25.78 MB less (only the guessed language's word list, ~1.3 MB,
instead of all twelve, ~27 MB packed), and the peak during the guess is 21.53 MB lower.
Renders alone barely moved (27.20 -> 27.00 MB) because that path loads no word lists or art
fonts without a song on screen; the rest of the Python win is bounded growth (below) that
only shows over a session with real lyrics. Python engine was ~19 MB of the tablet's heap;
the other brief wins are Android-side: no more shadow masks (the ~28 MB of glow masks) and
no more dozens of held script typefaces after the font panel.

Accuracy note: the guess is unchanged in kind — same lists, same scoring, same winner
(the made-up Hindi lines still guess `hi`). No sampling was kept, so `tools/native_bench.py`
would read exactly as before (it needs the network; `tests/test_romantonative.py` covers the
guesses across all twelve languages plus English/none and passes).

Full suite: `python -m pytest -q --ignore=tests/test_shuffle.py --ignore=tests/test_theme_editor.py`
— 3672 passed, 52 skipped. (First run had one Textual pilot-timing failure in
`tests/test_user_fonts.py::test_pick_it_with_the_keys...` under full-suite load; it passes
alone and the immediate full re-run was all green — a flake, not caused by these changes.)

Android: `./gradlew -q :app:assembleDebug` compiles.

## Changes (one line each)

- Python: `guess_language` scores the twelve word lists one at a time, releasing each before
  the next, and keeps only the winner's list (new `release_lexicons()`); same scores.
- Python: `Engine.set_native_letters("off")` also calls `release_lexicons()`, so with convert
  off no word list stays held.
- Python: the bridge imports the scene-family module on first use (`_gpu_dots_fn`), not at start;
  `GPU_DOTS` became `GPU_DOT_NAMES` for the name check.
- Python: `fonts.load` bounded `maxsize=None -> 8` and `fonts.render` `1024 -> 128` (unbounded/
  oversized; evicted fonts re-read on demand).
- Python: `lyrics._SESSION_CACHE` capped at 32 entries, oldest dropped (was unbounded per song).
- Python: `lyrictext._normalise` `4096 -> 512` and `width` `8192 -> 2048` (keyed by lyric line
  text); per-character caches left as they are (small).
- Android: `LyricStage` glow no longer uses `Paint.setShadowLayer` (mask per glyph x size x
  radius, incl. the pop's per-frame radii); chorus glow is the same clip drawn once more with
  the paint stroked (`drawHalo`), the word pop is the word drawn again 1.06x bigger at low
  alpha. Sweep clipping untouched.
- Android: `EngineManager.pruneFaces()` drops every loaded script typeface except the chosen
  ones; `SpektrScreen` `Pickers` calls it whenever the sheet is not the font panel (i.e. on
  close).

Checked, no change needed: `HeroWordmark` (blur layers + breathing transition) is only composed
in `IdleView` (home); while capturing `CaptureView` replaces it, so it is disposed. GridView's
Compose halo blur and GridRenderer's glow FBOs only exist when glow is on, and ControlBar/panel
shadows only when bar/panel show. Mode modules were already lazy (`_LazyFn` + `ensure_loaded`),
FIGlet font files already lazy via `fonts.load` (only the cache was unbounded), and the kanji
table already loads on the first Japanese line.

## Tried and dropped

- Guessing from a small per-language sample instead of the full lists: dropped. Streaming the
  full lists already bounds what is held to ~1.3 MB and is exact; a sample would have needed
  `native_bench.py` validation (network) for answers that must stay byte-identical now.
- Keeping `setShadowLayer` but quantising its radius (the brief's "limit it" option): dropped.
  The masks exist per glyph x size whatever the radius; the double-draw removes the cache
  entirely.

## Where to look (risky changes, for review)

- `spektr_audio/romantonative.py` `guess_language` — streaming score loop; identical counts to
  the old nested loop (per-language predicate unchanged, `_lookup` still used) but
  `_lexicon.cache_clear()` between languages; two threads guessing at once may re-read a file
  each, never wrong scores.
- `spektr_audio/romantonative.py` `release_lexicons` — clears the winner too; called from
  `Engine.set_native_letters("off")` in `android/app/src/main/python/spektr_android.py`.
- `android/app/src/main/python/spektr_android.py` `_gpu_dots_fn` — first GPU-dots frame imports
  `spektr_audio.modes.scenes`; confirm Crosscurrent on the GPU view still draws numbers.
- `spektr_audio/fonts/__init__.py` `load`/`render` — with `maxsize=8`, the font picker's fit
  probe (`lyric_fonts` testing ~60 fonts) re-parses repeatedly; same answers, a little slower
  first open of the panel. Visual check: pick each grid font and see it draw.
- `spektr_audio/lyrics.py` `fetch` (`_SESSION_CACHE`) — the 33rd distinct song in a session
  evicts the first; replaying it re-fetches.
- `spektr_audio/lyrictext.py` `_normalise`/`width` — smaller caches recompute instead of
  hitting on long sessions; per-frame hits within one song are unaffected.
- `android/app/src/main/kotlin/dev/spektr/LyricStage.kt` `drawHalo`, `drawSwept`, `drawPop` —
  glow is now stroked/scaled double-draw instead of shadow; sweep clip/reach/restore untouched.
  Needs a tablet eye-check: halo should read as a glow and not as bold text, and the pop should
  not jitter the word. `StaticLayout` draw with `STROKE` style is the one assumption to verify
  on screen (if ignored, the glow is just fainter, never wrong text).
- `android/app/src/main/kotlin/dev/spektr/EngineManager.kt` `pruneFaces` — keeps
  `stageFonts.values` only; the hero face survives via its `FontFamily` until the song changes.
  Check: open the font panel, scroll through the script fonts, close it, change song language,
  confirm the home name and lyric text still draw.

## Reproducing the measurement

Steps are listed above; the script used runs the bridge with `sys.path` as the app has it
(`android/app/src/main/python` first, then the worktree root), renders each mode 120 frames
at 160x40, prints `tracemalloc.get_traced_memory()` after each step and
`_lexicon.cache_info()`. Run it before and after (after `android/scripts/sync-python.ps1` so
the shipped copy matches the tree). Accuracy spot-check: `guess_language` on the made-up
romanised Hindi lines returns `hi`, and `tests/test_romantonative.py` covers the other
languages.
