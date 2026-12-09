# `spektr_audio/ui/pickers.py`

Notes moved out of the code (see [the index](../../README.md)). Grouped by where they sit.

## `(module)`

Filterable picker overlays with live preview.

Cycling blind through a list with a toast notification is fine for three
options and unusable for thirty. This is the pattern cliamp uses and it's the
right one: a narrow panel down one side, arrow keys preview as you move, Enter
keeps, Escape puts back what you had.

The panels are *overlay widgets on the same screen* rather than ``ModalScreen``
layers. A pushed modal covers the whole terminal and hides whatever is beneath
it, so the visualiser disappeared the moment you opened a picker — you could
see nothing previewed live, because there was nothing to see. As a docked,
upper-layer widget the visualiser stays mounted and repainting behind the
panel, so the theme (or mode) you arrow through really shows up on the bands.

*Line 30, above `ROW_WIDTH = 41`:*

Characters a picker row has, name and tag together: a 48-wide panel less
its border, padding, scrollbar and the list's own margin. The same figure
the settings panel uses, because the panels are meant to read as one set.

## `Picker`

A docked overlay panel returning the chosen item, or None if cancelled.

``on_done(value)`` is called exactly once, when the user chooses (with a
string) or cancels (with None). The caller is expected to remove this
widget afterwards.

Styling lives in the App CSS (see Spektr.CSS) because a widget's own CSS
attribute is not applied to widgets mounted after the app starts.

## `Picker.__init__`

*Line 91, above `self._about = about or {}`:*

item -> what it is, said in the box under the list for the item the
cursor is on, the way the settings panel explains its rows. A list
that printed every description under every name was a wall of
prose; one description, for the one you are looking at, is not.

*Line 100, above `self._display = display or {}`:*

item -> the name to *show*, where that differs from the name the
item is selected and stored by. The subcell variants are registered
as ``(o)`` and shown as ``(q)`` while the cell setting says
quadrant, because the suffix is there to report the geometry the
mode is actually drawing with.

## `Picker`

*Line 126, above `def _label_for(self, name: str) -> str:`:*

── list management ──

## `Picker._label_for`

One option's text, on one line: the name, and its tag in a dim
column at the right edge (a mode's family, a theme's light or dark).

One line, always. A second dim line under every name was how these
used to carry a description, and a list of fifty two-line entries is
a wall to read through to find a name you already know. What an item
is goes in the box under the list instead, for the one the cursor is
on (see :meth:`_show_about`).

## `Picker._match`

Whether an item survives the filter. ColourPicker overrides this
to also match a colour's display name.

## `Picker`

*Line 177, above `def _selected(self) -> str | None:`:*

── actions ──

## `LoadoutPicker`

Pick which modes the interface offers, and name the sets you keep.

Every other picker here answers "which one now"; this one answers "which
ones at all". It is also the only place loadouts are saved, loaded and
deleted, because splitting "choose a set" from "name the set you just
chose" across two keys is what made the old preset pair awkward: you had
to know both, and neither showed you what the other had done.

Saved loadouts and modes share one flat list rather than sitting in
labelled groups. A header row that cannot be selected is a special case in
every direction — cursor movement, filtering, the empty list — and the
prefix already says which kind a row is: a star for a saved loadout, a
tickbox for a mode.

Finishing hands back ``("apply", names)`` or ``("save", names)``, or None
for cancel. "Save" has to travel back out to the app because naming needs
a prompt and this panel is the overlay — the app takes the names, asks for
one, and opens this panel again. Deleting needs no such round trip, so it
goes straight through ``on_delete``.

Two departures from the base picker, both forced by needing a
single-keystroke toggle:

* The **list** takes focus, not the filter box. ``Input`` consumes
  printable keys, so with the filter focused (what :class:`Picker` does)
  ``space`` would type a space instead of toggling and ``a``/``n`` would
  never reach a binding at all.
* The filter is therefore behind ``/``, and ``enter`` or ``escape`` inside
  it hands focus back to the list. Dropping the filter was the simpler
  option and the wrong one: this list is the full mode roster, well past
  what anyone wants to arrow through to find four names.

## `LoadoutPicker.__init__`

*Line 258, above `self._saved: dict[str, list[str]] = dict(saved or {})`:*

name -> the modes it offers. Held rather than re-read so deleting
one redraws immediately instead of only after the panel reopens.

*Line 262, above `picked = set(chosen or ())`:*

Modes ticked right now. Seeded from the active loadout, intersected
with what is actually on offer so a stale name cannot be silently
re-saved, and an empty one starts with everything ticked — "no
restriction" and "all of them ticked" are the same picture, and
starting blank would read as though the modes had been lost.

*Line 269, above `self._rows: list[tuple[str, str]] = []`:*

The rows on screen, as ``(kind, name)`` with kind "saved" or "mode".
Parallel to the option list, so the cursor index means something
whatever the filter is doing.

## `LoadoutPicker.on_mount`

*Line 285, above `self.call_after_refresh(self._settle)`:*

Both of these have to wait for the refresh, and for the same reason:
the panel is not settled yet and whatever is set here is overwritten.
Focus goes to the filter box, so every toggle key arrives as text —
pressing "n" filtered the list to modes matching "n" instead of
clearing the ticks — and the cursor snaps back to row 0, which on
this panel is a saved loadout, so the first space would load a set
rather than tick the mode you were looking at.

## `LoadoutPicker`

*Line 303, above `def _row_index(self, row) -> int | None:`:*

── rows ──

## `LoadoutPicker._label_for_row`

One row's text. Everything interpolated goes through markup_safe.

Including the tickbox, which is not paranoia: ``[x]`` is a well-formed
Textual tag, so the parser ate it and a ticked row rendered as a bare
name, while ``[ ]`` came through untouched because the space makes it
invalid markup — so exactly the ticked half of the list lost its box,
which reads as a rendering quirk rather than as unescaped markup.

## `LoadoutPicker._repopulate`

*Line 351, above `self._shown = [n for k, n in rows if k == "mode"]`:*

Kept in step for the base class, whose filter and preview paths read
it. Saved rows are not modes, so they are not in it.

## `LoadoutPicker._refresh_rows`

Redraw in place, holding the cursor still.

``OptionList`` has no way to restyle one row, so the whole list is
rebuilt; without restoring ``highlighted`` afterwards the cursor would
jump to the top on every single toggle.

## `LoadoutPicker`

*Line 386, above `def action_toggle(self) -> None:`:*

── actions ──

## `LoadoutPicker.action_toggle`

Space: tick a mode, or load a saved loadout into the ticks.

Loading does not close the panel. Seeing which modes a saved loadout
holds — and being able to adjust them before applying — is most of why
it sits in the same list as the modes rather than behind its own key.

## `LoadoutPicker.on_input_changed`

*Line 434, above `self._repopulate(event.value)`:*

No preview from here: the base class previews whatever the filter
lands on, which would change the running mode as you type.

## `LoadoutPicker.on_input_submitted`

*Line 439, above `self.query_one("#list", OptionList).focus()`:*

Enter in the filter goes back to the list rather than applying, so
narrowing and then ticking is one continuous motion.

## `LoadoutPicker.on_option_list_option_selected`

Enter on the focused list means apply.

Needed because the list is what holds focus here. ``OptionList`` binds
``enter`` to its own ``select``, and a binding on the focused widget
wins over one on an ancestor, so this panel's ``enter`` never ran and
the modal could not be closed with it at all.

## `LoadoutPicker._picked`

The ticks, in roster order. All of them is stored as none of them.

Freezing today's list would silently exclude any mode added later — a
new release, or a plugin — from a loadout the user believes says "all".

## `LoadoutPicker._finish`

Hand focus back before the panel goes away.

This one focuses a child of its own — the base picker leaves focus on
the filter box, which the screen releases on removal, but a focused
``OptionList`` survives as the focused node after its panel is gone,
and every subsequent keystroke is delivered to a widget that is no
longer in the tree. The symptom is the whole app going deaf.

*Line 481, on `pass`:*

constructed without being mounted, as the tests do

## `ColourPicker`

A :class:`Picker` over hex colours, shown with names and a swatch.

The items are the hex strings themselves, so ``on_done`` hands back the
exact colour to apply; ``names`` maps each hex to a display name, which
the filter also searches — typing "red" finds ``#ff0000``. The swatch is
a marked-up inline block that OptionList renders as a real colour patch:
the point of a colour picker is to see the colour before choosing it.

## `(module)`

*Line 521, above `_KEEP_OPEN = object()`:*

Sentinel: ``NamePrompt._resolve`` returns it to keep the prompt open
rather than committing anything.

## `NamePrompt`

A single text field for naming something new — save-as, not pick-one.

Picker and SettingsPanel both choose from something that already exists;
saving a preset needs a name typed in, which neither of them does. Same
docked-overlay shape and the same ``on_done`` contract (called once, with
the typed name or ``None`` on cancel) so it drops into ``_open_overlay``
unchanged.

## `NamePrompt.__init__`

*Line 551, above `self._about = about`:*

what the name is for, said under the field

## `NamePrompt._resolve`

Hook: what to commit for the typed text.

Returns the value to commit, ``None`` for commit-nothing (enter on an
empty field), or :data:`_KEEP_OPEN` to keep the prompt open. Textual
runs a message handler on every MRO class that defines it, so the
validation lives here instead of in a subclass ``on_input_submitted``
— otherwise the parent's handler commits whatever the subclass
rejected.

## `HexPrompt`

A colour entry field — #rrggbb, #rgb, or a colour name.

NamePrompt's shape and ``on_done`` contract, with validation via the
``_resolve`` hook: the input is resolved to a canonical hex before it is
handed back, and text that is not a colour keeps the prompt open with an
error rather than committing nothing. Same docked-overlay shape, so it
drops into ``_open_overlay`` unchanged.

## `markup_safe`

Make ``text`` safe to drop into a Textual markup string.

Textual reads ``[`` as the start of a tag, so any text that reaches a
markup string has to say when it means a literal bracket. This is not
hypothetical politeness: the ``[`` and ``]`` sensitivity keys are labelled
with the characters themselves, and the help panel built a row reading
``"  [           [dim]Sens -[/dim]"``. Textual took ``[           [dim]``
for one tag, found ``[/dim]`` closing nothing, and raised MarkupError out
of the compositor — which is a crash on layout, not a wrong-looking row,
so pressing ``h`` took the whole app down.

``textual.markup.escape`` is not enough on its own: it only escapes text
shaped like a tag, so ``escape("[b]")`` is escaped and ``escape("[")`` is
returned unchanged — which is exactly the case that breaks. A backslash
before every bracket is what Textual's parser actually wants.

Applied to every value interpolated into markup here, not only to key
labels: mode names come from plugins and theme names come from a config
file, and either could contain a bracket the same way.

## `(module)`

*Line 652, above `_KEY_LABEL = {`:*

How a Textual key name reads on a keyboard.

## `HelpPanel`

Every key the app answers to, plus where its files live.

Built from the live ``BINDINGS`` list rather than from a written-out copy.
A help screen is the one piece of documentation guaranteed to be read at
the moment someone is confused, and a hand-maintained one goes stale the
first time a key moves — this app's own README had drifted twice in a day
before anything checked it. Here there is nothing to keep in step: a
binding that exists is a line in the list, including the ones hidden from
the footer, which are the ones most worth a help screen in the first place.

Laid out the way the settings panel is: one line per entry, the keys and
terms in one column, and the whole of an entry's explanation in the box
under the list for the entry the cursor is on. An explanation used to
carry on over dim lines of its own, which is what made the panel hard to
read: a line with no key at its left read as a new entry.

*Line 695, above `ROW_WIDTH = 52`:*

Characters a help row has: the panel is wider than the pickers, for
the key column.

## `HelpPanel.__init__`

*Line 707, above `self._full: list[str | None] = []`:*

One per row of the list: the full explanation for an entry, None
for a heading or a gap, which the cursor steps over.

## `HelpPanel._entries`

Each row as (markup, full explanation or None for a heading or gap).

An entry and the dim lines after it that carry on its explanation are
one entry here: its first words on the row, all of it in the box.

## `HelpPanel._lines`

The rows as Textual markup, split out so a test can parse them.

This is the string that took the app down: markup that does not parse
raises out of the compositor's reflow, so it is a crash on layout
rather than a row that looks wrong. A test that checks the *content*
of the sections — as every other test here does — cannot see it.

## `_sentence`

An entry's explanation as the box shows it: the key named, the text
begun with a capital and ended with a full stop.

## `note` (2026-12-08)

`Picker(note=...)`: a warning over the whole list, under the title (`#note`, the theme's warning
colour). Empty: no row at all. The font list uses it.

## `key_label`: capitals read "shift F" (2026-12-08)

A one-letter capital key is spelled `shift F` in the help's keys page. "F" beside "f" (full
screen) read as one key; the user asked which was meant.

## `FontPicker`

The font list. Delete removes the font under the cursor when `on_remove` says it may go (a font
from Google Fonts), as easily as Enter got it (user, 2026-12-09); a priority binding, so the
filter box gives it up (Backspace still edits). The filter matches the shown name too, and ranks
the name itself first, then names starting with the words, then holding them, then loose matches:
2,041 names, and "Anton" sat under "Alumni Sans Collegiate One". `relabel` retags one row.

## FontPicker as the font care (2026-12-09)

`sections` put titles in the list (disabled rows; `_rows` maps option index to item, None for a
title; the cursor and `action_move` skip titles). Tab/Shift+Tab: `action_section`. `foot`,
`on_folder` (Ctrl+O), `on_remove_all` (Ctrl+X twice in 3 s). `on_mount` calls
`event.prevent_default()`: Textual also runs Picker's handler, which put the cursor by the
title-less count and previewed the wrong font. Filtering gives a flat ranked list, no titles.

## A click picks (2026-12-09)

`FontPicker.on_option_list_option_selected` calls `action_choose`. Before, the card had no
handler: a click moved the cursor and previewed, Enter kept. "get more fonts…" previews nothing,
so to a mouse it did nothing at all (the user). Now a click on any row is Enter on it; the
section titles are disabled rows and take no click.
