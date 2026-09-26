# tests/realmusic/test_review.py
import numpy as np
from realmusic import library, taps, wavio
from realmusic.review import mix_clicks


def test_clicks_land_on_the_taps_and_leave_the_rest_alone():
    rate = 48000
    audio = np.zeros((rate, 2), np.float32)
    r = taps.Review([taps.Tap("beat", 0.25), taps.Tap("bar", 0.5)])
    out = mix_clicks(audio, rate, r)
    assert out.shape == audio.shape
    assert np.abs(out[int(0.25 * rate):int(0.26 * rate)]).max() > 0.1
    assert np.abs(out[int(0.1 * rate):int(0.2 * rate)]).max() == 0.0


def test_mix_does_not_modify_its_input():
    audio = np.zeros((4800, 2), np.float32)
    mix_clicks(audio, 48000, taps.Review([taps.Tap("beat", 0.01)]))
    assert audio.max() == 0.0


def test_save_is_atomic(songs, monkeypatch):
    d = library.song_dir("r")
    wavio.write(d / "audio.wav", np.zeros((480, 2), np.float32), 48000)
    good = taps.Review([taps.Tap("beat", 0.1)])
    taps.save_reviewed("r", good)
    import os

    def boom(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(os, "replace", boom)
    try:
        taps.save_reviewed("r", taps.Review([]))
    except OSError:
        pass
    assert taps.load_reviewed("r").taps[0].t == 0.1
