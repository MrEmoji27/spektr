"""Which drum it sounded like, from where the spectrum moved."""
from __future__ import annotations

import numpy as np

KICK_HZ = (20.0, 160.0)
SNARE_HZ = (160.0, 1200.0)
HAT_HZ = (3500.0, 16000.0)

BROAD = 0.45

FLOOR = 0.18


def _share(flux: np.ndarray, freqs: np.ndarray, lo: float, hi: float) -> tuple[float, float]:
    """How much of the rise landed in a range, and how much of it it filled."""
    inside = (freqs >= lo) & (freqs < hi)
    if not inside.any():
        return 0.0, 0.0
    total = float(flux.sum())
    if total <= 1e-9:
        return 0.0, 0.0
    part = flux[inside]
    share = float(part.sum()) / total
    lit = float(np.count_nonzero(part > float(flux.max()) * 0.25)) / part.size
    return share, lit


def _near(peak_hz: float, lo: float, hi: float) -> float:
    """How well the loudest band of the rise sits inside a range, 0..1."""
    if peak_hz <= 0.0:
        return 0.0
    if lo <= peak_hz < hi:
        return 1.0
    edge = lo if peak_hz < lo else hi
    return float(0.5 ** abs(np.log2(max(peak_hz, 1e-9) / edge)))


def classify(flux: np.ndarray, freqs: np.ndarray) -> dict[str, float]:
    """Kick, snare and hat likelihoods for one rectified flux frame."""
    f = np.asarray(flux, dtype=np.float32)
    hz = np.asarray(freqs, dtype=np.float32)
    if f.size != hz.size or f.size == 0 or float(f.sum()) <= 1e-9:
        return {"kick": 0.0, "snare": 0.0, "hat": 0.0}

    low, low_lit = _share(f, hz, *KICK_HZ)
    mid, mid_lit = _share(f, hz, *SNARE_HZ)
    high, high_lit = _share(f, hz, *HAT_HZ)
    peak_hz = float(hz[int(np.argmax(f))])

    kick = low * (1.0 - 0.5 * max(0.0, low_lit - BROAD)) * _near(peak_hz, *KICK_HZ)

    hat = high * min(1.0, high_lit / BROAD)

    snare = (
        mid
        * min(1.0, mid_lit / BROAD)
        * (0.4 + 0.6 * min(1.0, high / 0.25))
        * _near(peak_hz, *SNARE_HZ)
    )

    out = {"kick": kick, "snare": snare, "hat": hat}
    return {k: round(float(v), 4) if v >= FLOOR else 0.0 for k, v in out.items()}


NAMED_SHARE = 0.6


def named(likely: dict) -> list[str]:
    """The drums a hit is, strongest first, from :func:`classify`'s answer."""
    top = max((float(v) for v in likely.values()), default=0.0)
    if top <= 0.0:
        return []
    return sorted(
        (k for k, v in likely.items() if float(v) >= top * NAMED_SHARE),
        key=lambda k: -float(likely[k]),
    )


def band_freqs(n: int, low: float = 50.0, high: float = 10000.0) -> np.ndarray:
    """Centre frequency of each of ``n`` log-spaced bands."""
    edges = np.geomspace(low, high, n + 1)
    return np.sqrt(edges[:-1] * edges[1:]).astype(np.float32)
