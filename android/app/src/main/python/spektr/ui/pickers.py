"""Filterable picker overlays with live preview."""

from __future__ import annotations

from typing import Callable, Sequence

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.dom import NoScreen
from textual.widget import Widget
from textual.widgets import Input, Label, OptionList

from ..palette import resolve_colour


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
    ):
        super().__init__()
        self._title = title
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
            yield Input(placeholder="filter…", id="filter")
            yield OptionList(id="list")
            yield Label("↑↓ preview · ⏎ keep · esc cancel", id="hint")

    def on_mount(self) -> None:
        self._repopulate()
        ol = self.query_one("#list", OptionList)
        if self._current in self._shown:
            ol.highlighted = self._shown.index(self._current)
        self.query_one("#filter", Input).focus()

    def _label_for(self, name: str) -> str:
        """One option's text: the name, plus its blurb on its own dim line."""
        extra = self._labels.get(name)
        mark = "▸ " if name == self._current else "  "
        line = f"{mark}{markup_safe(self._display.get(name, name))}"
        return f"{line}\n    [dim]{markup_safe(extra)}[/dim]" if extra else line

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
            yield Label("space pick · s save · d delete · a all · n none · ⏎ apply",
                        id="hint")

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

    def _row_index(self, row) -> int | None:
        try:
            return self._rows.index(row)
        except ValueError:
            return None

    def _label_for_row(self, kind: str, name: str) -> str:
        """One row's text."""
        if kind == "saved":
            n = len(self._saved.get(name, ()))
            plural = "" if n == 1 else "s"
            return (f" ★  {markup_safe(name)}"
                    f"\n     [dim]{n} mode{plural}[/dim]")
        extra = self._labels.get(name)
        box = markup_safe("[x]" if name in self._chosen else "[ ]")
        mark = "▸" if name == self._current else " "
        line = f"{mark}{box} {markup_safe(self._display.get(name, name))}"
        if not extra:
            return line
        return f"{line}\n     [dim]{markup_safe(extra)}[/dim]"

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
    ):
        super().__init__()
        self._title = title
        self._placeholder = placeholder
        self._on_done = on_done

    def compose(self) -> ComposeResult:
        with Vertical(id="panel"):
            yield Label(self._title, id="title")
            yield Input(placeholder=self._placeholder, id="name")
            yield Label("⏎ save · esc cancel", id="hint")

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
        placeholder = f"#rrggbb — e.g. {current}" if current else "#rrggbb or a colour name"
        super().__init__(title, placeholder=placeholder, on_done=on_done)

    def _resolve(self, text: str) -> str | None | object:
        colour = resolve_colour(text)
        if colour is None and text.strip():
            self.notify(
                f"{text.strip()!r} is not a colour — try #rrggbb or a name",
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
    """``"m,space"`` -> ``"m / space"``, with the punctuation keys spelled out."""
    return " / ".join(_KEY_LABEL.get(k.strip(), k.strip()) for k in key.split(","))


class HelpPanel(Widget):
    """Every key the app answers to, plus where its files live."""

    BINDINGS = [
        Binding("escape,enter,q,h,question_mark", "close", "Close", show=False),
        Binding("up", "scroll(-1)", "Up", show=False),
        Binding("down", "scroll(1)", "Down", show=False),
        Binding("pageup", "scroll(-10)", "Page up", show=False),
        Binding("pagedown", "scroll(10)", "Page down", show=False),
    ]

    def __init__(
        self,
        sections: Sequence[tuple[str, Sequence[tuple[str, str]]]],
        on_done: Callable[[], None] | None = None,
    ):
        super().__init__()
        self._sections = list(sections)
        self._on_done = on_done

    def compose(self) -> ComposeResult:
        with Vertical(id="panel"):
            yield Label("help", id="title")
            yield OptionList(id="rows")
            yield Label("↑↓ scroll · esc close", id="hint")

    def on_mount(self) -> None:
        rows = self.query_one("#rows", OptionList)
        rows.add_options(self._lines())
        rows.focus()

    def _lines(self) -> list[str]:
        """The rows as Textual markup, split out so a test can parse them."""
        lines: list[str] = []
        for i, (heading, entries) in enumerate(self._sections):
            if i:
                lines.append("")
            lines.append(f"[b]{markup_safe(heading)}[/b]")
            for left, right in entries:
                if not left:
                    lines.append(f"  [dim]{markup_safe(right)}[/dim]")
                    continue
                pad = " " * max(1, 12 - len(left))
                lines.append(f"  {markup_safe(left)}{pad}[dim]{markup_safe(right)}[/dim]")
        return lines

    def action_scroll(self, delta: int) -> None:
        rows = self.query_one("#rows", OptionList)
        at = (rows.highlighted or 0) + delta
        rows.highlighted = max(0, min(len(rows._options) - 1, at))

    def action_close(self) -> None:
        if self._on_done:
            self._on_done()
        self.remove()
