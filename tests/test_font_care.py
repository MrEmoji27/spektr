"""Shift+F looks after your fonts too (user, 2026-12-09, look B): sections with titles, Tab from
one to the next, each font of yours with its size, a footer with the count and the room they
take, Ctrl+O opens the folder, Ctrl+X twice removes every downloaded font. And the lyrics playing
beside the card: opening it changes nothing, a title is never previewed, and a font that is
removed is off the screen before it is unloaded."""
from __future__ import annotations

import asyncio
import shutil
from pathlib import Path

from spektr_audio import config, googlefonts, ownfonts
from spektr_audio.ui.pickers import FontPicker

SHIPPED = Path(ownfonts.__file__).parent / "fonts"


def _fonts():
    """Anton as if fetched from Google Fonts, Comfortaa as the user's own file."""
    where = ownfonts.folder()
    where.mkdir(parents=True, exist_ok=True)
    shutil.copy(SHIPPED / "Anton-Regular.ttf", where / "Anton-Regular.ttf")
    shutil.copy(SHIPPED / "Comfortaa-Regular.ttf", where / "Comfortaa-Regular.ttf")
    googlefonts._write_record({"Anton-Regular.ttf"})
    ownfonts.scan(fresh=True)


def _run(tmp_path, steps, mode="Lyrics", hook=None, after=None, **settings):
    from spektr_audio import app as app_module
    from spektr_audio.app import Spektr

    seen: dict = {"notes": []}

    async def run() -> None:
        app = Spektr(settings=config.Settings(fps=15, **settings), config_dir=tmp_path)
        app.action_show_status = lambda: None
        async with app.run_test(size=(190, 50)) as pilot:
            await pilot.pause(0.2)
            app.viz.set_mode(mode)
            app.notify = lambda message, **kw: seen["notes"].append(message)
            if hook:
                hook(app, app_module, seen)
            await pilot.press("F")
            await pilot.pause(0.3)
            picker = app.screen.query_one(FontPicker)
            seen["open"] = (app.settings.lyric_style, picker._selected())
            seen["rows"] = list(picker._rows)
            seen["sections"] = dict(picker._sections)
            seen["labels"] = dict(picker._labels)
            seen["foot"] = picker._foot()
            for step in steps:
                await pilot.press(step)
                await pilot.pause(0.15)
                if app.screen.query(FontPicker):
                    seen.setdefault("picked", []).append(picker._selected())
                    seen.setdefault("styles", []).append(app.settings.lyric_style)
            if after:
                await after(app, pilot)
            seen["end"] = app.settings.lyric_style

    asyncio.run(run())
    return seen


def test_opening_changes_nothing_on_the_lyrics(tmp_path):
    seen = _run(tmp_path, [], lyric_style="serif")
    assert seen["open"] == ("serif", "serif"), "the cursor starts on the font in use, nothing else shown"


def test_sections_titles_and_sizes(tmp_path):
    _fonts()
    seen = _run(tmp_path, [])
    order = []
    for item in seen["rows"]:
        sec = seen["sections"].get(item) if item else None
        if sec and sec not in order:
            order.append(sec)
    assert order == ["styles", "yours", "free"]
    assert seen["rows"].count(None) == 3, "one title a section"
    labels = seen["labels"]
    assert labels["file:Anton"].startswith("Google · ") and labels["file:Anton"].endswith("KB")
    assert labels["file:Comfortaa"].startswith("your file · ")
    assert seen["foot"].startswith("2 fonts · ") and "ctrl+x" in seen["foot"]


def test_tab_jumps_section_to_section_and_the_cursor_never_rests_on_a_title(tmp_path):
    _fonts()
    seen = _run(tmp_path, ["tab", "tab", "tab", *["up"] * 12, *["down"] * 20], lyric_style="clean")
    first_three = seen["picked"][:3]
    assert seen["sections"][first_three[0]] == "yours"
    assert first_three[1] == "more:google"
    assert seen["sections"][first_three[2]] == "styles", "Tab wraps round"
    assert None not in seen["picked"], "a title is never under the cursor, so never previewed"


def test_ctrl_x_twice_removes_downloaded_only_and_the_lyrics_leave_it_first(tmp_path, monkeypatch):
    from spektr_audio.render import textraster

    _fonts()
    real = textraster.unload
    box = {}

    def hook(app, app_module, seen):
        box["app"] = app

    def unload(path):
        box.setdefault("style_at_unload", []).append(box["app"].settings.lyric_style)
        return real(path)

    monkeypatch.setattr(textraster, "unload", unload)
    seen = _run(tmp_path, ["ctrl+x", "ctrl+x", "escape"], hook=hook, lyric_style="file:Anton")
    names = {p.name for p in ownfonts.folder().iterdir()}
    assert "Anton-Regular.ttf" not in names and "Comfortaa-Regular.ttf" in names
    assert seen["styles"][0] == "file:Anton", "one Ctrl+X only asks"
    assert box["style_at_unload"] == ["clean"], "off the screen before it is unloaded"
    assert seen["end"] == "clean", "Esc does not bring back a font that is gone"


def test_ctrl_o_opens_the_fonts_folder(tmp_path, monkeypatch):
    from spektr_audio.ui import app as ui_app

    opened = []
    monkeypatch.setattr(ui_app, "_open_folder", opened.append)
    _run(tmp_path, ["ctrl+o", "escape"])
    assert opened == [ownfonts.folder()]


def test_a_click_on_get_more_fonts_opens_the_free_list(tmp_path):
    """A click only moved the cursor, and "get more fonts…" previews nothing, so it looked dead to a
    mouse (user, 2026-12-09). A click picks the row now, as Enter does."""
    def hook(app, app_module, seen):
        app._pick_google_font = lambda mode: seen.setdefault("free", mode)

    async def click_more(app, pilot):
        picker = app.screen.query_one(FontPicker)
        ol = picker.query_one("#list")
        ol.highlighted = picker._rows.index("more:google")
        ol.action_select()                      # what a click on the row sends
        await pilot.pause(0.3)

    seen = _run(tmp_path, [], hook=hook, after=click_more)
    assert seen.get("free") == "Lyrics"
