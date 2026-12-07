"""Lyric Rain: the song's lines falling in one steady stream, the sung line brightest."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from test_lyric_line import PAL, ctx_for  # noqa: E402

from spektr_audio import lyrics  # noqa: E402
from spektr_audio.modes import get as get_mode  # noqa: E402
from spektr_audio.modes import lyric_rain  # noqa: E402
from spektr_audio.render import SPACE  # noqa: E402

LINES = ("apple rain falls", "brave echo climbs", "calm ember flows",
         "dusk petal hums", "ember sand drifts")


def view(lines=LINES, index=2, progress=0.5, state="ready", playing=True, synced=True, **kw):
    return lyrics.LyricsView(
        state, "Song - Artist", lines[index - 1] if 0 <= index - 1 < len(lines) else "",
        lines[index] if 0 <= index < len(lines) else "",
        lines[index + 1] if 0 <= index + 1 < len(lines) else "",
        progress, synced, tuple(lines), 12.0, index, (0.0,) * len(lines), 200.0,
        playing, True, **kw,
    )


def text_of(out) -> str:
    return "\n".join(
        "".join(chr(int(x)) if x != SPACE else " " for x in row) for row in out[0]
    )


def frame(v, state, w=100, h=28, dt=1 / 60, t=1.0, **kw):
    ctx = ctx_for(v, w, h, state, dt=dt, **kw)
    ctx.t = t
    return lyric_rain.lyric_rain(ctx)


def test_registered_in_the_lyric_family_after_lyric_gonio():
    import spektr_audio.modes as modes

    assert get_mode("Lyric Rain").group == "lyric"
    assert "Lyric Rain" in modes.LYRIC_MODES
    names = [m.name for m in modes.MODES]
    assert names.index("Lyric Rain") == names.index("Lyric Gonio Hollow") + 1
    from spektr_audio.ui import namecard

    assert namecard.PICK["Lyric Rain"] != namecard.PICK["Lyric Line"]   # one family font, own motion
    assert namecard.font_of("Lyric Rain") == namecard.font_of("Lyric Line")


def test_falls_while_playing():
    """The column falls a steady couple of rows a second: over a second it has moved."""
    state: dict = {}
    first = frame(view(playing=True), state, dt=0.0, t=0.0)
    for k in range(60):
        out = frame(view(playing=True), state, dt=1 / 60, t=k / 60)
    assert not np.array_equal(first[0], out[0])

    def top_of(codes, ch):
        ys = np.nonzero(codes == ord(ch))[0]
        return int(ys.min()) if ys.size else None

    lines = ("αααα", "ββββ", "γγγγ", "δδδδ", "εεεε")
    st2: dict = {}
    before = top_of(frame(view(lines=lines), st2, dt=0.0, w=80, h=40)[0], "δ")
    for k in range(60):
        frame(view(lines=lines), st2, dt=1 / 60, w=80, h=40)
    after = top_of(frame(view(lines=lines), st2, dt=0.0, w=80, h=40)[0], "δ")
    assert before is not None and after is not None and after > before, (before, after)


def test_the_line_being_sung_crosses_the_middle():
    lines = ("αααα", "ββββ", "γγγγ", "δδδδ", "εεεε")
    codes, _ = frame(view(lines=lines, index=2, progress=0.0), {}, dt=0.0, w=80, h=40)
    ys = np.nonzero(codes == ord("γ"))[0]
    now = round(40 * lyric_rain._NOW)
    assert ys.size and abs(int(ys.max()) - now) <= 1
    # Later lines wait above it, earlier ones have fallen below.
    assert np.nonzero(codes == ord("δ"))[0].max() < now < np.nonzero(codes == ord("β"))[0].min()


def test_frozen_when_paused():
    state: dict = {}
    shots = [frame(view(playing=False), state, dt=1 / 60, t=k / 60) for k in range(6)]
    for s in shots[1:]:
        assert np.array_equal(shots[0][0], s[0]) and np.array_equal(shots[0][1], s[1]), \
            "paused rain freezes in place"


def test_frame_rate_independent_over_the_same_seconds():
    """Same seconds at 30 and 120 fps land in the same place (dt, never per-frame)."""
    def run(fps):
        state: dict = {}
        steps = int(2.0 * fps)
        for k in range(steps):
            frame(view(playing=True), state, dt=1.0 / fps, t=k / fps)
        # sample without advancing, so the extra frame cannot blur the comparison
        return frame(view(playing=True), state, dt=0.0, t=2.0)

    slow, fast = run(30), run(120)
    assert slow[0].shape == fast[0].shape
    same_codes = float((slow[0] == fast[0]).mean())
    same_colours = float((slow[1] == fast[1]).mean())
    assert same_codes > 0.99 and same_colours > 0.99, (same_codes, same_colours)


def test_current_line_is_brighter_than_the_rest():
    # disjoint letter sets per line so a cell names its line unambiguously
    lines = ("αααβββ", "γγγδδδ", "εεεζζζ")
    state: dict = {}
    out = frame(view(lines=lines, index=1, progress=0.8, synced=True), state, w=80, h=30, dt=0.0)
    codes, cidx = out

    def mean_of(ch):
        mask = codes == ord(ch)
        assert mask.any(), f"letter {ch!r} never drawn"
        return float(cidx[mask].mean())

    current = mean_of("γ")
    for ch in "αε":
        mask = codes == ord(ch)
        if mask.any():
            assert current > float(cidx[mask].mean()), (ch, current, float(cidx[mask].mean()))


def test_sweep_lights_the_sung_letters():
    state: dict = {}
    # the target sits at index 2, visible near the top at off 0
    lines = ("filler one", "filler two", "aaabbb cccddd eeefff", "filler three", "filler four")
    early = frame(view(lines=lines, index=2, progress=0.05), state, w=80, h=30, dt=0.0)[1]
    late_state: dict = {}
    late = frame(view(lines=lines, index=2, progress=0.95), late_state, w=80, h=30, dt=0.0)[1]
    assert int(late.sum()) > int(early.sum())


def test_message_shown_with_no_song():
    for state, words in (("off", "off"), ("waiting", "Waiting"),
                         ("searching", "Looking"), ("none", "No lyrics")):
        v = lyrics.LyricsView(state, None)
        out = frame(v, {}, w=100, h=24)
        assert words in text_of(out), (state, words)


def test_any_size_from_20x6_to_400x100_draws():
    for w, h in ((20, 6), (24, 8), (40, 12), (80, 24), (200, 50), (400, 100)):
        state: dict = {}
        out = frame(view(), state, w=w, h=h)
        codes, cidx = out[0], out[1]
        assert codes.shape == (h, w) == cidx.shape
        assert (cidx >= 0).all() and (cidx < len(PAL.rgb)).all()
        assert not ((codes >= 0xD800) & (codes <= 0xDFFF)).any()
        empty_out = lyric_rain.lyric_rain(ctx_for(view(lines=["x"], index=0), 10, 3))
        assert empty_out[0].shape == (3, 10)


def test_bad_numbers_never_crash():
    for bad in (float("nan"), float("inf"), -float("inf"), None):
        state: dict = {}
        for index in (-1, 0, 2, 9):
            v = view(index=index, progress=bad if bad is not None else 0.5)
            v = lyrics.LyricsView("ready", "Song - Artist", "", v.current, "", bad, True,
                                  v.lines, bad, index, tuple(float(i) for i in range(len(v.lines))),
                                  bad, True, True)
            for k in range(8):
                codes, cidx = frame(v, state, w=120, h=32, dt=1 / 60, t=k / 60)
                assert codes.shape == (32, 120)
                assert (cidx >= 0).all() and (cidx < len(PAL.rgb)).all()
                assert not ((codes >= 0xD800) & (codes <= 0xDFFF)).any()


def test_wide_characters_are_drawn_and_never_break_the_row():
    from spektr_audio import lyrictext as LT

    out = frame(view(lines=("filler one", "filler two", "こんにちは", "filler three", "filler four"), index=2), {}, w=80, h=24)
    assert "こんにちは" in text_of(out).replace(LT.ZWSP, "")
    codes, cidx = out
    for y, x in zip(*np.nonzero(codes == ord(LT.ZWSP))):
        assert LT.is_wide(chr(codes[y, x - 1])) and cidx[y, x] == cidx[y, x - 1]


# ── the words as dots (2026-11-14) ─────────────────────────────────────────

def _rain(st: dict) -> dict:
    """The mode's own state out of the state dict (kept under its name and the screen size)."""
    return next(v for k, v in st.items() if k[0] == "lyric_rain")


def _bands(codes) -> list[tuple[int, int]]:
    """(first row, last row) of each run of rows with dots in them: one per line on screen."""
    lit = ((codes > 0x2800) & (codes <= 0x28FF)).any(axis=1)
    out, start = [], None
    for y, on in enumerate(list(lit) + [False]):
        if on and start is None:
            start = y
        if not on and start is not None:
            out.append((start, y - 1))
            start = None
    return out


def test_a_song_in_the_dot_fonts_letters_is_all_dots_so_it_can_go_as_pixels():
    codes, _ = frame(view(), {}, w=120, h=40, dt=0.0)
    dots = (codes > 0x2800) & (codes <= 0x28FF)
    assert dots.sum() > 40
    assert (dots | (codes == SPACE) | (codes == 0x2800)).all(), "nothing but dots: pixels can draw it"


def _timed_view(pos, lines, times, **kw):
    pairs = list(zip(times, lines))
    index, progress = lyrics.line_at(pairs, pos)
    progress = lyrics.line_progress(lyrics.Lyrics(pairs, True, 200.0), pairs, index, progress)
    return lyrics.LyricsView("ready", "Song - Artist", "", lines[index] if index >= 0 else "", "", progress,
                             True, tuple(lines), pos, index, tuple(times), 200.0, True, True, **kw)


TIMED = ("walking on the road", "under the city lights", "we were young", "and the night went on")
AT = (0.0, 5.0, 10.0, 15.0)


def test_dot_words_fall_a_dot_at_a_time_not_a_row_at_a_time():
    """Type moved a whole row or not at all. Dots take steps smaller than a row, through a whole
    line change: the wait and the glide."""
    st: dict = {}
    offsets = []
    pos = 4.0
    while pos < 11.0:
        pos += 1 / 120
        frame(_timed_view(pos, TIMED, AT), st, w=120, h=40, dt=1 / 120)
        offsets.append(lyric_rain._offset(_rain(st)["dots"], _rain(st)["clock"]))
    steps = np.diff(offsets)
    assert steps.min() >= -1e-9, "the stream never goes back up"
    assert steps.max() <= 2.0, "a frame moves it by a dot or two, never a row"
    assert offsets[-1] - offsets[0] > 10, "and it does move on"


def test_the_line_waits_on_the_now_row_until_it_is_sung():
    """User, 2026-12-08: the rain "goes too fast and doesn't wait until the whole lyric is
    covered". The line being sung stays on the now row, its middle within its own height, from
    its first word to its last; the stream moves on after."""
    st: dict = {}
    pos, seen = 4.0, {}
    sung_end = AT[1] + lyrics.sweep_span(list(zip(AT, TIMED)), 1)
    while pos < AT[2] + lyric_rain._MOVE_S + 0.1:
        pos += 1 / 60
        frame(_timed_view(pos, TIMED, AT), st, w=120, h=40, dt=1 / 60)
        lay, clock = _rain(st)["dots"], _rain(st)["clock"]
        now = round(40 * 4 * lyric_rain._NOW)
        top = now + lyric_rain._offset(lay, clock) - lay["place"][1]
        seen[round(pos, 3)] = top + lay["tall"][1] / 2.0 - now
    tall = _rain(st)["dots"]["tall"][1]
    during = [d for t, d in seen.items() if AT[1] + lyric_rain._MOVE_S + 0.05 <= t <= sung_end]
    assert during and max(abs(d) for d in during) <= tall / 2.0, "centred on the now row while sung"
    assert seen[max(seen)] > tall, "then it glides on below"


@pytest.mark.skipif(not __import__("spektr_audio.render.textraster", fromlist=["x"]).available(),
                    reason="real text needs Windows GDI")
def test_a_native_song_rains_in_its_own_letters():
    """Lyrics script native, a Tamil song: dots from the script's face (Windows), not a message,
    not romanised dot capitals; the sweep lights the sung part of the line."""
    lines = ("யாக்கை திரி, காதல் சுடர்", "ஜீவன் நதி, காதல் கடல், நெஞ்சே", "பிறவி பிழை")
    st: dict = {}
    pos = 4.0
    while pos < 7.5:
        pos += 1 / 60
        codes, cidx = frame(_timed_view(pos, lines, (0.0, 5.0, 10.0)), st, w=190, h=48, dt=1 / 60,
                            lyric_script="native", overlay=[], lyric_pop="off")
    assert "native" in _rain(st) and _rain(st)["native"] is not None
    now = round(48 * lyric_rain._NOW)
    band = slice(now - 3, now + 3)
    lit = (codes[band] > 0x2800) & (codes[band] <= 0x28FF)
    cols = np.flatnonzero(lit.any(axis=0))
    third = (cols[-1] - cols[0]) // 3
    left = cidx[band][:, cols[0]:cols[0] + third][lit[:, cols[0]:cols[0] + third]].mean()
    right = cidx[band][:, cols[-1] - third:][lit[:, cols[-1] - third:]].mean()
    assert left > right, "sung on the left, not yet on the right"


def test_the_dot_line_being_sung_starts_at_the_middle_with_later_lines_above():
    lines = ("first line here", "second line here", "third line here", "fourth line here", "fifth one")
    codes, cidx = frame(view(lines=lines, index=2, progress=0.0, synced=False), {}, w=120, h=40, dt=0.0)
    now = round(40 * lyric_rain._NOW)
    bands = _bands(codes)
    mine = [b for b in bands if b[0] <= now + 1 and b[1] >= now - 1]
    assert len(mine) == 1, bands
    assert any(b[1] < mine[0][0] for b in bands) and any(b[0] > mine[0][1] for b in bands)
    rows = slice(mine[0][0], mine[0][1] + 1)
    lit = (codes > 0x2800) & (codes <= 0x28FF)
    here = cidx[rows][lit[rows]].mean()
    other = np.ones(40, dtype=bool)
    other[rows] = False
    assert here > cidx[other][lit[other]].mean(), "the line being sung is the bright one"


def test_the_dot_sweep_lights_the_sung_letters_left_to_right():
    lines = ("filler one", "filler two", "walking on the road", "filler three", "filler four")
    _, early = frame(view(lines=lines, index=2, progress=0.5), {}, w=120, h=40, dt=0.0)
    codes, _ = frame(view(lines=lines, index=2, progress=0.5), {}, w=120, h=40, dt=0.0)
    all_lit = (codes > 0x2800) & (codes <= 0x28FF)
    band = max(_bands(codes), key=lambda b: early[b[0]:b[1] + 1][all_lit[b[0]:b[1] + 1]].max())
    rows = slice(band[0], band[1] + 1)
    lit = all_lit[rows]
    xs = np.nonzero(lit.any(axis=0))[0]
    mid = (xs.min() + xs.max()) // 2
    left = early[rows][:, :mid][lit[:, :mid]].mean()
    right = early[rows][:, mid + 1:][lit[:, mid + 1:]].mean()
    assert left > right


def test_dot_words_are_the_same_size_on_screen_at_double_detail():
    """Pixels draw on twice the dots each way; the words keep their size."""
    def tall(w, h):
        st: dict = {}
        frame(view(), st, w=w, h=h, dt=0.0)
        lay = _rain(st)["dots"]
        return lay["ux"], max(lay["tall"]) / (h * 4)

    (u1, t1), (u2, t2) = tall(190, 50), tall(380, 100)
    assert u2 == 2 * u1 and abs(t1 - t2) < 0.01


def test_letters_the_dot_font_lacks_send_the_song_back_to_type():
    assert lyric_rain._dot_text("Café — it's 9:30!") == "CAFE - IT'S 9:30!"
    assert lyric_rain._dot_text("rock & roll") == "ROCK ROLL"
    assert lyric_rain._dot_text("こんにちは") is None and lyric_rain._dot_text("") == ""
    st: dict = {}
    frame(view(lines=("one", "δύο", "three")), st, w=120, h=40, dt=0.0)
    assert _rain(st)["dots"] is None
    st = {}
    frame(view(), st, w=20, h=8, dt=0.0)
    assert _rain(st)["dots"] is None, "too narrow for dot words: type"
