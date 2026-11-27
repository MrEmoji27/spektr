"""Is the track building, dropping, breaking down, or just running?"""
from __future__ import annotations

import numpy as np

STATES = ("steady", "build", "drop", "breakdown")

FAST_S = 1.2
SLOW_S = 8.0

BUILD_BRIGHT = 0.035

BUILD_LOW = 0.80

DROP_LOW = 1.45

DROP_AFTER_BUILD_S = 2.0

BREAKDOWN_LEVEL = 0.55

HOLD_S = 1.6

DROP_S = 1.5


def _ema(old, new, dt: float, tau: float):
    """Exponential average in seconds, so the analyser's rate cannot change it."""
    if old is None:
        return new
    return old + (new - old) * (1.0 - float(np.exp(-dt / tau)))


def _envelope(old, new, dt: float, tau: float):
    """Rises instantly, falls slowly — a loudness meter, not an average."""
    if old is None or new >= old:
        return new
    return old * float(np.exp(-dt / tau))


def features(bands, bass_bands: int, rms: float | None = None) -> tuple[float, float, float]:
    """``(level, low_share, brightness)`` for one frame."""
    b = np.asarray(bands, dtype=np.float64)
    if b.size == 0:
        return 0.0, 0.0, 0.0
    total = float(b.sum())
    level = float(b.mean()) if rms is None else float(rms)
    if total <= 1e-9:
        return level, 0.0, 0.0
    cut = max(1, min(int(bass_bands), b.size))
    low = float(b[:cut].sum()) / total
    centre = float(np.dot(b, np.arange(b.size)) / total)
    return level, low, centre / max(1, b.size - 1)


class SectionTracker:
    """Reports which of :data:`STATES` the track is in."""

    __slots__ = (
        "_bright_fast", "_bright_slow", "_build_for", "_drop_for", "_held",
        "_level_fast", "_level_slow", "_low_fast", "_low_slow", "_pending",
        "confidence", "state",
    )

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._level_fast = self._level_slow = None
        self._low_fast = self._low_slow = None
        self._bright_fast = self._bright_slow = None
        self._build_for = 0.0
        self._drop_for = 0.0
        self._pending: str = "steady"
        self._held = 0.0
        self.state = "steady"
        self.confidence = 0.0

    def feed(self, bands, dt: float, bass_bands: int = 6,
             rms: float | None = None) -> None:
        if dt <= 0.0:
            return
        b = np.asarray(bands, dtype=np.float64)
        if b.size == 0 or float(b.sum()) <= 1e-9:
            return
        level, low, bright = features(b, bass_bands, rms)

        self._level_fast = _envelope(self._level_fast, level, dt, FAST_S)
        self._level_slow = _envelope(self._level_slow, level, dt, SLOW_S)
        self._low_fast = _ema(self._low_fast, low, dt, FAST_S)
        self._low_slow = _ema(self._low_slow, low, dt, SLOW_S)
        self._bright_fast = _ema(self._bright_fast, bright, dt, FAST_S)
        self._bright_slow = _ema(self._bright_slow, bright, dt, SLOW_S)

        want, strength = self._read(dt)
        if want == self._pending:
            self._held += dt
        else:
            self._pending, self._held = want, 0.0

        if want == "drop" or self._held >= HOLD_S:
            self.state = want
            self.confidence = 0.0 if want == "steady" else strength

    def _read(self, dt: float) -> tuple[str, float]:
        if self._level_slow is None or self._level_slow <= 1e-9:
            return "steady", 0.0

        level_ratio = self._level_fast / max(self._level_slow, 1e-9)
        low_ratio = self._low_fast / max(self._low_slow, 1e-9)
        bright_lift = self._bright_fast - self._bright_slow

        if self._drop_for > 0.0:
            self._drop_for = max(0.0, self._drop_for - dt)
            if self._drop_for > 0.0:
                return "drop", 1.0
        if low_ratio >= DROP_LOW and self._build_for >= DROP_AFTER_BUILD_S:
            self._drop_for = DROP_S
            self._build_for = 0.0
            return "drop", float(np.clip((low_ratio - DROP_LOW) / 0.8 + 0.5, 0.0, 1.0))

        building = bright_lift >= BUILD_BRIGHT and low_ratio <= BUILD_LOW
        if building:
            self._build_for += dt
            near = bright_lift / BUILD_BRIGHT
            return "build", float(np.clip((near - 1.0) / 1.5 + 0.4, 0.0, 1.0))
        self._build_for = max(0.0, self._build_for - dt * 0.5)

        if level_ratio <= BREAKDOWN_LEVEL:
            return "breakdown", float(
                np.clip((BREAKDOWN_LEVEL - level_ratio) / 0.35 + 0.3, 0.0, 1.0)
            )

        return "steady", 0.0


# --- The drop, as the bass coming back (2026-11-25) -------------------------------------------

DROP_KICK_HZ = (35.0, 130.0)  # where a drop's kick and sub live
DROP_FAST_S = 0.06            # the kick band's level, smoothed this much
DROP_LOOK_S = 2.0             # it must have been away for nearly all of this long...
DROP_AWAY_Q = 90.0            # ...its 90th percentile over that span sits low (a kick in it blocks)
DROP_RISE_DB = 9.0            # ...and it comes back at least this far over it
DROP_NEAR_PEAK_DB = 7.0       # to within this of the loudest bass the song has had
DROP_PEAK_FALL_DB_S = 0.08    # that peak forgets this fast (a quieter song takes over in a minute)
DROP_GAP_S = 8.0              # no two drops closer than this
DROP_WARM_S = 6.0             # nothing before this much music has been heard
DROP_SHARE = 0.45             # and the bass is at least this share of all the power: a drop is bass


class BassReturn:
    """A drop: the kick band, absent for seconds, back at full strength.

    Fed the kick band's power each hop, before any gain, so a build the auto-gain lifted cannot
    hide the jump. The section tracker above wants a build first and missed two of the three
    drops in a 156 BPM EDM track; the bass coming back is what a drop is, build or not."""

    __slots__ = (
        "_fast",
        "_heard",
        "_hi",
        "_hist",
        "_n",
        "_peak",
        "_step",
        "_sub",
        "_sub_at",
        "_t_drop",
        "_total",
        "seq",
        "strength",
    )

    def __init__(self) -> None:
        self.seq = 0
        self.strength = 0.0
        self.reset()

    def reset(self) -> None:
        self._fast = None
        self._hist = np.full(int(DROP_LOOK_S / 0.05) + 1, -200.0)
        self._hi = 0
        self._n = 0
        self._peak = -200.0
        self._heard = 0.0
        self._t_drop = -1e9
        self._sub = 0.0
        self._sub_at = 0.0
        self._total = None

    def feed(self, power: float, total: float, dt: float, now: float) -> bool:
        """One hop of the kick band's power and of all the power; True on the hop a drop lands."""
        if dt <= 0.0:
            return False
        a = 1.0 - np.exp(-dt / DROP_FAST_S)
        self._fast = power if self._fast is None else self._fast + (power - self._fast) * a
        self._total = total if self._total is None else self._total + (total - self._total) * a
        db = 10.0 * np.log10(self._fast + 1e-12)
        self._heard += dt
        self._peak = max(db, self._peak - DROP_PEAK_FALL_DB_S * dt)
        # the look-back history, one value per 50 ms, kept from before this moment
        self._sub_at += dt
        fired = False
        if self._n >= self._hist.size // 2 and self._heard >= DROP_WARM_S \
                and now - self._t_drop >= DROP_GAP_S:
            away = float(np.percentile(self._hist[: min(self._n, self._hist.size)], DROP_AWAY_Q))
            rise = db - away
            if (rise >= DROP_RISE_DB and db >= self._peak - DROP_NEAR_PEAK_DB
                    and self._fast >= DROP_SHARE * max(self._total, 1e-12)):
                self.seq += 1
                self.strength = float(np.clip((rise - DROP_RISE_DB) / 9.0 + 0.6, 0.0, 1.0))
                self._t_drop = now
                fired = True
        if self._sub_at >= 0.05:
            self._sub_at -= 0.05
            self._hist[self._hi] = db
            self._hi = (self._hi + 1) % self._hist.size
            self._n += 1
        return fired
