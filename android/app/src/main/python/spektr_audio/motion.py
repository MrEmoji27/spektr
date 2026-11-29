"""Frame-rate independent easing."""

from __future__ import annotations

import numpy as np

_MAX_STEP = 1.0 / 90.0

PROFILES = {
    "snappy": dict(attack=0.09, release=0.30, attack_zeta=0.85, release_zeta=1.0),
    "glide": dict(soft=0.13, fall_s=0.55),
}

GLIDE_SPREAD_DECAY = 0.62

GLIDE_TAU = 0.0454          # a big rise, and the follow-through on the way down (cava's, in seconds)
GLIDE_SMALL = 0.08          # a rise this small swells at the profile's soft rate...
GLIDE_BIG = 0.30            # ...and one this big pops at GLIDE_TAU
GLIDE_HOLD_S = 1.0 / 60     # a falling bar holds its peak this long
GLIDE_FALL_RELEASES = 1.8   # with a tempo, over inside this many releases (half beats): 0.9 beat


class Spring:
    """A vector of critically-ish damped springs, or, given ``fall_s``, glide's gravity fall."""

    __slots__ = ("_fall", "_fall_s", "_from", "_g", "_peak", "_soft", "_wa", "_wr", "_za", "_zr",
                 "v", "x")

    def __init__(
        self,
        n: int,
        attack: float = 0.09,
        release: float = 0.30,
        attack_zeta: float = 0.85,
        release_zeta: float = 1.0,
        soft: float = GLIDE_TAU,
        fall_s: float | None = None,
    ):
        self.x = np.zeros(n, dtype=np.float64)
        self.v = np.zeros(n, dtype=np.float64)
        self._wa = 5.0 / max(1e-3, attack)
        self._wr = 5.0 / max(1e-3, release)
        self._za = attack_zeta
        self._zr = release_zeta
        self._soft = soft
        self._fall_s = fall_s
        self._reset_fall()

    def _reset_fall(self) -> None:
        self._g = self.x.copy()             # the level being chased: the target, or the fall
        self._peak = self.x.copy()          # where the fall started
        self._fall = np.zeros_like(self.x)  # seconds falling
        self._from = self.x.copy()          # where the rise started

    def _glide_step(self, target: np.ndarray, dt: float, attack: float | None,
                    release: float | None) -> np.ndarray:
        """Hold, then drop under gravity; rise softly if the rise is small, at once if big."""
        falling = target < self._g
        self._fall = np.where(falling, self._fall + dt, 0.0)
        self._peak = np.where(falling, self._peak, target)
        gone = self._fall_s
        if release is not None:
            gone = min(gone, GLIDE_FALL_RELEASES * release)
        t = np.maximum(self._fall - GLIDE_HOLD_S, 0.0)
        curve = np.maximum(self._peak * (1.0 - (t / gone) ** 2), 0.0)
        self._g = np.where(falling, curve, target)
        rising = self._g > self.x
        # Sized from where this rise began, so a big one stays fast all the way up.
        self._from = np.where(rising, np.minimum(self._from, self.x), self.x)
        big = np.clip((self._g - self._from - GLIDE_SMALL) / (GLIDE_BIG - GLIDE_SMALL), 0.0, 1.0)
        # ``attack`` is given against snappy's: a hit's 0.03 s quickens the rise threefold.
        fast = GLIDE_TAU
        if attack is not None:
            fast *= attack / PROFILES["snappy"]["attack"]
        up = self._soft + (fast - self._soft) * big
        tau = np.where(rising, up, GLIDE_TAU)
        self.x += (self._g - self.x) * (1.0 - np.exp(-dt / tau))
        np.clip(self.x, 0.0, 1.0, out=self.x)
        self.v[:] = 0.0
        return self.x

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
            self._reset_fall()

        remaining = max(0.0, min(dt, 0.25))
        if self._fall_s is not None:
            return self._glide_step(target, remaining, attack, release)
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
        attack: float = 0.09,
        release: float = 0.30,
        attack_zeta: float = 0.85,
        release_zeta: float = 1.0,
        soft: float = GLIDE_TAU,
        fall_s: float | None = None,
    ) -> None:
        """Swap the spring's constants live — how a motion profile is applied."""
        if fall_s is not None and self._fall_s is None:
            self._reset_fall()          # the bars glide on from where they are
        self._soft = soft
        self._fall_s = fall_s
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
