"""termguard.py: a terminal left in app modes by a hard death is given back by the watcher."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from spektr_audio import glow, termguard  # noqa: E402


def _held(tmp_path, **extra):
    data = {"pid": 4242, "console": [1, 2], "in": 0x1E7, "out": 7} | extra
    (tmp_path / termguard.NAME).write_text(json.dumps(data), encoding="utf-8")
    return data


def test_reset_turns_off_every_mode_textual_and_spektr_turn_on():
    for code in ("?2026l", "<u", "?1004l", "?2004l", "?1000l", "?1003l", "?1006l", "?1049l", "?25h"):
        assert "\x1b[" + code in termguard.RESET
    # Held frames end first, so the rest is seen; the cursor comes back after the main screen.
    assert termguard.RESET.startswith("\x1b[?2026l")
    assert termguard.RESET.endswith("\x1b[?1049l\x1b[?25h")


def test_save_writes_this_spektr_and_done_takes_it_out(tmp_path, monkeypatch):
    monkeypatch.setattr(termguard, "snapshot", lambda: {"tty": "/dev/pts/9", "termios": [1]})
    assert termguard.save(tmp_path)
    held = json.loads((tmp_path / termguard.NAME).read_text(encoding="utf-8"))
    assert held["pid"] == os.getpid() and held["tty"] == "/dev/pts/9"
    termguard.done(tmp_path)
    assert not (tmp_path / termguard.NAME).exists()


def test_not_on_a_terminal_nothing_is_saved(tmp_path, monkeypatch):
    monkeypatch.setattr(termguard, "snapshot", lambda: None)
    assert not termguard.save(tmp_path)
    assert not (tmp_path / termguard.NAME).exists()


def test_done_leaves_another_spektrs_file(tmp_path):
    _held(tmp_path)
    termguard.done(tmp_path)
    assert (tmp_path / termguard.NAME).exists()


def test_after_a_clean_exit_the_watcher_does_nothing(tmp_path, monkeypatch):
    called = []
    monkeypatch.setattr(termguard, "_restore_windows", lambda h: called.append(h) or True)
    assert termguard.after(4242, tmp_path) is False           # no file: done() ran
    assert called == []


def test_after_a_hard_death_the_watcher_restores_once(tmp_path, monkeypatch):
    called = []
    monkeypatch.setattr(termguard, "_restore_windows", lambda h: called.append(h) or True)
    monkeypatch.setattr(termguard, "_restore_posix", lambda h: called.append(h) or True)
    held = _held(tmp_path)
    assert termguard.after(4242, tmp_path) is True
    assert called == [held]
    assert not (tmp_path / termguard.NAME).exists()
    assert termguard.after(4242, tmp_path) is False            # once
    assert len(called) == 1


def test_a_watcher_never_touches_a_newer_spektrs_terminal(tmp_path, monkeypatch):
    called = []
    monkeypatch.setattr(termguard, "_restore_windows", lambda h: called.append(h) or True)
    _held(tmp_path, pid=5555)
    assert termguard.after(4242, tmp_path) is False
    assert called == [] and (tmp_path / termguard.NAME).exists()


def test_posix_file_goes_to_the_posix_restorer(tmp_path, monkeypatch):
    called = []
    monkeypatch.setattr(termguard, "_restore_posix", lambda h: called.append("posix") or True)
    monkeypatch.setattr(termguard, "_restore_windows", lambda h: called.append("win") or True)
    (tmp_path / termguard.NAME).write_text(json.dumps({"pid": 7, "tty": "/dev/x", "termios": []}),
                                           encoding="utf-8")
    assert termguard.after(7, tmp_path)
    assert called == ["posix"]


def test_a_restorer_that_fails_never_raises(tmp_path, monkeypatch):
    def boom(h):
        raise OSError("console gone")

    monkeypatch.setattr(termguard, "_restore_windows", boom)
    _held(tmp_path)
    assert termguard.after(4242, tmp_path) is False


def test_the_glow_watcher_gives_the_terminal_back_too(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(termguard, "after", lambda pid, cfg: seen.append((pid, cfg)) or True)
    dead = subprocess.Popen([sys.executable, "-c", "pass"])
    dead.wait()
    assert glow.watch(dead.pid, tmp_path) == 0
    assert seen == [(dead.pid, tmp_path)]


@pytest.mark.skipif(sys.platform == "win32", reason="a pty is POSIX")
def test_posix_restore_puts_termios_back_and_writes_reset():
    import pty
    import termios

    master, slave = pty.openpty()
    try:
        before = termios.tcgetattr(slave)
        raw = list(before)
        raw[3] &= ~(termios.ICANON | termios.ECHO)
        termios.tcsetattr(slave, termios.TCSANOW, raw)
        cc = [c[0] if isinstance(c, bytes) else int(c) for c in before[6]]
        held = {"tty": os.ttyname(slave), "termios": before[:6] + [cc]}
        assert termguard._restore_posix(held)
        assert termios.tcgetattr(slave)[3] & termios.ECHO
        assert termguard.RESET.encode() in os.read(master, 4096)
    finally:
        os.close(master)
        os.close(slave)


def test_reset_terminal_flag_writes_the_reset():
    done = subprocess.run([sys.executable, "-m", "spektr_audio", "--reset-terminal"],
                          capture_output=True, timeout=60)
    assert done.returncode == 0
    assert termguard.RESET.encode() in done.stdout
