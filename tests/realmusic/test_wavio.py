import numpy as np
from realmusic import wavio


def test_round_trip(tmp_path):
    x = (np.random.default_rng(1).uniform(-0.9, 0.9, (1000, 2))).astype(np.float32)
    wavio.write(tmp_path / "a.wav", x, 44100)
    y, rate = wavio.read(tmp_path / "a.wav")
    assert rate == 44100 and y.shape == (1000, 2)
    assert np.max(np.abs(y - x)) < 1e-4


def test_streaming_writer_and_mono_input(tmp_path):
    w = wavio.Writer(tmp_path / "b.wav", 48000)
    w.append(np.ones(10, np.float32) * 0.5)
    w.append(np.zeros((5, 2), np.float32))
    w.close()
    y, rate = wavio.read(tmp_path / "b.wav")
    assert y.shape == (15, 2) and abs(y[0, 1] - 0.5) < 1e-4
