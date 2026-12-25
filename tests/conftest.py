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

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from spektr_audio import config  # noqa: E402

# A test that turns the glow on must not leave a watcher process behind it (glow.py).
os.environ.setdefault("SPEKTR_NO_GLOW_WATCH", "1")


@pytest.fixture(autouse=True)
def _desktop_analyser_rate():
    """The Android bridge sets the analyser to its own hop when it builds an Engine; put it back."""
    from spektr_audio.audio import analysis, rates
    saved = (rates.HOP, analysis.HOP, analysis.ANALYSES_PER_SEC, sys.getswitchinterval())
    yield
    rates.HOP, analysis.HOP, analysis.ANALYSES_PER_SEC = saved[:3]
    sys.setswitchinterval(saved[3])


@pytest.fixture(autouse=True)
def _plugged_in(monkeypatch):
    """Tests see a machine on the charger. The real reading made the pacing tests fail on battery
    (eco went to 30 fps). A test about power sets its own."""
    from spektr_audio.platform import power as power_probe
    monkeypatch.setattr(power_probe, "power", lambda: power_probe.Power(False, 100, False))


@pytest.fixture(autouse=True)
def _no_terminal_around(monkeypatch):
    """Tests see no terminal, whichever one they are started from. Inside Windows Terminal its own
    paths switched on (double-size rows, the last row in pixels) and 118 tests failed there and
    nowhere else. A test about a terminal sets its variables itself."""
    from spektr_audio import termenv
    for name in ("WT_SESSION", "WT_PROFILE_ID", "TERM_PROGRAM", "LC_TERMINAL", "KITTY_WINDOW_ID",
                 "ALACRITTY_WINDOW_ID", "WEZTERM_PANE", "GHOSTTY_RESOURCES_DIR", "KONSOLE_VERSION",
                 "ConEmuANSI", "VTE_VERSION", "TERMINAL_EMULATOR", "TMUX", "STY", "ZELLIJ",
                 "SSH_CONNECTION", "SSH_TTY", "SSH_CLIENT"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(termenv, "_process", lambda: (None, ()))
    monkeypatch.setattr(termenv, "_memo", {})


@pytest.fixture(autouse=True)
def _isolated_config_dir(tmp_path_factory, monkeypatch):
    folder = tmp_path_factory.mktemp("spektr-config")
    monkeypatch.setattr(config, "config_dir", lambda: folder)
    yield folder
    # The user's own fonts are looked up once and kept: a test that dropped some in must not leave
    # them listed for the next test's (empty) folder.
    from spektr_audio import ownfonts
    ownfonts._seen = ((), ())
    ownfonts._preview = None


@pytest.fixture(autouse=True)
def _no_google_fonts(monkeypatch):
    """No test reaches Google Fonts: a test that wants a download fakes ``googlefonts._get``."""
    from spektr_audio import googlefonts

    def offline(url, limit):
        raise googlefonts.FetchError("offline in tests")

    monkeypatch.setattr(googlefonts, "_get", offline)


@pytest.hookimpl(trylast=True)
def pytest_configure(config):
    """pytest turns faulthandler on; on Windows that hooks every SEH exception, the ones a library
    raises and handles itself too, and the audio capture's COM raises some (RPC_E_WRONG_THREAD).
    Dumping the stacks for one faulted and killed the whole run (2026-11-07), as it killed spektr:
    spektr_audio/crash.py says more. Off there, as in the app."""
    import faulthandler
    import os

    if os.name == "nt":
        faulthandler.disable()


@pytest.fixture(autouse=True)
def _no_real_media_session(monkeypatch, request):
    """No test asks the real system what is playing. Every app a test starts polls now-playing,
    and on Windows that is the shell's media session manager: the one behind the volume overlay
    and the media keys. On 2026-12-09, after three full runs and some probes, it stopped answering
    and the user's overlay and keys went dead. Not proven to be us; never us again. A test that
    wants a reader sets ``nowplaying._windows`` / ``_linux`` itself, over this."""
    from spektr_audio.platform import nowplaying

    if request.module.__name__.endswith("test_nowplaying"):
        return                  # it tests the readers themselves, on fake system objects

    async def nothing():
        return None

    monkeypatch.setattr(nowplaying, "_windows", nothing, raising=False)
    monkeypatch.setattr(nowplaying, "_linux", nothing, raising=False)
