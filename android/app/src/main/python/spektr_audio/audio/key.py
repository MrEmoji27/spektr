"""What key the music is in, or an honest refusal."""
from __future__ import annotations

import numpy as np

from .chroma import NOTES

MAJOR = (6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88)
MINOR = (6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17)

MEMORY_S = 8.0

MIN_EVIDENCE_S = 4.0

#: The key is judged this often, in seconds of music, not on every analysis hop:
#: it moves over seconds, and the judging costs about a twentieth of the analyser.
DECIDE_EVERY_S = 0.05

MIN_FIT = 0.55

FIT_RANGE = 0.30

SWITCH_MARGIN = 0.06

SWITCH_HOLD_S = 2.5

FIFTH_BLEED = 0.33
THIRD_BLEED = 0.20


def deharmonise(chroma) -> np.ndarray:
    """Take out the energy a note's own harmonics put on other classes."""
    c = np.asarray(chroma, dtype=np.float64)
    if c.size != 12:
        return np.zeros(12)
    out = c - FIFTH_BLEED * np.roll(c, 7) - THIRD_BLEED * np.roll(c, 4)
    return np.maximum(out, 0.0)


def _centred(profile) -> np.ndarray:
    a = np.asarray(profile, dtype=np.float64)
    return a - a.mean()


_MAJOR_C = _centred(MAJOR)
_MINOR_C = _centred(MINOR)


def score(chroma) -> np.ndarray:
    """Correlate ``chroma`` against all 24 keys."""
    c = np.asarray(chroma, dtype=np.float64)
    if c.size != 12:
        return np.zeros((2, 12))
    c = c - c.mean()
    norm = float(np.sqrt((c * c).sum()))
    if norm <= 1e-9:
        return np.zeros((2, 12))
    c = c / norm

    return _PROFILES @ c


def _rotated(profile: np.ndarray) -> np.ndarray:
    """``profile`` rotated to each of the twelve tonics, one per row, and normalised."""
    rows = np.stack([np.roll(profile, tonic) for tonic in range(12)])
    return rows / float(np.sqrt((profile ** 2).sum()))


_PROFILES = np.stack((_rotated(_MAJOR_C), _rotated(_MINOR_C)))


def name(tonic: int, minor: bool) -> str:
    """``"C major"``, ``"A minor"``, and so on."""
    return f"{NOTES[tonic % 12]} {'minor' if minor else 'major'}"


def _index_of(key_name: str) -> int:
    """Where a key sits in a flattened :func:`score` array."""
    tonic, _, quality = key_name.partition(" ")
    return (12 if quality == "minor" else 0) + NOTES.index(tonic)


class KeyEstimator:
    """Accumulates chroma and reports a key when the evidence supports one."""

    __slots__ = (
        "_avg", "_challenger", "_challenger_for", "_heard", "_owed",
        "confidence", "key", "uncertain",
    )

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._avg: np.ndarray | None = None
        self._heard = 0.0
        self._owed = 0.0
        self._challenger: str | None = None
        self._challenger_for = 0.0
        self.key: str | None = None
        self.confidence = 0.0
        self.uncertain = False

    def feed(self, chroma, dt: float) -> None:
        c = np.asarray(chroma, dtype=np.float64)
        if c.size != 12 or not c.any() or not dt > 0.0 or not np.isfinite(c).all():
            return          # a bad reading is skipped, never averaged in: one NaN would poison the key for good

        alpha = 1.0 - float(np.exp(-dt / MEMORY_S))
        if self._avg is None:
            self._avg = c.copy()
        else:
            self._avg += (c - self._avg) * alpha
        self._heard = min(self._heard + dt, MEMORY_S * 4)
        self._owed += dt
        if self._owed >= DECIDE_EVERY_S:
            self._decide(self._owed)
            self._owed = 0.0

    def _decide(self, dt: float = 0.0) -> None:
        if self._avg is None or self._heard < MIN_EVIDENCE_S:
            self.key = None
            self.confidence = 0.0
            self.uncertain = False
            return

        scores = score(deharmonise(self._avg))
        flat = scores.ravel()
        order = np.argsort(flat)[::-1]
        best, second = float(flat[order[0]]), float(flat[order[1]])
        spread = float(flat.std())

        if best < MIN_FIT or spread <= 1e-9:
            self.key = None
            self.confidence = 0.0
            self.uncertain = True
            return

        row, tonic = divmod(int(order[0]), 12)
        winner = name(tonic, minor=bool(row))

        settled = self._heard >= MEMORY_S
        if settled and self.key is not None and winner != self.key:
            held = float(flat[_index_of(self.key)])
            ahead = best > held * (1.0 + SWITCH_MARGIN)
            if winner == self._challenger and ahead:
                self._challenger_for += dt
            else:
                self._challenger = winner if ahead else None
                self._challenger_for = 0.0
            if not ahead or self._challenger_for < SWITCH_HOLD_S:
                best = held
                winner = self.key
            else:
                self._challenger = None
                self._challenger_for = 0.0
        else:
            self._challenger = None
            self._challenger_for = 0.0

        self.key = winner

        fit = float(np.clip((best - MIN_FIT) / FIT_RANGE, 0.0, 1.0))
        lead = float(np.clip((best - second) / spread / 0.6, 0.0, 1.0))
        self.confidence = fit * (0.5 + 0.5 * lead)
        self.uncertain = False
