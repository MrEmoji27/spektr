"""One song, live: the replay feeds the ring, the real analyser runs on its
own thread, and a reader takes the newest frame once per display tick, the
way the widget does. Every event is stamped with the tick it was first seen
at, mapped onto the recording's clock."""
from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np

from spektr_audio.audio.analysis import Analyser
from spektr_audio.audio.capture import RingBuffer
from spektr_audio.audio.sections import SectionTracker

from .clock import ClockMap
from .replay import ReplaySource

TAIL_S = 1.5
BAR_SURE = 0.4


@dataclass
class Published:
    duration: float
    beats: list = field(default_factory=list)
    bars: list = field(default_factory=list)
    hits: list = field(default_factory=list)
    sections: list = field(default_factory=list)
    final_key: str | None = None


def run_song(audio: np.ndarray, rate: int, block: int = 512, fps: int = 60) -> Published:
    ring = RingBuffer(int(rate * 8))
    an = Analyser(ring, lambda: rate)
    src = ReplaySource(audio, rate, ring, block=block)
    out = Published(duration=src.duration)
    tracker = SectionTracker()
    an.start()
    src.start()
    last = {"seq": -1, "beat": 1.0, "bar": 1.0, "accent": None, "section": None}
    tick = 1.0 / fps
    end_at = None
    try:
        while True:
            now = time.monotonic()
            if src.done and end_at is None:
                end_at = now + TAIL_S
            if end_at is not None and now >= end_at:
                break
            f = an.frame
            if f.seq != last["seq"] and f.sample > src.origin and ring.push_log():
                last["seq"] = f.seq
                clock = ClockMap(ring.push_log(), rate, src.origin)
                t_pub = clock.seconds_at(now)
                t_frame = (f.sample - src.origin) / rate
                if f.tempo_bpm > 0 and f.beat_phase < last["beat"] - 0.5:
                    out.beats.append((t_frame - f.beat_phase * 60.0 / f.tempo_bpm, t_pub))
                if (f.tempo_bpm > 0 and f.bar_confidence >= BAR_SURE
                        and f.bar_phase < last["bar"] - 0.5):
                    out.bars.append((t_frame - f.bar_phase * 240.0 / f.tempo_bpm, t_pub))
                if last["accent"] is not None and f.accent_seq > last["accent"]:
                    out.hits.append((t_frame, t_pub, dict(f.drums)))
                tracker.feed(f.bands, tick)
                label, _ = tracker._read(tick)
                if last["section"] is not None and label != last["section"]:
                    out.sections.append((t_pub, t_pub))
                last.update(beat=f.beat_phase, bar=f.bar_phase,
                            accent=f.accent_seq, section=label)
                if f.key is not None and not f.key_uncertain:
                    out.final_key = f.key
            time.sleep(max(0.0, tick - (time.monotonic() - now)))
    finally:
        an.stop()
    return out
