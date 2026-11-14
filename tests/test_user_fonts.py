"""Your own Lyric Line fonts: drop a FIGlet or TheDraw file into the fonts folder, press r."""
from __future__ import annotations

import asyncio
import shutil

import pytest
from test_lyric_line import drawn_in, text_of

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
    _drop(tmp_path, "kban.flf", "My_Box-font.flf")
    assert fonts.load_user_fonts(tmp_path) == 1
    key = "user:my_box-font"
    assert fonts.known(key) and fonts.label(key) == "My Box Font (yours)"
    picture = text_of(drawn_in(key))
    assert len(picture) > 0 and any(c not in "\n " for c in picture)


def test_thedraw_and_toilet_files_work_too(tmp_path):
    _drop(tmp_path, "acidtronics.tdf", "acid copy.tdf")
    _drop(tmp_path, "future-smooth.tlf", "smooth.tlf")
    assert fonts.load_user_fonts(tmp_path) == 2
    assert set(fonts.USER) == {"user:acid copy", "user:smooth"}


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
            _drop(tmp_path, "kban.flf", "second.flf")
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


def test_a_font_saved_with_a_bom_or_zipped_loads(tmp_path):
    import io
    import zipfile

    folder = tmp_path / "fonts"
    folder.mkdir()
    raw = (BUILT_IN / "pagga.flf").read_bytes()
    (folder / "bom.flf").write_bytes(b"\xef\xbb\xbf" + raw)
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("inside.flf", raw)
    (folder / "zipped.flf").write_bytes(packed.getvalue())
    assert fonts.load_user_fonts(tmp_path) == 2 and not fonts.REJECTED


def test_pick_it_with_the_keys_see_it_drawn_and_it_is_still_there_after_a_restart(tmp_path):
    from spektr_audio.app import Spektr
    from spektr_audio.ui.settings import SettingsPanel

    _drop(tmp_path, "kban.flf", "boxy.flf")
    seen = {}

    async def run(first: bool) -> None:
        app = Spektr(settings=config.load(tmp_path), config_dir=tmp_path)
        app.action_show_status = lambda: None
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.pause(0.3)
            if first:
                await pilot.press("c")
                await pilot.pause(0.2)
                panel = app.query_one(SettingsPanel)
                door = next(i for i, s in enumerate(panel._settings) if s.key == "lyrics")
                while panel._on != door:
                    await pilot.press("down" if (panel._on or 0) < door else "up")
                await pilot.press("right")              # the lyrics page
                await pilot.pause(0.2)
                panel = app.query_one(SettingsPanel)
                row = next(i for i, s in enumerate(panel._settings) if s.key == "lyric_line_font")
                while panel._on != row:
                    await pilot.press("down" if (panel._on or 0) < row else "up")
                for _ in range(40):
                    if app.settings.lyric_line_font == "user:boxy":
                        break
                    await pilot.press("right")
                seen["label"] = panel._row_text(row)
                await pilot.press("escape")
            seen["first" if first else "second"] = app.settings.lyric_line_font
            seen["drawn"] = text_of(drawn_in(app.settings.lyric_line_font))

    asyncio.run(run(True))
    asyncio.run(run(False))
    assert seen["first"] == seen["second"] == "user:boxy"
    assert "Boxy (yours)" in seen["label"]
    assert len(seen["drawn"]) > 0 and any(c not in "\n " for c in seen["drawn"])
