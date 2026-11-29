"""The beat and the drop in the engine (2026-11-25): BassReturn, Frame.transient, react's use of both."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from spektr_audio import config  # noqa: E402
from spektr_audio.audio.analysis import Frame  # noqa: E402
from spektr_audio.audio.hits import HitReading  # noqa: E402
from spektr_audio.audio.sections import BassReturn  # noqa: E402
from spektr_audio.react import Reaction  # noqa: E402

HOP_S = 256 / 48000


def _feed(levels):
    """levels: (seconds, kick power, total power) steps; returns drop times."""
    br, t, out = BassReturn(), 0.0, []
    for secs, kick, total in levels:
        for _ in range(int(secs / HOP_S)):
            if br.feed(kick, total, HOP_S, t):
                out.append(t)
            t += HOP_S
    return out


def test_the_bass_coming_back_is_a_drop():
    # 10 s of full bass, 4 s of none (a breakdown, the mids carry on), then the bass again
    drops = _feed([(10.0, 1.0, 1.5), (4.0, 1e-4, 0.5), (3.0, 1.0, 1.5)])
    assert len(drops) == 1
    assert 14.0 <= drops[0] < 14.3


def test_a_dry_drum_loop_is_no_drop():
    # a short kick every half second over near silence: each kick is a big rise, none a drop
    br, t, fired = BassReturn(), 0.0, 0
    for _ in range(int(30.0 / HOP_S)):
        kick = 1.0 if (t % 0.5) < 0.05 else 1e-5
        fired += br.feed(kick, kick * 1.2 + 1e-5, HOP_S, t)
        t += HOP_S
    assert fired == 0


def test_a_synth_swelling_in_is_no_drop():
    # the low band comes back, but it is a small share of all the power
    assert _feed([(10.0, 1e-4, 0.5), (4.0, 1e-4, 0.5), (3.0, 0.2, 2.0)]) == []


def _frame(seq, drop=0, transient=None, bands=None):
    return Frame(seq=seq, silent=False, bands=np.full(8, 0.4) if bands is None else bands,
                 hits=HitReading(), drop_seq=drop, transient=transient, tempo_bpm=0.0)


def test_a_drop_is_an_onset_at_full_strength_for_every_mode():
    r = Reaction()
    b = np.full(8, 0.4)
    r.step(_frame(1), 0.0, b, b, b, {}, True)
    assert r.onset_seq(_frame(1)) == 0
    out, *_ = r.step(_frame(2, drop=1), 0.1, b, b, b, {}, True)
    assert r.onset_seq(_frame(2, drop=1)) == 1
    assert r.onset_strength(_frame(2, drop=1)) == 1.0
    assert float(out.min()) > 0.6                      # the flash lifts every bar


def test_a_drop_heard_before_the_picture_started_is_not_replayed():
    r = Reaction()
    b = np.full(8, 0.4)
    r.step(_frame(1, drop=3), 0.0, b, b, b, {}, True)
    assert r.drops == 0


def test_the_transient_reaches_the_bars_with_hits_and_not_with_beat():
    tr = np.array([2.0, 0.5, 1, 1, 1, 1, 1, 1.0])
    b = np.full(8, 0.4)
    hits, *_ = Reaction().step(_frame(1, transient=tr), 0.0, b, b, b, {}, True)
    beat, *_ = Reaction().step(_frame(1, transient=tr), 0.0, b, b, b, {}, False)
    assert hits[0] > 0.75 and hits[1] < 0.25
    assert np.array_equal(beat, b)                     # no hit yet, so no beat: as they came


def _hit(seq, strength, phase=0.0, bpm=120.0, **kw):
    f = _frame(seq, **kw)
    f.hits = HitReading(seq=seq, strength=strength)
    f.tempo_bpm, f.beat_phase = bpm, phase
    return f


def _beats(frames_at):
    r, b = Reaction(), np.full(8, 0.4)
    for t, f in frames_at:
        r.step(f, t, f.bands, b, b, {}, False)
    return r


def test_beat_takes_the_hit_by_the_clock_and_no_other():
    on = _beats([(0.0, _hit(0, 0.0)), (0.1, _hit(1, 0.9, phase=0.97))])
    off = _beats([(0.0, _hit(0, 0.0)), (0.1, _hit(1, 0.9, phase=0.5))])
    weak = _beats([(0.0, _hit(0, 0.0)), (0.1, _hit(1, 0.2, phase=0.0))])
    assert (on.beats, off.beats, weak.beats) == (1, 0, 0)
    assert on.onset_seq(_hit(1, 0.9)) == 1 and on.onset_strength(_hit(1, 0.9)) == 0.9


def test_beat_fires_once_a_beat():
    r = _beats([(0.0, _hit(0, 0.0)), (0.5, _hit(1, 0.8)), (0.55, _hit(2, 0.9, phase=0.1)),
                (1.0, _hit(3, 0.8))])
    assert r.beats == 2


def test_beat_pops_the_bars_on_the_beat_and_lets_them_be_after():
    tr = np.array([2.0, 0.5, 1, 1, 1, 1, 1, 1.0])
    r, b = Reaction(), np.full(8, 0.4)
    r.step(_hit(0, 0.0, transient=tr), 0.0, b, b, b, {}, False)
    on, *_, punch = r.step(_hit(1, 0.9, transient=tr), 1.0, b, b, b, {}, False)
    after, *_ = r.step(_hit(1, 0.9, phase=0.5, transient=tr), 2.0, b, b, b, {}, False)
    assert on[0] > 0.75 and on[1] < 0.25
    assert punch["attack"] < 0.09 and abs(punch["release"] - 0.25) < 1e-9
    assert np.array_equal(after, b)


def test_beat_without_a_tempo_takes_the_big_hits():
    r = _beats([(0.0, _hit(0, 0.0, bpm=0.0)), (0.3, _hit(1, 0.5, bpm=0.0)), (0.6, _hit(2, 0.9, bpm=0.0))])
    assert r.beats == 1


def test_beat_without_a_hit_reading_keeps_the_accents():
    f = Frame(seq=1, silent=False, bands=np.full(8, 0.4), accent_seq=3)
    f.hits = None
    r = Reaction()
    r.step(f, 0.0, f.bands, f.bands, f.bands, {}, False)
    assert r.onset_seq(f) == 3


def test_with_a_tempo_the_bars_fall_within_half_a_beat():
    f = _frame(1)
    f.tempo_bpm = 150.0
    *_, punch = Reaction().step(f, 0.0, f.bands, f.bands, f.bands, {}, True)
    assert abs(punch["release"] - 0.2) < 1e-9


def test_the_microphone_opens_only_on_an_exact_mic():
    for junk in ("Mic", "microphone", 1, None, True):
        assert config.Settings(source=junk).clamp().source == "system"
    assert config.Settings(source="mic").clamp().source == "mic"
    assert config.Settings(source_device=5).clamp().source_device == ""


def test_beat_leaves_needles_sides_as_they_came():
    tr = np.array([2.0, 0.5, 1, 1, 1, 1, 1, 1.0])
    b = np.full(8, 0.4)
    got = {}
    for mode in ("Needle", "VU"):
        r = Reaction()
        r.step(_hit(0, 0.0, transient=tr), 0.0, b, b, b, {}, False, mode=mode)
        got[mode] = r.step(_hit(1, 0.9, transient=tr), 1.0, b, b, b, {}, False, mode=mode)
    assert np.array_equal(got["Needle"][1], b) and np.array_equal(got["Needle"][2], b)
    assert not np.array_equal(got["VU"][1], b)
    assert np.array_equal(got["Needle"][0], got["VU"][0])          # the bars are the same
