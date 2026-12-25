"""A font style other than terminal is drawn as real text in a sixel picture, so it shows only on
Windows, with pixels on sixel, in a terminal that draws sixel. A fresh install starts with pixels
on text: a pick from Shift+F or the settings changed nothing and nothing said why (2026-12-25)."""
from __future__ import annotations

import asyncio
from types import SimpleNamespace

from spektr_audio import config, googlefonts
from spektr_audio.render import textraster
from spektr_audio.termcaps import TermCaps

SIXEL = TermCaps(cell_px=(10, 20), sixel=True)
NO_SIXEL = TermCaps(cell_px=(10, 20), sixel=False)


def _run(tmp_path, *, pixels: str, caps: TermCaps, windows: bool, monkeypatch, mode: str = "Lyrics",
         google: bool = False, see_through: bool = False) -> dict:
    from spektr_audio.app import Spektr

    monkeypatch.setattr(textraster, "available", lambda: windows)
    seen: dict = {}

    async def run() -> None:
        app = Spektr(settings=config.Settings(fps=15, mode=mode, pixels=pixels, transparent_background=see_through),
                     config_dir=tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause(0.2)
            app.termcaps = caps
            # Linux has no GDI to draw with: the frames stay off the stage, the question is asked.
            app.viz._painting_directly = lambda: False
            app.viz.set_mode(mode)
            seen["blocked"] = app.viz.fonts_blocked()
            seen["sixel"] = app.viz._sixel_wanted()
            seen["label"] = app._style_label("bold")
            app.action_pick_font()
            await pilot.pause(0.2)
            notes = app._overlay.query("#note")
            seen["note"] = str(notes.first().render()) if notes else ""
            if google:
                await _keep_a_google_font(app, pilot, mode, tmp_path, monkeypatch, seen)

    asyncio.run(run())
    return seen


async def _keep_a_google_font(app, pilot, mode, tmp_path, monkeypatch, seen) -> None:
    """Open the free fonts and press Enter on the first, with nothing fetched."""
    name = googlefonts.families()[0].name
    font = SimpleNamespace(style="file:" + name, family=name, path=tmp_path / "x.ttf")
    monkeypatch.setattr(googlefonts, "preview", lambda n: font)
    monkeypatch.setattr(googlefonts, "keep", lambda n, previewed: font)
    said: list = []
    monkeypatch.setattr(app, "notify", lambda message, **kw: said.append(message))
    app._pick_google_font(mode)
    await pilot.pause(0.2)
    seen["google_note"] = str(app._overlay.query("#note").first().render())
    await pilot.press("enter")
    for _ in range(100):
        if any(name in m for m in said):
            break
        await pilot.pause(0.05)
    seen["google_kept"] = next(m for m in said if name in m)


def test_a_fresh_install_says_fonts_need_sixel(tmp_path, monkeypatch):
    # Windows and a terminal that draws sixel, but pixels on its default: that alone hides fonts.
    assert config.Settings().pixels == "text"
    seen = _run(tmp_path, pixels=config.PIXELS_DEFAULT, caps=SIXEL, windows=True, monkeypatch=monkeypatch)
    assert seen["sixel"] is False, "with pixels on text no font is drawn: the bug"
    assert "pixels is on text" in seen["blocked"]
    assert seen["note"].startswith("⚠ Fonts do not show here") and "Settings" in seen["note"]
    assert "not shown" in seen["label"]


def test_a_terminal_without_sixel_is_named(tmp_path, monkeypatch):
    seen = _run(tmp_path, pixels="sixel", caps=NO_SIXEL, windows=True, monkeypatch=monkeypatch)
    assert "does not draw sixel" in seen["blocked"] and "Windows Terminal 1.22" in seen["note"]


def test_off_windows_it_says_so(tmp_path, monkeypatch):
    seen = _run(tmp_path, pixels="sixel", caps=SIXEL, windows=False, monkeypatch=monkeypatch)
    assert seen["blocked"] == "fonts are drawn on Windows only"
    assert seen["label"] == "bold (not shown: Windows only)", "sixel is on: it is not what is missing"


def test_a_see_through_background_is_named(tmp_path, monkeypatch):
    """Textual paints a see-through picture, in cells: sixel is on, and still no font shows."""
    seen = _run(tmp_path, pixels="sixel", caps=SIXEL, windows=True, monkeypatch=monkeypatch, see_through=True)
    assert seen["sixel"] is True and seen["blocked"].startswith("background is see-through")
    assert "Background is in Settings" in seen["note"]
    assert seen["label"] == "bold (not shown: see-through)"


def test_lyric_line_says_its_grid_letters_still_work(tmp_path, monkeypatch):
    """The letters are drawn in the grid's own cells, so they change the words without sixel."""
    seen = _run(tmp_path, pixels="text", caps=SIXEL, windows=True, monkeypatch=monkeypatch, mode="Lyric Line")
    assert "Only terminal and the letters under it change the words now" in seen["note"]
    plain = _run(tmp_path, pixels="text", caps=SIXEL, windows=True, monkeypatch=monkeypatch)
    assert "Only terminal changes the words now" in plain["note"], "Lyrics lists no letters"


def test_the_free_fonts_say_it_too(tmp_path, monkeypatch):
    seen = _run(tmp_path, pixels="text", caps=SIXEL, windows=True, monkeypatch=monkeypatch, google=True)
    assert seen["google_note"].startswith("⚠ Fonts do not show here: pixels is on text")
    assert "kept, not shown yet: pixels is on text" in seen["google_kept"]


def test_the_free_fonts_say_nothing_where_fonts_show(tmp_path, monkeypatch):
    seen = _run(tmp_path, pixels="sixel", caps=SIXEL, windows=True, monkeypatch=monkeypatch, google=True)
    assert seen["google_note"].startswith("Google Fonts.") and "not shown" not in seen["google_kept"]


def test_no_note_where_fonts_show(tmp_path, monkeypatch):
    seen = _run(tmp_path, pixels="sixel", caps=SIXEL, windows=True, monkeypatch=monkeypatch)
    assert seen["blocked"] == "" and seen["sixel"] is True
    assert seen["note"] == "", "Lyrics takes every font: no note at all"
    assert seen["label"] == "bold"
