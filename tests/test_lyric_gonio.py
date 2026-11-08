"""Lyric Gonio: Lyric Line's words in front, Gonio Beat's trace behind, the kick in both."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_gonio_beat import _hit, _reading  # noqa: E402
from test_lyric_line import view  # noqa: E402

from spektr_audio import modes as M  # noqa: E402
from spektr_audio.modes import Ctx  # noqa: E402
from spektr_audio.modes import lyric_gonio as LG  # noqa: E402
from spektr_audio.palette import BUILTIN, Palette  # noqa: E402
from spektr_audio.render import SPACE  # noqa: E402

PAL = Palette(BUILTIN["gruvbox"])
LINES = ["walking on the open road", "under paper skies", "we keep on going"]


def _ctx(v, state, t=0.0, hits=None, w=100, h=30, quiet=False):
    n = 512
    a = np.sin(np.linspace(0, 40, n)) * 0.9
    stereo = np.zeros((n, 2)) if quiet else np.stack((a, np.roll(a, 9)), axis=1)
    b = np.full(16, 0.4)
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=a, stereo=stereo, frame=0,
               t=t, dt=1 / 60, energy=0.4, silent=quiet, palette=PAL, state=state, hits=hits,
               lyric=v)


def _run(frames=30, hits_at=(), v=None):
    st, out = {}, None
    v = v or view(LINES, 0, 0.5)
    for i in range(frames):
        hits = _hit(0, n=1 + sum(1 for k in hits_at if k <= i)) if hits_at else _reading()
        out = M.get("Lyric Gonio").fn(_ctx(v, st, t=i / 60, hits=hits))
    return st, out


def test_registered_in_the_lyric_family_and_on_android():
    names = [m.name for m in M.MODES]
    assert names.index("Lyric Gonio") == names.index("TTY") + 1
    assert M.get("Lyric Gonio").group == "lyric"
    assert "Lyric Gonio" in M.LYRIC_MODES and "Lyric Gonio" not in M.DESKTOP_ONLY


def test_the_words_are_there_and_the_trace_is_behind_them():
    _st, (codes, cidx) = _run()
    braille = (codes >= 0x2800) & (codes <= 0x28FF)
    words = (codes != SPACE) & ~braille
    assert words.sum() > 50, "the big words"
    assert braille.sum() > 30, "the trace"
    # The trace stays dimmer than the words.
    assert cidx[braille].max() < cidx[words].max()


def test_no_trace_touches_a_letter():
    _st, (codes, _c) = _run()
    braille = (codes >= 0x2800) & (codes <= 0x28FF)
    words = (codes != SPACE) & ~braille
    near = LG._halo(words) & ~words
    assert not (near & braille).any()


def test_a_kick_lifts_the_words_then_they_settle():
    st, _ = _run(frames=10, hits_at=(9,))
    lifted = st[("lyric_gonio_words", 100, 30)]["pulse"]
    assert lifted > 0.25
    st2, _ = _run(frames=60, hits_at=(9,))
    assert st2[("lyric_gonio_words", 100, 30)]["pulse"] < 0.05


def test_no_song_still_shows_the_trace_and_a_message():
    v = view(LINES, 0, 0.5, state="off")
    _st, (codes, _c) = _run(v=v)
    braille = (codes >= 0x2800) & (codes <= 0x28FF)
    assert braille.sum() > 30
    assert ((codes != SPACE) & ~braille).sum() > 5


def test_silence_leaves_the_words_alone():
    st, v = {}, view(LINES, 0, 0.5)
    for i in range(30):
        codes, _c = M.get("Lyric Gonio").fn(_ctx(v, st, t=i / 60, hits=_reading(), quiet=True))
    braille = (codes >= 0x2800) & (codes <= 0x28FF) & (codes != 0x2800)
    assert braille.sum() == 0 and (codes != SPACE).sum() > 50


def test_any_size_draws():
    for w, h in ((20, 6), (60, 16), (190, 50), (400, 100)):
        st, v = {}, view(LINES, 1, 0.3)
        codes, cidx = M.get("Lyric Gonio").fn(_ctx(v, st, w=w, h=h, hits=_reading()))
        assert codes.shape == (h, w) and cidx.shape == (h, w)


def test_on_the_stage_the_words_leave_and_the_trace_stays():
    st, v = {}, view(LINES, 0, 0.5)
    for i in range(30):
        ctx = _ctx(v, st, t=i / 60, hits=_hit(0, n=1 + (i >= 20)))
        ctx.stage = {}
        codes, _c = M.get("Lyric Gonio").fn(ctx)
    braille = (codes >= 0x2800) & (codes <= 0x28FF)
    assert braille.sum() > 30 and ((codes != SPACE) & ~braille).sum() == 0
    assert ctx.stage["kind"] == "line" and ctx.stage["lines"] == tuple(LINES)
