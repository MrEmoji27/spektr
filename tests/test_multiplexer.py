"""Terminal multiplexers in doctor, and pixels off where they cannot work.

Inside GNU screen and zellij, sixel does not reach the real terminal, but DA1
may still say sixel. tmux answers DA1 for itself, so its answer is trusted.
"""
from __future__ import annotations

import asyncio

import pytest

from spektr_audio import config, doctor
from spektr_audio import termcaps as T
from spektr_audio.termcaps import TermCaps


@pytest.mark.parametrize("env,want", [
    ({}, None),
    ({"TERM": "xterm-256color"}, None),
    ({"TMUX": "/tmp/tmux-1000,1,2"}, "tmux"),
    ({"STY": "12345.screen"}, "screen"),
    ({"ZELLIJ": "0"}, "zellij"),
    ({"TERM": "screen-256color"}, "screen"),
    ({"TERM": "screen.xterm-256color"}, "screen"),
    ({"TERM": "tmux-256color"}, "tmux"),
    ({"TMUX": "1", "STY": "2", "ZELLIJ": "0"}, "tmux"),
    ({"ZELLIJ": "0", "TERM": "screen-256color"}, "zellij"),
    ({"STY": "2", "TERM": "tmux-256color"}, "screen"),
])
def test_multiplexer_from_the_environment(env, want):
    assert T.multiplexer(env) == want


def _by_name(checks):
    return {c.name: c for c in checks}


def _doctor_mux(env):
    checks = doctor.collect(env={"TERM": "xterm-256color", **env},
                             system="Linux", audio=False)
    return _by_name(checks)["multiplexer"]


def test_doctor_names_no_multiplexer():
    got = _doctor_mux({})
    assert got.value == "none" and got.status == doctor.INFO


def test_doctor_names_tmux_but_trusts_only_its_own_answer():
    got = _doctor_mux({"TMUX": "1"})
    assert got.value == "tmux" and got.status == doctor.INFO
    assert "tmux built with sixel (3.4+)" in got.advice
    assert "only if tmux says so" in got.advice
    assert "multiplexer" in doctor.report(
        doctor.collect(env={"TERM": "xterm-256color", "TMUX": "1"},
                       system="Linux", audio=False))


@pytest.mark.parametrize("env,name", [({"STY": "1"}, "screen"), ({"ZELLIJ": "0"}, "zellij")])
def test_doctor_says_pixels_are_off_in_screen_and_zellij(env, name):
    got = _doctor_mux(env)
    assert got.value == name and got.status == doctor.WARN
    assert "Pixels are off" in got.advice
    assert "does not reach the real terminal" in got.advice
    assert "Fix:" in got.advice


def _sixel_app(tmp_path):
    from spektr_audio.app import Spektr

    app = Spektr(settings=config.Settings(fps=15, pixels="sixel", mode="Scatter"),
                 config_dir=tmp_path)
    app.action_show_status = lambda: None
    return app


def _clear_mux(monkeypatch):
    for var in ("TMUX", "STY", "ZELLIJ"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("TERM", "xterm-256color")


def _wanted(tmp_path, env, sixel, monkeypatch):
    _clear_mux(monkeypatch)
    for var, value in env.items():
        monkeypatch.setenv(var, value)
    seen = {}

    async def run() -> None:
        app = _sixel_app(tmp_path)
        app.termcaps = TermCaps(cell_px=(10, 20), sixel=sixel)
        async with app.run_test(size=(60, 20)) as pilot:
            await pilot.pause(0.2)
            seen["want"] = app.viz._sixel_wanted()

    asyncio.run(run())
    return seen["want"]


def test_pixels_are_off_in_screen_even_when_caps_say_sixel(tmp_path, monkeypatch):
    assert _wanted(tmp_path, {"STY": "123.screen"}, True, monkeypatch) is False


def test_pixels_are_off_in_zellij_even_when_caps_say_sixel(tmp_path, monkeypatch):
    assert _wanted(tmp_path, {"ZELLIJ": "0"}, True, monkeypatch) is False


def test_pixels_in_tmux_follow_what_tmux_says(tmp_path, monkeypatch):
    assert _wanted(tmp_path, {"TMUX": "1"}, True, monkeypatch) is True
    assert _wanted(tmp_path, {"TMUX": "1"}, False, monkeypatch) is False


def test_pixels_with_no_multiplexer_follow_caps(tmp_path, monkeypatch):
    assert _wanted(tmp_path, {}, True, monkeypatch) is True
    assert _wanted(tmp_path, {}, False, monkeypatch) is False


def test_the_pixels_row_says_when_the_terminal_cannot(tmp_path, monkeypatch):
    def row(sixel):
        _clear_mux(monkeypatch)
        app = _sixel_app(tmp_path)
        app.termcaps = TermCaps(cell_px=(10, 20), sixel=sixel)
        seen = {}

        async def run() -> None:
            async with app.run_test(size=(60, 20)) as pilot:
                await pilot.pause(0.2)
                rows, _ = app._settings_rows(app.viz, app.settings)
                seen["row"] = next(r for r in rows if r.key == "pixels")

        asyncio.run(run())
        return seen["row"]

    kitty, foot = row(False), row(True)
    texts = [" ".join(str(v) for v in vars(r).values() if isinstance(v, str)) for r in (kitty, foot)]
    assert "does not draw sixel" in texts[0] and "does not draw sixel" not in texts[1]
    shows = [next(v for k, v in vars(r).items() if callable(v) and getattr(v, "__name__", "") == "<lambda>") for r in (kitty, foot)]
    assert shows[0]("sixel") == "sixel (not in this terminal)" and shows[1]("sixel") == "sixel"
    assert shows[0]("text") == shows[1]("text") == "text"
