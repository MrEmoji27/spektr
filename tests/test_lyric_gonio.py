"""Lyric Gonio: the goniometer's beam writes the line being sung."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_gonio_beat import _hit, _reading  # noqa: E402
from test_lyric_line import view  # noqa: E402

from spektr_audio import lyrics  # noqa: E402
from spektr_audio import modes as M  # noqa: E402
from spektr_audio.modes import Ctx  # noqa: E402
from spektr_audio.modes import lyric_gonio as LG  # noqa: E402
from spektr_audio.palette import BUILTIN, Palette  # noqa: E402
from spektr_audio.render import SPACE  # noqa: E402

PAL = Palette(BUILTIN["gruvbox"])
LINES = ["walking on the open road", "under paper skies", "we keep on going"]
W, H = 120, 34


def _ctx(v, state, t=0.0, hits=None, w=W, h=H, quiet=False):
    n = 512
    a = np.sin(np.linspace(0, 40, n)) * 0.9
    stereo = np.zeros((n, 2)) if quiet else np.stack((a, np.roll(a, 9)), axis=1)
    b = np.full(16, 0.4)
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=a, stereo=stereo, frame=0,
               t=t, dt=1 / 60, energy=0.4, silent=quiet, palette=PAL, state=state, hits=hits,
               lyric=v)


def _run(v, frames=40, hits_at=(), **kw):
    st, out = {}, None
    for i in range(frames):
        hits = _hit(0, n=1 + sum(1 for k in hits_at if k <= i)) if hits_at else _reading()
        out = M.get("Lyric Gonio").fn(_ctx(v, st, t=i / 60, hits=hits, **kw))
    return st, out


def _dots(codes):
    return (codes >= 0x2801) & (codes <= 0x28FF)


def test_registered_in_the_lyric_family_and_on_android_in_the_grid():
    names = [m.name for m in M.MODES]
    assert names.index("Lyric Gonio") == names.index("TTY") + 1
    assert M.get("Lyric Gonio").group == "lyric"
    assert "Lyric Gonio" in M.LYRIC_MODES and "Lyric Gonio" not in M.DESKTOP_ONLY


def test_every_letter_of_the_font_has_strokes():
    from spektr_audio.modes.lyric_line import _GLYPHS

    for ch in _GLYPHS:
        if ch != " ":
            assert LG._strokes(ch), ch


def test_the_beam_writes_the_words_where_the_path_runs():
    _st, (codes, _c) = _run(view(LINES, 0, 0.5))
    lit = _dots(codes)
    assert lit.sum() > 150
    # Nearly every lit cell sits on, or a wobble away from, the letters' path.
    xs, ys, _o, _n, _u = LG._path(LG.bigify(LINES[0]), W * 2, H * 4, 1.0)
    near = np.zeros((H, W), dtype=bool)
    for dx in (-3, -2, -1, 0, 1, 2, 3):
        for dy in (-4, 0, 4):
            cx = np.clip(((xs + dx) // 2).astype(int), 0, W - 1)
            cy = np.clip(((ys + dy) // 4).astype(int), 0, H - 1)
            near[cy, cx] = True
    assert (lit & near).sum() > 0.85 * lit.sum()


def test_no_line_lets_the_figure_play():
    _st, (codes, _c) = _run(view(LINES, -1, 0.0))
    lit = _dots(codes)
    assert lit.sum() > 30
    cols = np.where(lit.any(axis=0))[0]
    assert cols.min() > W * 0.15 and cols.max() < W * 0.85     # the round figure, not a line of text


def test_the_figure_forms_the_words_over_a_moment():
    st, v = {}, view(LINES, 0, 0.5)
    forms = []
    for i in range(30):
        M.get("Lyric Gonio").fn(_ctx(v, st, t=i / 60, hits=_reading()))
        forms.append(st[("lyric_gonio", W, H)]["form"])
    assert forms[0] < 0.3 and 0.3 < forms[6] < 0.98 and forms[-1] > 0.98


def test_a_kick_sends_out_an_echo():
    st, _ = _run(view(LINES, 0, 0.5), frames=12, hits_at=(10,))
    assert st[("lyric_gonio", W, H)]["echoes"]


def test_another_script_goes_at_the_foot_in_plain_type():
    lines = ["Группа крови на рукаве", "второй"]
    _st, (codes, _c) = _run(view(lines, 0, 0.5))
    foot = "".join(chr(c) for row in codes[H // 2:] for c in row if c != SPACE)
    assert "Группа" in foot or "Gruppa" in foot


def test_messages_go_at_the_foot():
    v = lyrics.LyricsView("searching", "Song - Artist")
    _st, (codes, _c) = _run(v)
    text = "".join(chr(c) for row in codes[H // 2:] for c in row if c != SPACE)
    assert "Looking" in text


def test_any_size_draws():
    for w, h in ((20, 6), (60, 16), (190, 50), (400, 100)):
        st, v = {}, view(LINES, 1, 0.3)
        codes, cidx = M.get("Lyric Gonio").fn(_ctx(v, st, w=w, h=h, hits=_reading()))
        assert codes.shape == (h, w) and cidx.shape == (h, w)


# ── Lyric Gonio Hollow: the words cut out of the light ──────────────────────

def _run_hollow(v, frames=40):
    st, out = {}, None
    for i in range(frames):
        out = M.get("Lyric Gonio Hollow").fn(_ctx(v, st, t=i / 60, hits=_reading()))
    return st, out


def test_hollow_is_its_own_lyric_mode_next_to_lyric_gonio():
    names = [m.name for m in M.MODES]
    assert names.index("Lyric Gonio Hollow") == names.index("Lyric Gonio") + 1
    assert "Lyric Gonio Hollow" in M.LYRIC_MODES and "Lyric Gonio Hollow" not in M.DESKTOP_ONLY


def test_hollow_letters_are_dark_inside_and_traced_round():
    _st, (codes, _c) = _run_hollow(view(LINES, 0, 0.5))
    shape = LG._hollow(LG.bigify(LINES[0]), W * 2, H * 4, 1.0)
    ex, ey, _o, _n, inside = shape
    assert inside.any() and ex.size > 100
    # Braille dots back to a dot grid, then: the insides hold almost nothing, the outlines plenty.
    dots = np.zeros((H * 4, W * 2), dtype=bool)
    bits = [(0, 0), (1, 0), (2, 0), (0, 1), (1, 1), (2, 1), (3, 0), (3, 1)]
    braille = (codes >= 0x2800) & (codes <= 0x28FF)
    for k, (dy, dx) in enumerate(bits):
        on = braille & (((codes - 0x2800) >> k) & 1).astype(bool)
        dots[dy::4, dx::2] = on
    on_edge = dots[ey.astype(int), ex.astype(int)].mean()
    in_core = dots[inside].mean()
    assert on_edge > 0.4 and in_core < 0.1


def test_hollow_lets_the_figure_play_with_no_line():
    _st, (codes, _c) = _run_hollow(view(LINES, -1, 0.0))
    assert ((codes >= 0x2801) & (codes <= 0x28FF)).sum() > 30
