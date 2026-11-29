"""Tempo and beat phase from the onset-strength envelope: autocorrelation plus a comb-locked clock."""
from __future__ import annotations

import math

import numpy as np

ENV_S = 8.0
MIN_S = 2.0
UPDATE_S = 0.25
PRIOR_BPM = 150.0
PRIOR_OCTAVES = 0.9
SWITCH_RATIO = 1.15
# Phase: a long comb (8 s, slow decay) measures it steadily, so the clock can follow it closely.
# Swept on 117 hand-tapped songs, 2026-11-26 (was 0.3 / 4.0 / 0.8): beats lit 0.77 -> 0.81.
PHASE_GAIN = 0.7
# A correction of near half a beat is usually a few bars of loud off-beats, not a clock that was
# wrong: past PHASE_JUMP of a beat the comb must ask PHASE_HOLD updates in a row (4 s) first.
# Swept on 75 hand-tapped songs, 2026-11-29, checked on 40 more and 56 playlist songs.
PHASE_JUMP = 0.4
PHASE_HOLD = 16
COMB_S = 8.0
COMB_DECAY = 0.9
LOCK_MIN = 0.11
ACQUIRE_MIN = 0.15
LOSE_AFTER = 3
LEAD_S = 0.02
QUIET_LEVEL = 0.25
QUIET_BEATS = 2.0
LOW_WEIGHT = 0.0
SUB_WEIGHT = 0.25       # the score adds this much of the autocorrelation at half the lag: a beat
                        # has its eighths under it, a dotted-eighth lag (4:3) has nothing there
# Octave: a beat has a pulse under it. Half a real beat's period is still a pulse (its eighths);
# half a doubled reading's period is the sixteenths of a slower song, which most songs barely play.
SUB_FAST_BPM = 140.0    # only a pulse this fast is a halving candidate...
SUB_SLOW_BPM = 70.0     # ...and only when its half is at least this
SUB_ON = 0.1            # autocorrelation at half the period under this: count the slow beat
SUB_OFF = 0.2           # and back to the fast one over this
SUB_AVG_S = 2.0         # that autocorrelation is averaged over this long
ALT_MIN = 1.25          # and every other fast pulse must stand this much taller, or which one is
                        # the beat is a coin toss: the fast pulse at least lights every beat
ALT_KEEP = 1.1          # (once slow, it stays slow down to this)
ALT_CAP = 3.0           # (one silent gap must not count as a hundredfold)
WEAK_EVEN = 0.3         # and the shorter ones must be a steady pulse (the weaker of each pair at
                        # least this share of the other): kick-snare-rest-snare stands taller on
                        # its snares, but its 1 and 3 are a kick and a rest, not eighths


class BeatTracker:
    """Feed one onset-strength value a hop; read ``tempo_bpm`` and ``beat_phase``."""

    def __init__(self, hop_rate: float, min_s: float = 1.0 / 3.0, max_s: float = 1.0) -> None:
        self.hop_rate = float(hop_rate)
        self.min_s, self.max_s = min_s, max_s
        #: Added to the published phase: how far the evidence lags the beat. The hand-made flux
        #: peaks about 20 ms after a hit (LEAD_S); the learned detector's activation less.
        self.lead_s = LEAD_S
        self._size = int(ENV_S * self.hop_rate)
        # Twice the ring, written at both ends of every lap, so the last n
        # values are always one contiguous slice. np.roll copied the whole
        # 1500-sample envelope twice a hop to move one number.
        self._env = np.zeros(2 * self._size)
        self._low = np.zeros_like(self._env)
        self._at = 0
        self._n = 0
        self._since = 0.0
        self._last_now: float | None = None
        self.period = 0.0
        self.phase = 0.0
        self.confidence = 0.0
        self._weak = 0
        self._quiet = 0.0
        self.epoch = 0
        self._sub = 1.0
        self._alt = 1.0
        self._slow = False
        self._asked = 0         # updates in a row that wanted a jump past PHASE_JUMP

    @property
    def tempo_bpm(self) -> float:
        return 60.0 / self.period if self._playing() else 0.0

    @property
    def beat_phase(self) -> float:
        return (self.phase + self.lead_s / self.period) % 1.0 if self._playing() else 0.0

    @property
    def position(self) -> float | None:
        return self.phase + self.lead_s / self.period if self._playing() else None

    def position_at(self, t: float) -> float | None:
        pos = self.position
        if pos is None or self._last_now is None:
            return None
        return pos - (self._last_now - t) / self.period

    def _playing(self) -> bool:
        return self.period > 0.0 and self._quiet < QUIET_BEATS * self.period

    def reset(self) -> None:
        self.__init__(self.hop_rate, self.min_s, self.max_s)

    def _window(self, ring: np.ndarray) -> np.ndarray:
        """The ``_n`` values written so far, oldest first."""
        end = self._at + self._size
        return ring[end - self._n : end]

    def feed(self, strength: float, now: float, low: float = 0.0) -> tuple[float, float]:
        dt = 0.0 if self._last_now is None else max(0.0, now - self._last_now)
        self._last_now = now
        self._quiet = 0.0 if strength >= QUIET_LEVEL else self._quiet + dt
        at = self._at
        self._env[at] = strength
        self._env[at + self._size] = strength
        self._low[at] = low
        self._low[at + self._size] = low
        at += 1
        self._at = 0 if at == self._size else at
        self._n = min(self._n + 1, self._size)
        if self.period > 0.0:
            self.phase += dt / self.period
        self._since += dt
        if self._since >= UPDATE_S and self._n >= MIN_S * self.hop_rate:
            self._since = 0.0
            self._update()
        return self.tempo_bpm, self.beat_phase

    def _update(self) -> None:
        env = self._window(self._env)
        x = env - env.mean()
        n = x.size
        size = 1 << (2 * n - 1).bit_length()
        spec = np.fft.rfft(x, size)
        ac = np.fft.irfft(spec * np.conj(spec), size)[:n]
        if ac[0] <= 1e-12:
            self._lose()
            return
        ac /= ac[0]
        lo = max(2, int(self.min_s * self.hop_rate))
        hi = min(n // 2 - 1, int(math.ceil(self.max_s * self.hop_rate)))
        if hi <= lo:
            return
        lags = np.arange(lo, hi + 1)
        bpm = 60.0 * self.hop_rate / lags
        prior = np.exp(-0.5 * (np.log2(bpm / PRIOR_BPM) / PRIOR_OCTAVES) ** 2)
        score = (ac[lags] + 0.5 * ac[np.minimum(2 * lags, n - 1)]
                 + SUB_WEIGHT * ac[lags // 2]) * prior
        best = int(np.argmax(score))
        lag = float(lags[best])
        if 0 < best < lags.size - 1:
            a, b, c = score[best - 1], score[best], score[best + 1]
            den = a - 2 * b + c
            if den < 0:
                lag += 0.5 * (a - c) / den
        conf = float(ac[int(round(lag))])
        self.confidence = conf
        if conf < (LOCK_MIN if self.period > 0.0 else ACQUIRE_MIN):
            self._lose()
            return
        self._weak = 0
        flipped = self._octave(lag, ac)
        if self._slow:
            lag *= 2.0
        new = lag / self.hop_rate
        if self.period <= 0.0:
            self.period = new
            self.phase = self._measure(self._phase_env(), lag)
            self.epoch += 1
            self._asked = 0
            return
        before = self.period
        cur = self.period * self.hop_rate
        if abs(new - self.period) <= 0.05 * self.period:
            self.period = 0.7 * self.period + 0.3 * new
        elif flipped:
            self.period = new
            self.phase = self._measure(self._phase_env(), lag)
            self._asked = 0
            return
        else:
            i = int(round(cur)) - lo
            held = score[i] if 0 <= i < score.size else 0.0
            if score[best] > SWITCH_RATIO * held:
                self.period = new
        measured = self._measure(self._phase_env(), self.period * self.hop_rate)
        err = (measured - self.phase + 0.5) % 1.0 - 0.5
        # a new tempo takes its phase as it comes; a held one resists a half-beat jump
        if abs(self.period - before) <= 0.05 * before and abs(err) > PHASE_JUMP:
            self._asked += 1
            if self._asked < PHASE_HOLD:
                return
        self._asked = 0
        self.phase += PHASE_GAIN * err

    def _octave(self, lag: float, ac: np.ndarray) -> bool:
        """Choose between the pulse at ``lag`` and half its tempo; True when the choice flipped.

        Slow when, averaged over ``SUB_AVG_S``: there is no pulse under it (the autocorrelation at
        half of ``lag``), every other pulse stands taller (``ALT_MIN``), and the shorter ones are
        a steady train (``WEAK_EVEN``)."""
        bpm = 60.0 * self.hop_rate / lag
        was = self._slow
        if bpm < SUB_FAST_BPM or bpm / 2.0 < SUB_SLOW_BPM or 2.0 * lag > ac.size - 1:
            self._slow, self._sub, self._alt = False, 1.0, 1.0
            return was
        k = 1.0 - math.exp(-UPDATE_S / SUB_AVG_S)
        sub = float(np.interp(0.5 * lag, np.arange(ac.size), ac))
        self._sub += (sub - self._sub) * k
        env = self._phase_env()
        sums = self._comb(env, 2.0 * lag)
        top = int(np.argmax(sums))
        other = int(round(top + lag))
        near = lambda a, at: float(np.take(a, np.arange(at - 2, at + 3), mode="wrap").max())
        alt = min(ALT_CAP, near(sums, top) / max(near(sums, other), 1e-6))
        bar = self._comb(env, 4.0 * lag)
        a, b = near(bar, other), near(bar, int(round(top + 3.0 * lag)))
        if min(a, b) < WEAK_EVEN * max(a, b):
            alt = 1.0
        self._alt += (alt - self._alt) * k
        self._slow = (self._sub < (SUB_OFF if was else SUB_ON)
                      and self._alt > (ALT_KEEP if was else ALT_MIN))
        return was != self._slow

    def _phase_env(self) -> np.ndarray:
        return self._window(self._env) + LOW_WEIGHT * self._window(self._low)

    def _comb(self, env: np.ndarray, lag: float) -> np.ndarray:
        """For each offset within one period, the envelope there and every period before it."""
        n = env.size
        beats = max(1, int(COMB_S * self.hop_rate / lag))
        offsets = np.arange(int(lag))
        idx = (n - 1 - offsets[:, None] - np.arange(beats)[None, :] * lag).round().astype(int)
        weights = COMB_DECAY ** np.arange(beats)
        return np.where(idx >= 0, env[np.clip(idx, 0, n - 1)], 0.0) @ weights

    def _measure(self, env: np.ndarray, lag: float) -> float:
        return float(np.argmax(self._comb(env, lag))) / lag

    def _lose(self) -> None:
        self._asked = 0
        self._weak += 1
        if self._weak >= LOSE_AFTER:
            self.period = 0.0
            self.phase = 0.0
