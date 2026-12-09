"""Filterable picker overlays with live preview."""

from __future__ import annotations

import time
from typing import Callable, Sequence

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.dom import NoScreen
from textual.widget import Widget
from textual.widgets import Input, Label, OptionList, Static
from textual.widgets.option_list import Option

from ..palette import resolve_colour
from . import keys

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
    """A docked overlay panel returning the chosen item, or None if cancelled."""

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
        note: str = "",
        hint: str = "",
    ):
        super().__init__()
        self._title = title
        self._note = note
        self._hint = hint or "↑↓ preview · ⏎ keep · esc cancel"
        self._about = about or {}
        self._items = list(items)
        self._current = current
        self._on_preview = on_preview
        self._labels = labels or {}
        self._display = display or {}
        self._shown: list[str] = list(items)
        self._on_done = on_done

    def compose(self) -> ComposeResult:
        with Vertical(id="panel"):
            yield Label(self._title, id="title")
            if self._note:
                # A warning that holds for the whole list (TTY takes only some fonts).
                yield Static(markup_safe(self._note), id="note")
            yield Input(placeholder="filter…", id="filter")
            yield OptionList(id="list")
            yield Static("", id="about")
            yield Label(keys.hint(self._hint), id="hint")

    def on_mount(self) -> None:
        self.query_one("#about", Static).display = bool(self._about)
        self._repopulate()
        ol = self.query_one("#list", OptionList)
        if self._current in self._shown:
            ol.highlighted = self._shown.index(self._current)
        self.query_one("#filter", Input).focus()
        self._show_about()

    def _label_for(self, name: str) -> str:
        """One option's text, on one line: the name, and its tag in a dim column at the right edge (a mode's family, a theme's light or dark)."""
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
        """Whether an item survives the filter."""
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


class FontPicker(Picker):
    """The font list, and where your fonts are looked after (user, 2026-12-09: Shift+F manages
    them, look B, a card). Items come in ``sections`` (styles, letters, yours, free), each under
    its title while the filter is empty; Tab and Shift+Tab jump from one to the next and the line
    of tabs under the title says where the cursor is. Filtering gives one flat list, best match
    first. Delete removes the font under the cursor when ``on_remove`` says it may go (a font
    fetched from Google Fonts), as easily as Enter got it; Ctrl+X twice removes every downloaded
    one (``on_remove_all`` gives back the items that went); Ctrl+O opens the fonts folder.
    ``foot`` gives the line over the keys (how many fonts, how much room). All keys are taken from
    the filter box: Backspace still edits it.

    The list only moves the cursor: what the lyrics show changes through ``on_preview``, as with
    every picker, and only for the font under the cursor. Titles are rows the cursor never rests
    on, so no title is ever previewed."""

    BINDINGS = [
        *Picker.BINDINGS,
        Binding("delete", "remove", "Remove", show=False, priority=True),
        Binding("tab", "section(1)", "Next", show=False, priority=True),
        Binding("shift+tab", "section(-1)", "Back", show=False, priority=True),
        Binding("ctrl+o", "folder", "Folder", show=False, priority=True),
        Binding("ctrl+x", "remove_all", "Remove all", show=False, priority=True),
    ]

    #: Seconds within which a second Ctrl+X removes every downloaded font.
    ARM_SECONDS = 3.0

    def __init__(self, title: str, items, on_remove: Callable[[str], bool] | None = None,
                 sections: dict[str, str] | None = None, foot: Callable[[], str] | None = None,
                 on_folder: Callable[[], None] | None = None,
                 on_remove_all: Callable[[], list] | None = None, **kw):
        super().__init__(title, items, **kw)
        self._on_remove = on_remove
        self._sections = dict(sections or {})
        self._foot = foot
        self._on_folder = on_folder
        self._on_remove_all = on_remove_all
        self._rows: list[str | None] = []      # option index -> item; None: a section's title
        self._armed = 0.0

    def compose(self) -> ComposeResult:
        with Vertical(id="panel"):
            yield Label(self._title, id="title")
            if self._sections:
                yield Static("", id="tabs")
            if self._note:
                yield Static(markup_safe(self._note), id="note")
            yield Input(placeholder="filter…", id="filter")
            yield OptionList(id="list")
            yield Static("", id="about")
            if self._foot is not None:
                yield Static("", id="foot")
            yield Label(keys.hint(self._hint), id="hint")

    def on_mount(self, event) -> None:
        # Textual runs a handler on every class up the chain: Picker's would then put the cursor
        # by its own count (no titles) and preview the wrong font. Stop it here.
        event.prevent_default()
        self.query_one("#about", Static).display = bool(self._about)
        # Straight onto the font in use: one move, to what the lyrics already show.
        self._repopulate(prefer=self._current)
        self.query_one("#filter", Input).focus()
        self._show_about()
        self._show_tabs()
        self._show_foot()

    def _match(self, query: str, item: str) -> bool:
        """By key or by the name shown: "get more" finds the free fonts' entry."""
        return _fuzzy(query, item) or _fuzzy(query, self._display.get(item, ""))

    def _rank(self, query: str, item: str) -> int:
        """Best first: the name itself, then names starting with the words, then holding them,
        then the loose matches (2,041 names: "Anton" must not sit under "Alumni Sans...")."""
        q = query.strip().lower()
        name = self._display.get(item, item).lower()
        if not q or name == q:
            return 0
        return 1 if name.startswith(q) else 2 if q in name else 3

    def _repopulate(self, query: str = "", prefer: str | None = None) -> None:
        found = [i for i in self._items if self._match(query, i)]
        ranked = bool(query.strip())
        self._shown = sorted(found, key=lambda i: self._rank(query, i)) if ranked else found
        ol = self.query_one("#list", OptionList)
        ol.clear_options()
        self._rows, options, last = [], [], None
        for item in self._shown:
            sec = self._sections.get(item)
            if sec and not ranked and sec != last:
                gap = "" if last is None else "\n"
                options.append(Option(f"{gap}[b dim]{sec.upper()}[/]", disabled=True))
                self._rows.append(None)
                last = sec
            options.append(Option(self._label_for(item)))
            self._rows.append(item)
        if options:
            ol.add_options(options)
            ol.highlighted = self._row_near(self._rows.index(prefer) if prefer in self._rows else 0)

    def _row_near(self, at: int) -> int:
        """The item row at ``at`` or the next one down (else up): never a title."""
        for k in [*range(at, len(self._rows)), *range(at - 1, -1, -1)]:
            if 0 <= k < len(self._rows) and self._rows[k] is not None:
                return k
        return 0

    def _selected(self) -> str | None:
        i = self.query_one("#list", OptionList).highlighted
        if i is None or i >= len(self._rows):
            return None
        return self._rows[i]

    def action_move(self, delta: int) -> None:
        items = [k for k, r in enumerate(self._rows) if r is not None]
        if not items:
            return
        ol = self.query_one("#list", OptionList)
        cur = ol.highlighted or 0
        at = min(range(len(items)), key=lambda n: abs(items[n] - cur))
        ol.highlighted = items[max(0, min(len(items) - 1, at + delta))]
        self._preview_current()

    def _show_about(self) -> None:
        super()._show_about()
        self._show_tabs()

    # ── sections ────────────────────────────────────────────────────────────

    def _section_names(self) -> list[str]:
        names: list[str] = []
        for item in self._rows:
            sec = self._sections.get(item) if item is not None else None
            if sec and sec not in names:
                names.append(sec)
        return names

    def _show_tabs(self) -> None:
        if not self._sections:
            return
        tabs = self.query_one("#tabs", Static)
        if self.query_one("#filter", Input).value.strip():
            tabs.update("[dim]all fonts, best match first[/dim]")
            return
        here = self._sections.get(self._selected() or "")
        cells = [f"[reverse b] {n} [/]" if n == here else f" {n} " for n in self._section_names()]
        tabs.update("  ".join(cells) + "   [dim]tab ⇥[/dim]")

    def on_option_list_option_selected(self, event) -> None:
        """A click on a row picks it, as Enter does. Clicks only moved the cursor, so "get more
        fonts…", which shows nothing under the cursor, looked dead to a mouse (user, 2026-12-09)."""
        event.stop()
        self.action_choose()

    def action_section(self, step: int) -> None:
        """Jump to the first font of the next (or the last) section."""
        names = self._section_names()
        if not names or self.query_one("#filter", Input).value.strip():
            return
        here = self._sections.get(self._selected() or "")
        k = names.index(here) if here in names else -1
        want = names[(k + step) % len(names)]
        row = next(n for n, r in enumerate(self._rows) if r is not None and self._sections.get(r) == want)
        self.query_one("#list", OptionList).highlighted = row
        self._preview_current()

    # ── looking after the fonts ─────────────────────────────────────────────

    def _show_foot(self) -> None:
        if self._foot is not None:
            self.query_one("#foot", Static).update(self._foot())

    def _drop(self, names) -> None:
        """Take items out and rebuild, the cursor kept near where it was."""
        ol = self.query_one("#list", OptionList)
        at = ol.highlighted or 0
        for name in names:
            if name in self._items:
                self._items.remove(name)
            if self._current == name:
                self._current = None
        self._repopulate(self.query_one("#filter", Input).value)
        if self._rows:
            ol.highlighted = self._row_near(min(at, len(self._rows) - 1))
        self._show_about()
        self._show_tabs()
        self._show_foot()

    def action_remove(self) -> None:
        name = self._selected()
        if not name or self._on_remove is None or not self._on_remove(name):
            return
        self._drop([name])

    def action_remove_all(self) -> None:
        """Every downloaded font, on a second Ctrl+X within ARM_SECONDS (one stray key press
        must not empty the folder)."""
        if self._on_remove_all is None:
            return
        now = time.monotonic()
        if now - self._armed > self.ARM_SECONDS:
            self._armed = now
            self.app.notify("font — press Ctrl+X again to remove every downloaded font", timeout=3)
            return
        self._armed = 0.0
        self._drop(self._on_remove_all())

    def action_folder(self) -> None:
        if self._on_folder is not None:
            self._on_folder()

    def relabel(self, name: str, label: str) -> None:
        """Change one item's tag (a font now downloaded), keeping the cursor."""
        self._labels[name] = label
        ol = self.query_one("#list", OptionList)
        at = ol.highlighted
        self._repopulate(self.query_one("#filter", Input).value)
        if at is not None and self._rows:
            ol.highlighted = self._row_near(min(at, len(self._rows) - 1))


class LoadoutPicker(Picker):
    """Pick which modes the interface offers, and name the sets you keep."""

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
        self._saved: dict[str, list[str]] = dict(saved or {})
        self._on_delete = on_delete
        picked = set(chosen or ())
        self._chosen: set[str] = {i for i in self._items if i in picked} or set(self._items)
        self._rows: list[tuple[str, str]] = []

    def compose(self) -> ComposeResult:
        with Vertical(id="panel"):
            yield Label(self._title, id="title")
            yield Input(placeholder="filter…", id="filter")
            yield OptionList(id="list")
            yield Static("", id="about")
            yield Label(keys.hint("space pick · a all · n none\n"
                                  "/ filter · s save · d delete\n"
                                  "⏎ apply · esc cancel"), id="hint")

    def on_mount(self) -> None:
        self._repopulate()
        self.call_after_refresh(self._settle)

    def _settle(self) -> None:
        """Put the cursor on the running mode and give the list the keyboard."""
        ol = self.query_one("#list", OptionList)
        at = self._row_index(("mode", self._current or ""))
        if at is not None:
            ol.highlighted = at
        ol.focus()
        self._show_about()

    def _row_index(self, row) -> int | None:
        try:
            return self._rows.index(row)
        except ValueError:
            return None

    def _label_for_row(self, kind: str, name: str) -> str:
        """One row's text."""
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
        self._shown = [n for k, n in rows if k == "mode"]
        ol = self.query_one("#list", OptionList)
        ol.clear_options()
        if rows:
            ol.add_options([self._label_for_row(k, n) for k, n in rows])
            ol.highlighted = 0

    def _refresh_rows(self) -> None:
        """Redraw in place, holding the cursor still."""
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

    def action_toggle(self) -> None:
        """Space: tick a mode, or load a saved loadout into the ticks."""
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
        self._repopulate(event.value)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self.query_one("#list", OptionList).focus()

    def on_option_list_option_selected(self, event) -> None:
        """Enter on the focused list means apply."""
        event.stop()
        self.action_choose()

    def _picked(self) -> list[str]:
        """The ticks, in roster order."""
        picked = [i for i in self._items if i in self._chosen]
        return [] if len(picked) == len(self._items) else picked

    def action_choose(self) -> None:
        self._finish(("apply", self._picked()))

    def action_cancel(self) -> None:
        self._finish(None)

    def _finish(self, value) -> None:
        """Hand focus back before the panel goes away."""
        try:
            self.screen.set_focus(None)
        except NoScreen:
            pass
        super()._finish(value)


class ColourPicker(Picker):
    """A :class:`Picker` over hex colours, shown with names and a swatch."""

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




_KEEP_OPEN = object()


class NamePrompt(Widget):
    """A single text field for naming something new — save-as, not pick-one."""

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
        self._about = about

    def compose(self) -> ComposeResult:
        with Vertical(id="panel"):
            yield Label(self._title, id="title")
            yield Input(placeholder=self._placeholder, id="name")
            if self._about:
                yield Static(markup_safe(self._about), id="about")
            yield Label(keys.hint("⏎ save · esc cancel"), id="hint")

    def on_mount(self) -> None:
        self.query_one("#name", Input).focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        value = self._resolve(event.value)
        if value is _KEEP_OPEN:
            return
        self._finish(value)

    def _resolve(self, text: str) -> str | None | object:
        """Hook: what to commit for the typed text."""
        return text.strip() or None

    def action_cancel(self) -> None:
        self._finish(None)

    def _finish(self, value: str | None) -> None:
        cb = self._on_done
        if cb is not None:
            self._on_done = None
            cb(value)


class HexPrompt(NamePrompt):
    """A colour entry field — #rrggbb, #rgb, or a colour name."""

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
    """Make ``text`` safe to drop into a Textual markup string."""
    return text.replace("[", r"\[")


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
    """``"m,space"`` -> ``"m / space"``, with the punctuation keys spelled out, and a capital
    spelled ``shift F``: "F" next to "f" read as the same key (user, 2026-12-08: "f is tied to
    full screen, so what exactly do you mean by F?")."""
    def one(k: str) -> str:
        k = k.strip()
        if len(k) == 1 and k.isalpha() and k.isupper():
            return f"shift {k}"
        return _KEY_LABEL.get(k, k)
    return " / ".join(one(k) for k in key.split(","))


class HelpPanel(Widget):
    """A guide in pages: what to try first, every key, what each feature does, the state of
    things now, where the files live. Left and right turn the page."""

    BINDINGS = [
        Binding("escape,enter,q,h,question_mark", "close", "Close", show=False),
        Binding("left", "page(-1)", "Previous page", show=False),
        Binding("right,tab", "page(1)", "Next page", show=False),
        Binding("up", "scroll(-1)", "Up", show=False),
        Binding("down", "scroll(1)", "Down", show=False),
        Binding("pageup", "scroll(-10)", "Page up", show=False),
        Binding("pagedown", "scroll(10)", "Page down", show=False),
    ]

    ROW_WIDTH = 52

    def __init__(
        self,
        sections: Sequence[tuple[str, Sequence[tuple[str, str]]]],
        on_done: Callable[[], None] | None = None,
        pages: Sequence[tuple[str, Sequence[str]]] | None = None,
    ):
        super().__init__()
        self._sections = list(sections)
        self._on_done = on_done
        self._full: list[str | None] = []
        #: (page name, the section headings on it). No pages: one page of everything.
        self._pages = list(pages) if pages else [("help", [h for h, _ in self._sections])]
        self._page = 0

    def compose(self) -> ComposeResult:
        with Vertical(id="panel"):
            yield Label(self._title(), id="title")
            yield OptionList(id="rows")
            yield Static("", id="about")
            yield Label(self._hint(), id="hint")

    def _title(self) -> str:
        """The page you are on, and how many: the whole list did not fit, and every name in it
        looked the same, so nobody could tell which page was open."""
        if len(self._pages) == 1:
            return "help"
        return f"help · {markup_safe(self._pages[self._page][0])} ({self._page + 1} of {len(self._pages)})"

    def _hint(self) -> str:
        if len(self._pages) == 1:
            return keys.hint("↑↓ move · esc close")
        n = len(self._pages)
        back, ahead = self._pages[(self._page - 1) % n][0], self._pages[(self._page + 1) % n][0]
        return keys.hint(f"← {markup_safe(back)} · {markup_safe(ahead)} → · ↑↓ move · esc close")

    def on_mount(self) -> None:
        self._fill()

    def _fill(self) -> None:
        rows = self.query_one("#rows", OptionList)
        rows.clear_options()
        entries = self._entries()
        self._full = [full for _, full in entries]
        rows.add_options([
            Option(line, disabled=full is None) for line, full in entries
        ])
        rows.styles.max_height = max(4, min(len(entries), self.app.size.height - 14))
        first = next((i for i, full in enumerate(self._full) if full is not None), None)
        if first is not None:
            rows.highlighted = first
        rows.focus()
        self.query_one("#title", Label).update(self._title())
        self.query_one("#hint", Label).update(self._hint())
        self._show_about()

    def action_page(self, delta: int) -> None:
        self._page = (self._page + delta) % len(self._pages)
        self._fill()

    def _page_sections(self) -> list[tuple[str, Sequence[tuple[str, str]]]]:
        on = set(self._pages[self._page][1])
        return [(h, items) for h, items in self._sections if h in on]

    def _entries(self) -> list[tuple[str, str | None]]:
        """The page's rows as (markup, full explanation or None for a heading or gap)."""
        merged: list[tuple[str, list[tuple[str, str]]]] = []
        for heading, items in self._page_sections():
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
        """Every page's rows as Textual markup, split out so a test can parse them."""
        keep, out = self._page, []
        for self._page in range(len(self._pages)):
            out += [line for line, _ in self._entries()]
        self._page = keep
        return out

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
    """An entry's explanation as the box shows it: the key named, the text begun with a capital and ended with a full stop."""
    text = text.strip()
    if not text:
        return key
    text = text[0].upper() + text[1:]
    if text[-1] not in ".!?:)":
        text += "."
    return f"{key}: {text}" if key else text
