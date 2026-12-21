"""Pixels: the dot modes as sixel images, and everything else left to the text writer."""
from __future__ import annotations

import re

import numpy as np
import pytest

from spektr_audio import config
from spektr_audio import modes as M
from spektr_audio.modes import Ctx
from spektr_audio.palette import BUILTIN, Palette
from spektr_audio.render import sixel, textraster
from spektr_audio.ui.widget import FINE_MODES

PAL = Palette(BUILTIN["gruvbox"])
REGS = sixel.registers(PAL.hexes, "#101010")


def _frame(name, w=40, h=12, k=3):
    a = np.sin(np.linspace(0, 40, 512) + k) * 0.6
    b = np.abs(np.sin(np.linspace(0, 3, 32) + k)) * 0.8
    ctx = Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=a,
              stereo=np.stack((a, np.roll(a, 9)), axis=1), frame=k, t=k / 60, dt=1 / 60, energy=0.5,
              silent=False, palette=PAL, state={})
    return M.get(name).fn(ctx)[:2]


def _decode_size(data: str):
    m = re.match(r'\x1bP0;0;0q"1;1;(\d+);(\d+)', data)
    return (int(m.group(1)), int(m.group(2))) if m else None


def _decode(data: str) -> np.ndarray:
    """The register of every pixel of a sixel image (0 where nothing was drawn): a plain reading of
    the format, to hold the encoder to."""
    w, h = _decode_size(data)
    img = np.zeros((h, w), dtype=np.int64)
    body = data[data.index(REGS) + len(REGS):]
    assert body.endswith("\x1b\\")
    body = body[:-2]
    assert re.fullmatch(r"[#0-9!$\-?-~]*", body), "only sixel characters in the image body"
    i, x, band, colour = 0, 0, 0, 0
    while i < len(body):
        c = body[i]
        if c == "#":
            m = re.match(r"#(\d+)", body[i:])
            colour, i = int(m.group(1)), i + len(m.group(0))
            continue
        if c == "$":
            x, i = 0, i + 1
            continue
        if c == "-":
            x, band, i = 0, band + 1, i + 1
            continue
        n = 1
        if c == "!":
            m = re.match(r"!(\d+)", body[i:])
            n, i = int(m.group(1)), i + len(m.group(0))
            c = body[i]
        v = ord(c) - 63
        for k in range(6):
            if v >> k & 1:
                assert band * 6 + k < h and x + n <= w, "drawn outside the image"
                img[band * 6 + k, x:x + n] = colour
        x, i = x + n, i + 1
    assert band == (h + 5) // 6, "one '-' per band"
    return img


def _reference(codes, cidx, cell, scale=1) -> np.ndarray:
    """The picture painted the slow way: every lit dot a block of pixels at its slot."""
    rows, cols = codes.shape
    cw, ch = cell
    img = np.zeros((rows * ch // scale, cols * cw // scale), dtype=np.int64)
    y0, y1 = sixel._spans(rows * 4, ch, 4 * scale)
    x0, x1 = sixel._spans(cols * 2, cw, 2 * scale)
    dots = ((0, 0), (1, 0), (2, 0), (0, 1), (1, 1), (2, 1), (3, 0), (3, 1))
    for r in range(rows):
        for c in range(cols):
            v = int(codes[r, c]) - 0x2800
            if not 0 < v < 256:
                continue
            for k, (dy, dx) in enumerate(dots):
                if v >> k & 1:
                    yy, xx = r * 4 + dy, c * 2 + dx
                    img[y0[yy]:y1[yy], x0[xx]:x1[xx]] = int(cidx[r, c]) + 1
    return img


@pytest.mark.parametrize("cell", [(10, 20), (9, 19), (11, 23), (8, 16), (7, 15), (20, 40)])
@pytest.mark.parametrize("scale", [1, 2])
@pytest.mark.parametrize("name", ["Scatter", "Gonio", "Flame", "Dither Storm"])
def test_the_image_is_the_dots_pixel_for_pixel(name, scale, cell):
    codes, cidx = _frame(name, w=40 * scale, h=12 * scale)
    data = sixel.image(codes, cidx, cell, REGS, scale)
    assert data is not None and data.startswith("\x1bP0;0;0q") and data.endswith("\x1b\\")
    assert _decode_size(data) == (40 * cell[0], 12 * cell[1])
    want = _reference(codes, cidx, cell, scale)
    assert want.any()
    assert (_decode(data) == want).all()


def test_long_runs_and_many_colours_survive():
    """A full row of one colour (runs past 1000 pixels) and a ramp across it (a colour a column)."""
    codes = np.full((4, 300), 0x28FF, dtype=np.int32)
    cidx = np.zeros((4, 300), dtype=np.int32)
    cidx[2:] = (np.arange(300) * 63 // 299)[None, :]
    data = sixel.image(codes, cidx, (10, 20), REGS)
    assert (_decode(data) == _reference(codes, cidx, (10, 20))).all()
    data = sixel.image(codes, cidx, (5, 10), REGS)          # no gaps: one run across the row
    assert re.search(r"!1500", data)
    assert (_decode(data) == _reference(codes, cidx, (5, 10))).all()


def test_text_and_block_frames_stay_text():
    for name in ("Bars", "Readout", "VU"):
        codes, cidx = _frame(name)
        assert sixel.image(codes, cidx, (10, 20), REGS) is None, name
        assert not sixel.is_dots(codes), name


def test_an_empty_frame_is_all_background():
    codes = np.full((5, 8), 0x2800, dtype=np.int32)
    cidx = np.zeros((5, 8), dtype=np.int32)
    data = sixel.image(codes, cidx, (10, 20), REGS)
    assert "#1" not in data[len(REGS):] and data.endswith("\x1b\\")
    assert not _decode(data).any()


def test_one_dot_lands_where_it_belongs():
    """The top-left dot of cell (1, 2) on 10x20 cells: x 20..23, y 20..23 (a 4-pixel square, then the
    gap), so band 3 (rows 18-23) carries it in bits 2..5."""
    codes = np.full((3, 4), 0x2800, dtype=np.int32)
    codes[1, 2] = 0x2801
    cidx = np.zeros((3, 4), dtype=np.int32)
    data = sixel.image(codes, cidx, (10, 20), REGS)
    bands = data[data.index(REGS) + len(REGS):-2].split("-")
    assert bands[3] == "#0!40~$#1!20?!4" + chr(63 + 0b111100), "the background run, then the dot"
    ys, xs = np.nonzero(_decode(data))
    assert set(ys.tolist()) == {20, 21, 22, 23} and set(xs.tolist()) == {20, 21, 22, 23}


def test_the_setting_has_text_by_default_and_junk_falls_back():
    s = config.Settings()
    assert s.pixels == "text"
    s.pixels = "junk"
    s.clamp()
    assert s.pixels == "text"


# --- double detail -------------------------------------------------------------------------------


def _upsample(codes, cidx):
    """Each braille cell to 2 x 2 cells, each dot to 2 x 2 dots: what halve must undo."""
    from spektr_audio.dissolve import _braille_dots
    from spektr_audio.render import pack_braille

    dots = _braille_dots(codes).repeat(2, axis=0).repeat(2, axis=1)
    big = pack_braille(dots)
    big = np.where(big == 0x2800, 32, big)
    return big, cidx.repeat(2, axis=0).repeat(2, axis=1)


@pytest.mark.parametrize("name", ["Scatter", "Gonio", "Tunnel", "Rain"])
def test_halve_undoes_double_detail(name):
    codes, cidx = _frame(name)
    codes = np.where(codes == 0x2800, 32, codes)
    big, big_i = _upsample(codes, cidx)
    small, small_i = sixel.halve(big, big_i)
    assert small.shape == codes.shape
    assert (small == codes).all()
    lit = codes != 32
    assert (small_i[lit] == cidx[lit]).all()


def test_halve_lights_a_dot_when_any_of_its_four_is_lit_and_takes_the_loudest_colour():
    big = np.full((2, 2), 32, dtype=np.int32)
    big[1, 1] = 0x2800 + 0x80              # bottom-right dot of the bottom-right quarter
    big[0, 0] = 0x2800 + 0x01              # top-left dot of the top-left quarter
    big_i = np.array([[3, 0], [0, 7]], dtype=np.int32)
    small, small_i = sixel.halve(big, big_i)
    assert small[0, 0] == 0x2800 + 0x01 + 0x80
    assert small_i[0, 0] == 7


def test_a_double_detail_dot_is_half_the_size():
    one = np.full((2, 2), 0x2800, dtype=np.int32)
    one[1, 1] = 0x2801                     # top-left dot of the second cell, both ways
    img = _decode(sixel.image(one, np.zeros((2, 2), np.int32), (10, 20), REGS, scale=2))
    # 4 x 8 dots to a 10 x 20 cell: slots of 2 and 3 px (edges 0 2 5 7 10), too small for a gap.
    assert img.shape == (20, 10)
    ys, xs = np.nonzero(img)
    assert set(xs.tolist()) == {5, 6} and set(ys.tolist()) == {10, 11}


@pytest.mark.parametrize("name", [n for n in M.names() if M.get(n) is not None])
def test_a_mode_survives_flipping_between_single_and_double_detail(name):
    """Pixels on and off, or a mode found too slow, change the size a mode draws at mid-song."""
    st = {}
    sizes = [(40, 12), (80, 24), (40, 12), (80, 24), (81, 25)]
    if name in FINE_MODES:                                     # scenes also go fine and back
        sizes += [(160, 48), (80, 24), (160, 48)]
    for k, (w, h) in enumerate(sizes):
        a = np.sin(np.linspace(0, 40, 512) + k) * 0.6
        b = np.abs(np.sin(np.linspace(0, 3, 32) + k)) * 0.8
        ctx = Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=a,
                  stereo=np.stack((a, np.roll(a, 9)), axis=1), frame=k, t=k / 60, dt=1 / 60,
                  energy=0.5, silent=False, palette=PAL, state=st, onset_seq=k, onsets=1)
        out = M.get(name).fn(ctx)
        assert out[0].shape == (h, w) and out[1].shape == (h, w)


def test_an_image_for_the_last_row_is_whole_bands_with_no_line_feed_after():
    """Windows Terminal scrolls when a band hangs past the bottom edge, or on the final line feed."""
    pal = Palette(BUILTIN["ruby"])
    regs = sixel.registers(pal.hexes, "#000000")
    codes = np.full((6, 8), 0x28FF, dtype=np.uint32)             # 3 cell rows at double detail: 60 px, ten bands
    cidx = np.full((6, 8), 3, dtype=np.int32)
    whole = sixel.image(codes, cidx, (10, 20), regs, 2)
    assert sixel.on_last_row(whole) == whole[:-3] + "\x1b\\", "60 px is whole bands: only the line feed goes"
    codes, cidx = codes[:4], cidx[:4]                             # 2 cell rows: 40 px, six bands and four rows over
    odd = sixel.image(codes, cidx, (10, 20), regs, 2)
    fit = sixel.on_last_row(odd)
    assert '"1;1;40;36' in fit and '"1;1;40;40' in odd
    assert fit.count("-") == 5 and not fit.endswith("-\x1b\\"), "six bands, five line feeds between them"
    assert sixel.on_last_row("plain text") == "plain text"


def test_in_windows_terminal_the_last_row_is_pixels_too(tmp_path, monkeypatch):
    import asyncio

    seen = {}

    async def run(wt: bool) -> None:
        if wt:
            monkeypatch.setenv("WT_SESSION", "x")
        else:
            monkeypatch.delenv("WT_SESSION", raising=False)
        app = _sixel_app(tmp_path, "Scatter")
        app.settings.chrome = False
        async with app.run_test(size=(60, 20)) as pilot:
            await pilot.pause(0.3)
            viz = app.viz
            viz._timer.stop()
            viz._dissolve_from = None
            region = viz._direct_region()
            if region.y + region.height < app.size.height:      # the footer is up: give the picture the last row
                region = region.__class__(region.x, region.y, region.width, app.size.height - region.y)
                viz._direct_region = lambda: region
            sent = []
            _paint(viz, sent)
            seen[wt] = ("".join(sent), region.height)

    asyncio.run(run(True))
    asyncio.run(run(False))
    data, rows = seen[True]
    assert _decode_size(data[data.index("\x1bP"):])[1] == rows * 20 // 6 * 6, "not all rows, cut to whole bands"
    assert not data.rstrip("\x1b[?2026l").endswith("-\x1b\\"), "a line feed after the last band scrolls the screen"
    other, rows = seen[False]
    assert _decode_size(other[other.index("\x1bP"):])[1] == (rows - 1) * 20, "elsewhere the last row stays text"


def _sixel_app(tmp_path, mode):
    from spektr_audio.app import Spektr
    from spektr_audio.termcaps import TermCaps

    app = Spektr(settings=config.Settings(fps=15, pixels="sixel", mode=mode), config_dir=tmp_path)
    app.action_show_status = lambda: None
    app.termcaps = TermCaps(cell_px=(10, 20), sixel=True)
    return app


def _paint(viz, sent):
    """One direct paint, by hand: the app's own timer stopped so nothing else paints meanwhile."""
    if viz._timer is not None:
        viz._timer.stop()
    viz._painting_directly = lambda: True
    driver = viz.app._driver
    real = driver.write
    driver.write = lambda data: (sent.append(data), real(data))[1]
    try:
        viz._sixel_t = -1.0
        viz._paint()
    finally:
        driver.write = real


def test_pixels_draw_a_dot_mode_at_double_detail_and_a_text_mode_as_text(tmp_path):
    import asyncio

    seen = {}

    async def run() -> None:
        app = _sixel_app(tmp_path, "Scatter")
        async with app.run_test(size=(60, 20)) as pilot:
            await pilot.pause(0.3)
            viz = app.viz
            sent = []
            _paint(viz, sent)
            region = viz._direct_region()
            seen["scatter"] = ("".join(sent), viz._scale_now, region)
            viz.mode_name = "Readout"
            await pilot.pause(0.05)
            viz._dissolve_from = None              # no morph: Readout alone
            sent = []
            _paint(viz, sent)
            seen["text"] = ("".join(sent), set(viz._sixel_text), viz._sixel_up)
            sent = []
            _paint(viz, sent)
            seen["text_again"] = viz._scale_now

    asyncio.run(run())
    data, scale, region = seen["scatter"]
    assert scale == 2
    size = _decode_size(data[data.index("\x1bP"):])
    rows = region.height - (1 if region.y + region.height >= 20 else 0)
    assert size == (region.width * 10, rows * 20)
    data, text_modes, up = seen["text"]
    assert "\x1bP0;0;0q" not in data and "Readout" in text_modes and not up
    assert seen["text_again"] == 1, "a text mode is not drawn at double detail twice"


def test_a_banner_over_pixels_is_cut_around_and_its_cells_left_alone(tmp_path, monkeypatch):
    """A banner at rows 3-4, columns 10-29: the picture goes as four images (above it, left of it,
    right of it, below it), each onto cells blanked in the theme background, and nothing is
    written into the banner's cells."""
    import asyncio

    monkeypatch.delenv("WT_SESSION", raising=False)    # Windows Terminal blanks once (test_sixel_tear.py)
    seen = {}

    async def run() -> None:
        app = _sixel_app(tmp_path, "Scatter")
        async with app.run_test(size=(60, 20)) as pilot:
            await pilot.pause(0.3)
            viz = app.viz
            viz._timer.stop()
            viz._dissolve_from = None
            region = viz._direct_region()

            def banner(r):
                mask = np.zeros((r.height, r.width), dtype=bool)
                mask[3:5, 10:30] = True
                return mask

            viz._skip = banner
            sent = []
            _paint(viz, sent)
            seen.update(region=region, sent="".join(sent), app_h=app.size.height,
                        bg=viz.palette.theme.bg)

    asyncio.run(run())
    region, sent = seen["region"], seen["sent"]
    bottom = region.y + region.height >= seen["app_h"]
    r, g, b = (int(seen["bg"][i:i + 2], 16) for i in (1, 3, 5))
    assert sent.index(f"\x1b[0;48;2;{r};{g};{b}m") < sent.index("\x1bP"), "theme background first"
    images = [(m.group(1), m.group(2), m.end()) for m in
              re.finditer(r"\x1b\[(\d+);(\d+)H(?=\x1bP)", sent)]
    got = [(int(y) - 1 - region.y, int(x) - 1 - region.x, _decode_size(sent[end:]))
           for y, x, end in images]
    below = region.height - 5 - (1 if bottom else 0)
    assert got == [(0, 0, (region.width * 10, 3 * 20)),
                   (3, 0, (10 * 10, 2 * 20)),
                   (3, 30, ((region.width - 30) * 10, 2 * 20)),
                   (5, 0, (region.width * 10, below * 20))]
    # Blanked first: an erase (ECH) the image's width on each of its rows.
    for y in (3, 4):
        assert f"\x1b[{region.y + y + 1};{region.x + 1}H\x1b[10X" in sent
        assert f"\x1b[{region.y + y + 1};{region.x + 31}H\x1b[{region.width - 30}X" in sent
        assert f"\x1b[{region.y + y + 1};{region.x + 11}H" not in sent, "banner cells untouched"


def test_a_mode_too_slow_at_double_detail_keeps_pixels_at_single(tmp_path, monkeypatch):
    import asyncio

    from spektr_audio.ui import widget as W

    monkeypatch.setattr(W, "SIXEL_DOUBLE_MS", -1.0)        # every paint counts as slow
    seen = {}

    async def run() -> None:
        app = _sixel_app(tmp_path, "Scatter")
        async with app.run_test(size=(60, 20)) as pilot:
            await pilot.pause(0.3)
            viz = app.viz
            viz._dissolve_from = None
            for _ in range(W.SIXEL_SLOW_FRAMES):
                _paint(viz, [])
            sent = []
            _paint(viz, sent)
            seen.update(single=set(viz._sixel_single), scale=viz._scale_now, sent="".join(sent))
            viz.set_pixels("sixel")
            seen["after_reset"] = set(viz._sixel_single)

    asyncio.run(run())
    assert seen["single"] == {"Scatter"} and seen["scale"] == 1
    data = seen["sent"][seen["sent"].index("\x1bP"):]
    assert _decode_size(data)[0] == 60 * 10, "still pixels, a full-width image"
    assert seen["after_reset"] == set(), "choosing pixels again gives double detail another go"


def test_a_scene_draws_at_fine_detail_and_steps_down_to_double_when_slow(tmp_path, monkeypatch):
    import asyncio

    from spektr_audio.ui import widget as W

    assert "Lanterns" in W.FINE_MODES and "Scatter" not in W.FINE_MODES
    seen = {}

    async def run() -> None:
        app = _sixel_app(tmp_path, "Lanterns")
        async with app.run_test(size=(60, 20)) as pilot:
            await pilot.pause(0.3)
            viz = app.viz
            viz._dissolve_from = None
            sent = []
            _paint(viz, sent)
            seen.update(fine=viz._scale_now, sent="".join(sent), region=viz._direct_region())
            monkeypatch.setattr(W, "SIXEL_DOUBLE_MS", -1.0)    # every paint counts as slow
            viz._mode_state2["Lanterns"]["stale"] = True       # the double copy, from long ago
            for _ in range(W.SIXEL_SLOW_FRAMES):
                _paint(viz, [])
            seen.update(coarse=set(viz._sixel_coarse), single=set(viz._sixel_single))
            _paint(viz, [])                                     # the next picture steps down
            seen["stepped"] = viz._scale_now
            seen["fresh"] = "stale" not in viz._mode_state2.get("Lanterns", {})
            for _ in range(W.SIXEL_SLOW_FRAMES - 1):
                _paint(viz, [])
            _paint(viz, [])
            seen.update(last=viz._scale_now, single2=set(viz._sixel_single))
            app.termcaps = type(app.termcaps)(cell_px=(7, 14), sixel=True)
            viz.set_pixels("sixel")
            _paint(viz, [])
            seen["small_cell"] = viz._scale_now

    asyncio.run(run())
    assert seen["fine"] == W.SIXEL_FINE
    region = seen["region"]
    rows = region.height - (1 if region.y + region.height >= 20 else 0)
    assert _decode_size(seen["sent"][seen["sent"].index("P"):]) == (region.width * 10, rows * 20)
    assert seen["coarse"] == {"Lanterns"} and seen["single"] == set() and seen["stepped"] == 2
    assert seen["fresh"], "stepping down starts the scene over, not from an old double copy"
    assert seen["last"] == 1 and seen["single2"] == {"Lanterns"}, "then double down to single"
    assert seen["small_cell"] == 2, "a cell under 8 x 16 pixels has no room for fine detail"


def test_a_morph_draws_a_scene_from_the_copy_it_keeps_after(tmp_path):
    """The morph runs at double, but a fine scene in it is drawn at fine from its fine copy and
    brought down. Drawn from a double copy, the lake jumped to the fine copy's (a different set
    of lanterns, a different moonrise) the frame the morph ended, and back when the next began."""
    import asyncio

    seen = {}

    async def run() -> None:
        app = _sixel_app(tmp_path, "Scatter")
        async with app.run_test(size=(60, 20)) as pilot:
            await pilot.pause(0.3)
            viz = app.viz
            viz._dissolve_from = None
            _paint(viz, [])
            viz._warmer.stop()
            viz.set_mode("Lanterns", dissolve=True)
            seen["morphing"] = viz._dissolve_from is not None
            shapes = []
            for _ in range(3):
                _paint(viz, [])
                shapes.append(viz._shown[1].shape)
            seen.update(scale=viz._scale_now, shapes=shapes,
                        fine="lanterns" in viz._mode_state4.get("Lanterns", {}),
                        double="lanterns" in viz._mode_state2.get("Lanterns", {}))
            lake = viz._mode_state4["Lanterns"]["lanterns"]
            viz._dissolve_started -= 60.0                      # the morph ends
            _paint(viz, [])
            _paint(viz, [])
            seen.update(after=viz._scale_now, same=viz._mode_state4["Lanterns"]["lanterns"] is lake)

    asyncio.run(run())
    assert seen["morphing"] and seen["scale"] == 2
    assert seen["fine"] and not seen["double"], "the morph drew the fine copy, not a second one"
    assert seen["after"] == 4 and seen["same"], "after it, the same lake goes on"


def test_an_open_side_panel_keeps_the_picture_in_pixels_round_it(tmp_path):
    """A picker, settings or help panel used to hand the whole screen to Textual, so the mode
    dropped to text while it was open. Now its box is left to Textual and the rest stays pixels."""
    import asyncio

    seen = {}

    async def run() -> None:
        app = _sixel_app(tmp_path, "Scatter")
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause(0.3)
            viz = app.viz
            viz._dissolve_from = None
            app.action_pick_mode()
            await pilot.pause(0.3)
            seen["open"] = app._overlay is not None
            boxes = app.banner_regions()
            seen["panel"] = boxes[-1] if boxes else None
            sent = []
            _paint(viz, sent)
            data = "".join(sent)
            seen["direct"] = viz._direct
            seen["sixel"] = "\x1bP" in data
            seen["size"] = _decode_size(data[data.index("\x1bP"):]) if "\x1bP" in data else None
            seen["region"] = viz._direct_region()

    asyncio.run(run())
    assert seen["open"] and seen["panel"] is not None
    assert seen["direct"] and seen["sixel"], "the picture stays pixels with the panel open"
    panel, region = seen["panel"], seen["region"]
    assert seen["size"][0] == (panel.x - region.x) * 10, "cut at the panel's left edge"


def test_to_plain_folds_fine_detail_like_halving_twice():
    codes, cidx = _frame("Rain")
    codes = np.where(codes == 0x2800, 32, codes)
    big, big_i = _upsample(*_upsample(codes, cidx))
    small, small_i = sixel.to_plain(big, big_i, 4)
    assert (small == codes).all()
    lit = codes != 32
    assert (small_i[lit] == cidx[lit]).all()


@pytest.mark.skipif(sixel._c_encode is None, reason="the C encoder is not built here")
@pytest.mark.parametrize("cell", [(10, 20), (9, 19), (7, 15), (20, 40)])
@pytest.mark.parametrize("scale", [1, 2])
@pytest.mark.parametrize("name", ["Scatter", "Gonio", "Flame", "Dither Storm", "Star Trails", "Shooting Star"])
def test_the_c_encoder_writes_the_same_bytes_as_numpy(name, scale, cell):
    codes, cidx = _frame(name, w=40 * scale, h=12 * scale)
    assert sixel.image(codes, cidx, cell, REGS, scale) == sixel.image_numpy(codes, cidx, cell, REGS, scale)


@pytest.mark.skipif(sixel._c_encode is None, reason="the C encoder is not built here")
def test_the_c_encoder_on_edge_frames():
    for codes in (np.full((5, 8), 0x2800, np.int32), np.full((4, 300), 0x28FF, np.int32)):
        cidx = np.zeros(codes.shape, np.int32)
        cidx[:, ::3] = 63
        for cell in ((10, 20), (5, 10)):
            assert sixel.image(codes, cidx, cell, REGS) == sixel.image_numpy(codes, cidx, cell, REGS)
    text = np.full((3, 3), ord("A"), np.int32)
    assert sixel.image(text, np.zeros((3, 3), np.int32), (10, 20), REGS) is None


@pytest.mark.skipif(sixel._c_index is None, reason="the C encoder is not built here")
def test_the_c_text_encoder_writes_the_same_bytes_as_numpy():
    rng = np.random.default_rng(3)
    for t in range(400):
        h, w, k = int(rng.integers(1, 40)), int(rng.integers(1, 120)), int(rng.integers(2, 256))
        img = rng.integers(0, k, (h, w)).astype(np.uint8)
        img[rng.random((h, w)) < rng.random()] = 0
        if t % 3 == 0:
            img = np.repeat(img, 5, axis=1)
        if t % 5 == 0:
            img[:, :img.shape[1] // 2] = 0
        if t % 7 == 0:
            img[:] = 0
        assert sixel._c_index(np.ascontiguousarray(img)).decode() == sixel._index_body(img)


def test_every_band_is_painted_with_the_background_first_and_the_last_is_cut_to_the_image():
    """Windows Terminal only builds the image where pixels are drawn: an empty top left the old
    text frame showing, with a seam that moved with the picture (2026-11-14). So every pixel is drawn."""
    codes = np.full((3, 4), 0x2800, dtype=np.int32)            # 40 x 60 pixels: ten bands, all whole
    codes[2, 1] = 0x28FF
    cidx = np.zeros((3, 4), dtype=np.int32)
    for make in (sixel.image, sixel.image_numpy):
        data = make(codes, cidx, (10, 20), REGS)
        bands = data[data.index(REGS) + len(REGS):-2].split("-")
        assert len(bands) == 11 and bands[-1] == ""
        assert all(b.startswith("#0!40~") for b in bands[:10]), "empty bands too"
    empty = sixel.image_numpy(np.full((3, 4), 0x2800, dtype=np.int32), cidx, (10, 20), REGS)
    assert empty.count("#0!40~") == 10
    # 4 cells of 10 x 17 pixels: 51 rows, so the ninth band has 3 rows, not 6
    tall = sixel.image(np.full((3, 4), 0x2800, dtype=np.int32), cidx, (10, 17), REGS)
    assert tall[:-2].rstrip("-").endswith("#0!40" + chr(63 + 0b111))


def test_a_paint_that_still_holds_thirty_pictures_a_second_keeps_its_detail():
    """Breakers paints at fine detail in about 20 ms: stepped down at 20 ms, it never stayed fine
    (2026-11-29). 25 ms still fits the 33 ms between two pictures; 40 ms does not."""
    from spektr_audio.ui import widget as W

    viz = W.AudioVisualizer()
    viz.mode_name = "Breakers"
    for _ in range(W.SIXEL_SLOW_FRAMES * 3):
        viz._judge_double(25.0, W.SIXEL_FINE)
    assert viz._sixel_coarse == set()
    for _ in range(W.SIXEL_SLOW_FRAMES):
        viz._judge_double(40.0, W.SIXEL_FINE)
    assert viz._sixel_coarse == {"Breakers"}


def test_a_step_down_lasts_one_visit_not_until_pixels_are_chosen_again(tmp_path, monkeypatch):
    import asyncio

    from spektr_audio.ui import widget as W

    seen = {}

    async def run() -> None:
        app = _sixel_app(tmp_path, "Lanterns")
        async with app.run_test(size=(60, 20)) as pilot:
            await pilot.pause(0.3)
            viz = app.viz
            viz._dissolve_from = None
            monkeypatch.setattr(W, "SIXEL_DOUBLE_MS", -1.0)    # a busy spell
            for _ in range(2 * W.SIXEL_SLOW_FRAMES + 2):
                _paint(viz, [])
            seen["down"] = (set(viz._sixel_coarse), set(viz._sixel_single))
            monkeypatch.setattr(W, "SIXEL_DOUBLE_MS", 1e9)     # the spell is over
            viz.set_mode("Scatter")
            viz.set_mode("Lanterns")
            _paint(viz, [])
            seen["back"] = viz._scale_now

    asyncio.run(run())
    assert seen["down"] == ({"Lanterns"}, {"Lanterns"})
    assert seen["back"] == W.SIXEL_FINE


def _down_viz(monkeypatch, name="Lanterns"):
    """A widget, a clock, and ``load``: other programs' share of the machine, as _LoadRun reads it."""
    import time as _time

    from spektr_audio.ui import widget as W

    now, load = [100.0], [0.0]
    monkeypatch.setattr(_time, "monotonic", lambda: now[0])

    class Run:
        def others(self):
            return load[0]

    monkeypatch.setattr(W, "_LoadRun", Run)
    viz = W.AudioVisualizer()
    viz.mode_name = name
    return viz, now, load, W


def _spell(viz, W, scale, ms=45.0):
    for _ in range(W.SIXEL_SLOW_FRAMES):
        viz._judge_double(ms, scale)


def _calm(viz, W, scale, n=None, ms=6.0):
    for _ in range(n or W.SIXEL_CALM_FRAMES):
        viz._judge_double(ms, scale)


def test_a_step_down_from_a_busy_machine_comes_back_once_it_is_calm(monkeypatch):
    """One spell of heavy load left Lanterns coarse for the whole visit (user, 2026-12-03). Slow
    while other programs had the machine, it goes back up once they let go: after the wait and a
    run of quick paints, never before."""
    viz, now, load, W = _down_viz(monkeypatch)
    load[0] = 0.9
    _spell(viz, W, W.SIXEL_FINE)
    assert viz._sixel_coarse == {"Lanterns"}
    load[0] = 0.1
    _calm(viz, W, 2, W.SIXEL_CALM_FRAMES * 2)
    assert viz._sixel_coarse == {"Lanterns"}, "not before the wait"
    viz._judge_double(25.0, 2)                         # a paint over half of too slow: a new run
    now[0] += W.SIXEL_RETRY_S
    _calm(viz, W, 2, W.SIXEL_CALM_FRAMES - 1)
    assert viz._sixel_coarse == {"Lanterns"}, "not before a whole calm run"
    _calm(viz, W, 2, 1)
    assert viz._sixel_coarse == set(), "back to fine"


def test_a_mode_too_heavy_for_the_machine_stays_down_for_the_visit(monkeypatch):
    viz, now, load, W = _down_viz(monkeypatch)
    load[0] = 0.05                                     # nothing else running: the mode is heavy
    _spell(viz, W, W.SIXEL_FINE)
    now[0] += W.SIXEL_RETRY_S * 10
    _calm(viz, W, 2, W.SIXEL_CALM_FRAMES * 3)
    assert viz._sixel_coarse == {"Lanterns"}


def test_still_busy_means_another_run_and_falling_again_soon_doubles_the_wait(monkeypatch):
    viz, now, load, W = _down_viz(monkeypatch)
    load[0] = 0.9
    _spell(viz, W, W.SIXEL_FINE)
    now[0] += W.SIXEL_RETRY_S
    load[0] = 0.7                                      # quick paints, but the load is still on
    _calm(viz, W, 2)
    assert viz._sixel_coarse == {"Lanterns"}
    load[0] = 0.3                                      # eased to a third: a video, a browser
    _calm(viz, W, 2)
    assert viz._sixel_coarse == set()
    now[0] += 1.0
    load[0] = 0.9
    _spell(viz, W, W.SIXEL_FINE)                       # straight back into the load
    assert viz._sixel_coarse == {"Lanterns"} and viz._sixel_down["Lanterns"]["wait"] == 2 * W.SIXEL_RETRY_S
    now[0] += W.SIXEL_RETRY_S
    load[0] = 0.0
    _calm(viz, W, 2)
    assert viz._sixel_coarse == {"Lanterns"}, "the doubled wait holds"
    now[0] += W.SIXEL_RETRY_S
    _calm(viz, W, 2)
    assert viz._sixel_coarse == set()


def test_two_steps_down_come_back_one_at_a_time(monkeypatch):
    viz, now, load, W = _down_viz(monkeypatch)
    load[0] = 0.9
    _spell(viz, W, W.SIXEL_FINE)
    _spell(viz, W, 2)
    assert viz._sixel_coarse == {"Lanterns"} and viz._sixel_single == {"Lanterns"}
    load[0] = 0.0
    now[0] += W.SIXEL_RETRY_S
    _calm(viz, W, 1)
    assert viz._sixel_single == set() and viz._sixel_coarse == {"Lanterns"}, "single back to double"
    _calm(viz, W, 2)
    assert viz._sixel_coarse == {"Lanterns"}, "a fresh wait for the next step"
    now[0] += W.SIXEL_RETRY_S
    _calm(viz, W, 2)
    assert viz._sixel_coarse == set()


def _lyric_view(state, line=""):
    from spektr_audio import lyrics

    if state != "ready":
        return lyrics.LyricsView(state, "a - b")
    return lyrics.LyricsView(state="ready", track="a - b", current=line, progress=0.5, synced=True,
                             lines=(line,), position=1.0, index=0, times=(0.0,), duration=60.0,
                             playing=True, exact=True)


@pytest.mark.skipif(not textraster.available(), reason="real text needs Windows GDI")
@pytest.mark.parametrize("mode", ["Lyric Line", "Lyrics", "TTY"])
def test_real_text_goes_out_as_pixels(tmp_path, mode):
    """With lyric text real, the three stage modes send their words as a sixel picture, once:
    a frame that changed nothing sends nothing."""
    import asyncio
    import time

    seen = {}

    async def run() -> None:
        app = _sixel_app(tmp_path, mode)
        app.lyrics_view = lambda **kw: _lyric_view("ready", "नीला")
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause(0.3)
            viz = app.viz
            viz._timer.stop()
            viz._dissolve_from = None
            for _ in range(60):
                viz._dt = 1 / 30
                viz._frame += 1
                _paint(viz, [])
            time.sleep(0.5)                        # the rise and the word's glow are over
            _paint(viz, [])
            viz._stage_sent = None
            first, again = [], []
            _paint(viz, first)
            viz._pic_early = lambda tick: False
            _paint(viz, again)
            seen["first"], seen["again"], seen["staged"] = "".join(first), "".join(again), viz._stage_sent

    asyncio.run(run())
    assert "P" in seen["first"] and seen["again"] == ""
    assert seen["staged"] is not None
    if mode == "TTY":                     # its terminal stays: the prompt goes out as text round the words
        assert "spektr" in re.sub("\x1b\\[[0-9;?]*[A-Za-z]", "", seen["first"].split("\x1b\\")[-1])


@pytest.mark.parametrize("mode", ["Lyric Line", "Lyric Gonio", "Lyric Gonio Hollow", "Bootleg", "TTY"])
def test_a_line_handed_to_the_terminal_as_text_is_not_lost_under_pixels(tmp_path, mode):
    """Native script hands a line over as text (Ctx.overlay). An image has no text on it, so such
    a picture goes as cells: under sixel these modes showed no words at all (2026-11-29).
    Lyric Line, Bootleg, the Gonios and TTY no longer hand it to the terminal on Windows (2026-12-08: Windows
    Terminal crammed Tamil): spektr draws the line as real text, so it goes out as a picture."""
    import asyncio

    line = "नीला आसमान"              # a script no font here draws in dots
    seen = {}

    async def run() -> None:
        app = _sixel_app(tmp_path, mode)
        app.settings.lyrics_script = "native"
        app.settings.lyric_style = app.settings.tty_style = "terminal"   # real text: tested below
        app.lyrics_view = lambda **kw: _lyric_view("ready", line)
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause(0.3)
            viz = app.viz
            viz._timer.stop()
            viz._dissolve_from = None
            for _ in range(300):                   # ten seconds: past Bootleg's boot, TTY's typing
                viz._dt = 1 / 30
                viz._t0 -= 1 / 30
                viz._frame += 1
                _paint(viz, [])
            viz._screen.forget()                   # the whole screen again, not just what changed
            viz._stage_sent = None                 # the real text too
            sent = []
            _paint(viz, sent)
            seen["sent"], seen["cells"], seen["sheet"] = "".join(sent), viz._shown, viz._stage_sheet
            seen["staged"] = viz._stage_sent is not None      # the real-text painter ran

    asyncio.run(run())
    if textraster.available():
        sheet = seen["sheet"]
        shown = [it["text"] for it in sheet.get("items", ())] if sheet else []
        assert sheet and (sheet["lines"] == (line,) or line in shown) and "P" in seen["sent"] and seen["staged"]
        return
    shown = re.sub("\x1b\[[0-9;?]*[A-Za-z]", "", seen["sent"])
    assert "नीला" in shown


def test_a_lyric_mode_shown_as_text_for_a_message_gets_pixels_again_with_the_words(tmp_path):
    import asyncio

    seen = {}
    now = {"view": _lyric_view("searching")}

    async def run() -> None:
        app = _sixel_app(tmp_path, "Lyric Gonio")
        app.lyrics_view = lambda **kw: now["view"]
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause(0.3)
            viz = app.viz
            viz._timer.stop()
            viz._dissolve_from = None
            for _ in range(5):
                _paint(viz, [])
            seen["message"] = set(viz._sixel_text)
            now["view"] = _lyric_view("ready", "hold the line")
            for _ in range(5):
                viz._frame += 1
                _paint(viz, [])
            seen["words"] = (viz._scale_now, viz._sixel_up)

    asyncio.run(run())
    assert "Lyric Gonio" in seen["message"]
    assert seen["words"] == (2, True)


@pytest.mark.skipif(not textraster.available(), reason="real text needs Windows GDI")
def test_a_banner_closing_over_the_lyrics_gets_its_cells_blanked(tmp_path, monkeypatch):
    """2026-12-09 (the user's screenshot): a notice over Lyrics with real text closed, and its
    bar and letters stayed on screen. Windows Terminal draws text over a picture, and the stage
    blanked cells only for its first picture, so the banner's text was never erased. Now the
    rows a banner leaves get blanked (ECH) before the picture goes back over them."""
    import asyncio
    from types import SimpleNamespace

    from spektr_audio import termenv

    real = termenv.detect()

    class _WT:                                  # this machine, but in Windows Terminal
        local_wt = True

        def __getattr__(self, name):
            return getattr(real, name)

    monkeypatch.setattr(termenv, "detect", lambda *a, **k: _WT())
    seen = {}

    async def run() -> None:
        app = _sixel_app(tmp_path, "Lyrics")
        app.settings.lyric_style = "clean"
        app.lyrics_view = lambda **kw: _lyric_view("ready", "the night train hums along")
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause(0.3)
            viz = app.viz
            viz._timer.stop()
            viz._dissolve_from = None
            region = viz._direct_region()
            box = SimpleNamespace(x=region.x + 10, y=region.y + region.height - 3, width=40, height=2)
            app.banner_regions = lambda: [box]
            for _ in range(4):
                viz._dt = 1 / 30
                viz._frame += 1
                _paint(viz, [])
            app.banner_regions = lambda: []          # the banner is gone
            after = []
            _paint(viz, after)
            seen["after"], seen["box"], seen["region"] = "".join(after), box, region

    asyncio.run(run())
    box = seen["box"]
    for k in range(box.y, box.y + box.height):
        assert f"\x1b[{k + 1};" in seen["after"], f"row {k} not repainted"
    erased = re.findall(r"\x1b\[(\d+);(\d+)H\x1b\[(\d+)X", seen["after"])
    rows = {int(r) - 1 for r, c, n in erased if int(c) - 1 <= box.x and int(c) - 1 + int(n) >= box.x + box.width}
    assert set(range(box.y, box.y + box.height)) <= rows, f"the banner's rows were not blanked: {sorted(rows)}"
