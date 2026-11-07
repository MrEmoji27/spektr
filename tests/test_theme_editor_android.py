"""The Android theme editor's engine side (spektr_android.Engine): preview, look-alike, save, delete."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "android" / "app" / "src" / "main" / "python"))
sys.path.insert(0, str(ROOT))

B = pytest.importorskip("spektr_android")

from spektr_audio.palette import Palette  # noqa: E402
from spektr_audio.render.palette import BUILTIN  # noqa: E402

BLUE = ("#102030", "#3080ff", "#c0e0ff", "#3080ff", "", "")


@pytest.fixture
def eng(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    e = B.Engine.__new__(B.Engine)
    e._oled, e._swatches = False, None
    e._theme = BUILTIN["ruby"]
    e._palette = Palette(e._theme)
    return e


def test_spec_is_the_six_colours(eng):
    assert eng.theme_spec() == ["#5c0714", "#9b111e", "#ff2b4d", "#e0115f", "#0d0206", "#ffd3da"]


def test_preview_draws_without_saving(eng, tmp_path):
    colours = eng.preview_theme(*BLUE)
    assert len(colours) > 10 and eng._theme.mid == "#3080ff"
    assert not (tmp_path / "themes").exists()


def test_background_and_text_follow_the_ramp_unless_given(eng):
    eng.preview_theme(*BLUE)
    derived = (eng._theme.bg, eng._theme.fg)
    eng.preview_theme(*BLUE[:4], "#000000", "#ffffff")
    assert (eng._theme.bg, eng._theme.fg) == ("#000000", "#ffffff") != derived


def test_look_alike_names_the_theme_and_is_empty_when_its_own(eng):
    assert eng.look_alike(*eng.theme_spec()[:4], "", "") == "ruby"
    assert eng.look_alike("#003300", "#22aa22", "#88ff88", "#22aa22", "", "") == "emerald"


def test_save_lists_uses_and_never_overwrites(eng, tmp_path):
    name = eng.save_theme("My Blue", *BLUE)
    assert name == "my-blue" and (tmp_path / "themes" / "my-blue.toml").exists()
    assert name in eng.theme_names() and eng.user_theme_names() == ["my-blue"]
    assert eng._theme.name == "my-blue"
    assert eng.save_theme("My Blue", *BLUE) == "my-blue-2"
    assert any(row[0] == "my-blue" for row in eng.theme_swatches())


def test_delete_only_the_users_own(eng):
    eng.save_theme("mine", *BLUE)
    assert eng.delete_theme("mine") and "mine" not in eng.theme_names()
    assert not eng.delete_theme("ruby") and "ruby" in eng.theme_names()


def test_true_black_counts_in_the_look_alike(eng):
    # With the dark end blackened, more themes meet: the check must use what is on screen.
    eng._oled = True
    assert eng.look_alike(*eng.theme_spec()[:4], "", "") == "ruby"
