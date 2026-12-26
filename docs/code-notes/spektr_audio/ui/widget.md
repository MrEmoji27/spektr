# `spektr_audio/ui/widget.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

The visualiser widget.

Renders through ``render_line`` returning ``Strip`` objects rather than
``render`` returning a Rich ``Text``. The old path meant Textual ran the whole
widget through a Rich console render every frame — the cache never helped,
because ``refresh()`` on every tick invalidated it — costing 2-4 ms at
fullscreen no matter which mode was active. Building Strips directly skips that
pass entirely.

*Line 51, above `SLOW_MODE_MS = 11.0`:*

A plugin allowed to eat the whole frame budget would stutter the entire UI,
so anything slower than this gets its previous frame reused on alternate
ticks. cliamp caps Lua plugins at 10 ms for the same reason.

*Line 56, above `IDLE_FPS = 15`:*

The rate the widget idles at, and how long the music has to have been silent
with nothing on screen changing before it does. See ``_pace_idle``. Fifteen
rather than lower, so the first hit after a silence reaches the screen within
a sixty-seventh of a second of the next tick.

*Line 63, above `RAINBOW_SECONDS_PER_CYCLE = 10.7`:*

How long an animated theme's colour loop takes to turn once, in seconds.
Expressed as a duration rather than a rate tied to RAMP_STEPS, so raising
the ramp's resolution for a smoother gradient doesn't also speed up the
animation — the two used to share one constant and silently coupled.

*Line 69, above `TEMPO_REFERENCE = 120.0`:*

The tempo a morph's sweep is tuned for. A faster track crosses the screen
sooner and a slower one takes its time, within the clamp in
:meth:`AudioVisualizer._morph_style`: past a point the sweep is either so
quick it is not one, or so slow that the change arrives in two halves.

## `AudioVisualizer`

*Line 77, above `DEFAULT_CSS = """`:*

background is set from the active theme in _paint_background(); the
value here is only what shows for the instant before the first theme
is applied

## `AudioVisualizer.__init__`

*Line 99, above `self.show_fine = bool(getattr(self.settings, "fine_modes", False))`:*

Whether the picker, the cycle keys and shuffle offer the subcell
variants. Read from the setting at construction and flipped live by
the settings panel; the modes themselves are registered and
selectable either way, so this only changes what is *offered*.

*Line 104, above `self._config_dir = config_dir`:*

where user themes are read from; None means the platform default
from palette.config_dir(). Handed straight to all_themes() so an
injected config root redirects the theme-list read exactly like it
already redirects the writes.

*Line 123, above `self._motion = (`:*

Which motion personality the bars move with — ``snappy`` (the
default tuning) or ``glide`` (pop, swell and float; motion.py). The
setting is validated here rather than trusted, because a config
written by a newer or older build may carry a profile this one
does not know; falling back keeps the widget constructible.

*Line 133, above `self.settings.motion = self._motion`:*

Write the settled name back, so an unclamped Settings handed straight
to the constructor still saves a value the next build will accept —
the same write-back analyser.sensitivity gets two lines above.

*Line 147, above `self._painted_nothing = False`:*

Idle pacing: whether the last direct frame wrote nothing, since when
the widget has been silent and still, and the rate it idled from
(None while not idling). See ``_pace_idle``.

*Line 159, above `self._recent: list[str] = []`:*

The mode shown before this one, most recent first, and the mode
shuffle has already chosen for next. Both are what the window holds
ahead of the menu order; see :meth:`_mode_window`.

*Line 164, above `self._warmer = ModeWarmer()`:*

Draws the window's first frames off the render path, and builds the
morph's mask before the first morph needs it.

*Line 168, above `self._screen = direct.Screen()`:*

The picture's own cells, for the frames that are written straight to
the terminal rather than composed by Textual. See :meth:`_paint`.

*Line 173, above `self._last_onset_seq = 0`:*

Onset counter as of the previous rendered frame, for ``ctx.onsets``.

*Line 178, above `self._unlimited = display_probe.unlimited_fps(int(2 * ANALYSES_PER_SEC))`:*

The rate the user asked for, and the rate we are currently running.
Adaptive pacing moves the second one; the first is what gets saved,
so a slow machine never quietly rewrites the preference — and it is
also the ceiling adaptive pacing is allowed to climb back up to.
"Unlimited" is resolved to a concrete number here, once, and never
again. Everything downstream — the adaptive step-down, the recovery
ceiling, the ``1000 / fps`` budget — needs a finite target, and
keeping the resolution at this one point means none of that had to
learn about the sentinel.

*Line 193, on `self._preview: str | None = None`:*

theme name being previewed

*Line 197, above `self._dissolve_quick = False`:*

Whether this morph runs for the short span. True for the handful of
switches a person made by hand, where waiting out a shuffle-length
morph would feel like the key did nothing.

*Line 201, above `self._dissolve_push = 0.0`:*

What beats landing during this morph have added to its travel. See
``dissolve.PUSH``; reset when a morph starts, carried while it runs.

*Line 204, above `self._eco_bands_were: int | None = None`:*

The last picture drawn, and which mode drew it — the morph needs
both, since a frame is only a stand-in for the outgoing mode if
that mode is the one it came from. See :meth:`_outgoing`.
The band count to put back when eco is switched off again.

*Line 214, above `self.on_mode_disabled = None`:*

called with (mode_name, message) when a mode is disabled

## `AudioVisualizer`

*Line 219, end of block:*

── lifecycle ────────────────────────────────────────────────────────────

## `AudioVisualizer.on_mount`

*Line 222, above `self._warmer.prime(lambda: dissolve.bluenoise.mask(dissolve.MASK))`:*

Build the morph's mask ahead of the first morph. On mount, not in the
constructor: a visualiser that is built and never shown (the tests
make dozens) started a thread that nothing would ever stop, and
twenty of them building the same mask at once starved the one on
screen for ten seconds.

Capture starts after the first refresh (`call_after_refresh(self._start_capture)`, 2026-11-05):
finding the audio devices costs 0.4 s on this thread, and the picture now comes up first. First
frame from process start went from 0.84-1.1 s to 0.65-0.72 s headless. `_start_capture` skips the
start if `capture.stop_asked` (see `audio/capture.md`).

*Line 239, above `self._retime(self.settings.fps, requested=True)`:*

Pass the raw setting, not the resolved rate: ``requested=True``
writes it back to ``settings``, and writing the resolved number there
would silently turn "unlimited" into "144 fps" on first run and pin
the preference to whatever monitor happened to be attached.

## `AudioVisualizer`

*Line 254, end of block:*

── status ───────────────────────────────────────────────────────────────

*Line 282, end of block:*

── modes ────────────────────────────────────────────────────────────────

## `AudioVisualizer.mode_names`

Every mode the picker, the cycle keys and shuffle offer.

Quarantined ones are left out so cycling cannot land you back on
something broken, and hidden ones — the subcell variants — because
they are opt-in. Both are still registered and both still render if
something asks for them by name, which is what ``--mode`` and a saved
config do.

The loadout narrows what is left. It is deliberately the *last* filter
and a purely subtractive one: a name it lists that is quarantined,
hidden or no longer registered does not come back, because the loadout
says which of the offered modes you want, not which modes exist. An
empty loadout means no restriction.

This is the one place the three surfaces agree on what "available"
means — the picker reads it, ``cycle_mode`` reads it, and shuffle
reads it — so the loadout could not narrow one and miss another.

*Line 310, above `return kept or names`:*

A loadout none of whose modes survived is a loadout that would leave
the interface with nothing to offer — no cycling, an empty picker,
a shuffle that cannot move. That is never what the user meant, and
it is reachable without them doing anything wrong: quarantine can
empty a small loadout on its own. Fall back to the full list.

## `AudioVisualizer._mode_window`

The five modes that keep their working memory, likeliest first.

The mode on screen; the one it is morphing out of; the one shuffle has
already picked for next; the one shown before this; then the menu
order from here, which is what the cycle keys reach. It used to be the
menu order alone, which is the one thing shuffle and the picker never
follow -- and the mode just left was the first to be evicted, so going
straight back to it paid for its whole setup again.

## `AudioVisualizer.held_modes`

The modes keeping their working memory now, at most five: the one on
screen and the ones likeliest next. For the settings panel and the help,
so the cap can be seen rather than taken on trust.

## `AudioVisualizer._warm_window`

Have the warmer draw a first frame for every mode the window holds
that has not drawn one at this size. Not the mode on screen, or the
one it is morphing out of: those are being drawn right now.

## `AudioVisualizer.expect`

Name the mode that is coming next, so its memory is kept and its
first frame drawn before it is shown. Shuffle calls this as soon as it
has picked.

## `AudioVisualizer.redraw`

Throw away the cached frame and build the next one from scratch.

For a change that alters how the *current* picture is drawn rather
than what is drawn — switching subcell geometry, say. Without it the
cached strips survive until something else invalidates them and the
setting looks like it did nothing.

## `AudioVisualizer.set_mode`

Switch to a mode by name — including a hidden one, deliberately.

Hiding is about what the interface *offers*, not about what it will
run: a config file or ``--mode`` naming a hidden mode has to keep
working, or hiding one would silently change what someone's setup does.

``dissolve`` morphs out of what is on screen rather than cutting, and
is what every switch a person makes passes — shuffle, the cycle keys,
the picker. ``quick`` shortens the morph to ``FAMILY_SECONDS`` however
far apart the two modes are. ``from_mode`` names the picture to morph
out of when that is not the mode currently running: the picker
previews live, so at the moment its choice is committed the mode on
screen is the one being committed, and the change worth animating is
the one from where the picker was opened.

## `AudioVisualizer._morph_span`

How long the morph that is running lasts.

One of the two lengths ``dissolve`` offers, never anything in between:
a shuffle between two modes of different families is the long one, and
everything else — the same family, or a switch someone made by hand —
is the short one. A keypress that starts a morph the length of a
shuffle would feel like a key that did nothing.

## `AudioVisualizer._morph_style`

How this frame of the morph should move.

The sweep is shortened inside one family — the two pictures are nearly
the same shape and that morph is the short one — and shortened again
by a fast tempo, so the change crosses the screen in time with the
music rather than to a schedule of its own. The bands go in as they
are and the morph reorders its own sweep with them: the loud parts of
the picture set off first. And the new picture enters the way its
family moves, rather than every switch arriving in one order.

*Line 474, above `return dissolve.Style(`:*

The 0.5.5 morph, kept as a choice: both pictures bent onto each
other's shape while the dots swap behind one sweep, in the swap
window it shipped with.

*Line 483, above `incoming = mode_registry.get(self.mode_name)`:*

The incoming picture arrives the way its family moves: bars rise,
particles burst out, a field ripples. See dissolve.ENTRANCES.

*Line 487, above `return dissolve.Style(`:*

One front and nothing else moving: the pictures are not bent onto
each other (``travel``), which was most of a morph's cost and most
of what made it read as a mess.

## `AudioVisualizer._start_morph`

Begin morphing out of ``source``'s picture into the current mode.

``source`` is normally the mode running now, and the frame it drew is
the picture being carried into the new one. It is not always — the
picker commits a mode it has already previewed, so what it morphs out
of is the mode the picker was opened on, which nothing has drawn
recently. Then there is no frame to hold and the outgoing mode is
redrawn live for the length of the morph, which is what a morph out of
a picture that is not on screen costs.

## `AudioVisualizer.preview_mode`

Show a mode without committing to it — for the picker.

Instant, and deliberately: arrowing down the list changes modes faster
than a morph lasts, so every one of them would start a morph that the
next keypress would cut off. The morph belongs to the choice, not to
the browsing — see :meth:`commit_mode`.

## `AudioVisualizer.commit_mode`

Keep the previewed mode. ``dissolve`` morphs into it from where the
picker was opened, which is the change the commit actually makes.

## `AudioVisualizer.cycle_mode`

*Line 551, on `i = 0`:*

current mode was just quarantined out of the list

## `AudioVisualizer`

*Line 571, end of block:*

── themes ───────────────────────────────────────────────────────────────

## `AudioVisualizer._paint_background`

Fill the terminal with the theme's own background colour.

Left to Textual's ``$background`` the widget shows through to whatever
the terminal is set to, so a dark theme over a light terminal is a
light rectangle with coloured bars on it. A theme names its background
for a reason — vantablack means black, gruvbox means #282828 — and the
cells the modes leave blank should be that colour, not a guess.

## `AudioVisualizer.preview_theme_object`

Show a ``Theme`` that isn't in the registry yet — the editor's draft.

``preview_theme`` takes a *name* and looks it up, which a theme being
invented does not have. Same restore path though: the name of whatever
was showing is stashed on ``_preview``, so cancelling out of the editor
goes through ``cancel_theme_preview`` unchanged.

## `AudioVisualizer`

*Line 665, end of block:*

── audio tuning ─────────────────────────────────────────────────────────

*Line 677, above `def set_sensitivity(self, value: float) -> float:`:*

Absolute setters, for the settings panel. The nudge pair above is what
the [ ] and g G keys use; a panel showing a value needs to be able to
put it somewhere specific rather than only step it.

## `AudioVisualizer.set_motion`

Switch the motion profile, live — the settings panel's motion row.

Returns what was taken (the clamped name), so a row can show the
settled value rather than the ask. The springs are retuned in place
rather than replaced: position and velocity survive, so toggling
mid-song eases into the new character instead of resetting the bars.

*Line 710, above `self._strips = None`:*

The picture is about to move differently; a cached frame built
under the old profile is stale by definition.

## `AudioVisualizer.set_morph`

Choose how a switch between modes is drawn -- the settings panel's
morph row. ``clean`` is one front in the incoming family's gesture;
``classic`` is the 0.5.5 morph, which bends the two pictures onto each
other. Takes effect from the next switch; returns what was taken.

## `AudioVisualizer.set_transparent_background`

Leave empty cells to the terminal, or paint the theme into them, live.

The settings panel's background row. The palette rebuilds its styles
on the spot and the cached frame is dropped, so the very next frame
goes out with the new backgrounds rather than one built under the old
styles. The widget and screen backgrounds are left as they are either
way: Textual draws a Line-API widget's lines as they are handed over,
so those colours never reach a visualizer cell — they only fill space
no widget covers.

## `AudioVisualizer`

*Line 750, end of block:*

── frame loop ───────────────────────────────────────────────────────────

## `AudioVisualizer._new_springs`

Three springs tuned to the current motion profile.

One factory rather than three call sites, so a profile change can
never leave the main spring and the stereo pair disagreeing about
what character they are in.

## `AudioVisualizer._resize_bands`

Rebuild the smoothing state for a new band count.

Silent frames carry the same length as live ones, so this only runs
when the setting actually changes — not every time the music pauses.

*Line 770, above `self._mode_state.clear()  # cached geometry is sized for the old count`:*

*Line 773, on `self._mode_state.clear()`:*

cached geometry is sized for the old count

## `AudioVisualizer.set_bands`

Change how many bars are drawn, live.

One control, two mechanisms. Up to the analyser's native resolution the
modes simply draw fewer bars out of the same analysis; past it, the
analyser resolves more bands for real. ``0`` fits the terminal width.

## `AudioVisualizer.unlimited_info`

``(resolved fps, detected Hz or None)`` for the settings row.

The row shows both because they are different failures. A probe that
returns a plausible-but-wrong number and a probe that fails and falls
back to 60 produce the same *rate*, and a user on a 165 Hz panel who
sees "display rate unknown" can report the one fact needed to fix it.

## `AudioVisualizer.affordable`

Whether ``name`` has drawn inside the frame budget at this size.

A mode nobody has drawn yet counts as affordable: refusing to try it
would mean eco silently shrinking the roster to whatever happened to
run first.

## `AudioVisualizer._apply_eco`

Put the frame rate and band count where eco wants them.

Retiming needs a running app; the settings panel is also built and
checked without one, so a setter called there changes the setting and
leaves the clock alone rather than raising.

## `AudioVisualizer._apply_eco_now`

*Line 842, above `if self._idle_from is not None:`:*

Bands first, then the clock: retiming is the part that needs a
running app, so doing it last means the band count still follows
when the panel is built without one.

*Line 846, above `self._fps, self._idle_from = self._idle_from, None`:*

Eco decides from the rate the widget really runs at, not the
idle one it is sitting at for the moment.

## `AudioVisualizer._retime`

Re-pace the render timer.

``requested=True`` means this came from the user (a flag or a keybind)
and should become the new saved preference. An adaptive re-pace does
not touch ``settings`` — persisting it both eroded the user's setting
across sessions and made the recovery branch in ``_tick`` unreachable,
because the ceiling it compares against had just been lowered to match.

A requested rate is saved *as requested*, so the unlimited sentinel
stays a sentinel in the config file; only the resolved number reaches
the timer and ``_target_fps``.

*Line 878, above `self._idle_from = None`:*

A rate someone asked for wins over the one idling would have
gone back to.

## Do not replace the tick timer lightly (2026-12-21)

Textual's `Timer._run`, when a tick runs over its slot, drops that slot and the next one too: at 30
ticks a 34 ms paint is followed by the next one 100 ms after it began. Breakers and Lighthouse sit
at that line. Two ways round it were tried and taken out the same day. One `set_timer` a tick: a
one-shot due in under a microsecond never fires, the picture froze and 69 modes after it never
drew. One fresh `set_interval` a tick: ticks multiplied, to 450 a second, and then the app starved;
why was not traced. A short run of a few modes passed both times. Only the run of all 106 showed it.


*Line 896, above `if len(frame.bands) != len(self._spring.x):`:*

The band count is settable at runtime, so the springs have to follow
the analyser rather than a module constant. Cheap to check, and the
alternative is a shape mismatch the moment someone changes it.

*Line 902, above `punch = {}`:*

Motion profile: glide spreads each hot band into its neighbours before the springs see it;
snappy feeds the raw spectrum straight through. The rest of glide is in ``Spring``.

*Line 946, above `if self._frame % 30 == 0:`:*

Twice a second, see whether a mode the window holds needs its first
frame drawn -- after a resize every one of them does. Cheap when
there is nothing to do: five dictionary scans.

*Line 955, above `if self._idle_from is None and self._frame % 45 == 0 and self._build_ms is not None:`:*

Pacing is safe to adapt now that the physics is expressed in seconds —
changing fps no longer changes how the animation feels, only how
finely it is sampled. That was not true before.

*Line 961, above `self._retime(self._fps - 6)`:*

6 rather than 10: with a coarse step the pacer can only ever
sit on multiples of ten, so a machine that comfortably holds
54 gets dropped to 50 and one that wants 48 lands on 40.

*Line 968, above `cost = self._mode_ms.get(self.mode_name, 0.0)`:*

A mode that can't hold the budget gets its previous frame reused on
alternate ticks rather than dragging the whole UI down with it. The
motion physics is unaffected — it's integrated in seconds, so this
halves the sampling rate and changes nothing else.

Not under pixels. There the picture schedule (`_pic_early`, `_pic_fps`, the pacer) already
decides which tick paints. Halving on top cut it twice: the fine scenes came out at 15 pictures
a second at 30 ticks with the main thread two thirds idle (2026-12-03, 190 x 50, sixel 2x,
`tick_prof` probe). Test: `test_a_slow_mode_under_pixels_is_not_halved_again`.

## `AudioVisualizer._pace`, under pixels

At the picture floor and still over budget, the ticks go straight to the floor, not six down.
A tick past the picture rate draws nothing under pixels, and a tick gap shorter than the paint
makes the timer skip slots: Breakers at 48 ticks with a 22 ms paint gave 18 pictures. Six down
per 45 ticks, at 30 to 50 ticks a second, took seconds to settle after every switch. The other
half is in `set_mode`: a switch under pixels starts the ticks again from the target, so a fast
mode after a slow one does not climb back six at a time.

Measured after (same probe): Lanterns, Skyline, Lighthouse, Breakers, Vinyl, Accelerando,
Spider Lily, Higanbana all 27 to 30 pictures a second (cap 30), main thread 45 to 75% busy.
Before: 15 to 30. Scatter 59, Night Train 40, unchanged.

*Line 975, on `return`:*

last frame is still on the screen, untouched

## `AudioVisualizer._pace_idle`

Slow down while nothing is playing and nothing is moving.

People leave spektr open. In silence most modes settle into a still
picture, and the widget went on drawing it sixty times a second -- a
mode, a picture, a diff -- to write nothing at all. Once the gate has
been shut *and* the painter has written nothing for :data:`IDLE_AFTER_S`,
the timer drops to :data:`IDLE_FPS`. The first sound, or anything
changing on screen (a mode that animates in silence, a switch, a theme)
puts the rate back exactly where it was.

Only while painting directly, because only then is "wrote nothing"
known; under Textual, with a panel up, the rate is left alone.

## `AudioVisualizer`

*Line 1012, end of block:*

── painting ─────────────────────────────────────────────────────────────

## `AudioVisualizer._animate_ramp`

Spread one full spectrum across the width.

Only animated themes (``theme.animated``) call this. The steady flow
over time comes from rotating the palette's colour loop (see the
``set_phase`` call in ``_build``); here we only add the per-column
offset that lays the rainbow across the bands instead of leaving it a
single hue. Applied to both the foreground and background index so
fg/bg pairs stay coherent.

Rounded rather than floored: floor sends every column in a
``RAMP_STEPS/w`` span to the *same* bucket, so at a wide terminal
(say 200 columns against a 64-step ramp) each colour visibly held for
three-odd columns before jumping to the next — a staircase, not a
gradient. Rounding centres each bucket's span on the column nearest
its true position instead of always taking the low end, which is the
difference between a smooth sweep and a visibly pixelated one at the
ramp resolutions this actually runs at.

Only shifted where ``codes`` is not blank. make_strips run-length
encodes on colour-index *changes*, and a bar mode's empty space above
the bars is normally one constant index per row — courtesy of a
vertical gradient that doesn't vary with column — so it collapses to
one Segment no matter how wide the terminal is. Shifting blank cells
by column too broke that for no visible gain: a space has no glyph, so
its colour is never seen, but make_strips still had to build a
Segment and look up a Style for every one of those invisible slivers.
Profiled on Bars at 400x100: a quiet signal (6% of cells lit) still
cost 4.3 ms in make_strips before this — the same as loud (89% lit) —
because *every* row was fully fragmented regardless of how much of it
was actually visible. Masking dropped the quiet case to 1.1 ms; loud
is now the expensive case (6.8 ms) instead of every frame paying
loud's price. That constant tax was also large enough on its own to
occasionally trip the adaptive frame-rate guard below, which reads as
a stutter that then "catches up" once the average recovers — exactly
the symptom reported, and tracking real visible cost instead of a
flat per-frame cost is what removes it, not just makes it smaller.

## `AudioVisualizer._render_mode`

*Line 1113, above `self._warmer.claim(name)`:*

A warm-up of this mode may still be drawing into the same scratch.

*Line 1119, above `out = validate(out, w, h)`:*

only plugins pay for validation; built-ins are covered by the
test suite, and this turns a crash deep inside the strip
builder into a message naming the plugin that caused it

## `AudioVisualizer._outgoing`

The outgoing mode's picture: live if it fits, frozen if it does not.

Both modes have to be drawn for the length of a dissolve, so a pair of
expensive ones costs the sum of the two. Measured on the worst pair at
400x100 that is 39 ms a frame — the app drawing at 25 fps for the whole
0.6 s. When the pair does not fit the frame budget the outgoing mode's
last frame is held instead: it stops animating while it fades, which
over half a second reads as a still layer dissolving away rather than
as a stutter across the whole screen.

*Line 1151, above `if self._same_family(name, self.mode_name) and pair <= budget * 2:`:*

Within a family both pictures are the same kind of thing and both
are reacting to the same music, so the outgoing one keeps drawing:
its bars go on bouncing while they become the new shape. Freezing it
there would stop motion the eye is already following. Family modes
are the cheap ones, so this is affordable; if the pair really cannot
keep up the frozen frame is still the fallback below.

*Line 1163, above `return self._render_mode(name, frame, w, h, onsets)`:*

The terminal was resized mid-dissolve, so the held frame is the wrong
shape to blend against; drawing it live is the only correct answer.

## `AudioVisualizer._picture`

This frame's arrays: the mode, the morph, and the animated ramp.

The picture, with nothing done about how it reaches the terminal —
which is what the two painters below differ on, and the only thing
they differ on.

*Line 1181, above `onsets = max(0, frame.accent_seq - self._last_onset_seq)`:*

Difference the onset counter once, here, rather than in every mode
that wants beats. Clamped at zero because a restarted analyser hands
back a counter that begins again from nothing, and a negative delta
is not a burst of beats played backwards.

The accented counter, not the raw one: the detector hears every hat
and ghost note, and a mode handed all of them spends most of its
beats on the background. See spektr_audio.audio.accent.

*Line 1201, above `if onsets:`:*

A beat landing mid-morph shoves the shapes on: the change
lands with the music rather than to its own schedule. Only
the travel — the handover keeps its own clock, or a beat
would swap the colours before the shapes had met.

*Line 1226, above `clear = bidx == 0 if bidx is not None and self.palette.transparent else None`:*

animated themes flow their colour ramp. The palette is rotated to the
current point on its loop — a fractional phase, so the colours glide a
fraction of a step each frame instead of jumping a whole step — and the
per-column offset spreads the spectrum across the bands. This runs
each frame, so the rainbow drifts live.
Which backgrounds are the ramp's floor has to be decided on the
mode's own indices: the animation below shifts them by column, after
which index 0 no longer means "nothing here".

*Line 1239, above `self._screen.forget()`:*

The colours moved under keys that did not: whatever is on screen
was drawn in the ramp's last position, so it all goes out again.

## `AudioVisualizer._direct_region`

The part of this widget the chrome is not sitting on.

The visualiser fills the whole screen and the header and footer are
painted *over* it, so its own region includes their rows. Writing
straight to the terminal across all of it wipes them out, which is
what happened: the chrome vanished a frame after it was drawn. Whatever
else the screen holds is measured here and kept out of.

*Line 1279, on `if r.y <= region.y:`:*

docked above the picture

*Line 1281, on `elif r.y + r.height >= region.y + region.height:`:*

and below it

## `AudioVisualizer._painting_directly`

Whether the picture can go straight to the terminal this frame.

Only while the picture is the only thing on screen: a picker or a
settings panel is docked over it and a banner floats above it, so
anything Textual has put there is Textual's to keep. Banners are spektr's own
widgets now, not Textual notifications, so the check is `app.banners_up` as well as
Textual's `_notifications` (see [`banner`](banner.md)).

## `AudioVisualizer.mini_frame` (2026-10-03)

The current mode drawn small (a banner's width by `banner.MINI_ROWS`) in the current
theme, as Textual strips, for a banner's mini view. It builds its own `Ctx` from the same
live audio as the big picture, but keeps apart from it: its own scratch state (a mode's
`ctx.scratch` throws away entries for other sizes, so sharing would thrash both), the
lyrics view asked with `tick=0.0` so the lyrics clock is not moved twice a frame, no
quarantine, no timing stats, no warmer. One render per visualiser frame per size
(`_mini_cache`), however many banners ask. A mode that raises at that size, or averages
over `MINI_BUDGET_MS` (3 ms), is skipped for the session (`_mini_skip`) and the banner
falls back to its strip. The first `MINI_WARMUP` (5) renders of a mode are not counted: many
modes build lookup tables on their first frame, and one slow setup frame used to skip a mode
for good (Locket Beat measured 13 ms first, about 1 ms after). Measured at 0.35 to 0.6 ms for Bars, Scope, Plasma, Radial,
Fireworks, Tunnel, Matrix and Kaleidoscope at 49 by 3.

## `AudioVisualizer.banner_feed` (2026-10-03)

What a banner needs to play the mode: the mode's group, the smoothed bands, the
wave (the trace if there is one, else the analyser's), their mean, a beat pulse
(`(1 - beat_phase)²`, 0 with no tempo) and the palette. Read 20 times a second by
each banner on screen; it copies nothing. Transparent
backgrounds are left out too — there a cell that names no colour is
meant to show the terminal's own through, and that is a rule Textual's
renderer owns.

## `AudioVisualizer._paint`

Draw the frame, directly or through Textual.

The two paths are exclusive per frame: Textual composes the whole
screen whenever it paints, so letting it paint a frame and then writing
over it from here would be paying twice for one picture.

*Line 1319, above `self._direct = direct`:*

Handing over either way, whatever is on screen is not what the
next frame is about to draw.

## Pixels: `_paint_sixel`, `_sixel_scale` (2026-11-07)

With the pixels setting on sixel, and the terminal having said it draws sixel and how big a cell is
(`app.termcaps`), `_paint` asks `_sixel_scale` for 2 and draws the picture at double detail:
`_picture(2)` hands every mode twice the columns and rows. Morph and ramp run on the bigger arrays
the same way. `_rows` cuts the region's rows out at either scale.

`_paint_sixel` sends the frame as sixel (render/sixel.py). Rows a banner sits on, and the
terminal's last row, go as text: folded back with `sixel.halve`, with the banner's own cells left
alone. Every unbroken run of the other rows is one image. Before 2026-11-07 a banner sent the whole
frame to text, and a banner shows for seconds after every mode change.

Three things keep it honest:

- A mode that draws more than dots at double detail goes into `_sixel_text`, is drawn again at
  single for that one frame, and stays text. Bars in silence draws nothing, so it counts as dots
  until it draws its first bar.
- A paint (mode, image, write) over `SIXEL_DOUBLE_MS` (30, under the 33 ms between two pictures
  at `SIXEL_FPS`) for `SIXEL_SLOW_FRAMES` (15) frames running steps the mode down: fine to double
  (`_sixel_coarse`), double to single (`_sixel_single`). Not judged mid-morph. It was 20 ms until
  2026-11-29: Breakers paints at fine detail in 20.4 ms median on an idle PC (Accelerando
  17.3, Lighthouse 17.0, Lanterns 16.1; at double all under 8), so fine scenes dropped and stayed.
- `_retry_detail` (from `set_mode` and `expect`): a step down lasts one visit. It forgets the
  stale finer copy of the mode's memory too.
- Lines handed over as text (`Ctx.overlay`, lyrics) cannot be written on an image: `_paint` sends
  such a frame as cells, and the mode goes into `_sixel_text`. Before 2026-11-29 it went as an
  image and Lyric Line, Lyric Gonio and Hollow showed no words.
- `_lyrics_view` takes a lyric mode out of `_sixel_text` on a new song or state, so a "searching"
  message does not keep the words in text.
- At most `_pic_fps` images a second: `SIXEL_FPS` (30) through a switch, up to `SIXEL_FPS_HELD`
  (60) once a mode is held and its picture fits. A tick that sends nothing hands its time on
  (`_dt_owed`), so modes that move by `ctx.dt` keep their speed.

Choosing pixels again clears both sets. A mode that changes size mid-song (pixels on or off, or
dropped to single) has to cope with a new `ctx.w`. The test that flips every mode between sizes
on one state dict says they all do.

## `AudioVisualizer.note_textual_paint`

Textual has painted over the whole screen; forget ours.

Called by the app after its own display pass: whatever it drew is on
top of the visualiser's cells now, so the next direct frame has to draw
all of them again rather than the ones that changed.

## `AudioVisualizer._invalidate`

Both painters' caches: the strips Textual holds, and our cells.

Anything that makes the cached frame stale — a new picture, a different
theme, another size — has to make it stale for both, or the one that
was not invalidated goes on drawing under the old one.

## Eco: auto (2026-09-29)

`settings.eco` is `auto`, `on` or `off`. In `auto` the widget owns a `Governor`, a
`MachineLoad` and a CPU mark. Every `EVAL_S` (2 s) `_tick` calls `_govern`, which reads
spektr's own CPU share (process CPU seconds over wall seconds), the machine's busy share,
the power state, and whether the last frame build was over half its budget, and asks the
governor. When the level changes, `_apply_governor` sets `_target_fps` (the ceiling the
existing +6 ramp in `_tick` climbs to, so speeding up is gradual and slowing down is
immediate) and shows a banner once when crossing into or out of eco. `eco_active()` is true for
`on`, or for `auto` at eco level or lower, so shuffle keeps away from the heavy modes when
the machine asked for that. Turning eco off or on resets the governor and puts the ceiling
back to what the user asked for. `eco_label()` and `eco_status()` feed the settings row.

### Hardening pass (2026-09-29)

Found by reading and by failing tests, not by a user report:

* `_ceiling(fps)` is the one place that knows the frame-rate cap for each eco choice
  (`on` is 30, `auto` is the governor's level, `off` is none). `_retime(requested=True)`,
  `_apply_governor` and `_apply_eco_now` all go through it, and `_pace_idle` caps the rate
  it goes back to, so no path steps over the ceiling. The idle memory (`_idle_from`) is
  lowered too when the ceiling falls while idle.
* Eco `on` used to leave `_target_fps` at the user's rate, so the "speed up when frames
  are cheap" ramp in `_tick` climbed straight back from 30 to 60. It also only applied when
  toggled in settings, never at startup. `on_mount` now applies a saved `on`.
* Eco cuts the bar count in the same `Settings` object the file is written from. The user's
  number is remembered on the settings object as `_bands_kept` and `config.save` writes that
  number, so quitting under eco no longer saves 12 for good. `set_bands` by hand (not
  `eco=True`) drops the memory, so a bar count you pick under eco is the one that is kept.

## Barebones strips the extras (2026-10-03)

One switch makes the app plain, and it is not eco. When
`settings.barebones` is on: `_start_morph` does nothing, so a mode change is an instant cut;
`mini_frame` returns None, so banners get no mini view; and every mode gets `ctx.bare=True`,
which the lyric modes read to skip their motion. It was first wired to `eco_active()`; it got its own
setting the same day, so eco's auto easing on battery never takes
the extras away. Eco itself still only changes the frame rate, the bars and shuffle's pool.

## `AudioVisualizer._dress_chrome` (2026-10-03)

Called from `_paint_background`, so on every theme apply and preview. Unless the theme is
**auto**, it registers `banner.chrome_theme(palette.theme)` as Textual's `spektr` theme and
switches the app to it (or refreshes the CSS if it is already on), remembering the Textual
theme the app had (`_chrome_was`). Under auto it puts that theme back. See `ui/banner.md`.

## The direct writer drew one row low (2026-10-03)

The error banner sat a little off the footer. It was not the
banner. `_paint` placed the direct writer at `_direct_region()` (the rows the header and
footer leave free, starting at screen row 1 with the header up) but handed it the whole frame,
whose row 0 belongs under the header. So with no banner up every row sat one row too low and
the last frame row went past the footer. A banner switches painting to Textual, which puts
row `i` on row `i`, and the picture jumped up a row: the Falling Bricks floor lifted off the footer.
Now the frame is cut to the free rows (`rows = slice(top, top + region.height)`), the same
for `cidx`, `bidx` and `clear`, so both painters agree. Test:
`test_direct_writer.py::test_the_direct_writer_puts_every_row_where_textual_would`.

## The direct writer goes round banners (2026-10-03)

`_painting_directly` no longer stands down for `app.banners_up`, only for `app.banners_moving`:
a banner sliding in or out, shaking, or not fully opaque, when Textual has to blend it over the
picture. A settled banner is just a rectangle: `_skip(region)` turns `app.banner_regions()` into
a mask of the direct region and `_paint` passes it to `Screen.frame`. `note_textual_paint(update)`
forgets only the spans a partial Textual update painted (see `render/direct.md`, "Going round a
banner").

## Nothing is built under the splash (2026-11-06)

`_tick` returns after stepping the springs while `app.splash_covers` (the splash up and not yet
leaving): the splash draws from `_spring.x`, the picture underneath cannot be seen. It built a
whole mode frame a tick for the second the splash is up. `_under_splash()` wraps the lookup,
because a bare widget in tests has no app and `self.app` raises.

## React (2026-11-07)

`_tick` calls `self._reaction.step` (spektr_audio/react.py) just before the springs, with the
`react` setting and `Analyser._band_hz`. Both `Ctx` builds take `onset_seq`, `onset_strength`
and `flux` from the reaction, and `onsets` is differenced from `_reaction.seq`, not
`frame.accent_seq`. With react "beat" they are the beats it took (react.py), once a beat. `ctx.hits` carries the
frame's hit reading.

## Text frames wait on a backlog (2026-11-07)

`_paint` skipped a tick for pixels when more than `SIXEL_BACKLOG` (1) writes waited in Textual's
writer queue, but a direct text frame was built and written regardless, so at unlimited fps on a
slow terminal the queue and the lag grew without end. Now before a direct text frame is built,
`_terminal_busy(TEXT_BACKLOG)` (more than 2 writes waiting; `_terminal_busy` takes its limit as an
argument) draws nothing this tick and hands its time on (`_dt_owed`), exactly as the sixel branch
does. What is drawn is unchanged. Test: `tests/test_backlog.py`.

## No Textual repaint while the direct writer owns the picture (2026-11-08)

`_refresh_unless_direct` replaces `refresh()` in `set_mode`, `apply_theme`, `preview_theme_object`,
`set_bands`, `set_motion`, `set_transparent_background` and `redraw`; `mode_name` is
`reactive(..., repaint=False)`. Before, a mode or theme switch while painting directly drew one
full Textual frame (single detail) and then the direct writer's full frame (double detail, sixel)
over it a tick later: two different pictures one vsync apart, which is a flicker. Now `_invalidate`
alone forces the next direct frame full. When Textual owns the screen (overlay, splash, moving
banner, transparent) the refresh still goes out. Left as is: a theme change still repaints the
chrome through CSS, which is meant. Test: `tests/test_direct_refresh.py`.

Not fixed, on purpose: a clean morph at double detail sends 100-160 KB a tick for about 0.3 s.
`TEXT_BACKLOG` keeps the queue from running away; making it smaller would change the look.

## Comments moved 2026-11-09 (fewer-comments sweep)

### mode_name

A plain value, not a repainting reactive: the picture is painted every
tick either way (directly or through Textual), so Textual's automatic
repaint on change would only add a full single-detail frame over the
direct (double-detail) one on every switch.

### AudioVisualizer.__init__

What the modes' hit effects fire on, and the hits into the bars: react.py.

Pixels (render/sixel.py): the modes seen drawing more than dots, which stay at one
braille cell per cell; the ones too slow at fine or double detail, which get pixels a detail
down for that visit; and the lyric mode, song and state last drawn (`_lyric_seen`).

### AudioVisualizer.on_mount

Finding the audio devices takes 0.4 s, on this thread (COM, see capture.md). After the
first refresh, so the picture is up first and the sound follows.

### AudioVisualizer._tick

A tick that drew nothing (pixels wait for their turn) owes its time to the next picture,
so modes that move by ``ctx.dt`` keep their speed.

Under the splash nothing shows: keep the springs moving (the splash draws from them)
but build no picture. It cost a whole mode frame a tick for the second it is up.

### AudioVisualizer._apply_governor

the timer needs a running app; on the way out it is gone

### AudioVisualizer._render_mode

More than dots at double detail, or lines handed over as text (`Ctx.overlay`): this mode is
text, until pixels change; a lyric mode until its next song or state (`_lyrics_view`).

### AudioVisualizer._judge_double

A fine or double paint took ``ms``: ``SIXEL_SLOW_FRAMES`` slow ones running and the mode
gets pixels a detail down instead (until the next visit, `_retry_detail`). Not judged mid-morph: two
modes are drawing then.

### AudioVisualizer._retry_detail

A step down lasts one visit. Forgets the stepped-down mark, the stale finer copy of the mode's
memory and its warm sizes. Called for the mode being switched to and the one being warmed.

### AudioVisualizer._picture

This frame's arrays: the mode, the morph, and the animated ramp.

``scale`` 2 draws it at double detail (pixels, render/sixel.py): twice the columns and
twice the rows, so four braille cells to one terminal cell.

The accents alone, counted every frame too, for the beat-only families (react.py): kept
apart, so switching between a JP mode and any other never hands over a burst.

### AudioVisualizer._painting_directly

A sliding banner hands the picture to Textual, which draws it as text: with pixels on
that flipped the whole screen from pixels to braille and back for up to a second at
every mode change (2026-11-07, measured: 20-54 frames). Pixels keep painting; the
banner's cells are left to Textual as always (``_skip``).

### AudioVisualizer._paint

Through Textual too: its own writes queue the same way, so no new frame onto a
backlog (the stress test saw the queue at 22-29 here, 2026-11-07).

Pixels go out at most SIXEL_FPS a second, and never onto a backlog: a frame the
terminal has not taken yet means it is behind, and another would only add lag. This
tick draws nothing and hands its time on.

A direct frame waits the same way, before it is built: at unlimited fps on a slow
terminal the writer queue grew without end, and lag with it. Pixels on or off: a
text mode with pixels on writes text too. This tick draws nothing and hands its
time on, exactly as the sixel branch above does.

A double-detail frame that goes out as text after all. Dots fold to one cell per
cell; anything else (a mode just found to draw text) is drawn again at single.

Back from pixels to text: the writer's record of the screen is the text before the
image, so forget it and write every cell, which also covers the image.

One write, so one queue entry: begin/payload/end were three, and the queue
filled three times per paint while the terminal drew (queue max 7-8).

### AudioVisualizer._sixel_wanted

Pixels asked for, and the terminal said it draws sixel and how big a cell is.

False inside screen or zellij, where sixel does not reach the real terminal
even when DA1 still says sixel. tmux answers DA1 for itself, so there the
terminal's own answer is trusted.

The terminal's half of the question is `termcaps.takes_pixels`, which the settings row asks too: with
sixel picked in a terminal that does not draw it (Alacritty, GNOME Terminal) the row says so, where
it used to say "sixel" over a text picture.

### AudioVisualizer._paint_kitty

The same frame by kitty's protocol (`render/kitty.py`). `_paint_sixel` hands over to it, so pacing, detail
and morphs are shared. The picture lies under the cells: they are blanked with the terminal's own background
once, and again only where Textual painted (`Pictures.dirty`). `_drop_kitty` takes it away before text, on
leaving, and when Textual draws the picture itself. Real-text lyrics stay off with it.

### AudioVisualizer._terminal_busy

Whether writes are still queued for the terminal (Textual's writer thread) past ``limit``:
with sixel frames of 20-60 KB, Windows Terminal fell 13 writes behind at 24 a second
(2026-11-07).

### AudioVisualizer._paint_sixel

The frame as sixel (render/sixel.py), if it is made of dots; False to use text.

``scale`` 2: the frame is at double detail, two rows and columns to a cell. ``_paint``
keeps this to ``SIXEL_FPS`` a second: a sixel frame costs the terminal far more than a
text one.

Banners (``skip``) are cut around, not given whole rows: rows with the same banner cells
form a group, and each run of free columns in a group is one image, so the picture runs
right up to the banner's edge. The terminal's last row goes as text (a sixel image ending
there leaves the cursor below it and the screen scrolls).

Each image goes onto cells first blanked in the theme's background, with that background
the current colour: Windows Terminal fills a sixel's unset pixels, and any cell the image
leaves alone, with the current background, not with colour register 0. Without it the
picture had black bands wherever the last text written left the colour at default.

No banner: one image, no row grouping. Same bytes as the loop below.

Whatever text the writer had sent is under the images now.

### AudioVisualizer._refresh_unless_direct

Ask Textual to repaint, unless the direct writer already owns the screen.

A mode/theme change while writing directly must not also repaint
through Textual: the compositor would draw the picture at single
detail over the direct (double-detail sixel) one for a frame, then
the direct full repaint overwrites it. Invalidating alone is enough
then (the next direct frame is full); when Textual owns the screen
(a panel is up, the splash covers, banners are moving, background is
transparent) the refresh still goes out.


## `_sixel_wipe`: blank the cells once, not every frame (2026-11-14)

Every sixel frame used to go out as: erase each row (ECH), then the image. Between the two the
picture is blank. Synchronized output (2026) is meant to hide that. Windows Terminal gives up on
it after 100 ms (`Renderer::_synchronizeWithOutput`), and then paints whatever is there.

Windows Terminal does not need the erase. Its sixel parser keeps the image in a buffer and writes
it to the screen in one go at the end of the sequence. With background fill asked for (P2 = 0, as
we send) every pixel of the rectangle is set, so the new image replaces the old one whole. The
image is drawn over the cell's text, so old text under it does not show.

So in Windows Terminal the cells are blanked only for the first image after text, or when the
region changes. Every other terminal keeps the erase before every image: not read, not tested,
not changed. Each frame is also about 700 bytes shorter at 190x50.

Honest note: on a steady picture the probe saw no blank from this before the change either
(0 in 2,000 grabs). It closes a hole seen in the terminal's source, not one caught on screen. The
band that was caught on screen is the banner one: see `_render_spans_only` in app.md.

## One write: `ride_along` (2026-11-15, drawing core stage 1)

Seven reports of tearing, six fixes, each a new rule about who may write when. The core was upgraded
instead of patched. The cause under all of them: two writers, two writes. Textual paints over
picture cells in its write. We put the picture back in ours, a tick later. Between the two the
terminal shows Textual's copy: text at single detail where pixels were.

Now there is one write. Textual's frame is `begin marker, its bytes, end marker`. `Spektr._end_update`
runs just before the end marker and calls `ride_along`. That puts the picture's cells back, bare
(no markers of our own: an inner end marker would close Textual's frame early). The writer queue
already holds begin to end as one entry (`_coalesce_sync_frames`). So the terminal gets Textual's
paint and our repair as one frame, and never shows the first without the second.

What goes back comes from `_shown`: the arrays of the last frame we put up. The mode is not run
again, so its clock does not move.

- Text: Textual's spans were forgotten (`forget_spans`), so `Screen.frame` emits just those cells.
- Pixels: `_paint_sixel(..., rows=)` encodes one image of the rows Textual touched, first row to
  last. A full repaint sends all rows. The pixel clock (`_sixel_t`) is left alone: a repair is not
  a frame.
- A paint that touched no picture cell (the header, the footer) sends nothing.
- No ride when the region moved, when Textual owns the screen (panel, splash), or before the
  first frame. Then the next tick draws, as before.

Proof, live (`tools/tear_probe.py --both`, Windows Terminal 190x50, sixel, everyday settings, glow off):
a full Textual repaint four times a second over a solid lit picture. Grabs where the
picture showed as text: 12 of 390 before, 0 of 400 after, two runs each. Tests:
`tests/test_ride_along.py`.

Not covered by that number: the cells next to a moving banner (the probe's strip stays clear of
banners). Stage 2 takes banners away from Textual altogether.

## The direct writer stays on while a banner moves (2026-11-15)

`_painting_directly` used to say no while a banner unfolded or folded (text only; pixels stayed).
Textual then drew the whole screen for those frames, and the picture changed hands twice per
banner. Every mode switch raises a banner. With `ride_along` the cells a banner leaves go back in
Textual's own write, so the hand-over has no job left. The clause is gone. `app.banners_moving`
stays for the tests. Live: `tear_probe.py --text`, 0 bad grabs in 4 runs (about 480 grabs each
with Textual painting).

## Stage 3 was measured and dropped (2026-11-15)

The plan was a byte budget: frames so big the terminal cannot read them inside its 100 ms
synchronized-output limit. `tools/term_rate.py` says no. Windows Terminal 1.25, 190x50:

| frame | size | until the terminal has read it |
|---|---|---|
| Gonio, pixels | 8 KB | 7.8 ms |
| Scatter, pixels | 87 KB | 8.5 ms |
| Dither Storm Extreme, pixels | 134 KB | 10.3 ms |
| Plasma, text, whole screen | 125 KB | 4.2 ms |
| Swell, text, whole screen | 285 KB | 7.6 ms |

About 7 ms fixed, then next to nothing per byte. No frame spektr sends comes near 100 ms. (This
times reading, not drawing: what the terminal's renderer then does with a big image is not seen.)

The mode switch itself, live, 16 real switches (`m` key path, stage 1 in): slowest write 17 ms
for 311 KB; longest gap between ticks 72 ms against 21 ms usual. The 110-320 ms stall of
2026-11-14 did not show. What is slow in a switch is our own morph frame: both modes at double
detail (7-8 ms and 5-8 ms), the blend (7-9 ms), the encode (1-3 ms). 19-24 ms a frame against 3-15
steady, and the new mode's first frame once took 95 ms headless. If switches still feel heavy,
the lever is `dissolve.blend` and the first frame, not bytes. Not touched.

## A mode switch under pixels, the stutter (2026-11-16)

With the glow shader on, the morph must not break or lag. Measured live first
(Windows Terminal, 190x50, pixels at double detail, glow on, fps unlimited, 16 switches with the
`m` key's own action). The slowest paint inside a switch was 21 to 44 ms against 17 usual, tick
gaps up to 74 ms. The shader was not the cause. Three things of ours were:

1. `dissolve.blend`, 5 to 8 ms a frame. Now about 1 (dissolve.md).
2. `_warm_window` warmed the next modes at the terminal's size. Pixels draw them at twice that, and
   a mode's scratch is keyed by size, so the warm frame was thrown away and the first frame on
   screen built everything again (111 ms once, headless). It now warms at double size when the
   direct writer is painting pixels and the mode is not known to be text or slow.
3. A mode that is not dots is found out on its first frame on screen: drawn at double, then drawn
   again at the plain size. `_warmed` (called by the warmer with the warm frame) now puts such a
   mode in `_sixel_text` ahead of time; the next `_warm_window` pass warms the plain size.

After: 11 of 16 switches have no tick gap over 24 ms (4 before). p99 tick gap 55 -> 35 ms. Still
long: Scatter -> Flame -> Pulse (two heavy modes drawn at once, 29-34 ms) and the two text modes
in the run (Boombox, Tunnel: 150-180 KB of text a frame). A morph frame with the glow on was
looked at in a screenshot: whole, no tear.

## The switches that were still slow (2026-11-16, later)

Those are fixed too. Logged what sat inside each long gap. The finding: a tick longer than the
timer's interval loses the next slot, so a 26 ms morph frame shows as a 46 ms gap. The cure is a
shorter tick, not a faster terminal.

- `_outgoing`: a pair of modes over `OUTGOING_FULL_RATE` (half) of a frame draws the old mode
  every other frame and shows `_old_last` in between. The old picture is dissolving; its half rate
  does not show. Light pairs are drawn every frame as before.
- `spent`: from `dissolve.FADE_BY` on, a clean morph does not use the old picture at all (test in
  `tests/test_eco.py` proves it). `_picture` says so and `_outgoing` hands back the last one
  without drawing. The last quarter of every clean morph draws one mode, not two.
- `_mode_state2`: a second scratch per mode for double detail. `Ctx.scratch` keeps one size and
  rebuilds for another, so a dots mode drawn at 1x in a morph with a text mode and at 2x after
  rebuilt everything on that frame (Tunnel 33-50 ms). Now each detail keeps its own.
- `dissolve.prime`: the warmer builds the clean morph's tables for the size on screen
  (`_primed`), so the first morph does not.

Live, same run as above: 12 of 16 switches with no tick gap over 26 ms (11 after the first pass,
4 at the start). Worst gap 74 -> 61 ms.

Still long, one frame each, at the very start of the switch: Scatter -> Flame (30 ms tick),
Flame -> Pulse (26), Retro -> Auroras (18 ms tick, 51 gap), Boombox -> Tunnel (16 ms tick, 46 gap:
Tunnel's first frame at 1x is cold, only 2x was warmed). The classic morph (16 ms blend) is not
touched yet.

## The first frame of a switch (2026-11-17)

The four switches left above were all slow on their first frame. Headless at 190x48, pixels on,
the first frame drew the old mode, the new mode and the blend. Three fixes:

- `_start_morph` hands the old mode's last picture (`_last_frame`) to `_old_last` and sets
  `_old_fresh`. `_outgoing` shows it on the first frame: the switch draws the new mode only.
- `_warm_window`: when the mode on screen is `_plain_only` (text, or too slow at double), the morph
  runs at the plain size. A dots mode next in line is warmed at 1x first, then 2x. The warmer now
  keys its queue by (name, size), so one mode can wait at two sizes.
- `_drawn` holds every (mode, rows, cols) drawn, live or warm (`_warmed_plain`). A dots mode going
  into a text one has its morph at 1x, where it never drew. `_outgoing` sees that (the frozen
  picture is another size and the size is not in `_drawn`), asks the warmer for that frame and
  shows the last picture resampled (`dissolve._refit`) until it is done.

| switch, first frame | before | after |
|---|---|---|
| Scatter -> Flame | 7.8 ms | 3.8 |
| Flame -> Pulse | 6.8 | 3.5 |
| Retro -> Auroras | 14.3 | 9.0 |
| Boombox -> Tunnel | 11.3 | 2.5 |

Headless numbers. Live ones run about three times these. Auroras is heavy in itself (7-9 ms at
double), not cold. The probe is scratch; it times `_picture` around `set_mode(dissolve=True)`.

Live, same day (WT 190x50, pixels, glow on, everyday settings, 19 switches from Gonio Beat with
the `m` key's action): 12-14 of 19 switches with no gap over 26 ms, and HEAD before this change
gave 14. Within run noise. Our picture got cheaper on the switches it aimed at (Retro -> Auroras
14.3 -> 10.5 ms, Boombox -> Tunnel 12.1 -> 8.3), but the long gaps that are left are mostly not
ours: a 15-24 ms tick, then 26-37 ms of nothing we run before the next tick. Not the mode toast
(same without it), not GC (max 3.6 ms, no gen-2), not the warmer (overlaps one gap of 19). Next
lead: what Textual's loop does after a heavy tick (writer queue, timer catch-up).

## The Textual gap was our pacer (2026-11-17)

Chasing the 26-37 ms "outside" in each long gap. Sampled the main thread every millisecond: idle,
in `windows_events._poll`. Logged Textual's timer sleeps: it *asked* for those waits. Logged the
tick rate: 132-138 fps before the first switch, then 120, 114, 84, 66, 54, 48, and there it stayed.
24 timers made in one run.

The pacer (`_pace`, every 45 ticks) cut 6 fps when `_build_ms` was over half a tick and climbed
back only under 35% of it. With pixels a paint (mode, encode, write: 10-15 ms) lands at most every
`0.8 / SIXEL_FPS` s, but was judged against half a 7 ms tick. It sank until a frame was half a
tick (about 48 fps) and never climbed, since 35% was under any pixel build. Then pixels, which go
out on a tick, went out every other 21 ms tick: 24 a second. The morph's double frames (two modes)
were folded into `_build_ms` too, so every switch pushed it down.

Fixed: `_pace_budget` judges against the picture's own gap when `_sixel_up`; `_note_build`
skips morph frames; the climb is when a frame fits `PACE_CLIMB` (80%) of the next step's budget.
Textual's timer skips one slot more than it needs after an overrun (its `count` already points
at the next slot, then `+ 1`); at 144 ticks that costs 7 ms, not worth owning a timer for.

Measure painted frames, not ticks: under pixels most ticks paint nothing. Live, 19 switches,
the user's settings: switches with no paint gap over 50 ms 10 -> 18, longest 96 -> 56 ms, rate
held at 108-144 ticks (was 48-66). Steady pictures: about 29 a second. That is SIXEL_FPS doing
its job: `_sixel_t` is stamped after the mode is drawn, so the 0.8 / SIXEL_FPS gate plus the draw
plus tick rounding comes to about 1/30 s.

### The picture rate moves: 30 through a switch, up to 60 once held

30 was a guess from the day pixels went in. Measured live (WT, 190x50, glow on, double detail),
each cap held 11 modes for 4 s:

| cap | pictures/s mean (worst mode) | main thread mean / max | write lag p95 | backlog skips |
|---|---|---|---|---|
| 30 | 28.5 (25.8) | 23% / 37% | 12 ms | 0 |
| 45 | 38.3 (30.8) | 28% / 46% | 13 | 0 |
| 60 | 42.5 (34.2) | 30% / 55% | 13 | 0 |
| 90 | 53.9 (38.8) | 36% / 56% | 14 | 0 |

The terminal took every rate and never backed up (write lag is Textual's writer: queued to
written). The limit is our draw: Scatter at 10-15 ms and 165 KB a picture. A fixed cap of 60 also
made the pacer cut ticks under heavy modes (to 54-66), since it judged them against a 6.7 ms
budget.

So `_pic_fps` moves between `SIXEL_FPS` (30) and `SIXEL_FPS_HELD` (60). `set_mode` drops it to 30
and stamps `_held_from`. `_pace` steps it up 6 when no morph runs, `SIXEL_HOLD_S` (1.5 s) has
passed, the ticks are at target, and `_build_ms` fits `PACE_CLIMB` of half the next picture gap.
Over budget, it comes down before a tick is cut. Ticks are cut only at the floor.

First cut gave 48 at cap 60: the gate was `0.8 / rate` from `_sixel_t`, stamped after the draw,
so a 13.3 ms wait from 4 ms into a tick landed on the third 6.9 ms tick: 21 ms. Now a schedule:
`_pic_early` lets a picture out when the tick is within half a tick of the slot `_sixel_t + 1/rate`,
and `_pic_sent` moves `_sixel_t` to that slot (or to the tick, if it fell a whole step off: no
burst to catch up). At 144 ticks, 60 a second is gaps of 14 and 21 ms in turn; that is 60 on a
144 Hz screen whoever draws it. `_pace_budget` is now half of `1000 / rate`, the real gap.

Live (WT 190x50, glow, a 144 Hz screen): Gonio Beat, Orbit, Fireworks, Sonar, Bubbles, Dune
60 a second; Arcs 51, Radial 49, Flame 41, Pulse 41, Scatter 31. Main thread mean 36%, max 46%.
Ticks 144 throughout. No backlog skips. Switches: 19 of 19 with no picture gap over 50 ms, worst
54 ms.

## Native script lines (2026-11-24)

`_native_wanted`: the mode on screen gets `Ctx.overlay = []` (and `overlay_big=False`) when lyrics
script is native, it is not morphing, and we write the screen ourselves. Textual's path cannot
place free text, so there the mode gets None and falls back to Latin letters. `_render_mode` keeps
the lines (`_native_items`, with the scale); `_paint` and `ride_along` call `over_begin` before
`frame` and add `text_over` after it. Not at double detail.

## A mode's own frame band (2026-12-01)

`MODE_FPS` = {name: (floor, ceiling)}. In the band: `_retime` caps the ticks at the ceiling (they
leave the picture its time), `_pic_floor` is the fewest pictures a second (set on the switch, the
pacer's floor for pictures and ticks), and `_judge_double` calls a paint slow at 1000/floor ms
(25 at 40) instead of `SIXEL_DOUBLE_MS`, so a mode that cannot hold the floor steps its detail
down. Night Train (40, 60), taken out of FINE_MODES: at fine it gave 22 pictures a second at
190 x 50 (its picture 9.6 ms to draw, 75 KB), at double a steady 40 (48 KB). The aim: 60 fps, never
under 40. The other fine scenes give 20-30 at that size: the next speed item.

## glass_colour (2026-12-01)

`glass_colour(sx, sy)`: the picture's colour in a screen cell as last drawn (`_shown`): the cell
covers `scale x scale` cells of the frame; each counts its lit dots' colour over the background
(`bidx` if the mode set one, else the theme's), by coverage (braille: dots / 8, a half block 0.5,
other glyphs whole). None off the picture or with no frame yet. For glass banners (ui/banner.py).
Also `_blank_state`: every mode state the widget makes names its owner (`_owner`), so the copies
one widget keeps of a mode (a detail each, the banner's picture) can share a clock (Accelerando).

## `AudioVisualizer._judge_double` and `_detail_back`: back up after load

A step down used to last the whole visit. One spell of heavy load (2026-12-03) left Lanterns
on double or single dots until a mode switch. Now the slow run is judged: `_LoadRun` reads the
whole machine's busy share (`power_probe.MachineLoad`, the eco governor's reader) less this
process's own CPU time. Others at `SIXEL_BUSY` (a third) or more: the load did it, and the step
is recorded in `_sixel_down`. `_detail_back` then takes one step back when `SIXEL_RETRY_S` has
gone, `SIXEL_CALM_FRAMES` paints in a row were under half of too slow, and the others' share over
that run is down to `SIXEL_EASED` of what it was (or `SIXEL_QUIET`). Two steps down come back one
at a time, each after its own wait. Falling again within twice the wait doubles it, to 80 s.

Why not the paint's own CPU time (thread_time against wall time)? Tried first. Under full load the
paint was never starved: it took 40 ms on the CPU itself, twice its 20 ms, because the laptop's
cores slow down when every one is busy. And Windows counts thread CPU time in 15.6 ms steps.

Live (load_detail probe, 32 busy processes for 6 s): stepped down at 11.6 s, back to fine at 21.6 s,
then 30 pictures a second at 21 ms. Tests: test_sixel.py, `*_busy_machine_*`, `*_too_heavy_*`,
`*_doubles_the_wait`, `*_one_at_a_time`.

## `_stage_possible` and `apart` in `_render_mode` (2026-12-08)

`_stage_wanted` is now style-not-terminal plus `_stage_possible` (mode on screen, not morphing,
Windows, painting directly, sixel). Lyric Line in the terminal style gets `stage={}` with
`stage_apart=True` when the stage is possible: the mode fills it only for native-script lines.
An empty dict leaves `_stage_sheet` None, so that frame paints as grid.

## The real-text box (2026-12-08)

`APART_MODES` (Bootleg) use the stage only for native lines, in `sheet["box"]`, whatever the
style; `STAGE_MODES` stays the Android bridge's set (a test pins it). `_paint_stage` keeps a cell
mask, `outside` (rows x cols): TTY's band marks whole rows, a box marks its rectangle. With a box
the line is drawn at the box's pixel size and placed into a region-sized picture; rows wholly
outside are never sent; `_cells_where` picks the grid cells round the picture for the change test;
`under` (cells the grid must not write) is the mask's inverse. `_stage_grid` says when the grid
goes with the picture (TTY, a box). `_stage_takes` takes a box only at scale 1.

The Gonios joined `APART_MODES` the same day. They are dot modes, drawn at double detail under
pixels, and a box is in plain cells: when the sheet has a box at double detail the frame is drawn
again at the plain size before painting.

TTY joined the terminal-style split the same day, with sheet kind "items": several boxes at once.
`_paint_stage` turns each item's cells off in `outside`; the canvas is the whole region.


## `_paint_stage` blanks what a banner leaves (2026-12-09)

Windows Terminal draws text cells over a sixel picture. A banner over real-text lyrics writes
text into its cells (the stage leaves them as ``skip``). When it closed, the stage sent its picture
back over those rows, but blanked cells (ECH) only on `_sixel_wipe`'s terms: the first picture, or
a new region. The banner's bar ``━──`` and glass letters stayed on top of the lyrics, and the last
row's bottom 2 px (the picture there is whole sixel bands only, 18 of 20 px) showed its cells'
colours. Now a change in ``skip`` (``where[4]``) blanks too. tests/test_sixel.py
``test_a_banner_closing_over_the_lyrics_gets_its_cells_blanked``.

## `AudioVisualizer.set_mode` tells the app (2026-12-09)

On a real change of mode it calls `app.mode_shown(name)` when the app has one. The app uses it to
switch the Windows Terminal glow tight in the lyric modes (`glow.tighten`). A bare test app
without the method is fine.

## Stage bands in whole sixel strips (2026-12-09)

The words not yet sung flickered with the smooth sweep (word sweep hid it) and the
break's dots flicker after that. Sixel draws six pixel rows at a time, and our pictures say P2=0:
a strip's unset rows are painted background. A one-row band at 20 px cells went out as 24 px, so
the top 4 px of the row under it were wiped each time it was sent. The smooth sweep and the dots
send their band every frame; the row under it came back only when it changed itself. Now
`_paint_stage` pads a band with the next rows' own pixels up to a whole strip (`pad`), unless
there is no row of ours under it (the region's end, a banner over it), where it sends as before.
`tests/test_native_lyrics.py::test_a_changed_band_goes_out_in_whole_sixel_strips`.

## A theme for one mode: christmas (2026-12-10)

`XMAS_THEME` is listed first in `theme_names` only while `XMAS_MODE` is on screen, and
`theme_name` says it while it shows (`xmas_showing`: `settings.christmas_colours`, or
`_xmas_view` while the picker previews). `_own_paint(name)` is what goes into `Ctx.paint`: the
tree's colours, not through a morph. `_paint_palette(name)` then paints with `xmas_palette`
(`Palette.from_hexes` over the tree's `paint_table`); a name given (a banner's own picture) leaves
`_painted_with` alone. The rainbow's remap is skipped for it, and `hit_post` leaves `Ctx.paint`
pictures alone (its lift walks a ramp; here it would walk into the next colour).

`apply_theme(name, own=True)`: the picker and the cycle key pass for the mode on screen, so on the
tree another theme turns its colours off and `christmas` back on, the others' theme untouched
(choosing `christmas` after previewing others restores `_preview` first). Shuffle passes
`own=False`. `self.palette` stays the picked theme throughout: the deck and banners use it.

## `fonts_blocked`: why a font does not show (2026-12-25)

Real text goes out only through the stage, as sixel (`_stage_possible`: `textraster.available()`,
`_sixel_wanted()`, not kitty). With `pixels` on its default, text, a picked style was stored and
drawn nowhere, and nothing said so: on a fresh install every font looked broken. `fonts_blocked()`
names the lasting reason in a few words, "" when fonts can show: not Windows, pixels on text, on
kitty, a terminal that did not answer sixel (`termcaps.takes_pixels(caps, "sixel")`), or a see-through
background (`_painting_directly` leaves that picture to Textual, which has cells only). The
moment-to-moment reasons (a morph, a notice up, another mode on screen) are left out. The app puts
it over the Shift+F list and the free fonts (`_blocked_note`), after the style rows (`_not_shown`:
"needs sixel", "see-through", or "Windows only" where there is no GDI) and in the notice when a font is kept. Lyric
Line's grid letters are cells, not real text: they work everywhere, and its note says so.
`tests/test_fonts_blocked.py`.

## Which table a picture's numbers point into

`cidx` is an index, and there are three tables: a theme's ramp (64), an animated theme's paint table, the tree's
`paint_table` (170). A picture kept from an earlier frame must be painted with the table it was drawn for:

- `_last_paint` says what `_last_frame` was drawn for. `_start_morph` hands the tree over through
  `christmas.in_theme` (group and level to the theme's own index for that light), because a morph is painted with the theme.
- `_shown` carries its palette as its last entry. `ride_along` compares it with `_palette_for(mode)` and leaves the
  picture to the next tick when they differ. It does not ask `_painted_with`: a banner's postcard sets that too.
- `_palette_for` only answers. `_paint_palette` also remembers, and forgets the cells when the table changed.
- When a morph into the tree ends, the frame was drawn for the morph: `_picture` draws the tree again in its own colours.

`tests/test_stale_colours.py`.

## `_paint_sixel` and an empty region

A window short enough leaves the picture no row. There is nothing to paint and no last row to read, so it returns False
before it looks at one.
