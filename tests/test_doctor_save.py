"""`spektr --doctor --save` must never end in a traceback because a folder is read-only.

The people who need this file most are the ones on locked-down PCs, and an administrator's
prompt often starts in ``C:\\Windows\\System32``, where an ordinary write is refused.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from spektr_audio import cli, doctor


@pytest.fixture
def quiet(monkeypatch):
    """A doctor run with nothing to check and no glyph chart, so only the saving is tested."""
    monkeypatch.setattr(doctor, "collect", lambda **k: [doctor.Check("spektr", "version", "9.9")])
    monkeypatch.setattr(cli, "_glyph_test", lambda: None)


def test_it_saves_next_to_where_you_ran_it(tmp_path, monkeypatch, quiet, capsys):
    monkeypatch.chdir(tmp_path)
    doctor.run(save=True)
    assert (tmp_path / "spektr-doctor.txt").read_text(encoding="utf-8").startswith("spektr doctor")
    assert "saved spektr-doctor.txt in this folder" in capsys.readouterr().out


def test_a_folder_it_cannot_write_to_is_not_a_crash(tmp_path, monkeypatch, quiet, capsys):
    here = tmp_path / "locked"
    here.mkdir()
    (here / "spektr-doctor.txt").mkdir()           # writing a file over a folder fails like a refusal does
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.chdir(here)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    doctor.run(save=True)                          # must not raise
    out = capsys.readouterr().out
    assert (home / "spektr-doctor.txt").is_file()
    assert "could not save" in out and str(home) in out.replace("\\\\", "\\")


def test_when_nowhere_is_writable_it_says_so_and_still_prints_the_report(tmp_path, monkeypatch, quiet, capsys):
    def refuse(self, *a, **k):
        raise PermissionError("no")

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(Path, "write_text", refuse)
    doctor.run(save=True)
    out = capsys.readouterr().out
    assert "spektr doctor" in out and "could not save" in out
