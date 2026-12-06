# `spektr_audio/ui/banner.py`

Notes for the pop-up banners (see [the index](../../README.md)). Added 2026-10-02.
Rebuilt 2026-10-03: spektr draws its own banners now, in the theme, playing the mode.

## Why

Banners were Textual toasts. They wore Textual's colours, not the theme's, sat
still, and looked the same over Bars as over Plasma. The user asked twice for
banners that move and match what is on screen. A toast cannot do that: its look
is CSS variables from Textual's theme, and spektr's themes are its own palettes.
So spektr draws them itself.

## The way in

`Spektr.notify` (`ui/app.py`) overrides Textual's. Every notice in the app, the
one-line flashes (`mode — Bars`, `sensitivity ×1.20`) and the structured ones from
`show()`, goes through it. It posts a `Notice` message, which is safe from any
thread, as Textual's own `notify` is. `on_notice` hands it to the `BannerRack`,
mounted on the screen in `on_mount`; a notice that comes before the rack exists
waits in `_early_notices`. Tests that replace `app.notify` with a stub still work:
nothing else calls the rack.

## The card (`Banner`)

From the top down:

1. **The mini view.** `MINI_ROWS` (3) rows of the real mode, drawn at the banner's
   width in the current theme, from the live audio: a tiny copy of what is behind it.
   It comes from `AudioVisualizer.mini_frame(w, h)` as Textual strips, which the card
   turns into Rich text. A mode that cannot draw that small, or the blank mode, gets
   **the strip** instead: one row that plays the mode's family, seeded per banner (see
   Motion). `strip(group, width, bands, wave, energy, pulse, t)` picks by the mode's group (`FAMILY`): bars of eighth blocks
   for the spectrum family, a braille trace of the wave for scopes, sparks whose
   number follows the loudness for particles and cosmos, a moving shade field for
   fields and lofi, dashes running at the music's speed for scenes, a flickering
   zigzag for wild, notes on the beat for the lyric modes, a plain line for the
   rest. Each cell has a brightness, which goes through the theme's ramp
   (`palette.hexes[palette.index(level)]`). The data comes from
   `AudioVisualizer.banner_feed()`: the mode's group, the smoothed bands, the wave,
   the mean level, a beat pulse (`(1 - beat_phase)²` when there is a tempo), and
   the palette.
2. **The title**, if there is one, with a mark for the kind (`● ▲ ■`), bold, in
   the edge colour, and the mode and theme names (`Bars · gruvbox`) dim at the right. A notice with no title puts the mark in front of its text.
3. **The text**, in Rich markup (`[b]`, `[dim]`; `_body` falls back to plain text
   if the markup is broken). `rows()` and `compose()` lay out the structured ones
   as before: a tag column with the text hanging under it, then a dim rule and a hint.
4. **The clock.** A bar, `━` for the time left and `─` for the time gone.

## Colours (`colours`)

All from the theme, worked out again whenever the theme changes, so a theme
switch repaints a banner already on screen. Paper is the theme's background
lifted 9% toward its text colour. Ink is the theme's text colour, pushed toward
black or white until it reads at 4.5:1 on the paper (four light themes need it).
The edge is the theme's accent; a warning leans 60% toward amber, an error 60%
from the theme's hot colour toward red; then it is pushed toward the text colour
until it reads at 3:1. A test checks every built-in theme.

## Time

`life_for`: 4 s for information, 6 s for a warning, 10 s for an error. A caller may
ask for longer (the startup check asks 12, the now-playing warning 14) but not
shorter: nothing goes in under 3 s (`QUICK_S`), and a warning or error never under
its kind's time. Long text gets a second more for every 40 characters past 160.
Hovering holds the clock. A click sends the banner away.

## Motion, and why no two look alike

A banner never moves sideways and never fades (since 2026-11-14). It sits in its place from
the first frame and unfolds upward from its bottom edge: two rows, then more, then all
(`arrive_at`, `max-height`). Each kind at its own pace (`ENTRANCE`): information eases open
(0.28 s, `out_cubic`), a warning takes longer and lands hard (0.45 s, `out_back`, clamped), an
error snaps open (0.18 s, `out_expo`) and then its edge blinks bright for 0.45 s (`blink_at`).
It leaves by folding down to its edge over 0.22 s (`leave_at`), then it is gone.

Why: pixels. The old banner slid in from the right and faded. A slide gives cells back to the
picture every step, and Textual paints those cells as text over the sixel image. A fade blends
to the background colour, not to the picture under it, so over pixels it was a dark box. Unfolding
only ever covers cells on the way in. On the way out it gives back one row at a time, and the
widget sends the picture again at once (`note_textual_paint` clears the sixel rate limit).
The text types itself in over 0.35 s
(`reveal`): untyped characters are blanks, newlines kept, so the banner's height never
jumps while it types. The edge brightens with the beat in four steps.

Every banner gets a `seed` from a CRC of its title and text (stable, unlike `hash`).
The strip uses it for its phase and its sparks, and a banner with an odd seed is
mirrored, so two banners over the same mode never draw the same row. A notice that
replaces another of its kind flashes the strip (`FLASH_S`) and types again.

The motion is driven by hand: a 60 fps timer (`_move`) that runs only while a banner
is arriving, shaking or leaving, and stops when it holds still. Textual's own
`styles.animate` cannot do it: its scalar animation ends the moment the eased factor
reaches 1, so an overshooting easing snaps straight to the end, and it wants a
`ScalarOffset` at both ends. The card itself redraws 20 times a second (`FPS`) while it
is up, so the strip moves with the music.

## The rack (`BannerRack`)

Docked at the bottom, aligned right, one row above the footer, on Textual's
`_toastrack` layer, so it sits over the panels too. It is `visibility: hidden` and
each banner `visible`, the way Textual's own rack does it, so the empty part does
not catch the mouse. `raise_notice` keys a notice on what it is about (`key_of`: the
title's first word, or the first word before ` — `): a newer one of the same key and
kind takes the old one's place and restarts its clock, so pressing `m` ten times
gives one banner, not ten. At most four (`MAX_SHOWN`); the oldest goes first.

## Gotchas

- The direct writer (`widget._painting_directly`) paints the visualiser past
  Textual. It already waited for Textual's toasts (`app._notifications`); it now
  also waits while `app.banners_up`, or it would paint over the banners.
- The attribute names (`kind`, `text`, `heading`, `remaining`, `held`) are chosen
  so they cannot shadow anything on Textual's `Widget`; `_set`, `title` and
  `message` could.
- `BODY` is 49: a 54-wide banner less the left bar and two columns of padding a side.
  `width_for` takes 6 off 90% of a narrow window.

## Constants

| Name | What it is |
|---|---|
| `LIFE` | seconds a notice stays when the caller does not say, by kind |
| `QUICK_S` | 3 s: no notice goes faster; a status flash still has to be read |
| `READ_CHARS` | long text gets a second more for every this many characters past 160 |
| `ENTRANCE` | how each kind arrives: (seconds, easing) |
| `BLINK_S`, `BLINK_HZ` | how long and how fast an error's edge blinks once it is open |
| `REVEAL_S`, `FLASH_S` | how long the text takes to type itself in; how long a replaced notice flashes |
| `BEAT_STEPS` | the edge brightens with the beat in this many steps |
| `FAMILY` | which fallback strip each group of modes plays |
| `MINI_ROWS` | rows of the mini view |
| `FPS`, `MOTION_FPS` | redraws a second while up; motion steps a second while moving |
| `START_CELLS` | how far right of home a banner starts |

## Barebones

`Banner._bare()` reads `settings.barebones`. With it on, a banner sits at home from the start (no
motion timer, no shake), its text is shown whole (`born` is set back by `REVEAL_S`), it
has no mini view and no strip, its edge does not pulse, a replaced notice does not flash,
and `dismiss` removes it at once. The 20-a-second tick still runs to count down, but it
redraws only when the clock bar loses a cell.

## Speed (2026-10-03)

`colours` is a thin wrapper over `_colours`, cached on the theme's colours and the kind, so the
colour-space mixing and contrast checks run once per theme, not 20 times a second; the dict it
returns is shared, so nothing writes into it. The strip's per-cell `Style` objects come from
`_ink`, cached per colour. A redraw went from about 0.52 to 0.37 ms with the mini view, and 0.65
to 0.44 ms with the strip.

## Postcards, and one theme for everything (2026-10-03, later)

The user's words: the banners "are not completely blending with the tui", "completely styled",
"small animated postcard for every mode and theme". Rendered on screen, two things were wrong.
The card's paper was the theme background lifted 9% toward the text colour in linear light,
which on gruvbox is a grey-brown slab, and the mini view sat inside on the darker real
background, a card with a hole in it. And the header, footer and panels wore Textual's own
theme (its dark grey, its orange) whatever spektr theme was on, so a banner in the spektr
theme could never match them.

**One theme.** `chrome_theme(theme)` makes a Textual theme, named `spektr` (`CHROME_THEME`),
from a spektr theme: its background, text and accent, a surface and a panel 6% and 10% of the
way from background to text in plain sRGB (Textual's own derivation gives a fixed #1E1E1E,
wrong for light themes), and warning and error leaning amber and red. The visualiser registers
and sets it every time a theme is applied (`AudioVisualizer._dress_chrome`, from
`_paint_background`), so the header, footer, panels and banners all wear the theme on screen.
The **auto** theme runs the other way (spektr follows Textual), so under auto the chrome is
left alone and the Textual theme the app started with is put back.

**The card.** Styled in CSS from the theme's variables, exactly as the panels are:
`background: $surface`, a rounded border in `$accent` (`$warning`, `$error` by kind), the
title in the top border (`border_title`, bold, `$text-accent`), the mode and theme in the bottom
border (`border_subtitle`). Colours the card computes itself (`app_colours`) are read from the
app's live CSS variables, so they are the panels' colours. Inside: the picture, the real mode
drawn small, 3 to 7 rows by the window's height (`PICTURE_ROWS`, `_picture_rows`), with the
screen's background in its styles swapped for the card's surface (`_on_card`), so the picture
sits on the card; then the message; then the countdown. The border colour pulses with the beat.

**The layer.** The rack used Textual's private `_toastrack` layer, which only exists while
Textual's own notifications are enabled; without it the rack fell under the panels. spektr's
screen now declares its own top layer, `banners` (`Screen { layers: base overlay banners; }`).

## Name cards and the banner style (2026-10-03, last)

The user: "for the mode we cant or couldnt show preview or the mini just show their name in
that space animated and each such mode should atleast get their own distinct animation". And
then: "make ones where the preview of the modes are disabled and looks minimal and keep this
as a setting".

**Name cards.** The one-row strip that stood in when `mini_frame` gave nothing is gone, with
`strip`, `FAMILY` and its glyph tables. In its place `namecard.frame` draws the mode's name in
a block font, the picture's full height, moving the mode's own way (see `ui/namecard.md`). On
the test machine only Maelstrom and its octant twin miss the mini budget, but a slower machine
misses more, and a plugin can throw, so every mode has a card, not only the known ones. The
blank mode (`off` group) gets no picture at all.

**`banner_style`** (a setting in `c`, `config.BANNER_STYLES`):

| style | picture |
|---|---|
| `postcard` (default) | the screen shrunk into the card (`widget.postcard`, ui/postcard.md); a lyric mode's words drawn small (`mini_frame`); the name card when neither |
| `name` | always the name card; `mini_frame` is never called, so it costs less |
| `minimal` | glass (`glass()`, 2026-12-01): no border, no bar, no strip; the picture runs round the letters, only their cells dark; warnings and errors keep the box |

`Banner._style()` reads it on every frame, so a change shows on the cards already up.
Barebones still wins: plainer than `minimal`, with no motion either.

## Letters, not postcards (2026-10-03, after a screenshot)

The user sent a screenshot of the "song titles" warning over Tetris Wide: "the error banner is
kinda messy". Three things were wrong in it.

- **An empty picture.** Tetris Wide cannot draw at 50 x 5 and returns a blank frame, not an
  error, so `mini_frame` handed back four rows of spaces and the card had a hole. `mini_frame`
  now returns None for a frame that is only blanks (`_BLANKS`: space and the empty braille
  cell), and the card shows the name card instead. A mode that is blank in silence (Bars with
  nothing playing) gets its name until it draws something.
- **Too much stacked up.** Picture, words, a rule, the hint, the countdown bar, the mode tag:
  six layers for one message. A warning or an error is there to be read, so only
  `information` notes are postcards now (`Banner._pictured`). Warnings and errors have no
  picture, no beat pulse on the border and no `mode · theme` tag; the frame colour, the
  title and the shake carry the style.
- **Two rules.** `compose` put a dim `───` line above the hint, right over the countdown bar.
  The hint is now set apart by a blank line; the countdown is the only rule.

## Fewer redraws for plain cards (2026-10-03)

A card with no picture (a warning, an error, the minimal style, barebones) changes only while
its text types in and when its countdown line loses a cell. `_tick` now refreshes it only then,
instead of 20 times a second. Postcards still redraw every tick: their picture moves.

## Minimal is a subtitle (2026-12-01)

The user: "the whole goal is to keep it minimal", the box did not blend in. Picked from two
previews (glass, the words painted into the picture, or a subtitle strip): the strip. `_strip()`
is a plain note in the minimal style; `_dress` drops the border, pads one column a side, sets
`width: auto` and the background to the mode's own (`palette.theme.bg`), so on a dark scene only
the words show and on a full-colour one (Plasma) it reads as a film subtitle. `render` gives the
title in the accent, two spaces, the words (a many-line note: the title on its own row); typed in
as before; no countdown. Each note stands in its own `_Lane` (full width, aligned right): the
rack aligned its rows as one block, so a narrow strip under a wide note sat at the wide one's
left edge. The rack keeps its notes in `_notes`: a note mounts inside its lane a moment later,
and a query missed it, so a quick repeat stacked twice.

## Minimal is glass (2026-12-01, the same day)

The user, seeing the strip: "go deeper with the blend and do glass". `glass()` replaced `_strip`:
the note's background is transparent and only runs of letters carry the mode's background
(`glass_runs`: a single space keeps a phrase together, two or more let the mode through).
`glass_boxes()` hands the app one 1-row Region per run, and `app.banner_regions` gives those, not
the note's box, to the picture's skip mask (`widget._skip`): the direct writer and the sixel
painter already cut round any cell (free runs per row), and `ride_along` puts the picture back
over Textual's paint of the note's blank cells inside the same write, so the mode runs up to
every letter with no flicker. Textual alone (no direct writing: other terminals, headless tests)
cannot show another widget through blank cells: there the note reads as the strip did.

## Glass letters take the picture's colour (2026-12-01, later)

The user's screenshot of the first glass: the picture ran round the words, but each run of letters
sat on black cells that read as bars. A terminal cell is pixels or a letter, never both, so each
letter's cell now takes the colour the picture had there (`AudioVisualizer.glass_colour(x, y)`:
the lit dots' colours over the background, by how much of the cell they cover, from the last
frame drawn), pulled toward the screen's background only as far as the ink needs to read
(`_glass_style`: the first of 0, 0.2 ... 1.0 of the way that gives contrast 4.5). A glass note
refreshes every tick (`_tick`), so the cells follow the picture. With Textual alone (no direct
writing) there is no last frame: the cells take the screen's background, as before. The user:
"now its perfect with the minimal banners".

**Postcard source (2026-12-03).** `render` asks `viz.postcard(width, rows, paper)` first: the
picture on screen shrunk into the card (ui/postcard.md). Only when that gives nothing (a lyric
mode, no picture yet) does it fall to `mini_frame`, then the name card. The flash on a renewed
note bolds the card's rows, as it did the mini view's.

**Postcards draw their own box (2026-12-07).** The user: show the screen in the postcard and
put the name on the border, moving. `crawls()` is true for a pictured note in the postcard style.
Then `_dress` takes Textual's border and padding off, and `render` returns `crawl(...)`: the
picture rows framed by hand in rounded lines. `ticker` puts `_crawl_label` on the top edge: it
holds at `CRAWL_LEAD` for `CRAWL_HOLD`, then slides left at `CRAWL_CPS`, with `CRAWL_GAP` of
bare line before it comes round again. The bottom edge is the time bar (`━` lit, `─` spent). The
edge colour still pulses on the beat (`_edge_now`) and goes to ink on a renewed note's flash.
`_crawl_label` is heading, text, then mode and theme when the text does not name the mode; if that
fails `crawl_fits` (too long, a wide letter) or has many lines, the text goes inside under the
picture and only heading and mode ride the edge. First try was a loop round the whole edge,
clockwise: the bottom read backwards ("cissalc · sraB"). Any loop flips one side, so the words
keep to the top. `_full_rows` counts the box as picture + 2. Minimal banners: locked (user,
2026-12-07, "glad with how they are").

**Postcards use the room (2026-12-07).** The user: "blurry and all the detail is gone ... we
still can use the available space ryt?" The screen card (`_screen_card`: postcard style, a live
widget, not a lyric mode) no longer takes `_picture_rows` (3 to 7). `_postcard_rows(width)` gives
it the screen's own shape at the card's width (`width * screen h / screen w`), within
`POSTCARD_ROWS` (5, 16) and never past a quarter of the window: 12 rows at 190 x 50. The picture
itself went to braille (ui/postcard.md). Name cards and lyric minis keep `_picture_rows`.

**Minimal alerts are glass (2026-12-03).** `glass()` is true for every severity in the minimal style
(barebones excepted). A warning or error gets `alert_rows`: a `▌` stripe leading each row in the
card's edge colour (the warning or error colour), dim for the rows from the top as the note's time
runs out, the time bar the box had. The heading carries the sign (`ICON`) and, for an error, flashes
reversed during `blink_at`. The stripe is joined to the words by one space, so `glass_runs` keeps it
in the same dark run. Tests: `test_a_minimal_note_is_glass_...`, `test_a_glass_alerts_stripe_is_its_time_left`.
