"""A mode/theme switch while writing directly must not repaint through Textual."""
from __future__ import annotations

import asyncio

from spektr_audio import config


def _app(tmp_path):
    from spektr_audio.app import Spektr

    app = Spektr(settings=config.Settings(fps=15, mode="Bars"), config_dir=tmp_path)
    app.action_show_status = lambda: None
    return app


def test_set_mode_while_direct_does_not_refresh(tmp_path):
    seen = {}

    async def run() -> None:
        app = _app(tmp_path)
        async with app.run_test(size=(60, 20)) as pilot:
            await pilot.pause(0.3)
            viz = app.viz
            viz._painting_directly = lambda: True
            calls = []
            viz.refresh = lambda *a, **k: calls.append(1)
            viz.set_mode("Scatter")
            seen["refresh_after_mode"] = len(calls)
            # The strips/screen were invalidated (a full direct repaint next tick),
            # but no Textual repaint was asked for.
            seen["invalidated"] = viz._strips is None

    asyncio.run(run())
    assert seen["refresh_after_mode"] == 0, "a direct frame must not also repaint via Textual"
    assert seen["invalidated"]


def test_apply_theme_while_direct_still_forgets_the_screen(tmp_path):
    """The explicit repaint is skipped while direct; the screen is forgotten for the next full frame.

    (A theme change also re-dresses the chrome, which refreshes through CSS
    and cannot be skipped — the direct full repaint that follows is what
    matters, and the forgotten screen guarantees it.)
    """
    seen = {}

    async def run() -> None:
        app = _app(tmp_path)
        async with app.run_test(size=(60, 20)) as pilot:
            await pilot.pause(0.3)
            viz = app.viz
            viz._painting_directly = lambda: True
            viz._screen.forget()  # a live direct screen
            viz.apply_theme("gruvbox", remember=False)
            seen["keys"] = viz._screen._keys
            seen["name"] = viz.palette.name

    asyncio.run(run())
    assert seen["keys"] is None, "theme colors moved: every cell must be drawn again"
    assert seen["name"] == "gruvbox"
