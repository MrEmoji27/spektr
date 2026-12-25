"""An update never rewrites the settings file behind your back.

spektr writes only what you changed, onto the file as it is on disk; a file it cannot read is
kept aside before anything is written; a write is all or nothing.
"""
from __future__ import annotations

import asyncio
import json
import os

import pytest

from spektr_audio import config, loadouts


def _file(folder):
    return folder / "config.json"


def test_a_file_nobody_changed_is_left_byte_for_byte(tmp_path):
    original = '{\n  "mode": "Tunnel",\n  "fps": 999,\n  "theme": "a-theme-gone-in-this-version",\n  "later": [1, 2]\n}'
    _file(tmp_path).write_text(original, encoding="utf-8")
    before = os.stat(_file(tmp_path)).st_mtime_ns
    settings = config.load(tmp_path)
    config.save(settings, tmp_path)
    assert _file(tmp_path).read_text(encoding="utf-8") == original
    assert os.stat(_file(tmp_path)).st_mtime_ns == before


def test_only_what_you_changed_is_written(tmp_path):
    _file(tmp_path).write_text(json.dumps({"mode": "Tunnel", "fps": 999, "lyric_line_font": "gone",
                                           "later": "auto"}), encoding="utf-8")
    settings = config.load(tmp_path)
    settings.mode = "Bars"
    config.save(settings, tmp_path)
    saved = json.loads(_file(tmp_path).read_text(encoding="utf-8"))
    assert saved == {"mode": "Bars", "fps": 999, "lyric_line_font": "gone", "later": "auto"}


def test_two_spektrs_do_not_undo_each_other(tmp_path):
    _file(tmp_path).write_text(json.dumps({"mode": "Tunnel", "theme": "nord"}), encoding="utf-8")
    one, two = config.load(tmp_path), config.load(tmp_path)
    two.theme = "dracula"
    config.save(two, tmp_path)
    one.mode = "Bars"
    config.save(one, tmp_path)
    saved = json.loads(_file(tmp_path).read_text(encoding="utf-8"))
    assert saved["mode"] == "Bars" and saved["theme"] == "dracula"


def test_a_file_saved_by_notepad_with_a_bom_still_loads(tmp_path):
    _file(tmp_path).write_bytes(b"\xef\xbb\xbf" + json.dumps({"mode": "Tunnel"}).encode())
    assert config.load(tmp_path).mode == "Tunnel"


def test_a_broken_file_is_kept_aside_before_anything_is_written(tmp_path):
    broken = b'{"mode": "Tunnel", "theme": nord'
    _file(tmp_path).write_bytes(broken)
    settings = config.load(tmp_path)
    kept = tmp_path / ("config.json" + config.KEPT_SUFFIX)
    assert settings.mode == "Bars" and "could not be read" in settings._problem
    assert kept.read_bytes() == broken
    settings.mode = "Plasma"
    config.save(settings, tmp_path)
    assert json.loads(_file(tmp_path).read_text(encoding="utf-8"))["mode"] == "Plasma"
    assert kept.read_bytes() == broken                          # never overwritten either


def test_one_bad_value_costs_only_that_setting(tmp_path):
    """A wrong lyric_style made the whole file unreadable: every other setting went back to default."""
    from dataclasses import fields

    for field in fields(config.Settings):
        if field.name == "theme":
            continue
        for bad in (None, "nonsense", -1, 1e999, [], {"a": 1}):
            _file(tmp_path).write_text(json.dumps({"theme": "ruby", field.name: bad}), encoding="utf-8")
            got = config.load(tmp_path)
            assert got.theme == "ruby" and not getattr(got, "_problem", None), (field.name, bad)


def test_a_write_is_all_or_nothing(tmp_path, monkeypatch):
    _file(tmp_path).write_text(json.dumps({"mode": "Tunnel"}), encoding="utf-8")
    settings = config.load(tmp_path)
    settings.mode = "Bars"

    def crash(*_a):
        raise OSError("power cut")

    monkeypatch.setattr(config.os, "replace", crash)
    config.save(settings, tmp_path)
    assert json.loads(_file(tmp_path).read_text(encoding="utf-8")) == {"mode": "Tunnel"}


def test_a_new_install_gets_a_whole_file(tmp_path):
    config.save(config.load(tmp_path), tmp_path)
    saved = json.loads(_file(tmp_path).read_text(encoding="utf-8"))
    assert saved["mode"] == "Bars" and "banner_style" in saved


def test_the_old_eco_default_moves_to_auto_without_touching_the_file_until_you_choose(tmp_path):
    _file(tmp_path).write_text(json.dumps({"eco": "off"}), encoding="utf-8")
    settings = config.load(tmp_path)
    assert settings.eco == "auto"
    config.save(settings, tmp_path)
    assert json.loads(_file(tmp_path).read_text(encoding="utf-8")) == {"eco": "off"}
    settings.eco = "off"
    config.save(settings, tmp_path)
    assert config.load(tmp_path).eco == "off"                  # chosen on purpose: kept


def test_a_broken_loadouts_file_is_kept_aside_too(tmp_path):
    path = tmp_path / "loadouts.json"
    path.write_bytes(b"{not json")
    assert loadouts.load(tmp_path) == {}
    loadouts.save({"mine": ["Bars"]}, tmp_path)
    assert (tmp_path / ("loadouts.json" + config.KEPT_SUFFIX)).read_bytes() == b"{not json"
    assert loadouts.load(tmp_path) == {"mine": ["Bars"]}


@pytest.mark.parametrize("broken", [True, False])
def test_the_app_says_so_when_it_had_to_start_with_defaults(tmp_path, broken):
    from spektr_audio.app import Spektr
    from spektr_audio.ui import banner

    _file(tmp_path).write_text("{oops" if broken else "{}", encoding="utf-8")
    seen = {}

    async def run() -> None:
        app = Spektr(config_dir=tmp_path)
        app.action_show_status = lambda: None
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(3.0)
            seen["titles"] = [b.heading for b in app.query(banner.Banner)]

    asyncio.run(run())
    assert ("settings file" in seen["titles"]) == broken


def test_settings_made_in_code_never_write_over_a_real_file(tmp_path):
    """2026-11-05: tests/render_cost.py and scratch scripts built config.Settings(mode=...) and ran
    the app outside pytest; on exit it wrote every default over the user's real config."""
    mine = {"mode": "JP LED Wall", "theme": "ember", "fps": 0, "motion": "glide"}
    _file(tmp_path).write_text(json.dumps(mine), encoding="utf-8")
    before = _file(tmp_path).read_bytes()
    made = config.Settings(mode="Bars", fps=60)
    made.theme = "gruvbox"
    config.save(made, tmp_path)
    assert _file(tmp_path).read_bytes() == before


def test_settings_made_in_code_may_start_a_fresh_file(tmp_path):
    config.save(config.Settings(mode="Lanterns"), tmp_path)
    assert json.loads(_file(tmp_path).read_text(encoding="utf-8"))["mode"] == "Lanterns"


def test_an_app_started_with_settings_made_in_code_leaves_the_file_alone(tmp_path):
    from spektr_audio.app import Spektr

    _file(tmp_path).write_text(json.dumps({"mode": "JP LED Wall", "theme": "ember"}), encoding="utf-8")
    before = _file(tmp_path).read_bytes()

    async def run() -> None:
        app = Spektr(settings=config.Settings(mode="Bars", fps=60), config_dir=tmp_path)
        app.notify = lambda *a, **k: None
        async with app.run_test(size=(100, 30)) as pilot:
            app.viz.set_mode("Lanterns")
            app._save_settings()
            await pilot.pause(0.3)

    asyncio.run(run())
    assert _file(tmp_path).read_bytes() == before
