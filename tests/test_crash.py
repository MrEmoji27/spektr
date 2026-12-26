"""Crash reports: written on every way spektr can die, plain text, home folder hidden, never raising."""

import asyncio
import threading
from pathlib import Path

import pytest

from spektr_audio import config, crash


@pytest.fixture
def where(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "config_dir", lambda: tmp_path)
    crash._written.clear()
    crash._LOG.clear()
    return tmp_path / "crashes"


def test_a_report_says_what_where_and_why_in_plain_ascii(where):
    crash.scene(mode="Bars", theme="ember")
    crash.note("mode Bars")
    try:
        raise ValueError("bad frame")
    except ValueError as exc:
        path = crash.from_exception("crash", exc)
    text = path.read_text(encoding="utf-8")
    assert path.parent == where and path.name.startswith("spektr-crash-")
    for want in ("spektr crash report (crash)", "ValueError: bad frame", "mode      Bars",
                 "theme     ember", "mode Bars", "settings", crash.ISSUES):
        assert want in text, want
    assert text.isascii()
    assert str(Path.home()) not in text


def test_only_the_ten_newest_are_kept(where):
    for i in range(14):
        crash.write("crash", f"number {i}")
    kept = sorted(where.glob("spektr-crash-*.txt"))
    assert len(kept) == crash.KEEP
    assert "number 13" in kept[-1].read_text(encoding="utf-8")


def test_a_dead_thread_writes_a_report(where):
    crash.install()
    try:
        t = threading.Thread(target=lambda: 1 / 0, name="analyser")
        t.start()
        t.join()
        text = crash.latest().read_text(encoding="utf-8")
        assert "in thread analyser" in text and "ZeroDivisionError" in text
    finally:
        threading.excepthook = crash._prev_thread_hook
        import sys
        sys.excepthook = crash._prev_sys_hook


def test_native_stacks_count_only_if_the_last_run_never_exited(where):
    where.mkdir(parents=True)
    (where / "native.log").write_text("Windows fatal exception: code 0x8001010d\n", encoding="utf-8")
    crash._collect_native()
    assert crash.latest() is None, "a clean exit's log is a handled COM exception, not a crash"
    (where / "native.log").write_text("Fatal Python error: Segmentation fault\n", encoding="utf-8")
    (where / "running").write_text("123", encoding="utf-8")
    crash._collect_native()
    assert "Segmentation fault" in crash.latest().read_text(encoding="utf-8")


def test_unseen_reports_are_shown_once(where):
    crash.write("crash", "boom")
    assert len(crash.unseen()) == 1
    assert crash.unseen() == []


def test_crash_report_prints_the_newest(where, capsys):
    crash.show_latest()
    assert "No crash reports" in capsys.readouterr().out
    crash.write("crash", "the reason")
    crash.show_latest()
    assert "the reason" in capsys.readouterr().out


def test_an_exception_that_ends_the_app_leaves_a_report(where, tmp_path):
    from spektr_audio.app import Spektr

    async def run() -> None:
        app = Spektr(config_dir=tmp_path)
        app.notify = lambda *a, **k: None
        async with app.run_test(size=(80, 24)) as pilot:
            app.call_later(lambda: 1 / 0)
            await pilot.pause(0.5)

    with pytest.raises(ZeroDivisionError):
        asyncio.run(run())
    assert "ZeroDivisionError" in crash.latest().read_text(encoding="utf-8")


def test_the_next_start_says_spektr_crashed(where, tmp_path):
    from spektr_audio import config
    from spektr_audio.app import Spektr
    from spektr_audio.ui import banner

    path = crash.write("crash", "boom")
    config.save(config.load(tmp_path), tmp_path)    # not a first start: there it waits for the welcome question
    seen = {}

    async def run() -> None:
        app = Spektr(config_dir=tmp_path, last_crash=path)
        app.action_show_status = lambda: None
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(3.2)
            seen["titles"] = [b.heading for b in app.query(banner.Banner)]

    asyncio.run(run())
    assert "spektr crashed last time" in seen["titles"]


def test_a_report_goes_to_the_apps_own_folder(where, tmp_path):
    """2026-11-05: a script ran the app in a temp folder, and its crash landed in the user's."""
    from spektr_audio.app import Spektr

    own = tmp_path / "own"

    async def run() -> None:
        app = Spektr(config_dir=own)
        async with app.run_test(size=(80, 24)) as pilot:
            app.call_later(lambda: 1 / 0)
            await pilot.pause(0.5)

    with pytest.raises(ZeroDivisionError):
        asyncio.run(run())
    assert list((own / "crashes").glob("spektr-crash-*.txt")), "in the app's folder"
    assert not list(where.glob("spektr-crash-*.txt")) if where.exists() else True, "not the user's"


def test_a_timer_that_fires_after_the_picture_is_gone_is_not_a_crash(where, tmp_path):
    """The status banner's timer fired during shutdown, found no visualiser, and Textual called
    it a crash."""
    from spektr_audio.app import Spektr

    seen = {}

    async def run() -> None:
        app = Spektr(config_dir=tmp_path)
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause(0.2)
            late = app._guard(app.action_show_status)
            await app.viz.remove()
            await pilot.pause(0.1)
            seen["result"] = late()

    asyncio.run(run())
    assert seen["result"] is None
    assert crash.latest() is None and not list((tmp_path / "crashes").glob("spektr-crash-*.txt"))


def test_a_panel_asked_for_after_the_last_screen_is_gone_is_not_a_crash(where, tmp_path):
    """Quitting in the moment before the first-start question opened: Textual had no screen left to
    put it on, and called that a crash. With the app still up, the same error is a real one."""
    from textual.app import ScreenStackError

    from spektr_audio.app import Spektr
    from spektr_audio.ui.welcome import WelcomePanel

    app = Spektr(config_dir=tmp_path)

    def broken():
        raise ScreenStackError("no screen")

    async def run() -> None:
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause(0.2)
            with pytest.raises(ScreenStackError):
                app._guard(broken)()
        assert app._guard(lambda: app._open_overlay(WelcomePanel(app.settings.theme), lambda *a: None))() is None

    asyncio.run(run())
    assert crash.latest() is None and not list((tmp_path / "crashes").glob("spektr-crash-*.txt"))


@pytest.mark.parametrize("native", [False, True])
def test_windows_never_hooks_native_exceptions(where, monkeypatch, native):
    """faulthandler on Windows dumps on every SEH exception, handled COM ones too, and once
    faulted inside its own dump and killed spektr: there it stays off."""
    import faulthandler
    import os

    assert crash._NATIVE_STACKS is (os.name != "nt")
    calls = []
    monkeypatch.setattr(crash, "_NATIVE_STACKS", native)
    monkeypatch.setattr(faulthandler, "enable", lambda *a, **k: calls.append(k))
    monkeypatch.setattr(crash, "_native", None)
    monkeypatch.setattr(crash.atexit, "register", lambda *a, **k: None)
    monkeypatch.setattr(threading, "excepthook", threading.excepthook)   # install sets both
    monkeypatch.setattr("sys.excepthook", __import__("sys").excepthook)
    try:
        crash.install()
        assert bool(calls) is native
        assert (where / "running").exists()
    finally:
        if crash._native is not None:
            crash._native.close()


def test_last_runs_crash_is_not_said_as_this_runs(where):
    """The report made at start-up from what the last run left behind is shown in the app as
    "crashed last time", and not printed again on the way out as if this run had crashed."""
    where.mkdir(parents=True, exist_ok=True)
    (where / "running").write_text("123", encoding="utf-8")
    (where / "native.log").write_text("Fatal Python error: Segmentation fault\n", encoding="utf-8")
    crash._collect_native()
    assert list(where.glob("spektr-crash-*-native.txt")), "the report is written"
    assert crash.written() == [], "but it is not one of this run's crashes"
    crash.write("crash", "this run")
    assert len(crash.written()) == 1
