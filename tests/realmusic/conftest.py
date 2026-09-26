import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))


@pytest.fixture
def songs(tmp_path, monkeypatch):
    monkeypatch.setenv("SPEKTR_SONGS", str(tmp_path / "songs"))
    return tmp_path / "songs"
