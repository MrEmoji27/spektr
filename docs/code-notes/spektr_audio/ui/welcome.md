# `spektr_audio/ui/welcome.py`

The welcome panel (2026-11-07). First start only: `config.load` found no settings file at all
(not an unreadable one: that is a problem, not a newcomer) and set `settings._first_run`.
`Spektr.on_mount` then calls `_offer_preset` at 1.6 s, which waits for the splash and for any other
panel, and opens `WelcomePanel` through `_open_overlay` like every other panel.

One question: try the maker's setup (presets.py)? `y` or enter: `_apply_preset` runs every value
that differs through the same setter the settings panel uses for that row, so the frame rate
retimes, eco re-plans, the chrome re-arms. `n` or escape: the defaults stay. Both save the
settings file, with the random theme, so a second start is not a first start. `q` answers no and quits.

Nothing covers the question. `_welcoming` is on from `on_mount` of a first start until the panel is gone, and while it is
on every notice waits in `_held_notices`. `_end_welcome` then shows the newest of each kind, and the answer's own note after
them. `q` closes the app before it answers, so none of them flash up on the way out.

Settings handed in from code (tests, tools, benches) never carry `_first_run`: no panel over them.

## The line about flashing light

It is on the first panel a new person sees, before any music plays, and points at the help page, which names the modes.
The names are not repeated here: the panel has to fit a small terminal.
