"""Time the lyric modes with words on screen.

    python tools/lyric_speed.py                 # every lyric mode, every song, 190x50
    python tools/lyric_speed.py 400x100 Lyrics  # one size, some modes

``mode_speed`` feeds no words, so a lyric mode there times its "no lyrics" screen. This feeds a
song: lines every 2.5 s, the sweep moving, at 60 frames a second, the same music as
``mode_speed``. Songs: English, Japanese, Hindi (native and Latin), Arabic (native). "native"
hands the mode an overlay list as the terminal does (``Ctx.overlay``, ``overlay_big=False``).

Time is the median of 9 batches of 20 frames, mode build only. Also reports the worst frame
of the run, since a lyric mode pays its costs when a line changes, not every frame.
"""

from __future__ import annotations

import gc
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import spektr_audio.modes as M  # noqa: E402
from spektr_audio import lyrics as L  # noqa: E402
from mode_speed import ctx_for  # noqa: E402

SONGS = {
    "english": ["I've been running through the jungle", "I've been running with the wolves",
                "to get to you, to get to you", "and the night goes on and on",
                "we were young and we were free", "dancing in the light of the moon"],
    "japanese": ["夜に駆ける 君と二人で", "沈むように溶けてゆくように", "二人だけの空が広がる夜に",
                 "さよならだけだった", "その一言で全てが分かった", "日が沈み出した空と君の姿"],
    "hindi": ["तुम ही हो, अब तुम ही हो", "ज़िंदगी अब तुम ही हो", "चैन भी, मेरा दर्द भी",
              "मेरी आशिक़ी अब तुम ही हो", "हम तेरे बिन अब रह नहीं सकते", "तेरे बिना क्या वजूद मेरा"],
    "arabic": ["حبيبي يا نور العين", "يا ساكن خيالي", "عاشق بقالي سنين", "ولا غيرك على بالي",
               "حبيبي حبيبي حبيبي", "يا نور العين"],
}
STEP = 2.5


def view(lines: list[str], t: float) -> L.LyricsView:
    lines = tuple(lines * 4)
    times = tuple(i * STEP for i in range(len(lines)))
    i = min(len(lines) - 1, int(t // STEP))
    return L.LyricsView(
        state="ready", track="Probe - Song", prev=lines[i - 1] if i else "", current=lines[i],
        next=lines[i + 1] if i + 1 < len(lines) else "", progress=(t % STEP) / STEP, synced=True,
        lines=lines, position=t, index=i, times=times, duration=times[-1] + STEP, playing=True,
        exact=True)


def run(name: str, song: str, script: str, w: int, h: int, n: int = 20, batches: int = 9,
        warm: int = 25) -> tuple[float, float]:
    m = next(m for m in M.MODES if m.name == name)
    state: dict = {}
    lines = SONGS[song]
    native = script == "native"

    def ctx(k: int):
        c = ctx_for(k, state, w, h)
        c.lyric = view(lines, k / 60.0)
        c.lyric_script = "native" if native else "original"
        c.overlay = [] if native else None
        c.overlay_big = False
        return c

    k = 0
    for _ in range(warm):
        m.fn(ctx(k))
        k += 1
    gc.collect()
    meds, worst = [], 0.0
    for _ in range(batches):
        took = []
        for _ in range(n):
            c = ctx(k)
            t0 = time.perf_counter()
            m.fn(c)
            took.append(time.perf_counter() - t0)
            k += 1
        meds.append(statistics.median(took))
        worst = max(worst, max(took))
    return statistics.median(meds) * 1000.0, worst * 1000.0


def main(argv: list[str]) -> None:
    size = next((a for a in argv if "x" in a and a.replace("x", "").isdigit()), "190x50")
    w, h = (int(v) for v in size.split("x"))
    names = [a for a in argv if a != size] or sorted(M.LYRIC_MODES)
    cases = [("english", "original"), ("japanese", "original"), ("hindi", "original"),
             ("hindi", "native"), ("arabic", "native")]
    print(f"{w}x{h}  median ms / worst ms")
    print(f"{'mode':20}" + "".join(f"{s[:3]}-{c[:3]:>3}".rjust(14) for s, c in cases))
    for name in names:
        row = [run(name, s, c, w, h) for s, c in cases]
        print(f"{name:20}" + "".join(f"{a:6.2f}/{b:6.1f}".rjust(14) for a, b in row))


if __name__ == "__main__":
    main(sys.argv[1:])
