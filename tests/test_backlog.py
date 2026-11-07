"""Text frames wait when the terminal is behind.

Pixel (sixel) frames already skip a tick while Textual's writer queue is backed
up. Text frames written directly did not: at unlimited fps on a slow terminal
the queue grew without end, and lag with it.
"""
from __future__ import annotations

import asyncio
from types import SimpleNamespace

from spektr_audio import config
from spektr_audio.ui import widget as W


class _Queue:
    """A writer queue whose size a test can set."""

    def __init__(self, n: int):
        self._n = n

    def qsize(self) -> int:
        return self._n


def _text_app(tmp_path):
    """A real app and widget, in text mode (the default), like ``test_sixel._sixel_app``."""
    from spektr_audio.app import Spektr

    app = Spektr(settings=config.Settings(fps=15, mode="Scatter"), config_dir=tmp_path)
    app.action_show_status = lambda: None
    return app


def _paint_with_queue(viz, sent, queued: int) -> None:
    """One direct paint, by hand, with the writer queue holding ``queued`` writes."""
    if viz._timer is not None:
        viz._timer.stop()
    viz._painting_directly = lambda: True
    viz._dissolve_from = None
    driver = viz.app._driver
    driver._writer_thread = SimpleNamespace(_queue=_Queue(queued))
    real_write = driver.write
    driver.write = lambda data: (sent.append(data), real_write(data))[1]
    try:
        viz._dt = 0.016
        viz._dt_owed = 0.0
        viz._screen.forget()  # the last timer frame is on screen; without this the diff is empty
        viz._paint()
    finally:
        driver.write = real_write


def test_terminal_busy_takes_its_limit(tmp_path):
    seen = {}

    async def run() -> None:
        app = _text_app(tmp_path)
        async with app.run_test(size=(60, 20)) as pilot:
            await pilot.pause(0.3)
            viz = app.viz
            driver = viz.app._driver
            for queued in (0, 2, 3, 5):
                driver._writer_thread = SimpleNamespace(_queue=_Queue(queued))
                seen[queued] = (
                    viz._terminal_busy(W.TEXT_BACKLOG),
                    viz._terminal_busy(W.SIXEL_BACKLOG),
                )

    asyncio.run(run())
    assert W.TEXT_BACKLOG == 2
    assert seen[0] == (False, False)
    assert seen[2] == (False, True)
    assert seen[3] == (True, True)
    assert seen[5] == (True, True)


def test_text_frames_wait_when_the_terminal_is_behind(tmp_path):
    seen = {}

    async def run() -> None:
        app = _text_app(tmp_path)
        async with app.run_test(size=(60, 20)) as pilot:
            await pilot.pause(0.3)
            viz = app.viz
            sent: list[str] = []
            _paint_with_queue(viz, sent, 5)
            seen["backed_up"] = (list(sent), viz._dt_owed)
            sent = []
            _paint_with_queue(viz, sent, 0)
            seen["caught_up"] = "".join(sent)

    asyncio.run(run())
    sent, owed = seen["backed_up"]
    assert sent == [], "a backed-up terminal gets no text frame"
    assert owed == 0.016, "the skipped tick hands its time on, like the sixel branch"
    assert seen["caught_up"], "a caught-up terminal gets a text frame"


def test_a_text_mode_with_pixels_on_waits_too(tmp_path):
    """Pixels asked for, but the mode draws text (Bars): the guard is not only for pixels off."""
    seen = {}

    async def run() -> None:
        app = _text_app(tmp_path)
        async with app.run_test(size=(60, 20)) as pilot:
            await pilot.pause(0.3)
            viz = app.viz
            viz._sixel_wanted = lambda: True
            sent: list[str] = []
            _paint_with_queue(viz, sent, 5)
            seen["sent"] = list(sent)

    asyncio.run(run())
    assert seen["sent"] == []


def test_through_textual_no_refresh_onto_a_backlog(tmp_path):
    seen = {}

    async def run() -> None:
        app = _text_app(tmp_path)
        async with app.run_test(size=(60, 20)) as pilot:
            await pilot.pause(0.3)
            viz = app.viz
            if viz._timer is not None:
                viz._timer.stop()
            viz._painting_directly = lambda: False
            viz._direct = False
            calls = []
            viz.refresh = lambda *a, **k: calls.append(1)
            viz.app._driver._writer_thread = SimpleNamespace(_queue=_Queue(5))
            viz._dt = 0.016
            viz._paint()
            seen["busy"] = len(calls)
            viz.app._driver._writer_thread = SimpleNamespace(_queue=_Queue(0))
            viz._paint()
            seen["free"] = len(calls)

    asyncio.run(run())
    assert seen["busy"] == 0 and seen["free"] == 1
