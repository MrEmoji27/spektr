"""Drive spektr's own Analyser over every song, hop by hop, and keep what the learned detector
sees: the hit detector's 40 mel bands per hop (audio/hits.py ``Hits.power``), plus what today's
beat tracker is fed (strength, low) for the baseline. Songs are resampled to 48 kHz first, so every
song has the same hop (256 samples, 187.5 a second), the rate the model is trained at.

usage: python tools/learnbeat/features.py [--jobs N]
Writes $SPEKTR_LEARN/feat/<id>.npz: t, logmel (float16 natural log of the band power + 1e-10,
hops x 40; raw power overflows float16), strength, low. Skips done songs.
"""
import os
import sys
import wave
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
from songs import LEARN, songs  # noqa: E402

RATE = 48000
# The baseline is today's detector: never let installed weights (the config folder) mix in.
os.environ["SPEKTR_NO_LEARNED"] = "1"


def read(path):
    import numpy as np
    from scipy.signal import resample_poly
    with wave.open(path, "rb") as r:
        rate, ch, n, width = r.getframerate(), r.getnchannels(), r.getnframes(), r.getsampwidth()
        raw = r.readframes(n)
    if width != 2:
        raise ValueError(f"{path}: {8 * width}-bit, want 16")
    x = np.frombuffer(raw, "<i2").astype(np.float32).reshape(-1, ch) / 32768.0
    if ch == 1:
        x = np.repeat(x, 2, axis=1)
    x = x[:, :2]
    if rate != RATE:
        from math import gcd
        g = gcd(RATE, rate)
        x = resample_poly(x, RATE // g, rate // g, axis=0).astype(np.float32)
    return np.ascontiguousarray(x)


def one(item):
    sid, wav, _ = item
    out = os.path.join(LEARN, "feat", sid + ".npz")
    if os.path.exists(out):
        return sid, "cached"
    sys.path.insert(0, os.path.join(REPO, "tests"))
    sys.path.insert(0, REPO)
    import numpy as np
    import reactivity as R

    from spektr_audio.audio import hits as H
    from spektr_audio.audio import tempo

    mel, track = {}, {}
    real_hits, real_feed = H.Hits.feed, tempo.BeatTracker.feed

    def hits_feed(self, mono, now):
        real_hits(self, mono, now)
        p = getattr(self, "power", None)
        if p is not None:
            mel[now] = np.asarray(p, dtype=np.float32).copy()

    def feed(self, strength, now, low=0.0):
        track[now] = (strength, low)
        return real_feed(self, strength, now, low)

    H.Hits.feed, tempo.BeatTracker.feed = hits_feed, feed
    try:
        R.published_frames(read(wav), RATE)
    finally:
        H.Hits.feed, tempo.BeatTracker.feed = real_hits, real_feed
    ts = sorted(set(mel) & set(track))
    np.savez(out, t=np.array(ts),
             logmel=np.log(np.array([mel[t] for t in ts], dtype=np.float64) + 1e-10).astype(np.float16),
             strength=np.array([track[t][0] for t in ts], dtype=np.float32),
             low=np.array([track[t][1] for t in ts], dtype=np.float32))
    return sid, len(ts)


if __name__ == "__main__":
    os.makedirs(os.path.join(LEARN, "feat"), exist_ok=True)
    jobs = int(sys.argv[sys.argv.index("--jobs") + 1]) if "--jobs" in sys.argv else 4
    with ProcessPoolExecutor(jobs) as ex:
        for sid, n in ex.map(one, songs()):
            print(sid, n, flush=True)
