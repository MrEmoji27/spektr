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
    assert got["code page"].status == doctor.WARN and "chcp 65001" in got["code page"].advice
    assert got["escape codes"].status == doctor.BAD
    assert got["font"].status == doctor.WARN and "Cascadia" in got["font"].advice
    assert "Something here will break spektr" in doctor.report(checks)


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
