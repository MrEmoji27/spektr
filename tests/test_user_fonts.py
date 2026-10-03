"""Your own Lyric Line fonts: drop a FIGlet or TheDraw file into the fonts folder, press r."""
from __future__ import annotations

import asyncio
import shutil

import pytest
from test_lyric_line import BOXES, drawn_in, text_of

from spektr_audio import config, fonts

BUILT_IN = fonts.HERE


@pytest.fixture(autouse=True)
def _forget_user_fonts():
    yield
    fonts.USER.clear()
    fonts.REJECTED.clear()
    fonts.load.cache_clear()
    fonts.render.cache_clear()


def _drop(tmp_path, source: str, name: str):
    folder = tmp_path / "fonts"
    folder.mkdir(exist_ok=True)
    shutil.copy(BUILT_IN / source, folder / name)
    return folder / name


def test_a_dropped_font_is_found_named_and_drawn(tmp_path):
    _drop(tmp_path, "calvin-s.flf", "My_Box-font.flf")
    assert fonts.load_user_fonts(tmp_path) == 1
    key = "user:my_box-font"
    assert fonts.known(key) and fonts.label(key) == "My Box Font (yours)"
    picture = text_of(drawn_in(key))
    assert any(ch in picture for ch in BOXES)


def test_thedraw_and_toilet_files_work_too(tmp_path):
    _drop(tmp_path, "adome.tdf", "adome copy.tdf")
    _drop(tmp_path, "future-smooth.tlf", "smooth.tlf")
    assert fonts.load_user_fonts(tmp_path) == 2
    assert set(fonts.USER) == {"user:adome copy", "user:smooth"}


def test_files_that_are_not_fonts_are_skipped_and_say_why(tmp_path):
    folder = tmp_path / "fonts"
    folder.mkdir()
    (folder / "broken.flf").write_text("not a font", encoding="utf-8")
    (folder / "notes.txt").write_text("ignored", encoding="utf-8")
    _drop(tmp_path, "pagga.flf", "twin.flf")
    _drop(tmp_path, "future-smooth.tlf", "twin.tlf")
    assert fonts.load_user_fonts(tmp_path) == 1
    skipped = dict(fonts.REJECTED)
    assert "not a FIGlet" in skipped["broken.flf"] and "same name" in skipped["twin.tlf"]
    assert "notes.txt" not in skipped


def test_a_huge_file_is_not_read(tmp_path, monkeypatch):
    _drop(tmp_path, "pagga.flf", "big.flf")
    monkeypatch.setattr(fonts, "USER_MAX_BYTES", 10)
    assert fonts.load_user_fonts(tmp_path) == 0 and fonts.REJECTED


def test_no_folder_means_no_fonts_and_no_error(tmp_path):
    assert fonts.load_user_fonts(tmp_path) == 0 and not fonts.REJECTED


def test_the_setting_keeps_your_font_and_a_deleted_one_falls_back(tmp_path):
    assert config.Settings(lyric_line_font="user:mine").clamp().lyric_line_font == "user:mine"
    assert config.Settings(lyric_line_font="user:").clamp().lyric_line_font == "pixel"
    assert config.Settings(lyric_line_font="nonsense").clamp().lyric_line_font == "pixel"
    picture = text_of(drawn_in("user:gone"))
    assert picture.strip()                                     # drawn in pixel, not blank


def test_the_settings_row_lists_your_fonts_and_r_finds_new_ones(tmp_path):
    from spektr_audio.app import Spektr
    from spektr_audio.ui.app import lyric_fonts

    _drop(tmp_path, "pagga.flf", "first.flf")
    seen = {}

    async def run() -> None:
        app = Spektr(settings=config.Settings(fps=15), config_dir=tmp_path)
        app.action_show_status = lambda: None
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            seen["start"] = lyric_fonts()
            _drop(tmp_path, "elite.flf", "second.flf")
            app.action_reload()
            await pilot.pause(0.1)
            seen["after"] = lyric_fonts()
            app._set_lyric_line_font("user:second")
            seen["chosen"] = app.settings.lyric_line_font
            rows, _ = app._settings_rows(app.viz, app.settings)
            row = next(r for r in rows if r.key == "lyric_line_font")
            seen["note"] = row.note if isinstance(row.note, str) else row.note()

    asyncio.run(run())
    assert "user:first" in seen["start"] and "user:second" not in seen["start"]
    assert seen["after"][-1] == "plain" and "user:second" in seen["after"]
    assert seen["chosen"] == "user:second"
    assert str(tmp_path / "fonts") in seen["note"]
