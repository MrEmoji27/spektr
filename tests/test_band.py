"""Band: a drum kit, keys and a bass amp played by the onset detector, over a lane of every hit."""
from __future__ import annotations

import numpy as np
import pytest

import spektr_audio.modes as M
from spektr_audio.analysis import N_BANDS
from spektr_audio.modes import Ctx
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN["gruvbox"])


def _ctx(st, k, w=110, h=30, drum=None, level=0.4):
    t = k / 60
    bands = np.full(N_BANDS, level)
    drums = {"kick": 0.0, "snare": 0.0, "hat": 0.0}
    if drum:
        drums[drum] = 1.0
    return Ctx(w=w, h=h, bands=bands, peaks=bands, bands_l=bands, bands_r=bands, wave=np.zeros(512),
               stereo=np.zeros((512, 2)), frame=k, t=t, dt=1 / 60, energy=level, silent=False,
               palette=PAL, state=st, onsets=1 if drum else 0, onset_strength=0.8 if drum else 0.0,
               drums=drums, tempo_bpm=120.0, beat_phase=(t * 2) % 1.0, beat_in_bar=int(t * 2) % 4,
               bar_confidence=0.9, chroma=np.linspace(0, 1, 12, dtype=np.float32))


def _text(codes):
    return "\n".join("".join(map(chr, row)) for row in codes)


def test_it_is_a_desktop_scene_after_keys():
    m = M.get("Band")
    assert m is not None and m.group == "scenes" and "Band" in M.DESKTOP_ONLY
    names = [x.name for x in M.MODES]
    assert names.index("Band") == names.index("Keys") + 1


@pytest.mark.parametrize("drum", ["kick", "snare", "hat"])
def test_each_drum_lands_in_its_own_lane_and_lights_the_kit(drum):
    fn = M.get("Band").fn
    st: dict = {}
    for k in range(30):
        fn(_ctx(st, k))
    quiet = fn(_ctx(st, 30))
    hit = fn(_ctx(st, 31, drum=drum))
    lanes = {"kick": "KICK", "snare": "SNARE", "hat": "HAT"}
    row = next(i for i, line in enumerate(_text(hit[0]).splitlines()) if line.startswith(lanes[drum]))
    marks = {"kick": "●", "snare": "◆", "hat": "▲"}
    assert marks[drum] in "".join(map(chr, hit[0][row]))
    assert (hit[0] != quiet[0]).sum() + (hit[1] != quiet[1]).sum() > 10
    state = st[("band", 110, 30)]
    assert state[drum] >= 0.89


def test_the_hat_snaps_shut_and_opens_again():
    fn = M.get("Band").fn
    st: dict = {}
    for k in range(20):
        fn(_ctx(st, k))
    fn(_ctx(st, 20, drum="hat"))
    shut = st[("band", 110, 30)]["hat_gap"]
    for k in range(21, 60):
        fn(_ctx(st, k))
    assert shut == 0.0 and st[("band", 110, 30)]["hat_gap"] > 0.8


def test_old_hits_scroll_away():
    fn = M.get("Band").fn
    st: dict = {}
    fn(_ctx(st, 0, drum="kick"))
    for k in range(1, 300):
        fn(_ctx(st, k))
    assert not st[("band", 110, 30)]["hits"]


@pytest.mark.parametrize("size", [(1, 1), (39, 30), (40, 11), (40, 12), (400, 100)])
def test_any_size(size):
    w, h = size
    st: dict = {}
    out = M.get("Band").fn(_ctx(st, 0, w=w, h=h, drum="snare"))
    assert out[0].shape == (h, w) and out[1].shape == (h, w)
