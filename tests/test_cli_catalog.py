"""`spektr --list-modes` reads the catalogue, and the registry only when it must.

The flag used to cost 390 ms, all of it import: the mode registry pulls in the
renderer, and the renderer pulls in numpy. With no plugins installed the
catalogue says everything the listing prints, so none of that is needed. What
has to stay true is the output, so these tests hold the fast path to the
pinned bytes and check that every reason to fall back still falls back.
"""
from __future__ import annotations

import subprocess
import sys
import types
from pathlib import Path

import pytest

from spektr_audio import cli, plugins

ROOT = Path(__file__).resolve().parent.parent
PINNED = (Path(__file__).resolve().parent / "golden" / "cli" / "list-modes.txt").read_text(
    encoding="utf-8"
)

PLUGIN = '''
from spektr_audio.api import mode

SPEKTR_API = 1

@mode("TestListed", group="scenes", blurb="a mode from a plugin")
def listed(ctx):
    return None
'''


@pytest.fixture
def config_dir(_isolated_config_dir):
    return _isolated_config_dir


def _install_plugin(config_dir: Path) -> None:
    """Drop a plugin into the folder and approve it."""
    folder = config_dir / "plugins"
    folder.mkdir(exist_ok=True)
    (folder / "listed.py").write_text(PLUGIN, encoding="utf-8")
    ok, message = plugins.trust("listed", config_dir=config_dir)
    assert ok, message


def test_the_listing_does_not_import_the_registry():
    """The whole point: no mode code, and numpy never arrives either."""
    code = (
        "import sys; sys.argv = ['spektr', '--list-modes', '--no-plugins']; "
        "from spektr_audio.app import main; main(); "
        "print(sorted(m for m in sys.modules if m.split('.')[0] in ('numpy', 'rich') "
        "or m.startswith('spektr_audio.modes')))"
    )
    out = subprocess.run(
        [sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True,
        encoding="utf-8", timeout=120,
    )
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip().splitlines()[-1] == "[]"


def test_the_catalogue_prints_the_pinned_listing(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["spektr", "--list-modes", "--no-plugins"])
    cli.main()
    assert capsys.readouterr().out == PINNED


def test_no_plugins_beats_a_plugin_in_the_folder(monkeypatch, capsys, config_dir):
    _install_plugin(config_dir)
    monkeypatch.setattr(sys, "argv", ["spektr", "--list-modes", "--no-plugins"])
    cli.main()
    assert capsys.readouterr().out == PINNED


def test_an_installed_plugin_is_listed_from_the_registry(monkeypatch, capsys, config_dir):
    from spektr_audio import modes as registry

    _install_plugin(config_dir)
    monkeypatch.setattr(sys, "argv", ["spektr", "--list-modes"])
    try:
        cli.main()
    finally:
        registry.unregister_plugin("listed")
    lines = capsys.readouterr().out.splitlines()
    assert "  TestListed              a mode from a plugin  [listed]" in lines
    assert set(PINNED.splitlines()) <= set(lines)


def test_a_missing_catalogue_falls_back_to_the_registry(monkeypatch, capsys):
    monkeypatch.setitem(sys.modules, "spektr_audio.catalog", None)
    monkeypatch.setattr(sys, "argv", ["spektr", "--list-modes", "--no-plugins"])
    cli.main()
    assert capsys.readouterr().out == PINNED


def test_a_registry_that_disagrees_with_the_catalogue_wins(monkeypatch, capsys):
    """Stale in the only sense a process can see: a mode the catalogue lacks."""
    import spektr_audio

    stub = types.ModuleType("spektr_audio.modes")
    stub.MODES = [types.SimpleNamespace(name="Extra", blurb="registered at runtime",
                                        hidden=False, plugin=None)]
    monkeypatch.setitem(sys.modules, "spektr_audio.modes", stub)
    monkeypatch.setattr(spektr_audio, "modes", stub, raising=False)
    monkeypatch.setattr(sys, "argv", ["spektr", "--list-modes", "--no-plugins"])
    cli.main()
    assert capsys.readouterr().out == "  Extra  registered at runtime\n"
