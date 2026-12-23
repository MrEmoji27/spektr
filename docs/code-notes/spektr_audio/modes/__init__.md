# `spektr_audio/modes/__init__.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

Render mode registry.

Every mode is a function ``(ctx) -> (codes, cidx)`` — a ``(h, w)`` array of
Unicode codepoints and a matching array of palette ramp indices. Modes never
touch Rich, never build strings, and never see a colour value. That keeps them
short (most are 20-40 lines), makes them uniformly fast, and means a new mode
can't accidentally reintroduce the per-cell Segment problem.

Plugins register through exactly the same decorator. Everything a plugin is
allowed to touch is re-exported from :mod:`spektr_audio.api`, which is the stable
surface — this module is free to move around underneath it.

## `Ctx`

Everything a mode is allowed to know about the current frame.

This is a published API — plugins receive it and it must stay compatible
within an ``API_VERSION``. Two notes for anyone writing against it:

* ``bands`` is at spektr's *internal* resolution, which is deliberately not
  promised to stay at 32. Write resolution-independent code: ask for the
  count you want with ``display_bands(n)``, or read ``n_bands`` rather than
  hard-coding a length or slicing fixed indices.
* Arrays handed to you are the live smoothing buffers. Read them freely;
  don't write into them. Anything you need to keep between frames goes in
  ``scratch()``, which is per-mode and cleared on resize.

*Line 48, on `bands: np.ndarray`:*

smoothed, n_bands wide, each 0..1

*Line 52, on `wave: np.ndarray`:*

smoothed mono trace, roughly -1..1

*Line 53, on `stereo: np.ndarray`:*

raw (N, 2) L/R pairs

*Line 55, on `t: float`:*

seconds since start

*Line 56, on `dt: float`:*

seconds since the previous frame

*Line 57, on `energy: float`:*

mean band level, 0..1

*Line 58, on `silent: bool`:*

True when the noise gate is shut

*Line 61, above `bars: int = 0`:*

How many bars the user asked for, or 0 for "fit the terminal". Read
through :attr:`n_display`; modes should not consult it directly.

*Line 65, above `onset_seq: int = 0`:*

── rhythm ──
Passed through from the analyser verbatim. Every field here reads as its
"nothing known" value (all zeros) during silence, under a sustained
drone, and before a tempo is established — that is a real runtime state,
not a placeholder — so modes must treat them as optional, never required.
Monotonic count of beats since start: the detected onsets that stood
out from the passage around them, so the kick and snare and not every
hat under them (see :mod:`spektr_audio.audio.accent`). Never resets, including
across silence. Key on this *changing* (compare with the last value
seen) rather than on ``onset_strength > 0`` — a single drum hit can
fire the detector repeatedly, and a reader that keys on the counter
sees exactly one signal per hit.

*Line 78, above `onsets: int = 0`:*

How many onsets landed since *this mode's previous frame* — 0 or 1
normally, 2+ at a low frame rate or on fast drums. ``if ctx.onsets:``
is the short answer to "did anything hit", and it is the field to reach
for; :attr:`onset_seq` is the raw counter underneath it.

The widget differences the counter once per frame so that 44 modes do
not each keep their own ``last_seq`` in scratch. Per-mode differencing
also gets the answer wrong after a mode switch: scratch survives, so a
mode returned to after a minute away sees every beat that played while
it was not drawing, and reports them all as having just happened.

*Line 89, above `onset_strength: float = 0.0`:*

0..1 strength of the most recent beat: how far it stood out against
the biggest recent ones, so a kick is 1.0 and a hit a little softer
than it somewhat less. It persists after
that onset rather than clearing, so it answers "how hard was the last
hit", not "how hard was the hit this frame" — gate it on
:attr:`onsets` when you mean the latter.

*Line 96, above `flux: float = 0.0`:*

0..1 raw onset-detection-function value for this frame. Continuous, so
it is safe to read at any frame rate; useful for "how percussive is
right now" rather than discrete hits.

*Line 100, above `tempo_bpm: float = 0.0`:*

Estimated tempo in BPM. 0.0 means unknown — never divide by this
without checking.

*Line 103, above `beat_phase: float = 0.0`:*

0..1 position within the current beat, 0.0 on the beat. 0.0 whenever
:attr:`tempo_bpm` is 0.0.

*Line 106, above `drums: dict = field(`:*

What the last hit sounded like: ``{"kick": ..., "snare": ..., "hat": ...}``,
each 0..1. All zero in silence and on music with no drums in it. Held
between hits, like :attr:`onset_strength`, so it says "the last beat was
a kick" rather than going blank the frame after.

These are likelihoods, not verdicts, and a mode should lean on them
rather than branch on them: a bass note reads much like a kick, a rim
shot sits between snare and hat, and plenty of music has no drums at
all. Reach for :attr:`onsets` when all you need is "did anything hit".

*Line 118, above `chroma: np.ndarray = field(`:*

The twelve pitch classes, C first, each 0..1 against the loudest one.
Twelve zeros when nothing tonal is playing.

Every octave of a note lands in the same class, so a chord is a shape
rather than a spread and colour can follow harmony instead of height.
It is not a key: naming one needs a longer memory than a frame has.

*Line 127, above `bar_phase: float = 0.0`:*

0..1 across the bar, 0.0 on the downbeat — the place a change wants to
land if it is to read as musical rather than as a glitch.

Always read this with :attr:`bar_confidence`. 0.0 means "on the
downbeat" only when the confidence is above zero; otherwise it means
the drums never said where the bar starts, which is common.

*Line 134, above `beat_in_bar: int | None = None`:*

Which beat of the bar the last onset was, 0 for the downbeat, or
``None`` when unknown.

*Line 137, above `bar_confidence: float = 0.0`:*

0..1 in how sure the downbeat is. Zero is not a failure: a
four-on-the-floor has no downbeat in its drums, and plenty of music has
no drums at all.

*Line 141, above `key: str | None = None`:*

``"C major"``, ``"A minor"``, or ``None`` — what key the music has
settled into over the last several seconds.

There are two ways to have no key and they mean different things:
``key_uncertain`` False means not enough has been heard yet, and True
means enough has been heard and nothing fits. A mode that recolours on
the key should treat the second as its own state rather than hiding it,
and should not recolour on a low :attr:`key_confidence`.

*Line 150, above `key_confidence: float = 0.0`:*

0..1 in how sure the key is. A relative major and minor share every
note, so a thin win between them is normal and honest.

*Line 153, above `key_uncertain: bool = False`:*

True when enough has been heard and no key fits.

*Line 156, above `@property`:*

── derived geometry ──

*Line 161, end of block:*

── rhythm, in the forms a mode actually wants ───────────────────────────

The raw fields above are the honest ones and they stay. These two are
what almost every caller was going to build out of them, and the reason
they exist is that the raw fields turned out to be easy to get wrong and
therefore mostly went unused: of 52 modes, 40 read no rhythm field at
all, ``flux`` had one reader and ``tempo_bpm`` and ``beat_phase`` two
each — for analysis the widget computes 187 times a second regardless.

Both are safe to read at any frame rate, in silence, under a drone and
before a tempo is established. That is the whole point: the trap they
remove is real and was hit twice while writing the modes that do use
them.

## `Ctx.pulse`

0..1 beat-locked swell — 1.0 on the beat, decaying through the bar.

``beat_phase`` with its footgun removed. The footgun: ``beat_phase``
is 0.0 whenever ``tempo_bpm`` is 0.0, and 0.0 is *on the beat*, so the
obvious ``1 - ctx.beat_phase`` reads as a permanent full-strength swell
during silence, under a drone, and for the first seconds of every
track — exactly the states where the mode should be doing nothing.
Gating on the tempo rather than the phase is the fix, and it has to be
remembered at every call site.

Squared, so the swell sits on the beat and decays through the bar
rather than sweeping linearly between them.

This is the field to reach for when a mode looks twitchy on sparse
material. Onsets are discrete and only exist on the frames where the
peak picker committed; a mode driven only by them coasts in between,
which on a slow track reads as a still picture jerking four times a
bar. ``pulse`` is continuous and fills those gaps.

## `Ctx.drive`

0..1 how percussive the signal is right now.

``flux`` clamped, which is all most callers need. Continuous and
computed per hop, so unlike :attr:`onsets` it is safe to read at any
frame rate and does not depend on the peak picker committing to
anything — it answers "how much attack is in the signal" rather than
"was there a hit this frame".

Use it for rates: how fast something scrolls, spins or spawns. On
material the detector is deliberately conservative about — brushed
drums, a dense mix where nothing clears the adaptive threshold — the
onset path stays quiet while this does not, so the picture keeps
answering to music a listener hears as busy.

## `Ctx.n_bands`

Length of ``bands``. Read this instead of assuming 32.

## `Ctx.n_display`

How many bars to draw.

Defaults to fitting the terminal, so a 200-column window doesn't end up
with ten 20-cell slabs. A user setting overrides it, still bounded by
what the width can actually show — asking for 64 bars in an 80-column
terminal would give you one-cell bars and a worse picture.

## `Ctx.flatness`

Spectral flatness, 0..1 — how noise-like the spectrum is.

The geometric mean of the band magnitudes over their arithmetic mean.
A pure tone puts everything in one band and scores near 0; white noise
or a wall of distortion spreads energy evenly and scores near 1.

This is the only *timbre* measure in the app — everything else here is
level and rough band position, which cannot tell a clean guitar from a
distorted one at the same volume. Clipping and percussive noise both
drive it up, a sustained tone drives it down. ``Chladni Extreme`` uses
it to tell a drum-led groove from a pad.

Cached per frame: it is cheap over 32 bands but several modes may want
it, and a ``Ctx`` is built fresh every frame so the cache cannot go
stale.

## `Ctx.range`

Mean level across a slice of the spectrum, given as fractions.

``ctx.range(0, 0.2)`` is the bottom fifth — the kick drum — whatever
the internal band count happens to be. This exists so plugins never
need to write ``ctx.bands[:6]``.

## `Ctx.scratch`

Per-mode persistent state, keyed and invalidated on resize.

Stale entries for other sizes are dropped rather than the whole dict
being cleared, so a mode holding several buffers doesn't lose the
others every time one of them is rebuilt.

## `Mode`

*Line 315, above `plugin: str | None = None`:*

None for built-ins, otherwise the plugin that registered it

*Line 317, above `hidden: bool = False`:*

Kept out of the picker and out of shuffle, but still registered, still
tested, and still reachable by name — ``spektr --mode "Chladni"``, or by
writing it into the config. Superseded modes live here: the octant
variants replaced their originals in the menu, and putting the pair
side by side there is a choice nobody wants to make forty times.

## `(module)`

*Line 333, above `_LOADING: str | None = None`:*

Set by the plugin loader while a plugin module is executing, so modes get
attributed to their source without the author having to declare it.

## `mode`

Register a render mode.

``name`` must be unique — a plugin cannot silently replace a built-in or
another plugin's mode, because the picker and the saved settings key off
it. Collisions raise, and the loader turns that into a readable message.

``after`` places the mode directly behind an already-registered one in the
picker, instead of at the end. The cycle order is otherwise the order the
mode modules are imported and the order the functions appear inside them,
which puts a variant wherever its *implementation* happens to live rather
than next to the mode it is a variant of: ``Dither Storm`` shares a file
with nothing and landed twenty places from ``Dither``, and ``Tunnel In``
sat four modes past ``Tunnel`` because ``scenes.py`` grew in between.
Moving the functions would drag their private helpers across modules to fix
a menu ordering, which is the wrong thing to refactor for.

An unknown ``after`` appends as usual — a plugin naming a built-in that a
later version renames should still load.

``hidden`` registers the mode without listing it: it stays out of the
picker and out of shuffle, and stays reachable by name. That is what an
opt-in variant wants — the code is still there, still tested, still the
thing a plugin or a config file can ask for, without a menu that offers
the same picture twice.

## `mode.wrap`

*Line 373, above `pending = _BY_NAME[name]`:*

The catalogue seeded this entry so the picker could list the
mode without importing it. Now the real module has loaded,
its own decorator is the truth: copy every field across, not
just the function, or editing a mode's group, blurb or
hidden flag in source would change nothing at all.

*Line 389, above `end = len(MODES) - 1 if MODES and MODES[-1].name == "None" else len(MODES)`:*

keep "None" last in the cycle, however late a plugin arrives

## `(module)`

*Line 401, above `_RENAMED = {`:*

What the subcell variants were called before the (o)/(q) suffix.

A saved config, a preset or a ``--mode`` flag written against an earlier
version still names them this way, and a mode that stops resolving is a
silent fall back to Bars rather than an error anyone sees.

*Line 421, above `CELL_SUFFIX = {"octant": "(o)", "quadrant": "(q)"}`:*

The suffix each cell geometry is shown with.

## `get`

The mode by name, accepting every name it has ever answered to.

Registered under ``(o)`` because octants are the default and what these
modes are designed around — but the geometry is a *setting*, so the same
mode draws quadrants when ``cells`` says so, and someone reading ``(q)``
off the picker has every reason to type it back. Both resolve here, along
with the ``Fine`` names they carried before.

## `label`

The name as the interface should show it, for the live cell geometry.

The registered name says ``(o)``; in quadrant mode the mode really is
drawing quadrants, and a picker that insists otherwise is lying about the
one thing the suffix exists to report.

## `listed`

Every mode the interface offers — everything except the hidden ones.

The picker, the cycle keys and shuffle all go through here, so an
opt-in mode disappears from all three at once while staying available to
``--mode`` and to anything that already has its name.

## `unregister_plugin`

Drop every mode a plugin registered. Returns the names removed.

## `Ctx.bare` (2026-10-03)

True when the **barebones** setting is on (`settings.barebones`); not tied to eco. A mode should draw its plain picture: no rise-ins, glides or
other flourishes. A plugin that ignores it still works; the field defaults to False.

## `DESKTOP_ONLY` gains Gonio Beat (2026-11-06)

New, so the Android picker leaves it out until it is kept. Since 2026-11-07 it runs on `Ctx.hits`, the hit detector's reading (audio/hits.py); the beat ear it was built on is gone.

## The hit helpers (2026-11-07)

For the every-mode rework on the hits (audio/hits.py), done family by family:

- `ctx.hits`: the frame's `HitReading`, or None (react "beat", tests, previews).
- `ctx.drops`: drops heard so far (react hits, `react.Reaction.drops`); compare with the last seen.
- `ctx.hit_env()`: the five band lights (low, bass, mid, high, air), zeros without hits. With a
  tempo, full within `HIT_GRID` (0.15 of a beat) of a beat, fading over `HIT_GRID_FADE` to
  `HIT_OFF_GRID` (0.3) between beats; `HIT_ENV_GAIN` per band (all 1). Every mode that reads the
  lights (spectrum heat, Stereo, Needle, Helix, `hit_post`) plays the beat first: lit as brightly
  between beats, the hats and bass notes buried it (2026-11-26: pop beat contrast 1.24 -> 1.48).
- `ctx.fresh_hits()`: `(band, strength)` for each band whose `band_seq` moved since this mode
  last asked, kept in the mode's scratch, so a mode drawn every other tick still gets every hit.
- `ctx.changed()`: the arrangement changed since this mode last asked.
- `ctx.tone`: 0 dark .. 1 bright, 0.5 without hits.
- `hit_band_of(n)` (`_shared`): each of `n` display bands' hit band, log-spaced 40 Hz-14 kHz.

Without a reading they give nothing, and they forget what they saw, so switching react back to
"hits" starts clean instead of replaying every hit missed meanwhile
(tests/test_react_switch.py flips the setting mid-song on every mode).

## `FLASHES`

The modes that flash a large part of the picture more than three times a second. How it was measured: every
mode drawn at 120x30 on real songs and on a bare kick drum, 30 pictures a second; the light of a block is its
dots' share times their colour. A flash is a swing of 10% of full white, up and back, with the dark side
under 0.8 (WCAG 2.3.1). A mode is in when a quarter of the picture, taken as one patch, flashes more than
three times in a second, or when half of its small blocks (12x5 cells) do. The second rule is the careful
one: blocks may flash at different times. Bars that bounce count, since a tall bar is a lit patch that goes
dark. The numbers are an estimate, so the texts say so. The `(o)` twins are in the set and left out of
the lists people read.
