# `spektr_audio/ui/app.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

*Line 29, above `SHUFFLE_MODE_SECONDS = 15.0`:*

How often shuffle picks a new mode, in seconds — long enough to actually
look at what changed, short enough to read as "shuffling" rather than
"occasionally different".

*Line 34, above `SHUFFLE_THEME_EVERY = 3`:*

Theme changes once every this-many mode changes, not every tick. The mode
is usually the more interesting axis, and flipping both at once — new
shapes *and* new colours in the same instant — reads as the picture
breaking rather than as a deliberate change.

*Line 40, above `NOWPLAYING_POLL_SECONDS = 5.0`:*

How often to ask the OS what's playing. A media session doesn't change
fast enough to need polling every frame, and each poll is a real IPC round
trip (WinRT or D-Bus) rather than a free local read.

*Line 45, above `CHROME_IDLE_S = 4.0`:*

How long the header and footer wait, with no key pressed, before hiding
themselves when the chrome is set to auto. Long enough to read the mode and
theme you just chose, short enough that the picture is soon alone.

*Line 51, above `_KEY_HELP = {`:*

What each key does, in the words the help panel uses. The footer shows a
binding's own label and has room for two words; the help has room to say
what the key actually does. Keyed by action, and only a gloss: a binding
missing here still appears, under its footer label, so the help cannot
drift from the keys that exist (``tests/test_help.py``).

## `Spektr`

*Line 89, above `CSS = """`:*

The screen colour is taken over by the active spektr theme once the
visualiser mounts — see AudioVisualizer._paint_background.
Overlay panels are styled here in App CSS rather than on the widget
classes: in this Textual version a widget's own CSS attribute is not
applied to widgets that are mounted dynamically (after the app starts),
so the panel would render unframed and full-screen. The visualiser sits
on the base layer; the docked panel rides on the overlay layer above it,
leaving the bands visible and repainting behind it.

*Line 201, above `ENABLE_COMMAND_PALETTE = False`:*

Textual's default ctrl+p command palette is switched off rather than
fixed. Its "Theme" command opens Textual's own theme list — nord,
gruvbox, dracula, monokai, solarized, catppuccin-mocha/latte,
tokyo-night, several of them namesakes of spektr's own audio themes —
unranked and unrelated to the `t` picker's ramp. Picking "nord" there
recolours the header and footer chrome, not a single band, which reads
as the picker being broken rather than as a second, unrelated feature.
spektr already has its own filterable palette (`v` / `t`); a second one
a keystroke away, searching a different list under an identical name,
is a bug waiting to be filed rather than a feature worth keeping.

*Line 221, above `Binding("f", "toggle_chrome", "Full screen", show=False),`:*

Off the footer, not off the key. Adding `l` pushed the row past
80 columns and what fell off the end was `h Help` and `q Quit` —
the two a first-time user cannot afford to lose. This is the
cheapest thing to drop: a display toggle nobody needs in their
first minute, still listed in `h` like every hidden binding.

*Line 230, above `Binding("s", "toggle_shuffle", "Shuffle"),`:*

s used to be "show source status" — moved into the settings panel
(see action_settings' source row) since it's now free, and s for
Shuffle is a plainer mnemonic than the a it had before.

## `Spektr.__init__`

*Line 253, above `self._config_dir = config_dir`:*

where settings, loadouts, themes, plugins and ascii reels live;
None means the platform default from palette.config_dir()

*Line 256, above `self.settings = (settings or config.load(config_dir)).clamp()`:*

Clamped whatever the source. `config.load` already does it, but an
injected Settings — a test, an embedder —
goes straight into the widget, where an fps of "soon" raises out of
`int()` before anything is on screen. Nothing in a settings object is
worth failing to start over.

*Line 262, above `self._overlay = None`:*

the picker/settings overlay currently mounted, if any

*Line 264, above `self._shuffle_timer = None`:*

the shuffle timer, or None when shuffle is off

*Line 267, above `self._shuffle_next: str | None = None`:*

The mode shuffle will switch to next, chosen a turn early so the
widget can have its first frame drawn before it is needed.

*Line 271, above `self._capture_status = self.SUB_TITLE`:*

the capture/device status text — what the header falls back to
when nothing is playing that the OS will report on

*Line 274, above `self._now_playing: str | None = None`:*

"Artist — Title" from the OS media session, or None

*Line 276, above `self._shuffle_track: str | None = None`:*

Last non-empty identity observed by track-timed shuffle. The first
observation establishes a baseline rather than causing a switch.

## `Spektr.on_mount`

*Line 301, above `self.set_timer(1.5, self.action_show_status)`:*

give the capture thread a moment, then say what it found

## `Spektr._display`

Textual's own paint pass, with one addition: tell the visualiser.

The visualiser writes most of its frames straight to the terminal, so
the cells on screen are its own to keep track of. Anything Textual
paints — a panel, a notification, a resize — lands on top of them, and
the widget has to hear about it: its next frame is then a full one
rather than a diff against cells that are no longer there.

## `Spektr._ask_for_synchronized_output`

Ask the terminal whether it can present a whole frame at once.

Textual brackets each repaint in synchronized-output markers
(``CSI ?2026h`` / ``?2026l``) only once the terminal has answered the
``CSI ?2026$p`` query saying it supports them — and only its Linux and
web drivers send that query. On Windows it was never asked, so every
frame went out unbracketed and Windows Terminal, which does support
it, painted each one as it arrived. A visualizer rewrites most of the
screen every frame, and the terminal showed the top of one frame over
the bottom of the last: matched against the frames spektr actually
rendered, 95 of 720 captured 60 fps frames at 188x52 were two renders
stitched together, which on Tunnel read as breaks in the fastest ring.
With the query sent, 13 were.

The answer is handled by Textual's own parser, so a terminal that does
not support the mode simply never replies and nothing changes. Sent
only on Windows, where Textual does not already do it.

## `Spektr._save_settings`

Persist the current settings immediately.

Called after a mode or theme is committed (and after the settings
panel closes), so a preference survives even an abrupt exit that never
reaches :meth:`on_unmount`. The unmount save and the atexit handler
remain as backstops; this is the one that makes the commit itself
durable rather than pending.

## `Spektr`

*Line 374, end of block:*

── overlay panels ────────────────────────────────────────────────────────
The pickers/settings are docked overlay widgets on the *same* screen as
the visualiser (see layers in the CSS), so the bands stay visible and
repainting behind them. Mounting is owned by the App; the panel reports
its result through on_done and then removes itself.

## `Spektr.check_action`

*Line 402, above `return self._overlay is None`:*

While an overlay panel is open it owns the keyboard: the global keys
(cycle, pick, quit, gain, …) must not fire underneath it.

## `Spektr`

*Line 406, end of block:*

── modes ────────────────────────────────────────────────────────────────

## `Spektr.action_pick_mode`

*Line 414, above `labels = {`:*

One line a mode: its name, and its family in a dim column (or the
plugin it came from, which is provenance: the only place the UI says
a mode did not ship with spektr). What the mode is goes in the box
under the list, for the mode the cursor is on. At fifty modes, a
description under every name was a wall of prose to read past.

*Line 424, above `shown = {m.name: mode_registry.label(m.name) for m in mode_registry.listed()}`:*

The subcell variants are registered as "(o)" and shown as "(q)"
whenever the cell setting says quadrant — the suffix reports the
geometry being drawn, and that is a setting, not a property of the
mode. Selection still carries the registered name.

## `Spektr`

*Line 451, end of block:*

── themes ───────────────────────────────────────────────────────────────

## `Spektr.action_new_theme`

Live theme editor, starting from whatever is on screen.

Reached from the settings panel's "theme editor" row, not from a key
of its own. Everything that configures spektr lives behind ``c``; a
second entry point would be one more thing to know about for no gain.

Colour *selection* rides the same live-preview rule as the nudges.
The "swatches" row opens a named-colour picker for whichever slot the
colour row is on, and the "hex" row opens a text field that takes
``#rrggbb``, ``#rgb`` or a colour name — both push straight into the
draft and repaint the visualiser behind the panel, so you judge a
pick the same way you judge a nudge: by watching bars move in it,
not by looking at six swatches. Selection replaces the walk; the
three nudge rows stay for the fine adjustment after it.

Four slots, not six. A theme has six, but low/mid/high/accent is what
someone who has not read the ramp documentation can pick meaningfully;
bg and fg are derived from those until the moment you edit one, which
is also what flips the panel into showing them.

The visibility rule from the audit suite runs live on the draft and
surfaces as a warning line rather than as a refusal — the check exists
to stop people accidentally making an invisible theme, not to stop them
deliberately making a subtle one.

## `Spektr.action_new_theme.swatches`

(hex, label) pairs for the picker: the base theme's own colours
first, then the named set, deduped by hex keeping the first label.

## `Spektr`

*Line 688, end of block:*

── shuffle ──────────────────────────────────────────────────────────────
A screensaver toggle: pick a random mode every SHUFFLE_MODE_SECONDS, and
a random theme every SHUFFLE_THEME_EVERY-th tick. Random rather than the
sequential cycle m/T already do — a fixed rotation through the same list
in the same order is exactly what makes a screensaver feel like a slideshow
instead of a surprise.

## `Spektr._set_shuffle_scope`

Change what shuffle cycles. Does not switch it on — `s` does that.

Editing a preference should not start something the user did not ask to
start, so the timer is left alone. The row says so when shuffle is off,
rather than silently doing nothing.

## `Spektr._shuffle_candidates`

*Line 739, above `affordable = [n for n in others if viz.affordable(n)]`:*

In eco, shuffle stops offering the modes this machine cannot
draw at rate. Judged on what they measured here rather than a
fixed list, so it follows the terminal size too: the same
mode is cheap in a small window and expensive fullscreen.

## `Spektr._pick_shuffle_next`

Choose the next shuffle mode now, and tell the widget, so it is
warm by the time the switch comes. See ``AudioVisualizer.expect``.

## `Spektr._shuffle_tick`

*Line 762, above `if self._overlay is not None:`:*

a picker or the settings panel open means the user is mid-decision;
yanking the mode out from under them would be exactly the wrong kind
of surprise

*Line 775, above `chosen = self._shuffle_next`:*

The pick made a turn ago, if it is still allowed: the roster
or eco may have changed since, and then it is chosen afresh.

*Line 784, above `theme_due = scope == "themes" or (`:*

Every tick when themes are the only thing moving, every
SHUFFLE_THEME_EVERY-th when they ride along with the modes. Changing
both on the same tick reads as the picture breaking rather than as a
deliberate change, which is why they are staggered — but that reason
disappears when the mode is holding still, and a theme that changed
only every third tick would look like shuffle had stopped working.

## `Spektr`

*Line 801, end of block:*

── loadouts ─────────────────────────────────────────────────────────────

## `Spektr.action_loadout`

The one panel for which modes the interface offers.

Built over the *unfiltered* roster rather than ``viz.mode_names``:
that property is already narrowed by the active loadout, so feeding it
back in would show only what is currently ticked and there would be no
way to add a mode back. Quarantined modes stay out — a mode that
crashes is not something to hand someone a tickbox for — and the
subcell variants follow ``fine_modes`` as they do everywhere else.

``chosen`` overrides what opens ticked, which is how the panel comes
back with your picks intact after naming a loadout.

## `Spektr.action_loadout.done`

*Line 828, above `if result is None:`:*

None is cancel. Otherwise ("apply"|"save", names), where an
empty list is a real answer meaning "no restriction" — which is
why cancel cannot be represented as one.

*Line 838, above `config.save(self.settings, config_dir=self._config_dir)`:*

config.save directly rather than through a helper: this panel is
the only thing in the file that persists outside the settings
panel's own path, and reaching for a method defined elsewhere in
the class made the loadout depend on it existing.

*Line 843, above `n = len(viz.mode_names)`:*

The running mode is left alone even when it falls outside the
new loadout: yanking the picture away is a worse surprise than
a mode that stays until you next move. `cycle_mode` already
handles the current name being absent, so the next `m` steps
into the loadout on its own.

## `Spektr._name_loadout`

Ask for a name, then hand the panel back with the picks intact.

A round trip rather than a prompt inside the panel, because an overlay
replaces the one before it — but the user should not be able to tell:
they press ``s``, type a name, and are back where they were with
everything still ticked, whether they named it or escaped.

## `Spektr._name_loadout.named`

*Line 879, above `if not names:`:*

Everything ticked stores as empty, and a named loadout that
restricts nothing is a trap rather than a feature — there
would be no way to tell it from the ones that do.

## `Spektr.action_reload`

Re-read themes and plugins from disk without restarting.

The main reason this exists is authoring: editing a plugin and pressing
`r` is a much shorter loop than quitting and relaunching. Note that an
edit invalidates the plugin's approval, so a changed file will show up
as untrusted until you re-approve it — which is the point.

*Line 921, above `if mode_registry.get(viz.mode_name) is None:`:*

a mode that vanished with its plugin can't stay selected

## `Spektr`

*Line 931, end of block:*

── audio ────────────────────────────────────────────────────────────────

## `Spektr.action_default_source`

Back to whatever the OS calls the default output.

`d` is sticky for the session, so without this, cycling one past the
device you wanted means restarting spektr.

## `Spektr`

*Line 976, end of block:*

── now playing ──────────────────────────────────────────────────────────
spektr taps raw audio — it has no idea what's making the sound, only
that something is. Track metadata comes from the OS media session
instead (see nowplaying.py), polled on a timer rather than pushed,
because neither SMTC nor MPRIS offers spektr a change notification
worth wiring up for a header line.

## `Spektr._update_subtitle`

*Line 1000, above `self.sub_title = self._now_playing or self._capture_status`:*

now playing wins when there is one — it's the more interesting fact
once music is actually going: capture status is diagnostic, this is
content

## `Spektr._follow_song`

The Lyrics mode's half of the now-playing poll. The same poll that fills the
header decides whether a new song means a new clock and a new lookup, which is
why it is here rather than in a timer of its own.

Three rules, and the reason for each:

1. **Only when the setting is on and this mode is the one showing**
   (`_lyrics_wanted`). Nothing is sent while another mode is on the screen,
   which is the difference between a setting and a habit.
2. **A changed title or artist resets everything.** `Track` has a title and an
   artist and no position, so the clock cannot be read from the system; it is
   started at `-0.5 * NOWPLAYING_POLL_SECONDS` and run from the widget's `dt`
   (see `spektr_audio/lyrics.md`). Half a poll back pays for the time between
   the song starting and the poll noticing.
3. **The same song again changes nothing.** A poll that finds the same track
   while the answer is in flight, ready, or a known miss leaves the state
   alone, so the header refreshing every five seconds cannot restart a lookup.

`lyrics.fetch` runs through `asyncio.to_thread`, so a slow answer from
lrclib.net cannot hold the frame, and a result that arrives for a song we have
already moved past is dropped rather than shown.

## `Spektr.lyrics_view`

The snapshot the mode draws, built fresh each frame and frozen. `tick` and
`silent` are the frame's own numbers, passed in by the widget, which is the
only place that knows them: this is why the clock is ticked here rather than by
the mode, which never sees `dt`.

The state it reports is one of `off`, `waiting`, `searching`, `none` and
`ready`, and the mode has a sentence for each. `off` covers both "the setting
is off" and "this mode is not the one on screen", which is the same thing to
anyone reading it.

## `Spektr.action_gain`

`[` and `]` are the sensitivity keys, and were since 0.5.0. In the Lyrics mode
they move the words half a second instead (`_nudge_lyrics`), because that is
where a user with words a beat out needs them and nowhere else does. The
binding, the action name and the footer label are untouched, so nothing else
in the app moved, and the help sentence says both.

`[` is earlier, `]` is later. The clock holds a place in the song, so a clock further on lights a line
sooner: `]` takes half a second off it. It used to add, which was backwards against the help and
against `lyrics_delay_ms`. Test: `test_the_right_bracket_lights_a_line_later_as_the_timing_row_does`,
which looks at the line lit, not at the clock. The keys hold for one song (`LyricsClock.start` drops the
offset); `lyrics_delay_ms` holds for every song and is saved, so its default stays 0.

## `Spektr.action_help`

Every key, and where the files are: generated, never written out.

The keys come from ``BINDINGS`` and the counts from the registry, so
this cannot describe a version of the app that no longer exists. That
is not a hypothetical worry: the README drifted twice in a day before
anything checked it, and a help screen is read at exactly the moment
someone is least able to tell that it is wrong.

The hidden bindings are included. They are hidden from the footer
because it has room for eight, not because they are secret — and the
ones you cannot see are the ones a help screen is for.

## `Spektr._help_sections`

The help panel's contents, split out so a test can parse them.

These are Textual markup strings by the time the panel is done with
them, and markup that does not parse takes the app down from inside
the compositor rather than merely looking wrong — see
``pickers.markup_safe``. A test can only catch that if it can get at
the rows without mounting an app, which is what this is for.

*Line 1047, above `("in a picker: v, t", [`:*

Everything below the generated key list exists because a key
and its one-line description do not tell you what the thing
*is*. "Loadout" is not an explanation of a loadout.

*Line 1056, above `("in the loadout: l", [`:*

The loadout panel does not follow the rules above: it picks a
set rather than one thing, so the list holds the cursor instead
of a filter box and typing does not filter.

*Line 1074, above `("what these mean", [`:*

Short lines on purpose. A long one wraps with no hanging
indent and stops reading as a list, and someone opening the
help is already lost, so this is the worst place to be wordy.

*Line 1110, above `("loadout", (f"{len(viz.mode_names)} of them"`:*

What the cycle keys and shuffle will actually move through,
which is the question "why is `m` only giving me four modes"
and the loadout is the answer nobody would think to look
for unless the help says it is there.

## `Spektr.action_settings`

The live settings panel.

Sensitivity and gate are here as well as on their keys, because a
keybinding you have to remember is not a discoverable setting — and
seeing the current value is half of knowing which way to nudge it.

## `Spektr._settings_rows`

Build the panel's rows and the values they open on.

Split out of :meth:`action_settings` so the shape of the panel can be
checked without a running app, because two invariants decide whether
it opens at all and neither is visible from any one row:

* a row needs either a ``live`` callback or an entry in ``values`` —
  :meth:`SettingsPanel._row_text` subscripts ``values`` directly, so a
  row with neither raises ``KeyError`` the moment the panel opens;
* a row needs either a ``step`` callback or a non-empty ``choices`` —
  :meth:`Setting.index_of` falls back to ``min(choices)`` for a numeric
  value, and ``min`` of an empty list raises.

Both hold today by construction, which is exactly the kind of thing
that stops holding when someone adds a row. tests/test_settings.py
asserts them over the whole list, in every mode that changes it.

## `Spektr._settings_rows.show_shuffle`

*Line 1185, above `return f"{v}" if s.shuffle else f"{v} (off)"`:*

Says when the setting is inert. Changing a scope while shuffle is
off does nothing visible, and a row that looks like it did
something is worse than one that admits it did not.

## `Spektr._settings_rows.source_now`

*Line 1198, above `status = viz.status`:*

the capture thread says "listening — <device>"; the row wants
the device, and the rest of the app reads the status as it is

## `Spektr._settings_rows.about_fps`

*Line 1220, above `got, detected = viz.unlimited_info()`:*

Say what was actually detected, not just the resolved rate. A
probe that silently guessed wrong and a probe that failed and
fell back both produce a number; only one of them is worth
reporting, and the user cannot tell which from the number alone.

## `Spektr._settings_rows`

*Line 1344, above `Setting(`:*

Not a choice: a readout. How much spektr keeps in memory is
already decided (five modes at most, see
AudioVisualizer._mode_window), and a row that says so, live,
answers the question before anyone has to ask it.

*Line 1369, above `Setting(`:*

An action row, not a value. It lives here because the editor is
otherwise only reachable from a keybinding nobody has been told
about — and "a keybinding you have to remember is not a
discoverable setting" is the reason this whole panel exists.
Deferred to after the refresh because opening the editor removes
this panel, and doing that from inside its own key handler is
asking for trouble.

*Line 1387, above `Setting(`:*

No fixed choices to step through and nothing to read out of
values — the audio source is whatever the capture thread
currently holds, which changes on its own schedule as the new
device settles. step/live are exactly the escape hatch Setting
documents itself: right reuses next_source's cycle, left
reuses default_source's reset, and the row polls the live
status (see SettingsPanel.on_mount) rather than reading a
snapshot taken when the key was pressed.

*Line 1405, above `"fps": s.fps,`:*

The *requested* rate, not viz._target_fps, which is the resolved
one: with unlimited selected that is a concrete 144, which
matches the literal 144 stop in FPS_CHOICES, so the row opened
reading "144 fps" and stepping away from it silently converted
the preference from "unlimited" into a fixed rate. Adaptive
pacing never writes settings.fps, so this stays what was asked
for even while the pacer is throttling.

## `Spektr`

*Line 1432, end of block:*

── chrome ───────────────────────────────────────────────────────────────

## `Spektr.on_event`

Wake the chrome on any key, before bindings get a say.

``on_key`` is not enough: a key with a binding is handled where the
binding lives, and the message handler here never runs. This sees the
event on its way in, whatever happens to it afterwards.

## `Spektr._set_fine_modes`

Put the subcell variants on the menu, or take them off again.

Nothing about the modes changes — they are registered either way, and
selectable by name either way. This is only whether the picker, the
cycle keys and shuffle offer them.

Turning it *off* while one is showing leaves it showing: the mode is
still perfectly good, and yanking the picture out from under someone
because a menu setting changed would be the wrong reading of what this
does. It simply stops being offered next time.

## Lyrics polling (2026-09-29)

`_poll_now_playing` still runs every 5 s for the subtitle and shuffle. While the
Lyrics mode is on screen with the lookup on, `_poll_lyrics` runs it once a second
(`LYRICS_POLL_SECONDS`), so the player's position is read often enough to follow
seeks, pauses and a new song, and so a song is picked up within a second of
switching into the mode. `_follow_song` anchors the clock from the track's position
(`_sync_clock`); `_lyrics_words` builds the view with the line index, the line
times, the duration, the play state and whether the position is exact.

## Shuffle now: Ctrl+S (2026-10-03)

`action_shuffle_now` takes one shuffle step right away, the way `_shuffle_tick` would, whether
or not shuffle is on. It calls `_shuffle_now`, which already puts the saved mode and theme back
afterwards, and `_shuffle_switch`, which uses `_shuffle_candidates` (so it skips the lyric
modes until the lookup is on, and the heavy ones under eco) and the scope rule (modes, themes,
both, the theme every third step under both). It does not change `settings.shuffle`.

With shuffle on it stops and starts the shuffle clock, so the next automatic step is a full
interval away, not a moment. With shuffle off it clears `_shuffle_next` and the widget's
"expect" (the warmed-up next mode), which `_shuffle_switch` set. `check_action` already blocks
every action while a panel is open, so Ctrl+S does nothing then.

Ctrl+S is XOFF on a cooked terminal. Textual puts the terminal in raw mode, so it normally
arrives. It was not checked in Windows Terminal; the help line and the debugging guide say a
terminal may keep it, and that `s` is the fallback.

## The lyric line rows (2026-10-03)

`_settings_rows` has three rows next to the lyrics lookup. `lyric_line_backdrop`, labelled
"lyric line backdrop", has the choices from `config.NOW_LINE_BACKDROPS`. `lyric_line_font`,
"lyric line font", has the 28 choices of `config.LYRIC_LINE_FONTS`, each named by
`_font_label` ("Pixel (sized to fit)", the font's own name from `fonts.FONTS`, "Plain
text"); its note says big fonts need a big window and what a line that does not fit falls
back to. `lyrics_script`, "lyrics script", shows "Original letters" or "English letters".
Each setter (`_set_lyric_line_backdrop`, `_set_lyric_line_font`, `_set_lyrics_script`)
stores a valid choice and saves it, and ignores anything else. The widget hands them to
every mode as `ctx.backdrop`, `ctx.lyric_line_font` and `ctx.lyric_script`; only the lyric
modes read them (see `modes/lyric_line.md`).

## `Spektr.notify` and the banners (2026-10-03)

`notify` overrides Textual's: every notice becomes one of spektr's own banners
(`ui/banner.py`, see [`banner`](banner.md)), not a Textual toast. It posts a
`banner.Notice`, which is thread-safe; `on_notice` gives it to the `BannerRack`
that `on_mount` puts on the screen, or keeps it in `_held_notices` until then.
`banners_up` tells the visualiser's direct writer to wait while one is showing.
Tests that stub `app.notify` bypass all of it.

## `Spektr.splash_covers` (2026-11-06)

True while the splash hides the whole screen: up, and not yet leaving. The visualiser builds no
picture then. `splash_up` stays true through the `EXIT_S` beat before the cut, so the direct
writer keeps off it until it is gone.

`_apply_glow_on_start` waits until `splash_up` is false (re-checks every 0.1 s). Switching the
glow makes Windows Terminal reload its settings and compile the shader, a stall; done during the
splash, it landed on the animation. It was not the cause of the 2026-11-06 lag (that was the
splash's clock cap), but the wait is cheap and keeps the animation clear of it.


## Cell size asked again after a resize (2026-11-07)

`on_resize` (re)starts a `CELL_ASK_S` (0.3 s) timer; `_ask_cell_size` then writes `CSI 16 t`,
only where the terminal answered at start (`termcaps.cell_px` known) and the driver is real. A
zoom (ctrl+scroll, ctrl+=) changes the cell count, so it comes as a resize, and the pixel size of a
cell changes with it: sixel images cut to the old size overflow or leave gaps. The answer comes in
through Textual's input; the late-answer filter takes it out and sets `termcaps.cell_px`, which
sixel and the round modes read every frame. Tests: `tests/test_cell_reask.py`.

## Late terminal answers are not keys (2026-11-07)

`_swallow_late_replies`, called from `Spektr.__init__` next to `_safe_filters`, patches
`XTermParser.feed` / `tick` once for the run. It patches the parser rather than the drivers
because both Textual drivers turn bytes into events through it: Windows
(`textual/drivers/windows_driver.py`, via `win32.EventMonitor`) and Linux
(`textual/drivers/linux_driver.py`, `run_input_thread`). Only two sequences are swallowed, even
split across feeds or mixed between real keys: the cell-size answer `ESC[6;<height>;<width>t`
and the DA1 answer `ESC[?<digits and ;>c`. A cell-size answer sets
`app.termcaps = dataclasses.replace(app.termcaps, cell_px=(width, height))` with the same
2..200 / 2..400 check as `termcaps.parse`, and nothing else (a DA1 answer changes nothing).
Everything else passes untouched: the sync-mode answer `ESC[?2026;<n>$y`, in-band resize
`ESC[48;...t`, keys, mouse and bracketed paste. A held fragment is handed to the parser after the
escape delay, so a lone Esc still arrives. Test: `tests/test_late_replies.py`.


## One Textual frame, one write (2026-11-08)

`_coalesce_sync_frames`, called in `Spektr.__init__` like `_safe_filters`. Textual's `_display`
wraps each repaint in the sync markers (`?2026h` .. `?2026l`), but hands the writer queue the
begin marker, the payload in 8 KiB chunks on Windows, and the end marker as separate entries: 3 to 5
entries a frame. The direct and sixel writers already sent one. The patch on
`WriterThread.write` holds everything from begin to end and queues it once. Same bytes.

Why it matters: the queue counts entries, not bytes, and `_terminal_busy` reads `qsize()`. Split
frames made the queue look 3 to 5 times fuller, and a frame in pieces can straddle a vsync. Found on
everyday settings (WT 190x50, sixel, glow, 144 Hz): `tools/term_stress.py`
queue max went from tour 20, resize 19, pixels 9 (FAIL) to 2 or less everywhere (PASS). Re-run by
hand on main after the merge: PASS, max 2. Test: `tests/test_sync_coalesce.py`.

## Comments moved 2026-11-09 (fewer-comments sweep)

### _safe_filters

Textual's ``Monochrome`` filter (on when ``NO_COLOR`` is set, on a truecolor terminal) reads
``style.color`` of every segment, and a segment can have no style: a blank line does. On the
first full repaint (a resize, going full screen) it raised and took spektr down (2026-11-07).
Its sibling ``NoColor`` already passes unstyled segments through; this does the same.

### _coalesce_sync_frames

One Textual frame, one queue entry: hold begin..end together through the writer queue.

``App._display`` brackets each repaint in synchronized-output markers, but
writes the markers as separate queue entries from the chunks between them
(on Windows the payload is also split into 8 KiB chunks). The direct and
sixel writers already send each frame as one write. Merge the bracketed
runs at the queue so a Textual frame is one entry like the others: the byte
stream is unchanged, only the queue accounting and the atomicity improve.
Patches ``WriterThread.write`` once for the run, like the other Textual
patches; a single write is already one entry and passes straight through.

### CELL_ASK_S

After a resize, this long with no other one before the cell size is asked again (on_resize).

### _swallow_late_replies

Keep spektr's own terminal answers from becoming key presses, for the whole run.

``termcaps`` asks the terminal two questions at start (``CSI 16 t`` for the cell
size, ``CSI c`` for DA1) and stops listening after 0.25 s. An answer that
comes later (SSH, a slow first start) reaches Textual, whose parser does not
know either reply and, after its escape timeout, replays it as keys --
``[``, ``6``, ``;``, ``2``, ``0``, ``;``, ``1``, ``0``, ``t`` -- which hit
spektr's bindings. Both Windows and Linux drivers turn bytes into events
through ``XTermParser``, so the filter patches that class, the way
``_safe_filters`` patches Textual's filters. Only the two answers are
swallowed (a cell-size answer also updates ``app.termcaps.cell_px``); the
sync-mode answer, in-band resize, keys, mouse and paste pass through.

### _swallow_late_replies._feed

end of input with a held fragment: hand it over, then close

paste passes untouched until its end marker

Held here, not handed to the parser: the rest may complete the
answer on the next feed, and must never reach the parser.

### Spektr.__init__

the terminal's glow, read when settings open

### Spektr._guard

A timer's callback that does nothing once the picture is gone.

Timers can fire while the app shuts down, after the visualiser has been unmounted: the
status banner's 3.5 s timer did, and ``self.viz`` raised NoMatches, which Textual treats
as a crash. A callback that finds no visualiser has nothing left to do. The same for `ScreenStackError`,
which mounting a panel raises once the last screen is gone: quitting just before the first-start question
opened ended in a traceback.

### Spektr._answer_preset

Yes: the maker's setup, through the same setters the settings panel uses. No: the
defaults. Saved either way, with the random theme, so it is never asked again.

### Spektr._apply_preset

shuffle and glow: off in the preset, as they are by default; nothing to start.

### Spektr._maybe_tip

no footer, or no room beside its keys: no tip, not a worse one

### Spektr._tip_spot

Where a tip can go: the empty right end of the footer, past its last key, in the
footer's own colours. (x, width, text colour, background), or None if there is no room.

### Spektr.on_resize

The cell count changed: maybe the font size did too (zoom, ctrl+scroll), and the cell size
in pixels was asked only at start (termcaps.py). Ask again once the resizing settles.

### Spektr._ask_cell_size

``CSI 16 t`` again. The answer comes in through Textual's input, where the late-answer
filter takes it out and sets ``termcaps.cell_px``; sixel and the round modes read that every
frame. Only where the terminal answered at start: one that did not would not now either.

### Spektr.action_shuffle_now

One shuffle step right now, the way shuffle would take it, whether or not shuffle is on.

It does not turn shuffle on or off and does not touch the saved mode and theme. With
shuffle on, its clock starts over, so the next step does not come straight after.

### _poll_lyrics

── the Lyrics mode ────────────────────────────────────────────────────

The clock follows the media session's own position when it reports one
(Windows and Linux players mostly do), read once a second while Lyrics
is on screen, and pauses when the player pauses. When a player reports
none, the clock starts when we hear about the song, half a poll back to
pay for the delay, and the [ and ] keys correct it by hand. The rest is
in docs/code-notes/spektr_audio/lyrics.md.

### Spektr._look_up_lyrics

the loop holds tasks weakly; keep this one alive

### Spektr._lyric_rows

The song's words, their times, and both as pairs, built once per song (and length), not once a frame.

A new tuple every frame also defeated every cache in the lyric modes keyed on it.

### Spektr._show_status_after_splash

The start-up status, once the splash is gone: drawn during it, its build (about 40 ms)
landed on the glint as a late frame, since the splash grew to about 1.8 s.

### Spektr._apply_glow_on_start

Changing the shader makes the terminal reload its settings and compile the shader; it
stalls a moment. Done during the splash, that stall lands on the animation.
Wait until the splash is gone.


## `_render_spans_only`: Textual's partial repaint, cut on the left (2026-11-14)

The bug: pixels on, Windows Terminal, a banner slides. A strip of the picture as tall as the
banner goes blank, full width, then comes back. Again and again until the banner stops. With glow
on the glow dies with the strip, so it reads as tearing.

The cause is in Textual 8.0.2, `ChopsUpdate.render_segments`. A partial repaint has spans (row,
x1, x2) and chops (one strip per widget piece on that row). For a chop that starts left of the
span, Textual crops the right end only. It moves to the chop's left edge and writes from there.
The banner moves one cell. The cell it left belongs to the picture's chop, which starts at column
0. So Textual writes the picture's row as text from column 1 to the banner. Text over a sixel
image erases the image in those cells (Windows Terminal, `ImageSlice::EraseCells`). The direct
writer puts the image back a frame later. That is the blink.

The fix: our own `render_segments`, installed on `ChopsUpdate` when this module loads. Same
loop, but the strip is cropped on both sides and the cursor goes to `max(x, x1)`. Textual now
writes only the cells that changed. If Textual moves `ChopsUpdate`, the install fails quietly
and Textual's own render stays.

Proof: the write log showed `ESC[30;1H` and 130 blank cells for a dirty region starting at
column 135. Screenshots at about 33 a second, picture fully lit: a 161 px blank band in 8 runs of 8
before, 0 in 3,015 grabs after. Test: `tests/test_sixel_tear.py`.

Not fixed: the few cells a sliding banner just left show Textual's old text picture until the
next image, at most 33 ms. Small, beside the banner.

## `Spektr.action_lyric_settings` (2026-11-14)

The lyrics page. `_settings_rows` still builds every row; nothing was moved out of it, so the
tests that look a row up there keep working. `action_settings` takes the rows named in
`LYRIC_ROWS` out and puts one door row in their place: key `lyrics`, → opens the page. The page
is the same `SettingsPanel` with another title. Esc saves and opens the settings again on the
door (`start="lyrics"`), so it reads as going back, not as starting over.

`_lyrics_words` applies the two settings that are about time: `lyrics_delay_ms` comes off the
clock's position, and `lyric_sweep` snaps the progress (`lyrics.snap_sweep`, the function the
Android engine uses). `_step_lyrics_delay` moves the offset 50 ms a press, to 3 s either way.

## `_display` and `_end_update`: the picture rides in Textual's write (2026-11-15)

`_display` used to call Textual, then tell the visualiser to forget what was painted over. The
repair came a tick later, in another write. Now `_display` leaves the update in `_riding`, and
`_end_update` (Textual calls it right before its end-of-frame marker) hands it to
`viz.ride_along`, which writes the picture's cells back inside the same frame. When Textual wrote
nothing (headless, a batch) `_end_update` never runs, and `_display` does the old forget. See
widget.md, "One write". Check after a Textual upgrade: `_begin_update` / `_end_update` must still
bracket the write in `App._display`.


## `Spektr.action_source_settings` (2026-11-25)

The source rows (`SOURCE_ROWS`) live on a page of their own, like the lyrics page: the main
settings shows one **source** row (`→ open`), the page shows **listen to**, **device** and
**now**. Both changeable rows are `live` + `step`, not choices: the device list depends on the
input, so it is read fresh on each step (`capture.device_names`), and the panel's own values
never go stale. A change calls `viz.set_source` (the widget sets the analyser's voice profile)
and saves.

## `Spektr.action_pick_font` (F, 2026-12-03)

The tablet has a font sheet per mode; the desktop had three settings rows (lyric style, TTY style,
lyric line font), seen only after the panel closed. Changing the font was not as elegant as on the
tablet. Now F opens a `Picker` for the mode on screen: the styles it takes
(`fontstyles.offered`), each tagged with its Latin face and an about line naming its face per
script; Lyric Line also lists the grid letter fonts (`grid:<key>`: style terminal plus that font).
Moving previews at once (`put` sets the setting and redraws); Esc restores all three settings as
they were; Enter saves. A mode that draws its own letters gets a note naming the three that take a
font. The terminal cannot draw each row in its own typeface, so the preview is the mode itself,
live behind the list. Tests: tests/test_font_picker.py.

## The font list's warning (2026-12-08)

`_font_note(mode)`: the styles `fontstyles.refusal` turns down for the mode, and the user's own
fonts it turns down by family, as one warning line over the F list. TTY: "Not every font fits TTY:
it is a terminal, every letter one width", bold, rounded, serif, handwritten and proportional own
fonts. Lyrics: handwritten and pixel, with the reason. Lyric Line takes all: no note. Before this a
dropped-in proportional font just was not in TTY's list, with no word why.

## Help: "your own fonts" (2026-12-08)

`_help_fonts`: a section on the help's files page. How (drop a .ttf or .otf, then shift F on
Lyrics, Lyric Line or TTY), the folder (`ownfonts.folder`), TTY's monospaced rule, what happens to
a script the font lacks, and the families found so far. The list shows each entry's first line cut
at the panel's width, the rest in the box under it: first lines stay within 41 characters.
"worth trying" gains a fonts line; the picker heading says "shift F".

## `_pick_google_font`

Shift+F's last entry, "get more fonts…": the free fonts (googlefonts.py) in a FontPicker. The font
under the cursor is fetched 0.45 s after the cursor rests (no download per key while scrolling),
in a worker thread, and shown only if the cursor is still on it. Enter keeps it (the previewed
file is moved, else fetched), Esc drops every preview and puts the old style back, Delete removes a
kept one and leaves it listed to get again. TTY lists the monospaced families. In the main list a
kept one is tagged "downloaded" and Delete removes it; a removed font in use falls back to clean
(TTY: pixel).

## Font list look (`FontPicker` CSS)

A card floating at the right edge, centred top to bottom, the height of what it holds: rounded
accent border, title centred, a boxed filter, the about box under the list. Since 2026-12-09. Not full
screen and not dimmed: a full-screen overlay hid
the header and the text-mode lyrics it previews. The rules sit at the END of the CSS: the generic
`Picker` rules below them had won before. `widget._stage_width` counts a card up to 6 columns off
the right edge as beside the words. Descriptions short: faces by script, no folder path.

## `mode_shown`, `_fit_glow` (2026-12-09)

The visualiser reports each mode change. 0.6 s after a mode settles, `_fit_glow` rewrites the
installed Windows Terminal shader tight (a lyric mode) or full (any other) through `glow.tighten`;
the wait keeps a run through the mode list from reloading the shader each step. Glow off: nothing.
`on_unmount` puts the full shader back before the glow cleanup.

## The lyric line font row, removed (2026-12-09)

Shift+F's letters section (Lyric Line) is where the FIGlet and TheDraw fonts are
picked now, previewed on the line. The row left `LYRIC_ROWS` and `_settings_rows`; the lyrics door's
note says fonts are on Shift+F. `settings.lyric_line_font`, `_set_lyric_line_font` and `lyric_fonts`
stay: the card writes the setting, and a saved pick carries over.

## Help: font card keys, live free count (2026-12-09)

`_help_sections` has "in the font card: shift F" on the keys page (HELP_PAGES): tab, click,
delete, ctrl o, ctrl x twice. `_help_fonts` counts `googlefonts.families()` live (was a fixed
2,041) and names the rounded (Baloo, six Indian scripts) and pixel (DotGothic16, Japanese) faces.

## `max-width: 100vw` on the panels, and `_clear_banners_off`

A panel is 42 to 58 cells wide and docks right, so on a narrower terminal its left side hung off the
screen: the setting names. Both the panel and the box
round it are held: the box is `width: auto` and takes the panel's written width, not its held one.
The banner layer is above the panels on purpose (a warning must be seen), so on a
small terminal the "listening" banner lay over the help just opened. `_open_overlay` folds the plain ones
that overlap the panel, once, after its first layout; warnings and errors stay. Tests:
`tests/test_flashing_and_reach.py`.

One refresh after the mount a busy machine may not have laid the panel out: its box has no area and overlaps
nothing. So an empty box means look again in 50 ms, up to 40 times.

## `_flash_rows` and `_about_mode`

The help page and the mode list read `modes.FLASHES`; no list of names is written twice in the app.

## `OptionList { min-width: 12 }`

Panels take a share of the window. A few columns wide, the share left a list no column at all, and Textual's
`OptionList` raises while it lays that out. With a least width the list is cut at the edge instead.
