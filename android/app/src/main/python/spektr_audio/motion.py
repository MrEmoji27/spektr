"""Frame-rate independent easing."""

from __future__ import annotations

import numpy as np

_MAX_STEP = 1.0 / 90.0

PROFILES = {
    "snappy": dict(attack=0.09, release=0.30, attack_zeta=0.85, release_zeta=1.0),
    "glide": dict(attack=0.24, release=0.75, attack_zeta=0.95, release_zeta=1.05),
}

GLIDE_BLEND_TAU = 0.06

GLIDE_SPREAD_DECAY = 0.62

GLIDE_PUNCH_S = 0.12


class Spring:
    """A vector of critically-ish damped springs."""

    __slots__ = ("_wa", "_wr", "_za", "_zr", "v", "x")

    def __init__(
        self,
        n: int,
        attack: float = 0.09,
        release: float = 0.30,
        attack_zeta: float = 0.85,
        release_zeta: float = 1.0,
    ):
        self.x = np.zeros(n, dtype=np.float64)
        self.v = np.zeros(n, dtype=np.float64)
        self._wa = 5.0 / max(1e-3, attack)
        self._wr = 5.0 / max(1e-3, release)
        self._za = attack_zeta
        self._zr = release_zeta

    def step(self, targets: np.ndarray, dt: float,
             attack: float | None = None,
             attack_zeta: float | None = None,
             release: float | None = None) -> np.ndarray:
        """Advance by ``dt``. ``release``, when given, is a ceiling: the faster of it and the own."""
        wa = self._wa if attack is None else 5.0 / max(1e-3, attack)
        wr = self._wr if release is None else max(self._wr, 5.0 / max(1e-3, release))
        za = self._za if attack_zeta is None else attack_zeta
        target = np.asarray(targets, dtype=np.float64)
        if target.shape != self.x.shape:
            self.x = np.resize(self.x, target.shape)
            self.v = np.resize(self.v, target.shape)

        remaining = max(0.0, min(dt, 0.25))
        x, v = self.x, self.v
        # The same products as (w * w) and (2.0 * z * w), taken once on scalars: identical bits,
        # and three fewer array passes a sub-step. The rest runs in place.
        k1a, k1r = wa * wa, wr * wr
        k2a, k2r = (2.0 * za) * wa, (2.0 * self._zr) * wr
        acc = np.empty_like(x)
        damp = np.empty_like(x)
        while remaining > 1e-9:
            h = remaining if remaining < _MAX_STEP else _MAX_STEP
            remaining -= h

            rising = target > x
            np.subtract(target, x, out=acc)
            acc *= np.where(rising, k1a, k1r)
            np.multiply(np.where(rising, k2a, k2r), v, out=damp)
            acc -= damp
            acc *= h
            v += acc
            np.multiply(v, h, out=damp)
            x += damp

        np.clip(self.x, 0.0, 1.0, out=self.x)
        self.v[(self.x <= 0.0) & (self.v < 0.0)] = 0.0
        self.v[(self.x >= 1.0) & (self.v > 0.0)] = 0.0
        return self.x

    def retune(
        self,
        attack: float,
        release: float,
        attack_zeta: float = 0.85,
        release_zeta: float = 1.0,
    ) -> None:
        """Swap the spring's constants live — how a motion profile is applied."""
        self._wa = 5.0 / max(1e-3, attack)
        self._wr = 5.0 / max(1e-3, release)
        self._za = attack_zeta
        self._zr = release_zeta


class Peaks:
    """Peak markers with hold and fall measured in seconds."""

    __slots__ = ("_fall", "_hold", "_t", "_until", "value")

    def __init__(self, n: int, hold: float = 0.35, fall: float = 0.55):
        self.value = np.zeros(n, dtype=np.float64)
        self._until = np.zeros(n, dtype=np.float64)
        self._hold = hold
        self._fall = fall
        self._t = 0.0

    def step(self, values: np.ndarray, dt: float) -> np.ndarray:
        self._t += dt
        if self.value.shape != values.shape:
            self.value = np.array(values, dtype=np.float64)
            self._until = np.zeros(values.shape, dtype=np.float64)

        hit = values >= self.value
        self.value[hit] = values[hit]
        self._until[hit] = self._t + self._hold

        falling = ~hit & (self._t > self._until)
        self.value[falling] = np.maximum(
            values[falling], self.value[falling] - self._fall * dt
        )
        return self.value


def spread(values: np.ndarray, decay: float = GLIDE_SPREAD_DECAY) -> np.ndarray:
    """Cava's monstercat filter: a hot bar fattens its neighbours."""
    out = np.array(values, dtype=np.float64, copy=True)
    n = out.shape[0]
    for i in range(1, n):
        leaked = out[i - 1] * decay
        if leaked > out[i]:
            out[i] = leaked
    for i in range(n - 2, -1, -1):
        leaked = out[i + 1] * decay
        if leaked > out[i]:
            out[i] = leaked
    return out


class Trace:
    """A dt-correct exponential blend, for the scope trace."""

    __slots__ = ("_tau", "value")

    def __init__(self, tau: float = 0.03):
        self.value: np.ndarray | None = None
        self._tau = tau

    def step(self, fresh: np.ndarray, dt: float) -> np.ndarray:
        fresh = np.asarray(fresh, dtype=np.float64)
        if self.value is None or self.value.shape != fresh.shape:
            self.value = fresh.copy()
            return self.value
        a = 1.0 - np.exp(-max(dt, 1e-6) / self._tau)
        self.value += (fresh - self.value) * a
        return self.value
