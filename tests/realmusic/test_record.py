# tests/realmusic/test_record.py

import numpy as np
from realmusic import library, wavio
from realmusic.record import Session

from spektr.audio.capture import RingBuffer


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
