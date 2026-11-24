"""Twin Storms' infinity loop: a fast tempo joins the two storms into one figure-eight, a slow one
lets them go, gently. The beat keeps driving them either way, and the tablet's streaks follow the
same loop as the terminal's dots."""
from __future__ import annotations

import numpy as np

from spektr_audio.modes import Ctx
from spektr_audio.modes import wild as WI
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN["ember"])
FPS = 60


def _ctx(st, k, bpm, w=190, h=50, silent=False):
    t = k / FPS
    bs = 60 / bpm
    ph = (t / bs) % 1.0
    hit = ph < 1 / (FPS * bs)
    b = np.random.default_rng(k // 6).random(16)
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=np.zeros(16), stereo=np.zeros((16, 2)),
               frame=k, t=t, dt=1 / FPS, energy=0.0 if silent else 0.5, silent=silent, palette=PAL, state=st,
               onsets=1 if hit else 0, onset_seq=int(t / bs), onset_strength=0.8 if hit else 0.0,
               tempo_bpm=bpm, beat_phase=ph, bar_confidence=0.9, beat_in_bar=int(t / bs) % 4,
               bar_phase=(t / bs / 4) % 1.0)


def _run(st, sched, frames, start=0, gpu=False):
    out = []
    for k in range(start, start + frames):
        c = _ctx(st, k, sched(k / FPS))
        if gpu:
            WI.twin_storms_gpu(c)
        else:
            WI.twin_storms(c)
        s = c.scratch("twin_storms", lambda: None)
        out.append((s["loop"], np.stack([s["px"], s["py"]], 1).copy()))
    return out


def test_a_fast_tempo_joins_the_storms_into_a_figure_eight():
    st = {}
    run = _run(st, lambda t: 140.0, 5 * FPS)
    assert run[-1][0] > 0.97
    # On the loop: every particle near the lemniscate the loop is drawn on.
    pts = run[-1][1]
    s = st[("twin_storms", 190, 50)]
    eye = WI._TS_EYE * WI._plane(_ctx({}, 0, 140)).get("aspect")
    t = np.linspace(0, 2 * np.pi, 4000)
    x, y, _, _ = WI._ts_lemniscate(t, WI._ts_reach(eye))
    d = np.min(np.hypot(pts[:, :1] - x[None], pts[:, 1:] - y[None]), axis=1)
    assert np.median(d) < 0.15 and np.percentile(d, 95) < 0.6
    # Both lobes are full, and particles really cross between them.
    assert (pts[:, 0] < -0.3).sum() > 150 and (pts[:, 0] > 0.3).sum() > 150


def test_a_slow_tempo_never_joins_them():
    st = {}
    run = _run(st, lambda t: 100.0, 4 * FPS)
    assert max(L for L, _ in run) == 0.0


def test_between_the_two_tempos_it_stays_as_it_was():
    st = {}
    _run(st, lambda t: 140.0, 3 * FPS)
    run = _run(st, lambda t: 119.0, 3 * FPS, start=3 * FPS)
    assert run[-1][0] > 0.97
    st2 = {}
    run2 = _run(st2, lambda t: 119.0, 3 * FPS)
    assert run2[-1][0] == 0.0


def test_it_breaks_off_slowly_when_the_tempo_falls():
    st = {}
    _run(st, lambda t: 140.0, 5 * FPS)
    run = _run(st, lambda t: 100.0, 20 * FPS, start=5 * FPS)
    loops = [L for L, _ in run]
    assert loops[FPS] > 0.5            # a second later it is still mostly a loop
    assert all(a >= b for a, b in zip(loops, loops[1:]))
    assert loops[-1] == 0.0            # and in the end two storms again


def test_silence_lets_go_too():
    st = {}
    _run(st, lambda t: 140.0, 4 * FPS)
    for k in range(4 * FPS, 30 * FPS):
        WI.twin_storms(_ctx(st, k, 140.0, silent=True))
    assert st[("twin_storms", 190, 50)]["loop"] == 0.0


def test_nothing_jumps_while_joining_or_looped():
    st = {}
    run = _run(st, lambda t: 140.0, 8 * FPS)
    steps = [np.hypot(*(b - a).T) for (_, a), (_, b) in zip(run, run[1:])]
    assert max(s.max() for s in steps) < 0.2


def test_the_tablets_streaks_end_where_the_loops_particles_are():
    st = {}
    for k in range(5 * FPS):
        c = _ctx(st, k, 140.0)
        P = WI.twin_storms_gpu(c)
    s = st[("twin_storms", 190, 50)]
    assert s["loop"] > 0.97
    n, m = int(P[2]), int(P[3])
    f = np.frombuffer(WI.twin_storms_gpu_bytes(c, False), "<f4").astype(np.float64)
    pts = f[:n * 4].reshape(n, 4)
    dr, dc = c.dot_rows, c.dot_cols
    assert np.allclose(pts[:, 0], s["px"] * (dr / 2) + dc / 2 - 0.5, atol=1e-2)
    assert np.allclose(pts[:, 1], s["py"] * (dr / 2) + dr / 2 - 0.5, atol=1e-2)
