"""Prove the analyser still publishes exactly what it used to, and time it.

Every optimisation of ``spektr_audio.audio.analysis`` has to be invisible: the
frames a mode draws, the beats it counts and the key it names must come out bit
for bit the same, on real songs, before and after. "Looks the same" is not a
bar worth clearing. This is the bar.

It takes the first 45 seconds of a handful of songs from the real-music library
(``~/spektr-songs/<id>/audio.wav``), replays each one through the real
``Analyser`` offline, with no threads and no wall clock, and writes down every
field of every frame it publishes.

Run it from the repository root::

    # before touching anything, record the baseline
    python tools/analyser_equivalence.py --record C:/tmp/baseline.npz

    # after each change
    python tools/analyser_equivalence.py --compare C:/tmp/baseline.npz

    # milliseconds per hop, median of three runs
    python tools/analyser_equivalence.py --time

``--compare`` re-runs the songs and checks field by field with exact equality
(``np.array_equal`` for arrays, ``==`` for numbers). It prints the first place
the two runs disagree, or ``IDENTICAL: N frames``.

The replay is the one ``tools/realmusic/replay.py`` does, minus the sleeping:
the ring is pushed in fixed blocks and drained after each one, so the analyser
sees the same hops at the same sample offsets whatever the block size, and
``now`` comes from the sample counter rather than from ``time.monotonic``.
Nothing here depends on how fast the machine is, so a recorded baseline stays
valid across runs.
"""

from __future__ import annotations

import argparse
import statistics
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from realmusic import wavio  # noqa: E402

from spektr_audio.audio.analysis import HOP, Analyser  # noqa: E402
from spektr_audio.audio.capture import RingBuffer  # noqa: E402

#: The songs. The RWC classical set for a steady, harmonic signal, the first
#: one of the popular set for drums and a loud mix. Songs the analyser has never
#: seen, and the only kind of signal worth believing an optimisation on.
SONGS = ("rwc-p001", "rwc-p010", "rwc-p020", "rwc-p040", "rwc-r001")

#: How much of each song to replay. Long enough for the key to settle, the
#: tempo to lock and the history buffers to fill; short enough to run in a
#: minute on a laptop.
SECONDS = 45.0

#: Frames the ring is pushed in before each drain. A multiple of HOP, so no
#: hop ever straddles two pushes.
BLOCK = HOP * 16

#: The ring only has to hold a block plus the analyser's long window.
RING = 1 << 20

#: Every field of a Frame, in the order they are written down. Nothing that
#: reaches a mode may be left out: this file is the check that a change moved
#: nothing at all, and a field left off it is a field nobody looked at.
FIELDS = (
    "bands", "bands_l", "bands_r", "wave", "stereo", "chroma",
    "rms", "silent", "confidence",
    "onset_seq", "onset_strength", "flux",
    "accent_seq", "accent_strength", "drums",
    "tempo_bpm", "beat_phase",
    "bar_phase", "beat_in_bar", "bar_confidence",
    "key", "key_confidence", "key_uncertain",
    "seq", "sample",
)

#: ``drums`` is a dict; it is recorded one array per voice.
DRUM_KEYS = ("kick", "snare", "hat")

#: Fields that may be None. Recorded as the value (or -1) plus a "was None" mask.
MAYBE_NONE = ("beat_in_bar", "key")


def columns() -> list[str]:
    """Every recorded column, in a stable order."""
    out: list[str] = []
    for name in FIELDS:
        if name == "drums":
            out.extend(f"drums.{k}" for k in DRUM_KEYS)
        elif name in MAYBE_NONE:
            out.extend((name, f"{name}.none"))
        else:
            out.append(name)
    return out


COLUMNS = columns()


def library() -> Path:
    """Where the real-music song library lives."""
    return Path.home() / "spektr-songs"


def song_path(song: str) -> Path | None:
    """The wav for ``song``, or None when the library does not have it."""
    path = library() / song / "audio.wav"
    return path if path.is_file() else None


def available() -> list[str]:
    """The songs on this machine, in the order the notes list them."""
    return [s for s in SONGS if song_path(s) is not None]


class Recorder:
    """Wraps the analyser's ``_publish`` and keeps a copy of every frame.

    The real publish still runs: it owns the sequence counter, so skipping it
    would renumber every frame and quietly turn the check into a comparison of
    zeroes.
    """

    def __init__(self, publish) -> None:
        self._publish = publish
        self.rows: dict[str, list] = {c: [] for c in COLUMNS}
        self.n = 0

    def __call__(self, frame) -> None:
        self._publish(frame)
        rows = self.rows
        for name in FIELDS:
            value = getattr(frame, name)
            if name == "drums":
                for k in DRUM_KEYS:
                    rows[f"drums.{k}"].append(float(value[k]))
            elif name == "key":
                rows["key"].append("" if value is None else str(value))
                rows["key.none"].append(value is None)
            elif name == "beat_in_bar":
                rows["beat_in_bar"].append(-1 if value is None else int(value))
                rows["beat_in_bar.none"].append(value is None)
            elif name in ("silent", "key_uncertain"):
                rows[name].append(bool(value))
            elif isinstance(value, (int, np.integer)):
                rows[name].append(int(value))
            elif isinstance(value, (float, np.floating)):
                rows[name].append(float(value))
            else:
                rows[name].append(np.asarray(value).copy())
        self.n += 1


def stack(rec: Recorder) -> dict[str, np.ndarray]:
    """One array per column, so a run is a few arrays rather than a few objects."""
    return {
        name: (np.stack(values) if isinstance(values[0], np.ndarray) else np.asarray(values))
        for name, values in rec.rows.items()
        if values
    }


def _chunks(song: str, seconds: float) -> tuple[np.ndarray, int]:
    """The first ``seconds`` of ``song`` and its sample rate."""
    path = song_path(song)
    if path is None:
        raise FileNotFoundError(f"no audio for {song} in {library()}")
    audio, rate = wavio.read(path)
    return audio[: int(seconds * rate)], rate


def replay(song: str, seconds: float = SECONDS) -> Recorder:
    """Push ``seconds`` of ``song`` through a real Analyser, offline.

    The ring is filled a block at a time and drained after each one, the way a
    capture backend would. ``_analyse_hops`` stamps every hop with
    ``sample / rate``, so no wall clock is read and the frames do not depend on
    how fast this machine is.
    """
    audio, rate = _chunks(song, seconds)
    ring = RingBuffer(RING)
    an = Analyser(ring, lambda: rate, clock=lambda: 0.0)
    rec = Recorder(an._publish)
    an._publish = rec

    at, total = 0, audio.shape[0]
    while at < total:
        block = audio[at : at + BLOCK]
        ring.push(block)
        at += block.shape[0]
        an._analyse_hops()
    return rec


def _differs(a: np.ndarray, b: np.ndarray) -> bool:
    if a.shape != b.shape or a.dtype != b.dtype:
        return True
    if a.dtype.kind == "f":
        return not np.array_equal(a, b, equal_nan=True)
    return not np.array_equal(a, b)


def first_difference(want: dict, got: dict) -> str | None:
    """The first recorded column that is not exactly equal, or None."""
    for name in COLUMNS:
        a, b = want.get(name), got.get(name)
        if a is None or b is None:
            if a is not b:
                return f"{name} (only one run has it)"
            continue
        if a.shape != b.shape:
            return f"{name} (shape {a.shape} against {b.shape})"
        if _differs(a, b):
            bad = ~((a == b) | (np.isnan(a) & np.isnan(b))) if a.dtype.kind == "f" else a != b
            first = np.argwhere(bad)[0]
            at = f"element {' '.join(str(int(v)) for v in first[1:])}" if first.size > 1 else \
                f"value {a[first[0]]!r} against {b[first[0]]!r}"
            return f"frame {int(first[0])}  {name}  {at}"
    return None


def compare(songs: list[str], recorded: dict, seconds: float = SECONDS) -> list[str]:
    """Re-run ``songs`` and check them against ``recorded``, column by column."""
    lines: list[str] = []
    for song in songs:
        got = stack(replay(song, seconds))
        bad = first_difference(recorded[song], got)
        if bad is None:
            lines.append(f"  IDENTICAL: {got['seq'].size} frames  {song}")
        else:
            lines.append(f"  DIFFERENT  {song}  {bad}")
    return lines


def time_hops(song: str, seconds: float, runs: int = 3) -> float:
    """Milliseconds of analysis per hop: the median of ``runs`` passes.

    Only the analysis is on the clock. The ring is pushed outside the timed
    region, so this is the number ``_analyse_once`` costs, not the number the
    capture thread costs.
    """
    audio, rate = _chunks(song, seconds)
    per_run: list[float] = []
    hops = audio.shape[0] // HOP
    for _ in range(runs):
        ring = RingBuffer(RING)
        an = Analyser(ring, lambda: rate, clock=lambda: 0.0)
        spent = 0.0
        at, total = 0, audio.shape[0]
        while at < total:
            block = audio[at : at + BLOCK]
            ring.push(block)
            at += block.shape[0]
            t0 = time.perf_counter()
            an._analyse_hops()
            spent += time.perf_counter() - t0
        per_run.append(spent * 1000.0 / hops)
    return statistics.median(per_run)


def _load(path: str) -> dict:
    with np.load(path, allow_pickle=False) as z:
        names = sorted({k.split("|", 1)[0] for k in z.files})
        return {
            song: {k.split("|", 1)[1]: z[k] for k in z.files if k.split("|", 1)[0] == song}
            for song in names
        }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--record", metavar="OUT.npz", help="write the frames of every song")
    parser.add_argument("--compare", metavar="OUT.npz", help="re-run and check against a recording")
    parser.add_argument("--time", action="store_true", help="milliseconds per analysis hop")
    parser.add_argument("--seconds", type=float, default=SECONDS, help="seconds of each song")
    args = parser.parse_args()

    songs = available()
    if not songs:
        print(f"no songs found under {library()}")
        return 2
    print(f"{len(songs)} song(s): {', '.join(songs)}  ({args.seconds:g} s each)")

    status = 0
    if args.record:
        frames = 0
        flat: dict[str, np.ndarray] = {}
        for song in songs:
            data = stack(replay(song, args.seconds))
            frames += int(data["seq"].size)
            flat.update({f"{song}|{k}": v for k, v in data.items()})
        np.savez_compressed(args.record, **flat)
        mb = Path(args.record).stat().st_size / 1e6
        print(f"recorded {frames} frames to {args.record} ({mb:.0f} MB)")

    if args.compare:
        recorded = _load(args.compare)
        missing = [s for s in songs if s not in recorded]
        if missing:
            print(f"  the recording has none of: {', '.join(missing)}")
            return 2
        lines = compare(songs, recorded, args.seconds)
        for line in lines:
            print(line)
        total = sum(int(recorded[s]["seq"].size) for s in songs)
        if any(line.lstrip().startswith("DIFFERENT") for line in lines):
            print(f"NOT IDENTICAL: {total} frames checked")
            status = 1
        else:
            print(f"IDENTICAL: {total} frames across {len(songs)} songs")

    if args.time:
        print("  ms per hop, median of 3 runs")
        for song in songs:
            ms = time_hops(song, args.seconds)
            print(f"    {song}  {ms:7.4f} ms  ({ms * 187.5 / 100.0:5.2f} % of a core at 48 kHz)")

    if not (args.record or args.compare or args.time):
        parser.print_help()
    return status


if __name__ == "__main__":
    raise SystemExit(main())
