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
@pytest.mark.parametrize("name", ["Shooting Star", "Static Shooting Star", "Constellations", "Star Trails", "Supernova"])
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


# ── Shooting Star (calm, cosmos) and Static Shooting Star (the scene) ─────────

STATIC = "Static Shooting Star"
BOTH = [("Shooting Star", "shooting_star"), (STATIC, "static_shooting_star")]


def _meteors(state, key="shooting_star"):
    return _state(state, key)["meteors"] if state else []


def _scene(state):
    return _meteors(state, "static_shooting_star")


@pytest.mark.parametrize("name,key", BOTH)
def test_a_hard_hit_throws_a_cluster_and_a_hat_at_most_one_gentle_star(name, key):
    """2026-11-07, the user: a cluster on the big hits, a lead and a bunch of small ones following."""
    fn = M.get(name).fn
    for trial in range(12):
        state: dict = {}
        t = 0.0
        for f in range(1 + 37 * trial):
            t = f * DT
            fn(_ctx(state, t, energy=0.4))
        _meteors(state, key).clear()
        fn(_ctx(state, t + DT, energy=0.4, onset=1, strength=0.35))
        assert len(_meteors(state, key)) <= 1, "a hi-hat onset broke a cluster loose"
        assert all(m["size"] == 1.0 for m in _meteors(state, key))
        _meteors(state, key).clear()
        fn(_ctx(state, t + 9.0, energy=0.8, onset=1, strength=0.95, drive=0.8))
        mets = _meteors(state, key)
        assert sum(m["size"] == 1.0 for m in mets) == 1 and len(mets) >= 4, "a hard hit threw no cluster"


def _fly(fn, state, key, monkeypatch, odds, seconds=14.0, w=120, h=40):
    """One hard hit, then the sky left alone: what was seen of the lead, frame by frame."""
    monkeypatch.setattr(cosmos, "_SPARK_ODDS", odds)
    fn(_ctx(state, 0.0, energy=0.4, w=w, h=h))
    _meteors(state, key).clear()
    seen = []
    for f in range(1, int(seconds / DT)):
        t = f * DT
        codes, cidx = fn(_ctx(state, t, energy=0.4, onset=int(f == 1), strength=0.6, drive=0.3, w=w, h=h))[:2]
        lead = next((m for m in _meteors(state, key) if m["size"] == 1.0), None)
        seen.append((t, dict(lead, trail=len(lead["trail"])) if lead else None, codes, cidx))
    return seen


@pytest.mark.parametrize("name,key", BOTH)
def test_the_rare_meteor_burns_out_in_the_sky_and_twinkles_there(name, key, monkeypatch):
    """2026-11-16, the user: a twinkle at the end of a very few, and their trail a bit brighter."""
    fn = M.get(name).fn
    seen = _fly(fn, {}, key, monkeypatch, 1.0)
    stars = [m for _, m, _, _ in seen if m]
    assert stars and stars[0]["star"], "with the odds at one the lead is the rare one"
    lit = [(t, m) for t, m, _, _ in seen if m and m["lit"] is not None]
    assert lit, "it never twinkled"
    t0, m = lit[0]
    assert 2 <= m["y"] < 40 * 4 - 2 and 2 <= m["x"] < 120 * 2 - 2, "it stopped off the screen"
    # the twinkle is a star around the stopping point: more dots there than a lone head, and it blinks
    y, x = int(round(m["y"])) // 4, int(round(m["x"])) // 2
    sizes = []
    for t, mm, codes, _ in seen:
        if mm and mm["lit"] is not None and t - mm["lit"] < cosmos._SPARK_S:
            box = codes[max(0, y - 1):y + 2, max(0, x - 2):x + 3]
            sizes.append(sum(bin(int(c) - BRAILLE_BASE).count("1") for c in box.ravel() if c != SPACE))
    assert max(sizes) >= 8, "no star was drawn where it stopped"
    ups = sum(1 for a, b, c in zip(sizes, sizes[1:], sizes[2:]) if b > a and b >= c and b > min(sizes) + 2)
    assert ups >= 2, "it did not blink"
    assert seen[-1][1] is None, "it never went away"


@pytest.mark.parametrize("name,key", BOTH)
def test_the_rare_meteor_is_rare_and_the_rest_are_as_they_were(name, key, monkeypatch):
    assert 0.05 <= cosmos._SPARK_ODDS <= 0.2, "a very few, the user's word"
    fn = M.get(name).fn
    plain = _fly(fn, {}, key, monkeypatch, 0.0)
    assert all(not m["star"] and m["lit"] is None for _, m, _, _ in plain if m)
    rare = _fly(fn, {}, key, monkeypatch, 1.0)
    # same throw, same moment: the rare one's trail holds more dots (a brighter trail is a wider, longer one)
    def trail_dots(seen):
        t, m, codes, _ = seen[int(0.6 / DT)]
        y, x = int(round(m["y"])) // 4, int(round(m["x"])) // 2
        box = codes[max(0, y - 8):y + 9, max(0, x - 16):x + 17]
        return sum(bin(int(c) - BRAILLE_BASE).count("1") for c in box.ravel() if c != SPACE)

    assert trail_dots(rare) > trail_dots(plain)


def test_fragments_never_twinkle(monkeypatch):
    monkeypatch.setattr(cosmos, "_SPARK_ODDS", 1.0)
    fn = M.get("Shooting Star").fn
    state: dict = {}
    fn(_ctx(state, 0.0, energy=0.4))
    fn(_ctx(state, 9.0, energy=0.8, onset=1, strength=0.95, drive=0.8))
    mets = _meteors(state)
    assert len(mets) >= 4 and [m["star"] for m in mets if m["size"] < 1.0].count(True) == 0


@pytest.mark.parametrize("name,key,gap,births_in_30", [
    ("Shooting Star", "shooting_star", cosmos._CALM_GAPS_S["gentle"], (3, 6)),
    (STATIC, "static_shooting_star", cosmos._SHOOT_GENTLE_GAP_S, (5, 10)),
])
def test_lofi_throws_one_gentle_star_now_and_then(name, key, gap, births_in_30):
    """Soft hits on quiet music: single slow meteors, no fragments, never closer than the gap."""
    fn = M.get(name).fn
    state: dict = {}
    births = []
    for f in range(int(30 / DT)):
        t = f * DT
        before = len(_meteors(state, key))
        fn(_ctx(state, t, energy=0.2, onset=int((t % 0.75) < DT), strength=0.55, drive=0.1))
        mets = _meteors(state, key)
        assert all(m["size"] == 1.0 for m in mets), "no clusters on lo-fi"
        if len(mets) > before:
            births.append(t)
    assert births_in_30[0] <= len(births) <= births_in_30[1], len(births)
    assert min(np.diff(births)) >= gap - DT


@pytest.mark.parametrize("name,key,births", [("Shooting Star", "shooting_star", (2, 5)),
                                             (STATIC, "static_shooting_star", (3, 8))])
def test_a_silent_sky_gets_one_now_and_then(name, key, births):
    fn = M.get(name).fn
    state: dict = {}
    born, busy = [], 0
    for f in range(int(60 / DT)):
        before = len(_meteors(state, key))
        fn(_ctx(state, f * DT))
        if len(_meteors(state, key)) > before:
            born.append(f * DT)
        busy += any(m["age"] < m["life"] for m in _meteors(state, key))
    assert births[0] <= len(born) <= births[1], f"{len(born)} meteors in a minute of silence"
    assert busy / (60 / DT) < 0.35, "a silent sky is mostly empty"


@pytest.mark.parametrize("name,key,gap,least", [
    ("Shooting Star", "shooting_star", cosmos._CALM_GAPS_S["cluster"], 3),
    (STATIC, "static_shooting_star", cosmos._SHOOT_CLUSTER_GAP_S, 6),
])
def test_a_drop_throws_clusters_no_closer_than_the_gap(name, key, gap, least):
    fn = M.get(name).fn
    state: dict = {}
    leads = []
    for f in range(int(20 / DT)):
        t = f * DT
        n = len(_meteors(state, key))
        fn(_ctx(state, t, energy=0.8, onset=int((t % 0.47) < DT), strength=0.92, drive=0.8))
        new = _meteors(state, key)[n:] if len(_meteors(state, key)) > n else []
        if len(new) >= 4:
            leads.append(t)
    assert len(leads) >= least, "a drop throws clusters"
    assert min(np.diff(leads)) >= gap - DT


def test_the_calm_sky_is_slower_and_rarer_than_the_scene():
    """2026-11-15, the user: the meteors were too fast and too often."""
    speeds = {}
    for name, key in BOTH:
        fn = M.get(name).fn
        state: dict = {}
        fn(_ctx(state, 0.0, energy=0.8))
        fn(_ctx(state, DT, energy=0.8, onset=1, strength=0.95, drive=0.8))
        lead = next(m for m in _meteors(state, key) if m["size"] == 1.0)
        speeds[name] = float(np.hypot(lead["vx"], lead["vy"]))
    assert speeds["Shooting Star"] < 0.6 * speeds[STATIC]
    assert all(cosmos._CALM_GAPS_S[k] >= 1.7 * g for k, g in (
        ("gentle", cosmos._SHOOT_GENTLE_GAP_S), ("single", cosmos._SHOOT_SINGLE_GAP_S),
        ("cluster", cosmos._SHOOT_CLUSTER_GAP_S)))


def test_a_trail_outlives_its_head_then_goes():
    fn = M.get("Shooting Star").fn
    state: dict = {}
    fn(_ctx(state, 0.0, energy=0.5, onset=1, strength=0.7, drive=0.4))
    lead = _meteors(state)[0]
    t, gone_at, cleared_at = 0.0, None, None
    while t < 12.0:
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


def test_the_cosmos_sky_has_no_ridge_and_does_not_follow_the_melody():
    fn = M.get("Shooting Star").fn
    state: dict = {}
    for f in range(int(5 / DT)):
        t = f * DT
        codes = fn(_song(state, t, (1, 3, 6, 8, 10)[int(t / 0.3) % 5]))[0]
    assert not _meteors(state), "the melody threw a meteor in the cosmos sky"
    lit = (codes != BRAILLE_BASE) & (codes != SPACE)
    assert lit[-3:].sum() < lit.shape[1] // 2, "a ridge line in the cosmos sky"


def test_every_melody_note_sends_a_meteor_and_a_high_note_flies_higher():
    """2026-11-15: the scene. A note is a meteor; its pitch is its height."""
    fn = M.get(STATIC).fn
    heights = {}
    for note in (1, 10):
        state: dict = {}
        for f in range(int(3 / DT)):
            fn(_song(state, f * DT, None))
        assert not _scene(state), "a held chord alone threw a meteor"
        ys = []
        for f in range(int(3 / DT), int(5 / DT)):
            fn(_song(state, f * DT, note))
            ys += [m["y"] for m in _scene(state) if m["age"] < m["life"]]
        assert ys, f"note {note} sent nothing"
        heights[note] = float(np.median(ys))
    assert heights[10] < heights[1], "the high note did not cross above the low one"


def test_melody_meteors_keep_their_gap():
    fn = M.get(STATIC).fn
    state: dict = {}
    births = []
    for f in range(int(12 / DT)):
        t = f * DT
        before = len(_scene(state))
        fn(_song(state, t, (1, 3, 6, 8, 10)[int(t / 0.3) % 5]))
        if len(_scene(state)) > before:
            births.append(t)
    assert len(births) >= 6
    assert min(np.diff(births)) >= cosmos._SHOOT_NOTE_GAP_S - DT


def test_the_chord_glows_behind_a_ridge_that_hides_the_sky():
    fn = M.get(STATIC).fn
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
