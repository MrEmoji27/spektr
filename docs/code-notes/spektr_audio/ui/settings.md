# `spektr_audio/ui/settings.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `Setting`

One row of the settings panel: a label, a value, and how to change it.

Values are picked from a fixed list of stops rather than typed. Every
setting here has a small set of sensible values and a live preview, so
stepping through them with the arrow keys is both faster than typing and
impossible to get wrong — there is no invalid state to validate.

Audio source doesn't fit that shape — there's no fixed list to pick a
stop from, "next" is a one-way cycle spektr already does its own way (see
app.py's ``next_source``/``default_source``), and the value worth showing
is a live status string, not something read back out of a values dict.
``step``/``live`` are the escape hatch for exactly that row without
forcing every other row through the same generality: when ``step`` is
set, the panel calls it directly instead of walking ``choices``; when
``live`` is set, the displayed value comes from calling it fresh instead
of from the values dict, so the row reflects device switching actually
settling rather than the instant the key was pressed.

## `Setting.__init__`

*Line 57, above `self.fixed = fixed`:*

A readout, not a choice: shown without the arrows that say a row
can be changed.

## `Setting.about`

What this setting does, said when its row is the one you are on.

A note can be a callable, for a row whose explanation depends on the
state it is in: shuffle's says whether shuffle is on at all, and the
frame rate's says what display rate was detected.

## `SettingsPanel`

Live settings, in the same docked-overlay shape as the pickers.

Everything applies as you move — the visualiser is right there behind the
panel, and a settings screen you have to close to see the effect of is a
settings screen you fight with. There is no OK button for the same reason.

Each row is one line, its name and its value, and the values line up in
one column. What a setting does is said once, in the box under the list,
for the row you are on. Every row used to carry its note underneath it,
wrapped to the panel's edge rather than to the row's indent, so the panel
was a column of half-sentences that the rows had to be picked out of.

*Line 111, above `ROW_WIDTH = 42`:*

Characters a row has for its name and value: the panel's width, less
its border, padding and scrollbar, and the list's own margin.

## `SettingsPanel.on_mount`

*Line 142, above `if any(s.live is not None for s in self._settings):`:*

a `live` row (source) can keep changing after the key that
triggered it — the capture thread settles on its own schedule, not
on the next keypress — so it needs its own refresh rather than
waiting on user input to notice.

## `SettingsPanel._row_text`

*Line 158, above `value = f"‹ {_fit(value, room - 4)} ›"`:*

the row you are on shows it can be changed, left and right

## `SettingsPanel`: title, hint, start (2026-11-14)

Three optional arguments, for a page inside the settings: the title on top, the hint at the
foot ("esc back"), and `start`, the key of the row to open on.
