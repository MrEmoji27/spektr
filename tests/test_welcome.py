"""First start: a random dark theme, never classic, and one offer of the maker's setup."""
import asyncio
import json
import random

import pytest

from spektr_audio import config, presets
from spektr_audio.palette import BUILTIN


def test_a_first_start_gets_a_random_dark_theme_not_classic(tmp_path):
    seen = set()
    for _ in range(40):
        s = config.load(tmp_path / "fresh")
        assert s._first_run and s.theme != "classic" and s.theme in BUILTIN
        seen.add(s.theme)
    assert len(seen) > 5, "random, not one fixed theme"


def test_the_pick_is_never_a_light_or_animated_theme():
    for seed in range(200):
        name = config.first_theme(random.Random(seed))
        t = BUILTIN[name]
        r, g, b = (int(t.bg[i:i + 2], 16) / 255 for i in (1, 3, 5))
        assert 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.35, name
        assert not getattr(t, "animated", False), name


def test_the_pick_is_kept_by_the_first_save_and_is_not_a_first_start_again(tmp_path):
    s = config.load(tmp_path)
    config.save(s, tmp_path)
    again = config.load(tmp_path)
    assert again.theme == s.theme
    assert not getattr(again, "_first_run", False)


def test_an_unreadable_file_is_not_a_first_start(tmp_path):
    (tmp_path / "config.json").write_text("{nope", encoding="utf-8")
    s = config.load(tmp_path)
    assert not getattr(s, "_first_run", False) and s.theme == "classic"


def test_the_preset_is_the_makers_settings_panel():
    known = {f for f in vars(config.Settings())}
    assert set(presets.SETTINGS) <= known
    s = config.Settings()
    for key, value in presets.SETTINGS.items():
        setattr(s, key, value)
    s.clamp()
    assert {k: getattr(s, k) for k in presets.SETTINGS} == presets.SETTINGS, "every value is valid"
    assert set(presets.differs(config.Settings())) == {
        "fps", "chrome_mode", "lyrics_lookup", "eco", "banner_style"}


def _first_start(tmp_path, keys):
    from spektr_audio.app import Spektr
    from spektr_audio.ui.welcome import WelcomePanel

    seen = {}

    async def run() -> None:
        app = Spektr(config_dir=tmp_path)
        app.settings.splash = False
        app.action_show_status = lambda: None
        async with app.run_test(size=(100, 34)) as pilot:
            for _ in range(40):
                await pilot.pause(0.1)
                if app.query(WelcomePanel):
                    break
            seen["offered"] = bool(app.query(WelcomePanel))
            seen["theme"] = app.settings.theme
            for key in keys:
                await pilot.press(key)
            await pilot.pause(0.2)
            seen["exiting"] = app._exit
            seen["closed"] = not app.query(WelcomePanel)
            seen["settings"] = {k: getattr(app.settings, k) for k in presets.SETTINGS}

    asyncio.run(run())
    seen["file"] = json.loads((tmp_path / "config.json").read_text(encoding="utf-8"))
    return seen


@pytest.mark.parametrize("key", ["y", "enter"])
def test_yes_applies_the_makers_setup_and_keeps_the_random_theme(tmp_path, key):
    seen = _first_start(tmp_path, [key])
    assert seen["offered"] and seen["closed"]
    assert seen["settings"] == presets.SETTINGS
    assert seen["file"]["theme"] == seen["theme"] != "classic"
    for k, v in presets.SETTINGS.items():
        if k in seen["file"]:
            assert seen["file"][k] == v, k


@pytest.mark.parametrize("key", ["n", "escape"])
def test_no_keeps_the_defaults_and_the_random_theme(tmp_path, key):
    seen = _first_start(tmp_path, [key])
    assert seen["offered"] and seen["closed"]
    defaults = config.Settings()
    got = {k: v for k, v in seen["settings"].items() if k != "splash"}    # the test turned it off
    assert got == {k: getattr(defaults, k) for k in presets.SETTINGS if k != "splash"}
    assert seen["file"]["theme"] == seen["theme"] != "classic"


def test_q_quits_from_the_question(tmp_path):
    seen = _first_start(tmp_path, ["q"])
    assert seen["offered"] and seen["exiting"]
    assert seen["file"]["theme"] == seen["theme"], "the theme it opened on is still kept"


@pytest.mark.parametrize("how", ["y", "n", "closed"])
def test_nothing_covers_the_question_and_what_waited_comes_after(tmp_path, how):
    """The start-up "listening" note opened on top of the welcome, and later ones stacked over it."""
    from spektr_audio.app import Spektr
    from spektr_audio.ui import banner
    from spektr_audio.ui.welcome import WelcomePanel

    async def run() -> None:
        app = Spektr(config_dir=tmp_path)
        app.settings.splash = False
        async with app.run_test(size=(100, 34)) as pilot:
            asked = 0
            for i in range(60):
                await pilot.pause(0.1)
                assert not app.query(banner.Banner), "a banner before the answer"
                asked += bool(app.query(WelcomePanel))
                if asked == 3:
                    banner.show(app, "song titles", [("system", "old words")], severity="warning")
                    banner.show(app, "song titles", [("system", "new words")], severity="warning")
                if asked == 10:
                    break
            assert asked == 10
            if how == "closed":
                app._close_overlay()
            else:
                await pilot.press(how)
            await pilot.pause(0.4)
            up = {b.kind: b for b in app.query(banner.Banner)}
            assert not app.query(WelcomePanel)
            assert "song" in up and set(up) & {"listening", "audio"}, "what waited is shown"
            assert len(up) == (2 if how == "closed" else 3), "each kind once, and the answer"
            app.notify("later")
            await pilot.pause(0.2)
            assert "later" in {b.kind for b in app.query(banner.Banner)}, "and it is over: notices show at once"

    asyncio.run(run())


@pytest.mark.parametrize("first", ["notice", "exit"])
def test_a_notice_while_closing_is_dropped(tmp_path, first):
    """It was mounted on an app already closing: MountError, instead of a clean end."""
    from spektr_audio.app import Spektr

    async def run() -> None:
        app = Spektr(settings=config.Settings(fps=15, splash=False), config_dir=tmp_path)
        async with app.run_test(size=(100, 34)) as pilot:
            await pilot.pause(0.3)
            steps = [lambda: app.notify("late"), app.exit]
            for step in steps if first == "notice" else reversed(steps):
                step()
            await pilot.pause(0.2)

    asyncio.run(run())


def test_it_is_asked_once(tmp_path):
    _first_start(tmp_path, ["n"])
    again = _first_start(tmp_path, [])
    assert not again["offered"]


def test_settings_handed_in_are_never_a_first_start(tmp_path):
    """Tests, tools and benches build their settings in code: no panel over them."""
    from spektr_audio.app import Spektr
    from spektr_audio.ui.welcome import WelcomePanel

    seen = {}

    async def run() -> None:
        app = Spektr(settings=config.Settings(splash=False), config_dir=tmp_path)
        app.action_show_status = lambda: None
        async with app.run_test(size=(100, 34)) as pilot:
            await pilot.pause(2.0)
            seen["offered"] = bool(app.query(WelcomePanel))

    asyncio.run(run())
    assert not seen["offered"]
