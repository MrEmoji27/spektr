"""The hit detector fires on a kick's way up, not a hop after its peak, and still once per kick."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from spektr_audio.audio.hits import Hits  # noqa: E402
from spektr_audio.audio.rates import analyses_per_sec  # noqa: E402
from spektr_audio.react import BIG_HIT, Reaction  # noqa: E402

SR = 48000
BEAT_S = 0.4
KICKS = np.arange(15)[3:] * BEAT_S   # the kicks after the detector's first second


def _kicks(seconds: float = 6.0) -> np.ndarray:
    t = np.arange(int(SR * seconds)) / SR
    out = 0.002 * np.random.default_rng(1).standard_normal(t.size)
    n = int(0.15 * SR)
    tk = np.arange(n) / SR
    kick = np.sin(2 * np.pi * (50 + 110 * np.exp(-tk / 0.03)) * tk) * np.exp(-tk / 0.08)
    for k in range(int(seconds / BEAT_S)):
        a = int(k * BEAT_S * SR)
        out[a:a + n] += 0.8 * kick[: out.size - a]
    return out


def _run(sig):
    """When the low band fired, and how bright its light got in the next 2 hops."""
    rate = analyses_per_sec(SR)
    hop = int(round(SR / rate))
    h = Hits(SR, rate)
    seen, fires, peaks = 0, [], []
    end = 0
    while end + hop <= sig.size:
        end += hop
        h.feed(sig[max(0, end - 4096):end], end / SR)
        r = h.reading
        if r.band_seq[0] != seen:
            seen = int(r.band_seq[0])
            fires.append(end / SR)
            peaks.append([float(r.env[0])])
        elif peaks and len(peaks[-1]) < 3:
            peaks[-1].append(float(r.env[0]))
    return np.array(fires), [max(p) for p in peaks]


def test_a_kick_fires_within_one_frame_at_60_fps():
    fires, _ = _run(_kicks())
    lags = [fires[fires >= b - 0.005][0] - b for b in KICKS]
    # The old detector waited a hop past the peak: +18 ms, a 60 fps frame too late.
    assert max(lags) < 0.0125, lags


def test_each_kick_is_one_hit():
    fires, _ = _run(_kicks())
    assert len(fires[fires > KICKS[0] - 0.1]) == len(KICKS), fires


def test_the_light_grows_to_the_peak_within_two_hops():
    _, peaks = _run(_kicks())
    assert min(peaks[3:]) >= 0.35 + 0.65 * BIG_HIT, peaks


def test_react_counts_a_hit_that_grows_past_big_once():
    from spektr_audio.audio.analysis import Frame
    from spektr_audio.audio.hits import HitReading

    re = Reaction()
    bands = np.full(32, 0.2)
    hz = np.geomspace(40.0, 14000.0, 32)

    def tick(now, seq, strength):
        hr = HitReading(seq=seq, strength=strength, last_groups=("low",))
        f = Frame(seq=1, sample=0, bands=bands, bands_l=bands, bands_r=bands, hits=hr,
                  silent=False)
        re.step(f, now, bands, bands, bands, {}, True, hz)

    tick(0.0, 0, 0.0)
    tick(1.0, 1, 0.5)          # fired on the way up, not big yet
    assert re.extra == 0
    tick(1.006, 1, 0.9)        # one hop later, at its peak: big
    assert re.extra == 1
    tick(1.012, 1, 0.95)       # still the same hit: counted once
    assert re.extra == 1
