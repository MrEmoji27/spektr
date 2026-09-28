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

from spektr_audio import cli, palette, plugins
from spektr_audio import modes as registry

ROOT = Path(__file__).resolve().parent.parent
PINNED = (Path(__file__).resolve().parent / "golden" / "cli" / "list-modes.txt").read_text(
    encoding="utf-8"
)

# A name of its own, because the loader imports the file as
# ``spektr_plugin_<name>`` and a plugin that shares a name with one another test
# file's fixture would find that name already in sys.modules.
PLUGIN_NAME = "catalog_probe"
PLUGIN_MODULE = f"spektr_plugin_{PLUGIN_NAME}"

PLUGIN = '''
from spektr_audio.api import mode

SPEKTR_API = 1

@mode("TestListed", group="scenes", blurb="a mode from a plugin")
def listed(ctx):
    return None
'''


def _forget(name: str) -> None:
    """Leave no trace of the probe plugin: no modes, no imported module.

    Takes the registry this file imported, not whatever ``spektr_audio.modes``
    resolves to at the moment — a test below swaps that name for a stub.
    """
    registry.unregister_plugin(name)
    sys.modules.pop(PLUGIN_MODULE, None)


@pytest.fixture(autouse=True)
def _clean_probe_slate():
    """Start and finish with the registry and sys.modules as we found them.

    The registry is a module-level list and every plugin mode lands in it, so a
    probe left registered makes the next test's mode name taken. Clearing both
    ways means this file cannot be broken by a test that ran before it, or break
    one that runs after.
    """
    _forget(PLUGIN_NAME)
    yield
    _forget(PLUGIN_NAME)


@pytest.fixture
def config_dir(monkeypatch, _isolated_config_dir):
    """The isolated folder, and the one place every module must read it from.

    conftest points ``config.config_dir`` at the temp folder, and
    ``palette.config_dir`` forwards to it — but only until a test replaces
    ``palette.config_dir`` wholesale, which ``tests/test_app.py`` does at import
    time. Plugin discovery goes through ``palette.config_dir``, so without this
    the listing would load plugins out of a scratch folder that holds none and
    the probe would never reach the registry.
    """
    monkeypatch.setattr(palette, "config_dir", lambda: _isolated_config_dir)
    return _isolated_config_dir


def _install_plugin(config_dir: Path) -> None:
    """Drop a plugin into the folder and approve it."""
    folder = config_dir / "plugins"
    folder.mkdir(exist_ok=True)
    (folder / f"{PLUGIN_NAME}.py").write_text(PLUGIN, encoding="utf-8")
    ok, message = plugins.trust(PLUGIN_NAME, config_dir=config_dir)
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
    _install_plugin(config_dir)
    monkeypatch.setattr(sys, "argv", ["spektr", "--list-modes"])
    cli.main()
    lines = capsys.readouterr().out.splitlines()
    assert f"  TestListed              a mode from a plugin  [{PLUGIN_NAME}]" in lines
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
