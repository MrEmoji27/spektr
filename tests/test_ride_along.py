"""One write: when Textual paints over the picture, the picture's cells go back inside that write."""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_sixel import _paint, _sixel_app  # noqa: E402

from spektr_audio import config  # noqa: E402


class _Update:
    """What Textual's partial repaint looks like to the visualiser: spans, and chops that are not None."""

    def __init__(self, spans):
        self.spans = spans
        self.chops = [{}]


def _text_app(tmp_path, mode):
    from spektr_audio.app import Spektr

    app = Spektr(settings=config.Settings(fps=15, mode=mode), config_dir=tmp_path)
    app.action_show_status = lambda: None
    return app


def _ride(viz, update):
    sent = []
    driver = viz.app._driver
    real = driver.write
    driver.write = lambda data: (sent.append(data), real(data))[1]
    try:
        viz.ride_along(update)
    finally:
        driver.write = real
    return sent


def _run(app, body):
    async def run() -> None:
        async with app.run_test(size=(60, 20)) as pilot:
            await pilot.pause(0.3)
            viz = app.viz
            viz._timer.stop()
            viz._dissolve_from = None
            body(app, viz)

    asyncio.run(run())


def test_text_cells_textual_painted_go_back_bare_and_only_those(tmp_path):
    seen = {}

    def body(app, viz):
        _paint(viz, [])
        region = viz._direct_region()
        y = region.y + 3
        seen["sent"] = _ride(viz, _Update([(y, region.x + 10, region.x + 19)]))
        seen["move"] = f"\x1b[{y + 1};{region.x + 10 + 1}H"
        seen["again"] = _ride(viz, None)
        seen["width"] = region.width

    _run(_text_app(tmp_path, "Plasma"), body)
    assert len(seen["sent"]) == 1, "the cells did not go back in one write"
    data = seen["sent"][0]
    assert "?2026" not in data, "a marker of our own would end Textual's frame early"
    assert data.startswith(seen["move"]), "it did not start at the span"
    assert sum(not c.isascii() for c in data) <= 10, "more than the ten cells of the span were drawn"
    assert len(seen["again"]) == 1 and len(seen["again"][0]) > len(data) * 5, \
        "a full repaint by Textual did not bring the whole picture back"


def test_pixel_rows_textual_painted_go_back_as_one_image_of_those_rows(tmp_path):
    seen = {}

    def body(app, viz):
        _paint(viz, [])
        assert viz._sixel_up
        region = viz._direct_region()
        viz._sixel_t = 123.0
        y = region.y + 4
        seen["sent"] = _ride(viz, _Update([(y, region.x + 5, region.x + 9), (y + 1, region.x + 5, region.x + 9)]))
        seen["move"] = f"\x1b[{y + 1};{region.x + 1}H"
        seen["t"] = viz._sixel_t
        full = []
        _paint(viz, full)
        seen["full"] = "".join(full)

    _run(_sixel_app(tmp_path, "Scatter"), body)
    assert len(seen["sent"]) == 1
    data = seen["sent"][0]
    assert "?2026" not in data
    assert data.count("\x1bP") == 1 and seen["move"] + "\x1bP" in data, "not one image, at the first painted row"
    assert '"1;1;600;40' in data, "the image is not two rows of 20 pixels"
    assert len(data) < len(seen["full"]), "the whole picture was sent for two rows"
    assert seen["t"] == 123.0, "the repair moved the pixel clock"


def test_a_paint_outside_the_picture_sends_nothing(tmp_path):
    seen = {}

    def body(app, viz):
        _paint(viz, [])
        region = viz._direct_region()
        seen["sent"] = _ride(viz, _Update([(region.y + region.height + 3, 0, 10)]))

    _run(_text_app(tmp_path, "Plasma"), body)
    assert seen["sent"] == []


def test_the_picture_goes_in_before_textuals_end_marker(tmp_path):
    from textual._ansi_sequences import SYNC_END

    seen = {}

    def body(app, viz):
        _paint(viz, [])
        region = viz._direct_region()
        app._sync_available = True
        sent = []
        real = app._driver.write
        app._driver.write = lambda data: (sent.append(data), real(data))[1]
        try:
            app._riding = (_Update([(region.y + 2, region.x, region.x + 5)]),)
            app._end_update()
        finally:
            app._driver.write = real
        seen["sent"] = sent

    _run(_text_app(tmp_path, "Plasma"), body)
    assert len(seen["sent"]) == 2 and seen["sent"][-1] == SYNC_END and seen["sent"][0] != SYNC_END
