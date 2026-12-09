# `spektr_audio/render/palette.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

Theme registry and colour ramps.

A theme is six colours. Three of them (low/mid/high) are the spectrum anchors
that get blended into a ``RAMP_STEPS``-step ramp; the other three (bg/fg/accent)
dress the UI. A theme may declare an explicit ``ramp`` of extra anchors — the blend then
walks them in order instead of just low→mid→high, for palettes like rainbow
that want more than three riding points. Built-ins live in a dict — no file IO
on startup — and user themes are read from ``~/.config/spektr/themes/*.toml``
at first use.

Blending happens in linear light rather than straight sRGB. Interpolating hex
values directly darkens the midpoint of a gradient noticeably (mixing #00ff41
and #ff3300 in sRGB gives you a muddy olive); going through gamma keeps the
midtones where the eye expects them.

*Line 30, above `RAMP_STEPS = 64`:*

Distinct colour steps in the ramp. Tried 256, to give an animated theme's
per-column spread more buckets for a smoother sweep — measured instead:
make_strips run-length-encodes each row, so its cost tracks how often
adjacent cells land in *different* buckets, not raw cell count. A coarser
ramp is what let a continuous field (Plasma, Scatter, Tunnel, Pulse,
Radial — anything colouring by a smooth per-cell value rather than a
per-row/per-band one) alias neighbouring cells into the same bucket and
merge into one Segment; at 256 they mostly didn't, and make_strips cost on
a smooth field at 400x100 went from 12.8 ms to 22.2 ms — those modes blew
the 16.7 ms/frame budget on every theme, not just the animated one. Back
at 64. The per-column spread still got smoother (see
AudioVisualizer._animate_ramp): rounding the column shift instead of
flooring it was the fix that mattered, not the bucket count.

*Line 46, above `_RLE_MAX_RGB = 10`:*

Worst per-channel error, out of 255, that ``make_strips`` may introduce by
merging near-identical colours into one Segment. About 4% of the channel
range — under the ~2% JND for a large flat patch only in the sense that the
merged cells are adjacent and the gradient is already quantised to 64 steps,
which is the bound this has to live inside. Raising it starts to show as
banding on smooth full-screen fields.

*Line 53, above `_RLE_MAX_TOL = 3`:*

Never merge more than this many ramp steps regardless of how gentle the
ramp is — beyond a few steps the run is no longer "the same colour", it is
a decision to draw a different picture than the mode asked for.

*Line 59, end of block:*

── colour helpers ───────────────────────────────────────────────────────────

## `mix`

Blend two colours in linear light. t=0 is a, t=1 is b.

## `hex_to_hsl`

``(hue 0..1, saturation 0..1, lightness 0..1)``.

HSL rather than RGB because this exists for the theme editor, and nudging
a colour is something people do in terms of "more blue" and "paler", not
in terms of a red channel. Round-trips exactly through ``hsl_to_hex`` for
every colour that came from an 8-bit-per-channel value.

## `(module)`

*Line 132, above `NAMED_COLOURS: dict[str, str] = {`:*

A compact set of named colours for the theme editor's colour picker.
Keys are what the picker searches and what ``resolve_colour`` accepts —
CSS-flavoured names with familiar hexes, biased toward colours that read
as anchors on a dark background (the picker's real audience is the three
ramp slots), with a few light neutrals for fg/bg.

## `resolve_colour`

Free text -> a canonical ``#rrggbb``, or None if it is not a colour.

Accepts a name from :data:`NAMED_COLOURS`, ``#rrggbb``, ``#rgb``, or bare
``rrggbb``/``rgb``. This is the hex entry's validator — None keeps the
prompt open rather than committing garbage. Unlike ``hex_to_rgb`` there
is no fallback colour: a typo is a typo, not a new favourite white.

## `(module)`

*Line 175, above `MIN_ANCHOR_DISTANCE = 0.18`:*

A ramp anchor closer than this to its own background renders as background.
``infrared`` shipped at 0.18 against every other theme's 0.27 or higher.

*Line 178, above `MIN_FG_CONTRAST = 4.5`:*

WCAG AA for body text, which fg-on-bg has to clear.

## `theme_visibility_problems`

Why this theme would be hard to see, as human-readable lines.

One definition of "visible", used in two places that must not drift: the
audit test that guards the built-ins, and the theme editor, which has to
warn about the same thing *live* rather than letting someone save a theme
the test suite would reject.

## `derive_bg`

A background for a theme whose ramp anchors are already chosen.

Built in HSL — ``low``'s hue at half its saturation and a fixed low
lightness — rather than by blending ``low`` toward black. Blending is the
obvious approach and it does not work here: ``mix`` interpolates in linear
light, which is right for a gradient and wrong for this, because 94% of
the way to black in linear light is still #004706. A background has to be
dark *perceptually*, and lightness is the axis that means that.

Steps darker if the result is too close to any anchor, and ends at pure
black. A near-black ``low`` on a near-black bg still fails after that, and
should: that is the ``infrared`` bug, and the editor warns rather than
silently choosing a colour the user did not ask for.

## `(module)`

*Line 239, end of block:*

── theme model ──────────────────────────────────────────────────────────────

## `Theme`

*Line 251, above `animated: bool = False`:*

an animated theme drifts its colour ramp over time + position, so the
spectrum flows across the bands instead of sitting still.

*Line 254, above `ramp: tuple[str, ...] | None = None`:*

optional extra ramp anchors, walked in order after low→mid→high. Used
by rainbow, which needs a yellow and a blue riding point that a three
stop ramp can never reach without turning to mud.

## `(module)`

*Line 266, above `_t("classic", "#00ff41", "#ffb000", "#ff3300", "#000000", "#e0e0e0", "#ffb000"),`:*

the original — winamp's green/amber/red

*Line 378, above `_t(`:*

── moods rather than editor ports ──

*Line 434, above `_t(`:*

── more editor ports ──

*Line 461, above `_t(`:*

── more moods ──

*Line 471, above `_t(`:*

low was #3a0000 on a #0d0000 bg — a perceptual RGB distance of 0.18,
against every other theme's 0.27+ (see test_theme_visibility). The
cold end of a thermal gradient was rendering as flat background, not
a colour, which defeats a theme whose entire point is that the cold
parts are still visible. Deepened the low anchor and darkened bg to
match, rather than lightening bg — a thermal reading should still
start near black.

*Line 485, above `_t("phosphor-amber", "#3d1f00", "#b36b00", "#ffcc33", "#0a0600", "#ffb000", "#ff9500"),`:*

── new, not ports or palette-family reshuffles ──
amber phosphor — the other CRT colour. classic already covers green
phosphor (hackerman is its monochrome extreme); this is the IBM 5151
amber monitor's actual single hue, dark rust to a near-white-hot
glow, rather than green with amber merely borrowed for the mid stop.

*Line 500, above `_t("toxic", "#1f4d00", "#7fff00", "#e6ff33", "#050800", "#ccff66", "#aaff00"),`:*

hazard yellow-green rather than hackerman's pure green — the same
family everything else in "moods" avoids doubling up on gets a
second, deliberately different entry because the two read nothing
alike once the mid/high stops turn it sickly and saturated instead
of clean.

*Line 507, above `_t("polar", "#3fa9dc", "#8ee8d4", "#eafcff", "#061826", "#eafcff", "#9fe8ff"),`:*

bright and cold rather than moody-dark like ice/deep-sea — those two
are a night ocean; this is open sky and glacier, meant to read as
the brightest theme in the set next to something like vantablack at
the other end.

*Line 513, above `_t("hot-pink", "#6b0f47", "#ff1493", "#ffb3dd", "#14060f", "#ffd9ee", "#ff69b4"),`:*

Pink already appears four times, and not once as *the* colour: sakura
is deliberately pale and desaturated, while bubblegum, vaporwave and
blade-runner all only arrive at pink after starting from cyan or
teal, so the ramp spends most of its length not being pink at all.
This one never leaves the hue: dark magenta-plum through CSS
deeppink (#ff1493, the canonical hot pink) to a pale highlight, so
every band from quietest to loudest reads as the same colour getting
hotter. Staying monochromatic is also what keeps it smooth — a ramp
that crosses hues has to pass through whatever sits between them,
which is where bubblegum's cyan->purple leg goes momentarily grey.

*Line 524, above `_t("ruby", "#5c0714", "#9b111e", "#ff2b4d", "#0d0206", "#ffd3da", "#e0115f"),`:*

The set had no red that stays red. infrared and ember are both heat
ramps that climb out of red into orange and then yellow, and
classic only touches red at its very top stop. A gemstone is the
opposite idea: dark garnet in the shadows, true ruby (#9b111e) at
the middle, and the bright crimson "fire" a cut stone throws at its
facets as the peak — deep and saturated across the whole range
rather than brightening by shifting hue toward yellow.

*Line 532, above `_t("emerald", "#05532a", "#0f9b5a", "#3ff08d", "#02120a", "#cdf5e0", "#2ee6a0"),`:*

Four more cut stones, on ruby's construction rather than its hue.

The rule that makes a gemstone read as one is that the hue holds from
shadow to peak and only saturation and lightness move. Most of the
older ramps here brighten by *travelling*: ember and infrared and
magma all climb red into orange into yellow, which reads as heat, not
as a stone. So each of these keeps one hue and spends its range on
depth — a dark inclusion at the bottom, the stone's own colour in the
middle, and at the top the bright flash a facet throws back.

They fill real gaps rather than crowding the set. There was no
saturated violet at all; the greens were muted (osaka-jade, everforest)
or scientific (viridis); the blues were all atmospheric — deep-sea,
ice, polar, oceanic are cold and desaturated where sapphire is
jewel-bright; and nothing was a plain vivid orange, only heat ramps
passing through it on the way to yellow.

*Line 552, above `_t("tangerine", "#4a1c02", "#e2560d", "#ff9f45", "#150701", "#ffe2cc", "#ff6b1a"),`:*

Not a gemstone and deliberately so — the one warm hue the set never
held still. Every other orange here is a waypoint in a heat ramp.

*Line 555, above `_t("indigo", "#232258", "#554fc4", "#bcb6ec", "#080a16", "#d8ddff", "#6b7bff"),`:*

The one hole left in the set, and it was found by measuring rather
than by eye: sorting every theme's mid anchor into 30-degree hue
buckets leaves 240-269 the only empty one, while 24 of the other 54
crowd into 30-59. Sapphire stops at 216 and amethyst starts at 271,
so the blue that is neither — the one dyers mean by the word — had
no theme at all.

Kept at about half saturation, which is what separates it from the
two it sits between. Both of those are jewel-bright by design and
a third of the same would read as a variant of them; this is dye in
cloth, dense and slightly grey, and it lands 0.184 from amethyst
where the median gap between neighbours in this set is 0.208 and the
closest existing pair is 0.059.

*Line 569, above `_t(`:*

red -> yellow -> green -> blue -> violet -> magenta, and back to red:
a closed loop around the colour wheel. Three anchors can't do this —
the red→green seam dries to olive and the green→violet one washes
through grey instead of blue — and an animating rainbow needs the loop
closed with magenta too, or the wrap from the last colour back to the
first reads as a hard tear sweeping across the bands. ``animated``
makes the palette rotate around this loop over time (see
Palette.set_phase).

*Line 591, above `AUTO = "auto"`:*

Pseudo-theme: derive the ramp from whatever Textual theme is active.

*Line 595, end of block:*

── user themes ──────────────────────────────────────────────────────────────

## `_root`

An injected config root, or the platform default via :func:`config_dir`.

Resolved through the module rather than a bound name -- tests patch
``config_dir`` and every default must follow the patch, while a caller
that knows the root passes it straight through.

## `config_dir`

The platform's config folder, re-exported so callers and tests keep one name.

*Line 428, above `def config_dir() -> Path:`:*

It used to be defined here. It is a path, not a colour, and
``spektr --list-modes`` needs it to find the plugins folder without
importing numpy and rich, so it moved to :mod:`spektr_audio.config`.

A forwarding call rather than a re-export on purpose. ``config_dir`` is
the one name every caller and every test uses to redirect the config
folder, and a re-export would be two attributes holding one function:
patching either would leave the other half of the codebase reading the
real folder from a test. This way there is one thing to patch, and
patching it here still reaches the palette, the plugins and the themes.

## `load_user_themes`

Read ``<config>/themes/*.toml``. A malformed file is skipped, not fatal.

``config_dir`` overrides where ``<config>`` points; None means the
platform default from :func:`config_dir`.

*Line 624, on `except ModuleNotFoundError:`:*

3.10

*Line 636, above `return {}`:*

an unreadable config directory should cost you custom themes, not
the whole application

*Line 646, above `low = data.get("low") or data.get("green")`:*

accept both spektr's names and cliamp's, so themes port across

## `(module)`

*Line 671, end of block:*

── the live palette ─────────────────────────────────────────────────────────

## `Palette`

The active theme, plus everything derived from it, prebuilt.

Every renderer works in *ramp indices* (0..RAMP_STEPS-1) rather than colour
strings, so a frame never touches a hex value or parses a style. Swapping
theme rebuilds these tables once and the renderers carry on unchanged.

## `Palette.__init__`

*Line 700, above `self.transparent = bool(transparent)`:*

Leave the theme's background out of every style, so empty cells go
to the terminal as "default background" and a translucent terminal
shows through. See ``Settings.transparent_background``.

## `Palette.set_transparent`

Switch the background between the theme's colour and the terminal's.

Rebuilds every derived style at the current point on the ramp, so the
next frame is drawn with the new styles and nothing cached under the
old ones survives — the combined fg+bg cache is dropped with them.

## `Palette.set_phase`

Rotate an animated theme's colour loop to ``phase`` (in cycles).

A no-op for static themes. Called once a frame for animated themes, so
the ramp — and every style derived from it — is rebuilt at the current
point on the loop. That is what makes the flow smooth: the colours move
by a fraction of a step each frame instead of jumping a whole step at a
time.

## `Palette._build`

*Line 747, above `t = (np.arange(RAMP_STEPS, dtype=np.float64) / RAMP_STEPS + phase) % 1.0`:*

A closed loop rather than an open ramp. RAMP_STEPS samples are
taken around the colour wheel — at i/RAMP_STEPS, endpoint excluded
— and ``phase`` rotates the wheel, so index 0 and index 63 sit one
step apart on the loop and the wrap the animation relies on is
seamless. Blending in linear light keeps the midtones clean as the
loop turns.

*Line 762, above `pos = t * (n - 1)`:*

piecewise low->mid->high (or the declared ramp, in order), smooth-
stepped so the anchors don't crease. For the classic three-stop ramp
this reduces to the same two segments as before; extra anchors just
add more riding points between them.

*Line 776, above `bg = None if self.transparent else Color.parse(th.bg or "#000000")`:*

Foreground styles carry the theme's background as well. Textual
draws a line from ``render_line`` exactly as it is handed over — the
widget's ``styles.background`` only fills padding — so a style with
no bgcolor went to the terminal as "default background", and every
visualizer cell showed the terminal's own colour scheme (at whatever
opacity the terminal runs) instead of the theme. Measured on Windows
Terminal with Catppuccin Mocha at 80% opacity: gruvbox rendered on
#1e1e2e and flexoki-light on a dark background, not on cream.

Unless the terminal's background is exactly what was asked for: with
``transparent`` set they are foreground-only again, deliberately,
because a terminal only draws a cell translucent when the cell names
no background of its own.

*Line 792, above `self.pair_styles = {}`:*

Combined fg-on-bg styles, filled on demand and dropped when the ramp
changes. Building all RAMP_STEPS**2 of them up front would be 4096
Style objects per theme swap to serve the handful of pairs a frame
actually uses; caching here instead of in make_strips is the point,
because that cache was rebuilt sixty times a second. For an animated
theme the ramp moves every frame, so the cache is dropped with it —
the indices it keys on now name different colours.

*Line 801, above `self.rle_tol = 0`:*

How far ``make_strips`` may let a colour run drift from its start
before it must split, derived from *this* ramp rather than fixed.

A flat tolerance cannot be right for every theme, because "two ramp
steps" is not a fixed amount of colour. Across the built-ins the
largest channel move over two steps ranges from about 4/255 on the
gentle ramps to 34/255 on ``classic`` — the default — and 72/255 on
``rainbow``, which walks a whole hue wheel. Merging at a flat two
steps is invisible on the first and obvious banding on the last.

So: take the largest drift whose worst-case channel error stays
under ``_RLE_MAX_RGB``. Gentle ramps get the full merge and the
Segment count that comes with it; aggressive ones fall back toward
exact RLE, which is what they always had.

*Line 823, above `n = len(rgb_int)`:*

...and the same question asked per index rather than once for the
whole ramp, which is what ``make_strips`` actually uses.

One number for the ramp is decided by its *worst* segment, and
steepness is local. ``classic`` has a stretch where a single step
moves more than ``_RLE_MAX_RGB``, so the rule above returns 0 and the
merge never fires — on the default theme — even though the average
index could safely drift nearly two steps. Measured on Plasma at
400x100: 10,579 colour runs against 2,203, which is 80% of the cost
of the mode, given away to protect a handful of indices that needed
protecting.

Each index gets the drift *it* can afford. The guarantee is unchanged
and still the one the constant names: no cell is more than
``_RLE_MAX_RGB`` per channel from the colour it asked for. A steep
index still gets 0 and still splits exactly as before.
Symmetric, which the first version was not: a run starting at index
i absorbs values both above and below it, so i's budget has to hold
for rgb[i-t] as well as rgb[i+t]. Checking only forward let `classic`
drift 16/255 against a bound of 10 — caught by measuring the colour
actually emitted for every cell rather than by trusting the
construction.

*Line 862, above `self.rle_budget_clear = np.append(`:*

The same budgets for a transparent grid of fg+bg pairs, where
``make_strips`` marks a cleared background as index RAMP_STEPS. No
run may drift across that marker in either direction: a run starting
at i may absorb at most RAMP_STEPS - 1 - i, and a cleared run absorbs
nothing, so a cleared cell never inherits a colour and a coloured one
never loses it.

## `Palette`

*Line 872, above `def pair_style(self, key: int) -> Style:`:*

── lookups ──

## `(module)`

*Line 902, end of block:*

── deriving a ramp from a Textual theme ─────────────────────────────────────

## `theme_from_textual`

Build a spektr theme out of whatever Textual theme the app is wearing.

Kept from the original design because it genuinely does harmonise with the
surrounding chrome — but it is now one entry in the theme list rather than
the entire theme system.

## `(module)`

*Line 936, end of block:*

── the theme editor's draft model ───────────────────────────────────────────

*Line 939, above `BASIC_SLOTS = ("low", "mid", "high", "accent")`:*

Slots the editor exposes by default. A theme has six; four is what someone
who has not read the ramp documentation can pick meaningfully, and bg/fg are
derived from these well enough that most people never need the other two.

*Line 943, above `ADVANCED_SLOTS = ("bg", "fg")`:*

What the advanced toggle unlocks, in addition to the four above.

## `ThemeDraft`

A theme being edited, in HSL, with bg/fg derived until they are not.

Held in HSL rather than as hex strings because that is the axis the editor
nudges along, and repeatedly round-tripping a hue through 8-bit RGB
quantises it: nudge hue down and back up ten times through hex and you do
not return to where you started, so the control feels like it is slipping.
Hex is generated on demand instead.

``advanced`` unlocks bg and fg for direct editing. While it is off they are
recomputed from the ramp on every change, which is what makes a four-colour
pick produce a usable six-slot theme.

## `ThemeDraft.set_advanced`

Unlock bg and fg for editing, or hand them back to the derivation.

Turning it on seeds both from the values that *were* being derived, so
flipping the toggle changes nothing on screen — it only makes two more
colours reachable. Seeding from the original base theme instead would
make the picture jump the moment the toggle was touched, which reads
as the editor having lost the user's work.

## `ThemeDraft.nudge`

Move one HSL component of one slot. Hue wraps; the others clamp.

## `ThemeDraft.set_slot`

Replace one slot outright from a hex value — the picker's path.

The editor is otherwise all nudges; a picked colour has to land
somewhere, and converting once here means the nudge rows pick up from
exactly the chosen colour (see the docstring for why the draft lives
in HSL rather than hex).

## `sanitise_theme_name`

A filename-safe, lowercase theme name. Empty input becomes ``custom``.

## `available_theme_name`

``name``, suffixed until it collides with nothing that already exists.

Suffix rather than reject. A built-in name is a *good* name for a variant
on it — someone editing ``gruvbox`` and calling the result ``gruvbox`` is
being reasonable — and silently shadowing the built-in would remove it
from the picker with no way back short of deleting a file by hand.

## `save_user_theme`

Write a theme to ``<config>/themes/<name>.toml``, and return the path.

Hand-rolled TOML: the standard library reads it and cannot write it, and
six quoted hex strings do not justify a dependency. Every value here is a
``#rrggbb`` produced by ``rgb_to_hex``, so there is nothing to escape.

## Twelve light themes (2026-10-03)

The user: "we need more light mode themes". There were four (catppuccin-latte, flexoki-light,
gruvbox-light, tokyo-night-day). Added, each from its published palette, after
tokyo-night-day: `solarized-light`, `rose-pine-dawn`, `github-light`, `one-light`, `everforest-light`, `ayu-light`, `kanagawa-lotus`, `dayfox`, `modus-operandi`, `papercolor-light`, `light-owl`, `alabaster`. 67 built in now, 16 light.

low, mid, high are each palette's green, yellow (or orange) and red; accent its blue (iris for
Rose Pine Dawn). Solarized's body text base00 is under 4.5:1 on base3, so fg is base01
(4.98:1). All twelve pass `theme_visibility_problems`; the chrome theme marks them light
(`dark=False`) because their background luminance is over 0.4.

## Eight more colours (2026-11-07)

lemon, peach, coral, magenta, lavender, olive, mocha, pearl: 75 themes. Fourteen were first
picked by an OKLab distance; the user saw crimson ~ ruby, and with true black on (which blackens
the dark end) more pairs met. Each was then set beside its nearest theme as a swatch, plain and
blackened, and six cut: crimson ~ ruby, azure ~ ice, cobalt ~ sapphire, gold ~ citrine, orchid ~
magenta, teal ~ deep-sea. Judge colours by eye under true black, not by a number.

## The rainbow's paint table (2026-11-27)

The rainbow's 64-entry ramp was a loop of hues; the widget added a column shift and rebuilt the
palette at a fractional phase every frame, then `forget()` the screen (the same indices meant new
colours). Two faults: a mode's index is its brightness, and the loop threw it away; and the whole
screen was written every frame (117-136 KB a frame in text at 190 x 50, measured live).

Now `Palette(theme, table=True)` for an animated theme builds `_rainbow_table`: RAINBOW_HUES (16)
hues taken round the theme's anchors, each in RAINBOW_LEVELS (15) steps, hue-major (entry `hue *
15 + level`). Levels run as every theme's ramp does: 10% of the hue over the background up to the
full hue at 45%, then up to 45% white. `rainbow_index(cidx, hue)` maps a mode's 0..63 index to its
level, in the hue at `hue` (0..1); `rainbow_hues(w, phase)` gives each column its place on the
loop, moving `phase` loops. 240 entries plus the background is 241 sixel registers, under the C
writer's 257 (`_sixel.c` REGS).

Because the table is longer than RAMP_STEPS, `make_strips` (render.py), `direct._pack` and
`DirectScreen._escape`, and `pair_style` take the pair base from the palette's length, not the
constant. For every other theme that length is 64 and nothing changes.

Which modes get which (widget `_rainbow_style`): the groups "fields" and "wild" (less Spectro and VFD, plus the tunnels, Warp and Crosscurrent) keep the loop on
their index ("loop"), in whole ramp steps; the rest get the table ("light"). The palette the
picture is painted with is `_paint_palette()`; when it changes object (a mode switch between the
two styles) the screen is drawn again. The UI (hero, splash) keeps the plain palette.

Android still runs the old loop on every mode (`spektr_android._rainbow`): Kotlin takes a 64-colour
ramp from `colours()`.


### Outside the picture: `Palette.lit` (2026-11-27)

The name card (`ui/namecard.py`) and the splash (`ui/splash.py`) paint with `palette.hexes` too.
With the paint table, entry 40 is not "bright" but hue 2, level 10: they read it as a ramp and
stood still in a few colours. With the plain loop nothing turns it any more (`set_phase` has no
caller since the picture turns its own indices). `lit(idx, hue)` gives the entry for a brightness at
a hue in either case; `hue_now(w)` gives the columns' hues on the same clock as the picture
(`RAINBOW_SECONDS_PER_CYCLE`, moved here from the widget). Test:
`tests/test_theme_background.py::test_the_name_card_turns_in_the_rainbow`.

## A palette from a table (2026-12-10)

`Palette.from_hexes(theme, hexes)`: a palette painting with those colours as they are (the theme
gives the background). `_build` works out the ramp and hands it to `_finish`, which keeps
everything derived. Christmas Tree's own colours use it (ui/widget.py `xmas_palette`).
