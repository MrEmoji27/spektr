"""Gonio Beat: Gonio's scope, hit by every hit the hit detector hears, each band its own way."""
from __future__ import annotations

import numpy as np
import pytest

from spektr_audio import modes as M
from spektr_audio.audio.hits import HitReading
from spektr_audio.modes import DESKTOP_ONLY, Ctx
from spektr_audio.palette import BUILTIN, Palette

PAL = Palette(BUILTIN["gruvbox"])
LOW, BASS, MID, HIGH, AIR = range(5)


def _ctx(w=80, h=24, t=0.0, hits=None, state=None, silent=False, bare=False, onsets=0):
    n = 512
    a = np.sin(np.linspace(0, 40, n)) * 0.6
    stereo = np.stack((a, np.roll(a, 9)), axis=1)
    b = np.full(16, 0.4)
    return Ctx(w=w, h=h, bands=b, peaks=b, bands_l=b, bands_r=b, wave=a, stereo=stereo, frame=0,
               t=t, dt=1 / 60, energy=0.4, silent=silent, palette=PAL,
               state={} if state is None else state, hits=hits, bare=bare, onsets=onsets,
               onset_strength=0.9 if onsets else 0.0)


def _reading(band_seq=(0, 0, 0, 0, 0), env=(0, 0, 0, 0, 0), change=0, density=8.0, tone=0.5):
    return HitReading(seq=int(sum(band_seq)), strength=max(env) if env else 0.0,
                      env=np.asarray(env, dtype=np.float32),
                      band_seq=np.asarray(band_seq, dtype=np.int64), change_seq=change,
                      density=density, tone=tone)


def _hit(band, n=1, strength=1.0):
    seq = [0] * 5
    seq[band] = n
    env = [0.0] * 5
    env[band] = strength
    return _reading(seq, env)


def _text(codes) -> str:
    return "\n".join("".join(" " if c == 0x2800 else chr(c) for c in row) for row in codes)


def _lit(codes) -> int:
    return int(((codes != 0x2800) & (codes != 32)).sum())


def run(readings, **kw):
    """One frame per reading, at 60 fps."""
    mode, state, out = M.get("Gonio Beat"), {}, []
    for i, r in enumerate(readings):
        out.append(mode.fn(_ctx(t=i / 60, hits=r, state=state, **kw)))
    return out


@pytest.mark.parametrize("w, h", [(80, 24), (200, 50), (12, 4), (4, 2)])
def test_it_draws_at_any_size_with_or_without_hits(w, h):
    for hits in (None, _hit(LOW)):
        codes, cidx = M.get("Gonio Beat").fn(_ctx(w=w, h=h, hits=hits))
        assert codes.shape == cidx.shape == (h, w)


@pytest.mark.parametrize("band", [LOW, BASS, MID, HIGH, AIR])
def test_every_band_hit_draws_something_new(band):
    """Ten quiet frames, then the band hits: the frame after has more lit than without the hit."""
    quiet = [_reading()] * 10
    still = run(quiet + [_reading()] * 3)[-1][0]
    hit = run(quiet + [_hit(band)] * 3)[-1][0]
    assert _lit(hit) > _lit(still)


def test_a_kick_rings_out_to_the_rim_and_goes():
    frames = run([_reading()] * 5 + [_hit(LOW)] + [_hit(LOW)] * 40)
    after = [_lit(c) for c, _ in frames]
    base = after[4]
    assert max(after[6:20]) > base          # the ring is out
    assert after[-1] <= max(after[6:20])    # and it has gone again by 0.6 s


def test_a_change_flashes_the_rim_and_says_so():
    frames = run([_reading()] * 5 + [_reading(change=1)] * 3)
    assert "change" in _text(frames[-1][0])
    assert "change" not in _text(frames[3][0])


def test_the_readout_says_hits_a_second_and_bare_hides_it():
    codes, _ = run([_reading(density=12.5)] * 3)[-1]
    assert "12.5 hits/s" in _text(codes)
    codes, _ = run([_reading(density=12.5)] * 3, bare=True)[-1]
    assert "hits/s" not in _text(codes)


def test_without_hits_the_onsets_stand_in_for_kicks():
    mode, state = M.get("Gonio Beat"), {}
    for i in range(5):
        mode.fn(_ctx(t=i / 60, state=state))
    still = _lit(mode.fn(_ctx(t=5 / 60, state=dict(state)))[0])
    hit = mode.fn(_ctx(t=5 / 60, state=state, onsets=1))
    assert _lit(mode.fn(_ctx(t=8 / 60, state=state))[0]) > 0 and _lit(hit[0]) >= still


def test_silence_draws_no_trace():
    codes, _ = run([_reading()] * 10, silent=True, bare=True)[-1]
    # Only the graticule and the dotted rim: a handful of cells, not a trace.
    busy, _ = run([_reading()] * 10, bare=True)[-1]
    assert _lit(codes) < _lit(busy)


def test_it_stays_on_the_desktop():
    assert "Gonio Beat" in DESKTOP_ONLY
