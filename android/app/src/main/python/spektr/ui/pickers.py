"""Filterable picker overlays with live preview.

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
"""

from __future__ import annotations

from typing import Callable, Sequence

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.dom import NoScreen
from textual.widget import Widget
from textual.widgets import Input, Label, OptionList, Static
from textual.widgets.option_list import Option

from ..palette import resolve_colour

#: Characters a picker row has, name and tag together: a 48-wide panel less
#: its border, padding, scrollbar and the list's own margin. The same figure
#: the settings panel uses, because the panels are meant to read as one set.
ROW_WIDTH = 41


def fit(text: str, room: int) -> str:
    """``text`` cut to ``room`` characters, with an ellipsis when it was cut."""
    return text if len(text) <= room else text[: max(0, room - 1)] + "…"


def _fuzzy(query: str, candidate: str) -> bool:
    """Subsequence match — 'ctp' finds 'catppuccin'."""
    if not query:
        return True
    q = query.lower()
    c = candidate.lower()
    if q in c:
        return True
    i = 0
    for ch in c:
        if ch == q[i]:
            i += 1
            if i == len(q):
                return True
    return False


class Picker(Widget):
    """A docked overlay panel returning the chosen item, or None if cancelled.

    ``on_done(value)`` is called exactly once, when the user chooses (with a
    string) or cancels (with None). The caller is expected to remove this
    widget afterwards.

    Styling lives in the App CSS (see Spektr.CSS) because a widget's own CSS
    attribute is not applied to widgets mounted after the app starts.
    """

    BINDINGS = [
        Binding("up", "move(-1)", "Up", show=False),
        Binding("down", "move(1)", "Down", show=False),
        Binding("pageup", "move(-8)", "Page up", show=False),
        Binding("pagedown", "move(8)", "Page down", show=False),
        Binding("enter", "choose", "Choose", show=False),
        Binding("escape", "cancel", "Cancel", show=False),
    ]

    def __init__(
        self,
        title: str,
        items: Sequence[str],
        current: str | None = None,
        on_preview: Callable[[str], None] | None = None,
        labels: dict[str, str] | None = None,
        on_done: Callable[[str | None], None] | None = None,
        display: dict[str, str] | None = None,
        about: dict[str, str] | None = None,
    ):
        super().__init__()
        self._title = title
        #: item -> what it is, said in the box under the list for the item the
        #: cursor is on, the way the settings panel explains its rows. A list
        #: that printed every description under every name was a wall of
        #: prose; one description, for the one you are looking at, is not.
        self._about = about or {}
        self._items = list(items)
        self._current = current
        self._on_preview = on_preview
        self._labels = labels or {}
        #: item -> the name to *show*, where that differs from the name the
        #: item is selected and stored by. The subcell variants are registered
        #: as ``(o)`` and shown as ``(q)`` while the cell setting says
        #: quadrant, because the suffix is there to report the geometry the
        #: mode is actually drawing with.
        self._display = display or {}
        self._shown: list[str] = list(items)
        self._on_done = on_done

    def compose(self) -> ComposeResult:
        with Vertical(id="panel"):
            yield Label(self._title, id="title")
            yield Input(placeholder="filter…", id="filter")
            yield OptionList(id="list")
            yield Static("", id="about")
            yield Label("↑↓ preview · ⏎ keep · esc cancel", id="hint")

    def on_mount(self) -> None:
        self.query_one("#about", Static).display = bool(self._about)
        self._repopulate()
        ol = self.query_one("#list", OptionList)
        if self._current in self._shown:
            ol.highlighted = self._shown.index(self._current)
        self.query_one("#filter", Input).focus()
        self._show_about()

    # ── list management ──
    def _label_for(self, name: str) -> str:
        """One option's text, on one line: the name, and its tag in a dim
        column at the right edge (a mode's family, a theme's light or dark).

        One line, always. A second dim line under every name was how these
        used to carry a description, and a list of fifty two-line entries is
        a wall to read through to find a name you already know. What an item
        is goes in the box under the list instead, for the one the cursor is
        on (see :meth:`_show_about`).
        """
        mark = "▸ " if name == self._current else "  "
        tag = self._labels.get(name, "")
        shown = fit(self._display.get(name, name), ROW_WIDTH - 2 - len(tag) - 1)
        pad = " " * max(1, ROW_WIDTH - 2 - len(shown) - len(tag))
        line = f"{mark}{markup_safe(shown)}"
        return f"{line}{pad}[dim]{markup_safe(tag)}[/dim]" if tag else line

    def _about_text(self) -> str:
        """What the item under the cursor is, for the box under the list."""
        name = self._selected()
        return self._about.get(name, "") if name else ""

    def _show_about(self) -> None:
        if self._about:
            self.query_one("#about", Static).update(markup_safe(self._about_text()))

    def _match(self, query: str, item: str) -> bool:
        """Whether an item survives the filter. ColourPicker overrides this
        to also match a colour's display name."""
        return _fuzzy(query, item)

    def _repopulate(self, query: str = "") -> None:
        self._shown = [i for i in self._items if self._match(query, i)]
        ol = self.query_one("#list", OptionList)
        ol.clear_options()
        if self._shown:
            ol.add_options([self._label_for(i) for i in self._shown])
            ol.highlighted = 0

    def on_input_changed(self, event: Input.Changed) -> None:
        self._repopulate(event.value)
        self._preview_current()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self.action_choose()

    def on_option_list_option_highlighted(self, event) -> None:
        self._preview_current()
        self._show_about()

    # ── actions ──
    def _selected(self) -> str | None:
        ol = self.query_one("#list", OptionList)
        i = ol.highlighted
        if i is None or not self._shown or i >= len(self._shown):
            return None
        return self._shown[i]

    def _preview_current(self) -> None:
        name = self._selected()
        if name and self._on_preview:
            self._on_preview(name)

    def action_move(self, delta: int) -> None:
        ol = self.query_one("#list", OptionList)
        if not self._shown:
            return
        cur = ol.highlighted or 0
        ol.highlighted = max(0, min(len(self._shown) - 1, cur + delta))
        self._preview_current()

    def action_choose(self) -> None:
        self._finish(self._selected())

    def action_cancel(self) -> None:
        self._finish(None)

    def _finish(self, value: str | None) -> None:
        cb = self._on_done
        if cb is not None:
            self._on_done = None
            cb(value)


class LoadoutPicker(Picker):
    """Pick which modes the interface offers, and name the sets you keep.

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
    """

    BINDINGS = [
        *Picker.BINDINGS,
        Binding("space", "toggle", "Pick", show=False),
        Binding("a", "all", "All", show=False),
        Binding("n", "none", "None", show=False),
        Binding("s", "save", "Save", show=False),
        Binding("d", "delete", "Delete", show=False),
        Binding("slash", "focus_filter", "Filter", show=False),
    ]

    def __init__(self, title: str, items, chosen=None, saved=None,
                 on_delete=None, **kw):
        super().__init__(title, items, **kw)
        #: name -> the modes it offers. Held rather than re-read so deleting
        #: one redraws immediately instead of only after the panel reopens.
        self._saved: dict[str, list[str]] = dict(saved or {})
        self._on_delete = on_delete
        #: Modes ticked right now. Seeded from the active loadout, intersected
        #: with what is actually on offer so a stale name cannot be silently
        #: re-saved, and an empty one starts with everything ticked — "no
        #: restriction" and "all of them ticked" are the same picture, and
        #: starting blank would read as though the modes had been lost.
        picked = set(chosen or ())
        self._chosen: set[str] = {i for i in self._items if i in picked} or set(self._items)
        #: The rows on screen, as ``(kind, name)`` with kind "saved" or "mode".
        #: Parallel to the option list, so the cursor index means something
        #: whatever the filter is doing.
        self._rows: list[tuple[str, str]] = []

    def compose(self) -> ComposeResult:
        with Vertical(id="panel"):
            yield Label(self._title, id="title")
            yield Input(placeholder="filter…", id="filter")
            yield OptionList(id="list")
            yield Static("", id="about")
            yield Label("space pick · a all · n none · / filter\n"
                        "s save · d delete · ⏎ apply · esc cancel", id="hint")

    def on_mount(self) -> None:
        self._repopulate()
        # Both of these have to wait for the refresh, and for the same reason:
        # the panel is not settled yet and whatever is set here is overwritten.
        # Focus goes to the filter box, so every toggle key arrives as text —
        # pressing "n" filtered the list to modes matching "n" instead of
        # clearing the ticks — and the cursor snaps back to row 0, which on
        # this panel is a saved loadout, so the first space would load a set
        # rather than tick the mode you were looking at.
        self.call_after_refresh(self._settle)

    def _settle(self) -> None:
        """Put the cursor on the running mode and give the list the keyboard."""
        ol = self.query_one("#list", OptionList)
        at = self._row_index(("mode", self._current or ""))
        if at is not None:
            ol.highlighted = at
        ol.focus()
        self._show_about()

    # ── rows ──
    def _row_index(self, row) -> int | None:
        try:
            return self._rows.index(row)
        except ValueError:
            return None

    def _label_for_row(self, kind: str, name: str) -> str:
        """One row's text. Everything interpolated goes through markup_safe.

        Including the tickbox, which is not paranoia: ``[x]`` is a well-formed
        Textual tag, so the parser ate it and a ticked row rendered as a bare
        name, while ``[ ]`` came through untouched because the space makes it
        invalid markup — so exactly the ticked half of the list lost its box,
        which reads as a rendering quirk rather than as unescaped markup.
        """
        if kind == "saved":
            n = len(self._saved.get(name, ()))
            tag = f"{n} mode{'' if n == 1 else 's'}"
            shown = fit(name, ROW_WIDTH - 4 - len(tag) - 1)
            pad = " " * max(1, ROW_WIDTH - 4 - len(shown) - len(tag))
            return f" ★  {markup_safe(shown)}{pad}[dim]{tag}[/dim]"
        tag = self._labels.get(name, "")
        box = markup_safe("[x]" if name in self._chosen else "[ ]")
        mark = "▸" if name == self._current else " "
        shown = fit(self._display.get(name, name), ROW_WIDTH - 5 - len(tag) - 1)
        pad = " " * max(1, ROW_WIDTH - 5 - len(shown) - len(tag))
        line = f"{mark}{box} {markup_safe(shown)}"
        return f"{line}{pad}[dim]{markup_safe(tag)}[/dim]" if tag else line

    def _about_text(self) -> str:
        row = self._row()
        if row is None:
            return ""
        kind, name = row
        if kind == "saved":
            modes = self._saved.get(name, [])
            listed = ", ".join(modes[:6]) + (f" and {len(modes) - 6} more" if len(modes) > 6 else "")
            return (f"A loadout you saved. Space ticks its modes: {listed}."
                    if modes else "A loadout you saved, offering every mode.")
        return self._about.get(name, "")

    def _repopulate(self, query: str = "") -> None:
        rows: list[tuple[str, str]] = [
            ("saved", n) for n in self._saved if self._match(query, n)
        ]
        rows += [("mode", i) for i in self._items if self._match(query, i)]
        self._rows = rows
        # Kept in step for the base class, whose filter and preview paths read
        # it. Saved rows are not modes, so they are not in it.
        self._shown = [n for k, n in rows if k == "mode"]
        ol = self.query_one("#list", OptionList)
        ol.clear_options()
        if rows:
            ol.add_options([self._label_for_row(k, n) for k, n in rows])
            ol.highlighted = 0

    def _refresh_rows(self) -> None:
        """Redraw in place, holding the cursor still.

        ``OptionList`` has no way to restyle one row, so the whole list is
        rebuilt; without restoring ``highlighted`` afterwards the cursor would
        jump to the top on every single toggle.
        """
        ol = self.query_one("#list", OptionList)
        at = ol.highlighted
        ol.clear_options()
        if self._rows:
            ol.add_options([self._label_for_row(k, n) for k, n in self._rows])
            ol.highlighted = min(at or 0, len(self._rows) - 1)

    def _row(self) -> tuple[str, str] | None:
        ol = self.query_one("#list", OptionList)
        i = ol.highlighted
        if i is None or not self._rows or i >= len(self._rows):
            return None
        return self._rows[i]

    def _selected(self) -> str | None:
        """The base class's notion: the highlighted *mode*, or None."""
        row = self._row()
        return row[1] if row and row[0] == "mode" else None

    # ── actions ──
    def action_toggle(self) -> None:
        """Space: tick a mode, or load a saved loadout into the ticks.

        Loading does not close the panel. Seeing which modes a saved loadout
        holds — and being able to adjust them before applying — is most of why
        it sits in the same list as the modes rather than behind its own key.
        """
        row = self._row()
        if row is None:
            return
        kind, name = row
        if kind == "saved":
            picked = set(self._saved.get(name, ()))
            self._chosen = {i for i in self._items if i in picked}
        else:
            self._chosen.symmetric_difference_update({name})
        self._refresh_rows()

    def action_all(self) -> None:
        self._chosen = set(self._items)
        self._refresh_rows()

    def action_none(self) -> None:
        self._chosen = set()
        self._refresh_rows()

    def action_delete(self) -> None:
        row = self._row()
        if row is None or row[0] != "saved":
            return
        name = row[1]
        self._saved.pop(name, None)
        if self._on_delete is not None:
            self._on_delete(name)
        at = self.query_one("#list", OptionList).highlighted
        self._repopulate(self.query_one("#filter", Input).value)
        if self._rows:
            self.query_one("#list", OptionList).highlighted = min(
                at or 0, len(self._rows) - 1)

    def action_save(self) -> None:
        self._finish(("save", self._picked()))

    def action_focus_filter(self) -> None:
        self.query_one("#filter", Input).focus()

    def on_input_changed(self, event: Input.Changed) -> None:
        # No preview from here: the base class previews whatever the filter
        # lands on, which would change the running mode as you type.
        self._repopulate(event.value)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        # Enter in the filter goes back to the list rather than applying, so
        # narrowing and then ticking is one continuous motion.
        self.query_one("#list", OptionList).focus()

    def on_option_list_option_selected(self, event) -> None:
        """Enter on the focused list means apply.

        Needed because the list is what holds focus here. ``OptionList`` binds
        ``enter`` to its own ``select``, and a binding on the focused widget
        wins over one on an ancestor, so this panel's ``enter`` never ran and
        the modal could not be closed with it at all.
        """
        event.stop()
        self.action_choose()

    def _picked(self) -> list[str]:
        """The ticks, in roster order. All of them is stored as none of them.

        Freezing today's list would silently exclude any mode added later — a
        new release, or a plugin — from a loadout the user believes says "all".
        """
        picked = [i for i in self._items if i in self._chosen]
        return [] if len(picked) == len(self._items) else picked

    def action_choose(self) -> None:
        self._finish(("apply", self._picked()))

    def action_cancel(self) -> None:
        self._finish(None)

    def _finish(self, value) -> None:
        """Hand focus back before the panel goes away.

        This one focuses a child of its own — the base picker leaves focus on
        the filter box, which the screen releases on removal, but a focused
        ``OptionList`` survives as the focused node after its panel is gone,
        and every subsequent keystroke is delivered to a widget that is no
        longer in the tree. The symptom is the whole app going deaf.
        """
        try:
            self.screen.set_focus(None)
        except NoScreen:
            pass        # constructed without being mounted, as the tests do
        super()._finish(value)


class ColourPicker(Picker):
    """A :class:`Picker` over hex colours, shown with names and a swatch.

    The items are the hex strings themselves, so ``on_done`` hands back the
    exact colour to apply; ``names`` maps each hex to a display name, which
    the filter also searches — typing "red" finds ``#ff0000``. The swatch is
    a marked-up inline block that OptionList renders as a real colour patch:
    the point of a colour picker is to see the colour before choosing it.
    """

    def __init__(
        self,
        title: str,
        colours: Sequence[str],
        names: dict[str, str],
        current: str | None = None,
        on_preview: Callable[[str], None] | None = None,
        on_done: Callable[[str | None], None] | None = None,
    ):
        super().__init__(
            title, list(colours), current=current,
            on_preview=on_preview, on_done=on_done,
        )
        self._names = dict(names)

    def _match(self, query: str, item: str) -> bool:
        return _fuzzy(query, item) or _fuzzy(query, self._names.get(item, ""))

    def _label_for(self, colour: str) -> str:
        name = self._names.get(colour, colour)
        mark = "▸ " if colour == self._current else "  "
        return f"{mark}{name:<10} [on {colour}]      [/on] {colour}"




#: Sentinel: ``NamePrompt._resolve`` returns it to keep the prompt open
#: rather than committing anything.
_KEEP_OPEN = object()


class NamePrompt(Widget):
    """A single text field for naming something new — save-as, not pick-one.

    Picker and SettingsPanel both choose from something that already exists;
    saving a preset needs a name typed in, which neither of them does. Same
    docked-overlay shape and the same ``on_done`` contract (called once, with
    the typed name or ``None`` on cancel) so it drops into ``_open_overlay``
    unchanged.
    """

    BINDINGS = [
        Binding("escape", "cancel", "Cancel", show=False),
    ]

    def __init__(
        self,
        title: str,
        placeholder: str = "",
        on_done: Callable[[str | None], None] | None = None,
        about: str = "",
    ):
        super().__init__()
        self._title = title
        self._placeholder = placeholder
        self._on_done = on_done
        #: what the name is for, said under the field
        self._about = about

    def compose(self) -> ComposeResult:
        with Vertical(id="panel"):
            yield Label(self._title, id="title")
            yield Input(placeholder=self._placeholder, id="name")
            if self._about:
                yield Static(markup_safe(self._about), id="about")
            yield Label("⏎ save · esc cancel", id="hint")

    def on_mount(self) -> None:
        self.query_one("#name", Input).focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        value = self._resolve(event.value)
        if value is _KEEP_OPEN:
            return
        self._finish(value)

    def _resolve(self, text: str) -> str | None | object:
        """Hook: what to commit for the typed text.

        Returns the value to commit, ``None`` for commit-nothing (enter on an
        empty field), or :data:`_KEEP_OPEN` to keep the prompt open. Textual
        runs a message handler on every MRO class that defines it, so the
        validation lives here instead of in a subclass ``on_input_submitted``
        — otherwise the parent's handler commits whatever the subclass
        rejected.
        """
        return text.strip() or None

    def action_cancel(self) -> None:
        self._finish(None)

    def _finish(self, value: str | None) -> None:
        cb = self._on_done
        if cb is not None:
            self._on_done = None
            cb(value)


class HexPrompt(NamePrompt):
    """A colour entry field — #rrggbb, #rgb, or a colour name.

    NamePrompt's shape and ``on_done`` contract, with validation via the
    ``_resolve`` hook: the input is resolved to a canonical hex before it is
    handed back, and text that is not a colour keeps the prompt open with an
    error rather than committing nothing. Same docked-overlay shape, so it
    drops into ``_open_overlay`` unchanged.
    """

    def __init__(
        self,
        title: str,
        current: str = "",
        on_done: Callable[[str | None], None] | None = None,
    ):
        placeholder = f"#rrggbb, e.g. {current}" if current else "#rrggbb or a colour name"
        super().__init__(
            title, placeholder=placeholder, on_done=on_done,
            about="Type a colour as #rrggbb, #rgb, or a name such as coral or "
                  "teal. The picture shows it as soon as you press enter.",
        )

    def _resolve(self, text: str) -> str | None | object:
        colour = resolve_colour(text)
        if colour is None and text.strip():
            self.notify(
                f"{text.strip()!r} is not a colour. Try #rrggbb or a name",
                severity="error",
                timeout=3,
            )
            return _KEEP_OPEN
        return colour


def markup_safe(text: str) -> str:
    """Make ``text`` safe to drop into a Textual markup string.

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
    """
    return text.replace("[", r"\[")


#: How a Textual key name reads on a keyboard.
_KEY_LABEL = {
    "left_square_bracket": "[",
    "right_square_bracket": "]",
    "space": "space",
    "escape": "esc",
    "question_mark": "?",
    "minus": "-",
    "plus": "+",
}


def key_label(key: str) -> str:
    """``"m,space"`` -> ``"m / space"``, with the punctuation keys spelled out."""
    return " / ".join(_KEY_LABEL.get(k.strip(), k.strip()) for k in key.split(","))


class HelpPanel(Widget):
    """Every key the app answers to, plus where its files live.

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
    """

    BINDINGS = [
        Binding("escape,enter,q,h,question_mark", "close", "Close", show=False),
        Binding("up", "scroll(-1)", "Up", show=False),
        Binding("down", "scroll(1)", "Down", show=False),
        Binding("pageup", "scroll(-10)", "Page up", show=False),
        Binding("pagedown", "scroll(10)", "Page down", show=False),
    ]

    #: Characters a help row has: the panel is wider than the pickers, for
    #: the key column.
    ROW_WIDTH = 52

    def __init__(
        self,
        sections: Sequence[tuple[str, Sequence[tuple[str, str]]]],
        on_done: Callable[[], None] | None = None,
    ):
        super().__init__()
        self._sections = list(sections)
        self._on_done = on_done
        #: One per row of the list: the full explanation for an entry, None
        #: for a heading or a gap, which the cursor steps over.
        self._full: list[str | None] = []

    def compose(self) -> ComposeResult:
        with Vertical(id="panel"):
            yield Label("help", id="title")
            yield OptionList(id="rows")
            yield Static("", id="about")
            yield Label("↑↓ move · esc close", id="hint")

    def on_mount(self) -> None:
        rows = self.query_one("#rows", OptionList)
        entries = self._entries()
        self._full = [full for _, full in entries]
        rows.add_options([
            Option(line, disabled=full is None) for line, full in entries
        ])
        first = next((i for i, full in enumerate(self._full) if full is not None), None)
        if first is not None:
            rows.highlighted = first
        rows.focus()
        self._show_about()

    def _entries(self) -> list[tuple[str, str | None]]:
        """Each row as (markup, full explanation or None for a heading or gap).

        An entry and the dim lines after it that carry on its explanation are
        one entry here: its first words on the row, all of it in the box.
        """
        merged: list[tuple[str, list[tuple[str, str]]]] = []
        for heading, items in self._sections:
            entries: list[tuple[str, str]] = []
            for left, right in items:
                if not left and entries:
                    key, text = entries[-1]
                    entries[-1] = (key, f"{text} {right}")
                else:
                    entries.append((left, right))
            merged.append((heading, entries))
        width = min(12, max((len(k) for _, es in merged for k, _ in es), default=0))
        out: list[tuple[str, str | None]] = []
        for i, (heading, entries) in enumerate(merged):
            if i:
                out.append(("", None))
            out.append((f"[b]{markup_safe(heading)}[/b]", None))
            for key, text in entries:
                room = self.ROW_WIDTH - 2 - width - 2
                shown = fit(text, room)
                out.append((f"  {markup_safe(key.ljust(width))}  [dim]{markup_safe(shown)}[/dim]",
                            _sentence(key, text)))
        return out

    def _lines(self) -> list[str]:
        """The rows as Textual markup, split out so a test can parse them.

        This is the string that took the app down: markup that does not parse
        raises out of the compositor's reflow, so it is a crash on layout
        rather than a row that looks wrong. A test that checks the *content*
        of the sections — as every other test here does — cannot see it.
        """
        return [line for line, _ in self._entries()]

    def _show_about(self) -> None:
        i = self.query_one("#rows", OptionList).highlighted
        text = self._full[i] if i is not None and i < len(self._full) else None
        self.query_one("#about", Static).update(markup_safe(text or ""))

    def on_option_list_option_highlighted(self, event) -> None:
        self._show_about()

    def action_scroll(self, delta: int) -> None:
        rows = self.query_one("#rows", OptionList)
        step = rows.action_cursor_down if delta > 0 else rows.action_cursor_up
        for _ in range(abs(delta)):
            step()

    def action_close(self) -> None:
        if self._on_done:
            self._on_done()
        self.remove()


def _sentence(key: str, text: str) -> str:
    """An entry's explanation as the box shows it: the key named, the text
    begun with a capital and ended with a full stop."""
    text = text.strip()
    if not text:
        return key
    text = text[0].upper() + text[1:]
    if text[-1] not in ".!?:)":
        text += "."
    return f"{key}: {text}" if key else text
