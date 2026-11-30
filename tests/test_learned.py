"""The learned beat detector (audio/learned.py): hop by hop must equal the whole song at once,
features and network both, because the trainer uses the one and the app the other."""
import numpy as np
import pytest

from spektr_audio.audio import learned


def _random_model(tmp_path, width=8, dilations=(1, 2, 4)):
    rng = np.random.default_rng(0)
    arrays = {"dilations": np.array(dilations),
              "w_in": rng.normal(0, 0.2, (width, learned.FEATURES)), "b_in": rng.normal(0, 0.1, width),
              "w_out": rng.normal(0, 0.3, (2, width)), "b_out": rng.normal(0, 0.1, 2)}
    for k in range(len(dilations)):
        arrays[f"w{k}"] = rng.normal(0, 0.2, (width, width, 3))
        arrays[f"b{k}"] = rng.normal(0, 0.1, width)
        arrays[f"p{k}"] = rng.normal(0, 0.2, (width, width))
        arrays[f"q{k}"] = rng.normal(0, 0.1, width)
    path = tmp_path / learned.WEIGHTS_NAME
    np.savez(path, **arrays)
    return path


def _power(n=300):
    rng = np.random.default_rng(1)
    beat = (np.arange(n) % 40 < 3)[:, None]
    return np.exp(rng.normal(0, 1, (n, learned.N_MEL)) + 4.0 * beat)


def test_stream_equals_whole_song(tmp_path):
    pytest.importorskip("scipy")      # the whole-song features are training only; the app never needs it
    model = learned.Model(_random_model(tmp_path))
    power = _power()
    whole = model.run(learned.features(np.log(power + 1e-10)))
    s = learned.Stream(model)
    step = np.array([s.step(p) for p in power])
    assert np.allclose(whole, step, atol=1e-4), np.abs(whole - step).max()


def test_reset_starts_clean(tmp_path):
    model = learned.Model(_random_model(tmp_path))
    power = _power(120)
    s = learned.Stream(model)
    first = [s.step(p) for p in power]
    s.reset()
    again = [s.step(p) for p in power]
    assert np.allclose(first, again)


def test_no_file_or_bad_file_means_no_model(tmp_path):
    assert learned.load(tmp_path) is None
    (tmp_path / learned.WEIGHTS_NAME).write_bytes(b"not a model")
    assert learned.load(tmp_path) is None


def test_a_good_file_loads(tmp_path):
    _random_model(tmp_path)
    assert isinstance(learned.load(tmp_path), learned.Model)


def _clicks(seconds=6.0, rate=48000, bpm=120.0):
    x = np.zeros((int(seconds * rate), 2), np.float32)
    step = int(rate * 60.0 / bpm)
    rng = np.random.default_rng(2)
    for i in range(0, len(x) - 2000, step):
        x[i:i + 2000] += (rng.normal(0, 0.5, (2000, 1)) * np.exp(-np.arange(2000) / 300.0)[:, None]).astype(np.float32)
    return x


def _run_analyser(x, rate=48000):
    from spektr_audio.analysis import HOP, Analyser
    from spektr_audio.capture import RingBuffer

    ring = RingBuffer(1 << 16)
    now = [0.0]
    an = Analyser(ring, lambda: rate, clock=lambda: now[0])
    an._ensure_plan(rate)
    for start in range(0, x.shape[0] - HOP + 1, HOP):
        ring.push(x[start:start + HOP])
        now[0] = (start + HOP) / rate
        an._analyse_once()
    return an


def test_the_analyser_runs_the_learned_detector_when_weights_are_there(tmp_path, monkeypatch):
    from spektr_audio import config
    from spektr_audio.audio import analysis

    _random_model(tmp_path, width=8, dilations=(1, 2, 4))
    monkeypatch.setattr(config, "config_dir", lambda: tmp_path)
    monkeypatch.delenv("SPEKTR_NO_LEARNED", raising=False)
    an = _run_analyser(_clicks())
    assert an._learned is not None
    assert an._onset.learned is not None
    assert an._onset._tracker.lead_s == analysis.LEARNED_LEAD_S


def test_no_weights_or_switched_off_is_todays_detector(tmp_path, monkeypatch):
    from spektr_audio import config
    from spektr_audio.audio import tempo

    monkeypatch.setattr(config, "config_dir", lambda: tmp_path)
    an = _run_analyser(_clicks(2.0))
    assert an._learned is None and an._onset.learned is None
    assert an._onset._tracker.lead_s == tempo.LEAD_S
    _random_model(tmp_path)
    monkeypatch.setenv("SPEKTR_NO_LEARNED", "1")
    an = _run_analyser(_clicks(2.0))
    assert an._learned is None


def test_a_slow_model_is_switched_off(tmp_path, monkeypatch):
    from spektr_audio import config
    from spektr_audio.audio import analysis

    _random_model(tmp_path)
    monkeypatch.setattr(config, "config_dir", lambda: tmp_path)
    monkeypatch.delenv("SPEKTR_NO_LEARNED", raising=False)
    monkeypatch.setattr(analysis, "LEARNED_BUDGET_S", -1.0)
    an = _run_analyser(_clicks(2.0))
    assert an._learned is None
    from spektr_audio.audio import tempo
    assert an._onset._tracker.lead_s == tempo.LEAD_S, "switched off, the old lead comes back"
