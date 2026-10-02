"""A system that never answers must not pile up tasks, hang the doctor or go unexplained."""
from __future__ import annotations

import asyncio
import sys
import time

import pytest

from spektr_audio import doctor
from spektr_audio.platform import nowplaying


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.setattr(nowplaying, "_stuck", None)
    monkeypatch.setattr(nowplaying, "POLL_TIMEOUT_S", 0.2)
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(nowplaying, "available", lambda: True)


class Stuck:
    """A reader like the real one: asked, it never answers, and cancelling it changes nothing."""

    def __init__(self):
        self.calls = 0
        self.release = False

    async def __call__(self):
        self.calls += 1
        while not self.release:
            try:
                await asyncio.sleep(0.01)
            except asyncio.CancelledError:
                pass                        # the way a stuck system call takes a cancel
        return nowplaying.Track("Song", "Band")


def _run(coro, loop=None):
    loop = loop or asyncio.new_event_loop()
    return loop.run_until_complete(coro)


def test_a_stuck_ask_is_given_up_on_after_the_timeout(monkeypatch):
    reader = Stuck()
    monkeypatch.setattr(nowplaying, "_windows", reader)
    loop = asyncio.new_event_loop()
    t = time.monotonic()
    assert _run(nowplaying.current(), loop) is None
    assert time.monotonic() - t < 1.0, "wait_for would still be waiting for the cancel"
    assert nowplaying.stuck()
    reader.release = True
    _run(asyncio.sleep(0.1), loop)


def test_no_second_ask_starts_while_one_is_stuck(monkeypatch):
    reader = Stuck()
    monkeypatch.setattr(nowplaying, "_windows", reader)
    loop = asyncio.new_event_loop()

    async def many():
        out = []
        for _ in range(12):
            t = time.monotonic()
            out.append((await nowplaying.current(), time.monotonic() - t))
        return out

    got = _run(many(), loop)
    assert reader.calls == 1, "polling every second must not leave a task a second behind"
    assert all(track is None for track, _ in got)
    assert all(took < 0.05 for _, took in got[1:]), "after the first, it answers at once"
    reader.release = True
    _run(asyncio.sleep(0.1), loop)


def test_when_the_system_comes_back_polling_works_again(monkeypatch):
    reader = Stuck()
    monkeypatch.setattr(nowplaying, "_windows", reader)
    loop = asyncio.new_event_loop()
    assert _run(nowplaying.current(), loop) is None and nowplaying.stuck()
    reader.release = True
    _run(asyncio.sleep(0.1), loop)
    assert not nowplaying.stuck()

    async def fine():
        return nowplaying.Track("Back", "Again")

    monkeypatch.setattr(nowplaying, "_windows", fine)
    assert _run(nowplaying.current(), loop).title == "Back"


def test_a_stuck_ask_on_a_closed_loop_does_not_block_later_ones(monkeypatch):
    reader = Stuck()
    monkeypatch.setattr(nowplaying, "_windows", reader)
    loop = asyncio.new_event_loop()
    _run(nowplaying.current(), loop)
    reader.release = True
    _run(asyncio.sleep(0.1), loop)
    loop.close()
    assert not nowplaying.stuck()


def test_a_fast_reader_and_an_error_are_as_before(monkeypatch):
    async def fine():
        return nowplaying.Track("Song 2", "Blur")

    async def boom():
        raise OSError("no")

    monkeypatch.setattr(nowplaying, "_windows", fine)
    assert _run(nowplaying.current()).title == "Song 2"
    monkeypatch.setattr(nowplaying, "_windows", boom)
    assert _run(nowplaying.current()) is None and not nowplaying.stuck()


def test_an_unsupported_platform_asks_nothing(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    assert _run(nowplaying.current()) is None and not nowplaying.stuck()


# ── the probe, for the doctor ───────────────────────────────────────────────

def test_the_probe_gives_up_on_a_system_that_never_answers(monkeypatch):
    reader = Stuck()
    monkeypatch.setattr(nowplaying, "_windows", reader)
    t = time.monotonic()
    got = nowplaying.probe(timeout=0.3)
    assert got.state == "hung" and time.monotonic() - t < 1.5
    reader.release = True


def test_the_probe_reports_what_it_hears(monkeypatch):
    async def playing():
        return nowplaying.Track("Song 2", "Blur")

    async def silent():
        return None

    async def boom():
        raise RuntimeError("the broker said no")

    monkeypatch.setattr(nowplaying, "_windows", playing)
    got = nowplaying.probe()
    assert got.state == "ok" and got.track.title == "Song 2"
    monkeypatch.setattr(nowplaying, "_windows", silent)
    assert nowplaying.probe().state == "idle"
    monkeypatch.setattr(nowplaying, "_windows", boom)
    got = nowplaying.probe()
    assert got.state == "error" and "broker" in got.detail


def test_the_probe_says_missing_and_unsupported(monkeypatch):
    monkeypatch.setattr(nowplaying, "available", lambda: False)
    assert nowplaying.probe().state == "missing"
    monkeypatch.setattr(sys, "platform", "darwin")
    assert nowplaying.probe().state == "unsupported"


# ── the doctor ──────────────────────────────────────────────────────────────

def _check(monkeypatch, probe):
    monkeypatch.setattr(nowplaying, "probe", lambda *a, **k: probe)
    return doctor._now_playing()


def test_the_doctor_says_when_the_system_does_not_answer(monkeypatch):
    c = _check(monkeypatch, nowplaying.Probe("hung"))
    assert c.status == doctor.WARN and "does not answer" in c.value
    assert "Fix:" in c.advice and "restart" in c.advice.lower()


def test_the_doctor_is_happy_when_it_is_answered(monkeypatch):
    c = _check(monkeypatch, nowplaying.Probe("ok", nowplaying.Track("Song 2", "Blur")))
    assert c.status == doctor.OK and "Blur" in c.value and "Song 2" in c.value
    c = _check(monkeypatch, nowplaying.Probe("idle"))
    assert c.status == doctor.OK and "nothing is playing" in c.value


def test_the_doctor_keeps_its_old_words_for_a_system_without_it(monkeypatch):
    c = _check(monkeypatch, nowplaying.Probe("missing"))
    assert c.status == doctor.INFO and "Nothing to fix" in c.advice
    c = _check(monkeypatch, nowplaying.Probe("error", detail="OSError: no"))
    assert c.status == doctor.INFO and "OSError" in c.advice


def test_a_hung_system_is_a_problem_that_points_at_the_guide(monkeypatch):
    c = _check(monkeypatch, nowplaying.Probe("hung"))
    assert c in doctor.problems([c]) and doctor.link(c).endswith("#now-playing")


# ── the app says so once ────────────────────────────────────────────────────

def test_the_app_explains_a_stuck_system_once(monkeypatch, tmp_path):
    from spektr_audio import config
    from spektr_audio.app import Spektr

    async def nothing():
        return None

    monkeypatch.setattr(nowplaying, "current", nothing)
    monkeypatch.setattr(nowplaying, "stuck", lambda: True)
    shown = []

    async def run() -> None:
        app = Spektr(settings=config.Settings(fps=15), config_dir=tmp_path)
        app.notify = lambda msg, **k: shown.append((msg, k.get("title")))  # type: ignore[method-assign]
        async with app.run_test(size=(100, 30)):
            await app._poll_now_playing()
            await app._poll_now_playing()
            await app._poll_now_playing()

    asyncio.run(run())
    said = [m for m, title in shown if title == "song titles"]
    assert len(said) == 1 and "not answering" in said[0]


def test_the_app_stays_quiet_when_nothing_is_stuck(monkeypatch, tmp_path):
    from spektr_audio import config
    from spektr_audio.app import Spektr

    async def nothing():
        return None

    monkeypatch.setattr(nowplaying, "current", nothing)
    monkeypatch.setattr(nowplaying, "stuck", lambda: False)
    shown = []

    async def run() -> None:
        app = Spektr(settings=config.Settings(fps=15), config_dir=tmp_path)
        app.notify = lambda msg, **k: shown.append(k.get("title"))  # type: ignore[method-assign]
        async with app.run_test(size=(100, 30)):
            await app._poll_now_playing()

    asyncio.run(run())
    assert "song titles" not in shown
