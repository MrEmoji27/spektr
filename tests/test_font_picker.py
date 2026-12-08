"""The font picker (F): the mode on screen's font, from a list that previews as you move, as the
tablet's font sheet does (user, 2026-12-03)."""
from __future__ import annotations

import asyncio

from spektr_audio import config
from spektr_audio.ui.pickers import Picker


def _app(tmp_path, **settings):
    from spektr_audio.app import Spektr

    app = Spektr(settings=config.Settings(fps=15, **settings), config_dir=tmp_path)
    app.action_show_status = lambda: None
    return app


def _run(tmp_path, mode, steps, **settings):
    seen = {}

    async def run() -> None:
        app = _app(tmp_path, **settings)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause(0.2)
            app.viz.set_mode(mode)
            notes = []
            app.notify = lambda message, **kw: notes.append(message)
            await pilot.press("F")
            await pilot.pause(0.2)
            pickers = list(app.screen.query(Picker))
            seen["opened"] = bool(pickers)
            if pickers:
                seen["items"] = list(pickers[0]._items)
            for step in steps:
                await pilot.press(step)
                await pilot.pause(0.1)
                seen.setdefault("after", []).append(
                    (app.settings.lyric_style, app.settings.tty_style, app.settings.lyric_line_font))
            seen["notes"] = notes
            seen["end"] = (app.settings.lyric_style, app.settings.tty_style, app.settings.lyric_line_font)

    asyncio.run(run())
    return seen


def test_moving_previews_and_escape_puts_the_old_font_back(tmp_path):
    seen = _run(tmp_path, "Lyrics", ["down", "down", "escape"], lyric_style="clean")
    assert seen["opened"] and seen["items"][0] == "clean"
    assert "pixel" in seen["items"] and "handwritten" in seen["items"], "Lyrics takes every font (2026-12-09)"
    styles = [a[0] for a in seen["after"][:2]]
    assert styles[0] != "clean" and styles[1] != styles[0], "each move shows the next font at once"
    assert seen["end"][0] == "clean"


def test_enter_keeps_the_font(tmp_path):
    seen = _run(tmp_path, "Lyrics", ["down", "enter"], lyric_style="clean")
    assert seen["end"][0] == seen["after"][0][0] != "clean"
    assert any(n.startswith("font — ") for n in seen["notes"])


def test_lyric_line_offers_its_grid_letters_and_tty_its_own_styles(tmp_path):
    line = _run(tmp_path, "Lyric Line", ["escape"])
    assert any(i.startswith("grid:") for i in line["items"])
    tty = _run(tmp_path, "TTY", ["escape"])
    assert set(tty["items"]) == {"clean", "pixel", "terminal", "more:google"}   # + the free fonts (2026-12-09)


def test_a_mode_with_its_own_letters_says_so(tmp_path):
    seen = _run(tmp_path, "Bars", [])
    assert not seen["opened"]
    assert seen["notes"] and "draws its own letters" in seen["notes"][0]
