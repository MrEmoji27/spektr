# `site/`

Written for this folder, not moved out of code (see [the index](../README.md)). It covers
`site/index.html`, `site/fx/`, `site/build_engine.py` and `.github/workflows/pages.yml`.

The site is one page: <https://mremoji27.github.io/spektr/>. No framework, no build step for the
page itself. One HTML file, six small scripts, pictures.

## `build_engine.py`

Makes the two files the page cannot hold itself, into `site/py/` or the folder you name:

- `spektr.zip`: `spektr_audio` as it is in the tree, plus the Android bridge `spektr_android.py`
  at the root. Left out: `ui/` (Textual, no use in a browser), fonts, compiled helpers, the packed
  lyric tables. About 1.2 MB.
- `themes.json`: every built-in theme as background, text and eight ramp stops, so the swatches
  show before Python has loaded.

`site/py/` is ignored by git. The workflow makes it fresh each time, so the page always runs the
engine that is on `main`.

## The browser preview (`index.html`, first script)

It is the real engine. The page does not imitate spektr: Pyodide runs the same Python on
WebAssembly, and the page is a third frontend, next to the terminal and Android.

- `BOOT_PY` prepares Python. Browsers have no sound card module and no Textual, so both are stubbed
  before the import. `Analyser.start` is replaced: there are no threads here, so the page calls
  `_analyse_hops` itself after each push of samples.
- `Engine` from `spektr_android.py` does the rest. It already takes raw samples in and gives
  packed frames out, which is all a page needs. It runs at the browser's own sample rate, 32 bands.
- `SHOW` is the list of modes in the preview, seven of them. A name the engine does not know is
  dropped without a word, so a renamed mode disappears from the preview: change it here too.
- `ensureAudio` puts an audio worklet (`TAP`) on the sound. It posts interleaved stereo blocks;
  `flush` joins them and pushes them once a frame. Over two seconds of backlog is thrown away: late
  music is worse than missing music.
- `draw` reads the frame: a 12-byte header, then the codepoints (int32), then the palette indices
  (uint8). `glyph` draws braille, blocks and box lines as rectangles, so they meet at the cell
  edges whatever font the browser has.
- `loop` always analyses, but only draws while the preview is on screen or full screen.
- Four sources: `demoBeat` (made with oscillators, nothing to download), a shared tab or screen,
  the microphone, a file. Echo cancelling, noise removal and auto gain are asked to stay off: they
  are made for speech and they eat music.
- Mode and theme are kept in the browser's local storage. The sound goes nowhere. The page itself
  asks three other hosts for files: jsDelivr (Pyodide, numpy), PyPI (rich) and Google Fonts.

## The rest of the page (`index.html`, second script)

- The hero bars are made up until the preview runs. Then they follow the preview's bands.
- `names` is the ticker and `meters` holds the counts. Both are typed by hand. So are the counts in
  the boot text, the headings and the description at the top. Change them with the README.
- The keys on the page are the app's own keys: `m`, `t`, `s`, `[`, `]`, `f`. `n` is the dark
  switch, `x` stops the preview.
- `og:image` is a full address. A link preview does not resolve a relative one.

## `fx/`

Each file is one effect, hooks onto the page by itself, and can be taken out by deleting its
`<script>` line.

| File | What it does |
|---|---|
| `dotreveal.js` | windows come in through a grid of growing dots |
| `rift.js` | the dark switch tears the page along a jagged line |
| `mosh.js` | the hero bars smear from one look to the next |
| `dither.js` | the tablet pictures as a dot panel, the real picture under the pointer |
| `asciilogo.js` | the logo in the footer, cut into characters |
| `crt.js` | the preview's screen as a tube, `g` switches it |

`dither.js` uses big round dots and draws the unlit ones too. Two-pixel squares were tried: too
fine, the picture read as noise and not as a panel.

The ones that move look at `prefers-reduced-motion` and stay still when it is set.

## `pages.yml`

Runs on a push to `main` that touches `site/`, `spektr_audio/` or the Android bridge, or by hand.
It copies the page and the pictures it names, builds `py/`, and hands the folder to GitHub Pages.
The pictures are listed one by one: a new one must be added there or it is a 404.
