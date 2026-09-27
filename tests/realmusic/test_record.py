# tests/realmusic/test_record.py

import numpy as np
from realmusic import library, wavio
from realmusic.record import Session

from spektr_audio.audio.capture import RingBuffer


def test_a_session_writes_audio_taps_and_notes_on_one_clock(songs):
    ring = RingBuffer(48000 * 2)
    s = Session("song", ring, 48000)
    ring.push(np.full((4800, 2), 0.25, np.float32))
    s.pump()
    mono = ring.push_log()[-1][1]           # the moment the 4800th sample arrived
    s.tap("beat", mono)
    s.note("drifts here", mono)
    ring.push(np.zeros((4800, 2), np.float32))
    s.pump()
    s.close({"device": "test", "block": 4800})
    d = library.song_dir("song")
    audio, rate = wavio.read(d / "audio.wav")
    assert audio.shape == (9600, 2) and rate == 48000
    tap = library.read_jsonl(d / "taps.raw.jsonl")[0]
    assert tap["kind"] == "beat" and abs(tap["t"] - 0.1) < 1e-3
    assert library.read_jsonl(d / "notes.jsonl")[0]["text"] == "drifts here"
    cap = library.read_json(d / "capture.json", {})
    assert cap["samplerate"] == 48000 and cap["device"] == "test" and "spektr" in cap


def test_raw_taps_keep_the_key_event_time(songs):
    ring = RingBuffer(48000)
    s = Session("song", ring, 48000)
    s.tap("bar", 12.5)                      # before any audio: the start, not a crash
    tap = library.read_jsonl(library.song_dir("song") / "taps.raw.jsonl")[0]
    assert tap["t"] == 0.0 and tap["mono"] == 12.5


def test_a_starved_pump_keeps_the_file_on_the_sample_clock(songs):
    ring = RingBuffer(4800)
    s = Session("song", ring, 48000)
    for _ in range(3):                           # 7200 samples, more than the ring holds
        ring.push(np.ones((2400, 2), np.float32))
    s.pump()
    ring.push(np.ones((100, 2), np.float32))
    s.pump()
    s.close({})
    audio, _ = wavio.read(library.song_dir("song") / "audio.wav")
    assert audio.shape[0] == 7300