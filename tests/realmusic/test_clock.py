import pytest
from realmusic.clock import ClockMap

LOG = [(256, 10.0), (512, 10.1), (768, 10.2)]


def test_a_push_time_is_the_last_sample_of_its_block():
    m = ClockMap(LOG, 2560)
    assert m.sample_at(10.1) == pytest.approx(512)


def test_between_pushes_it_interpolates():
    m = ClockMap(LOG, 2560)
    assert m.sample_at(10.15) == pytest.approx(640)


def test_before_and_after_it_extrapolates_at_the_rate():
    m = ClockMap(LOG, 2560)
    assert m.sample_at(9.9) == pytest.approx(0)
    assert m.sample_at(10.3) == pytest.approx(1024)


def test_origin_and_seconds():
    m = ClockMap(LOG, 2560, origin=256)
    assert m.sample_at(10.1) == pytest.approx(256)
    assert m.seconds_at(10.1) == pytest.approx(0.1)


def test_an_empty_log_is_an_error():
    with pytest.raises(ValueError):
        ClockMap([], 48000)
