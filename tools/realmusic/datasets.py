"""Parsers for the public datasets. Format notes are in the spec."""
from __future__ import annotations

import csv
import io
import struct

from .taps import Tap

DRUM_NOTES = {
    "kick": {35, 36},
    "snare": {37, 38, 40},
    "hat": {22, 26, 42, 44, 46},
}


def rwc_beats(text: str) -> list[Tap]:
    out: list[Tap] = []
    for row in csv.reader(io.StringIO(text), delimiter=";"):
        if not row or row[0] == "t":
            continue
        t = float(row[0])
        out.append(Tap("beat", t))
        if row[1].strip() == "1":
            out.append(Tap("bar", t))
    return out


def _vlq(data: bytes, i: int) -> tuple[int, int]:
    v = 0
    while True:
        b = data[i]
        i += 1
        v = (v << 7) | (b & 0x7F)
        if not b & 0x80:
            return v, i


def midi_drums(data: bytes) -> dict[str, list[float]]:
    if data[:4] != b"MThd":
        raise ValueError("not a standard MIDI file")
    _, _, ntracks, division = struct.unpack(">IHHH", data[4:14])
    if division & 0x8000:
        raise ValueError("SMPTE time division is not supported")
    tpq = division
    i = 14
    events: list[tuple[int, str, int]] = []       # (abs_tick, kind, value)
    for _ in range(ntracks):
        assert data[i:i + 4] == b"MTrk"
        length = struct.unpack(">I", data[i + 4:i + 8])[0]
        j, end, tick, status = i + 8, i + 8 + length, 0, 0
        while j < end:
            delta, j = _vlq(data, j)
            tick += delta
            b = data[j]
            if b == 0xFF:
                kind, j = data[j + 1], j + 2
                n, j = _vlq(data, j)
                if kind == 0x51:
                    events.append((tick, "tempo", int.from_bytes(data[j:j + 3], "big")))
                j += n
                continue
            if b in (0xF0, 0xF7):
                n, j = _vlq(data, j + 1)
                j += n
                continue
            if b & 0x80:
                status, j = b, j + 1
            hi = status & 0xF0
            if hi in (0xC0, 0xD0):
                j += 1
                continue
            note, vel = data[j], data[j + 1]
            j += 2
            if hi == 0x90 and vel > 0:
                events.append((tick, "note", note))
        i = end
    events.sort(key=lambda e: (e[0], e[1] != "tempo"))
    out: dict[str, list[float]] = {k: [] for k in DRUM_NOTES}
    tempo, last_tick, seconds = 500000, 0, 0.0
    for tick, kind, value in events:
        seconds += (tick - last_tick) * tempo / 1e6 / tpq
        last_tick = tick
        if kind == "tempo":
            tempo = value
            continue
        for name, notes in DRUM_NOTES.items():
            if value in notes:
                out[name].append(round(seconds, 6))
    return out


def fmak_keys(text: str) -> dict[str, str]:
    rows = csv.DictReader(io.StringIO(text))
    return {r["track_id"]: f"{r['key']} {r['mode']}" for r in rows}
