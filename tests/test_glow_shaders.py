"""The glow shaders: shipped, the two kept alike, and `spektr --glow` says how to load them."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

from spektr_audio import cli

HERE = Path(cli.__file__).resolve().parent / "shaders"


def _defines(path: Path) -> dict[str, str]:
    return dict(re.findall(r"^#define\s+(\w+)\s+(\S+)", path.read_text(encoding="utf8"), re.M))


def test_both_shaders_ship_with_the_same_settings():
    hlsl, glsl = _defines(HERE / "glow.hlsl"), _defines(HERE / "glow.glsl")
    assert set(hlsl) == {"RADIUS", "STRENGTH", "TAPS", "KNEE", "FLOOR"}
    assert hlsl == glsl, "one glow, two languages"


def test_the_shaders_are_package_data():
    text = (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf8")
    assert '"spektr_audio.shaders" = ["*.hlsl", "*.glsl"]' in text


def test_glow_prints_the_settings_line_for_each_terminal(capsys, monkeypatch):
    monkeypatch.setattr("sys.argv", ["spektr", "--glow"])
    cli.main()
    out = capsys.readouterr().out
    assert '"experimental.pixelShaderPath":' in out and "glow.hlsl" in out
    assert "custom-shader = " in out and "glow.glsl" in out
    assert "\\\\" in out or "/" in out.split("pixelShaderPath")[1], "a path JSON can take"


def _fxc() -> str | None:
    found = shutil.which("fxc")
    if found:
        return found
    kits = Path("C:/Program Files (x86)/Windows Kits/10/bin")
    hits = sorted(kits.glob("*/x64/fxc.exe")) if kits.is_dir() else []
    return str(hits[-1]) if hits else None


@pytest.mark.skipif(_fxc() is None, reason="no HLSL compiler here")
def test_the_windows_terminal_shader_compiles():
    done = subprocess.run([_fxc(), "/nologo", "/T", "ps_4_0", "/E", "main", "/Fo", "NUL", str(HERE / "glow.hlsl")],
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr
