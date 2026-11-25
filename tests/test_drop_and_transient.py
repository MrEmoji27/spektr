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
    assert np.array_equal(beat, b)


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
