"""Pixels by kitty's graphics protocol: the same dots as sixel, sent so nothing blinks or is left behind."""
from __future__ import annotations

import asyncio
import base64
import os
import re
import zlib

import numpy as np
import pytest

from spektr_audio import config, termcaps
from spektr_audio.render import kitty, sixel
from spektr_audio.termcaps import TermCaps

HEXES = ["#ff0000", "#00ff00", "#0000ff"]
COMMAND = re.compile(r"\x1b_G([^;\x1b]*)(?:;([^\x1b]*))?\x1b\\")


def _frame(rows=6, cols=9, seed=3):
    rng = np.random.default_rng(seed)
    codes = np.where(rng.random((rows, cols)) < 0.7, 0x2800 + rng.integers(0, 256, (rows, cols)), 32)
    return codes.astype(np.int32), rng.integers(0, 3, (rows, cols)).astype(np.int32)


def _sixel_pixels(picture: str, h: int, w: int) -> np.ndarray:
    """A sixel picture as register numbers."""
    body = re.sub(r'^.*?"1;1;\d+;\d+(#\d+;2;\d+;\d+;\d+)*', "", picture[:-2], flags=re.S)
    out, x, band, reg = np.zeros((h + 6, w), dtype=int), 0, 0, 0
    for run, char, colour, move in re.findall(r"!(\d+)([?-~])|#(\d+)|([$\-?-~])", body):
        if colour:
            reg = int(colour)
            continue
        if move in ("$", "-"):
            x, band = 0, band + (move == "-")
            continue
        n, bits = (int(run), ord(char) - 63) if run else (1, ord(move) - 63)
        for k in range(6):
            if bits >> k & 1:
                out[band * 6 + k, x:x + n] = reg
        x += n
    return out[:h]


@pytest.mark.parametrize("scale", [1, 2])
@pytest.mark.parametrize("cell", [(10, 20), (9, 19), (8, 16)])
def test_the_pixels_are_sixels_pixels(scale, cell):
    codes, cidx = _frame(6 * scale, 9 * scale)
    table = kitty.colours(HEXES, "#102030")
    img = kitty.raster(codes, cidx, cell, table, scale)
    assert img.shape == (6 * cell[1], 9 * cell[0])
    regs = _sixel_pixels(sixel.image(codes, cidx, cell, sixel.registers(HEXES, "#102030"), scale), *img.shape)
    assert (img == np.roll(table, 1)[regs]).all()


def test_a_panels_cells_are_see_through_and_text_is_refused():
    codes, cidx = _frame()
    skip = np.zeros(codes.shape, dtype=bool)
    skip[1:3, 4:] = True
    img = kitty.raster(codes, cidx, (10, 20), kitty.colours(HEXES, "#000000"), 1, skip)
    assert not img[20:60, 40:].any() and (img[:20] >> 24 == 255).all() and (img[20:60, :40] >> 24 == 255).all()
    codes[0, 0] = ord("A")
    assert kitty.raster(codes, cidx, (10, 20), kitty.colours(HEXES, "#000000")) is None


def test_by_text_the_picture_survives_in_small_pieces():
    img = np.random.default_rng(1).integers(0, 2 ** 32, (40, 90), dtype="<u4")
    found = COMMAND.findall(kitty.Pictures(False).show(img, 9, 2, 0.0))
    pieces, gone = found[:-1], found[-1]
    assert len(pieces) > 1 and all(len(p) <= 4096 and len(p) % 4 == 0 for _c, p in pieces)
    assert [c[-3:] for c, _p in pieces] == ["m=1"] * (len(pieces) - 1) + ["m=0"]
    assert zlib.decompress(base64.b64decode("".join(p for _c, p in pieces))) == img.tobytes()
    assert "s=90,v=40" in pieces[0][0] and "C=1" in pieces[0][0] and gone[0].startswith("a=d,d=I")


def test_the_new_picture_is_up_before_the_old_one_goes():
    pics, img = kitty.Pictures(False), np.zeros((2, 2), dtype="<u4")
    for new, old in ((7301, 7302), (7302, 7301), (7301, 7302)):
        found = COMMAND.findall(pics.show(img, 1, 1, 0.0))
        assert f"i={new}," in found[0][0] and f"i={old}," in found[-1][0]
    assert pics.drop().count("a=d") == 2 and pics.drop() == ""


def test_by_memory_waits_for_the_terminal_but_not_for_ever(tmp_path):
    pics, img = kitty.Pictures(True, tmp_path), np.arange(6, dtype="<u4").reshape(2, 3)
    first = COMMAND.findall(pics.show(img, 1, 1, 10.0))[0]
    name = base64.b64decode(first[1]).decode()
    assert "t=s,S=24" in first[0] and (tmp_path / name[1:]).read_bytes() == img.tobytes()
    assert not pics.behind(10.0)
    pics.show(img, 1, 1, 10.1)
    assert pics.behind(10.2), "two not picked up: wait"
    (tmp_path / name[1:]).unlink()                          # the terminal read one
    assert not pics.behind(10.2)
    pics.show(img, 1, 1, 10.3)
    assert pics.behind(10.4) and not pics.behind(11.2), "a terminal that never reads is not waited for"
    assert not list(tmp_path.iterdir())


def test_a_full_memory_falls_back_to_text(tmp_path):
    out = kitty.Pictures(True, tmp_path / "missing").show(np.zeros((2, 2), dtype="<u4"), 1, 1, 0.0)
    assert "t=d" in out and "t=s" not in out


def test_pictures_of_a_killed_spektr_are_swept(tmp_path, monkeypatch):
    def alive(pid, _sig):
        if pid != 5:
            raise ProcessLookupError
    monkeypatch.setattr(kitty.os, "kill", alive)
    for name in ("spektr-4-1", "spektr-5-1", "other-4-1"):
        (tmp_path / name).write_bytes(b"x")
    kitty.Pictures(True, tmp_path)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["other-4-1", "spektr-5-1"]


def test_the_answers_are_read():
    cell, da1 = "\x1b[6;20;10t", "\x1b[?62;52;c"
    assert termcaps.parse(cell + da1).kitty is None
    assert termcaps.parse("\x1b_Gi=31;OK\x1b\\\x1b_Gi=32;ENOENT:no\x1b\\" + cell + da1).kitty == "text"
    got = termcaps.parse("\x1b_Gi=31;OK\x1b\\\x1b_Gi=32;OK\x1b\\" + cell + da1)
    assert got.kitty == "memory" and got.cell_px == (10, 20) and not got.sixel


@pytest.mark.skipif(os.name == "nt", reason="never asked on Windows")
def test_only_terminals_known_to_draw_them_are_asked():
    ask = termcaps._asks_kitty
    assert ask({"TERM": "xterm-kitty"}) and ask({"TERM": "xterm-ghostty"}) and ask({"TERM_PROGRAM": "WezTerm"})
    assert not ask({"TERM": "xterm-256color"}) and not ask({"TERM": "xterm-kitty", "TMUX": "1"})


def test_the_app_draws_drops_and_covers_the_picture(tmp_path, monkeypatch):
    from spektr_audio.ui.app import Spektr

    for var in ("TMUX", "STY", "ZELLIJ"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("TERM", "xterm-kitty")
    seen: dict = {}

    async def run() -> None:
        app = Spektr(settings=config.Settings(fps=30, pixels="kitty", mode="Scatter", splash=False), config_dir=tmp_path)
        app.termcaps = TermCaps((10, 20), False, "text")
        async with app.run_test(size=(60, 20)) as pilot:
            await pilot.pause(0.3)
            out: list[str] = []
            real = app._driver.write
            monkeypatch.setattr(app._driver, "write", lambda data: (out.append(data), real(data))[1])
            app.viz._painting_directly = lambda: True
            app.viz._sixel_t = -1.0
            app.viz._paint()
            seen["drawn"], seen["up"] = "".join(out), app.viz._kitty.up
            out.clear()
            app.viz.set_pixels("text")
            seen["dropped"] = "".join(out)
            app.viz._paint()
            seen["after"], seen["still"] = "".join(out), app.viz._kitty.up

    asyncio.run(run())
    assert "a=T" in seen["drawn"] and seen["up"] and "\x1bP" not in seen["drawn"]
    assert seen["dropped"].count("a=d") == 2 and not seen["still"] and "a=T" not in seen["after"]
