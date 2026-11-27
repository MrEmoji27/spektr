"""Hits: every attack in the sound, in five bands, and every change in what it sounds like."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

#: (name, low Hz, high Hz): what lives there.
GROUPS = (
    ("low", 30.0, 150.0),
    ("bass", 150.0, 500.0),
    ("mid", 500.0, 2500.0),
    ("high", 2500.0, 7000.0),
    ("air", 7000.0, 16000.0),
)
NAMES = tuple(g[0] for g in GROUPS)
N_MEL = 40
WINDOW_S = 0.021      # the analysis window: short, so a sixteenth is sharp
LAG_S = 0.0107        # the rise is taken against the frame this long ago (2 hops at 48 kHz)
# ...against the loudest of each mel band and its two neighbours (SuperFlux): a pitch moving by one band is not a rise, a new note is.
RAISE_S = 0.025       # a band fires on its way up; its light follows the rise this long after
HISTORY_S = 0.5       # each band's threshold comes from this much of its own past
K_DEV = 1.4           # threshold: median + K_DEV * mean deviation...
PEAK_FRAC = 0.12      # ...and at least this share of the band's own recent loudest rise
PEAK_HOLD_S = 2.0     # that loudest rise halves over about this long
#: One band does not fire twice closer than this, low to air. A kick's pitch falls from ~160 to
#: ~50 Hz in its first 50 ms and a 303 slide glides for ~60 ms: both read as a new rise in the next
#: band over, so the slow bands wait longer. Kicks never come faster than ~90 ms; a sixteenth at
#: 140 BPM is 107 ms. Hats roll in 32nds, so the top bands wait less.
REFRACTORY_S = (0.090, 0.075, 0.070, 0.050, 0.045)
MERGE_S = 0.040       # bands firing this close together are one hit (bands answer 10-30 ms apart)
DECAY_S = (0.16, 0.12, 0.10, 0.08, 0.06)   # how fast each band's light dies, low to air
CHANGE_FAST_S = 0.5   # the arrangement now...
CHANGE_SLOW_S = 4.0   # ...against the last few seconds
CHANGE_GAP_S = 2.0    # one change in two seconds at most
CHANGE_MIN = 0.33     # a change: this far apart, on average over the bands' level and hit rate
CHANGE_REARM = 0.17   # and it fires again only after settling below this


@dataclass
class HitReading:
    """What the hit detector says after one hop."""

    seq: int = 0
    strength: float = 0.0
    last_groups: tuple = ()
    env: np.ndarray = field(default_factory=lambda: np.zeros(len(GROUPS), dtype=np.float32))
    band_seq: np.ndarray = field(default_factory=lambda: np.zeros(len(GROUPS), dtype=np.int64))
    change_seq: int = 0
    change: float = 0.0
    tone: float = 0.0
    motion: float = 0.0
    density: float = 0.0

    def group(self, name: str) -> float:
        """One band's light, 0..1: 1 on its hit, dying away."""
        return float(self.env[NAMES.index(name)])


def _mel(f):
    return 2595.0 * np.log10(1.0 + f / 700.0)


def _mel_bank(rate: float, n_fft: int) -> tuple[np.ndarray, np.ndarray]:
    """Triangular mel filters from 30 Hz to 16 kHz (or Nyquist), and each one's centre in Hz."""
    top = min(16000.0, 0.48 * rate)
    pts = np.linspace(_mel(30.0), _mel(top), N_MEL + 2)
    hz = 700.0 * (10 ** (pts / 2595.0) - 1.0)
    bins = np.fft.rfftfreq(n_fft, 1.0 / rate)
    bank = np.zeros((N_MEL, bins.size), dtype=np.float64)
    for i in range(N_MEL):
        lo, mid, hi = hz[i], hz[i + 1], hz[i + 2]
        up = (bins - lo) / max(mid - lo, 1e-9)
        down = (hi - bins) / max(hi - mid, 1e-9)
        bank[i] = np.clip(np.minimum(up, down), 0.0, None)
        if not bank[i].any():
            bank[i, int(np.argmin(np.abs(bins - mid)))] = 1.0
    return bank, hz[1:-1]


class Hits:
    """Feed it the newest mono samples once a hop; read ``reading``."""

    def __init__(self, rate: float, hop_rate: float) -> None:
        self.rate = float(rate)
        self.hop_rate = float(hop_rate)
        n_g = len(GROUPS)
        self.n_fft = 1 << int(np.ceil(np.log2(max(256.0, WINDOW_S * self.rate))))
        self._win = np.hanning(self.n_fft).astype(np.float64)
        self._bank, centres = _mel_bank(self.rate, self.n_fft)
        #: Each mel band's centre in Hz, and its power on the last hop (21 ms window): the
        #: analyser's fast envelope for the display bands (analysis.py ``_transient``).
        self.centres = centres
        self.power: np.ndarray | None = None
        self._group = np.zeros((n_g, N_MEL))
        for g, (_, lo, hi) in enumerate(GROUPS):
            inside = (centres >= lo) & (centres < hi)
            if inside.any():
                self._group[g, inside] = 1.0 / inside.sum()
        self._mel_pos = np.linspace(0.0, 1.0, N_MEL)
        n_hist = max(17, int(HISTORY_S * hop_rate)) | 1
        self._hist = np.zeros((n_hist, n_g))
        self._hi = 0
        self._filled = 0
        self._lag = max(1, int(round(LAG_S * hop_rate)))
        self._past: list[np.ndarray] = []
        self._recent = [np.zeros(n_g) for _ in range(2)]
        self._ready = np.ones(n_g, dtype=bool)   # a band may fire: its last rise has turned down
        self._peak = np.full(n_g, 1e-6)
        self._peak_decay = 0.5 ** (1.0 / (PEAK_HOLD_S * hop_rate))
        self._decay = np.exp(-1.0 / (np.asarray(DECAY_S) * hop_rate))
        self._refractory = np.asarray(REFRACTORY_S)
        self._level = 0.0
        self._t_band = np.full(n_g, -1e9)
        self._t_hit = -1e9
        self._hit_times: list[float] = []
        dt = 1.0 / self.hop_rate
        self._dt = dt
        self._a_tone = 1.0 - np.exp(-dt / 0.05)
        self._a_motion = 1.0 - np.exp(-dt / 0.15)
        self._a_fast = 1.0 - np.exp(-dt / CHANGE_FAST_S)
        self._a_slow = 1.0 - np.exp(-dt / CHANGE_SLOW_S)
        self._fast: np.ndarray | None = None
        self._slow: np.ndarray | None = None
        self._heard_s = 0.0
        self._seen_seq = np.zeros(n_g, dtype=np.int64)
        self._armed = True
        self.novelty = 0.0
        self._t_change = -1e9
        self._tone = 0.0
        self.reading = HitReading()

    def reset(self) -> None:
        """After silence: forget the frame to rise against, keep what was learned."""
        self._past.clear()
        for row in self._recent:
            row[:] = 0.0
        self._ready[:] = True
        self._fast = None

    def feed(self, mono: np.ndarray, now: float) -> None:
        r = self.reading
        x = mono[-self.n_fft:]
        if x.size < self.n_fft:
            return
        spec = np.abs(np.fft.rfft(x * self._win))
        mel = self._bank @ (spec * spec)
        self.power = mel
        total = float(mel.sum()) / N_MEL
        self._level = total if self._level <= 0.0 else self._level + (total - self._level) * 0.002
        logm = np.log1p(mel * (1000.0 / max(self._level, 1e-12)))

        self._past.append(logm)
        if len(self._past) > self._lag + 1:
            self._past.pop(0)
        r.env *= self._decay
        self._tone_and_change(logm, mel, now)
        if len(self._past) <= self._lag:
            return
        old = self._past[0]
        ref = old.copy()
        np.maximum(ref[1:], old[:-1], out=ref[1:])
        np.maximum(ref[:-1], old[1:], out=ref[:-1])
        rise = logm - ref
        np.maximum(rise, 0.0, out=rise)
        flux = self._group @ rise

        recent = self._recent
        recent.pop(0)
        recent.append(flux)
        np.maximum(flux, self._peak * self._peak_decay, out=self._peak)

        if self._filled >= 16:
            # Fire on the way up: the first hop a rising band clears its threshold, not a hop after
            # its peak. Waiting for the peak cost ~12 ms on a kick (fired at +18 ms, one 60 fps
            # frame too late; the flux is past half its peak at +7). One fire per peak: a band
            # re-arms once its rise turns down. The strength grows to the peak's while it climbs.
            new, prev = recent[-1], recent[-2]
            self._ready |= new < prev
            climbing = ~self._ready & (now - self._t_band <= RAISE_S) & (new > prev)
            if climbing.any():
                self._raise(climbing, new / np.maximum(self._peak, 1e-9))
            maybe = (self._ready & (new > 1e-4) & (new > prev)
                     & (now - self._t_band >= self._refractory))
            if maybe.any():
                hist = self._hist[: self._filled]
                n = hist.shape[0]
                med = np.partition(hist, n // 2, axis=0)[n // 2]
                dev = np.abs(hist - med).sum(axis=0) * (1.0 / n)
                thresh = np.maximum(med + K_DEV * dev, PEAK_FRAC * self._peak)
                fired = maybe & (new > thresh)
                if fired.any():
                    self._ready &= ~fired
                    self._fire(fired, new / np.maximum(self._peak, 1e-9), now)
        self._hist[self._hi] = flux
        self._hi = (self._hi + 1) % len(self._hist)
        self._filled = min(self._filled + 1, len(self._hist))

    def _fire(self, fired: np.ndarray, size: np.ndarray, t: float) -> None:
        r = self.reading
        self._t_band[fired] = t
        strength = np.clip(size, 0.0, 1.0)
        r.env[fired] = np.maximum(r.env[fired], 0.35 + 0.65 * strength[fired])
        r.band_seq[fired] += 1
        groups = tuple(NAMES[i] for i in np.flatnonzero(fired))
        s = float(strength[fired].max())
        if t - self._t_hit <= MERGE_S:
            r.last_groups = tuple(dict.fromkeys(r.last_groups + groups))
            r.strength = max(r.strength, s)
            return
        self._t_hit = t
        r.seq += 1
        r.strength = s
        r.last_groups = groups
        self._hit_times.append(t)
        while self._hit_times and t - self._hit_times[0] > 2.0:
            self._hit_times.pop(0)
        r.density = len(self._hit_times) / 2.0

    def _raise(self, climbing: np.ndarray, size: np.ndarray) -> None:
        """A band that fired on its way up is still climbing: its light and the hit's strength
        follow it up to the peak. Same hit, same seq."""
        r = self.reading
        strength = np.clip(size, 0.0, 1.0)
        r.env[climbing] = np.maximum(r.env[climbing], 0.35 + 0.65 * strength[climbing])
        r.strength = max(r.strength, float(strength[climbing].max()))

    def _tone_and_change(self, logm: np.ndarray, mel: np.ndarray, now: float) -> None:
        r = self.reading
        w = float(logm.sum())
        tone = float(logm @ self._mel_pos) / w if w > 1e-9 else self._tone
        moved = abs(tone - self._tone) / self._dt
        self._tone += (tone - self._tone) * self._a_tone
        r.tone = min(1.0, max(0.0, (self._tone - 0.2) / 0.5))
        r.motion += (min(1.0, moved / 2.0) - r.motion) * self._a_motion

        level = np.log10(self._group @ mel * (1.0 / max(self._level, 1e-12)) + 1e-6)
        np.clip(level, -4.0, 2.0, out=level)
        rate = (r.band_seq - self._seen_seq) * (self.hop_rate / 8.0)
        self._seen_seq[:] = r.band_seq
        feat = np.concatenate((level, rate))
        if self._fast is None:
            self._fast, self._slow = feat.copy(), feat.copy()
            self._heard_s = 0.0
            return
        self._heard_s += self._dt
        self._fast += (feat - self._fast) * self._a_fast
        a_slow = self._a_slow if self._heard_s >= CHANGE_SLOW_S else \
            1.0 - np.exp(-self._dt / self._heard_s)
        self._slow += (feat - self._slow) * a_slow
        if self._heard_s < CHANGE_GAP_S:
            self.novelty = 0.0
            return
        nov = float(np.abs(self._fast - self._slow).sum()) / feat.size
        self.novelty = nov
        if nov < CHANGE_REARM:
            self._armed = True
        if self._armed and nov > CHANGE_MIN and now - self._t_change >= CHANGE_GAP_S:
            self._armed = False
            self._t_change = now
            r.change_seq += 1
            r.change = min(1.0, nov / (3.0 * CHANGE_MIN))
