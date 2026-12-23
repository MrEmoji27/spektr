"""What spektr says about flashing light, and that its panels, notes and controls can be read and
reached: narrow terminals, banners over a panel, quiet text and screen-reader state on Android."""
from __future__ import annotations

import asyncio
import re
from pathlib import Path

import pytest

import spektr_audio.modes as M
from spektr_audio.render.palette import BUILTIN, contrast_ratio, hex_to_rgb, rgb_to_hex

ROOT = Path(__file__).resolve().parent.parent
KOTLIN = ROOT / "android" / "app" / "src" / "main" / "kotlin" / "dev" / "spektr"


def _kt(name: str) -> str:
    return (KOTLIN / name).read_text(encoding="utf-8")


# ── flashing light ───────────────────────────────────────────────────────────

def test_the_flashing_modes_exist_and_every_guide_names_them():
    names = {m.name for m in M.MODES}
    assert M.FLASHES <= names
    plain = {n for n in M.FLASHES if not n.endswith(" (o)")}
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    warning = readme.split("Flashing light", 1)[1].split("\n\n", 1)[0]
    assert all(n in warning for n in plain), sorted(n for n in plain if n not in warning)


def test_android_names_the_ones_it_has():
    said = re.search(r"FLASHING_MODES = (.*?)\n\n", _kt("SpektrScreen.kt"), re.S).group(1)
    listed = {n.strip() for n in "".join(re.findall(r'"([^"]*)"', said)).rstrip(".").split(",")}
    assert listed == {n for n in M.FLASHES if not n.endswith(" (o)")} - M.DESKTOP_ONLY


def test_android_says_it_on_the_about_page_and_never_over_the_start():
    """A dialog on the first home screen lay over the start animation and the hero text."""
    screen = _kt("SpektrScreen.kt")
    assert screen.count("FLASHING_MODES") == 2, "the list, and the about page that prints it"
    start = screen.split("if (introDone && palette != null", 1)[1].split("StartScreen(", 1)[0]
    assert "lash" not in start
    assert "flash_note" not in _kt("EngineManager.kt")


def test_the_mode_list_and_the_help_say_it():
    from spektr_audio.ui import app as A

    assert A._about_mode(M.get("VU")).endswith("Flashes fast.")
    assert "Flashes" not in A._about_mode(M.get("Vinyl"))
    rows = A._flash_rows()
    assert ", ".join(rows).split(", ") == sorted(n for n in M.FLASHES if not n.endswith(" (o)"))
    assert "flashing light" in A.HELP_PAGES[0][1], "on the first page"


# ── the terminal's panels ────────────────────────────────────────────────────

def _app(tmp_path):
    from spektr_audio.app import Spektr
    from spektr_audio.config import Settings

    app = Spektr(settings=Settings(mode="Bars", splash=False), config_dir=tmp_path)
    app.action_show_status = lambda: None
    return app


@pytest.mark.parametrize("key", ["c", "h", "v", "t", "l"])
def test_a_narrow_terminal_keeps_the_left_of_a_panel(tmp_path, key):
    """The panels are 48 and 58 wide and dock right: on 40 columns the setting names went off the left."""
    seen = {}

    async def run() -> None:
        app = _app(tmp_path)
        async with app.run_test(size=(40, 14)) as pilot:
            await pilot.pause(0.2)
            await pilot.press(key)
            await pilot.pause(0.3)
            seen["box"] = app._overlay.query_one("#panel").region

    asyncio.run(run())
    assert seen["box"].x >= 0 and seen["box"].right <= 40, seen["box"]


@pytest.mark.parametrize("early", [False, True], ids=["laid out", "before the panel has a size"])
def test_opening_a_panel_folds_a_plain_banner_over_it_and_keeps_a_warning(tmp_path, monkeypatch, early):
    from spektr_audio.app import Spektr
    from spektr_audio.ui import banner

    seen = {}
    if early:      # a slow machine: the first look comes before the panel is laid out
        later = Spektr.call_after_refresh
        monkeypatch.setattr(Spektr, "call_after_refresh", lambda app, call, *args, **kw: call(*args, **kw)
                            if getattr(call, "__name__", "") == "_clear_banners_off" else later(app, call, *args, **kw))

    async def run() -> None:
        app = _app(tmp_path)
        async with app.run_test(size=(60, 16)) as pilot:
            await pilot.pause(0.2)
            app.notify("a plain notice", title="plain", timeout=30)
            app.notify("the sound device went away", title="device", severity="warning", timeout=30)
            await pilot.pause(1.0)
            await pilot.press("h")
            for _ in range(50):
                await pilot.pause(0.1)
                # By name: the app hears the real machine and may raise a notice of its own meanwhile.
                seen.clear()
                seen.update({b.heading: b.leaving for b in app._banners.query(banner.Banner)})
                if seen.get("plain", True):
                    break

    asyncio.run(run())
    assert seen.get("plain", True) is True, f"neither folding nor gone: {seen}"
    assert seen["device"] is False, seen


# ── Android: quiet text and what a screen reader hears ───────────────────────

def _blend(under: str, over: str, share: float) -> str:
    a, b = hex_to_rgb(under), hex_to_rgb(over)
    return rgb_to_hex(tuple(p + (q - p) * share for p, q in zip(a, b)))


def test_quiet_text_reads_in_every_theme():
    """A copy of ``Palette.softFloor`` (PyEngine.kt): the share of the foreground that reads on a card."""
    assert "0.06f" in _kt("PyEngine.kt") and ">= 4.5" in _kt("PyEngine.kt")
    for name, theme in BUILTIN.items():
        paper = _blend(theme.bg, theme.fg, 0.06)
        share = next((i / 100 for i in range(30, 101)
                      if contrast_ratio(_blend(paper, theme.fg, i / 100), paper) >= 4.5), 1.0)
        got = contrast_ratio(_blend(paper, theme.fg, share), paper)
        assert got >= 4.5 or share == 1.0, name
        assert got >= 4.2, f"{name}: even the whole foreground is faint, {got:.2f}"


def test_no_text_picks_its_own_faintness():
    for name in ("SpektrScreen.kt", "ShellUi.kt", "ThemeEditor.kt"):
        faint = re.findall(r"color = (?:if \(\w+\) fg else )?fg\.copy\(alpha = 0\.\d+f\)", _kt(name))
        assert not faint, f"{name}: use palette.soft: {faint}"


def test_switches_and_choices_say_their_state():
    shell, screen = _kt("ShellUi.kt"), _kt("SpektrScreen.kt")
    assert "toggleable(value = on, role = Role.Switch" in shell
    assert "selectable(selected = emphasis, role = Role.RadioButton" in shell
    assert screen.count("role = Role.RadioButton") == 3 and "role = Role.Tab" in screen


def test_a_refused_microphone_or_a_failed_start_leaves_the_app_up():
    """Refusing the microphone used to replace the whole app with "engine failed to start"."""
    engine, service = _kt("EngineManager.kt"), _kt("CaptureService.kt")
    refused = engine.split("fun reportNoAudioPermission()", 1)[1].split("}", 1)[0]
    assert "captureNote" in refused and "error =" not in refused
    assert service.count("CaptureNote.DidNotStart") == 2 and "CaptureNote.BrokeOff" in service


def test_a_quick_second_tap_on_next_mode_is_another_step():
    """The centred deck moves when a chip comes or goes; the tap that follows must not open a list."""
    shell = (KOTLIN / "ShellUi.kt").read_text(encoding="utf-8")
    assert "modifier.repeatSteps()" in shell
    assert "StepRepeat.step(onPrev)" in shell and "StepRepeat.step(onNext)" in shell
    assert "PointerEventPass.Initial" in shell, "the deck must see the press before its chips do"


def test_a_message_on_the_stage_is_not_dimmed_with_the_picture():
    stage = (KOTLIN / "LyricStage.kt").read_text(encoding="utf-8")
    assert "CaptureController.messageBrightness(now)" in stage
    assert "it.quiet = palette.quietAccent" in (KOTLIN / "SpektrScreen.kt").read_text(encoding="utf-8")


def test_the_microphone_note_goes_when_the_permission_is_back():
    resume = (KOTLIN / "MainActivity.kt").read_text(encoding="utf-8").split("override fun onResume")[1].split("override fun")[0]
    assert "RECORD_AUDIO" in resume and "EngineManager.audioPermissionBack()" in resume
