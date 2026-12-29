"""Spectrum analysis, on its own clock, with cava's band distribution."""

from __future__ import annotations

import dataclasses
import math
import os
import threading
import time
from dataclasses import dataclass, field

import numpy as np

from .capture import RingBuffer

N_BANDS = 32
from . import accent as _accent  # noqa: E402
from . import bars as _bars  # noqa: E402
from . import chroma as _chroma  # noqa: E402
from . import drums as _drums  # noqa: E402
from . import key as _key  # noqa: E402
from .rates import HOP, analyses_per_sec, hop_seconds  # noqa: E402

try:  # numpy 1.x: rfft(a) on the last axis is exactly execute(a, True, True, 1.0)
    from numpy.fft import _pocketfft_internal as _pfi  # type: ignore[attr-defined]
except ImportError:  # numpy 2 has no such module; its rfft is already lean
    _pfi = None


def _rfft_rows(a: np.ndarray) -> np.ndarray:
    """``np.fft.rfft(a, axis=-1)`` for a C-contiguous float64 array, without numpy 1.x's Python wrapper.

    The wrapper (argument checks, axis handling, the norm lookup) cost more than the transform on an
    ARM tablet. The numbers are the same bits either way: it is the same C function."""
    if _pfi is not None:
        return _pfi.execute(a, True, True, 1.0)
    return np.fft.rfft(a, axis=-1)
from .hits import HitReading, Hits  # noqa: E402
from .sections import DROP_KICK_HZ, BassReturn  # noqa: E402
from .tempo import LEAD_S, BeatTracker  # noqa: E402

ANALYSES_PER_SEC = analyses_per_sec()
WAVE_POINTS = 512

TEMPO_MIN_S = 60.0 / 210.0
TEMPO_MAX_S = 1.0
BEAT_LOOKBACK = 4
#: A learned detector hop slower than this, three in a row, and it is switched off.
LEARNED_BUDGET_S = 0.002
#: With the learned detector the tracker runs on this share of its activation and the rest of
#: today's beat strength: the two fail on different songs. 0.3 won on the held-out songs
#: (tools/learnbeat/eval.py --mix 0.3 --raw, 2026-11-28); the learned signal alone locked the
#: off-beat on more of them.
LEARNED_MIX = 0.3
#: How far the learned activation lags a beat (tempo.LEAD_S is the hand-made flux's 20 ms):
#: measured by tools/learnbeat/eval.py (off_ms). The tracker's lead is the mix of the two.
LEARNED_LAG_S = 0.004
LEARNED_LEAD_S = LEARNED_MIX * LEARNED_LAG_S + (1.0 - LEARNED_MIX) * LEAD_S

CHROMA_FOLLOW = 0.08

SAME_HIT_S = 0.07

FORGET_AFTER_S = 1.5

ACCENT_WINDOW_S = 0.023

MAX_HOPS_PER_WAKE = 64

#: How fast the auto-gain climbs while nothing overshoots, per frame at 66 fps (cava's is 0.001:
#: it doubled the gain through a 12 s build, so the drop came in on bars already full).
SENS_RISE = 0.0004
#: The bars' fast envelope (``Analyser._fast_shape``): how much of the 21 ms swing to put back
#: (1 = all of it), its limits, and the floor under quiet mel bands (a share of the mean).
TRANSIENT_DEPTH = 1.0
TRANSIENT_MIN = 0.35
TRANSIENT_MAX = 3.0
TRANSIENT_FLOOR = 0.02

#: The voice profile (a microphone: a podcast, a room). The bars span the voice, not the mix; the
#: gate sits this far over the room's own noise floor, which it learns (falls fast, climbs over
#: ~10 s); no tempo, beat clock or drops are published, as speech has none to give.
VOICE_LOW_HZ = 80.0
VOICE_HIGH_HZ = 6000.0
VOICE_GATE_X = 2.5
VOICE_ROOM_FALL = 0.05
VOICE_ROOM_RISE = 0.0005

LOW_CUT_HZ = 50.0
HIGH_CUT_HZ = 10000.0

BASS_CUT_HZ = 100.0

_PCM_SCALE = 32768.0

_KNEE = 2.0

GATE_RMS = 8e-5


@dataclass
class Frame:
    """One analysis result."""

    seq: int = 0
    sample: int = 0
    bands: np.ndarray = field(default_factory=lambda: np.zeros(N_BANDS))
    bands_l: np.ndarray = field(default_factory=lambda: np.zeros(N_BANDS))
    bands_r: np.ndarray = field(default_factory=lambda: np.zeros(N_BANDS))
    wave: np.ndarray = field(default_factory=lambda: np.zeros(WAVE_POINTS))
    stereo: np.ndarray = field(default_factory=lambda: np.zeros((WAVE_POINTS, 2)))
    rms: float = 0.0
    silent: bool = True
    confidence: float = 0.0

    onset_seq: int = 0
    onset_strength: float = 0.0
    accent_seq: int = 0
    accent_strength: float = 0.0
    flux: float = 0.0
    drums: dict = field(
        default_factory=lambda: {"kick": 0.0, "snare": 0.0, "hat": 0.0}
    )
    chroma: np.ndarray = field(default_factory=lambda: np.zeros(12, dtype=np.float32))
    bar_phase: float = 0.0
    beat_in_bar: int | None = None
    bar_confidence: float = 0.0
    key: str | None = None
    key_confidence: float = 0.0
    key_uncertain: bool = False
    tempo_bpm: float = 0.0
    beat_phase: float = 0.0
    #: Every attack in five bands and every change of sound (audio/hits.py); a snapshot.
    hits: HitReading = field(default_factory=HitReading)
    #: Per bar, how far the last 21 ms stand over the bar's own long window (magnitude ratio,
    #: about 0.35-3): the kick the 85-170 ms windows smear flat. None until the history fills.
    #: React "hits" multiplies the bars by it (react.py); "beat" only on the beat.
    transient: np.ndarray | None = None
    #: Drops heard (audio/sections.py BassReturn): the bass back at full after seconds away.
    drop_seq: int = 0
    drop_strength: float = 0.0

    @property
    def energy(self) -> float:
        return float(self.bands.mean())


def _fft_sizes(rate: int) -> tuple[int, int]:
    """cava's window sizes for a sample rate: (bass, mid+treble)."""
    size = 512
    if 8125 < rate <= 16250:
        size *= 2
    elif 16250 < rate <= 32500:
        size *= 4
    elif 32500 < rate <= 75000:
        size *= 8
    elif 75000 < rate <= 150000:
        size *= 16
    elif 150000 < rate <= 300000:
        size *= 32
    elif rate > 300000:
        size *= 64
    return size * 2, size


class BandPlan:
    """Which FFT bins each bar reads, and what to multiply the sum by."""

    __slots__ = ("bass_bar", "bass_size", "cutoff", "eq", "lower", "mid_size", "rate", "upper")

    def __init__(self, rate: int, bars: int = N_BANDS,
                 low: float = LOW_CUT_HZ, high: float = HIGH_CUT_HZ,
                 bass_cut: float = BASS_CUT_HZ):
        high = min(high, rate / 2 - 1)
        self.rate = rate
        self.bass_size, self.mid_size = _fft_sizes(rate)
        bass_half, mid_half = self.bass_size // 2, self.mid_size // 2

        lower = [0] * (bars + 1)
        upper = [0] * (bars + 1)
        cutoff = [0.0] * (bars + 1)
        rel = [0.0] * (bars + 1)

        frequency_constant = math.log10(low / high) / (1.0 / (bars + 1) - 1.0)
        min_bandwidth = rate / self.bass_size
        bass_bar = 0
        first_bar = True

        for n in range(bars + 1):
            coeff = -frequency_constant + (n + 1) / (bars + 1) * frequency_constant
            cutoff[n] = high * 10.0 ** coeff
            if n > 0 and cutoff[n - 1] >= cutoff[n]:
                cutoff[n] = cutoff[n - 1] + min_bandwidth

            rel[n] = cutoff[n] / (rate / 2)

            if cutoff[n] < bass_cut:
                lower[n] = min(int(rel[n] * bass_half), bass_half)
                bass_bar += 1
                if bass_bar > 1:
                    first_bar = False
            else:
                lower[n] = min(int(math.ceil(rel[n] * mid_half)), mid_half)
                if n == bass_bar:
                    first_bar = True
                    if n > 0:
                        upper[n - 1] = int(rel[n] * bass_half) - 1
                else:
                    first_bar = False

            if n > 0:
                if not first_bar:
                    upper[n - 1] = lower[n] - 1

                    if lower[n] <= lower[n - 1]:
                        half = bass_half if n < bass_bar else mid_half
                        if lower[n - 1] + 1 < half + 1:
                            lower[n] = lower[n - 1] + 1
                            upper[n - 1] = lower[n] - 1
                else:
                    if upper[n - 1] < lower[n - 1]:
                        upper[n - 1] = lower[n - 1] + 1

            half = bass_half if n < bass_bar else mid_half
            rel[n] = lower[n] / half
            cutoff[n] = rel[n] * (rate / 2)

        self.bass_bar = bass_bar
        self.lower = np.array(lower[:bars], dtype=np.int64)
        self.upper = np.array(upper[:bars], dtype=np.int64)
        self.cutoff = np.array(cutoff, dtype=np.float64)

        eq = np.full(bars, 1.0 / 2.0 ** 28)
        eq *= self.cutoff[1:bars + 1] ** 0.85
        sizes = np.where(np.arange(bars) < bass_bar, self.bass_size, self.mid_size)
        eq /= np.log2(sizes)
        eq /= (self.upper - self.lower + 1)
        self.eq = eq

    def describe(self) -> str:
        lines = [f"  {'bar':>3}  {'range':>15}  {'window':>6}  {'bins':>11}  {'width':>5}"]
        for n in range(len(self.lower)):
            window = "bass" if n < self.bass_bar else "mid"
            lines.append(
                f"  {n:>3}  {self.cutoff[n]:>6.0f}-{self.cutoff[n + 1]:<6.0f} Hz  {window:>6}  "
                f"{self.lower[n]:>4}-{self.upper[n]:<4}  {self.upper[n] - self.lower[n] + 1:>5}"
            )
        return "\n".join(lines)


class OnsetDetector:
    """Turns a per-hop spectrum into discrete beats."""

    REFRACTORY_S = 0.05

    PEAK_SPAN = 4

    MIN_HISTORY = 8

    HISTORY_S = 0.76

    GAMMA = 1000.0

    K_MAD = 3.0

    PEAK_FRAC = 0.3

    WHITEN_MIX = 0.35

    WHITEN_FLOOR = 0.8

    RESCUE_BAND = 0.1875

    RESCUE_PEAK_FRAC = 0.15

    RESCUE_SPREAD = 4

    RESCUE_PAST = 3.0

    SUB_SPLITS = (0.125,)

    SPEC_HISTORY_S = 0.7

    REGION_HALF = 2

    REGION_RISE_RATIO = 2.0

    REGION_RISE_MIN = 0.15

    REGION_RISE_RATIO_LO = 1.2

    REGION_RISE_FILL = 0.45

    REGION_SPREAD_MIN = 4

    REGION_RISE_S = 0.040

    REGION_PAST_RATIO = 3.0
    REGION_PAST_LO = 0.20
    REGION_PAST_HI = 0.60

    REGION_PAST_HALF = (6, 4, 1)

    def __init__(self, samplerate: float | None = None) -> None:
        self.hop_rate = analyses_per_sec(samplerate)
        self.hop_step = hop_seconds(samplerate)
        self._peak_decay = 0.996 ** (analyses_per_sec() / self.hop_rate)
        self._tracker = BeatTracker(self.hop_rate, TEMPO_MIN_S, TEMPO_MAX_S)
        #: The learned detector's beat activation for this hop (the analyser sets it before
        #: ``feed``), or None: the tracker then runs on the hand-made signal, as it always did.
        self.learned: float | None = None
        self.seq = 0
        self.strength = 0.0
        self.last_t = 0.0
        self.rise: np.ndarray | None = None
        self.flux = 0.0
        self.low_flux = 0.0
        self.beat_env = 0.0
        self._beat_logs: list = []
        self._beat_peak = 1e-9
        self.tempo_bpm = 0.0
        self.beat_phase = 0.0

        self._level = 0.0
        self._band_avg: np.ndarray | None = None
        self._prev: np.ndarray | None = None
        self._from_silence = False
        self._seed_history = False
        self._hist: np.ndarray | None = None
        self._hi = 0
        self._filled = 0
        self._win: list[tuple[float, np.ndarray]] = []
        self._peak: np.ndarray | None = None
        self._edges: np.ndarray | None = None
        self._widths: np.ndarray | None = None
        self._rescue_idx = 0
        self._last_t = -1e9
        self._span = self.PEAK_SPAN * 2 + 1
        self._spec_hist: list[tuple[float, np.ndarray]] = []
        self._thresh_scratch: dict | None = None

    def feed(self, spectrum: np.ndarray, now: float) -> None:
        """Consume one hop's magnitude spectrum, taken at time ``now``."""
        self._spec_hist.append((now, spectrum.copy()))
        self._beat_strength(spectrum)
        while self._spec_hist and now - self._spec_hist[0][0] > self.SPEC_HISTORY_S:
            self._spec_hist.pop(0)

        total = float(spectrum.sum()) / max(spectrum.size, 1)
        if self._level <= 0.0:
            self._level = max(total, 1e-12)
        else:
            self._level += (total - self._level) * 0.002
        cur = np.log1p(self.GAMMA * spectrum / max(self._level, 1e-12))

        if self._prev is not None and self._prev.shape != cur.shape:
            self._prev = cur
            self.flux = 0.0
            return

        if self._prev is None:
            if not self._from_silence:
                self._prev = cur
                self.flux = 0.0
                return
            self._prev = np.zeros_like(cur)
            self._from_silence = False
            self._seed_history = True

        diff = cur - self._prev
        self._prev = cur
        np.maximum(diff, 0.0, out=diff)
        self.rise = diff

        if self._band_avg is None or self._band_avg.shape != diff.shape:
            self._band_avg = diff.copy()
        if self._edges is None or self._edges[-1] != diff.size:
            self._plan_sub_bands(diff.size)

        flat = float(diff.sum()) / diff.size
        floor = max(flat * self.WHITEN_FLOOR, 1e-6)
        whitened = float((diff / np.maximum(self._band_avg, floor)).sum() / diff.size)

        sub_flat = np.add.reduceat(diff, self._edges[:-1]) / self._widths
        sub_floor = np.maximum(sub_flat * self.WHITEN_FLOOR, 1e-6)
        ratio = diff / np.maximum(self._band_avg,
                                  np.repeat(sub_floor, self._widths))
        sub_whit = np.add.reduceat(ratio, self._edges[:-1]) / self._widths

        self._band_avg += (diff - self._band_avg) * 0.02

        mix = self.WHITEN_MIX
        curve = np.empty(2 + sub_flat.size)
        curve[0] = (1.0 - mix) * flat + mix * whitened
        curve[1:1 + sub_flat.size] = (1.0 - mix) * sub_flat + mix * sub_whit

        band_whit = diff / np.maximum(self._band_avg, 1e-6)
        curve[1 + sub_flat.size] = (1.0 - mix) * diff[self._rescue_idx] \
            + mix * band_whit[self._rescue_idx]
        raw = float(curve[0])

        if self._peak is None or self._peak.shape != curve.shape:
            self._peak = np.full(curve.shape, 1e-9)
        np.maximum(curve, self._peak * self._peak_decay, out=self._peak)
        self.flux = min(1.0, raw / self._peak[0]) if self._peak[0] > 0 else 0.0
        self.low_flux = min(1.0, float(curve[1]) / self._peak[1]) if self._peak[1] > 0 else 0.0

        if self._hist is None or self._hist.shape[1] != curve.size:
            n = max(8, int(self.HISTORY_S * self.hop_rate))
            self._hist = np.zeros((n, curve.size), dtype=np.float64)
            self._hi = 0
            self._filled = 0

        if self._seed_history:
            self._filled = max(self._filled, self.MIN_HISTORY)
            self._hi = self._filled % self._hist.shape[0]
            self._seed_history = False

        if not self._win:
            step = self.hop_step
            self._win = [
                (now - (self.PEAK_SPAN - k) * step, np.zeros(curve.size))
                for k in range(self.PEAK_SPAN)
            ]

        self._win.append((now, curve))
        if len(self._win) > self._span:
            self._win.pop(0)

        if self._filled >= self.MIN_HISTORY and len(self._win) == self._span:
            hist = self._hist[: self._filled]
            n_h, k_h = hist.shape[0], hist.shape[0] // 2
            scratch = self._scratch(curve.size)
            if n_h % 2:
                med = np.partition(hist, k_h, axis=0)[k_h]
            else:
                part = np.partition(hist, (k_h - 1, k_h), axis=0)
                med = scratch["med"]
                np.add(part[k_h - 1], part[k_h], out=med)
                med *= 0.5
            spread = scratch["spread"][:n_h]
            np.subtract(hist, med, out=spread)
            np.abs(spread, out=spread)
            mad = scratch["mad"]
            np.sum(spread, axis=0, out=mad)
            mad /= n_h
            thresh = scratch["thresh"]
            np.multiply(mad, self.K_MAD, out=thresh)
            thresh += med
            np.multiply(scratch["frac"], self._peak, out=scratch["scaled"])
            np.maximum(thresh, scratch["scaled"], out=thresh)

            t_mid, b = self._win[self.PEAK_SPAN]
            win = np.array([v for _, v in self._win])
            left = (win[: self.PEAK_SPAN] < b).all(axis=0)
            right = (win[self.PEAK_SPAN + 1:] <= b).all(axis=0)
            fired = left & right & (b > thresh)
            if (
                fired.any()
                and t_mid - self._last_t >= self.REFRACTORY_S
                and (
                    (fired[:-1].any() and self._region_ok(spectrum, t_mid))
                    or (fired[-1] and self._rescue_ok(spectrum, t_mid))
                )
            ):
                self._last_t = t_mid
                self.last_t = t_mid
                self.seq += 1
                self.strength = float(min(
                    1.0, np.max(b[fired] / np.maximum(self._peak[fired], 1e-12))
                ))

        self._hist[self._hi] = curve
        self._hi = (self._hi + 1) % len(self._hist)
        self._filled = min(self._filled + 1, len(self._hist))

        if self.learned is None:
            self.tempo_bpm, self.beat_phase = self._tracker.feed(self.beat_env, now, self.low_flux)
        else:
            mixed = LEARNED_MIX * self.learned + (1.0 - LEARNED_MIX) * self.beat_env
            self.tempo_bpm, self.beat_phase = self._tracker.feed(mixed, now, self.low_flux)

    def _scratch(self, width: int) -> dict:
        """The small working set the threshold pass needs, kept between hops.

        It is four numbers wide and rebuilt only when the band count changes,
        so the same additions, multiplications and maxima run into memory that
        is already the right size and shape. ``frac`` never changes at all.
        """
        scratch = self._thresh_scratch
        if scratch is not None and scratch["frac"].size == width:
            return scratch
        n = max(8, int(self.HISTORY_S * self.hop_rate))
        frac = np.full(width, self.PEAK_FRAC)
        frac[-1] = self.RESCUE_PEAK_FRAC
        self._thresh_scratch = scratch = {
            "frac": frac,
            "med": np.zeros(width),
            "mad": np.zeros(width),
            "thresh": np.zeros(width),
            "scaled": np.zeros(width),
            "spread": np.empty((n, width)),
        }
        return scratch

    def _beat_strength(self, spectrum: np.ndarray) -> None:
        """The beat tracker's evidence: log energy's rise over the loudest of the last hops."""
        logp = 2.0 * np.log(np.maximum(spectrum, 1e-10))
        logs = self._beat_logs
        if logs and logs[-1].shape != logp.shape:
            logs.clear()
        rise = 0.0
        if len(logs) == BEAT_LOOKBACK:
            rise = float(np.maximum(logp - np.max(logs, axis=0), 0.0).sum()) / logp.size
            logs.pop(0)
        logs.append(logp)
        self._beat_peak = max(rise, self._beat_peak * self._peak_decay)
        self.beat_env = min(1.0, rise / self._beat_peak)

    def _plan_sub_bands(self, n: int) -> None:
        """Cut ``n`` bands into the sub-bands named by SUB_SPLITS."""
        cuts = sorted({int(round(f * n)) for f in self.SUB_SPLITS})
        edges = [0] + [c for c in cuts if 0 < c < n] + [n]
        self._edges = np.array(edges, dtype=np.intp)
        self._widths = np.diff(self._edges)
        self._rescue_idx = int(round(self.RESCUE_BAND * n))
        self._rescue_idx = max(0, min(n - 1, self._rescue_idx))

    def _rescue_ok(self, spectrum: np.ndarray, t_mid: float) -> bool:
        """True when the rescue curve's candidate is a real onset."""
        step = self.hop_step
        hi_t = t_mid - step
        lo_t = t_mid - self.REGION_RISE_S - step
        old = None
        for t, sp in self._spec_hist:
            if lo_t <= t <= hi_t:
                old = sp
        if old is None or old.shape != spectrum.shape:
            return True

        diff = spectrum - old
        b0 = int(np.argmax(diff))
        diff_max = float(diff.max())
        spread = int((diff > 0.5 * max(diff_max, 1e-9)).sum())
        if spread < self.RESCUE_SPREAD:
            return False

        threshold, high_half, low_half = self.REGION_PAST_HALF
        half = high_half if b0 >= threshold else low_half
        lo = max(0, b0 - half)
        hi = min(spectrum.size, b0 + half + 1)
        lo_t = t_mid - self.REGION_PAST_HI - step
        hi_t = t_mid - self.REGION_PAST_LO
        mn = None
        for t, sp in self._spec_hist:
            if lo_t <= t <= hi_t:
                v = float(sp[lo:hi].sum())
                if mn is None or v < mn:
                    mn = v
        if mn is None:
            return True
        return float(spectrum[lo:hi].sum()) > self.RESCUE_PAST * max(mn, 1e-12)

    def _region_ok(self, spectrum: np.ndarray, t_mid: float) -> bool:
        """True when the loudest rising band is a real attack."""
        step = self.hop_step
        hi_t = t_mid - step
        lo_t = t_mid - self.REGION_RISE_S - step
        base = 0.0
        old = None
        for t, sp in self._spec_hist:
            if lo_t <= t <= hi_t:
                old = sp
                if sp.sum() > base:
                    base = float(sp.sum())
        if old is None or old.shape != spectrum.shape:
            return True

        diff = spectrum - old
        b0 = int(np.argmax(diff))
        lo = max(0, b0 - self.REGION_HALF)
        hi = min(spectrum.size, b0 + self.REGION_HALF + 1)
        now_sum = float(spectrum[lo:hi].sum())
        before = float(old[lo:hi].sum())

        def _rise_pass(ratio: float, fill: float) -> bool:
            return (now_sum > ratio * max(before, 1e-12)
                    and now_sum > fill * max(base, 1e-12))

        if _rise_pass(self.REGION_RISE_RATIO, self.REGION_RISE_MIN):
            pass
        else:
            diff_max = float(diff.max())
            spread = int((diff > 0.5 * max(diff_max, 1e-9)).sum())
            if _rise_pass(self.REGION_RISE_RATIO_LO, self.REGION_RISE_FILL) \
                    and spread >= self.REGION_SPREAD_MIN:
                return True
            return False

        threshold, high_half, low_half = self.REGION_PAST_HALF
        half = high_half if b0 >= threshold else low_half
        lo = max(0, b0 - half)
        hi = min(spectrum.size, b0 + half + 1)
        lo_t = t_mid - self.REGION_PAST_HI - step
        hi_t = t_mid - self.REGION_PAST_LO
        mn = None
        for t, sp in self._spec_hist:
            if lo_t <= t <= hi_t:
                v = float(sp[lo:hi].sum())
                if mn is None or v < mn:
                    mn = v
        if mn is None:
            return True
        return float(spectrum[lo:hi].sum()) > self.REGION_PAST_RATIO * max(mn, 1e-12)

    def set_rate(self, samplerate: float | None) -> None:
        """Follow the device: called when capture opens or changes rate."""
        rate = analyses_per_sec(samplerate)
        if rate == self.hop_rate:
            return
        self.hop_rate = rate
        self.hop_step = hop_seconds(samplerate)
        self._peak_decay = 0.996 ** (analyses_per_sec() / rate)
        self._hist = None
        self._win = []
        lead = self._tracker.lead_s
        self._tracker = BeatTracker(rate, TEMPO_MIN_S, TEMPO_MAX_S)
        self._tracker.lead_s = lead

    def reset_continuity(self) -> None:
        """Called when the input goes silent."""
        self._prev = None
        self._from_silence = True
        self._band_avg = None
        self._win.clear()
        self.flux = 0.0
        self.strength = 0.0
        self.beat_phase = 0.0


class Analyser:
    """Overlapped FFT running independently of the render loop."""

    def __init__(self, ring: RingBuffer, samplerate_getter, clock=time.monotonic):
        self._ring = ring
        self._get_sr = samplerate_getter
        self._onset = OnsetDetector(samplerate_getter())
        self._hits: Hits | None = None
        #: The learned beat detector (audio/learned.py), loaded on the first hop from the config
        #: folder; None (today's detector) without a weights file, or after a hop over budget.
        self._learned = None
        self._learned_tried = False
        self._learned_slow = 0
        self._drums = {"kick": 0.0, "snare": 0.0, "hat": 0.0}
        self._bar_track = _bars.BarTracker()
        self._bar_epoch: tuple | None = None
        self._key = _key.KeyEstimator()
        self._drums_seq = 0
        self._drums_t = -1e9
        self._drums_strength = 0.0
        self._accent = _accent.AccentMeter()
        self._accent_seq = 0
        self._accent_strength = 0.0
        self._accent_onset_seq = 0
        self._band_hz: np.ndarray | None = None
        self._chroma: np.ndarray | None = None
        self._chroma_at_onset: np.ndarray | None = None
        self._quiet_since: float | None = None
        self._clock = clock
        self._running = False
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._frame = Frame()
        self._seq = 0
        self._at = 0

        self._plan: BandPlan | None = None
        self._plan_key = ()
        self._bass_win: np.ndarray | None = None
        self._mid_win: np.ndarray | None = None
        self._stereo: np.ndarray | None = None
        self._mono: np.ndarray | None = None
        self._bars = N_BANDS

        self._sens = 1.0
        self._sens_init = True
        self._drop = BassReturn()
        self._tr_hist: np.ndarray | None = None
        self._tr_n = 0
        self._tr_key: tuple = ()
        self._tr: tuple = ()
        self._transient: np.ndarray | None = None

        self._env = 1e-4
        self._target_rms = 0.06
        self._max_gain = 1200.0
        self._gate_abs = GATE_RMS
        #: The voice profile (``VOICE_*``): set by the widget while the capture is on a microphone.
        self.voice = False
        self._room = 0.0
        self._gate_hold_s = 0.30
        self._hold_until = 0.0
        self.sensitivity = 1.0

    def start(self) -> None:
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._running = False

    @property
    def frame(self) -> Frame:
        with self._lock:
            return self._frame

    def nudge_sensitivity(self, factor: float) -> float:
        self.sensitivity = max(0.15, min(8.0, self.sensitivity * factor))
        return self.sensitivity

    def nudge_gate(self, factor: float) -> float:
        return self.set_gate(self._gate_abs * factor)

    def set_gate(self, value: float) -> float:
        self._gate_abs = max(1e-6, min(2e-3, float(value)))
        return self._gate_abs

    @property
    def gate(self) -> float:
        return self._gate_abs

    @property
    def plan(self) -> BandPlan:
        """The band plan for the current sample rate, built on demand."""
        self._ensure_plan(int(self._get_sr() or 48000))
        return self._plan

    def set_bands(self, n: int) -> int:
        """Ask for ``n`` resolved bands."""
        want = max(N_BANDS, min(256, int(n)))
        if want != self._bars:
            self._bars = want
            self._plan = None
        return self._bars

    @property
    def bands(self) -> int:
        return self._bars

    def _ensure_plan(self, sr: int) -> None:
        key = (sr, self._bars, self.voice)
        if self._plan is not None and self._plan_key == key:
            return
        self._plan = (BandPlan(sr, bars=self._bars, low=VOICE_LOW_HZ, high=VOICE_HIGH_HZ)
                      if self.voice else BandPlan(sr, bars=self._bars))
        self._plan_key = key
        # The scale rides in the windows: 32768 is a power of two, so scaling
        # before or after the window rounds to the same float64.
        self._bass_win = np.hanning(self._plan.bass_size) * _PCM_SCALE
        self._mid_win = np.hanning(self._plan.mid_size) * _PCM_SCALE
        self._stereo = np.empty((2, self._plan.bass_size))
        self._mono = np.empty(self._plan.bass_size)
        self._raw = np.empty((2, self._bars))
        self._spec_bass = np.empty((2, self._plan.bass_size // 2 + 1))
        self._spec_mid = np.empty((2, self._plan.mid_size // 2 + 1))
        self._win_bass = np.empty((2, self._plan.bass_size))
        self._win_mid = np.empty((2, self._plan.mid_size))
        cut = self._plan.bass_bar
        self._sums = (
            self._prepare_sums(self._plan.bass_size // 2 + 1,
                               self._plan.lower[:cut], self._plan.upper[:cut]),
            self._prepare_sums(self._plan.mid_size // 2 + 1,
                               self._plan.lower[cut:], self._plan.upper[cut:]),
        )
        edges = np.asarray(self._plan.cutoff[:self._bars + 1], dtype=np.float64)
        self._band_hz = np.sqrt(
            np.maximum(edges[:-1], 1e-9) * np.maximum(edges[1:], 1e-9)
        ).astype(np.float32)
        self._sens = 1.0
        self._sens_init = True

    def _run(self) -> None:
        self._at = 0
        while self._running:
            if self._ring.written - self._at < HOP:
                self._ring.wait(0.05)
                continue
            self._analyse_hops()

    def _analyse_hops(self) -> None:
        """Drain the ring in HOP-sized hops, one analysis per hop."""
        sr = int(self._get_sr() or 48000)
        while True:
            available = self._ring.written - self._at
            if available < HOP:
                return
            hops = available // HOP
            if hops > MAX_HOPS_PER_WAKE:
                self._at += (hops - MAX_HOPS_PER_WAKE) * HOP
                hops = MAX_HOPS_PER_WAKE
            for _ in range(hops):
                self._at += HOP
                try:
                    self._analyse_once(end=self._at, now=self._at / sr)
                except Exception:
                    self._at = self._ring.written
                    return

    @staticmethod
    def _prepare_sums(bins: int, lower: np.ndarray,
                      upper: np.ndarray) -> tuple[np.ndarray, ...]:
        """Everything one window's band sums need, ready to reuse.

        The bin indices depend only on the plan, so they are clipped once
        rather than every hop, and the running total, the two gathers and the
        answer get buffers of their own. The leading column stays zero: it is
        the total before the first bin.

        The total is cut to the last bin any bar reaches, which at 48 kHz is 19
        of the bass window's 4097. A prefix sum of a prefix is that prefix, so
        the sums handed on are the ones a full-length cumsum would have given.
        """
        span = min(bins, int(np.maximum(upper, lower).max()) + 1)
        cum = np.zeros((2, span + 1))
        shape = (2, lower.size)
        # np.intp, not the plan's int64: np.take with out= refuses an int64 index where intp is
        # 32 bits (WebAssembly, 32-bit ARM), and on 64-bit machines intp is int64 anyway.
        return (span, cum, cum[:, 1:], lower.astype(np.intp), np.minimum(upper + 1, span).astype(np.intp),
                np.empty(shape), np.empty(shape), np.empty(shape))

    @staticmethod
    def _band_sums(prepped: tuple[np.ndarray, ...], spec: np.ndarray) -> np.ndarray:
        """Sum the magnitudes in each bar's bin range, inclusive of both ends."""
        span, cum, tail, lower, upper, at_upper, at_lower, out = prepped
        np.cumsum(spec[:, :span], axis=-1, out=tail)
        np.take(cum, upper, axis=-1, out=at_upper)
        np.take(cum, lower, axis=-1, out=at_lower)
        np.subtract(at_upper, at_lower, out=out)
        return out

    def _analyse_once(self, end: int | None = None, now: float | None = None) -> None:
        sr = int(self._get_sr() or 48000)
        self._ensure_plan(sr)
        self._onset.set_rate(sr)
        plan = self._plan

        if end is None:
            end = self._ring.written
            buf = self._ring.window(plan.bass_size, end)
        else:
            buf = self._ring.window(plan.bass_size, end)
        if buf is None:
            return

        np.copyto(self._stereo, buf.T)
        left, right = self._stereo
        mono = self._mono
        np.add(left, right, out=mono)
        mono *= 0.5

        rms = float(np.sqrt((mono * mono).sum() / mono.size)) + 1e-12
        now = self._clock() if now is None else now

        gate = self._gate_abs
        if self.voice:
            room = self._room
            if room <= 0.0 or rms < room:
                self._room = rms if room <= 0.0 else room + (rms - room) * VOICE_ROOM_FALL
            else:
                self._room = room + (rms - room) * VOICE_ROOM_RISE
            gate = max(gate, VOICE_GATE_X * self._room)
        if rms > gate:
            self._hold_until = now + self._gate_hold_s
        if now > self._hold_until:
            quiet = np.zeros(self._bars)
            self._onset.reset_continuity()
            if self._learned is not None:
                self._learned.reset()
            if self._hits is not None:
                self._hits.reset()
            if self._quiet_since is None:
                self._quiet_since = now
            elif now - self._quiet_since > FORGET_AFTER_S:
                self._drums = {"kick": 0.0, "snare": 0.0, "hat": 0.0}
                self._drums_t, self._drums_strength = -1e9, 0.0
                self._chroma = None
                self._chroma_at_onset = None
                self._bar_track.reset()
                self._key.reset()
                self._accent.reset()
                self._drop.reset()
            self._advance_bar(now)
            self._transient = None
            self._tr_n = 0
            self._publish(Frame(
                seq=self._seq + 1, sample=int(end), rms=rms, silent=True,
                bands=quiet, bands_l=quiet, bands_r=quiet,
                hits=self._hits_now(),
                drop_seq=self._drop.seq,
                drop_strength=self._drop.strength,
                onset_seq=self._onset.seq,
                accent_seq=self._accent_seq,
                accent_strength=self._accent_strength,
                drums=self._drums,
                chroma=(
                    np.zeros(12, dtype=np.float32)
                    if self._chroma is None else self._chroma.copy()
                ),
                bar_phase=self._bar_track.phase(now, self._onset._tracker.position),
                beat_in_bar=self._bar_track.beat,
                bar_confidence=self._bar_track.confidence,
                key=self._key.key,
                key_confidence=self._key.confidence,
                key_uncertain=self._key.uncertain,
            ))
            return

        self._quiet_since = None

        knee = min(1.0, max(0.0, (rms / gate - 1.0) / (_KNEE - 1.0)))

        spec_bass = self._spec_bass
        np.multiply(self._stereo, self._bass_win, out=self._win_bass)
        np.abs(_rfft_rows(self._win_bass), out=spec_bass)
        spec_mid = self._spec_mid
        np.multiply(self._stereo[:, -plan.mid_size:], self._mid_win, out=self._win_mid)
        np.abs(_rfft_rows(self._win_mid), out=spec_mid)
        spec_mid_l, spec_mid_r = spec_mid

        cut = plan.bass_bar
        raw = self._raw
        if cut:
            raw[:, :cut] = self._band_sums(self._sums[0], spec_bass)
        raw[:, cut:] = self._band_sums(self._sums[1], spec_mid)
        raw_l, raw_r = raw

        raw_l *= plan.eq
        raw_r *= plan.eq

        hits = self._hits
        if hits is None or hits.rate != sr:
            hits = self._hits = Hits(sr, analyses_per_sec(sr))
        hits.feed(mono, now)
        self._onset.learned = self._learned_step(hits, sr)
        self._onset.feed(raw_l + raw_r, now)
        self._fast_shape(hits, plan, sr, now)
        self._advance_bar(now)
        self._classify_drums()
        self._judge_accent(mono, sr, now)

        scaled_l = raw_l * self._sens
        scaled_r = raw_r * self._sens
        overshoot = bool(scaled_l.max() > 1.0 or scaled_r.max() > 1.0)

        rate = sr / HOP
        framerate_mod = 66.0 / rate
        if overshoot:
            self._sens *= 1.0 - 0.02 * framerate_mod
            self._sens_init = False
        else:
            self._sens *= 1.0 + SENS_RISE * framerate_mod
            if self._sens_init:
                self._sens *= 1.0 + 0.1 * framerate_mod

        trim = self.sensitivity * knee
        bands_l = np.minimum(np.maximum(scaled_l * trim, 0.0), 1.0)
        bands_r = np.minimum(np.maximum(scaled_r * trim, 0.0), 1.0)
        bands = (bands_l + bands_r) * 0.5

        if rms > self._env:
            self._env = rms
        else:
            self._env += (rms - self._env) * 0.02
        gain = self._target_rms / max(self._env, 1e-9)
        gain = max(1.0, min(self._max_gain, gain)) * self.sensitivity

        tail = plan.mid_size
        step = max(1, tail // WAVE_POINTS)
        wave = np.minimum(np.maximum(mono[-tail:][::step][:WAVE_POINTS] * gain, -1.5), 1.5) * knee
        lt = left[-tail:][::step][:WAVE_POINTS]
        stereo = np.empty((lt.size, 2))
        np.minimum(np.maximum(lt * gain, -1.5), 1.5, out=stereo[:, 0])
        np.minimum(np.maximum(right[-tail:][::step][:WAVE_POINTS] * gain, -1.5), 1.5, out=stereo[:, 1])

        self._publish(
            Frame(
                seq=self._seq + 1,
                sample=int(end),
                bands=bands,
                bands_l=bands_l,
                bands_r=bands_r,
                wave=wave,
                stereo=stereo,
                rms=rms,
                silent=False,
                confidence=knee,
                onset_seq=self._onset.seq,
                onset_strength=self._onset.strength,
                accent_seq=self._accent_seq,
                accent_strength=self._accent_strength,
                flux=self._onset.flux,
                tempo_bpm=0.0 if self.voice else self._onset.tempo_bpm,
                beat_phase=0.0 if self.voice else self._onset.beat_phase,
                hits=self._hits_now(),
                transient=self._transient,
                drop_seq=self._drop.seq,
                drop_strength=self._drop.strength,
                drums=self._drums,
                chroma=self._chroma_now(spec_mid_l + spec_mid_r, sr),
                bar_phase=self._bar_track.phase(now, self._onset._tracker.position),
                beat_in_bar=self._bar_track.beat,
                bar_confidence=self._bar_track.confidence,
                key=self._key.key,
                key_confidence=self._key.confidence,
                key_uncertain=self._key.uncertain,
            )
        )

    def _fast_shape(self, hits: Hits, plan: "BandPlan", sr: int, now: float) -> None:
        """The bars' fast envelope and the drop, from the hit detector's 21 ms mel power.

        A bar's long window (8192 samples under ``BASS_CUT_HZ``, 4096 above, at 48 kHz) holds a
        kick for 85-170 ms: on a 156 BPM EDM track the kick band's bar moved 0.1 dB from before a
        beat to after it, against 10 dB in a 21 ms window. Each mel band's power on this hop over
        its power averaged the way the long window sees it (the last bass_size / mid_size samples,
        Hann squared) says how far this moment stands over the smear; mapped onto the bars and
        square-rooted (the bars are magnitudes), it is ``Frame.transient``."""
        power = hits.power
        if power is None:
            return
        hop = sr / hits.hop_rate
        n_b = max(2, int(round(plan.bass_size / hop)))
        n_m = max(2, int(round(plan.mid_size / hop)))
        bars = len(self._band_hz) if self._band_hz is not None else 0
        key = (sr, bars, n_b, n_m, power.shape[0])
        if key != self._tr_key:
            centres = np.asarray(hits.centres, dtype=np.float64)
            logc = np.log(np.maximum(centres, 1.0))
            hz = self._band_hz if self._band_hz is not None else np.zeros(0)
            weights = np.zeros((bars, centres.size))
            for b, f in enumerate(np.log(np.maximum(np.asarray(hz, dtype=np.float64), 1.0))):
                j = int(np.clip(np.searchsorted(logc, f), 1, centres.size - 1))
                a = float(np.clip((f - logc[j - 1]) / (logc[j] - logc[j - 1]), 0.0, 1.0))
                weights[b, j - 1], weights[b, j] = 1.0 - a, a
            wb = np.hanning(n_b + 2)[1:-1] ** 2
            wm = np.hanning(n_m + 2)[1:-1] ** 2
            self._tr = (weights, wb / wb.sum(), wm / wm.sum(), (centres >= DROP_KICK_HZ[0])
                        & (centres <= DROP_KICK_HZ[1]), min(plan.bass_bar, bars))
            self._tr_hist = np.zeros((n_b, centres.size))
            self._tr_n = 0
            self._tr_key = key
        weights, wb, wm, kick, cut = self._tr
        hist = self._tr_hist
        hist[:-1] = hist[1:]
        hist[-1] = power
        self._tr_n += 1
        if not self.voice:
            self._drop.feed(float(power[kick].sum()), float(power.sum()), hop / sr, now)
        if self._tr_n < hist.shape[0] or bars == 0:
            self._transient = None
            return
        long_b = wb @ hist
        long_m = wm @ hist[-wm.size:]
        floor = TRANSIENT_FLOOR * float(long_b.mean()) + 1e-20
        lr_b = np.log((power + floor) / (long_b + floor))
        lr_m = np.log((power + floor) / (long_m + floor))
        out = np.empty(bars)
        out[:cut] = weights[:cut] @ lr_b
        out[cut:] = weights[cut:] @ lr_m
        self._transient = np.clip(np.exp(0.5 * TRANSIENT_DEPTH * out), TRANSIENT_MIN, TRANSIENT_MAX)

    def _learned_step(self, hits: Hits, sr: int) -> float | None:
        """This hop's beat activation from the learned detector, or None (today's detector).
        Three hops in a row over LEARNED_BUDGET_S switch it off for the session: the picture
        matters more than the model."""
        if not self._learned_tried:
            self._learned_tried = True
            if not os.environ.get("SPEKTR_NO_LEARNED"):
                from . import learned
                model = learned.load()
                if model is not None:
                    self._learned = learned.Stream(model, analyses_per_sec(sr))
                    self._onset._tracker.lead_s = LEARNED_LEAD_S
        if self._learned is None or hits.power is None:
            return None
        t0 = time.perf_counter()
        beat, _ = self._learned.step(hits.power)
        if time.perf_counter() - t0 > LEARNED_BUDGET_S:
            self._learned_slow += 1
            if self._learned_slow >= 3:
                self._learned = None
                self._onset._tracker.lead_s = LEAD_S     # back to the hand-made flux's lead
                return None
        else:
            self._learned_slow = 0
        return beat

    def _hits_now(self) -> HitReading:
        """A copy of the hit reading for the frame: the analyser thread keeps changing its own."""
        if self._hits is None:
            return HitReading()
        r = self._hits.reading
        return dataclasses.replace(r, env=r.env.copy(), band_seq=r.band_seq.copy())

    def _advance_bar(self, now: float) -> None:
        tracker = self._onset._tracker
        if (id(tracker), tracker.epoch) != self._bar_epoch:
            self._bar_track.reset()
            self._bar_epoch = (id(tracker), tracker.epoch)
        self._bar_track.advance(now, tracker.position)

    def _classify_drums(self) -> None:
        """Name the hit the detector just found, if it found one."""
        if self._onset.seq == self._drums_seq:
            return
        self._drums_seq = self._onset.seq
        rise, hz = self._onset.rise, self._band_hz
        if rise is None or hz is None or rise.size != hz.size:
            return

        at, strength = self._onset.last_t, self._onset.strength
        if at - self._drums_t < SAME_HIT_S and strength <= self._drums_strength:
            return
        self._drums_t, self._drums_strength = at, strength
        self._drums = _drums.classify(rise, hz)
        period = 60.0 / self._onset.tempo_bpm if self._onset.tempo_bpm > 0 else 0.0
        self._bar_track.feed(
            self._onset.last_t, period, self._drums, self._harmony_move(),
            pos=self._onset._tracker.position_at(self._onset.last_t),
        )

    def _judge_accent(self, mono: np.ndarray, rate: float, now: float) -> None:
        """Feed this hop's energy, and count the onset just found if it is one."""
        n = max(1, int(rate * ACCENT_WINDOW_S))
        tail = mono[-n:]
        self._accent.feed(now, float(np.sqrt((tail * tail).sum() / tail.size)))
        if self._onset.seq == self._accent_onset_seq:
            return
        self._accent_onset_seq = self._onset.seq
        accent = self._accent.judge(self._onset.last_t)
        if accent >= _accent.ACCENT_MIN:
            self._accent_seq += 1
            self._accent_strength = accent

    def _harmony_move(self) -> float:
        """How far the chord moved since the previous onset, 0..1-ish."""
        now = self._chroma
        if now is None:
            self._chroma_at_onset = None
            return 0.0
        was, self._chroma_at_onset = self._chroma_at_onset, now.copy()
        if was is None or was.shape != now.shape:
            return 0.0
        return float(np.abs(now - was).sum() / 12.0)

    def _chroma_now(self, spectrum, rate: float) -> np.ndarray:
        """This frame's pitch classes, eased so they do not flicker."""
        now = _chroma.fold(spectrum, rate)
        self._key.feed(now, hop_seconds(rate))
        if self._chroma is None or self._chroma.shape != now.shape:
            self._chroma = now.astype(np.float32)
        else:
            self._chroma += (now - self._chroma) * CHROMA_FOLLOW
        return self._chroma.copy()

    def _publish(self, frame: Frame) -> None:
        self._seq = frame.seq
        with self._lock:
            self._frame = frame


def resample_bands(bands: np.ndarray, n_out: int) -> np.ndarray:
    """Downsample the internal 32 bands to however many a mode wants to draw."""
    n_in = len(bands)
    if n_out == n_in:
        return bands
    if n_out > n_in:
        x = np.linspace(0.0, n_in - 1, n_out)
        return np.interp(x, np.arange(n_in), bands)
    edges = np.linspace(0, n_in, n_out + 1)
    cum = np.concatenate(([0.0], np.cumsum(bands)))
    idx = edges.astype(np.int32)
    total = cum[idx[1:]] - cum[idx[:-1]]
    width = np.maximum(idx[1:] - idx[:-1], 1)
    return total / width
