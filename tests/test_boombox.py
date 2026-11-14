"""Boombox: ASCII art that plays. Music moves it; without music it is a still picture.
And the pass under it: characters picked by their shape (render/asciiart.py)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from spektr_audio import modes as M  # noqa: E402
from spektr_audio.modes import Ctx  # noqa: E402
from spektr_audio.modes import boombox as B  # noqa: E402
from spektr_audio.palette import BUILTIN, Palette  # noqa: E402
from spektr_audio.render import asciiart  # noqa: E402

PAL = Palette(BUILTIN["gruvbox"])
W, H = 150, 44


def _ctx(st, t=0.0, dt=1 / 60, w=W, h=H, quiet=False, kick=0.0, seq=0, level=0.5, note=0):
    b = np.zeros(16) if quiet else np.full(16, level)
    chroma = np.full(12, 0.05, np.float32)
    chroma[note] = 1.0
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=0, t=t, dt=dt, energy=0.0 if quiet else 0.3, silent=quiet, palette=PAL, state=st,
               chroma=chroma, onset_seq=seq, onsets=int(kick > 0), onset_strength=kick,
               drums={"kick": kick, "snare": 0.0, "hat": 0.0})


def _text(out) -> str:
    return "\n".join("".join(chr(int(c)) for c in row) for row in out[0])


def _play(st, seconds=1.0, fps=60, **kw):
    out = None
    for i in range(int(seconds * fps)):
        out = B.boombox(_ctx(st, t=i / fps, dt=1 / fps, **kw))
    return out


# ── the pass: a character is picked by its shape ──────────────────────────────

def _cell(top=0.0, mid=0.0, low=0.0, left=1.0, right=1.0) -> str:
    """One cell lit in rows (top, middle, bottom) and columns (left, right)."""
    light = np.array([[top * left, top * right], [mid * left, mid * right], [low * left, low * right]], np.float32)
    return chr(int(asciiart.to_ascii(light)[0, 0]))


def test_every_printable_character_has_a_shape_and_space_is_empty():
    assert len(asciiart.SHAPES) == 95 and all(len(s) == 6 for s in asciiart.SHAPES)
    assert asciiart.SHAPES[0] == (0.0,) * 6
    assert max(max(s) for s in asciiart.SHAPES) == 1.0


def test_ink_at_the_bottom_is_an_underscore_at_the_top_a_quote_in_the_middle_a_dash():
    assert _cell() == " "
    assert _cell(low=0.45) in "_.,"
    assert _cell(top=0.45) in "'`\"^"
    assert _cell(mid=0.5) in "-~=+"
    assert _cell(1.0, 1.0, 1.0) in "@#$&%"


def test_a_slope_comes_out_as_a_slash():
    rising = np.array([[0.0, 0.8], [0.3, 0.4], [0.55, 0.0]], np.float32)
    assert chr(int(asciiart.to_ascii(rising)[0, 0])) == "/"
    assert chr(int(asciiart.to_ascii(rising[:, ::-1])[0, 0])) == "\\"


def test_a_picture_uses_marks_only_never_letters_or_digits():
    rng = np.random.default_rng(3)
    codes = asciiart.to_ascii(rng.random((90, 120)).astype(np.float32))
    assert codes.shape == (30, 60)
    assert not any(chr(int(c)).isalnum() for c in np.unique(codes))


def test_a_bright_neighbour_cell_sharpens_the_edge_between_them():
    """The directional pass: a dim part next to a bright part of the NEXT cell is pulled down."""
    light = np.zeros((3, 4), np.float32)
    light[:, :2] = 0.35
    alone = asciiart.to_ascii(light)[0, 0]
    light[:, 2:] = 1.0
    beside = asciiart.to_ascii(light)[0, 0]
    assert alone != beside


# ── the mode ──────────────────────────────────────────────────────────────────

def test_registered_and_desktop_only_while_it_is_a_first_cut():
    assert M.get("Boombox").group == "scenes"
    assert "Boombox" in M.DESKTOP_ONLY


def test_it_draws_at_any_size_in_plain_ascii():
    for w, h in ((20, 6), (44, 12), (80, 24), (190, 50), (380, 100)):
        codes, cidx = B.boombox(_ctx({}, w=w, h=h))
        assert codes.shape == (h, w) == np.asarray(cidx).shape
        assert ((codes >= 32) & (codes <= 126)).all()
    art = _text(_play({}))
    assert "spektr" in art and "S T E R E O" in art
    assert sum(ch not in " \n" for ch in art) > 800


def test_without_music_it_is_a_still_picture():
    st: dict = {}
    _play(st, 2.0, kick=0.0)
    for i in range(30):                                       # the last hit, then the sound stops
        B.boombox(_ctx(st, t=2 + i / 60, kick=0.9 if i == 0 else 0.0, seq=1))
    for i in range(120):                                      # two seconds for everything to settle
        B.boombox(_ctx(st, t=3 + i / 60, quiet=True, seq=1))
    first = B.boombox(_ctx(st, t=5.0, quiet=True, seq=1))
    for i in range(1, 400):
        again = B.boombox(_ctx(st, t=5.0 + i * 0.37, dt=0.37, quiet=True, seq=1))
        assert (again[0] == first[0]).all() and (np.asarray(again[1]) == np.asarray(first[1])).all()
    town = st["boombox"]
    assert town["punch"] == 0.0 and town["hop"] == 0.0 and not town["waves"]


def test_a_kick_punches_the_cones_hops_the_box_and_sends_sound_out_of_the_sides():
    st: dict = {}
    calm = _play(st, 1.0)
    hit = B.boombox(_ctx(st, t=1.0, kick=0.95, seq=1))
    box = st["boombox"]
    assert box["punch"] > 0.9 and box["hop"] > 0.9 and len(box["waves"]) == 1
    assert (hit[0] != calm[0]).mean() > 0.05, "the picture jumps"
    edge = int(st["boombox"]["still"]["ox"])
    later = None
    for i in range(12):
        later = B.boombox(_ctx(st, t=1.02 + i / 60, seq=1))
    assert (later[0][:, :edge - 1] != 32).sum() > (calm[0][:, :edge - 1] != 32).sum() + 5, "arcs left of the box"
    _play(st, 1.5, seq=1)
    assert box["punch"] == 0.0 and box["hop"] == 0.0 and not box["waves"]


def test_the_tape_turns_only_while_there_is_sound():
    st: dict = {}
    _play(st, 1.0)
    turned = st["boombox"]["reel"]
    assert turned > 0.5
    _play(st, 1.0, quiet=True)
    assert st["boombox"]["reel"] == turned


def test_play_is_down_while_it_plays_and_stop_goes_down_after():
    st: dict = {}
    playing = _play(st, 1.0)
    stopped = _play(st, B.PLAY_HOLD_S + 0.5, quiet=True)
    still = st["boombox"]["still"]
    row = int((still["oy"] + 35.0 * still["scale"]) / 2.0)

    def key(out, k):
        x0 = int(still["ox"] + (37.0 + k * 4.5 + 0.8) * still["scale"])
        return np.asarray(out[1])[row, x0:x0 + 3].max()

    assert key(playing, 1) > key(playing, 3)
    assert key(stopped, 3) > key(stopped, 1)


def test_the_dials_follow_the_music():
    st: dict = {}
    _play(st, 2.0, level=0.9, note=11)
    loud = st["boombox"]["dials"].copy()
    st2: dict = {}
    _play(st2, 2.0, level=0.1, note=0)
    soft = st2["boombox"]["dials"]
    assert loud[1] > soft[1] + 0.3, "bass"
    assert loud[4] > soft[4] + 0.5, "the tuner's needle sits on the loudest note"


def test_the_same_seconds_at_30_and_120_frames_leave_the_same_box():
    def run(fps):
        st: dict = {}
        for i in range(int(2 * fps)):
            B.boombox(_ctx(st, t=i / fps, dt=1 / fps, kick=0.9 if i == 0 else 0.0, seq=1))
        box = st["boombox"]
        return box["reel"], box["tape"], box["dials"].copy()

    a, b = run(30), run(120)
    assert abs(a[0] - b[0]) < 0.05 and abs(a[1] - b[1]) < 1e-4 and np.allclose(a[2], b[2], atol=0.02)
