"""TTY: the song played in a bare terminal. Lines print as they are sung; the one being sung is big."""

from __future__ import annotations

import dataclasses

import numpy as np
import pytest
from test_lyric_line import PAL, ctx_for, text_of, view

import spektr_audio.modes as M
from spektr_audio.render import SPACE

MODE = M.get("TTY")
LINES = ["Lights go low along the harbour wall", "Every window hums a different tune",
         "We count the beats between the trains", "And never once look back at home",
         "Static on the line tonight", "Hold the signal steady"]
TIMES = tuple(10.0 + 5 * i for i in range(len(LINES)))


def tty(index=4, progress=0.5, w=100, h=28, frames=60, views=None, level=0.4, tempo=120.0, **kw):
    """Draw ``frames`` frames at 30 fps; returns the last picture as text, and the grids."""
    state: dict = {}
    out = None
    for k in range(frames):
        t = k / 30
        v = views(k) if views else dataclasses.replace(
            view(LINES, index=index, progress=progress), times=TIMES, **kw)
        ctx = ctx_for(v, w, h, state, dt=1 / 30, level=level, tempo_bpm=tempo,
                      beat_phase=(t * 2) % 1.0, beat_in_bar=0)
        ctx.t = t
        out = MODE.fn(ctx)
    return text_of(out), out


def walking(step=30, last=5):
    """Views where the song moves on a line every ``step`` frames, so TTY sees each line finish."""
    return lambda k: dataclasses.replace(view(LINES, index=min(last, k // step), progress=0.5), times=TIMES)


def art_rows(rows):
    """The rows of the big line: Geist Pixel is drawn in braille dots. Title rows left out."""
    return [y for y, r in enumerate(rows[:-1]) if y > 1 and any(0x2800 < ord(c) <= 0x28FF for c in r)]


def bright(out, floor=0.95):
    codes, cidx = out
    top = int(PAL.indices(np.array([floor]))[0])
    return {(int(y), int(x)) for y, x in zip(*np.nonzero((cidx >= top) & (codes != SPACE)))}


def test_registered_after_bootleg_and_desktop_only():
    names = [m.name for m in M.MODES]
    assert names.index("TTY") == names.index("Bootleg") + 1
    assert "TTY" not in M.DESKTOP_ONLY and "TTY" in M.LYRIC_MODES
    assert MODE.group == "lyric"


def test_it_opens_with_a_play_command_for_the_song():
    picture, _ = tty()
    assert picture.split("\n")[2].strip() == "zemo@spektr:~$ play song.lrc"
    other = dataclasses.replace(view(LINES, index=1), track="Into The Void (Radio Edit) - Someone")
    picture, _ = tty(views=lambda k: other)
    assert "play into_the_void_radio_edit.lrc" in picture


def test_no_frame_no_jack_in():
    picture, _ = tty(frames=5)
    assert "╔" not in picture and "ICEBREAKER" not in picture and "NETRUN" not in picture


def test_lines_sung_while_watching_stay_above_for_a_moment_in_order():
    picture, _ = tty(views=walking(), frames=140)
    for line in LINES[1:4]:
        assert line in picture
    assert picture.index(LINES[1]) < picture.index(LINES[3])
    assert LINES[5] not in picture, "nothing from the future"


def test_sung_lines_stay_until_newer_ones_push_them_out():
    def views(k):
        return dataclasses.replace(view(LINES, index=3 if k < 30 else 4, progress=0.5), times=TIMES)

    later, _ = tty(views=views, frames=30 + 30 * 5)
    assert LINES[3] in later, "five seconds on: still there (2026-11-07: they no longer time out)"
    pushed, _ = tty(views=walking(step=10), frames=60)
    assert LINES[1] not in pushed and all(line in pushed for line in LINES[2:5]), "three at most"


def test_after_a_seek_the_lines_before_are_shown():
    picture, _ = tty(index=4)
    assert all(line in picture for line in LINES[1:4])
    assert LINES[0] not in picture


def test_a_line_too_long_for_the_font_falls_back_to_a_smaller_one_not_plain_type():
    long = "We count the beats between the trains until the morning comes back again"
    lines = ["before", long, "after"]
    picture, _ = tty(views=lambda k: dataclasses.replace(view(lines, index=1, progress=0.5),
                                                         times=(1.0, 5.0, 9.0)), w=100, h=28)
    assert long not in picture and "count" not in picture, "still drawn big"


def test_the_line_being_sung_is_big_in_geist_pixel():
    picture, _ = tty(index=4)
    assert LINES[4] not in picture, "drawn, not typed"
    assert sum(0x2800 < ord(c) <= 0x28FF for c in picture) > 40, "a pixel typeface, in braille dots"


def test_the_line_is_swept_karaoke_style():
    early = bright(tty(index=4, progress=0.1)[1])
    late = bright(tty(index=4, progress=0.9)[1])
    assert len(late) > 2 * len(early) > 0
    assert len(early & late) >= 0.9 * len(early), "what was sung stays lit"


def test_an_unsynced_line_is_lit_whole():
    whole = bright(tty(index=4, progress=0.0, synced=False)[1])
    start = bright(tty(index=4, progress=0.0)[1])
    assert len(whole) > 3 * max(1, len(start))


def test_a_short_screen_keeps_the_prompt_and_the_line_being_sung():
    picture, _ = tty(views=walking(step=50), w=60, h=6, frames=270)
    rows = picture.split("\n")
    assert "~$ play song.lrc" in rows[0], "the command stays at the top"
    assert LINES[4] in picture, "the line just sung, right above the one being sung"
    assert rows[-1].strip().startswith("[ 00:")


def test_the_line_being_sung_sits_in_the_middle_with_the_sung_ones_above():
    picture, _ = tty(views=walking(), frames=140)
    rows = picture.split("\n")
    art = art_rows(rows)
    sung = [next(y for y, r in enumerate(rows) if line in r) for line in LINES[1:4]]
    assert sung == sorted(sung) and max(sung) < min(art), "history in order, above the big line"
    middle = (min(art) + max(art)) / 2
    assert abs(middle - len(rows) / 2) <= 3, (middle, len(rows))


def test_the_status_shows_the_time():
    picture, _ = tty()
    assert picture.split("\n")[-1].strip().startswith("[ 00:12 / 03:20 ]")


def test_before_the_first_line_it_buffers():
    picture, _ = tty(views=lambda k: dataclasses.replace(view(LINES, index=-1, progress=0.0), times=TIMES))
    assert "buffering" in picture


def test_no_lyrics_is_a_shell_error():
    picture, _ = tty(views=lambda k: view(["a"], state="none"))
    rows = [r.strip() for r in picture.split("\n")[2:] if r.strip()]
    assert rows[0].startswith("zemo@spektr:~$ play")
    assert rows[1].startswith("play: ")
    assert rows[2].startswith("zemo@spektr:~$")


def test_a_paused_song_says_so():
    picture, _ = tty(playing=False)
    assert "II paused" in picture


def test_the_beat_moves_the_picture():
    a = tty(frames=31)[1]
    b = tty(frames=38)[1]
    assert not np.array_equal(a[1], b[1]), "the scanline rolls and the glow swells"


def test_loud_and_quiet_are_not_the_same():
    quiet = tty(level=0.02)[1]
    loud = tty(level=0.95)[1]
    assert not (np.array_equal(quiet[0], loud[0]) and np.array_equal(quiet[1], loud[1]))


@pytest.mark.parametrize("size", [(20, 6), (30, 8), (40, 10), (100, 28), (190, 50), (300, 80)])
@pytest.mark.parametrize("line", ["", "x", "Static on the line tonight", "晴れの日 に 会いましょう", "SUPERCALIFRAGILISTICEXPIALIDOCIOUS"])
def test_every_size_and_line_draws_a_whole_grid(size, line):
    w, h = size
    lines = ["before", line, "after"]
    _, (codes, cidx) = tty(views=lambda k: dataclasses.replace(
        view(lines, index=1, progress=0.5), times=(1.0, 5.0, 9.0)), w=w, h=h, frames=20)
    assert codes.shape == (h, w) and cidx.shape == (h, w)
    assert (codes >= 0).all()


def test_too_small_draws_nothing():
    _, (codes, _) = tty(w=19, h=5, frames=3)
    assert (codes == SPACE).all()


def test_the_same_music_draws_the_same_picture():
    a = tty()[1]
    b = tty()[1]
    assert np.array_equal(a[0], b[0]) and np.array_equal(a[1], b[1])


def test_the_lyrics_are_centred_and_the_shell_stays_left():
    def whole(k):
        return dataclasses.replace(view(LINES, index=min(5, k // 30), progress=0.999), times=TIMES)

    picture, _ = tty(views=whole, frames=140)
    rows = picture.split("\n")
    for line in LINES[1:4]:
        row = next(r for r in rows if line in r)
        left, right = len(row) - len(row.lstrip()), len(row) - len(row.rstrip())
        assert abs(left - right) <= 1, (line, left, right)
    art = [rows[y] for y in art_rows(rows)]
    left = min(len(r) - len(r.lstrip()) for r in art)
    right = min(len(r) - len(r.rstrip()) for r in art)
    assert abs(left - right) <= 2, (left, right)
    assert rows[2].startswith(" zemo@spektr:~$ play"), "the command stays at the left"
    assert rows[-1].startswith(" [ 00:"), "so does the status"


# ── the window title bar ────────────────────────────────────────────────────

def test_a_title_bar_names_the_session_and_the_size():
    picture, _ = tty()
    rows = picture.split("\n")
    assert "●  ●  ●" in rows[0]
    assert "zemo@spektr: ~ — play — 100×28" in rows[0]
    assert set(rows[1].strip()) == {"─"}, "a window edge under it"
    assert "zemo@spektr:~$ play song.lrc" in rows[2]


def test_the_title_bar_rambles_on_about_spektr_bar_by_bar():
    seen = {tty(frames=f)[0].split("\n")[0].split("100×28")[-1].strip() for f in (30, 70, 110, 150, 190, 230)}
    assert len(seen) >= 3, seen


def test_the_title_bar_drifts_and_has_no_admin_line():
    rows = [tty(frames=f)[0].split("\n")[0] for f in range(30, 900, 7)]
    assert not any("admin here" in r for r in rows)
    assert len({r.rstrip()[-12:] for r in rows}) >= 3, "it changes, fact by fact"
    ends = {len(r.rstrip()) for r in rows if r.rstrip().endswith(("bpm", "fps", "0.7.0"))}
    assert ends and max(ends) >= 99, "settled at the right end, where it always was"


def test_typed_text_grows_in_place(monkeypatch):
    monkeypatch.setenv("SPEKTR_TTY_FONT", "plain")
    starts = []
    for p in (0.3, 0.6, 0.999):
        picture, _ = tty(index=4, progress=p)
        row = next(r for r in picture.split("\n") if LINES[4][:6] in r)
        starts.append(row.index(LINES[4][:6]))
    assert len(set(starts)) == 1, starts


def test_the_title_bar_tells_the_truth():
    pictures = " ".join(tty(frames=f)[0].split("\n")[0] for f in range(30, 600, 40))
    assert "120.0 bpm" in pictures or "spektr " in pictures
    assert "30 fps" in pictures or "line 5/6" in pictures


def test_a_short_window_drops_the_title_bar():
    picture, _ = tty(w=60, h=9)
    assert "●" not in picture and "─" not in picture


def test_the_title_bar_never_overflows():
    for w in (20, 31, 47, 64, 100, 190):
        picture, (codes, _) = tty(w=w, h=12, frames=40)
        assert codes.shape == (12, w)
        assert "zemo@spektr" in picture.split("\n")[0] or w < 40


# ── the lines going up: three at most, fading (2026-11-05) ─────────────────

def test_at_most_three_sung_lines_stay_on_screen():
    picture, _ = tty(views=walking(step=10), w=120, h=40, frames=65)
    assert LINES[0] not in picture and LINES[1] not in picture, "the fourth line back has gone"
    for line in LINES[2:5]:
        assert line in picture
    assert picture.index(LINES[2]) < picture.index(LINES[4])


def test_a_finished_line_moves_up_whole_not_typed_again():
    def views(k):
        return dataclasses.replace(view(LINES, index=3 if k < 50 else 4, progress=0.5), times=TIMES)

    early, _ = tty(views=views, frames=51)
    assert LINES[3] in early, "the frame after it ends, it is above, whole"


def test_the_cursor_types_the_line_as_it_is_sung(monkeypatch):
    monkeypatch.setenv("SPEKTR_TTY_FONT", "plain")
    half, _ = tty(index=4, progress=0.5)
    whole, _ = tty(index=4, progress=0.999)
    assert LINES[4] not in half and LINES[4][:8] in half, "half sung: half typed"
    assert LINES[4] in whole


def test_older_lines_are_dimmer_and_the_oldest_fades():
    _, (codes, cidx) = tty(views=walking(step=10), w=120, h=40, tempo=0.0, frames=65)
    text = text_of((codes, cidx)).split("\n")
    levels = []
    for line in LINES[2:5]:
        y = next(i for i, r in enumerate(text) if line in r)
        x = text[y].index(line[0])
        levels.append(int(cidx[y, x]))
    assert levels == sorted(levels), "newer is brighter"
    assert levels[0] < levels[-1]


def test_a_font_can_be_tried_out_and_a_bad_name_falls_back(monkeypatch):
    plain, _ = tty(index=4)
    monkeypatch.setenv("SPEKTR_TTY_FONT", "mini")
    tried, _ = tty(index=4)
    assert tried != plain, "the line is drawn in the other font"
    monkeypatch.setenv("SPEKTR_TTY_FONT", "no-such-font")
    assert tty(index=4)[0] == plain, "an unknown name keeps Geist Pixel"


def test_plain_is_the_terminals_own_text(monkeypatch):
    monkeypatch.setenv("SPEKTR_TTY_FONT", "plain")
    picture, _ = tty(index=4, progress=0.999)
    assert LINES[4] in picture, "the line being sung, typed as it is"
    assert not any(0x2800 < ord(c) <= 0x28FF for c in picture), "no dots"
