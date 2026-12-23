"""The two one-line installers: they parse, they carry the site's colours, and an
update that does not work leaves the spektr you had alone."""

import itertools
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
PS1 = ROOT / "install.ps1"
SH = ROOT / "install.sh"

on_windows = pytest.mark.skipif(sys.platform != "win32", reason="Windows PowerShell")
on_posix = pytest.mark.skipif(sys.platform == "win32", reason="a POSIX sh")


def test_ps1_is_ascii_without_a_bom():
    # `irm` guesses the encoding; ASCII reads the same whatever it guesses
    PS1.read_bytes().decode("ascii")


def test_both_wear_the_site_colours():
    ps1, sh = PS1.read_text("ascii"), SH.read_text("utf-8")
    for text in (ps1, sh):
        assert "48;2;0;0;242" in text and "38;2;242;242;242" in text
        assert not re.search(r"123[ ,;]47[ ,;]247", text), "the old sunset"


def test_path_is_never_written_expanded():
    # .NET's call turns %USERPROFILE%\bin into C:\Users\... for good, in everyone's entries
    text = PS1.read_text("ascii")
    assert not re.search(r"SetEnvironmentVariable\('Path'", text, re.I)
    assert not re.search(r"GetEnvironmentVariable\('Path'", text, re.I)
    assert text.count("DoNotExpandEnvironmentNames") == 2      # the installer and its uninstaller


def _logo(path):
    return re.findall(r"^(?:    '|ART=')?([ 1-5]{36})'?,?$", path.read_text("utf-8"), re.M)


def test_both_draw_the_same_logo():
    one, two = _logo(PS1), _logo(SH)
    assert len(one) == 18 and one == two
    assert set("".join(one)) == set(" 12345")


def test_the_logo_is_the_real_one():
    Image = pytest.importorskip("PIL.Image")
    real = Image.open(ROOT / "assets/spektr.png").convert("L").crop((161, 160, 862, 862)).resize((36, 18), Image.BOX)
    drawn = "".join(_logo(SH))
    # the ground is the darker of the two greys; every pixel must be on the side the picture says
    wrong = sum((value > 160) != (dot != " ") for value, dot in zip(np.asarray(real).ravel(), drawn, strict=True))
    assert wrong <= 20, wrong


def test_the_pieces_of_the_logo_never_touch_while_they_hop():
    pieces = {k: [(x, y) for y, row in enumerate(_logo(SH)) for x, c in enumerate(row) if c == str(k)] for k in range(1, 6)}
    for slab, right, left, top_right, top_left in itertools.product(range(3), repeat=5):
        if not slab <= min(right, left) <= max(right, left) <= min(top_right, top_left):
            continue
        if max(right, left) > slab + 1 or max(top_right, top_left) > max(right, left) + 1:
            continue
        drawn = {}
        for k, hop in enumerate((slab, right, left, top_right, top_left), 1):
            for x, y in pieces[k]:
                assert drawn.setdefault((x, y - hop), k) == k
        for (x, y), k in drawn.items():
            assert drawn.get((x + 1, y), k) == k and drawn.get((x, y + 1), k) == k, (slab, right, left, top_right, top_left)


def test_ps1_never_spells_one_name_two_ways():
    # $dots and $Dots are the same variable: one quietly overwrites the other
    text = re.sub(r"(?s)uninstall = @'.*?\n'@", "", PS1.read_text("ascii"))
    text = re.sub(r"(?m)^\s*#.*$", "", text)
    spelled = {}
    for name in re.findall(r"\$([A-Za-z_]\w*)(?!:)", text):
        spelled.setdefault(name.lower(), set()).add(name)
    assert {k: v for k, v in spelled.items() if len(v) > 1} == {}


def test_ps1_does_without_get_filehash():
    # Windows PowerShell started from PowerShell 7 does not find that one
    assert "(Get-FileHash" not in PS1.read_text("ascii")


@on_windows
def test_ps1_and_its_uninstaller_parse_in_windows_powershell():
    script = (
        "$t = [IO.File]::ReadAllText($env:PS1); $e = $null;"
        "[void][Management.Automation.Language.Parser]::ParseInput($t, [ref]$null, [ref]$e); $e | % { \"$_\" };"
        "$u = [regex]::Match($t, \"(?s)uninstall = @'\\r?\\n(.*?)\\r?\\n'@\").Groups[1].Value;"
        "if ($u.Length -lt 500) { 'no uninstaller found' };"
        "[void][Management.Automation.Language.Parser]::ParseInput($u, [ref]$null, [ref]$e); $e | % { \"$_\" }"
    )
    out = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True,
                         env={**os.environ, "PS1": str(PS1)}, timeout=60)
    assert out.stdout.strip() == "" and out.returncode == 0, out.stdout + out.stderr


@on_windows
def test_ps1_refuses_a_bad_download_and_keeps_what_was_there(tmp_path):
    here = tmp_path / "app"
    (here / "_internal").mkdir(parents=True)
    (here / "spektr.exe").write_bytes(b"MZ the one that worked")
    (here / "_internal" / "x.dll").write_bytes(b"x")
    page = tmp_path / "spektr.exe"
    page.write_text("<html>Blocked by your school</html>")
    env = {**os.environ, "SPEKTR_DIR": str(here), "SPEKTR_FROM": str(page), "SPEKTR_NO_PATH": "1",
           "SPEKTR_NO_SHORTCUT": "1", "SPEKTR_NO_LAUNCH": "1", "APPDATA": str(tmp_path)}
    out = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(PS1)],
                         capture_output=True, stdin=subprocess.DEVNULL, env=env, timeout=60)
    said = out.stdout.decode("utf-8", "replace")
    assert out.returncode == 1 and "is not spektr" in said and "untouched" in said, said
    assert (here / "spektr.exe").read_bytes() == b"MZ the one that worked"
    assert sorted(p.name for p in here.iterdir()) == ["_internal", "spektr.exe"]


def test_the_zip_has_the_program_at_the_top(tmp_path):
    sys.path.insert(0, str(ROOT / "packaging"))
    try:
        from pack_zip import pack
    finally:
        sys.path.pop(0)
    build = tmp_path / "spektr"
    (build / "_internal" / "deep").mkdir(parents=True)
    (build / "spektr.exe").write_bytes(b"MZ")
    (build / "_internal" / "deep" / "a.dll").write_bytes(b"a")
    assert pack(build, tmp_path / "out.zip") == 2
    assert zipfile.ZipFile(tmp_path / "out.zip").namelist() == ["_internal/deep/a.dll", "spektr.exe"]
    (build / "spektr.exe").unlink()
    with pytest.raises(SystemExit):
        pack(build, tmp_path / "none.zip")


# -- install.sh, with stand-in programs ------------------------------------------

GOOD = '#!/bin/sh\n[ "$1" = --version ] && echo "spektr 0.7.0" || echo "106 modes loaded"\n'
DEAD = '#!/bin/sh\necho "libz.so.1: no such file" >&2\nexit 1\n'
HALF = '#!/bin/sh\n[ "$1" = --version ] && echo "spektr 0.8.0" || { echo "mode Koi: boom" >&2; exit 1; }\n'


def _install(home, program, script=None):
    """The way `curl | sh` does it: the script on stdin."""
    build = home.parent / "build"
    build.write_text(program)
    home.mkdir(exist_ok=True)
    env = {**os.environ, "HOME": str(home), "SPEKTR_FROM": str(build), "SHELL": "/bin/bash"}
    for name in ("SPEKTR_DIR", "SPEKTR_VERSION", "SPEKTR_USE_UV"):
        env.pop(name, None)
    return subprocess.run([shutil.which("dash") or "sh"], input=script or SH.read_text("utf-8"),
                          capture_output=True, text=True, env=env, timeout=60)


@on_posix
def test_sh_installs_and_leaves_nothing_else(tmp_path):
    out = _install(tmp_path / "home", GOOD)
    assert out.returncode == 0 and "106 modes loaded" in out.stdout, out.stdout + out.stderr
    assert [p.name for p in (tmp_path / "home/.local/bin").iterdir()] == ["spektr"]


def test_the_longest_way_out_fits_the_sheet():
    text = SH.read_text("utf-8")
    wide = int(re.search(r"^WIDE=(\d+)$", text, re.M).group(1))
    assert 5 + 16 + len("uv tool uninstall spektr-audio") <= wide


@on_posix
@pytest.mark.parametrize("program, reason", [(DEAD, "libz.so.1"), (HALF, "Koi: boom")])
def test_sh_keeps_the_old_one_when_the_new_one_is_broken(tmp_path, program, reason):
    home = tmp_path / "home"
    _install(home, GOOD)
    out = _install(home, program)
    assert out.returncode == 1 and reason in out.stdout and "untouched" in out.stdout, out.stdout
    assert (home / ".local/bin/spektr").read_text() == GOOD
    assert [p.name for p in (home / ".local/bin").iterdir()] == ["spektr"]


@on_posix
@pytest.mark.parametrize("share", [0.2, 0.5, 0.8, 0.99])
def test_sh_cut_off_half_way_does_nothing(tmp_path, share):
    text = SH.read_text("utf-8")
    _install(tmp_path / "home", GOOD, script=text[: int(len(text) * share)])
    assert list((tmp_path / "home").iterdir()) == []
