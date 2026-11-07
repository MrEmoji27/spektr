"""A late terminal answer must not become key presses.

``termcaps`` asks the terminal two questions at start (``CSI 16 t`` for the cell
size, ``CSI c`` for DA1) and stops listening after 0.25 s. An answer that comes
later (SSH, a slow first start) used to go to Textual, which replays an unknown
escape sequence as key presses after its escape timeout, and those keys hit
spektr's bindings.
"""
from __future__ import annotations

import time

from textual import events
from textual._xterm_parser import XTermParser
from textual.messages import TerminalSupportsSynchronizedOutput

from spektr_audio import config
from spektr_audio.termcaps import TermCaps

_CELL = "\x1b[6;20;10t"  # height 20, width 10
_DA1 = "\x1b[?61;4;6;7c"
_SYNC = "\x1b[?2026;1$y"
_RESIZE = "\x1b[48;2;3;800;600t"


def _app(tmp_path):
    """A Spektr app: creating it installs the late-reply filter on the parser."""
    from spektr_audio.app import Spektr

    app = Spektr(settings=config.Settings(fps=15), config_dir=tmp_path)
    app.termcaps = TermCaps(cell_px=None, sixel=False)
    return app


def _keys(*parser_events):
    return [e for e in parser_events if isinstance(e, events.Key)]


def _feed(parser, *chunks, settle: bool = False):
    """Feed chunks, and (when settling) let the parser's escape timeout run out."""
    out = []
    for chunk in chunks:
        out.extend(parser.feed(chunk))
    if settle:
        time.sleep(0.15)
        out.extend(parser.tick())
    return out


def test_the_two_answers_give_no_keys(tmp_path):
    _app(tmp_path)
    for answer in (_CELL, _DA1):
        parser = XTermParser()
        assert _keys(*_feed(parser, answer, settle=True)) == []


def test_an_answer_split_across_two_feeds_gives_no_keys(tmp_path):
    _app(tmp_path)
    parser = XTermParser()
    assert _keys(*_feed(parser, "\x1b[6;20", ";10t", settle=True)) == []
    parser = XTermParser()
    assert _keys(*_feed(parser, "\x1b[?61;4", "c", settle=True)) == []


def test_an_answer_mixed_between_real_keys_gives_only_those_keys(tmp_path):
    _app(tmp_path)
    parser = XTermParser()
    keys = _keys(*_feed(parser, "a\x1b[6;20;10tb", settle=True))
    assert [k.character for k in keys] == ["a", "b"]
    parser = XTermParser()
    keys = _keys(*_feed(parser, "x\x1b[?61;4cy", settle=True))
    assert [k.character for k in keys] == ["x", "y"]


def test_the_sync_answer_and_an_arrow_key_still_come_through(tmp_path):
    _app(tmp_path)
    parser = XTermParser()
    out = _feed(parser, _SYNC)
    assert any(isinstance(e, TerminalSupportsSynchronizedOutput) for e in out)
    assert _keys(*out) == []
    parser = XTermParser()
    keys = _keys(*_feed(parser, "\x1b[A"))
    assert [k.key for k in keys] == ["up"]


def test_in_band_resize_mouse_and_paste_still_come_through(tmp_path):
    _app(tmp_path)
    parser = XTermParser()
    out = _feed(parser, _RESIZE)
    assert any(isinstance(e, events.Resize) for e in out), out
    parser = XTermParser()
    out = _feed(parser, "\x1b[<0;10;5M")
    assert any(isinstance(e, events.MouseDown) for e in out), out
    parser = XTermParser()
    out = _feed(parser, "\x1b[200~hello\x1b[201~")
    assert any(isinstance(e, events.Paste) and e.text == "hello" for e in out), out


def test_a_cell_size_answer_updates_termcaps_and_nothing_else(tmp_path):
    app = _app(tmp_path)
    parser = XTermParser()
    _feed(parser, _CELL, settle=True)
    assert app.termcaps.cell_px == (10, 20)
    assert app.termcaps.sixel is False
    parser = XTermParser()
    _feed(parser, _DA1, settle=True)
    assert app.termcaps.cell_px == (10, 20)
    assert app.termcaps.sixel is False, "a DA1 answer changes nothing else"


def test_an_out_of_range_cell_size_answer_updates_nothing(tmp_path):
    app = _app(tmp_path)
    parser = XTermParser()
    _feed(parser, "\x1b[6;1000;10t", settle=True)  # height over 400
    assert app.termcaps.cell_px is None
    parser = XTermParser()
    _feed(parser, "\x1b[6;20;1t", settle=True)  # width under 2
    assert app.termcaps.cell_px is None
    parser = XTermParser()
    _feed(parser, "\x1b[6;20;201t", settle=True)  # width over 200
    assert app.termcaps.cell_px is None
