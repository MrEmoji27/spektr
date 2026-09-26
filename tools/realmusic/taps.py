"""Taps as recorded, and the reviewed copy the scorer trusts.

Raw taps are never edited. A review is a separate list whose items remember
the raw time they came from, plus spans marked ambiguous, which the scorer
leaves out.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from . import library

KINDS = ("beat", "bar", "section")


@dataclass
class Tap:
    kind: str
    t: float
    label: str = ""
    raw_t: float | None = None


def load_raw(song_id: str) -> list[Tap]:
    rows = library.read_jsonl(library.song_dir(song_id) / "taps.raw.jsonl")
    return [Tap(r["kind"], float(r["t"]), r.get("label", ""), float(r["t"])) for r in rows]


class Review:
    def __init__(self, taps: list[Tap], ambiguous=()) -> None:
        self.taps = sorted(taps, key=lambda x: (x.t, x.kind))
        for tap in self.taps:
            if tap.raw_t is None:
                tap.raw_t = tap.t
        self.ambiguous: list[tuple[float, float]] = [tuple(a) for a in ambiguous]

    def _resort(self) -> None:
        self.taps.sort(key=lambda x: (x.t, x.kind))

    def nearest(self, t: float, kind: str | None = None) -> int | None:
        idx = [i for i, x in enumerate(self.taps) if kind is None or x.kind == kind]
        if not idx:
            return None
        return min(idx, key=lambda i: abs(self.taps[i].t - t))

    def move(self, i: int, dt: float) -> None:
        self.taps[i].t = round(self.taps[i].t + dt, 6)
        self._resort()

    def set_time(self, i: int, t: float) -> None:
        self.taps[i].t = round(t, 6)
        self._resort()

    def delete(self, i: int) -> None:
        del self.taps[i]

    def add(self, kind: str, t: float, label: str = "") -> None:
        self.taps.append(Tap(kind, round(t, 6), label, None))
        self._resort()

    def mark_ambiguous(self, t0: float, t1: float) -> None:
        self.ambiguous.append((min(t0, t1), max(t0, t1)))

    def to_json(self) -> dict:
        return {"taps": [asdict(x) for x in self.taps], "ambiguous": [list(a) for a in self.ambiguous]}

    @classmethod
    def from_json(cls, d: dict) -> "Review":
        return cls([Tap(**x) for x in d.get("taps", [])], d.get("ambiguous", []))


def load_reviewed(song_id: str) -> Review | None:
    d = library.read_json(library.song_dir(song_id) / "taps.reviewed.json", None)
    return None if d is None else Review.from_json(d)


def save_reviewed(song_id: str, review: Review) -> None:
    library.write_json(library.song_dir(song_id) / "taps.reviewed.json", review.to_json())


def reference(review: Review, kind: str) -> np.ndarray:
    out = [x.t for x in review.taps if x.kind == kind
           and not any(a <= x.t <= b for a, b in review.ambiguous)]
    return np.asarray(sorted(out), dtype=np.float64)
