"""Lyric Line: one lyric line at a time, as big as the screen lets it be."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from spektr_audio import config, lyrics  # noqa: E402
from spektr_audio.analysis import N_BANDS  # noqa: E402
from spektr_audio.app import Spektr  # noqa: E402
from spektr_audio.modes import Ctx, lyric_line  # noqa: E402
from spektr_audio.modes import get as get_mode  # noqa: E402
from spektr_audio.palette import BUILTIN, Palette  # noqa: E402
from spektr_audio.render import SPACE  # noqa: E402

PAL = Palette(BUILTIN["gruvbox"])
BLOCKS = "▀▄█"


def view(lines, index=0, progress=0.5, state="ready", playing=True, **kw):
    return lyrics.LyricsView(
        state, "Song - Artist", lines[index - 1] if index > 0 else "",
        lines[index] if 0 <= index < len(lines) else "",
        lines[index + 1] if index + 1 < len(lines) else "",
        progress, True, tuple(lines), 12.0, index, (0.0,) * len(lines), 200.0,
        playing, True,
    )


def ctx_for(v, w=100, h=24, state=None, dt=1 / 60, level=0.4, **kw) -> Ctx:
    bands = np.full(N_BANDS, level, dtype=np.float64)
    return Ctx(
        w=w, h=h, bands=bands, peaks=bands, bands_l=bands, bands_r=bands,
        wave=np.zeros(16), stereo=np.zeros((16, 2)), frame=0, t=1.0, dt=dt,
        energy=0.4, silent=False, palette=PAL,
        state={} if state is None else state, lyric=v, **kw,
    )


def text_of(out) -> str:
    return "\n".join(
        "".join(chr(int(x)) if x != SPACE else " " for x in row) for row in out[0]
    )


def settle(v, w=100, h=24):
    """Draw twice on the same state so any reveal has finished."""
    state: dict = {}
    for _ in range(40):
        out = lyric_line.lyric_line(ctx_for(v, w, h, state))
    return out


def test_registered_next_to_lyrics_and_desktop_only():
    from spektr_audio import modes

    names = [m.name for m in modes.MODES]
    assert names.index("Lyric Line") == names.index("Lyrics") + 1
    assert "Lyric Line" in modes.DESKTOP_ONLY
    assert get_mode("Lyric Line").group == "lyrics"


def test_a_short_line_is_drawn_in_big_blocks():
    out = settle(view(["HELLO"]))
    picture = text_of(out)
    assert any(ch in picture for ch in BLOCKS)
    assert "HELLO" not in picture, "big letters are drawn, not typed"
    rows = [r for r in picture.split("\n") if r.strip()]
    assert len(rows) >= 3, "the block font is at least three rows tall"


def test_only_the_current_line_is_drawn():
    out = settle(view(["first line", "second line", "third line"], index=1))
    picture = text_of(out)
    for word in ("first", "third"):
        assert word not in picture.lower()


def test_a_long_line_steps_down_to_plain_text():
    line = "this is a very long line of a song that will never fit in blocks at all"
    out = settle(view([line]), w=60)
    picture = text_of(out)
    assert "this is a very long line" in picture
    assert not any(ch in picture for ch in BLOCKS)


def test_accents_are_dropped_in_blocks_but_kept_in_plain_text():
    big = text_of(settle(view(["café"])))
    assert any(ch in big for ch in BLOCKS)
    plain = text_of(settle(view(["café con leche y algo mas que no cabe en bloques nunca"]), w=50))
    assert "café" in plain


def test_unknown_glyphs_fall_back_to_plain_text():
    picture = text_of(settle(view(["Привет"])))
    assert "Привет" in picture
    assert not any(ch in picture for ch in BLOCKS)


def test_wide_characters_are_drawn_and_never_break_the_row():
    from spektr_audio import lyrictext as LT

    out = settle(view(["こんにちは"]))
    assert "こんにちは" in text_of(out).replace(LT.ZWSP, "")
    codes, cidx = out
    for y, x in zip(*np.nonzero(codes == ord(LT.ZWSP))):
        assert LT.is_wide(chr(codes[y, x - 1])) and cidx[y, x] == cidx[y, x - 1]


def test_a_wide_line_wraps_by_cells_and_stays_whole_at_every_width():
    from spektr_audio import lyrictext as LT

    for w in range(20, 80):
        codes, cidx = settle(view(["こんにちは世界" * 5]), w, 24)
        for y in range(codes.shape[0]):
            for x in range(w):
                c = chr(codes[y, x])
                if c == LT.ZWSP:
                    assert x > 0 and LT.is_wide(chr(codes[y, x - 1])), (w, y, x)
                elif LT.is_wide(c):
                    assert x + 1 < w and codes[y, x + 1] == ord(LT.ZWSP), (w, y, x)


def test_korean_and_chinese_are_drawn_too():
    from spektr_audio import lyrictext as LT

    for line in ("안녕하세요 세계", "你好，世界"):
        assert line in text_of(settle(view([line]))).replace(LT.ZWSP, "")


def test_cyrillic_and_greek_are_drawn_in_plain_type():
    for line in ("Привет, мир", "Γειά σου κόσμε"):
        assert line in text_of(settle(view([line])))


def test_rows_never_overflow_the_screen():
    for w, h in ((20, 6), (24, 8), (40, 12), (80, 24), (200, 60)):
        for line in ("HI", "never gonna give you up", "x" * 300, ""):
            out = settle(view([line]), w, h)
            assert out[0].shape == (h, w) == out[1].shape


def test_too_small_draws_nothing():
    out = lyric_line.lyric_line(ctx_for(view(["HI"]), 10, 3))
    assert (out[0] == SPACE).all()


def test_messages_when_there_are_no_lyrics():
    for state, words in (("off", "off"), ("waiting", "Waiting"),
                         ("searching", "Looking"), ("none", "No lyrics")):
        out = lyric_line.lyric_line(ctx_for(lyrics.LyricsView(state, None)))
        assert words in text_of(out)


def test_the_sweep_lights_the_sung_letters():
    lines = ["ABCDEF"]
    early = settle(view(lines, progress=0.1))[1]
    late = settle(view(lines, progress=0.95))[1]
    lit_early = int((early > 0).sum())
    assert int(late.sum()) > int(early.sum()), (lit_early, int(late.sum()))


def test_the_line_reveals_when_it_changes_and_the_first_one_is_simply_there():
    state: dict = {}
    lines = ["ONE", "TWO"]
    first = lyric_line.lyric_line(ctx_for(view(lines, 0), state=state))
    assert int((first[0] != SPACE).sum()) > 0, "the very first line is not hidden"
    changed = lyric_line.lyric_line(ctx_for(view(lines, 1), state=state))
    settled = settle(view(lines, 1))
    assert int(changed[1].sum()) < int(settled[1].sum()), "a new line fades in"


def test_paused_says_so_and_is_dimmer():
    playing = settle(view(["HELLO"], playing=True))
    paused = settle(view(["HELLO"], playing=False))
    assert "paused" in text_of(paused)
    assert int(paused[1].sum()) < int(playing[1].sum())


def test_a_blank_line_shows_the_dots():
    out = settle(view(["a", "", "b"], index=1))
    assert "●" in text_of(out)


def test_before_the_first_line_shows_the_dots_and_no_text():
    v = view(["a", "b"], index=-1)
    out = settle(v)
    assert "●" in text_of(out)


def test_shuffle_skips_now_line_until_the_lookup_is_on(tmp_path):
    async def run() -> None:
        app = Spektr(settings=config.Settings(shuffle_scope="modes"), config_dir=tmp_path)
        async with app.run_test(size=(80, 24)):
            assert "Lyric Line" in app.viz.mode_names
            assert "Lyric Line" not in app._shuffle_candidates()
            app.settings.lyrics_lookup = True
            assert "Lyric Line" in app._shuffle_candidates()

    asyncio.run(run())


def test_the_app_looks_words_up_while_now_line_is_on_screen(tmp_path):
    async def run() -> None:
        app = Spektr(settings=config.Settings(lyrics_lookup=True), config_dir=tmp_path)
        async with app.run_test(size=(80, 24)):
            app.viz.set_mode("Lyric Line")
            assert app._lyrics_wanted()
            app.viz.set_mode("Lyrics")
            assert app._lyrics_wanted()
            app.viz.set_mode("Bars")
            assert not app._lyrics_wanted()

    asyncio.run(run())


# ── the backdrop setting ─────────────────────────────────────────────────────

def _draw(backdrop, level=0.4, lines=("never gonna give you up",), w=100, h=24, **kw):
    state: dict = {}
    for _ in range(40):
        out = lyric_line.lyric_line(ctx_for(view(list(lines), **kw), w, h, state,
                                            level=level, backdrop=backdrop))
    return out


SHADE = ord("░")


def test_black_is_the_default_and_draws_no_bars():
    assert config.Settings().lyric_line_backdrop == "black"
    codes, _ = _draw("black")
    assert not (codes == SHADE).any()
    out = lyric_line.lyric_line(ctx_for(view(["HI"])))             # no backdrop given at all
    assert not (out[0] == SHADE).any()


def test_spectrum_draws_faint_bars_and_never_touches_the_words():
    black, black_x = _draw("black")
    spec, spec_x = _draw("spectrum")
    bars = spec == SHADE
    assert bars.any()
    text = black != SPACE
    assert (spec[text] == black[text]).all() and (spec_x[text] == black_x[text]).all()
    assert (black[bars] == SPACE).all()                             # bars only fill empty cells


def test_the_bars_are_dimmer_than_the_words_and_follow_the_music():
    spec, spec_x = _draw("spectrum", level=0.4)
    words = (spec != SPACE) & (spec != SHADE)
    bars = spec == SHADE
    assert spec_x[bars].max() < spec_x[words].min()
    quiet = (_draw("spectrum", level=0.1)[0] == SHADE).sum()
    loud = (_draw("spectrum", level=0.8)[0] == SHADE).sum()
    assert loud > quiet > 0
    assert (_draw("spectrum", level=0.0)[0] == SHADE).sum() == 0


def test_the_backdrop_shows_in_a_gap_and_between_the_words_of_plain_type():
    gap, _ = _draw("spectrum", lines=("",))
    assert (gap == SHADE).any()
    black, _ = _draw("black", lines=("Привет мир как дела",))
    spec, _ = _draw("spectrum", lines=("Привет мир как дела",))
    row = int(np.flatnonzero((black == ord("П")).any(axis=1))[0])
    inside = slice(int(np.flatnonzero(black[row] != SPACE)[0]), int(np.flatnonzero(black[row] != SPACE)[-1]))
    between = (black[row, inside] == SPACE) & (spec[row, inside] == SHADE)
    assert between.any(), "the gaps between words should show the bars"


def test_messages_have_no_backdrop():
    out = lyric_line.lyric_line(ctx_for(lyrics.LyricsView("off", None), backdrop="spectrum"))
    assert not (out[0] == SHADE).any()


def test_the_backdrop_stays_on_the_screen_at_every_size():
    for w, h in ((20, 6), (24, 8), (40, 12), (80, 24), (200, 60), (400, 100)):
        codes, cidx = _draw("spectrum", w=w, h=h)
        assert codes.shape == (h, w) == cidx.shape


def test_the_widget_hands_the_setting_to_the_mode(tmp_path):
    seen: list[str] = []
    real = get_mode("Lyric Line")
    original = real.fn

    def spy(ctx):
        seen.append(ctx.backdrop)
        return original(ctx)

    async def run() -> None:
        app = Spektr(settings=config.Settings(lyric_line_backdrop="spectrum", fps=15), config_dir=tmp_path)
        async with app.run_test(size=(80, 24)) as pilot:
            app.viz.set_mode("Lyric Line")
            await pilot.pause(0.5)
            app._set_lyric_line_backdrop("black")
            await pilot.pause(0.5)

    object.__setattr__(real, "fn", spy)          # the registered mode is frozen
    try:
        asyncio.run(run())
    finally:
        object.__setattr__(real, "fn", original)
    assert "spectrum" in seen and "black" in seen


# ── the font ────────────────────────────────────────────────────────────────

BOXES = "┌┐└┘│─├┤┬┴╔╗╚╝║═╦╩"


def drawn_in(font, lines=("HELLO",), w=100, h=24, **kw):
    state: dict = {}
    for _ in range(40):
        out = lyric_line.lyric_line(ctx_for(view(list(lines), **kw), w, h, state, lyric_line_font=font))
    return out


def test_pixel_is_the_default_font():
    assert config.Settings().lyric_line_font == "pixel"
    assert any(ch in text_of(drawn_in("pixel")) for ch in BLOCKS)


def test_an_art_font_draws_the_line_in_its_own_letters():
    picture = text_of(drawn_in("calvin-s"))
    assert any(ch in picture for ch in BOXES)
    assert not any(ch in picture for ch in BLOCKS)


def test_every_font_draws_something_different_from_pixel():
    pixel = drawn_in("pixel", w=200, h=50)[0]
    for font in config.LYRIC_LINE_FONTS[1:-1]:
        codes = drawn_in(font, w=200, h=50)[0]
        assert (codes != SPACE).any(), font
        assert not np.array_equal(codes, pixel), f"{font} drew the pixel font"


def test_a_line_too_big_for_the_font_drops_to_the_pixel_font():
    picture = text_of(drawn_in("colossal", ["HELLO THERE MY OLD FRIEND"], w=80, h=24))
    assert any(ch in picture for ch in BLOCKS) and "88" not in picture


def test_plain_is_ordinary_type():
    picture = text_of(drawn_in("plain"))
    assert "HELLO" in picture and not any(ch in picture for ch in BLOCKS)


def test_a_line_the_font_cannot_spell_drops_to_pixel():
    picture = text_of(drawn_in("adome", ["TAKE 5"], w=200, h=50))      # Adome has no digits
    assert any(ch in picture for ch in BLOCKS)


def test_a_colour_font_paints_the_cells_behind_its_letters():
    out = drawn_in("adome", w=120, h=30)
    assert len(out) == 3 and (out[2] > 0).any()
    assert len(drawn_in("calvin-s")) == 2                           # a FIGlet font has no paper


def test_the_backdrop_leaves_a_colour_fonts_cells_alone():
    black = drawn_in("adome", w=120, h=30, backdrop="black")
    spec = drawn_in("adome", w=120, h=30, backdrop="spectrum")
    paper = black[2] > 0
    assert paper.any()
    assert (spec[0][paper] == black[0][paper]).all() and (spec[2][paper] == black[2][paper]).all()


def test_the_sweep_lights_the_sung_letters_in_an_art_font():
    early = drawn_in("calvin-s", ["ABCDEF"], progress=0.1)[1]
    late = drawn_in("calvin-s", ["ABCDEF"], progress=0.95)[1]
    assert int(late.sum()) > int(early.sum())


def test_an_art_line_rises_into_place_when_it_changes():
    state: dict = {}
    lines = ["ONE", "TWO"]
    lyric_line.lyric_line(ctx_for(view(lines, 0), state=state, lyric_line_font="ansi-shadow"))
    changed = lyric_line.lyric_line(ctx_for(view(lines, 1), state=state, lyric_line_font="ansi-shadow"))
    settled = drawn_in("ansi-shadow", lines, index=1)

    def top(out):
        return int(np.flatnonzero((out[0] != SPACE).any(axis=1))[0])

    assert top(changed) > top(settled), "the new line starts low"
    assert int(changed[1].sum()) < int(settled[1].sum()), "and dim"


def test_art_rows_never_overflow_the_screen():
    for font in ("colossal", "def-leppard", "acidtronics", "terrace"):
        for w, h in ((60, 20), (100, 24), (200, 50)):
            out = drawn_in(font, ["never gonna give you up never gonna let you down"], w=w, h=h)
            assert out[0].shape == (h, w), (font, w, h)


def test_the_widget_hands_the_font_to_the_mode(tmp_path):
    seen: list[str] = []
    real = get_mode("Lyric Line")
    original = real.fn

    def spy(ctx):
        seen.append(ctx.lyric_line_font)
        return original(ctx)

    async def run() -> None:
        app = Spektr(settings=config.Settings(lyric_line_font="graffiti", fps=15), config_dir=tmp_path)
        async with app.run_test(size=(80, 24)) as pilot:
            app.viz.set_mode("Lyric Line")
            await pilot.pause(0.5)
            app._set_lyric_line_font("adome")
            await pilot.pause(0.5)

    object.__setattr__(real, "fn", spy)
    try:
        asyncio.run(run())
    finally:
        object.__setattr__(real, "fn", original)
    assert "graffiti" in seen and "adome" in seen


def test_barebones_draws_a_new_line_in_place_with_no_rise():
    state: dict = {}
    lines = ["ONE", "TWO"]
    lyric_line.lyric_line(ctx_for(view(lines, 0), state=state, bare=True))
    changed = lyric_line.lyric_line(ctx_for(view(lines, 1), state=state, bare=True))
    settled = settle(view(lines, 1))
    assert np.array_equal(changed[0], settled[0]) and np.array_equal(changed[1], settled[1])
