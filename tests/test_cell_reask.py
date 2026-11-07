"""After a resize spektr asks the cell size again: a zoom changes it, and pixels are cut to it."""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from spektr_audio.termcaps import TermCaps  # noqa: E402
from spektr_audio.ui import app as app_mod  # noqa: E402

Spektr = app_mod.Spektr


class Driver:
    is_inline = False
    is_headless = False

    def __init__(self):
        self.sent = []

    def write(self, text):
        self.sent.append(text)

    def flush(self):
        pass


class Timer:
    def __init__(self, delay, callback):
        self.delay, self.callback, self.stopped = delay, callback, False

    def stop(self):
        self.stopped = True


def _stub(cell_px=(10, 20)):
    stub = SimpleNamespace(termcaps=TermCaps(cell_px, True), _driver=Driver(), timers=[])

    def set_timer(delay, callback):
        stub.timers.append(Timer(delay, callback))
        return stub.timers[-1]

    stub.set_timer = set_timer
    stub._ask_cell_size = lambda: Spektr._ask_cell_size(stub)
    return stub


def test_a_resize_asks_the_cell_size_once_it_settles():
    stub = _stub()
    for _ in range(5):                                   # a drag: many resizes
        Spektr.on_resize(stub, None)
    live = [t for t in stub.timers if not t.stopped]
    assert len(live) == 1 and live[0].delay == app_mod.CELL_ASK_S
    live[0].callback()
    assert stub._driver.sent == ["\x1b[16t"]


def test_a_terminal_that_never_said_its_cell_size_is_not_asked_again():
    stub = _stub(cell_px=None)
    Spektr._ask_cell_size(stub)
    assert stub._driver.sent == []


def test_headless_is_not_asked():
    stub = _stub()
    stub._driver.is_headless = True
    Spektr._ask_cell_size(stub)
    assert stub._driver.sent == []
