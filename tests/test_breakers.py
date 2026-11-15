"""Breakers: rollers leave the horizon on the downbeat and break four bars on, notes glint on the water."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from spektr_audio import modes as M  # noqa: E402
from spektr_audio.modes import Ctx  # noqa: E402
from spektr_audio.modes import breakers as B  # noqa: E402
from spektr_audio.palette import BUILTIN, Palette  # noqa: E402

PAL = Palette(BUILTIN["gruvbox"])
W, H = 120, 40
BPM = 120.0
BAR_S = 4 * 60 / BPM


def _ctx(st, t=0.0, dt=1 / 60, note=None, w=W, h=H, quiet=False, beat=None, sure=0.0, frame=0, tempo=0.0):
    chroma = np.full(12, 0.05, np.float32)
    chroma[[0, 4, 7]] = 0.5
    if note is not None:
        chroma[note] = 1.0
    b = np.full(16, 0.4)
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16),
               stereo=np.zeros((16, 2)), frame=frame, t=t, dt=dt, energy=0.0 if quiet else 0.3,
               silent=quiet, palette=PAL, state=st, chroma=chroma, beat_in_bar=beat, bar_confidence=sure,
               tempo_bpm=tempo)


def _play(st, seconds, t0=0.0, fps=30, on_frame=None):
    """Music with a sure bar at 120 BPM."""
    out = None
    for i in range(int(seconds * fps)):
        t = t0 + i / fps
        out = B.breakers(_ctx(st, t=t, dt=1 / fps, frame=i, beat=int(t / (BAR_S / 4)) % 4, sure=0.9, tempo=BPM))
        if on_frame:
            on_frame(t)
    return out


def test_registered_with_the_scenes_for_music_with_no_words():
    names = [m.name for m in M.MODES]
    assert names.index("Breakers") == names.index("Static Shooting Star") + 1
    assert M.get("Breakers").group == "lofi"
    assert "Breakers" not in M.DESKTOP_ONLY


def test_it_is_all_dots_so_it_can_go_as_pixels_and_draws_at_any_size():
    for w, h in ((12, 4), (40, 12), (80, 24), (190, 50), (380, 100)):
        codes, cidx = B.breakers(_ctx({}, w=w, h=h))
        assert codes.shape == (h, w) == np.asarray(cidx).shape
        assert ((codes == 32) | ((codes >= 0x2800) & (codes <= 0x28FF))).all()
    st: dict = {}
    codes, _ = _play(st, 4.0)
    assert ((codes > 0x2800) & (codes <= 0x28FF)).sum() > 100


def test_a_roller_leaves_on_the_downbeat_and_breaks_four_bars_on():
    st: dict = {}
    _play(st, 0.2)
    st["breakers"]["rollers"].clear()
    seen = {}

    def watch(t):
        rollers = st["breakers"]["rollers"]
        if rollers and "born" not in seen:
            seen["born"] = t
        if rollers and "broke" not in seen and rollers[0]["d"] >= 1.0:
            seen["broke"] = t

    _play(st, 5 * BAR_S + 0.5, t0=0.2, on_frame=watch)
    assert abs(seen["born"] % BAR_S) < 0.1 or abs(seen["born"] % BAR_S - BAR_S) < 0.1, "not born on a downbeat"
    assert abs((seen["broke"] - seen["born"]) - B.TRAVEL_BARS * BAR_S) < 0.15, "it did not take four bars"


def test_with_no_bar_the_sea_still_comes_in_and_never_fills_up():
    st: dict = {}
    first = B.breakers(_ctx(st, quiet=True))[0].copy()
    counts = []
    for i in range(1, 30 * 30):
        out = B.breakers(_ctx(st, t=i / 30, dt=1 / 30, frame=i, quiet=True))
        counts.append(len(st["breakers"]["rollers"]))
    assert (out[0] != first).any(), "a silent sea stood still"
    assert 3 <= min(counts[300:]) and max(counts) <= 8


def test_a_melody_note_is_a_glint_placed_by_its_pitch():
    def glint_for(note):
        st: dict = {}
        _play(st, 3.0)
        for i in range(12):
            B.breakers(_ctx(st, t=3 + i / 30, dt=1 / 30, note=note, frame=1000 + i))
        glints = st["breakers"]["glints"]
        assert glints, "the note put no glint on the water"
        return glints[-1]["u"]

    assert glint_for(1) < glint_for(10)


def test_glints_fade_and_stay_few():
    st: dict = {}
    for i in range(400):
        B.breakers(_ctx(st, t=i * 0.3, dt=0.3, note=i % 12, frame=i))
    assert 0 < len(st["breakers"]["glints"]) <= B.MAX_GLINTS
    for i in range(20):
        B.breakers(_ctx(st, t=200 + i, dt=1.0, quiet=True, frame=i))
    assert not st["breakers"]["glints"]


def test_it_is_the_same_sea_at_double_detail():
    """Pixels draw it on a grid twice as fine: the horizon and the shore sit at the same share of the height."""
    a, b = {}, {}
    B.breakers(_ctx(a, w=100, h=30))
    B.breakers(_ctx(b, w=200, h=60))
    sa, sb = a["breakers"]["scene"], b["breakers"]["scene"]
    assert abs(sb["yh"] - 2 * sa["yh"]) <= 1 and abs(sb["ys"] - 2 * sa["ys"]) <= 1 and sb["unit"] == 2 * sa["unit"]


def test_a_new_size_mid_song_keeps_the_rollers():
    st: dict = {}
    _play(st, 2.0)
    before = [r["d"] for r in st["breakers"]["rollers"]]
    B.breakers(_ctx(st, t=2.0, dt=1e-6, w=200, h=60, beat=st["breakers"]["beat"], sure=0.9, tempo=BPM))
    assert [round(r["d"], 3) for r in st["breakers"]["rollers"]] == [round(d, 3) for d in before]
