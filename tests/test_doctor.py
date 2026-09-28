"""spektr --doctor names the system and says, in plain words, what to fix."""
from pathlib import Path

from spektr_audio import doctor

CONHOST = {"PSModulePath": r"C:\Users\x\Documents\WindowsPowerShell\Modules"}


def _by_name(checks):
    return {c.name: c for c in checks}


def test_a_broken_old_console_is_named_and_explained():
    checks = doctor.collect(env=CONHOST, system="Windows", audio=False,
                            console={"codepage": 437, "vt": False, "font": "Terminal"})
    got = _by_name(checks)
    assert got["terminal"].value.startswith("classic console")
    assert got["terminal"].status == doctor.WARN and "Windows Terminal" in got["terminal"].advice
    assert got["code page"].status == doctor.INFO and not got["code page"].advice
    assert got["escape codes"].status == doctor.BAD
    assert got["font"].status == doctor.WARN and "Cascadia" in got["font"].advice
    assert "Something here will break spektr" in doctor.report(checks)


def test_a_dos_code_page_only_matters_with_legacy_stdio():
    con = {"codepage": 437, "vt": True, "font": None}
    legacy = {"WT_SESSION": "1", "PYTHONLEGACYWINDOWSSTDIO": "1"}
    got = _by_name(doctor.collect(env=legacy, system="Windows", audio=False, console=con))
    assert got["code page"].status == doctor.WARN and "chcp 65001" in got["code page"].advice
    got = _by_name(doctor.collect(env={"WT_SESSION": "1"}, system="Windows", audio=False, console=con))
    assert got["code page"].status == doctor.INFO


def test_a_good_windows_terminal_passes():
    checks = doctor.collect(env={"WT_SESSION": "1"}, system="Windows", audio=False,
                            console={"codepage": 65001, "vt": True, "font": None})
    got = _by_name(checks)
    assert got["terminal"].value == "Windows Terminal" and got["terminal"].status == doctor.OK
    assert got["colour"].status == doctor.OK and "font" not in got


def test_apple_terminal_is_warned_about_colour():
    checks = doctor.collect(env={"TERM_PROGRAM": "Apple_Terminal", "LANG": "en_US.UTF-8"},
                            system="Darwin", audio=False)
    assert _by_name(checks)["colour"].status == doctor.WARN


def test_the_report_is_plain_ascii_and_hides_the_home_folder():
    home = str(Path.home())
    checks = [doctor.Check("spektr", "installed as", home + r"\somewhere")]
    text = doctor.report(checks)
    assert home not in text and "~" in text
    assert text.isascii()


def test_the_startup_check_can_be_turned_off(monkeypatch):
    from spektr_audio import cli, config

    called = []
    monkeypatch.setattr(doctor, "collect", lambda **k: called.append(1) or [])
    assert cli._startup_check(config.Settings(startup_check=False), []) == []
    assert cli._startup_check(config.Settings(), ["--no-check"]) == []
    assert not called


def test_a_breaking_problem_stops_for_a_prompt_and_warnings_become_notes(monkeypatch, capsys):
    from spektr_audio import cli, config

    bad = doctor.Check("console", "code page", "437", doctor.BAD, "run chcp 65001")
    warn = doctor.Check("terminal", "terminal", "conhost", doctor.WARN, "use Windows Terminal")
    monkeypatch.setattr(doctor, "collect", lambda **k: [bad, warn])
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    asked = []
    monkeypatch.setattr("builtins.input", lambda prompt="": asked.append(prompt) or "")
    notes = cli._startup_check(config.Settings(), [])
    assert asked and "chcp 65001" in capsys.readouterr().out
    assert notes == ["terminal: use Windows Terminal"]


def test_the_app_shows_the_startup_notes(tmp_path):
    import asyncio

    from spektr_audio import config
    from spektr_audio.app import Spektr

    shown = []

    async def run() -> None:
        app = Spektr(settings=config.Settings(fps=15), config_dir=tmp_path,
                     startup_notes=["terminal: use Windows Terminal"])
        app.notify = lambda msg, **k: shown.append(msg)  # type: ignore[method-assign]
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause(2.3)

    asyncio.run(run())
    assert any("Windows Terminal" in m for m in shown)


def test_every_link_lands_on_a_section_of_the_guide():
    import re

    guide = (Path(__file__).resolve().parents[1] / "docs" / "debugging.md").read_text("utf-8")
    anchors = {re.sub(r"[^a-z0-9 -]", "", h.lower()).replace(" ", "-")
               for h in re.findall(r"^## (.+)$", guide, re.M)}
    missing = set(doctor.SECTION.values()) - anchors
    assert not missing, f"the guide has no section for {sorted(missing)}"


def test_every_problem_says_what_to_do_and_where_to_read_more():
    checks = doctor.collect(env={**CONHOST, "PYTHONLEGACYWINDOWSSTDIO": "1"}, system="Windows", audio=False,
                            console={"codepage": 437, "vt": False, "font": "Terminal"})
    for c in doctor.problems(checks):
        assert "Fix:" in c.advice, c.name
    text = doctor.report(checks)
    assert doctor.GUIDE in text and "#code-page" in text
