"""NO_COLOR: Textual's Monochrome filter on, and spektr still survives a resize (going full screen)."""
import asyncio

from spektr_audio import config


def test_no_color_and_a_resize_do_not_crash(tmp_path, monkeypatch):
    monkeypatch.setenv("NO_COLOR", "1")
    from textual.filter import Monochrome

    from spektr_audio.app import Spektr

    seen = {}

    async def run() -> None:
        app = Spektr(settings=config.Settings(fps=15, mode="Tunnel"), config_dir=tmp_path)
        app.action_show_status = lambda: None
        async with app.run_test(size=(60, 20)) as pilot:
            await pilot.pause(0.3)
            seen["filters"] = [type(f) for f in app._filters]
            await pilot.resize_terminal(190, 50)
            await pilot.pause(0.3)
            await pilot.resize_terminal(80, 24)
            await pilot.pause(0.2)
            seen["alive"] = app.is_running

    asyncio.run(run())
    assert any(issubclass(f, Monochrome) for f in seen["filters"]), "the filter is on under NO_COLOR"
    assert seen["alive"]
