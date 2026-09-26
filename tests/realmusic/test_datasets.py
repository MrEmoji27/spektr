# tests/realmusic/test_datasets.py
import struct

from realmusic import datasets


def test_rwc_beats_mark_bar_starts():
    got = datasets.rwc_beats("t;beat\n0.060;1\n0.510;2\n0.950;3\n1.390;4\n1.840;1\n")
    beats = [t.t for t in got if t.kind == "beat"]
    bars = [t.t for t in got if t.kind == "bar"]
    assert beats == [0.06, 0.51, 0.95, 1.39, 1.84] and bars == [0.06, 1.84]


def _midi(events, tpq=480, tempo=500000):
    """events: list of (delta_ticks, bytes) in one track."""
    body = b"\x00\xff\x51\x03" + tempo.to_bytes(3, "big")
    for delta, ev in events:
        vlq = []
        v = delta
        vlq.append(v & 0x7F)
        while v > 0x7F:
            v >>= 7
            vlq.insert(0, (v & 0x7F) | 0x80)
        body += bytes(vlq) + ev
    body += b"\x00\xff\x2f\x00"
    return (b"MThd" + struct.pack(">IHHH", 6, 0, 1, tpq)
            + b"MTrk" + struct.pack(">I", len(body)) + body)


def test_midi_drums_read_note_ons_in_seconds():
    data = _midi([(0, b"\x99\x24\x64"), (480, b"\x99\x26\x64"), (240, b"\x99\x2a\x40"),
                  (0, b"\x89\x2a\x00")])
    got = datasets.midi_drums(data)
    assert got["kick"] == [0.0] and got["snare"] == [0.5] and got["hat"] == [0.75]


def test_fmak_keys():
    csv = "track_id,key,mode\n2,A,minor\n5,C#,major\n"
    assert datasets.fmak_keys(csv) == {"2": "A minor", "5": "C# major"}
