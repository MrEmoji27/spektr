# `spektr_audio/config.py`

Notes moved out of the code (see [the index](../README.md)). Grouped by where they sit.

## `(module)`

Settings that survive a restart.

Everything was previously lost on exit — mode, palette, sensitivity, gate. That
is a small thing that makes the tool feel disposable, so it's worth the forty
lines. Written as JSON rather than TOML because the standard library can write
JSON and cannot write TOML.

*Line 15, above `BAND_CHOICES = (0, 8, 12, 16, 24, 32, 48, 64)`:*

Band counts offered in the settings panel. 0 means "fit the terminal",
which is what every mode did unconditionally before this was settable.

*Line 19, above `MOTION_CHOICES = ("snappy", "glide")`:*

Motion profiles offered in the settings panel, as ``Spring`` parameter sets
(see :data:`spektr_audio.motion.PROFILES`). ``snappy`` is the default the easing
was tuned for; ``glide`` is the slower, cava-like character — a lazy rise,
a long fall, and energy leaning into neighbouring bars. The names are
stored verbatim in the config file, so renaming one would silently reset
everyone who picked it.

*Line 27, above `MOTION_DEFAULT = "snappy"`:*

What an unknown or missing ``motion`` value falls back to.

*Line 30, above `MORPH_CHOICES = ("clean", "classic")`:*

How a switch between modes is drawn. ``clean`` is one front arriving the
way the incoming family moves; ``classic`` is the 0.5.5 morph, which bends
the two pictures onto each other's shape while their dots swap. Stored
verbatim, like the motion names.

*Line 37, above `FPS_UNLIMITED = 0`:*

``fps`` value meaning "run as fast as the display can show". Stored as the
sentinel rather than as a resolved number so the preference survives moving
the terminal to a different monitor: what was saved is the *intent*.
:func:`spektr_audio.display.unlimited_fps` turns it into a real rate at startup.

*Line 43, above `FPS_MAX = 240`:*

Highest explicit frame rate accepted, from ``--fps`` or the panel. Raised
from 120 because high-refresh panels are ordinary now and the pacer has no
opinion about the number.

*Line 48, above `SHUFFLE_SCOPES = ("modes", "themes", "both")`:*

What shuffle cycles, in the order the settings row steps through them.
Deliberately does *not* include an "off" entry — ``s`` is the on/off switch
and this is the configuration, so off is a state of :attr:`Settings.shuffle`
rather than a scope. Two controls for the same thing is one too many.

*Line 54, above `SHUFFLE_DEFAULT = "both"`:*

Scope used when a config names one that no longer exists.

*Line 57, above `CHROME_CHOICES = ("shown", "auto", "hidden")`:*

What advances shuffle: its normal interval, or a change reported by the
operating system's now-playing service.
Eco keeps spektr usable on a machine that cannot hold 60 fps: 30 frames a
second, fewer bars, and shuffle staying away from the modes measured over
the frame budget. Off unless asked for — spektr does not decide this for
you, because a machine that dips below the rate for a moment is not one
that wants fewer bars for the rest of the evening.

*Line 70, above `ECO_FPS = 30`:*

Frame rate and band count eco settles on.

*Line 77, above `FPS_CHOICES = (24, 30, 36, 48, 56, 60, 72, 90, 120, 144, FPS_UNLIMITED)`:*

Frame rates offered in the settings panel. Anything in 15..240 is valid via
``--fps``; these are just the useful stops — 24 and 48 for people who want
the film-ish look, 30/60 for the obvious ones, 90/120/144 for high-refresh.
Unlimited sits at the end, past every explicit stop.

## `Settings`

*Line 92, above `bands: int = 16`:*

How many bars to draw. 0 fits the terminal width; the default is a fixed
16 so the picture is consistent whatever the window size. Above the
analyser's native 32 this rebuilds the band plan for real resolution
rather than interpolating, which is why it lives here and not in the
widget.

*Line 98, above `motion: str = MOTION_DEFAULT`:*

Which personality the bars move with — one of
:data:`MOTION_CHOICES`. Purely a display-feel switch: the analysis,
the band plan and the onset detector are untouched by it, so toggling
it can never change what is *measured*, only how the measurement is
animated. Applied live from the settings panel via
``AudioVisualizer.set_motion``.

*Line 105, above `morph: str = MORPH_DEFAULT`:*

How a switch between modes is drawn, one of :data:`MORPH_CHOICES`.

*Line 107, above `transparent_background: bool = False`:*

Leave the visualizer's empty cells to the terminal instead of painting
the theme's background into them, so a terminal running with opacity
or acrylic shows the desktop through the picture.

Off by default, because solid is the only way the theme is guaranteed
to be what is on screen. A terminal draws a cell translucent only when
it has no background colour of its own, so this is all or nothing: the
cells show whatever the terminal's scheme is. A light theme over a dark
terminal is then pale lines on a dark ground, and every contrast
decision the modes make is still made against the theme's background,
not against what is actually behind the cell. Two-colour modes keep
their coloured fields and give up only the floor of the ramp, which is
what they paint where there is nothing. The header, footer and panels
stay solid either way. Applied live via
``AudioVisualizer.set_transparent_background``.

*Line 123, above `shuffle: bool = False`:*

Screensaver-style auto-cycling of mode and theme. Remembered across
restarts like everything else here — if you left it on, you wanted it
on, not a surprise burst of quiet the next time you open a terminal.
Whether shuffle is running. Toggled by ``s``; the scope below says what
it cycles. Two fields rather than one four-state field, because they are
two separate decisions — a power switch and a preference — and folding
them together put an "off" entry in the settings row that duplicated the
key.

*Line 132, above `shuffle_scope: str = SHUFFLE_DEFAULT`:*

One of :data:`SHUFFLE_SCOPES`. Kept even while shuffle is off, so
turning it back on resumes what you last chose.

*Line 135, above `shuffle_timing: str = SHUFFLE_TIMING_DEFAULT`:*

Timer shuffle remains the default. ``track`` uses the existing
now-playing poll and advances only after one known track changes to
another known track.

*Line 139, above `chrome_mode: str = CHROME_DEFAULT`:*

Which cell geometry the subcell modes draw with: ``"octant"`` (2x4
subcells, Unicode 16) or ``"quadrant"`` (2x2, Block Elements only).

A setting rather than a probe because there is no probe: a terminal
returns a replacement box for a glyph it lacks, not an error. Octants
are the default because that is what the modes are designed around;
``spektr --glyph-test`` shows in two seconds whether this terminal can
draw them, and ``--cells quadrant`` is the fallback that works
everywhere.
One of :data:`ECO_CHOICES`. See that constant for what eco does.
``shown``, ``auto`` or ``hidden``. ``auto`` hides the header and footer
once you stop pressing keys and brings them back when you press one.
``chrome`` stays the plain on/off it always was and is kept in step by
:meth:`clamp`, so a config written by an older version still means what
it said and one written here still works in an older version.

*Line 157, above `fine_modes: bool = False`:*

Offer the twelve subcell variants — the ``Fine`` modes and
``Kaleidoscope Ultra (o)`` — in the picker.

Off by default. They draw the same pictures as the originals at four
times the subcell resolution, but they need a font with Unicode 16
octants (or ``cells = "quadrant"``), they cost roughly twice as much,
and listing both halves of every pair doubles the menu for a difference
that only shows on the modes with real edges in them. So the originals
are what the interface offers and these are opt-in.

They are registered and selectable by name whatever this says; it only
decides whether the interface offers them.

*Line 170, above `loadout: list[str] = field(default_factory=list)`:*

The modes the interface offers, or empty for "all of them".

Spektr ships far more modes than anyone wants to sit in a shuffle
rotation, and cycling past forty of them to reach the four you like is
the whole problem this solves. Picked in the loadout modal (``V``), and
it narrows the picker, the cycle keys and shuffle alike.

Empty is the default and means no restriction, which is what makes this
safe to add: an existing config that has never seen the modal behaves
exactly as it did. It is a *filter over* the offered modes, never a
source of them — a name in here that is quarantined, hidden or simply
gone stays out, and a loadout that survives none of that falls back to
offering everything rather than leaving the interface with nothing.

Like :attr:`fine_modes`, this is about what is *offered*: ``--mode`` and
a saved config still select any registered mode by name.

## `Settings.clamp`

Force every field back into range, replacing junk with the default.

A hand-edited or half-written config can hold ``null``, a string, or a
list where a number belongs, and ``float(None)`` raises — which used to
propagate out of :func:`load` and take startup down. Nothing in a
settings file is worth crashing over, so a value that will not convert
is simply the default value.

*Line 199, above `raw = self.fps`:*

The sentinel is recognised *before* clamping, not after. Clamping
first and then testing for 0 turns every negative number in a
hand-edited config into "unlimited", because the low bound floors
them onto the sentinel — ``fps: -3`` should be junk, not a request to
uncap. ``is not True/False`` because JSON booleans survive ``== 0``.

*Line 219, above `self.motion = self.motion if self.motion in MOTION_CHOICES else MOTION_DEFAULT`:*

Not `in MOTION_CHOICES` alone: an old hand-edited config carrying a
renamed profile should fall back rather than be rejected wholesale,
same policy as mode/theme above.

*Line 227, above `raw = self.loadout`:*

A hand-edited config can carry a string, a number, or a list with
junk in it. Keep the strings, drop everything else, and de-duplicate
while preserving order — the list is a set with a stable reading
order, and a name repeated twice would show up twice in the modal.

*Line 232, on `if isinstance(raw, str):`:*

"Bars" rather than ["Bars"]

*Line 241, above `raw = self.shuffle`:*

`shuffle` has been a bool and, briefly, a four-state string. Accept
both: a string means the scope came from the interim form, where
"off" was one of the scopes.

*Line 254, above `self.chrome_mode = CHROME_DEFAULT if self.chrome else "hidden"`:*

An older config knows only the boolean, so take its answer.

*Line 257, above `self.chrome_mode = "hidden"`:*

Built in code as Settings(chrome=False), which every caller
writing that means literally. The boolean wins where the two
disagree and the default is all the mode has to say.

Every field takes any type without raising. One that raised (`lyric_style: null`) made `load` call the whole
file unreadable, and every other setting went back to its default.

## `_clamp_number`

*Line 274, on `if number != number:`:*

NaN survives float() and passes every comparison

## `config_dir`

Where spektr keeps its settings, themes and plugins, on this platform.

*Line 129, above `if os.name == "nt":`:*

Windows gets the roaming AppData folder, everything else the XDG one, and
both fall back to the home directory when the environment says nothing.

This lived in the palette until 0.6.5, which is where the reasoning in
``_path`` below used to end. It is a path, not a colour, and it has to be
answerable by a command that imports nothing heavy: ``spektr --list-modes``
has to find the plugins folder to know whether the catalogue is enough, and
asking the palette pulls in numpy and rich, which is the 390 ms it was
trying to avoid. The palette still exports it, so every other caller and
every test that redirects the config folder keeps the name it had.

## `_path`

*Line 139, above `from . import config`:*

Imported here, not at the top, and resolved through the module rather
than a bound name: this is the one place tests redirect the config
folder, and anything that bypassed it would write the real config from
a test. It was the palette that had to be imported lazily, for the
palette pulls in the renderer and the UI toolkit; the function it was
asking for now lives in this file, which neither does.

## `load`

Read the settings file, falling back to defaults on anything unusable.

Both the parse and the coercion are guarded: a missing file, malformed
JSON, a top-level array instead of an object, and a field of the wrong
type all end at the same place — a usable :class:`Settings`.

``config_dir`` overrides where the settings file lives; None means the
platform default from :func:`config_dir`.

*Line 308, above `if "chrome_mode" not in values and "chrome" in values:`:*

A config written before chrome_mode existed says only chrome, and it
is the answer: without this, "hidden" came back as "shown" on the
first run of this version.

*Line 314, above `settings._extra = {k: v for k, v in raw.items() if k not in known}`:*

Keys this version does not know are kept and written back by save(),
so a setting added by a later version survives this one, and one
this version adds survives a downgrade and an upgrade again.

## `save`

*Line 330, on `pass`:*

a read-only home should never take the visualiser down

## `Settings.lyric_line_backdrop` (2026-10-03)

What is behind the words in the Lyric Line mode: `black` (the default) or `spectrum`
(`NOW_LINE_BACKDROPS`). A value that is neither, from a hand-edited file, means `black`
(`clamp`). It is not a security setting like `lyrics_lookup`, so there is no stricter rule.

## `Settings.lyric_line_font` (2026-10-03)

The font Lyric Line draws in. `LYRIC_LINE_FONTS` is `pixel` (the default, spektr's own
block letters), the 26 keys of `fonts.FONTS` in the same order, and `plain`. This file does
not import `fonts`; the list is written out here so loading settings reads no font files,
and a test keeps it equal to `fonts.FONTS`. Anything else in the file, including the
`auto`, `block`, `bold` and other values from builds before 2026-10-03 that never shipped,
means `pixel`.

## `Settings.lyrics_script` (2026-10-03)

`original` (the default) or `english` (`LYRICS_SCRIPTS`), shown as "Original letters" and
"English letters". English letters is romanisation, the same words in Latin letters, not a
translation. Anything else means `original`.

## `Settings.barebones` (2026-10-03)

Off by default. On, the app is plain: no morphs, plain banners, no lyric motion (see
`ui/widget.md`, "Barebones strips the extras"). Anything but `True` in the file means off.

## `Settings.banner_style` (2026-10-03)

`postcard` (default), `name` or `minimal` (`BANNER_STYLES`); anything else means `postcard`.
What the banner's picture is: see `ui/banner.md`, "Name cards and the banner style".

## `Settings.splash` (2026-10-03)

On by default ("startup screen" in `c`). Anything but `False` in the file means on: a
missing or broken value should not take away the screen that says the app is starting.
See `ui/splash.md`.

## The file is never rewritten behind your back (2026-10-03)

An update must never overwrite or change the config file.
It could be, three ways: a file that failed to parse loaded as defaults and the save on quit
wrote those defaults over it (a BOM from Notepad was enough: the file was read as plain
UTF-8); every save wrote every field, so a value this version clamps or does not offer was
reset in the file; and the write was not atomic.

- `read_json(path)`: the object, `MISSING`, or `UNREADABLE`. Read as `utf-8-sig`, so a BOM
  is fine.
- `keep_unreadable(path)`: copies a file spektr cannot read to `<name>.unreadable`, once,
  before anything writes over it. `load` sets `settings._problem`; the app shows it as a
  warning banner pointing at `docs/debugging.md#settings-file`.
- `load` records `settings._baseline`: the settings as read (after the eco migration and the
  clamp), in the form `save` writes (`_as_saved`: the bar count eco cut is put back).
- `save` writes only the keys whose value differs from `_baseline`, merged onto the file as
  it is on disk now (so a second spektr's changes survive too), and nothing at all when
  nothing changed. Writing `eco` also writes `eco_version`, so a choice of "off" is not
  migrated to "auto" again. A missing file gets every field; settings with no baseline
  (built in code) get every field merged onto the disk file.
- `write_json`: to `<name>.tmp`, then `os.replace`. All or nothing.

So the eco migration (old default "off" read as "auto") happens in memory on every start and
the file keeps "off" until the user picks something. Values clamped on load stay as written
in the file. Tests: `tests/test_config_safety.py`.

## Settings made in code never overwrite a file (2026-11-05)

`save` with no `_baseline` (a `Settings` built in code, never read from the file) returns without
writing when a file with settings in it is already there. Only `load` sets a baseline, and the
app always loads. Before, such a save wrote every field, defaults included, over the user's file:
`tests/render_cost.py` and scratch scripts that start the app outside pytest (where conftest's
isolation does not reach) wiped a real config on 2026-11-05, as tests did on 2026-09-20. A fresh
install (no file, or an empty one) still gets a whole file.

## `react` (2026-11-07)

`REACT_CHOICES` ("hits", "beat"), default "hits": what the picture reacts to (react.py; "beat"
remade 2026-11-29, once a beat). Junk
falls back to the default. `--react` sets it; settings, "react to".

## First start (2026-11-07)

No settings file at all (`read_json` says MISSING): `load` sets `_first_run` and a theme from
`first_theme()`, a random dark built-in one, never classic, never animated. A new install
should not open on classic. Dark only: 16 of the 66 built-ins are light, and a first look that
floods a dark terminal with near-white is a bad one. The pick is made after the baseline, so it
counts as a change and the first save keeps it. An unreadable file is not a first start: it keeps
the defaults and says so, as before. The welcome panel (ui/welcome.py) runs on `_first_run`.


## `source`, `source_device` (2026-11-25)

`source` is "system" or "mic"; anything else clamps to "system", so a hand-edited file can never
open the microphone by accident. `source_device` is a device's name, "" for the OS default of
that kind; not a string means "". Set from the source page (ui/app.py `action_source_settings`).
