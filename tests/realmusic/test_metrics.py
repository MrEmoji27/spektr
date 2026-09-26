import pytest
from realmusic import metrics as m


def test_f_measure_and_one_to_one_matching():
    got = m.f_measure([1.0, 2.0, 3.0], [1.03, 1.05, 2.2, 3.0], 0.07)
    assert got["hits"] == 2 and got["precision"] == 0.5 and got["recall"] == pytest.approx(2 / 3)


def test_offsets_are_median_signed_and_p90_abs():
    got = m.offsets([1.0, 2.0, 3.0, 4.0], [1.01, 2.02, 2.97, 4.06], 0.07)
    assert got["median_signed"] == pytest.approx(0.015)
    assert got["p90_abs"] == pytest.approx(0.051, abs=1e-3)


def test_empty_estimates():
    got = m.f_measure([1.0], [], 0.07)
    assert got["f"] == 0.0 and got["precision"] == 0.0
    assert m.offsets([1.0], [], 0.07)["median_signed"] is None


def test_missing_labels_skip_capability():
    assert m.f_measure([], [1.0], 0.07) is None
    assert m.boundaries([], [5.0], 0.5, 60.0) is None


def test_boundaries_ignore_the_edges():
    got = m.boundaries([0.5, 30.0, 59.6], [0.4, 30.3, 59.9], 0.5, 60.0)
    assert got["ref"] == 1 and got["hits"] == 1


def test_average_precision():
    assert m.average_precision([0.9, 0.8], [0.1, 0.2]) == pytest.approx(1.0)
    assert m.average_precision([], [0.3]) is None


def test_drum_scores_use_the_named_decision():
    ref = {"kick": [1.0], "snare": [2.0], "hat": []}
    hits = [(1.01, {"kick": 0.9, "snare": 0.1, "hat": 0.1}),
            (2.0, {"kick": 0.2, "snare": 0.8, "hat": 0.7})]
    got = m.drum_scores(ref, hits)
    assert got["kick"]["recall"] == 1.0 and got["snare"]["recall"] == 1.0
    assert got["hat"] is None                    # no reference hats


def test_key_exact_and_abstain():
    assert m.key_exact("A minor", "A minor") == {"exact": True, "abstained": False}
    assert m.key_exact("A minor", None) == {"exact": False, "abstained": True}
