"""The cosmos family: a mostly dark sky, and the music as events in it.

Inspected live, the four modes each broke that bargain in their own way, and
the family shared one cause underneath:

* faintness was a low ramp index, and on gruvbox a low index is the brightest
  colour on the ramp, so faint stars, the galactic band and fading trails came
  out as loud as the events they were meant to sit behind;
* Shooting Star threw on a coin toss for every onset, hats included, so
  whether a given hit had thrown anything was a guess;
* Constellations hopped anywhere inside a wide reach and revisited its own
  stars, tangling into knots that sat at the edge cap long after the music;
* Star Trails let every arc fill the whole gap to its neighbour and blurred
  even at rest, so every section of a song was the same wall of rings;
* Supernova's first catastrophe came off a four-to-eight-second timer, before
  any hit had asked for one.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import spektr_audio.modes as M  # noqa: E402
import spektr_audio.modes.cosmos as cosmos  # noqa: E402
from spektr_audio.analysis import N_BANDS  # noqa: E402
from spektr_audio.modes import Ctx, bg_contrast, contrast_ramp  # noqa: E402
from spektr_audio.palette import BUILTIN, Palette  # noqa: E402
from spektr_audio.render import BRAILLE_BASE, SPACE  # noqa: E402

PAL = Palette(BUILTIN["gruvbox"])
DT = 1 / 60


def _ctx(state, t, energy=0.0, onset=0, strength=0.0, drive=0.0, w=120, h=40):
    bands = np.full(N_BANDS, energy)
    return Ctx(w=w, h=h, bands=bands, peaks=bands, bands_l=bands, bands_r=bands,
               wave=np.zeros(512), stereo=np.zeros((512, 2)), frame=int(round(t / DT)), t=t,
               dt=DT, energy=energy, silent=energy < 0.01, palette=PAL, state=state,
               onsets=onset, onset_strength=strength if onset else 0.0, flux=drive)


def _state(state, key):
    return next(v for k, v in state.items() if k[0] == key)


# ── colour ───────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("theme", sorted(BUILTIN))
def test_faint_sky_is_quieter_than_bright_sky_on_every_theme(theme):
    """Brightness in a sky field must be brightness on screen, measured."""
    pal = Palette(BUILTIN[theme])
    cr = bg_contrast(pal)
    idx = contrast_ramp(pal, np.linspace(0.0, 1.0, 11))
    c = cr[idx]
    assert c[0] >= 1.5 or c[0] == cr.min(), f"the faint end is invisible on {theme} ({c[0]:.2f})"
    assert c[-1] == cr.max()
    assert np.all(np.diff(c) >= -0.05 * (c[-1] - c[0])), f"contrast steps backwards on {theme}"


@pytest.mark.parametrize("theme", ["gruvbox", "flexoki-light", "ethereal", "sapphire"])
@pytest.mark.parametrize("name", ["Shooting Star", "Constellations", "Star Trails", "Supernova"])
def test_a_quiet_sky_is_drawn_at_the_quiet_end_of_the_theme(name, theme):
    """The modes must use it: a silent sky is faint things, drawn faint.

    Through ``ctx.ramp`` the galactic band, the dim stars and the fading arcs
    took low indices, which on gruvbox are the loudest colours on the ramp.
    """
    pal = Palette(BUILTIN[theme])
    fn = M.get(name).fn
    state: dict = {}
    for f in range(int(4 / DT)):
        bands = np.zeros(N_BANDS)
        ctx = Ctx(w=120, h=40, bands=bands, peaks=bands, bands_l=bands, bands_r=bands,
                  wave=np.zeros(512), stereo=np.zeros((512, 2)), frame=f, t=f * DT, dt=DT,
                  energy=0.0, silent=True, palette=pal, state=state)
        codes, cidx = fn(ctx)[:2]
    cr = bg_contrast(pal)
    lit = (codes != BRAILLE_BASE) & (codes != SPACE)
    faint, loud = cr[contrast_ramp(pal, 0.0)], cr.max()
    median = float(np.median(cr[cidx[lit]]))
    assert median <= faint + 0.5 * (loud - faint), (
        f"{name} on {theme}: a silent sky's median contrast is {median:.2f}, "
        f"nearer the loudest colour ({loud:.2f}) than the quietest ({faint:.2f})")


# ── Shooting Star ────────────────────────────────────────────────────────────

def _meteors(state):
    return _state(state, "shooting_star")["meteors"] if state else []


def test_a_hard_hit_throws_a_cluster_and_a_hat_at_most_one_gentle_star():
    """2026-11-07, the user: a cluster on the big hits, a lead and a bunch of small ones following."""
    fn = M.get("Shooting Star").fn
    for trial in range(12):
        state: dict = {}
        t = 0.0
        for f in range(1 + 37 * trial):
            t = f * DT
            fn(_ctx(state, t, energy=0.4))
        _meteors(state).clear()
        fn(_ctx(state, t + DT, energy=0.4, onset=1, strength=0.35))
        assert len(_meteors(state)) <= 1, "a hi-hat onset broke a cluster loose"
        assert all(m["size"] == 1.0 for m in _meteors(state))
        _meteors(state).clear()
        fn(_ctx(state, t + 4.0, energy=0.8, onset=1, strength=0.95, drive=0.8))
        mets = _meteors(state)
        assert sum(m["size"] == 1.0 for m in mets) == 1 and len(mets) >= 4, "a hard hit threw no cluster"


def test_lofi_throws_one_gentle_star_now_and_then():
    """Soft hits on quiet music: single slow meteors, no fragments, no more than one in 3.5 s."""
    fn = M.get("Shooting Star").fn
    state: dict = {}
    seen, births = 0, []
    for f in range(int(30 / DT)):
        t = f * DT
        before = len(_meteors(state))
        fn(_ctx(state, t, energy=0.2, onset=int((t % 0.75) < DT), strength=0.55, drive=0.1))
        mets = _meteors(state)
        assert all(m["size"] == 1.0 for m in mets), "no clusters on lo-fi"
        if len(mets) > before:
            births.append(t)
        seen = max(seen, len(mets))
    assert 5 <= len(births) <= 10
    assert min(np.diff(births)) >= 3.5 - DT


def test_a_silent_sky_gets_one_now_and_then():
    fn = M.get("Shooting Star").fn
    state: dict = {}
    births, busy = [], 0
    for f in range(int(60 / DT)):
        before = len(_meteors(state))
        fn(_ctx(state, f * DT))
        if len(_meteors(state)) > before:
            births.append(f * DT)
        busy += any(m["age"] < m["life"] for m in _meteors(state))
    assert 3 <= len(births) <= 8, f"{len(births)} meteors in a minute of silence"
    assert busy / (60 / DT) < 0.35, "a silent sky is mostly empty"


def test_a_drop_throws_clusters_no_closer_than_the_gap():
    fn = M.get("Shooting Star").fn
    state: dict = {}
    leads = []
    for f in range(int(20 / DT)):
        t = f * DT
        n = len(_meteors(state))
        fn(_ctx(state, t, energy=0.8, onset=int((t % 0.47) < DT), strength=0.92, drive=0.8))
        new = _meteors(state)[n:] if len(_meteors(state)) > n else []
        if len(new) >= 4:
            leads.append(t)
    assert len(leads) >= 6, "a drop throws clusters"
    assert min(np.diff(leads)) >= cosmos._SHOOT_CLUSTER_GAP_S - DT


def test_a_trail_outlives_its_head_then_goes():
    fn = M.get("Shooting Star").fn
    state: dict = {}
    fn(_ctx(state, 0.0, energy=0.5, onset=1, strength=0.7, drive=0.4))
    lead = _meteors(state)[0]
    t, gone_at, cleared_at = 0.0, None, None
    while t < 6.0:
        t += DT
        fn(_ctx(state, t, energy=0.5))
        flying = lead["age"] < lead["life"] and -6 <= lead["y"] <= 46 * 4 and -6 <= lead["x"] <= 120 * 2 + 6
        if gone_at is None and not flying:
            gone_at = t
        if gone_at is not None and lead not in _meteors(state):
            cleared_at = t
            break
    assert gone_at is not None and cleared_at is not None and cleared_at > gone_at + 0.1


def _song(state, t, note, chord=(0, 4, 7)):
    """Quiet music with a held chord and one melody note on top; no hits."""
    ctx = _ctx(state, t, energy=0.25)
    ctx.chroma = np.zeros(12, np.float32)
    ctx.chroma[list(chord)] = 0.5
    if note is not None:
        ctx.chroma[note] = 1.0
    return ctx


def test_every_melody_note_sends_a_meteor_and_a_high_note_flies_higher():
    """2026-11-15, the user: work like the scenes do. A note is a meteor; its pitch is its height."""
    fn = M.get("Shooting Star").fn
    heights = {}
    for note in (1, 10):
        state: dict = {}
        for f in range(int(3 / DT)):
            fn(_song(state, f * DT, None))
        assert not _meteors(state), "a held chord alone threw a meteor"
        ys = []
        for f in range(int(3 / DT), int(5 / DT)):
            fn(_song(state, f * DT, note))
            ys += [m["y"] for m in _meteors(state) if m["age"] < m["life"]]
        assert ys, f"note {note} sent nothing"
        heights[note] = float(np.median(ys))
    assert heights[10] < heights[1], "the high note did not cross above the low one"


def test_melody_meteors_keep_their_gap():
    fn = M.get("Shooting Star").fn
    state: dict = {}
    births = []
    for f in range(int(12 / DT)):
        t = f * DT
        before = len(_meteors(state))
        fn(_song(state, t, (1, 3, 6, 8, 10)[int(t / 0.3) % 5]))
        if len(_meteors(state)) > before:
            births.append(t)
    assert len(births) >= 6
    assert min(np.diff(births)) >= cosmos._SHOOT_NOTE_GAP_S - DT


def test_the_chord_glows_behind_a_ridge_that_hides_the_sky():
    fn = M.get("Shooting Star").fn
    quiet: dict = {}
    full: dict = {}
    for f in range(int(6 / DT)):
        a = fn(_ctx(quiet, f * DT))[0]
        b = fn(_song(full, f * DT, None))[0]
    low = slice(int(a.shape[0] * 0.55), int(a.shape[0] * 0.8))
    lit = lambda c: int(((c != BRAILLE_BASE) & (c != SPACE)).sum())  # noqa: E731
    assert lit(b[low]) > 3 * lit(a[low]) + 20, "a full chord put no glow behind the ridge"
    assert lit(a[-1:]) == 0 and lit(b[-1:]) == 0, "something showed through the land"


# ── Constellations ───────────────────────────────────────────────────────────

def _play_groove(fn, state, secs, t0=0.0):
    for f in range(int(secs / DT)):
        t = t0 + f * DT
        beat = (t % 0.5) < DT
        fn(_ctx(state, t, energy=0.55, onset=int(beat), strength=0.85, drive=0.6))


def test_a_figure_never_doubles_back_through_its_own_stars():
    fn = M.get("Constellations").fn
    state: dict = {}
    _play_groove(fn, state, 30.0)
    st = _state(state, "constellations")
    figure, figures = [], []
    for e in st["edges"]:
        if e[6] and figure:
            figures.append(figure)
            figure = []
        figure.append(((e[0], e[1]), (e[2], e[3])))
    figures.append(figure)
    for fig in figures:
        assert len(fig) <= cosmos._CHART_FIGURE_EDGES
        heads = [b for _, b in fig]
        assert len(heads) == len(set(heads)), "a figure revisited one of its own stars"


def test_figures_fade_once_the_music_stops():
    fn = M.get("Constellations").fn
    state: dict = {}
    _play_groove(fn, state, 20.0)
    at_stop = len(_state(state, "constellations")["edges"])
    for f in range(int(10 / DT)):
        fn(_ctx(state, 20.0 + f * DT))
    after = len(_state(state, "constellations")["edges"])
    assert after < at_stop / 2, f"{after} of {at_stop} edges still up ten seconds after the music"


# ── Star Trails ──────────────────────────────────────────────────────────────

def _lit(codes):
    return float(((codes != BRAILLE_BASE) & (codes != SPACE)).mean())


def test_a_driven_sky_stays_a_sky_of_arcs():
    fn = M.get("Star Trails").fn
    state: dict = {}
    from spektr_audio.dissolve import _braille_dots

    lit, cells = [], []
    for f in range(int(20 / DT)):
        t = f * DT
        codes = fn(_ctx(state, t, energy=0.8, onset=int((t % 0.5) < DT), strength=0.9, drive=0.85))[0]
        if t > 6.0:
            lit.append(float(_braille_dots(codes).mean()))
            cells.append(_lit(codes))
    # Measured on dots: thin arcs light many cells for few dots. 2026-11-05: 28% of cells. 2026-11-07
    # the user asked for longer trails and a fuller screen: arcs 2.5 gaps long, 29% of dots, 58% of
    # cells. Six gaps made solid rings, 63% of dots: no longer a sky of arcs.
    assert 0.20 < np.mean(lit) < 0.40, f"a driven exposure lit {100 * np.mean(lit):.0f}% of the dots"
    assert np.mean(cells) > 0.45, "the trails fill the screen"


def test_a_resting_sky_does_not_blur():
    """No smear at the sidereal floor: the arcs of a quiet sky stay pin-sharp."""
    assert cosmos._TRAIL_BLUR_BASE == 0.0
    fn = M.get("Star Trails").fn
    state: dict = {}
    for f in range(int(8 / DT)):
        fn(_ctx(state, f * DT))
    acc = _state(state, "star_trails")["acc"]
    lit = acc > 0.07
    # a one-dot-wide arc has at most two lit 4-neighbours along its length;
    # a blurred one fills in across its width
    nb = np.zeros_like(acc, dtype=np.int32)
    nb[1:, :] += lit[:-1, :]
    nb[:-1, :] += lit[1:, :]
    nb[:, 1:] += lit[:, :-1]
    nb[:, :-1] += lit[:, 1:]
    thick = (lit & (nb >= 4)).sum() / max(lit.sum(), 1)
    assert thick < 0.05, f"{100 * thick:.0f}% of a resting sky's arc dots are buried inside a smear"


# ── Supernova ────────────────────────────────────────────────────────────────

def test_no_catastrophe_before_a_hit_asks_for_one():
    fn = M.get("Supernova").fn
    state: dict = {}
    for f in range(int(20 / DT)):
        fn(_ctx(state, f * DT, energy=0.3))
        # every frame, not only the last: an event that fired early is over
        # and gone well before twenty seconds
        assert _state(state, "supernova")["ev"] is None,             f"a nova fired off the idle clock at {f * DT:.1f} s, before any hit"


def test_a_hard_hit_on_a_clear_sky_can_start_one():
    fn = M.get("Supernova").fn
    fired = 0
    for trial in range(10):
        state: dict = {}
        fn(_ctx(state, 1.0))
        for k in range(6):
            fn(_ctx(state, 1.1 + 0.5 * k, energy=0.7, onset=1, strength=0.95))
        fired += _state(state, "supernova")["ev"] is not None
    assert fired >= 9, f"hard hits on a clear sky started a nova in only {fired} of 10 tries"


def test_the_beat_does_not_fling_the_sky_into_shooting_stars():
    """2026-11-05: kicks spun the sky to ~0.9 rad/s and the outer stars streaked like meteors.
    The beat shows in light now; the spin stays a slow turn."""
    fn = M.get("Star Trails").fn
    state: dict = {}
    fastest = 0.0
    last = None
    for f in range(int(12 / DT)):
        t = f * DT
        fn(_ctx(state, t, energy=0.9, onset=int((t % 0.5) < DT), strength=1.0, drive=1.0))
        th = float(_state(state, "star_trails")["th"][0])
        if last is not None and t > 2.0:
            fastest = max(fastest, abs(last - th) / DT)
        last = th
    assert fastest < 0.45, f"the sky spun at {fastest:.2f} rad/s on the beat"
