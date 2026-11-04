"""Make a mode faster without changing what it draws.

    python tools/mode_speed.py record MODE [MODE ...]     # before the change: keep its pictures
    python tools/mode_speed.py check  MODE [MODE ...]     # after: time it, compare the pictures
    python tools/mode_speed.py time   MODE [MODE ...]     # just the time

Every run feeds a mode the same 240 frames of music: a spectrum that moves, a beat twice a
second with an onset on it, a waveform. The same frames every time, so two runs compare.

``record`` keeps every eighth frame's arrays in build/mode_speed/<mode>.npz. ``check`` renders
again and reports, against that record:

- ``codes``: the share of cells whose character changed;
- ``colour``: the share whose colour index moved by more than one step of the ramp.

A speed change that only rounds differently moves a fraction of a percent. Anything over 1% is a
different picture: look at it before keeping it. The mode goldens (``tests/test_golden_modes.py``)
still have the last word.

Time is the median of 9 batches of 20 frames, at 400x100, mode build only (not the writer). Run
nothing else at the same time; this laptop's power states move a number 30% between runs.
"""

from __future__ import annotations

import gc
import statistics
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import spektr_audio.modes as M  # noqa: E402
from spektr_audio.analysis import N_BANDS  # noqa: E402
from spektr_audio.modes import Ctx  # noqa: E402
from spektr_audio.palette import BUILTIN, Palette  # noqa: E402

W, H = 400, 100
FRAMES = 240
KEEP_EVERY = 8
OUT = ROOT / "build" / "mode_speed"
PAL = Palette(BUILTIN["ruby"])


def ctx_for(k: int, state: dict, w: int = W, h: int = H) -> Ctx:
    """Frame ``k`` of the fixed music: the same numbers on every run."""
    t = k / 60.0
    rng = np.random.default_rng(1000 + k)
    beat = (t * 2.0) % 1.0
    phase = np.linspace(0.0, 3.0, N_BANDS)
    hit = 1.0 if beat < 0.12 else 0.35
    bands = np.clip(np.abs(np.sin(phase + t * 2.0)) * 0.8 * hit + rng.random(N_BANDS) * 0.1, 0.0, 1.0)
    wave = np.sin(np.linspace(0.0, 40.0, 512) + t * 10.0) * 0.7 * hit
    stereo = np.stack((wave, np.roll(wave, 7)), axis=1)
    onset = 1 if k % 30 == 0 else 0
    return Ctx(
        w=w, h=h, bands=bands, peaks=np.clip(bands * 1.05, 0, 1), bands_l=bands * 0.9, bands_r=bands,
        wave=wave, stereo=stereo, frame=k, t=t, dt=1 / 60, energy=float(bands.mean()), silent=False,
        palette=PAL, state=state, onset_seq=k // 30, onsets=onset, onset_strength=0.8, flux=0.3,
        tempo_bpm=120.0, beat_phase=beat,
    )


def _mode(name: str):
    for m in M.MODES:
        if m.name == name:
            return m
    raise SystemExit(f"no mode named {name!r}")


def _arrays(out) -> list[np.ndarray]:
    return [np.asarray(a) for a in out if a is not None]


def pictures(name: str) -> dict[str, np.ndarray]:
    m, state, kept = _mode(name), {}, {}
    for k in range(FRAMES):
        out = m.fn(ctx_for(k, state))
        if k % KEEP_EVERY == 0:
            for i, a in enumerate(_arrays(out)):
                kept[f"f{k}_{i}"] = a.copy()
    return kept


def time_ms(name: str, n: int = 20, batches: int = 9, warm: int = 25) -> float:
    m, state = _mode(name), {}
    k = 0
    for _ in range(warm):
        m.fn(ctx_for(k, state))
        k += 1
    gc.collect()
    meds = []
    for _ in range(batches):
        took = []
        for _ in range(n):
            c = ctx_for(k, state)
            t0 = time.perf_counter()
            m.fn(c)
            took.append(time.perf_counter() - t0)
            k += 1
        meds.append(statistics.median(took))
    return statistics.median(meds) * 1000.0


def compare(name: str) -> tuple[float, float]:
    path = OUT / f"{_safe(name)}.npz"
    if not path.exists():
        raise SystemExit(f"{path} missing: run `record {name}` before the change")
    old = np.load(path)
    new = pictures(name)
    cells = changed = moved = colour_cells = 0
    for key in old.files:
        a, b = old[key], new.get(key)
        if b is None or a.shape != b.shape:
            return 1.0, 1.0
        if key.endswith("_0"):
            cells += a.size
            changed += int((a != b).sum())
        else:
            colour_cells += a.size
            moved += int((np.abs(a.astype(np.int64) - b.astype(np.int64)) > 1).sum())
    return changed / max(1, cells), moved / max(1, colour_cells)


def _safe(name: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in name)


def main() -> None:
    if len(sys.argv) < 3 or sys.argv[1] not in ("record", "check", "time"):
        raise SystemExit(__doc__)
    cmd, names = sys.argv[1], sys.argv[2:]
    OUT.mkdir(parents=True, exist_ok=True)
    for name in names:
        if cmd == "record":
            np.savez_compressed(OUT / f"{_safe(name)}.npz", **pictures(name))
            (OUT / f"{_safe(name)}.ms").write_text(f"{time_ms(name):.3f}")
            print(f"{name:28s} recorded, {float((OUT / f'{_safe(name)}.ms').read_text()):.2f} ms")
        elif cmd == "check":
            codes, colour = compare(name)
            ms = time_ms(name)
            was = OUT / f"{_safe(name)}.ms"
            before = float(was.read_text()) if was.exists() else float("nan")
            flag = "  <-- LOOK" if codes > 0.01 or colour > 0.01 else ""
            print(f"{name:28s} {before:6.2f} -> {ms:6.2f} ms ({ms / before - 1:+.0%})   "
                  f"codes {codes:.3%}  colour {colour:.3%}{flag}")
        else:
            print(f"{name:28s} {time_ms(name):6.2f} ms")


if __name__ == "__main__":
    main()
