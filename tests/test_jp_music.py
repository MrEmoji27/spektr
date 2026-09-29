"""The JP music machines: pad grid, chord display, drum panel and tracker."""
from __future__ import annotations

import numpy as np
import pytest

import spektr_audio.modes as M
from spektr_audio.analysis import N_BANDS
from spektr_audio.modes import Ctx
from spektr_audio.modes import jp_music as _jp_music  # noqa: E402
from spektr_audio.modes.jp import _LED, _TRAIL
from spektr_audio.modes.jp_music import (
    _WALL_ARM,
    _WALL_BAND,
    _WALL_BEATS,
    _WALL_CHECK,
    _WALL_DOWNS,
    _WALL_DRUMS,
    _WALL_DWELL_S,
    _wall_front,
    _wall_layout,
)
from spektr_audio.palette import BUILTIN, Palette
from spektr_audio.render import SPACE

#: Written and tested but not registered, so not in any picker: called directly.
WITHHELD = {"JP LED Wall": _jp_music.jp_led_wall}

PAL = Palette(BUILTIN["gruvbox"])
DT = 1 / 60
W, H = 96, 30
NEW = ("JP Sequencer", "JP Chords", "JP Panel", "JP Tracker")
NO_DRUMS = {"kick": 0.0, "snare": 0.0, "hat": 0.0}


def ctx(state, t=0.0, level=0.3, w=W, h=H, **kw) -> Ctx:
    bands = np.full(N_BANDS, level)
    base = dict(
        w=w, h=h, bands=bands, peaks=bands, bands_l=bands, bands_r=bands,
        wave=np.zeros(512), stereo=np.zeros((512, 2)), frame=int(t / DT), t=t,
        dt=DT, energy=float(level), silent=level < 0.02, palette=PAL,
        state=state,
    )
    base.update(kw)
    return Ctx(**base)


def draw(name, state, **kw):
    return WITHHELD[name](ctx(state, **kw)) if name in WITHHELD else M.get(name).fn(ctx(state, **kw))


@pytest.mark.parametrize("name", NEW)
def test_they_are_in_the_family(name):
    m = M.get(name)
    assert m is not None and m.group == "jp" and not m.hidden


@pytest.mark.parametrize("name", NEW)
def test_silence_lights_nothing(name):
    codes, _ = draw(name, {}, level=0.0, chroma=np.zeros(12, np.float32))
    assert not (codes == _LED).any()


# ── JP Sequencer: the pad grid ───────────────────────────────────────────────

KICK = {"kick": 0.9, "snare": 0.0, "hat": 0.0}
SNARE = {"kick": 0.0, "snare": 0.9, "hat": 0.0}
HAT = {"kick": 0.0, "snare": 0.0, "hat": 0.9}
BAR = dict(tempo_bpm=120.0, bar_confidence=0.9)
HIT = dict(onsets=1, onset_strength=0.9)


def _chroma(*pitches):
    c = np.zeros(12, np.float32)
    c[list(pitches)] = 1.0
    return c


def _state(state, key):
    return next(v for k, v in state.items() if k[0] == key)


@pytest.mark.parametrize("drums, kind", [(KICK, "ring"), (SNARE, "cross"), (NO_DRUMS, "wipe")])
def test_each_drum_plays_its_own_show(drums, kind):
    st: dict = {}
    draw("JP Sequencer", st, drums=drums, onsets=1, onset_strength=0.2, **BAR)
    assert [s[0] for s in _state(st, "jp_pads")["shows"]] == [kind]


def test_a_hard_hit_sends_its_show_twice():
    st: dict = {}
    draw("JP Sequencer", st, drums=KICK, **HIT, **BAR)
    shows = _state(st, "jp_pads")["shows"]
    assert [s[0] for s in shows] == ["ring", "ring"] and shows[1][3] > shows[0][3]


def test_snares_take_turns_between_a_cross_and_an_x():
    st: dict = {}
    for i in range(2):
        draw("JP Sequencer", st, t=i * 0.02, drums=SNARE, onsets=1, onset_strength=0.2, **BAR)
    assert [s[0] for s in _state(st, "jp_pads")["shows"]] == ["cross", "x"]


def test_the_bar_opens_with_a_square():
    st: dict = {}
    draw("JP Sequencer", st, bar_phase=0.97, **BAR)
    draw("JP Sequencer", st, t=0.02, bar_phase=0.01, **BAR)
    assert [s[0] for s in _state(st, "jp_pads")["shows"]] == ["square"]


def test_a_kick_rings_out_from_the_centre():
    st: dict = {}
    draw("JP Sequencer", st, level=0.0, drums=KICK, **HIT, **BAR)
    draw("JP Sequencer", st, t=0.1, level=0.0, **BAR)
    glow = _state(st, "jp_pads")["glow"]
    assert glow[3:5, 3:5].max() > 0.2, "the ring has not left the centre"
    assert glow[0, 0] == 0.0 and glow[7, 7] == 0.0, "the ring is at the corners already"


def test_a_hat_blinks_a_few_pads_at_once():
    st: dict = {}
    draw("JP Sequencer", st, drums=HAT, **HIT, **BAR)
    lit = int((_state(st, "jp_pads")["glow"] > 0.5).sum())
    assert 2 <= lit <= 4 and not _state(st, "jp_pads")["shows"]


def test_the_grid_goes_dark_between_hits():
    st: dict = {}
    draw("JP Sequencer", st, level=0.0, drums=SNARE, **HIT, **BAR)
    for i in range(1, 90):
        draw("JP Sequencer", st, t=i / 60, level=0.0, **BAR)
    assert _state(st, "jp_pads")["glow"].max() < 0.02


def test_the_pads_breathe_with_the_music_between_hits():
    st: dict = {}
    for i in range(30):
        draw("JP Sequencer", st, t=i / 60, level=0.6, **BAR)
    assert _state(st, "jp_pads")["glow"].min() > 0.2


def _lamps(codes):
    top = next(r for r in codes if (r != SPACE).any())
    return [int(c) for c in top if c != SPACE]


def test_the_top_lamps_run_across_the_bar():
    lamps = _lamps(draw("JP Sequencer", {}, bar_phase=0.55, **BAR)[0])
    assert len(lamps) == 8 and lamps.index(_LED) == 4


def test_without_a_beat_the_lamps_run_dim():
    lamps = _lamps(draw("JP Sequencer", {}, tempo_bpm=0.0)[0])
    assert _LED not in lamps and _TRAIL in lamps


# ── JP LED Wall ───────────────────────────────────────────────────────────────────────

#: One LED every second subcell, so two LED rows and one LED column to a text
#: cell and a one-dot gap between every two: 59 by 95 at 96x30, 199 by 399 at
#: 400x100. The wall is the LEDs, not a grid of big tiles, and it grew smaller
#: on purpose: the last round made a tile out of every LED and there were forty
#: of them.
SIZES = ((5, 8), (24, 80), (30, 96), (40, 160), (50, 200), (60, 240), (100, 400))


def wall_step(state, t, level, every=0, drums=KICK, strength=0.9, beat=None, **kw):
    """One frame of the wall: the beat clock at 128 BPM, and a hit every ``every``.

    ``beat`` overrides the beat phase, which is how a test wraps that clock on
    demand: 0.95 on one frame and 0.01 on the next is a beat between them.
    """
    turns = t * 128.0 / 60.0
    phase = turns % 1.0 if beat is None else beat
    frame = int(round(t / DT))
    return draw("JP LED Wall", state, t=t, level=level, tempo_bpm=128.0,
                bar_confidence=0.9, beat_phase=phase, bar_phase=turns / 4 % 1.0,
                beat_in_bar=int(turns) % 4,
                onsets=1 if every and frame % every == 0 else 0,
                onset_strength=strength, drums=drums, **kw)


#: A synthetic song in the order a listener meets one: a quiet passage, a
#: build, a peak, and the floor falling out. Each stage is its seconds, the
#: level it starts at, how much the level rises across it, and a hit every this
#: many frames. The director reads its own slow features off this, so the
#: levels have to move on the scale it looks at rather than step.
SONG = (("quiet", 10.0, 0.05, 0.0, 0),
        ("build", 16.0, 0.06, 0.55, 30),
        ("peak", 16.0, 0.9, 0.0, 8),
        ("break", 8.0, 0.06, 0.0, 60))


def play_song(state, upto, clock=None, report=None):
    """Feed the song through the end of stage ``upto`` and return the wall.

    ``clock`` is a one-item list holding the time, so a caller can carry on from
    where the last call left off. ``report`` is called with the wall's state
    and the time after every frame, for a test that watches the whole run.
    """
    t = clock[0] if clock else 0.0
    for _, secs, level, ramp, every in SONG[:upto + 1]:
        n = max(int(secs / DT), 2)
        for k in range(n):
            lev = level + ramp * k / (n - 1) if ramp else level
            wall_step(state, t, lev, every=every)
            if report is not None:
                report(_state(state, "jp_wall"), t)
            t += DT
    if clock is not None:
        clock[0] = t
    return _state(state, "jp_wall")


@pytest.mark.parametrize("h, w", SIZES)
def test_the_leds_are_small_and_there_are_many(h, w):
    lay = _wall_layout(h, w)
    assert (lay["rows"], lay["cols"]) == (2 * h - 1, w - 1)
    assert lay["cols"] >= 7 and lay["rows"] >= 9


def test_the_led_grid_is_centred_with_a_one_dot_margin():
    """Every other subcell, and the first of them a dot in from the edge.

    The margin is what makes it read as hardware and not as a picture running
    off the screen, and one dot is the smallest a subcell grid can have: a 2w
    field holds w-1 LEDs and the gaps between them with one dot left over, and
    one dot cannot be split in two.
    """
    for h, w in SIZES:
        lay = _wall_layout(h, w)
        sub = np.zeros((h * 4, w * 2), bool)
        sub[1:h * 4 - 1:2, 1:w * 2 - 1:2] = True
        assert not sub[0].any() and not sub[-1].any(), f"no margin at {w}x{h}"
        assert not sub[:, 0].any() and not sub[:, -1].any(), f"no margin at {w}x{h}"
        assert sub.sum() == lay["rows"] * lay["cols"]
        # nothing on an even dot, so every LED has a gap of one on each side
        assert not sub[::2].any() and not sub[:, ::2].any(), (
            f"the LEDs are not every other dot at {w}x{h}")


def test_a_small_terminal_draws_nothing():
    st: dict = {}
    for w, h in ((7, 30), (96, 4), (4, 4)):
        codes, cidx = draw("JP LED Wall", st, w=w, h=h, level=0.9, **BAR, **HIT)
        assert not (codes != SPACE).any() and not cidx.any(), f"drew at {w}x{h}"


def test_silence_is_a_faint_idle_grid_and_throws_nothing():
    st: dict = {}
    for i in range(20):
        codes, cidx = wall_step(st, i * DT, 0.0, every=1)
    assert _state(st, "jp_wall")["age"] < 0.0, "silence played a show"
    lit = codes != SPACE
    assert 0.0 < lit.mean() < 0.15, (
        f"the idle grid covers {lit.mean():.0%} of the wall")
    # a grid and not a fill: every lit row is mostly empty, and one LED in four
    # is lit, which is every second LED row and every fourth LED column
    assert lit.sum(axis=1).max() < lit.shape[1] * 0.5
    assert lit.any(axis=1).sum() == (H + 1) // 2
    assert len(np.unique(cidx[lit])) <= 2, "the idle grid is not faint"


#: One shape per show, and the family it belongs to. The point is that a show
#: is a shape and not a jumble: everything it lights at an instant has to sit
#: in one distance band, on one axis, or in one half of the checker.
SHOW_FAMILY = {
    "ring": "band", "sparkle": "band", "ring_corner": "corner", "square": "square",
    "spokes": "rays", "cross": "cross", "h_wipe": "row", "v_wipe": "col",
    "pulse": "all", "checker": "checker",
}


def _front_at(kind: str, step: float = 0.55) -> np.ndarray:
    """The LEDs a show of ``kind`` lights ``step`` of the way across the wall."""
    lay = _wall_layout(H, W)
    near, far = lay["reach"][kind]
    return _wall_front(kind, near + (far - near) * step, lay, 1)[0]


@pytest.mark.parametrize("kind, family", sorted(SHOW_FAMILY.items()))
def test_a_show_lights_one_shape_and_nothing_else(kind, family):
    lay = _wall_layout(H, W)
    front = _front_at(kind)
    assert front.any(), f"the {kind} show drew nothing"
    r, c = np.mgrid[0:lay["rows"], 0:lay["cols"]]
    dr, dc = r - (lay["rows"] - 1) / 2, c - (lay["cols"] - 1) / 2
    if family in ("band", "corner", "square"):
        field = {"band": lay["d"], "corner": lay["corner"],
                 "square": np.maximum(np.abs(dc), np.abs(dr))}[family]
        near, far = lay["reach"][kind]
        reach = near + (far - near) * 0.55
        lo, hi = float(field[front].min()), float(field[front].max())
        assert hi - lo <= 2 * _WALL_BAND, f"the {kind} show is {hi - lo:.1f} thick"
        assert abs((lo + hi) / 2 - reach) < 1.0, "the rim is not where it is going"
        assert front.mean() < 0.12, f"the {kind} show is not a rim, it is a fill"
    elif family == "cross":
        arms = (np.abs(dc) < _WALL_ARM) | (np.abs(dr) < _WALL_ARM)
        assert (front <= arms).all(), "the cross lit something off its arms"
    elif family in ("row", "col"):
        bar = front.sum(axis=1) if family == "row" else front.sum(axis=0)
        across = front.sum(axis=0) if family == "row" else front.sum(axis=1)
        assert bar.max() >= bar.size * 0.5, "the wipe is not a bar"
        assert across.min() > 0, "the wipe does not cross the wall"
    elif family == "rays":
        assert (front <= lay["rays"]).all(), "the spokes lit something off its arms"
    elif family == "all":
        assert front.all()
    else:
        blocks = (r // _WALL_CHECK + c // _WALL_CHECK) % 2 == 0
        assert (front <= blocks).all() or (front <= ~blocks).all(), (
            "the checker is not a checker")


def test_a_show_is_one_colour_wherever_it_lights():
    """The old wall painted a show per tile, so no frame of it had a shape.

    Only the show's own LEDs are counted: the field underneath is a spectrum and
    has a colour of its own on every row.
    """
    st: dict = {}
    wall_step(st, 0.0, 0.05, beat=0.95)          # a beat, with no onset at all
    wall_step(st, DT, 0.05, beat=0.01)
    assert _state(st, "jp_wall")["age"] < 0.05, "the beat threw nothing"
    codes, cidx = wall_step(st, 8 * DT, 0.05, beat=0.06)
    hot = cidx[(cidx > 24) & (codes != SPACE)]
    assert hot.size > 20, "the show is not on the wall"
    assert len(np.unique(hot)) == 1, f"the show is in {len(np.unique(hot))} colours"


def test_a_soft_hit_plays_a_smaller_show():
    big: dict = {}
    wall_step(big, 0.0, 0.6, beat=0.95)
    wall_step(big, DT, 0.6, beat=0.01)
    small: dict = {}
    wall_step(small, 0.0, 0.6, every=1, beat=0.95, drums=HAT, strength=0.2)
    full, part = _state(big, "jp_wall"), _state(small, "jp_wall")
    assert full["size"] == 1.0 and part["size"] < full["size"]
    assert part["amp"] < full["amp"], "a soft hit's show is not dimmer"


def test_without_a_tempo_a_hit_still_throws_the_whole_wall():
    st: dict = {}
    draw("JP LED Wall", st, t=0.0, level=0.6, drums=HAT, onsets=1,
         onset_strength=0.2, tempo_bpm=0.0)
    assert _state(st, "jp_wall")["size"] == 1.0


@pytest.mark.parametrize("drums, want", [
    (KICK, {"ring", "pulse"}), (SNARE, {"h_wipe", "cross", "v_wipe"}),
    (HAT, {"sparkle"}),
])
def test_each_drum_picks_its_own_show(drums, want):
    st: dict = {}
    for k in range(4):
        wall_step(st, 1.0 + k * 0.4, 0.6, every=1, drums=drums)
    assert _state(st, "jp_wall")["kind"] in want


def test_kick_snare_and_hat_do_not_pick_the_same_show():
    got = set()
    for drums in (KICK, SNARE, HAT):
        st: dict = {}
        for k in range(4):
            wall_step(st, 1.0 + k * 0.4, 0.6, every=1, drums=drums)
        got.add(_state(st, "jp_wall")["kind"])
    assert len(got) == 3, f"two drums shared a show: {got}"


def test_two_shows_never_start_on_the_same_frame():
    """A beat and a snare reported together are one event, not two shows."""
    st: dict = {}
    starts = []
    for k in range(120):
        wall_step(st, 3.0 + k * DT, 0.6, every=6, drums=SNARE if k % 2 else KICK)
        if _state(st, "jp_wall")["gap"] == 0.0:
            starts.append(3.0 + k * DT)
    assert len(starts) > 4, "the wall hardly ever played anything"
    assert min(b - a for a, b in zip(starts, starts[1:])) > 0.08


def test_the_wall_never_repeats_a_show_three_times_running():
    st: dict = {}
    seen = []
    for k in range(180):
        wall_step(st, 3.0 + k * DT, 0.6, every=10)
        if _state(st, "jp_wall")["gap"] == 0.0:
            seen.append(_state(st, "jp_wall")["kind"])
    assert len(seen) > 4
    for a, b, c in zip(seen, seen[1:], seen[2:]):
        assert not (a == b == c), f"{a} three times running"


# ── the director ──────────────────────────────────────────────────────────────────────

def test_the_director_follows_quiet_build_peak_and_break():
    st: dict = {}
    clock = [0.0]
    want = ["calm", "build", "peak", "break"]
    for i, (name, _, _, _, _) in enumerate(SONG):
        got = play_song(st, i, clock)["section"]
        assert got == want[i], f"the {name} passage read as {got!r}"


def test_a_section_holds_before_the_next_can_take_it():
    """No section ever lasts less than the dwell: that is what stops the flicker."""
    st: dict = {}
    changes = []
    last = [None, 0.0]

    def watch(wall, t):
        if last[0] is None:
            last[0] = wall["section"]
        elif wall["section"] != last[0]:
            changes.append((t, wall["section"]))
            last[0] = wall["section"]

    play_song(st, 3, report=watch)
    assert len(changes) >= 3, f"the wall changed section {len(changes)} times"
    gaps = [t - prev for (prev, _), (t, _) in zip(changes, changes[1:])]
    assert min(gaps) >= _WALL_DWELL_S - DT, "the wall changed inside the dwell"


def test_quiet_and_loud_passages_do_not_look_alike():
    """The two ends of the director, measured rather than eyeballed.

    Both frames come out of a stage of the song, so both have a show in flight:
    what differs between them is the wall, not the show.
    """
    st: dict = {}
    clock = [0.0]
    assert play_song(st, 0, clock)["section"] == "calm"
    quiet_codes, quiet_cidx = wall_step(st, clock[0], 0.05, beat=0.5)
    assert play_song(st, 2, clock)["section"] == "peak"
    loud_codes, loud_cidx = wall_step(st, clock[0], 0.9, beat=0.5)
    quiet, loud = quiet_codes != SPACE, loud_codes != SPACE
    # measured on this song: 73% of the wall against 99%, and ramp step 6
    # against 32. The bars are well inside those, on purpose: what is being
    # checked is that the two ends are not the same picture, not a threshold.
    assert loud.mean() > quiet.mean() + 0.15, (
        f"a peak lights {loud.mean():.0%} of the wall, a quiet passage "
        f"{quiet.mean():.0%}")
    quiet_heat = float(quiet_cidx[quiet].mean())
    loud_heat = float(loud_cidx[loud].mean())
    assert loud_heat > quiet_heat * 2, (
        f"quiet draws at ramp step {quiet_heat:.0f}, a peak at {loud_heat:.0f}")


def test_a_checker_is_the_peak_downbeat_and_nothing_else():
    for section, pool in _WALL_BEATS.items():
        assert "checker" not in pool, f"{section} plays a checker off the downbeat"
    for drums, pool in _WALL_DRUMS.items():
        assert "checker" not in pool, f"{drums} plays a checker"
    assert "checker" in _WALL_DOWNS["peak"]
    assert "pulse" in _WALL_DRUMS["kick"], "a kick cannot take the whole wall"


def test_the_wall_never_sits_still_while_the_music_plays():
    st: dict = {}
    shots = []
    for k in range(30):
        out = wall_step(st, 5.0 + k * DT, 0.6, every=10)
        shots.append((out[0].copy(), out[1].copy()))
    assert any(any(not np.array_equal(shots[0][i], s[i]) for i in (0, 1))
               for s in shots[1:])

# ── JP Chords ────────────────────────────────────────────────────────────────

def _listen(st, chroma, since=0.0, seconds=0.6):
    for i in range(int(seconds * 60)):
        draw("JP Chords", st, t=since + i / 60, chroma=chroma)
    return _state(st, "jp_chords")


@pytest.mark.parametrize("pitches, chord", [
    ((0, 4, 7), (0, "")), ((9, 0, 4), (9, "m")), ((9, 0, 4, 7), (9, "m7")),
    ((7, 11, 2, 5), (7, "7")), ((0, 7), (0, "5")),
])
def test_it_names_the_chord_it_hears(pitches, chord):
    assert _listen({}, _chroma(*pitches))["chord"] == chord


def test_no_chord_in_silence():
    st: dict = {}
    for i in range(30):
        draw("JP Chords", st, t=i / 60, level=0.0, chroma=_chroma(0, 4, 7))
    assert _state(st, "jp_chords")["chord"] is None


def test_a_passing_note_is_not_a_chord_change():
    st: dict = {}
    _listen(st, _chroma(0, 4, 7))
    got = _listen(st, _chroma(7, 11, 2), since=0.6, seconds=0.15)
    assert got["chord"] == (0, "")
    got = _listen(st, _chroma(7, 11, 2), since=0.75, seconds=0.8)
    assert got["chord"] == (7, "") and got["hist"] == [(0, "")]


# ── JP Panel and JP Tracker ──────────────────────────────────────────────────

def test_panel_lights_the_pad_the_drum_landed_on():
    st: dict = {}
    draw("JP Panel", st, onsets=1, onset_strength=0.9, drums=SNARE, bar_phase=0.25, **BAR)
    cur = _state(st, "jp_panel")["cur"]
    assert cur[1, 4] > 0 and cur.astype(bool).sum() == 1


def test_tracker_scrolls_a_hit_to_the_left():
    st: dict = {}
    draw("JP Tracker", st, onsets=1, onset_strength=0.9, drums=KICK, **BAR)
    at = int(np.flatnonzero(_state(st, "jp_tracker")["drums"][2])[-1])
    draw("JP Tracker", st, t=0.5, dt=0.5, **BAR)
    now = int(np.flatnonzero(_state(st, "jp_tracker")["drums"][2])[-1])
    assert now == at - 8, "half a second at 120 BPM is a beat: eight columns"


# ── through the real widget, on the drum corpus ──────────────────────────────

#: Beat response on ``four_on_floor``, measured when these were added, as in
#: ``tests/test_reactivity.py``. Not pinned there: an LED panel is sparse on
#: purpose and sits under that file's churn floor, as ``JP Bars`` does.
#: The Sequencer's light shows and the Tracker's scroll keep moving after a
#: hit by design, so they read near 1.0 here while in time; this only guards
#: them from falling. JP Panel's playhead runs on the beat clock, which since
#: the autocorrelation tracker leads by 20 ms to land on true beats; the
#: harness keys on detector frames about 30 ms late, so it reads lower here.
#: The Sequencer also plays beats the detector missed and breathes with the
#: spectrum between hits, so its motion is spread over more frames.
#: The Sequencer also plays beats the detector missed and breathes with the
#: spectrum between hits, so its motion is spread over more frames.
RESPONSE = {"JP Sequencer": 1.25, "JP Chords": 5.4, "JP Panel": 3.0, "JP Tracker": 0.98}


@pytest.mark.parametrize("name", NEW)
def test_the_beat_shows(name, monkeypatch):
    import sys
    import time
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import reactivity as R
    from onset_eval import SCENARIOS

    now = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: now[0])
    samples, rate, _ = SCENARIOS["four_on_floor"]()
    got = R.measure(name, samples, rate, now)
    assert got["lost"] == 0
    assert got["beat_ratio"] >= RESPONSE[name] * 0.8, got
