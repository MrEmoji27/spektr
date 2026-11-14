"""Skyline: a city from the road; melody notes light windows, the beat blinks the towers and shoves the traffic."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from spektr_audio import modes as M  # noqa: E402
from spektr_audio.modes import Ctx  # noqa: E402
from spektr_audio.modes import skyline as S  # noqa: E402
from spektr_audio.palette import BUILTIN, Palette  # noqa: E402

PAL = Palette(BUILTIN["gruvbox"])
W, H = 120, 40


def _ctx(st, t=0.0, dt=1 / 60, note=None, w=W, h=H, quiet=False, beat=None, sure=0.0, frame=0):
    chroma = np.full(12, 0.05, np.float32)
    chroma[[0, 4, 7]] = 0.5
    if note is not None:
        chroma[note] = 1.0
    b = np.full(16, 0.4)
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16),
               stereo=np.zeros((16, 2)), frame=frame, t=t, dt=dt, energy=0.0 if quiet else 0.3,
               silent=quiet, palette=PAL, state=st, chroma=chroma, beat_in_bar=beat, bar_confidence=sure)


def _settle(st, seconds=4.0, **kw):
    out = None
    for i in range(int(seconds * 30)):
        out = S.skyline(_ctx(st, t=i / 30, dt=1 / 30, frame=i, **kw))
    return out


def test_registered_with_the_scenes_for_music_with_no_words():
    names = [m.name for m in M.MODES]
    assert names.index("Skyline") == names.index("Lanterns") + 1
    assert M.get("Skyline").group == "lofi"


def test_it_is_all_dots_so_it_can_go_as_pixels_and_draws_at_any_size():
    for w, h in ((12, 4), (40, 12), (80, 24), (190, 50), (380, 100)):
        codes, cidx = S.skyline(_ctx({}, w=w, h=h))
        assert codes.shape == (h, w) == np.asarray(cidx).shape
        assert ((codes == 32) | ((codes >= 0x2800) & (codes <= 0x28FF))).all()
    codes, _ = _settle({})
    assert ((codes > 0x2800) & (codes <= 0x28FF)).sum() > 100


def test_a_melody_note_lights_windows_in_its_own_part_of_town():
    st: dict = {}
    _settle(st)
    town = st["skyline"]
    notes = town["scene"]["win_note"]
    before = town["win"].copy()
    t0 = 4.0
    for i in range(12):
        S.skyline(_ctx(st, t=t0 + i / 30, dt=1 / 30, note=10, frame=1000 + i))
    lit = np.flatnonzero(town["win"] > before + 0.2)
    assert lit.size >= S.WINDOWS, "the note switched windows on"
    assert (np.abs(notes[lit] - 10) <= 1).all(), "on the right of town, where the high notes live"


def test_windows_go_out_again_but_a_few_stay_on_all_night():
    st: dict = {}
    _settle(st, note=None)
    for i in range(12):
        S.skyline(_ctx(st, t=4 + i / 30, dt=1 / 30, note=3, frame=500 + i))
    town = st["skyline"]
    floor = town["scene"]["floor"]
    peak = float((town["win"] - floor).sum())
    for i in range(90):
        S.skyline(_ctx(st, t=5 + i, dt=1.0, frame=900 + i, quiet=True))
    assert float((town["win"] - floor).sum()) < peak * 0.1
    assert (floor > 0).any() and np.allclose(town["win"][floor > 0], floor[floor > 0], atol=0.02)


def test_the_downbeat_blinks_the_tower_lights_and_shoves_the_traffic_on():
    st: dict = {}
    S.skyline(_ctx(st, beat=3, sure=0.9))
    S.skyline(_ctx(st, t=0.02, beat=0, sure=0.9))
    town = st["skyline"]
    assert town["blink"] > 0.9 and town["rush"] > 0.9
    for i in range(60):
        S.skyline(_ctx(st, t=0.05 + i / 60, beat=0, sure=0.9))
    assert town["blink"] < 0.1, "a blink, not a lamp left on"
    assert town["scene"]["masts"], "the tall buildings carry masts"


def test_traffic_runs_faster_with_a_beat_and_stands_nearly_still_in_silence():
    def travelled(**kw):
        st: dict = {}
        S.skyline(_ctx(st, **kw))
        start = st["skyline"]["cars"].copy()
        for i in range(30):
            S.skyline(_ctx(st, t=(i + 1) / 60, **{**kw, "beat": (i // 15) % 4 if kw.get("sure") else None}))
        return float(np.mean((st["skyline"]["cars"] - start) % 1.2))

    assert travelled(beat=0, sure=0.9) > 2.0 * travelled(quiet=True)


def test_the_same_seconds_at_30_and_120_frames_leave_the_same_town():
    def run(fps):
        st: dict = {}
        for i in range(int(3 * fps)):
            S.skyline(_ctx(st, t=i / fps, dt=1 / fps, note=5 if i == 0 else None, frame=0))
        return st["skyline"]["win"]

    assert np.allclose(run(30), run(120), atol=0.03)


def test_the_town_is_the_same_town_at_double_detail():
    """Pixels draw on twice the dots: the buildings must not move house."""
    one = S._scenery(H * 4, W * 2, 1.0)
    two = S._scenery(H * 8, W * 4, 1.0)
    a = one["roofline"][:: (W * 2) // 60][:60] / (H * 4)
    b = two["roofline"][:: (W * 4) // 60][:60] / (H * 8)
    assert np.mean(np.abs(a - b) < 0.03) > 0.85
    assert len(one["masts"]) == len(two["masts"]) == S.MASTS


def test_a_window_is_a_whole_square_until_it_is_out():
    """A fading window keeps every dot; only its colour goes down."""
    st: dict = {}
    _settle(st, w=190, h=50)
    town = st["skyline"]
    town["win"][:] = 1.0
    full, bright = S.skyline(_ctx(st, t=5.0, dt=0.0, w=190, h=50))
    town["win"][:] = 0.3
    faded, dim = S.skyline(_ctx(st, t=5.0, dt=0.0, w=190, h=50))
    assert (full == faded).all()
    assert (np.asarray(dim) < np.asarray(bright)).sum() > 50
    town["win"][:] = 0.0
    out, _ = S.skyline(_ctx(st, t=5.0, dt=0.0, w=190, h=50))
    assert (out != full).sum() > 50
