"""Gonio Beat: Gonio's own picture, punched and echoed by the kick; nothing hung around it."""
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


def _kicked(at, n, band=LOW, strength=1.0):
    """``n`` readings, one hit in ``band`` at frame ``at``."""
    return [_reading()] * at + [_hit(band, strength=strength)] * (n - at)


def _reach(codes) -> int:
    """How far out the picture goes: lit columns, edge to edge."""
    cols = np.flatnonzero(((codes != 0x2800) & (codes != 32)).any(axis=0))
    return int(cols.max() - cols.min()) if cols.size else 0


@pytest.mark.parametrize("w, h", [(80, 24), (200, 50), (12, 4), (4, 2)])
def test_it_draws_at_any_size_with_or_without_hits(w, h):
    for hits in (None, _hit(LOW)):
        codes, cidx = M.get("Gonio Beat").fn(_ctx(w=w, h=h, hits=hits))
        assert codes.shape == cidx.shape == (h, w)


def test_it_is_dots_only_like_gonio():
    """No readout, no meter, no words: every cell braille or blank, at every moment of a kick."""
    for codes, _ in run(_kicked(5, 40)):
        assert (((codes >= 0x2800) & (codes <= 0x28FF)) | (codes == 32)).all()


def test_at_rest_it_is_gonio_a_little_smaller():
    """No hits: the same trace as Gonio, at 0.86 of Gonio's 0.95 size, leaving room to punch."""
    quiet = run([_reading()] * 20)[-1][0]
    gonio = M.get("Gonio").fn(_ctx(t=0.0))[0]
    assert 0.80 < _reach(quiet) / _reach(gonio) < 0.98


def test_a_kick_punches_out_and_leaves_an_echo_that_goes():
    still = run([_reading()] * 60)
    kicked = run(_kicked(10, 60))
    assert _reach(kicked[12][0]) > _reach(still[12][0]), "the kick throws the trace out"
    extra = [_lit(k[0]) - _lit(s[0]) for k, s in zip(kicked, still)]
    assert max(extra[11:30]) > 20, "an echo of the trace swells outward"
    gone = run(_kicked(10, 60) + [_reading()] * 60)
    after = run([_reading()] * 120)
    assert _lit(gone[-1][0]) == _lit(after[-1][0]), "and it is gone again"


def test_a_bass_note_punches_less_than_a_kick_and_leaves_no_echo():
    kick = run(_kicked(10, 14))[-1][0]
    bass = run(_kicked(10, 14, band=BASS))[-1][0]
    still = run([_reading()] * 14)[-1][0]
    assert _reach(still) <= _reach(bass) < _reach(kick)
    st = {}
    for i, r in enumerate(_kicked(10, 14, band=BASS)):
        M.get("Gonio Beat").fn(_ctx(t=i / 60, hits=r, state=st))
    scratch = next(v for v in st.values() if isinstance(v, dict) and "echoes" in v)
    assert not scratch["echoes"]


def test_the_other_bands_only_brighten_the_ink():
    for band in (MID, HIGH, AIR):
        st = {}
        for i, r in enumerate(_kicked(5, 10, band=band)):
            M.get("Gonio Beat").fn(_ctx(t=i / 60, hits=r, state=st))
        scratch = next(v for v in st.values() if isinstance(v, dict) and "echoes" in v)
        assert not scratch["echoes"], band


def test_dense_kicks_keep_at_most_three_echoes():
    st = {}
    for i in range(30):
        r = _reading(band_seq=(i, 0, 0, 0, 0), env=(1.0, 0, 0, 0, 0))
        M.get("Gonio Beat").fn(_ctx(t=i / 60, hits=r, state=st))
    scratch = next(v for v in st.values() if isinstance(v, dict) and "echoes" in v)
    assert len(scratch["echoes"]) <= 3


def test_a_change_of_section_sends_out_a_big_echo():
    plain = run(_kicked(10, 30))
    changed = run([_reading()] * 10 + [_reading(change=1)] * 20)
    assert max(_reach(c[0]) for c in changed[12:30]) > max(_reach(c[0]) for c in plain[12:30]) * 0.9
    assert max(_lit(c[0]) for c in changed[12:30]) > _lit(changed[9][0])


def test_without_hits_the_onsets_stand_in_for_kicks():
    mode, state = M.get("Gonio Beat"), {}
    quiet = mode.fn(_ctx(t=0.0, state={}))[0]
    for i in range(12):
        codes = mode.fn(_ctx(t=i / 60, state=state, onsets=1 if i == 2 else 0))[0]
    assert _reach(codes) > _reach(quiet) or _lit(codes) > _lit(quiet)


def test_silence_draws_nothing():
    codes, _ = run([_reading()] * 30, silent=True)[-1]
    assert _lit(codes) == 0


def test_it_is_on_android_too():
    # Kept (2026-11-07): the user asked for it on the tablet.
    from spektr_audio.modes import android_offered

    assert "Gonio Beat" not in DESKTOP_ONLY
    assert "Gonio Beat" in [m.name for m in android_offered()]
