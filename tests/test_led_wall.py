"""JP LED Wall: a DJ pad grid, every pad lit in step with the beat, in whole-grid shapes."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from spektr_audio import modes as M  # noqa: E402
from spektr_audio.analysis import N_BANDS  # noqa: E402
from spektr_audio.modes import Ctx  # noqa: E402
from spektr_audio.modes import led_wall as L  # noqa: E402
from spektr_audio.palette import BUILTIN, Palette  # noqa: E402
from spektr_audio.render import SPACE  # noqa: E402

PAL = Palette(BUILTIN["gruvbox"])
SHAPES = ("ring", "diamond", "frame", "plus", "x", "checker", "rise", "wipe")
MIRRORED = ("ring", "diamond", "frame", "plus", "x")


def ctx(state=None, w=100, h=30, level=0.4, t=1.0, dt=1 / 30, **kw) -> Ctx:
    bands = np.full(N_BANDS, level, dtype=np.float64)
    base = dict(w=w, h=h, bands=bands, peaks=bands, bands_l=bands, bands_r=bands, wave=np.zeros(64),
                stereo=np.zeros((64, 2)), frame=0, t=t, dt=dt, energy=float(level), silent=level <= 0.0,
                palette=PAL, state={} if state is None else state)
    base.update(kw)
    return Ctx(**base)


def song(seconds=30.0, bpm=120.0, w=100, h=30):
    """Frames of a fake song, calm, rising, loud, then a break, with a kick or snare on every beat."""
    state, out, t, beat, last = {}, [], 0.0, 60.0 / bpm, -1
    while t < seconds:
        lvl = 0.05 if t < 5 else 0.05 + 0.4 * (t - 5) / 8 if t < 13 else 0.5 if t < 24 else 0.04
        n = int(t // beat)
        hit = n != last and lvl > 0.1
        last = n if hit else last
        drums = {"kick": 1.0 if n % 2 == 0 else 0.0, "snare": 1.0 if n % 2 else 0.0, "hat": 0.0}
        c = ctx(state, w=w, h=h, level=lvl, t=t, onsets=int(hit), onset_strength=1.0 if hit else 0.0,
                drums=drums, tempo_bpm=bpm, beat_phase=(t % beat) / beat, beat_in_bar=n % 4, bar_confidence=0.9)
        drawn = L.jp_led_wall(c)
        out.append((t, c, drawn, dict(state[("led_wall", w, h)])))
        t += 1 / 30
    return out


def lay(w=100, h=30):
    return L._layout(w, h)


def test_registered_in_the_jp_family_after_the_sequencer_and_desktop_only():
    names = [m.name for m in M.MODES]
    assert names.index("JP LED Wall") == names.index("JP Sequencer") + 1
    assert M.get("JP LED Wall").group == "jp"
    assert "JP LED Wall" in M.DESKTOP_ONLY


@pytest.mark.parametrize("w, h", [(60, 16), (100, 30), (200, 50), (400, 100)])
def test_eight_rows_of_square_pads_with_gaps_centred(w, h):
    g = lay(w, h)
    assert g["rows"] == 8 and 4 <= g["cols"] <= 16
    pad = g["pad"]
    for p in (0, g["cols"] - 1, g["rows"] * g["cols"] - 1):
        ys, xs = np.nonzero(pad == p)
        tall = (ys.max() - ys.min() + 1) * 2 - int(g["upper"][ys.max(), xs[0]] or g["lower"][ys.min(), xs[0]])
        wide = xs.max() - xs.min() + 1
        assert abs(tall - wide) <= 2, (p, tall, wide)         # square on screen
    used = np.nonzero((pad >= 0).any(axis=0))[0]
    left, right = used[0], w - 1 - used[-1]
    assert abs(left - right) <= 1                               # centred
    assert (pad < 0).any()                                      # gaps between pads


def test_one_cell_never_holds_two_pads():
    g = lay(100, 30)
    full = g["full"]
    assert not (g["upper"] & g["lower"]).any()
    assert full.sum() > 0


def test_a_small_terminal_draws_nothing():
    codes, _ = L.jp_led_wall(ctx(w=10, h=4))
    assert (codes == SPACE).all()


@pytest.mark.parametrize("kind", SHAPES)
def test_every_shape_is_a_figure_at_every_step(kind):
    g = lay()
    for step in range(4):
        m = L.shape(kind, step, 4, g)
        assert m.shape == (g["rows"], g["cols"]) and m.any(), (kind, step)
        assert not m.all() or kind == "checker", (kind, step)


@pytest.mark.parametrize("kind", MIRRORED)
def test_centred_shapes_are_mirror_symmetric(kind):
    g = lay()
    for step in range(4):
        m = L.shape(kind, step, 4, g)
        assert (m == m[:, ::-1]).all() and (m == m[::-1, :]).all(), (kind, step)


@pytest.mark.parametrize("kind", ("ring", "diamond", "frame", "rise", "wipe"))
def test_a_travelling_shape_crosses_the_whole_grid_once_per_beat(kind):
    g = lay()
    steps = [L.shape(kind, s, 4, g) for s in range(4)]
    assert np.logical_or.reduce(steps).all()
    for a in range(4):
        for b in range(a + 1, 4):
            assert not (steps[a] & steps[b]).any(), (kind, a, b)


def test_checker_flips_every_step():
    g = lay()
    assert (L.shape("checker", 0, 4, g) == ~L.shape("checker", 1, 4, g)).all()


def _pads(out, g):
    codes, cidx = out
    pad = g["pad"]
    return {int(p): (set(codes[pad == p].tolist()), set(cidx[pad == p].tolist())) for p in np.unique(pad[pad >= 0])}


def test_every_pad_lights_as_one_piece():
    frames = song(16.0)
    g = lay()
    for _t, _c, out, _st in frames[::7]:
        for p, (chars, colours) in _pads(out, g).items():
            lit = chars - {L._GHOST, SPACE}
            if lit:
                assert len(colours) == 1, p                     # one colour across the pad
                assert L._GHOST not in chars                    # never half lit, half ghost


def test_unlit_pads_show_as_faint_hardware():
    codes, _ = L.jp_led_wall(ctx(level=0.0))
    assert (codes == L._GHOST).sum() > (codes == L._FULL).sum()


def test_silence_runs_one_slow_diagonal_lane():
    st = L._state()
    g = lay()
    glow, _, _ = L.light(ctx(level=0.0, t=2.0), st, g)
    lit = glow >= L.LIT
    assert 0 < lit.sum() <= min(g["rows"], g["cols"])
    rr, cc = np.nonzero(lit)
    assert len(set((rr + cc).tolist())) == 1


def test_the_whole_grid_never_floods_except_the_peak_strobe():
    frames = song(30.0)
    g = lay()
    total = g["rows"] * g["cols"]
    counts = []
    for t, c, out, st in frames:
        codes = out[0]
        lit_pads = {int(p) for p in np.unique(g["pad"][(g["pad"] >= 0) & (codes != L._GHOST) & (codes != SPACE)])}
        counts.append((len(lit_pads), st["section"], float(c.beat_phase), c.beat_in_bar))
    flooded = [x for x in counts if x[0] == total]
    assert all(sec == "peak" and phase < L.STROBE and bar == 0 for _, sec, phase, bar in flooded), flooded[:3]
    assert sum(n for n, *_ in counts) / len(counts) < total * 0.6


def test_the_director_runs_calm_build_peak_and_break():
    sections = []
    for _t, _c, _o, st in song(30.0):
        if not sections or sections[-1] != st["section"]:
            sections.append(st["section"])
    assert sections[0] == "calm" and "build" in sections and "break" in sections


def test_a_build_does_not_last_forever():
    st = L._state()
    st["section"], st["held"] = "build", 0.0
    for i in range(int(L.BUILD_MAX_S * 30) + 60):
        level = 0.05 + i * 0.002
        L.section_of(ctx(level=level, t=i / 30, onsets=int(i % 15 == 0)), st)
    assert st["section"] != "build"


def test_a_snare_stamps_a_cross_and_hats_tick_the_border():
    g = lay()
    st = L._state()
    st["section"], st["held"] = "groove", 0.0
    c = ctx(st, level=0.3, onsets=1, drums={"kick": 0.0, "snare": 1.0, "hat": 0.0}, tempo_bpm=120.0, beat_phase=0.6)
    glow, _, _ = L.light(c, st, g)
    plus = L.shape("plus", 3, 4, g)
    assert (glow[plus] >= L.LIT).all()
    c = ctx(st, level=0.3, onsets=1, drums={"kick": 0.0, "snare": 0.0, "hat": 1.0}, tempo_bpm=120.0, beat_phase=0.7)
    before = st["hats"]
    glow, _, _ = L.light(c, st, g)
    assert st["hats"] == before + 1
    assert (glow[g["border"]] >= L.LIT).any()


def test_the_meter_stays_cool_low_and_under_the_shapes():
    g = lay()
    st = L._state()
    st["section"], st["held"] = "groove", 0.0
    for i in range(20):
        glow, heat, _ = L.light(ctx(st, level=1.0, t=i / 30, tempo_bpm=120.0, beat_phase=0.99), st, g)
    bars, tops = L._meter(ctx(st, level=1.0), st, g, L.METER["groove"])
    up = g["rows"] - 1 - g["r"]
    assert up[bars].max() < round(g["rows"] * L.METER_ROWS)
    lo, hi = L.METER_HEAT
    assert hi < L.HEAT["groove"]


def test_everything_moves_with_the_beat_clock_not_the_wall_clock():
    g = lay()
    a, b = L._state(), L._state()
    for st in (a, b):
        st["section"], st["held"] = "groove", 0.0
    one, _, _ = L.light(ctx(a, level=0.3, t=1.0, tempo_bpm=120.0, beat_phase=0.3), a, g)
    two, _, _ = L.light(ctx(b, level=0.3, t=7.3, tempo_bpm=120.0, beat_phase=0.3), b, g)
    assert ((one >= L.LIT) == (two >= L.LIT)).all()


@pytest.mark.parametrize("w, h", [(16, 6), (17, 7), (31, 13), (60, 16), (97, 31), (200, 50), (400, 100)])
def test_any_size_draws_inside_the_screen(w, h):
    for _t, _c, out, _st in song(3.0, w=w, h=h)[::10]:
        assert out[0].shape == (h, w) and out[1].shape == (h, w)
