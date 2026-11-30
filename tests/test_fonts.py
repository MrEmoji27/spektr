"""The art fonts behind Lyric Line: the FIGlet and TheDraw readers, and the fonts shipped with spektr."""

from __future__ import annotations

import struct
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from spektr_audio import config, fonts  # noqa: E402
from spektr_audio.fonts import Figlet, TheDraw  # noqa: E402

REQUIRED = list(range(32, 127)) + [196, 214, 220, 228, 246, 252, 223]


def flf(glyphs: dict, height: int = 2, old: int = 0, full: int | None = None,
        sig: str = "flf2a$", mark: str = "@", tagged=()) -> Figlet:
    """A FIGlet font built in the test: every required character a blank unless given."""
    head = f"{sig} {height} {height} 10 {old} 1" + ("" if full is None else f" 0 {full} 0")
    lines = [head, "a font made for a test"]

    def glyph(rows):
        return [r + mark for r in rows[:-1]] + [rows[-1] + mark + mark]

    for code in REQUIRED:
        lines += glyph(glyphs.get(chr(code), [" "] * height))
    for tag, rows in tagged:
        lines.append(f"{tag}  A TAGGED CHARACTER")
        lines += glyph(rows)
    return Figlet("\n".join(lines).encode("utf-8"))


def text(art) -> list[str]:
    return ["".join(chr(c) for c in row) for row in art.chars]


AB = {"A": ["A ", "A "], "B": [" B", " B"]}


# ── FIGlet: how glyphs are joined ──────────────────────────────────────────

def test_full_width_puts_the_glyphs_side_by_side():
    assert text(flf(AB, old=-1).render("AB")) == ["A  B", "A  B"]


def test_kerning_slides_them_together_until_they_touch():
    assert text(flf(AB, old=0).render("AB")) == ["AB", "AB"]


def test_smushing_overlaps_one_column_more_where_the_rule_allows():
    bars = {"A": ["A|", "A|"], "B": ["|B", "|B"]}
    assert text(flf(bars, old=1).render("AB")) == ["A|B", "A|B"]      # equal characters
    assert text(flf(bars, old=0).render("AB")) == ["A||B", "A||B"]    # kerning only touches


def test_a_hardblank_holds_its_column_and_prints_as_a_blank():
    held = {"A": ["A$", "A$"], "B": ["$B", "$B"]}
    assert text(flf(held, old=1).render("AB")) == ["A  B", "A  B"]
    assert text(flf(held, full=128 | 1 | 32).render("AB")) == ["A B", "A B"]  # the hardblank rule merges two
    assert flf(held, old=1 | 32).layout == 128 | 1                # as in figlet: the old field cannot ask for it


def test_universal_smushing_lets_the_later_letter_win():
    assert text(flf({"A": ["AX", "AX"], "B": ["YB", "YB"]}, full=128).render("AB")) == ["AYB", "AYB"]


def test_one_column_glyphs_are_never_smushed():
    assert text(flf({"I": ["|", "|"]}, full=128).render("II")) == ["||", "||"]


@pytest.mark.parametrize("rule, left, right, out", [
    (2, "_", "|", "|"), (2, "/", "_", "/"),            # an underscore gives way
    (4, "|", "/", "/"), (4, "{", "<", "<"),            # the higher class wins
    (8, "[", "]", "|"), (8, ")", "(", "|"),            # opposite brackets become a bar
    (16, "/", "\\", "|"), (16, "\\", "/", "Y"), (16, ">", "<", "X"),
    (1, "a", "b", None), (4, "|", "|", None),
])
def test_each_smushing_rule(rule, left, right, out):
    font = flf({}, full=128 | rule)
    assert font._smush(left, right, 2, 2) == out


def test_the_layout_comes_from_the_old_field_when_there_is_no_full_one():
    assert flf({}, old=-1).layout == 0
    assert flf({}, old=0).layout == 64
    assert flf({}, old=15).layout == 128 | 15
    assert flf({}, old=-1, full=64 | 8192).layout == 64          # the vertical bits are not ours


# ── FIGlet: reading the file ───────────────────────────────────────────────

def test_endmarks_are_cut_and_the_glyph_keeps_its_own_trailing_spaces():
    font = flf({"A": ["A  ", "AA "]}, mark="#")
    assert font.glyphs["A"] == ["A  ", "AA "]


def test_carriage_returns_and_spaces_after_the_endmark_are_not_the_glyph():
    raw = "flf2a$ 1 1 4 0 0\n" + "".join(" @@  \r\n" if c != 65 else "AA@@ \r\n" for c in REQUIRED)
    assert Figlet(raw.encode()).glyphs["A"] == ["AA"]


def test_code_tagged_characters_are_read_in_decimal_hex_and_octal():
    font = flf({}, height=1, tagged=[("233", ["e'"]), ("0x00EA", ["e^"]), ("0353", ["e:"]), ("-5", ["no"])])
    assert font.glyphs["é"] == ["e'"] and font.glyphs["ê"] == ["e^"] and font.glyphs["ë"] == ["e:"]
    assert font.has("é")


def test_a_toilet_font_may_have_no_hardblank():
    font = flf({"A": ["A$", "A$"]}, sig="tlf2a")
    assert font.hardblank is None
    assert text(font.render("A")) == ["A$", "A$"]              # a dollar sign is just a dollar sign


def test_a_file_that_is_not_a_font_is_refused():
    with pytest.raises(ValueError):
        Figlet(b"hello\nworld\n")


def test_every_column_belongs_to_one_letter_in_order():
    art = flf({"A": ["AA", "AA"], "B": ["BB", "BB"]}, old=-1).render("AB A")
    assert len(art.owner) == art.width
    assert list(art.owner) == sorted(art.owner)
    assert art.owner[0] == 0 and art.owner[-1] == 3


def test_blank_rows_and_columns_are_trimmed_from_the_edges():
    art = flf({"A": ["   ", " A ", "   "]}, height=3, old=-1).render("A")
    assert text(art) == ["A"]


# ── spelling a line in a font ──────────────────────────────────────────────

CAPS = {"A": ["A", "A"], "B": ["B", "B"], "E": ["E", "E"], "'": ["'", " "]}


def test_a_missing_lower_case_letter_borrows_the_capital():
    assert fonts.prepare("ab", flf(CAPS, old=-1)) == "AB"


def test_a_missing_accent_is_dropped_but_a_drawn_one_is_kept():
    assert fonts.prepare("é", flf(CAPS, old=-1)) == "E"
    accented = flf(CAPS, old=-1, height=2, tagged=[("233", ["e'", "  "])])
    assert fonts.prepare("é", accented) == "é"


def test_missing_punctuation_is_left_out_and_typographic_marks_find_their_twin():
    assert fonts.prepare("A! B?", flf(CAPS, old=-1)) == "A B"
    assert fonts.prepare("A’B", flf(CAPS, old=-1)) == "A'B"


def test_a_missing_letter_or_digit_means_the_font_cannot_spell_it():
    assert fonts.prepare("ABC", flf(CAPS, old=-1)) is None
    assert fonts.prepare("A1", flf(CAPS, old=-1)) is None
    assert fonts.prepare("  ", flf(CAPS, old=-1)) is None


def test_a_blank_glyph_does_not_count_as_a_letter():
    assert not flf({"A": ["$ ", "  "]}, old=-1).has("A")
    assert flf({}, old=-1).has(" ")


# ── TheDraw ────────────────────────────────────────────────────────────────

def tdf(glyphs: dict, kind: int = 2, spacing: int = 1) -> bytes:
    """A TheDraw font file with one font in it, built in the test."""
    data, offsets = b"", [0xFFFF] * 94
    for ch, rows in glyphs.items():
        offsets[ord(ch) - 33] = len(data)
        body = b"\r".join(
            b"".join(bytes([c, a]) if kind == 2 else bytes([c]) for c, a in row) for row in rows
        )
        data += bytes([max(len(r) for r in rows), len(rows)]) + body + b"\0"
    name = b"Test"
    record = (b"\x55\xaa\x00\xff" + bytes([len(name)]) + name.ljust(12, b"\0") + bytes(4)
              + bytes([kind, spacing]) + struct.pack("<H", len(data)) + struct.pack("<94H", *offsets) + data)
    return b"\x13TheDraw FONTS file\x1a" + record


FULL, TOP = 0xDB, 0xDF


def test_thedraw_letters_are_read_from_code_page_437():
    font = TheDraw(tdf({"A": [[(FULL, 0x07), (TOP, 0x07)]]}))
    assert text(font.render("A")) == ["█▀"]


def test_thedraw_colours_become_shades_ranked_by_brightness():
    font = TheDraw(tdf({"A": [[(FULL, 0x01), (FULL, 0x09), (FULL, 0x0F)]]}))
    ink = font.render("A").ink[0]
    assert ink[0] < ink[1] < ink[2] == 1.0
    assert ink[0] >= 0.45                                        # the darkest colour is still visible


def test_a_thedraw_cell_with_a_colour_behind_becomes_one_character():
    font = TheDraw(tdf({"A": [[(0x20, 0x40), (TOP, 0x40), (0xB0, 0x4F), (FULL, 0x0F)]]}))
    art = font.render("A")
    assert text(art) == ["█▄▓█"]                  # a painted blank is a block, black ink is turned over
    assert art.ink[0, 0] == art.ink[0, 1] > 0     # both in the colour that was behind
    assert art.ink[0, 3] == 1.0


def test_thedraw_letters_are_spaced_and_a_space_has_a_width():
    font = TheDraw(tdf({"A": [[(FULL, 7)] * 3], "B": [[(FULL, 7)] * 3]}, spacing=2))
    assert font.render("AB").width == 3 + 2 + 3
    assert font.render("A B").width == 3 + 2 + font.space + 2 + 3
    assert font.space >= 2


def test_a_block_thedraw_font_has_no_colours_to_read():
    font = TheDraw(tdf({"A": [[(FULL, 0), (FULL, 0)]]}, kind=1))
    assert text(font.render("A")) == ["██"]


def test_an_outline_thedraw_font_and_a_stranger_file_are_refused():
    with pytest.raises(ValueError):
        TheDraw(tdf({"A": [[(ord("A"), 0)]]}, kind=0))
    with pytest.raises(ValueError):
        TheDraw(b"x" * 300)


def test_thedraw_fonts_have_no_punctuation_so_it_is_left_out():
    font = TheDraw(tdf({"H": [[(FULL, 7)]], "I": [[(FULL, 7)]]}))
    assert fonts.prepare("Hi!", font) == "HI"
    assert fonts.prepare("Hi 2", font) is None


# ── the fonts spektr ships ─────────────────────────────────────────────────

ART = [k for k in config.LYRIC_LINE_FONTS if k not in ("pixel", "plain")]


def test_the_setting_offers_pixel_every_bundled_font_and_plain():
    assert config.LYRIC_LINE_FONTS[0] == "pixel" and config.LYRIC_LINE_FONTS[-1] == "plain"
    assert ART == list(fonts.FONTS)
    assert len(config.LYRIC_LINE_FONTS) - 1 == 22                # pixel and 21 art fonts, then plain


def test_every_font_file_is_registered_and_every_registered_font_is_a_file():
    files = {p.name for p in fonts.HERE.iterdir() if p.suffix in (".flf", ".tlf", ".tdf")}
    registered = {f for _, f in fonts.FONTS.values()} | {f for _, f in fonts.BANNER_FONTS.values()}
    assert files == registered


@pytest.mark.parametrize("key", ART)
def test_every_bundled_font_reads_and_spells_a_lyric(key):
    font = fonts.load(key)
    assert font is not None, key
    spelled = fonts.prepare("Never gonna give you up", font)
    assert spelled, key
    art = fonts.render(key, spelled)
    assert art is not None and 1 <= art.height <= 16, key
    assert len(art.owner) == art.width
    assert (art.chars != fonts.SPACE).any()


def test_an_unknown_font_key_is_no_font():
    assert fonts.load("comic-sans") is None


def test_the_fonts_are_packaged_with_the_wheel_and_the_exe():
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert '"spektr_audio.fonts"' in pyproject and "*.flf" in pyproject and "*.tdf" in pyproject
    spec = (ROOT / "packaging" / "spektr.spec").read_text(encoding="utf-8")
    assert 'collect_data_files("spektr_audio.fonts"' in spec
    assert "*.ttf" in pyproject                       # the real-text faces; only Windows' exe takes them
    assert '[] if sys.platform == "win32" else ["*.ttf"]' in spec


def test_each_figlet_font_keeps_its_credits():
    for key, (_, name) in fonts.FONTS.items():
        if name.endswith(".tdf"):
            continue
        head = (fonts.HERE / name).read_bytes().split(b"\n", 1)[0].split()
        assert int(head[5]) >= 1, key                            # the comment block is still there


def test_shades_are_floats_in_range():
    art = fonts.render("acidtronics", fonts.prepare("Hello", fonts.load("acidtronics")))
    assert np.all((art.ink >= 0) & (art.ink <= 1))
    assert not hasattr(art, "paper")              # nothing paints the cell behind
