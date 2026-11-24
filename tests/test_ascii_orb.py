"""ASCII Orb: a lit globe turning in space, all in ASCII. It moves every frame, music or not;
a kick swells it and throws a shock ring; the spectrum bulges its rim; it is cheap enough."""
from __future__ import annotations

import time

import numpy as np

from spektr_audio import modes as M
from spektr_audio.modes import Ctx
from spektr_audio.modes import ascii_orb as O
from spektr_audio.palette import BUILTIN, Palette
from spektr_audio.render import SPACE

PAL = Palette(BUILTIN["gruvbox"])
W, H = 150, 44


def _ctx(st, t=0.0, dt=1 / 60, w=W, h=H, quiet=False, kick=0.0, seq=0, level=0.5, bands=None):
    b = np.zeros(16) if quiet else (np.full(16, level) if bands is None else np.asarray(bands, float))
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=0, t=t, dt=dt, energy=0.0 if quiet else 0.3, silent=quiet, palette=PAL, state=st,
               onset_seq=seq, onsets=int(kick > 0), onset_strength=kick,
               drums={"kick": kick, "snare": 0.0, "hat": 0.0})


def _play(st, seconds=1.0, fps=60, t0=0.0, **kw):
    out = None
    for i in range(int(seconds * fps)):
        out = O.ascii_orb(_ctx(st, t=t0 + i / fps, dt=1 / fps, **kw))
    return out


def _orb_points(st) -> int:
    g = st["ascii_orb"]["grid"]
    light = O._light(_ctx(st), st["ascii_orb"], g)
    return int((light[g["box"]] > 0.09).sum())


def test_it_is_listed_with_the_scenes_and_desktop_only():
    m = M.get("ASCII Orb")
    assert m is not None and m.group == "scenes"
    assert "ASCII Orb" in M.DESKTOP_ONLY


def test_every_character_is_printable_ascii_or_a_blank():
    out = _play({}, 1.0, kick=0.9)
    codes = out[0]
    ok = (codes == SPACE) | ((codes >= 32) & (codes <= 126))
    assert ok.all() and codes.shape == (H, W) and out[1].shape == (H, W)


def test_it_turns_in_silence_and_never_stands_still():
    st = {}
    a = _play(st, 1.0, quiet=True)[0].copy()
    b = _play(st, 0.5, t0=1.0, quiet=True)[0]
    assert (a != b).any()


def test_a_kick_swells_the_orb_and_throws_a_shock_ring():
    st = {}
    _play(st, 1.0, level=0.3)
    calm = _orb_points(st)
    O.ascii_orb(_ctx(st, t=1.0, kick=1.0, seq=1, level=0.3))
    assert st["ascii_orb"]["waves"] and _orb_points(st) > calm


def test_a_loud_low_end_bulges_the_rim_at_the_bottom():
    low = np.r_[np.ones(4), np.zeros(12)]
    st = {}
    _play(st, 1.0, bands=low)
    rim = st["ascii_orb"]["rim"]
    assert rim[0] > 0.5 and rim[-1] < 0.1


def test_the_spin_never_jumps():
    st = {}
    spins = []
    for i in range(120):
        O.ascii_orb(_ctx(st, t=i / 60, kick=1.0 if i % 30 == 0 else 0.0, seq=i // 30))
        spins.append(st["ascii_orb"]["spin"])
    steps = np.diff(spins)
    assert (steps > 0).all() and steps.max() < 0.1          # under 0.1 rad a frame, even on a kick


def test_a_small_screen_draws_nothing_and_does_not_fail():
    out = O.ascii_orb(_ctx({}, w=12, h=5))
    assert (out[0] == SPACE).all()


def test_it_is_cheap_enough_at_the_users_size():
    st = {}
    _play(st, 0.3, w=190, h=50)
    took = []
    for i in range(30):
        t0 = time.perf_counter()
        O.ascii_orb(_ctx(st, t=1 + i / 60, w=190, h=50))
        took.append(time.perf_counter() - t0)
    assert float(np.median(took)) < 0.012                  # 4-5 ms measured; a slow CI box has room
