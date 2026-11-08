"""Bootleg: a netrunner's terminal. The line is cut out of a live log, and the word being said burns."""

from __future__ import annotations

import dataclasses

import numpy as np
import pytest
from test_lyric_line import PAL, ctx_for, text_of, view

import spektr_audio.modes as M
from spektr_audio import __version__
from spektr_audio import lyrictext as LT
from spektr_audio.render import SPACE

BLOCKS = "▀▄█"
MODE = M.get("Bootleg")
BOOTED = 240


def run(v, w=100, h=28, frames=BOOTED, beat=True, bare=False, views=None):
    """Draw ``frames`` frames at 30 fps over one state; returns the last picture and the state."""
    state: dict = {}
    out = None
    for k in range(frames):
        t = k / 30
        extra = dict(tempo_bpm=120.0, beat_phase=(t * 2) % 1.0, beat_in_bar=int(t * 2) % 4) if beat else {}
        ctx = ctx_for(views(k) if views else v, w, h, state, dt=1 / 30, bare=bare, **extra)
        ctx.t = t
        out = MODE.fn(ctx)
    return out, state.get(("bootleg", w, h))


def hot_cells(out, w=100, h=28):
    """The (row, col) cells inside the window at the top of the colour ramp: where a word burns."""
    codes, cidx = out
    floor = int(PAL.indices(np.array([0.95]))[0])
    inner = (cidx[2 : h - 3, 2 : w - 30] >= floor) & (codes[2 : h - 3, 2 : w - 30] != SPACE)
    return {(int(y) + 2, int(x) + 2) for y, x in zip(*np.nonzero(inner))}


def art_rows(picture: str) -> list[str]:
    """The rows of the main window that hold the font's letters, without the frame, the log or the underline.

    With zones (a window 18 rows or more), only the words' band: between the PAYLOAD and SIGNAL TRACE
    dividers."""
    inner = [r.split("║")[1] for r in picture.split(chr(10)) if r.count("║") >= 2]
    top = next((i for i, r in enumerate(inner) if "[ PAYLOAD ]" in r), None)
    foot = next((i for i, r in enumerate(inner) if "[ SIGNAL TRACE ]" in r), None)
    if top is not None and foot is not None:
        inner = inner[top + 1: foot]
    return [r for r in inner if r.strip() and ">>" not in r and "@netwatch" not in r and "━" not in r]


def art_blocks(picture: str) -> int:
    """How many rows of letters the line was wrapped into: runs of inked rows in the words' band."""
    inner = [r.split("║")[1] for r in picture.split(chr(10)) if r.count("║") >= 2]
    top = next((i for i, r in enumerate(inner) if "[ PAYLOAD ]" in r), -1)
    foot = next((i for i, r in enumerate(inner) if "[ SIGNAL TRACE ]" in r), len(inner))
    runs, inside = 0, False
    for r in inner[top + 1: foot]:
        ink = bool(r.strip()) and ">>" not in r and "━" not in r
        runs += ink and not inside
        inside = ink
    return runs


def test_registered_after_lyric_line_and_on_android_too():
    names = [m.name for m in M.MODES]
    assert names.index("Bootleg") == names.index("Lyric Line") + 1
    assert "Bootleg" not in M.DESKTOP_ONLY, "the lyric modes run on Android since 2026-11-04"
    assert "Bootleg" in M.LYRIC_MODES
    assert MODE.group == "lyric"


# ── the jack-in ──────────────────────────────────────────────────────────────

def test_it_boots_first_on_the_song_and_then_the_terminal_comes_up():
    v = view(["HELLO WORLD", "second"])
    early = text_of(run(v, frames=40)[0])
    assert f"BOOTLEG ICEBREAKER {__version__}" in early
    assert "zemo [ADMIN]" in early
    assert "Song - Artist" in early, "the song is the target"
    assert "NETRUN//BOOTLEG" not in early
    late = text_of(run(v)[0])
    assert "ICEBREAKER" not in late
    assert "NETRUN//BOOTLEG" in late and "zemo@netwatch" in late


def test_the_jack_in_reads_the_lyric_lookup():
    ready = text_of(run(view(["a", "b", "c"]), frames=100)[0])
    assert "ICE LAYERS" in ready and "3 lines" in ready and "LOCKED" in ready
    searching = text_of(run(view(["a"], state="searching"), frames=100)[0])
    assert "SCANNING" in searching
    off = text_of(run(view(["a"], state="off"), frames=100)[0])
    assert "LOCKED" in off


def test_the_jack_in_ends_in_access_granted():
    out, st = run(view(["HELLO"]), frames=100)
    assert "ACCESS GRANTED" in text_of(out) or st["boot"] is None


def test_a_new_song_boots_again():
    first = view(["HELLO"])
    second = dataclasses.replace(first, track="Other Song - Other Artist")
    state: dict = {}
    seen = []
    for k in range(BOOTED + 120):
        t = k / 30
        v = first if k < BOOTED else second
        ctx = ctx_for(v, 100, 28, state, dt=1 / 30, tempo_bpm=120.0, beat_phase=(t * 2) % 1.0, beat_in_bar=int(t * 2) % 4)
        ctx.t = t
        seen.append(text_of(MODE.fn(ctx)))
    assert "ICEBREAKER" not in seen[BOOTED - 1]
    assert any("ICEBREAKER" in s and "Other Song" in s for s in seen[BOOTED:])


def test_a_bare_snapshot_skips_the_boot():
    out, _ = run(view(["HELLO"]), frames=2, bare=True)
    assert "ICEBREAKER" not in text_of(out)


# ── the terminal ─────────────────────────────────────────────────────────────

def test_a_line_is_drawn_in_the_one_fixed_font():
    picture = text_of(run(view(["HELLO WORLD"], progress=0.1))[0])
    assert sum(0x2800 < ord(c) <= 0x28FF for c in picture) > 40, "Geist Mono: a typeface, in braille dots"
    assert "HELLO" not in picture.replace('exec "HELLO"', "").replace('exec "hello"', ""), "drawn, not typed"
    small = text_of(run(view(["HELLO WORLD"], progress=0.1), w=190, h=50)[0])
    assert [r.strip() for r in art_rows(small)] == [r.strip() for r in art_rows(picture)], \
        "the size does not follow the window"
    assert 3 <= len(art_rows(small)) <= 5, "a few rows tall, no more"


def test_plain_is_the_terminals_own_text(monkeypatch):
    monkeypatch.setenv("SPEKTR_BOOTLEG_FONT", "plain")
    picture = text_of(run(view(["HELLO WORLD"], progress=0.1))[0])
    assert "HELLO WORLD" in picture, "typed, not drawn"
    assert not art_rows(picture) or not any(0x2800 < ord(c) <= 0x28FF for r in art_rows(picture) for c in r)


def test_the_fonts_shaded_paper_is_not_drawn():
    """Some fonts (Pagga) fill the gaps between their letters with ░. Lit, every word sits in a grey box."""
    for line in ("HELLO WORLD", "we drove all night to find the static"):
        art = art_rows(text_of(run(view([line], progress=0.4), w=190, h=50)[0]))
        assert art and not any("░" in r for r in art), line


def test_the_letters_sit_in_the_middle_of_the_window():
    rows = art_rows(text_of(run(view(["HELLO WORLD"], progress=0.1))[0]))
    left = min(len(r) - len(r.lstrip()) for r in rows)
    right = min(len(r) - len(r.rstrip()) for r in rows)
    assert abs(left - right) <= 1, (left, right)


def test_a_word_too_wide_for_the_font_falls_back_to_plain_type():
    picture = text_of(run(view(["SUPERCALIFRAGILISTIC"], progress=0.1), w=70, h=24)[0])
    assert "SUPERCALIFRAGILISTIC" in picture and "SSS" not in picture


def test_the_line_is_swept_as_it_is_sung_karaoke_style():
    """The sung part burns, the rest waits dim, and the fire runs on along the line."""
    early = run(view(["HELLO WORLD"], progress=0.1))[0]
    late = run(view(["HELLO WORLD"], progress=0.9))[0]
    letters = lambda out: {c for c in hot_cells(out) if out[0][c] != ord("━")}  # noqa: E731
    a, b = letters(early), letters(late)
    assert a and b, "something is lit"
    assert len(b) > 3 * len(a), "more of the line is lit as the song goes on"
    assert len(a & b) >= 0.9 * len(a), "what was sung stays lit"
    left = lambda cells: min(x for _, x in cells)  # noqa: E731
    assert left(a) == left(b), "the sweep starts where the line starts"
    assert 'exec "' in text_of(early) and "hello" in text_of(early).lower()
    assert "world" in text_of(late).lower().split("exec")[-1]


def test_the_word_being_said_is_underlined():
    picture = text_of(run(view(["HELLO WORLD"], progress=0.1))[0])
    assert "━" in picture


def test_an_unsynced_line_burns_whole():
    v = dataclasses.replace(view(["HELLO WORLD"], progress=0.5), synced=False)
    out = run(v)[0]
    synced = run(view(["HELLO WORLD"], progress=0.1))[0]
    assert len(hot_cells(out)) > 1.5 * len(hot_cells(synced)), "no word timing: the whole line is lit"
    assert 'exec "hello world"' in text_of(out).lower()


def test_the_spectrum_is_a_panel_on_the_side():
    picture = text_of(run(view(["HELLO"]), w=110, h=30)[0])
    assert "SPECTRUM//RAM" in picture and "BREACH TIME 03:08" in picture
    assert picture.count("|") > 20, "htop meters, one per row"
    narrow = text_of(run(view(["HELLO"]), w=60, h=24)[0])
    assert "SPECTRUM//RAM" not in narrow and "NETRUN//BOOTLEG" in narrow


def test_the_log_scrolls_one_row_on_every_beat():
    v = view(["HELLO"])
    state: dict = {}
    seen = []
    for k in range(BOOTED + 30):
        t = k / 30
        ctx = ctx_for(v, 100, 28, state, dt=1 / 30, tempo_bpm=120.0, beat_phase=(t * 2) % 1.0, beat_in_bar=0)
        ctx.t = t
        MODE.fn(ctx)
        seen.append(state[("bootleg", 100, 28)]["grid"].copy())
    moves = [k for k in range(BOOTED, len(seen)) if not np.array_equal(seen[k], seen[k - 1])]
    assert moves, "a beat prints a log line"
    k = moves[0]
    assert np.array_equal(seen[k][:-1], seen[k - 1][1:]), "old lines move up one row"


def test_the_log_names_the_admin():
    _, st = run(view(["HELLO"]), frames=BOOTED + 240)
    log = "\n".join("".join(map(chr, row)) for row in st["grid"])
    assert "runner zemo [ADMIN]" in log


def test_no_lyrics_leaves_the_log_running_and_says_why():
    picture = text_of(run(view(["x"], state="none"))[0])
    assert "[ WARN ] No lyrics found" in picture
    assert ">>" in picture, "the log is still running"


def test_lookup_off_says_so():
    assert "Lyrics lookup is off" in text_of(run(view(["x"], state="off"))[0])


def test_a_long_line_wraps_into_rows_of_the_font():
    line = "this is a long line that wraps around"
    picture = text_of(run(view([line]), w=113, h=34)[0])
    assert art_blocks(picture) >= 2, "two or more rows of letters"


def test_the_wait_before_the_first_line_is_a_loader_bar():
    picture = text_of(run(view(["a", "b"], index=-1, progress=0.3))[0])
    assert "AWAITING NEXT PACKET" in picture and "█" in picture


def test_a_paused_song_says_so_at_the_prompt():
    assert "II paused" in text_of(run(view(["HELLO"], playing=False))[0])


def test_wide_characters_never_break_the_row():
    codes, cidx = run(view(["こんにちは"]))[0]
    assert "こんにちは" in text_of((codes, cidx)).replace(LT.ZWSP, "")
    for y, x in zip(*np.nonzero(codes == ord(LT.ZWSP))):
        assert LT.is_wide(chr(codes[y, x - 1])) and cidx[y, x] == cidx[y, x - 1]


def test_too_small_draws_nothing():
    codes, _ = run(view(["HELLO"]), w=12, h=4)[0]
    assert (codes == SPACE).all()


def test_the_same_music_draws_the_same_picture():
    a, _ = run(view(["HELLO WORLD"], progress=0.5))
    b, _ = run(view(["HELLO WORLD"], progress=0.5))
    assert np.array_equal(a[0], b[0]) and np.array_equal(a[1], b[1])


@pytest.mark.parametrize("size", [(20, 6), (40, 10), (64, 18), (80, 24), (200, 50), (400, 100)])
@pytest.mark.parametrize("line", ["HELLO", "a longer line to wrap around the screen", "こんにちは", ""])
@pytest.mark.parametrize("frames", [20, BOOTED])
def test_every_size_and_line_draws_a_whole_grid(size, line, frames):
    w, h = size
    (codes, cidx), _ = run(view([line or "x"], index=0 if line else -1), w=w, h=h, frames=frames)
    assert codes.shape == cidx.shape == (h, w)
    assert codes.dtype == cidx.dtype == np.int32
    assert (codes >= 0).all() and cidx.min() >= 0


@pytest.mark.parametrize("font", ["pixel", "plain", "colossal"])
def test_the_lyric_line_font_setting_does_not_change_it(font):
    """A saved `plain` for Lyric Line once made Bootleg draw tiny type on a big window."""
    def draw(f):
        state: dict = {}
        for k in range(BOOTED):
            t = k / 30
            ctx = ctx_for(view(["we left the lights on in 505"], progress=0.45), 190, 50, state, dt=1 / 30,
                          tempo_bpm=120.0, beat_phase=(t * 2) % 1.0, beat_in_bar=0, lyric_line_font=f)
            ctx.t = t
            out = MODE.fn(ctx)
        return out

    picture = text_of(draw(font))
    assert art_rows(picture) and "we left the lights" not in picture
    assert np.array_equal(draw(font)[0], draw("pixel")[0])


def test_the_sung_part_is_brighter_than_the_rest_on_a_red_only_theme():
    from spektr_audio.palette import BUILTIN, Palette
    ruby = Palette(BUILTIN["ruby"])
    state: dict = {}
    for k in range(BOOTED):
        t = k / 30
        ctx = ctx_for(view(["HELLO WORLD"], progress=0.1), 100, 28, state, dt=1 / 30,
                      tempo_bpm=120.0, beat_phase=(t * 2) % 1.0, beat_in_bar=0)
        ctx.palette = ruby
        ctx.t = t
        codes, cidx = MODE.fn(ctx)
    weights = (0.2126, 0.7152, 0.0722)
    lum = np.array([float(sum(c * w for c, w in zip(ruby.rgb[i], weights))) for i in range(len(ruby.rgb))])
    floor = int(ruby.indices(np.array([0.95]))[0])
    mid = int(ruby.indices(np.array([0.45]))[0])
    body = (codes != SPACE)[2:25, 2:70]
    hot = lum[cidx[2:25, 2:70]][body & (cidx[2:25, 2:70] >= floor)]
    rest = lum[cidx[2:25, 2:70]][body & (cidx[2:25, 2:70] == mid)]
    assert len(hot) and len(rest)
    assert hot.mean() > rest.mean() * 1.2, "the sung part is clearly brighter, not just a shade"


def test_the_underline_spans_the_word_and_no_more():
    """Under the letters of the word being said, not under the gap before it."""
    picture = text_of(run(view(["HELLO WORLD"], progress=0.9))[0]).split(chr(10))
    under = next(i for i, r in enumerate(picture) if "━" in r)
    art, line = picture[under - 3 : under], picture[under]
    start, end = line.index("━"), line.rindex("━")
    inked = lambda x: any(r[x] != " " for r in art)  # noqa: E731
    assert inked(start) and inked(end), "the line starts and ends under ink"


def test_a_font_can_be_tried_out_and_a_bad_name_falls_back(monkeypatch):
    v = view(["HELLO WORLD"], progress=0.5)
    plain = text_of(run(v)[0])
    monkeypatch.setenv("SPEKTR_BOOTLEG_FONT", "future-smooth")
    tried = text_of(run(v)[0])
    assert tried != plain and "╭" in tried, "the line is drawn in Future Smooth"
    monkeypatch.setenv("SPEKTR_BOOTLEG_FONT", "no-such-font")
    assert text_of(run(v)[0]) == plain, "an unknown name keeps Pagga"


def test_the_window_is_three_zones_and_the_words_keep_to_theirs():
    """Log at the top, the words' band, the signal trace at the foot (2026-11-05): big words no longer
    cover the picture."""
    line = "Nee pakkam light kooda veesu thaeda nella noochu thalla"
    picture = text_of(run(view([line], progress=0.3), w=113, h=34)[0])
    inner = [r.split("║")[1] for r in picture.split(chr(10)) if r.count("║") >= 2]
    top = next(i for i, r in enumerate(inner) if "[ PAYLOAD ]" in r)
    foot = next(i for i, r in enumerate(inner) if "[ SIGNAL TRACE ]" in r)
    assert all(">>" in r for r in inner[:top]), "the log has its rows, all of them"
    assert any(0x2800 < ord(c) <= 0x28FF for r in inner[foot + 1:] for c in r), "the trace draws"
    assert art_rows(picture), "the words, in their band"


def test_a_small_window_keeps_one_area():
    picture = text_of(run(view(["HELLO WORLD"], progress=0.1), w=80, h=16)[0])
    assert "[ PAYLOAD ]" not in picture and "[ SIGNAL TRACE ]" not in picture



def test_a_native_line_goes_to_the_app_as_one_big_block():
    """Android, lyrics script native: a line in another script is handed over whole (rows > 1)."""
    import numpy as np

    from spektr_audio import lyrics as LY
    from spektr_audio.modes import Ctx
    from spektr_audio.modes import get as get_mode
    from spektr_audio.palette import BUILTIN, Palette

    lines = ("പാട്ടിന്റെ വരികൾ ഇവിടെ", "രണ്ടാമത്തെ വരി")
    view = LY.LyricsView("ready", "Song - Artist", "", lines[0], lines[1], 0.5, True, lines, 1.0, 0,
                         (0.0, 4.0), 200.0, True, True)
    b = np.full(16, 0.4)
    st: dict = {}
    for i in range(3):                                   # bare: no jack-in intro first
        ctx = Ctx(w=120, h=34, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16),
                  stereo=np.zeros((16, 2)), frame=i, t=i / 30, dt=1 / 30, energy=0.4, silent=False,
                  palette=Palette(BUILTIN["gruvbox"]), state=st, lyric=view, lyric_script="native",
                  overlay=[], bare=True)
        codes, _c = get_mode("Bootleg").fn(ctx)[:2]
    big = [it for it in ctx.overlay if len(it) > 8]
    assert big and big[0][3] == lines[0] and big[0][8] >= 3
    row, col, cells = big[0][0], big[0][1], big[0][2]
    assert (codes[row:row + big[0][8], col:col + cells] == 0x20).all()       # the band is dark under it


@pytest.mark.parametrize("lines", [
    ("うたのことば ひかる", "ふたつめ"),            # Japanese: the grid could draw it
    ("песня света", "вторая"),                      # Cyrillic too
])
def test_a_grid_script_line_also_goes_to_the_app_in_its_font(lines):
    """Japanese, Korean, Chinese, Cyrillic, Greek: the grid can draw them, but with native on the
    app sets them in the font picked for lines in another script, not the terminal text."""
    import numpy as np

    from spektr_audio import lyrics as LY
    from spektr_audio.modes import Ctx
    from spektr_audio.modes import get as get_mode
    from spektr_audio.palette import BUILTIN, Palette

    view = LY.LyricsView("ready", "Song - Artist", "", lines[0], lines[1], 0.5, True, lines, 1.0, 0,
                         (0.0, 4.0), 200.0, True, True)
    b = np.full(16, 0.4)
    st: dict = {}
    for i in range(3):                                   # bare: no jack-in intro first
        ctx = Ctx(w=120, h=34, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16),
                  stereo=np.zeros((16, 2)), frame=i, t=i / 30, dt=1 / 30, energy=0.4, silent=False,
                  palette=Palette(BUILTIN["gruvbox"]), state=st, lyric=view, lyric_script="native",
                  overlay=[], bare=True)
        codes, _c = get_mode("Bootleg").fn(ctx)[:2]
    big = [it for it in ctx.overlay if len(it) > 8]
    assert big and big[0][3] == lines[0] and big[0][8] >= 3
    row, col, cells = big[0][0], big[0][1], big[0][2]
    assert (codes[row:row + big[0][8], col:col + cells] == 0x20).all()       # the band is dark under it
