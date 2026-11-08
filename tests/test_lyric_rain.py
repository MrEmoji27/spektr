"""Lyric Rain: the song's lines falling in one steady stream, the sung line brightest."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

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

    assert namecard.PICK["Lyric Rain"] == namecard.PICK["Lyric Line"]
    assert namecard.MODE_FONTS["Lyric Rain"] == namecard.MODE_FONTS["Lyric Line"]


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

    lines = ("aaaa", "bbbb", "cccc", "dddd", "eeee")
    st2: dict = {}
    before = top_of(frame(view(lines=lines), st2, dt=0.0, w=80, h=40)[0], "d")
    for k in range(60):
        frame(view(lines=lines), st2, dt=1 / 60, w=80, h=40)
    after = top_of(frame(view(lines=lines), st2, dt=0.0, w=80, h=40)[0], "d")
    assert before is not None and after is not None and after > before, (before, after)


def test_the_line_being_sung_crosses_the_middle():
    lines = ("aaaa", "bbbb", "cccc", "dddd", "eeee")
    codes, _ = frame(view(lines=lines, index=2, progress=0.0), {}, dt=0.0, w=80, h=40)
    ys = np.nonzero(codes == ord("c"))[0]
    now = round(40 * lyric_rain._NOW)
    assert ys.size and abs(int(ys.max()) - now) <= 1
    # Later lines wait above it, earlier ones have fallen below.
    assert np.nonzero(codes == ord("d"))[0].max() < now < np.nonzero(codes == ord("b"))[0].min()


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
    lines = ("aaabbb", "cccddd", "eeefff")
    state: dict = {}
    out = frame(view(lines=lines, index=1, progress=0.8, synced=True), state, w=80, h=30, dt=0.0)
    codes, cidx = out

    def mean_of(ch):
        mask = codes == ord(ch)
        assert mask.any(), f"letter {ch!r} never drawn"
        return float(cidx[mask].mean())

    current = mean_of("c")
    for ch in "ae":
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
