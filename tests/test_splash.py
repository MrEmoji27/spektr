import asyncio

import pytest

from spektr_audio import __version__, config
from spektr_audio.ui import splash


def _app(tmp_path, show=True, **settings):
    from spektr_audio.app import Spektr

    app = Spektr(settings=config.Settings(fps=15, **settings), config_dir=tmp_path)
    app.action_show_status = lambda: None
    app.splash_headless = show
    return app


def test_the_splash_covers_the_start_then_goes_when_the_audio_flows(tmp_path):
    seen = {}

    async def run() -> None:
        app = _app(tmp_path)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            seen["up"] = app.splash_up
            seen["direct"] = app.viz._painting_directly()
            seen["text"] = "\n".join(r.plain for r in app._splash.render().renderables)
            for _ in range(60):
                await pilot.pause(0.05)
                if not app.splash_up:
                    break
            seen["gone"] = not app.splash_up
            await pilot.pause(0.1)
            seen["mounted"] = len(app.query(splash.Splash)) > 0

    asyncio.run(run())
    assert seen["up"] and not seen["direct"]                      # nothing paints over it
    assert "system audio" in seen["text"] and f"v{__version__}" in seen["text"]
    assert seen["gone"] and not seen["mounted"]


def test_any_key_skips_the_splash_and_still_does_its_job(tmp_path):
    seen = {}

    async def run() -> None:
        app = _app(tmp_path)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.1)
            before = app.viz.mode_name
            await pilot.press("m")
            await pilot.pause(0.1)
            seen["leaving"] = app._splash.leaving_at is not None
            seen["moved"] = app.viz.mode_name != before
            await pilot.pause(splash.FADE_S + 0.2)
            seen["gone"] = not app.splash_up

    asyncio.run(run())
    assert seen["leaving"] and seen["moved"] and seen["gone"]


@pytest.mark.parametrize("settings", [{"splash": False}, {"barebones": True}])
def test_no_splash_when_it_is_off_or_the_app_is_barebones(tmp_path, settings):
    seen = {}

    async def run() -> None:
        app = _app(tmp_path, **settings)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.1)
            seen["up"] = app.splash_up
            seen["any"] = len(app.query(splash.Splash))

    asyncio.run(run())
    assert not seen["up"] and seen["any"] == 0


def test_headless_runs_get_no_splash_unless_asked(tmp_path):
    seen = {}

    async def run() -> None:
        app = _app(tmp_path, show=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.1)
            seen["up"] = app.splash_up

    asyncio.run(run())
    assert not seen["up"]


@pytest.mark.parametrize("size", [(120, 40), (60, 12), (30, 8), (8, 3)])
def test_the_name_always_fits(size):
    w, h = size
    grid = splash.art(w - 4, h - 6 if h > 7 else 1)
    assert grid.shape[1] <= max(1, w - 4) or grid.shape[0] == 1
    assert grid.shape[0] <= max(1, h - 6)


def test_a_junk_splash_setting_means_on():
    assert config.Settings(splash="nope").clamp().splash is True
    assert config.Settings(splash=False).clamp().splash is False
