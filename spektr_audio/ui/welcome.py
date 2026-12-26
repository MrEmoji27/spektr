"""The welcome panel: the first time spektr starts, one question, asked once.

"Try the maker's setup?" (presets.py). Yes, y or enter, applies it; no, n or escape, keeps the
defaults. The theme is a random dark one either way (config.first_theme). Mounted like the other
panels (app._open_overlay), so while it is up the keys belong to it.
"""
from __future__ import annotations

from collections.abc import Callable

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.widget import Widget
from textual.widgets import Label, Static

from .. import presets
from . import keys


class WelcomePanel(Widget):
    """Yes or no to the maker's setup. ``on_done(True)`` for yes, ``on_done(False)`` for no."""

    BINDINGS = [
        Binding("y,enter", "answer(True)", "Try it", show=False),
        Binding("n,escape", "answer(False)", "No thanks", show=False),
        Binding("q", "leave", "Quit", show=False),
    ]
    can_focus = True

    def __init__(self, theme: str, on_done: Callable[[bool], None] | None = None):
        super().__init__()
        self._theme = theme
        self._on_done = on_done

    def compose(self) -> ComposeResult:
        rows = "\n".join(f"  {name:<16} {value}" for name, value in presets.SAYS)
        text = (
            "Want to try the setup spektr's maker runs every day?\n\n"
            f"{rows}\n\n"
            "Lyrics lookup asks lrclib.net for the words of what is playing.\n\n"
            "No keeps spektr's own defaults. Either way you start on "
            f"{self._theme}, a dark theme picked at random for you. This is asked once; every "
            "setting can be changed later with c.\n\n"
            "Some modes flash fast. If flashing light can start a seizure for you, read the first "
            "page of help (h) before you play music."
        )
        with Vertical(id="panel"):
            yield Label("welcome to spektr", id="title")
            yield Static(text, id="about")
            yield Label(keys.hint("y / enter try it · n / esc no thanks · q quit"), id="hint")

    def on_mount(self) -> None:
        self.focus()

    def action_answer(self, yes: bool) -> None:
        cb = self._on_done
        if cb is not None:
            self._on_done = None
            cb(bool(yes))

    def action_leave(self) -> None:
        """q quits, as everywhere else: it did nothing here, on the first screen ever seen."""
        self.app.exit()         # first: an app that is closing shows no more banners
        self.action_answer(False)
