"""A font style other than terminal is drawn as real text in a sixel picture, so it shows only on
Windows, with pixels on sixel, in a terminal that draws sixel. A fresh install starts with pixels
on text: a pick from Shift+F or the settings changed nothing and nothing said why (2026-12-25)."""
from __future__ import annotations

import asyncio

from spektr_audio import config
from spektr_audio.render import textraster
from spektr_audio.termcaps import TermCaps

SIXEL = TermCaps(cell_px=(10, 20), sixel=True)
NO_SIXEL = TermCaps(cell_px=(10, 20), sixel=False)


def _run(tmp_path, *, pixels: str, caps: TermCaps, windows: bool, monkeypatch, mode: str = "Lyrics") -> dict:
    from spektr_audio.app import Spektr

    monkeypatch.setattr(textraster, "available", lambda: windows)
    seen: dict = {}

    async def run() -> None:
        app = Spektr(settings=config.Settings(fps=15, mode=mode, pixels=pixels), config_dir=tmp_path)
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

    asyncio.run(run())
    return seen


def test_a_fresh_install_says_fonts_need_sixel(tmp_path, monkeypatch):
    # The friend's laptop: Windows, a terminal that draws sixel, pixels left on its default.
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


def test_no_note_where_fonts_show(tmp_path, monkeypatch):
    seen = _run(tmp_path, pixels="sixel", caps=SIXEL, windows=True, monkeypatch=monkeypatch)
    assert seen["blocked"] == "" and seen["sixel"] is True
    assert seen["note"] == "", "Lyrics takes every font: no note at all"
    assert seen["label"] == "bold"
