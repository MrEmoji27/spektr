"""Lighthouse: the beam turns with the bar, melody notes put out ships, the downbeat breaks on the rocks."""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from spektr_audio import modes as M  # noqa: E402
from spektr_audio.modes import Ctx  # noqa: E402
from spektr_audio.modes import lighthouse as L  # noqa: E402
from spektr_audio.palette import BUILTIN, Palette  # noqa: E402

PAL = Palette(BUILTIN["gruvbox"])
W, H = 120, 40


def _ctx(st, t=0.0, dt=1 / 60, note=None, w=W, h=H, quiet=False, beat=None, sure=0.0, frame=0, bar=0.0):
    chroma = np.full(12, 0.05, np.float32)
    chroma[[0, 4, 7]] = 0.5
    if note is not None:
        chroma[note] = 1.0
    b = np.full(16, 0.4)
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16),
               stereo=np.zeros((16, 2)), frame=frame, t=t, dt=dt, energy=0.0 if quiet else 0.3,
               silent=quiet, palette=PAL, state=st, chroma=chroma, beat_in_bar=beat, bar_confidence=sure,
               bar_phase=bar)


def _settle(st, seconds=4.0, **kw):
    out = None
    for i in range(int(seconds * 30)):
        out = L.lighthouse(_ctx(st, t=i / 30, dt=1 / 30, frame=i, **kw))
    return out


def test_registered_with_the_scenes_for_music_with_no_words():
    names = [m.name for m in M.MODES]
    assert names.index("Lighthouse") == names.index("Skyline") + 1
    assert M.get("Lighthouse").group == "lofi"


def test_it_is_all_dots_so_it_can_go_as_pixels_and_draws_at_any_size():
    for w, h in ((12, 4), (40, 12), (80, 24), (190, 50), (380, 100)):
        codes, cidx = L.lighthouse(_ctx({}, w=w, h=h))
        assert codes.shape == (h, w) == np.asarray(cidx).shape
        assert ((codes == 32) | ((codes >= 0x2800) & (codes <= 0x28FF))).all()
    codes, _ = _settle({})
    assert ((codes > 0x2800) & (codes <= 0x28FF)).sum() > 100


def test_a_melody_note_puts_a_ship_on_the_horizon_by_its_pitch():
    def ship_for(note):
        st: dict = {}
        _settle(st)
        for i in range(12):
            L.lighthouse(_ctx(st, t=4 + i / 30, dt=1 / 30, note=note, frame=1000 + i))
        ships = st["lighthouse"]["ships"]
        assert ships, "the note put a ship out"
        return ships[-1]["x"]

    low, high = ship_for(1), ship_for(10)
    assert low < high < L.HEAD_X, "low notes far out, high notes close in, none on the rocks"


def test_ships_fade_and_the_sea_does_not_fill_up():
    st: dict = {}
    for i in range(400):
        L.lighthouse(_ctx(st, t=i * 0.3, dt=0.3, note=i % 12, frame=i))
    assert 0 < len(st["lighthouse"]["ships"]) <= L.MAX_SHIPS
    for i in range(80):
        L.lighthouse(_ctx(st, t=200 + i, dt=1.0, quiet=True, frame=i))
    assert not st["lighthouse"]["ships"]


def test_the_lens_turns_with_the_bar_and_flashes_on_the_downbeat():
    st: dict = {}
    for i in range(240):                       # two bars of two seconds
        t = i / 60
        L.lighthouse(_ctx(st, t=t, beat=int(t / 0.5) % 4, sure=0.9, bar=(t / 2.0) % 1.0))
    turn = st["lighthouse"]["turn"]
    want = math.tau * ((239 / 60 / 2.0) % 1.0)
    assert abs((turn - want + math.pi) % math.tau - math.pi) < 0.2, "locked to the bar"
    # At the top of the bar the beam points at us: nothing lies across the sky, the lamp flares.
    assert abs(math.cos(turn)) > 0.95


def test_with_no_bar_the_lens_turns_slowly_on_its_own():
    st: dict = {}
    L.lighthouse(_ctx(st))
    start = st["lighthouse"]["turn"]
    for i in range(60):
        L.lighthouse(_ctx(st, t=(i + 1) / 60))
    assert math.isclose((st["lighthouse"]["turn"] - start) % math.tau, math.tau / L.TURN_S, rel_tol=0.05)


def test_the_beam_lies_across_the_sky_when_side_on_and_is_gone_when_end_on():
    st: dict = {}
    L.lighthouse(_ctx(st, w=190, h=50))
    sc = st["lighthouse"]["scene"]

    def beam_dots(turn):
        heat = np.zeros((200, 380), np.float32)
        L._beam(heat, sc, turn)
        return int((heat[:, :200] > 0.1).sum())           # the sky left of the headland

    assert beam_dots(math.pi / 2) > 20 * max(1, beam_dots(0.0))


def test_the_downbeat_breaks_on_the_rocks_and_the_spray_is_gone_again():
    st: dict = {}
    L.lighthouse(_ctx(st, beat=3, sure=0.9))
    L.lighthouse(_ctx(st, t=0.02, beat=0, sure=0.9))
    sea = st["lighthouse"]
    assert sea["crash"] > 0.9 and sea["swell"] > 0.9
    for i in range(240):
        L.lighthouse(_ctx(st, t=0.05 + i / 60, beat=0, sure=0.9))
    assert sea["crash"] < 0.02
    L.lighthouse(_ctx(st, t=5.0, beat=1, sure=0.9))
    assert sea["crash"] < 0.02, "only the downbeat breaks"


def test_the_same_seconds_at_30_and_120_frames_leave_the_same_sea():
    def run(fps):
        st: dict = {}
        for i in range(int(3 * fps)):
            L.lighthouse(_ctx(st, t=i / fps, dt=1 / fps, note=5 if i == 0 else None, frame=0))
        s = st["lighthouse"]
        return s["turn"], s["sea"], [round(x["x"], 3) for x in s["ships"]]

    a, b = run(30), run(120)
    assert abs(a[0] - b[0]) < 0.05 and abs(a[1] - b[1]) < 0.05 and len(a[2]) == len(b[2])


def test_the_headland_is_the_same_headland_at_double_detail():
    one = L._scenery(H * 4, W * 2, 1.0)
    two = L._scenery(H * 8, W * 4, 1.0)
    a = one["top"][:: (W * 2) // 60][:60] / (H * 4)
    b = two["top"][:: (W * 4) // 60][:60] / (H * 8)
    assert np.allclose(a, b, atol=0.02)
    assert abs(one["lamp"][0] / (W * 2) - two["lamp"][0] / (W * 4)) < 0.01
    assert abs(one["lamp"][1] / (H * 4) - two["lamp"][1] / (H * 8)) < 0.02
