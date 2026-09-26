import numpy as np
import pytest
from realmusic import library, run, score, taps, wavio


def _click_track(rate=48000, bpm=120, seconds=6.0):
    x = np.zeros((int(rate * seconds), 2), np.float32)
    for k in range(int(seconds * bpm / 60)):
        i = int(k * 60 / bpm * rate)
        x[i:i + 600] = np.random.default_rng(k).normal(0, 0.5, (600, 2))
    return x


def test_a_live_run_publishes_hits_on_the_signal_clock():
    rate = 48000
    pub = run.run_song(_click_track(rate), rate)
    assert pub.duration == pytest.approx(6.0)
    t_event = [e for e, *_ in pub.hits]
    assert len(t_event) >= 8
    assert all(p >= e - 0.02 for e, p, *_ in pub.hits)    # published after (or at) the event


def test_score_song_reports_beats_and_skips_what_has_no_labels(songs):
    d = library.song_dir("clicks")
    wavio.write(d / "audio.wav", _click_track(), 48000)
    taps.save_reviewed("clicks", taps.Review([taps.Tap("beat", k * 0.5) for k in range(12)]))
    pub = run.run_song(*wavio.read(d / "audio.wav"))
    got = score.score_song("clicks", pub)
    assert got["bars"] is None and got["sections"] is None and got["drums"] is None
    assert got["hits_vs_beats"]["ref"] == 12


def test_nothing_to_score(songs, capsys):
    assert score.main([]) == 0
    assert "nothing to score" in capsys.readouterr().out


def test_holdout_needs_a_reason_and_is_logged(songs):
    d = library.song_dir("h")
    wavio.write(d / "audio.wav", np.zeros((4800, 2), np.float32), 48000)
    library.set_split("h", "holdout")
    assert score.selected_songs(holdout=None) == []
    assert score.selected_songs(holdout="final check") == ["h"]
    assert library.read_jsonl(songs / "holdout-ledger.jsonl")[0]["reason"] == "final check"
