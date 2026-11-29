"""The wild family's slam (modes/_shared.py ``wild_beat``, ``wild_slam``): every beat lands hard,
the sub-families each their own way, Crosscurrent hardest; nothing outside the family touched."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np

from spektr_audio.modes import Ctx
from spektr_audio.modes import _shared as S
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN["magenta"])


def _ctx(state, k, *, bpm=150.0, phase=0.0, hits=None, silent=False, drops=0, w=40, h=12):
    b = np.full(16, 0.4)
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=k / 60.0, dt=1 / 60.0, energy=0.4, silent=silent, palette=PAL, state=state,
               tempo_bpm=bpm, beat_phase=phase, hits=hits, drops=drops)


def _mode(name, group="wild"):
    return SimpleNamespace(name=name, group=group, is_plugin=False)


def _picture(w=40, h=12):
    codes = np.full((h, w), 0x2800, dtype=np.int32)
    codes[h // 2 - h // 6:h // 2 + h // 6, w // 2 - w // 6:w // 2 + w // 6] = 0x28FF
    return codes, np.full((h, w), 10, dtype=np.int32)


def _beats(state, phases, **kw):
    """Feed the beat clock's phase frame by frame; the frames the slam hit on."""
    return [k for k, ph in enumerate(phases) if S.wild_beat(_ctx(state, k, phase=ph, **kw))[0] > 0]


def test_a_slam_lands_on_each_wrap_of_the_beat_clock():
    phases = [(k * 0.1) % 1.0 for k in range(40)]
    hit = _beats({}, phases)
    assert hit == [k for k in range(1, 40) if phases[k] < phases[k - 1]]


def test_silence_slams_nothing():
    assert _beats({}, [(k * 0.1) % 1.0 for k in range(40)], silent=True) == []


def test_modes_outside_the_family_are_left_alone():
    pic = _picture()
    state = {}
    S.wild_beat(_ctx(state, 0, phase=0.9))
    out = S.wild_slam(_mode("Lanterns", "lofi"), _ctx(state, 1, phase=0.0), pic)
    assert out is pic


def _slammed(name, w=160, h=48):
    state = {}
    m = _mode(name)
    S.wild_slam(m, _ctx(state, 0, phase=0.9, w=w, h=h), _picture(w, h))
    return S.wild_slam(m, _ctx(state, 1, phase=0.0, w=w, h=h), _picture(w, h))


def test_each_sub_family_slams_its_own_way_and_crosscurrent_hardest():
    before_codes, before_cidx = _picture(160, 48)
    lit_before = int((before_codes != 0x2800).sum())
    storm, ride, game, flagship = (_slammed(n) for n in ("Riptide", "Tunnel", "Tetris", "Crosscurrent"))
    grown = {n: int((o[0] != 0x2800).sum()) for n, o in
             (("storm", storm), ("ride", ride), ("game", game), ("flagship", flagship))}
    assert grown["game"] == lit_before, "games do not zoom: the grid stays readable"
    assert grown["ride"] > lit_before and grown["storm"] >= lit_before
    assert grown["flagship"] > grown["ride"], "Crosscurrent punches hardest"
    assert int(flagship[1].max()) > int(before_cidx.max()), "the lit cells flare up the ramp"
    assert not np.array_equal(game[0], before_codes), "games bump instead"


def test_retro_is_a_scene_and_is_not_slammed():
    """Retro is a calm sunset grid. Filed with the wild rides it was thrown at the viewer on
    every beat (2026-11-29)."""
    from spektr_audio.modes import families

    assert families.place("Retro", "scenes") == ("night", "scenes")
    state, pic = {}, _picture(40, 12)
    S.wild_slam(_mode("Retro", "scenes"), _ctx(state, 0, phase=0.9, w=40, h=12), pic)
    assert S.wild_slam(_mode("Retro", "scenes"), _ctx(state, 1, phase=0.0, w=40, h=12), pic) is pic
