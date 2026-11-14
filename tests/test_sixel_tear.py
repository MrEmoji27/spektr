"""Pixels under a moving banner: nothing blanks the picture between two images (2026-11-14)."""
from __future__ import annotations

import re

from rich.console import Console
from rich.segment import Segment
from rich.style import Style
from test_sixel import _paint, _sixel_app
from textual._compositor import ChopsUpdate
from textual.strip import Strip

ERASE = re.compile(r"\x1b\[\d+X")


def _plain(data: str) -> list[tuple[int, int, str]]:
    """(row, column, text) for every cursor move in a rendered update, 0-based."""
    out = []
    for m in re.finditer(r"\x1b\[(\d+);(\d+)H((?:(?!\x1b\[\d+;\d+H).)*)", data, re.S):
        text = re.sub(r"\x1b\[[0-9;]*m", "", m.group(3)).replace("\n", "")
        out.append((int(m.group(1)) - 1, int(m.group(2)) - 1, text))
    return out


def _update(spans):
    red = Style(color="red")
    chops = [{0: Strip([Segment("abcdefghij", red)], 10), 10: Strip([Segment("XYZ", red)], 3)}]
    return ChopsUpdate(chops, spans, [[10, 13]])


def test_a_partial_repaint_starts_at_the_span_not_at_the_chops_left_edge():
    """Textual's own render wrote 'abcdefghij' from column 0 for a span starting at 8."""
    import spektr_audio.ui.app  # noqa: F401 — installs the cut render

    console = Console(color_system="truecolor", force_terminal=True)
    assert _plain(_update([(0, 8, 12)]).render_segments(console)) == [(0, 8, "ij"), (0, 10, "XY")]
    assert _plain(_update([(0, 0, 13)]).render_segments(console)) == [(0, 0, "abcdefghij"), (0, 10, "XYZ")]
    assert _plain(_update([(0, 3, 5)]).render_segments(console)) == [(0, 3, "de")]
    assert _plain(_update([(0, 10, 13)]).render_segments(console)) == [(0, 10, "XYZ")]


def _two_paints(tmp_path, monkeypatch, wt: bool):
    import asyncio

    if wt:
        monkeypatch.setenv("WT_SESSION", "x")
    else:
        monkeypatch.delenv("WT_SESSION", raising=False)
        monkeypatch.delenv("TERM_PROGRAM", raising=False)
        monkeypatch.delenv("GHOSTTY_RESOURCES_DIR", raising=False)
    seen = {}

    async def run() -> None:
        app = _sixel_app(tmp_path, "Scatter")
        async with app.run_test(size=(60, 20)) as pilot:
            await pilot.pause(0.3)
            viz = app.viz
            viz._timer.stop()
            viz._dissolve_from = None
            viz._sixel_up = False                      # text was up: the first image goes over it
            for name in ("first", "second"):
                sent = []
                _paint(viz, sent)
                seen[name] = "".join(sent)

    asyncio.run(run())
    return seen


def test_windows_terminal_gets_the_cells_blanked_once_not_before_every_image(tmp_path, monkeypatch):
    seen = _two_paints(tmp_path, monkeypatch, wt=True)
    assert "\x1bP0;0;0q" in seen["first"] and "\x1bP0;0;0q" in seen["second"]
    assert ERASE.search(seen["first"]), "over text: blanked first"
    assert not ERASE.search(seen["second"]), "image over image: no blank the terminal could show"


def test_other_terminals_keep_the_blank_before_every_image(tmp_path, monkeypatch):
    seen = _two_paints(tmp_path, monkeypatch, wt=False)
    assert ERASE.search(seen["first"]) and ERASE.search(seen["second"])
