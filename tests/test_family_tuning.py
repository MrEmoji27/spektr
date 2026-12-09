"""Mode tuning by family (modes/_shared.py): the scenic swell and glow, the wild slam by tempo."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from spektr_audio.modes import _shared as S


@pytest.fixture(autouse=True)
def fresh_swell(monkeypatch):
    monkeypatch.setattr(S, "_SWELL", {"frame": None, "ref": S.SCENIC_FLOOR, "env": 0.0, "held": -1.0,
                                      "avg": 0.0, "t": 0.0, "glow": 0.0, "aim": 0.0, "kick": None})


class Clock:
    """A stream of frames for scenic_swell: energy and kicks over time, at 60 frames a second."""

    def __init__(self, bpm: float = 0.0):
        self.frame, self.bpm, self.seq, self.kick = 0, bpm, 0, 0.0

    def step(self, energy: float, kick: bool = False, silent: bool = False):
        self.frame += 1
        if kick:
            self.seq += 1
        hits = SimpleNamespace(band_seq=np.array([self.seq, 0, 0, 0, 0]))
        env = np.array([0.9 if kick else 0.0, 0, 0, 0, 0], dtype=np.float32)
        ctx = SimpleNamespace(frame=self.frame, dt=1 / 60, silent=silent, energy=energy, hits=hits,
                              tempo_bpm=self.bpm, hit_env=lambda: env)
        return S.scenic_swell(ctx)

    def run(self, seconds: float, energy: float, **kw):
        out = None
        for _ in range(int(seconds * 60)):
            out = self.step(energy, **kw)
        return out


def test_a_quiet_piece_swells_as_far_as_a_loud_one():
    """The level is the song's own: a quiet piece reaches the same swell, it is not stuck low."""
    quiet, loud = Clock(), Clock()
    q = quiet.run(6.0, 0.03)[0]
    S._SWELL.update(frame=None, ref=S.SCENIC_FLOOR, env=0.0, avg=0.0, t=0.0)
    l_ = loud.run(6.0, 0.30)[0]
    assert q > 0.9 and l_ > 0.9


def test_a_swell_holds_then_fades_gracefully_not_at_once():
    c = Clock()
    c.run(6.0, 0.2)
    peak = c.run(0.1, 0.2)[0]
    soon = c.run(0.3, 0.02)[0]                 # inside the hold
    later = c.run(1.0, 0.02)[0]
    gone = c.run(6.0, 0.02)[0]
    assert soon > 0.95 * peak                  # held
    assert gone < later < soon                 # then falling...
    assert later > 0.3 * peak                  # ...over seconds, not one frame


def test_a_steady_song_gets_no_lift_and_a_swell_over_its_average_does():
    c = Clock()
    over = c.run(40.0, 0.2)[1]                 # the average follows in 8 s
    assert over < 0.05
    c.run(4.0, 0.08)                           # a quiet passage...
    rise = c.run(0.8, 0.25)[1]                 # ...and the music swells back up
    assert rise > 0.08                         # lifted, where the steady song got none


def test_a_kick_breathes_in_and_out_within_the_beat():
    c = Clock(bpm=104.0)
    c.run(4.0, 0.3)
    c.step(0.3, kick=True)
    rising = [c.step(0.3)[2] for _ in range(6)]
    assert rising[-1] > rising[0] > 0.0        # eased in, not a jump
    beat = 60.0 / 104.0
    after = c.run(beat, 0.3)[2]
    assert after < 0.2 * max(rising)           # spent before the next beat


def test_silence_is_not_levelled_up():
    c = Clock()
    c.run(3.0, 0.2)
    env = c.run(8.0, 0.0, silent=True)[0]
    assert env < 0.05


def test_the_slam_grows_with_the_tempo():
    assert S.slam_scale(0.0) == 1.0
    assert S.slam_scale(90.0) == pytest.approx(S.SLAM_SLOW)
    assert S.slam_scale(200.0) == pytest.approx(S.SLAM_FAST)
    assert S.slam_scale(100.0) < S.slam_scale(130.0) < S.slam_scale(160.0)


def test_family_in_touches_only_the_scenic_modes():
    from spektr_audio import modes

    c = Clock()
    c.run(2.0, 0.05)
    lofi = next(m for m in modes.MODES if m.group == "lofi")
    wild = next(m for m in modes.MODES if m.group == "wild")
    hits = SimpleNamespace(band_seq=np.zeros(5, dtype=np.int64))
    ctx = SimpleNamespace(frame=c.frame, dt=1 / 60, silent=False, energy=0.05, hits=hits, tempo_bpm=0.0,
                          hit_env=lambda: np.zeros(5, np.float32))
    S.family_in(wild, ctx)
    assert ctx.energy == 0.05
    S.family_in(lofi, ctx)
    assert ctx.energy > 0.2                    # levelled: the quiet piece reads near full


def test_the_scenic_lift_leaves_faint_glows_alone():
    """Lifting the faint halo round Lanterns' moon made the moon look bigger (user, 2026-12-01)."""
    from spektr_audio import modes
    from spektr_audio.palette import RAMP_STEPS

    lofi = next(m for m in modes.MODES if m.group == "lofi")
    c = Clock()
    c.run(4.0, 0.05)
    c.run(0.6, 0.30)                           # a swell: there is a lift to give
    top = RAMP_STEPS - 1
    faint, bright = int(top * 0.53), int(top * 0.85)      # Lanterns' moon halo, its disc
    codes = np.full((4, 8), 0x28FF, dtype=np.int64)
    cidx = np.array([[faint] * 4 + [bright] * 4] * 4, dtype=np.int64)
    state: dict = {}
    ctx = SimpleNamespace(frame=c.frame, dt=1 / 60, silent=False, energy=0.3, tempo_bpm=0.0, t=10.0,
                          hits=SimpleNamespace(band_seq=np.array([c.seq, 0, 0, 0, 0])),
                          hit_env=lambda: np.zeros(5, np.float32), changed=lambda: False,
                          scratch=lambda k, f: state.setdefault(k, f() if callable(f) else f))
    _, out = S.hit_post(lofi, ctx, (codes, cidx))[:2]
    assert (out[:, :4] == faint).all()         # the halo stays as the mode drew it
    assert (out[:, 4:] > bright).all()         # the lit parts swell


def test_the_scenic_lift_by_table_matches_lifting_each_cell():
    """The scenic lift is a table by colour (4.5 ms a frame at fine detail as float maths over
    every cell, 2026-12-10). It must give the steps the per-cell sum gave, out-of-range colours
    included."""
    from spektr_audio import modes
    from spektr_audio.palette import RAMP_STEPS

    lofi = next(m for m in modes.MODES if m.group == "lofi")
    c = Clock()
    c.run(4.0, 0.05)
    c.run(0.6, 0.30)
    top = RAMP_STEPS - 1
    rng = np.random.default_rng(5)
    codes = np.where(rng.random((40, 90)) < 0.7, 0x28FF, 0x2800).astype(np.int64)
    cidx = rng.integers(-1, top + 3, codes.shape).astype(np.int64)
    state: dict = {}
    ctx = SimpleNamespace(frame=c.frame, dt=1 / 60, silent=False, energy=0.3, tempo_bpm=0.0, t=10.0,
                          hits=SimpleNamespace(band_seq=np.array([c.seq, 0, 0, 0, 0])),
                          hit_env=lambda: np.zeros(5, np.float32), changed=lambda: False,
                          scratch=lambda k, f: state.setdefault(k, f() if callable(f) else f))
    _, over, glow = S.scenic_swell(ctx)
    lift = S.SCENIC_LIFT * over + S.SCENIC_GLOW_LIFT * glow
    assert lift > 0.05
    _, out = S.hit_post(lofi, ctx, (codes, cidx))[:2]
    lit = codes != 0x2800
    weight = np.clip((cidx / top - S.SCENIC_LIT_FROM) / (S.SCENIC_LIT_FULL - S.SCENIC_LIT_FROM), 0.0, 1.0)
    lw = lift * weight
    steps = np.rint(lw * cidx + lw * 0.25 * (top - cidx)).astype(np.int64)
    want = np.where(lit & (weight > 0.0), np.minimum(cidx + steps, top), cidx)
    assert np.array_equal(out, want)
