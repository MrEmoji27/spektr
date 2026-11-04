"""Shared test setup.

Every test runs against a temporary config folder. The app saves its settings
when it closes, into the platform config folder unless it was given a
``config_dir``, so a test that starts the app without one used to overwrite
the user's real settings on every run. Tests that want a specific folder
still pass ``config_dir`` or patch ``config.config_dir`` themselves; this is
the floor underneath them. Palette's ``config_dir`` forwards to that one, so
patching it here covers the theme and plugin paths too.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from spektr_audio import config  # noqa: E402


@pytest.fixture(autouse=True)
def _desktop_analyser_rate():
    """The Android bridge sets the analyser to its own hop when it builds an Engine; put it back."""
    from spektr_audio.audio import analysis, rates
    saved = (rates.HOP, analysis.HOP, analysis.ANALYSES_PER_SEC, sys.getswitchinterval())
    yield
    rates.HOP, analysis.HOP, analysis.ANALYSES_PER_SEC = saved[:3]
    sys.setswitchinterval(saved[3])


@pytest.fixture(autouse=True)
def _isolated_config_dir(tmp_path_factory, monkeypatch):
    folder = tmp_path_factory.mktemp("spektr-config")
    monkeypatch.setattr(config, "config_dir", lambda: folder)
    return folder
