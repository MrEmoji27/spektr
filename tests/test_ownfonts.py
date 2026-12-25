"""The user's own font files: read from the file, offered where they fit, drawn for real."""
from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
import pytest

from spektr_audio import config, fontstyles, ownfonts
from spektr_audio.render import stage
from spektr_audio.render import textraster as TR

SHIPPED = Path(ownfonts.__file__).parent / "fonts"


def _drop(*names: str, as_: tuple = ()) -> Path:
    """Copy shipped font files into the (test) config folder's fonts, as the user would."""
    where = ownfonts.folder()
    where.mkdir(parents=True, exist_ok=True)
    for i, n in enumerate(names):
        shutil.copy(SHIPPED / n, where / (as_[i] if i < len(as_) else n))
    ownfonts.scan(fresh=True)
    return where


def test_a_file_tells_its_family_weight_and_pitch():
    f = ownfonts.read(SHIPPED / "Kalam-Bold.ttf")
    assert (f.family, f.weight, f.mono) == ("Kalam", 700, False)
    assert ownfonts.read(SHIPPED / "Anton-Regular.ttf").mono is False


def test_one_width_a_letter_is_monospaced_even_without_the_flag():
    assert ownfonts.read(SHIPPED / "PressStart2P-Regular.ttf").mono is True


def test_junk_is_skipped_and_one_family_is_listed_once():
    where = _drop("Anton-Regular.ttf", "Anton-Regular.ttf", as_=("a.ttf", "b.TTF"))
    (where / "broken.ttf").write_bytes(b"not a font at all")
    (where / "notes.txt").write_text("hello")
    fonts = ownfonts.scan(fresh=True)
    assert [f.family for f in fonts] == ["Anton"]


def test_no_folder_is_no_fonts():
    assert ownfonts.scan(fresh=True) == ()


def test_a_new_file_shows_on_a_fresh_look():
    _drop("Anton-Regular.ttf")
    shutil.copy(SHIPPED / "Comfortaa-Regular.ttf", ownfonts.folder())
    assert [f.family for f in ownfonts.scan()] == ["Anton"]          # within STALE_S: old list
    assert [f.family for f in ownfonts.scan(fresh=True)] == ["Anton", "Comfortaa"]


def test_lyric_modes_take_any_file_tty_only_monospaced():
    _drop("Anton-Regular.ttf", "PressStart2P-Regular.ttf")
    assert fontstyles.offered("Lyrics")[-2:] == ("file:Anton", "file:Press Start 2P")
    assert "file:Anton" in fontstyles.offered("Lyric Line")
    tty = fontstyles.offered("TTY")
    assert "file:Press Start 2P" in tty and "file:Anton" not in tty
    assert fontstyles.refusal("file:Anton", "TTY") == "not monospaced"
    assert fontstyles.refusal("file:Anton", "Bars") == "this mode draws its own letters"
    assert fontstyles.label("file:Anton", "TTY") == "Anton (your file) (not in TTY: not monospaced)"


def test_an_own_font_writes_every_script_it_has():
    _drop("Anton-Regular.ttf")
    assert fontstyles.face("file:Anton", "hello", "Lyrics") == ("Anton", 400)
    assert fontstyles.face("file:Anton", "こんにちは", "Lyrics") == ("Anton", 400)


def test_a_missing_file_draws_clean_and_the_setting_waits_for_it():
    assert fontstyles.effective("file:Gone", "Lyrics") == "clean"
    assert fontstyles.face("file:Gone", "hello", "Lyrics") is None
    s = config.Settings(lyric_style="file:Gone", tty_style="bold")
    s.clamp()
    assert s.lyric_style == "file:Gone"                    # back the day the file is
    assert s.tty_style == fontstyles.TTY_DEFAULT


@pytest.mark.skipif(not TR.available(), reason="real text needs Windows")
def test_the_file_is_really_drawn():
    """The face is loaded and used (its letters are not Segoe's); a script it lacks falls back."""
    _drop("Anton-Regular.ttf")
    fam, weight = stage.styled("file:Anton", "Hello", "Lyrics", 400)
    assert (fam, weight) == ("Anton", 400)
    anton = TR.mask("Hello", 40, 400, "Anton")[0]
    segoe = TR.mask("Hello", 40, 400, "Segoe UI")[0]
    assert anton.shape != segoe.shape or not np.array_equal(anton, segoe)
    assert stage.styled("file:Anton", "नमस्ते", "Lyrics", 400) == fontstyles.NATIVE["devanagari"]


def test_the_font_list_warns_what_a_mode_leaves_out(tmp_path):
    """A font a mode cannot use is named in a warning (2026-12-08). The list leaves out what the mode
    refuses; a note over it says what and why, your own fonts by name."""
    import asyncio

    from spektr_audio.app import Spektr

    _drop("Anton-Regular.ttf", "PressStart2P-Regular.ttf")
    note = Spektr._font_note("TTY")
    assert note.startswith("⚠ Not every font fits TTY") and "handwritten" in note
    assert "your Anton (not monospaced)" in note and "Press Start 2P" not in note
    assert Spektr._font_note("Lyrics") == ""          # takes every font since 2026-12-09
    assert Spektr._font_note("Lyric Line") == ""

    seen = {}

    async def run() -> None:
        app = Spektr(settings=config.Settings(fps=15, mode="TTY"), config_dir=tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause(0.2)
            app.viz.set_mode("TTY")
            app.action_pick_font()
            await pilot.pause(0.2)
            seen["tty"] = str(app._overlay.query_one("#note").render())
            app._close_overlay()
            app.viz.set_mode("Lyric Line")
            app.action_pick_font()
            await pilot.pause(0.2)
            notes = app._overlay.query("#note")
            seen["line"] = str(notes.first().render()) if notes else ""

    asyncio.run(run())
    assert "Not every font fits TTY" in seen["tty"]
    # Off Windows the list says fonts do not show there (test_fonts_blocked.py), but no font is left out.
    assert "Not every font fits" not in seen["line"], "no left-out note where every font fits"
