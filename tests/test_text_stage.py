"""Real text for Lyrics, Lyric Line and TTY (render/stage.py), the desktop twin of LyricStage.kt."""
from __future__ import annotations

import re

import numpy as np
import pytest

from spektr_audio import config, fontstyles
from spektr_audio.render import sixel, stage, textraster
from spektr_audio.ui.widget import STAGE_MODES

drawn = pytest.mark.skipif(not textraster.available(), reason="real text needs Windows GDI")


def _decode(picture: str, w: int, h: int) -> np.ndarray:
    """The registers of a sixel image: enough of the format for what ``indexed`` writes."""
    body = picture.split("q", 1)[1][:-2]
    body = re.sub(r'"1;1;\d+;\d+', "", body)
    body = re.sub(r"#\d+;2;\d+;\d+;\d+", "", body)
    out = np.zeros((h + 6, w), np.uint8)
    x = y = reg = 0
    for m in re.finditer(r"#(\d+)|!(\d+)(.)|([$\-])|(.)", body):
        if m.group(1):
            reg = int(m.group(1))
            continue
        if m.group(4):
            x = 0
            y += 6 if m.group(4) == "-" else 0
            continue
        n, ch = (int(m.group(2)), m.group(3)) if m.group(2) else (1, m.group(5))
        bits = ord(ch) - 63
        for k in range(6):
            if bits >> k & 1:
                out[y + k, x:x + n] = reg
        x += n
    return out[:h]


def test_indexed_sixel_draws_the_picture_it_was_given():
    img = np.zeros((20, 40), np.uint8)
    img[2:9, 3:30] = 1
    img[5:17, 10:12] = 2
    img[19, 39] = 3
    table = [(0, 0, 0), (255, 0, 0), (0, 255, 0), (0, 0, 255)]
    picture = sixel.indexed(img, table)
    assert picture.startswith("\x1bP") and picture.endswith("\x1b\\")
    assert np.array_equal(_decode(picture, 40, 20), img)


def test_settings_keep_only_known_choices():
    s = config.Settings(lyric_style="nonsense", tty_style="serif", lyric_size="vast").clamp()
    assert (s.lyric_style, s.tty_style, s.lyric_size) == ("clean", "pixel", "normal")
    assert tuple(stage.SIZES) == config.LYRIC_SIZES


def test_stage_modes_match_the_tablet():
    from pathlib import Path

    bridge = (Path(__file__).parents[1] / "android/app/src/main/python/spektr_android.py").read_text(encoding="utf-8")
    line = re.search(r"^STAGE_MODES = frozenset\(\{(.*)\}\)", bridge, re.M).group(1)
    assert set(re.findall(r'"([^"]+)"', line)) == set(STAGE_MODES)


LINES = ("The night train hums along the river", "यह रात बहुत लंबी है", "یہ رات بہت لمبی ہے", "")


def _sheet(kind: str, index: int = 0, progress: float = 0.5, **over) -> dict:
    sheet = dict(kind=kind, id="a", lines=LINES, message="", track="A Maker", index=index, progress=progress,
                 synced=True, exact=True, playing=1, position=5.0, duration=60.0, lead=2.0, align="left",
                 gain=1.0, levels=tuple(range(21)), kick=0.0, repeats=(0, 0, 0, 0), roman=("",) * 4)
    sheet.update(over)
    return sheet


RAMP = [(10 + i * 11, 40, 200 - i * 9) for i in range(21)]


def _draw(st, sheet, now=10.0):
    return st.draw(sheet, 800, 480, (10, 20), RAMP, (0, 0, 0), now, 0.016)


@drawn
@pytest.mark.parametrize("kind", ["list", "line", "tty"])
@pytest.mark.parametrize("index", [0, 1, 2, 3])
def test_every_kind_draws_every_script(kind, index):
    can = _draw(stage.Stage(), _sheet(kind, index))
    assert can.img.any()
    assert can.img.max() < len(can.table()) <= 1 + stage.STEPS * stage.COLOURS


@drawn
def test_the_sweep_moves_only_the_line_being_sung():
    st = stage.Stage()
    before = _draw(st, _sheet("list", progress=0.2), 10.0)
    after = _draw(st, _sheet("list", progress=0.6), 11.0)
    colours = [np.array(c.table())[c.img] for c in (before, after)]
    rows = np.flatnonzero((colours[0] != colours[1]).any(axis=(1, 2)))
    assert rows.size and rows.max() - rows.min() < 80


@drawn
def test_a_long_line_wraps_inside_the_width():
    block = stage.Block("a long line of words that cannot sit on one row " * 3, 24, 300, 500)
    assert len(block.rows) > 1 and block.width <= 300
    assert " ".join(t for _a, _b, t in block.rows).split() == block.text.split()


@drawn
def test_urdu_sweeps_from_the_right():
    block = stage.Block(LINES[2], 40, 700, 500)
    assert block.rtl
    assert 0 < block.cut(0, 3) < block.widths[0]


@drawn
def test_tty_types_in_its_pixel_face_and_falls_back_for_other_scripts():
    """Pixel is Latin only: other scripts take their own face (fontstyles.NATIVE)."""
    assert stage.tty_face("The night train hums") == (stage.TTY_FACE, 400)
    assert stage.tty_face(LINES[1], 700) == fontstyles.NATIVE["devanagari"]
    assert stage.tty_face(LINES[2], 700) == fontstyles.NATIVE["arabic"]
    assert stage.tty_face("สวัสดี", 700) == fontstyles.SYSTEM["thai"]   # Thai: Windows' own face


@drawn
@pytest.mark.parametrize("px", [100, 200, 340, 420])
def test_big_letters_stay_smooth(px):
    """GDI hands very big text back in black and white (jagged edges, 2026-12-01)."""
    mask, pad = textraster.mask("Ag \u0914\u0930", px, 800)
    w, h = textraster.size("Ag \u0914\u0930", px, 800)
    assert mask.shape == (h + 2 * pad, w + 2 * pad)
    assert len(np.unique(mask)) >= 5 and mask.max() > 200


def test_the_reading_shows_only_with_second_line_on():
    from types import SimpleNamespace

    from spektr_audio.ui.widget import AudioVisualizer

    for on, want in ((False, ()), (True, ("aur kya",))):
        viz = SimpleNamespace(settings=config.Settings(lyric_reading=on), _stage_sheet={"roman": ("aur kya",)})
        assert AudioVisualizer._stage_words(viz)["roman"] == want


def test_words_keep_clear_of_a_side_panel():
    from types import SimpleNamespace

    from textual.geometry import Region

    from spektr_audio.ui.widget import AudioVisualizer

    whole = Region(0, 0, 190, 48)
    for box, want in ((None, 190), (Region(142, 0, 48, 48), 142), (Region(40, 5, 100, 30), 190)):
        panel = None if box is None else SimpleNamespace(query=lambda _q: [], region=box)
        viz = SimpleNamespace(app=SimpleNamespace(_overlay=panel))
        assert AudioVisualizer._stage_width(viz, whole) == want


@drawn
def test_the_spectrum_backdrop_shows_under_real_text_and_only_when_asked():
    """It did nothing with real text on: the picture covered the grid that drew it."""
    bands = tuple([0.8] * 8 + [0.1] * 8)
    plain = _draw(stage.Stage(), _sheet("line", 1, backdrop="black", bands=bands))
    bars = _draw(stage.Stage(), _sheet("line", 1, backdrop="spectrum", bands=bands))
    floor = slice(470, 480)                                  # the bottom rows, under the words
    assert not plain.img[floor].any()
    lit = bars.img[floor].any(axis=0)
    assert lit[:200].mean() > 0.4                           # loud bands: bars along the left
    assert lit.sum() < bars.w                               # gaps between the bars
    assert (bars.img[floor] > 0).sum() > (plain.img[floor] > 0).sum()


def _ink_rows(can, x0, x1):
    """The rows that hold ink between two columns."""
    return np.flatnonzero(can.img[:, x0:x1].any(axis=1))


@drawn
def test_the_word_pop_never_moves_the_line():
    """No hop on the desktop (2026-12-08: the jump lifted the whole line, not the word, and
    looked worse than the tablet's). The word the sweep reached burns brighter in place; a kick
    does not swell the line. A saved "jump" is read as glow."""
    def ink(sheet, pop):
        can = stage.Stage().draw(sheet, 800, 480, (10, 20), RAMP, (0, 0, 0), 10.0, 0.016, pop=pop)
        return can.img > 0

    calm = _sheet("line", 0, progress=0.3, kick=0.0)
    kick = _sheet("line", 0, progress=0.3, kick=1.0)
    assert np.array_equal(ink(calm, "glow"), ink(calm, "off"))      # same shape: only brighter
    assert np.array_equal(ink(kick, "glow"), ink(calm, "glow"))
    s = config.Settings(word_pop="jump")
    s.clamp()
    assert s.word_pop == "glow" and "jump" not in config.WORD_POPS


@drawn
@pytest.mark.parametrize("size", ["normal", "large", "larger", "huge"])
@pytest.mark.parametrize("box", [(800, 140), (490, 140), (300, 80), (1530, 320)])
def test_the_big_line_and_its_reading_stay_on_the_canvas(size, box):
    """Bootleg's box is short. At big sizes Tamil marks and the reading under the line ran off the
    top and the bottom; the reading was set larger than the line (2026-12-08)."""
    tamil = "ஜீவன் நதி, காதல் கடல், நெஞ்சே பிறவி பிழை காதல் திருத்தம் யாக்கை திரி"
    w, h = box
    st = stage.Stage()
    sheet = _sheet("line", 1, lines=("", tamil, ""), roman=("", "Jeevan nati, kaatal katal, nenyche piravi pizhai", ""))
    can = st.draw(sheet, w, h, (10, 20), RAMP, (0, 0, 0), 10.0, 0.016, size=size, style="terminal")
    rows = np.flatnonzero((can.img > 0).any(axis=1))
    assert rows.size and rows[0] > 0 and rows[-1] < h - 1, "ink touches the edge: cut off"


@pytest.mark.skipif(not textraster.available(), reason="real text is drawn by Windows GDI")
def test_a_word_sweep_lights_whole_words_in_a_line_of_kanji_and_latin():
    """The engine paces Latin and kanji in cells (a kanji is two); counted by clusters, "I love
    東京" lit wrong letters (2026-12-08)."""
    from spektr_audio import lyrics

    text = "I love 東京"
    b = stage.Block(text, 30, 2000, 400)
    for p, want in ((0.05, 1), (0.3, 6), (0.6, 6), (0.95, 9)):
        assert stage.sung_clusters(b, lyrics.snap_sweep(text, p, "word")) == want, p
    hindi = stage.Block("यह रात बहुत लंबी है", 30, 2000, 400)
    assert stage.sung_clusters(hindi, 0.5) == len(hindi.clusters) // 2   # Indian scripts: clusters already


@drawn
def test_the_list_never_reaches_into_the_song_name():
    """2026-12-09: a line scrolling out the top was drawn whole and its
    upper part ran into the song's name. Nothing of the list above its first row, mid-scroll too."""
    st = stage.Stage()
    lines = tuple(f"line number {k} of the song" for k in range(30))
    first = int(20 * 1.6)                 # the list's top: 1.6 cell rows (cells 20 px here)
    for k in range(12):
        sheet = _sheet("list", index=10 + k // 3, track="", lines=lines, repeats=(0,) * 30,
                       roman=("",) * 30)
        can = st.draw(sheet, 800, 480, (10, 20), RAMP, (0, 0, 0), 10.0 + k * 0.05, 0.05)
        assert not can.img[:first].any(), f"list ink above its top at step {k}"


@drawn
def test_the_coming_line_is_sized_before_its_turn_and_the_same_way():
    """Lyric Line sized a line in the picture it started in, up to 80 ms: now a little a picture."""
    lines = ("the first line", "a much longer second line of the song to size", "the third")
    st = stage.Stage()
    for k in range(400):
        _draw(st, _sheet("line", 0, lines=lines), now=10.0 + k * 0.03)
        if any(key[0] == lines[1] for key in st._big):
            break
    ahead = next((b for key, b in st._big.items() if key[0] == lines[1]), None)
    assert ahead is not None, "the next line was never sized ahead"
    key = next(key for key in st._big if key[0] == lines[1])
    alone = stage.Stage()
    alone.style, alone.japanese = st.style, st.japanese
    fresh = alone._fit(*key)
    assert (fresh.px, fresh.rows, fresh.ink) == (ahead.px, ahead.rows, ahead.ink)


@drawn
def test_a_big_mask_is_the_average_of_the_double_size_one():
    px = textraster._BIG + 13
    small, pad = textraster._draw("Ag", "Segoe UI", px, 800, 0)
    w, h = textraster.size("Ag", px, 800, "Segoe UI")
    assert small.shape == (h + 2 * pad, w + 2 * pad) and small.dtype == np.uint8
    edges = np.unique(small)
    assert edges[0] == 0 and edges[-1] == 255 and len(edges) > 4, "no smooth edge"
