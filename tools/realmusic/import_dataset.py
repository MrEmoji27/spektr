"""Bring a public dataset song into the library.

    python tools/realmusic/import_dataset.py rwc  <audio.wav> <beats.csv> <song-id> [--split holdout]
    python tools/realmusic/import_dataset.py egmd <audio.wav> <file.midi> <song-id> [--split holdout]
    python tools/realmusic/import_dataset.py fmak <audio.wav> <fmak.csv> <track-id> <song-id>

Dataset labels count as reviewed. Audio is copied into the library, which is
outside the repo; it is never committed.
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from realmusic import datasets, library, taps  # noqa: E402

LICENCE = {"rwc": "CC BY-NC 4.0", "egmd": "CC BY 4.0", "fmak": "labels CC BY 4.0; audio per track"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset", choices=("rwc", "egmd", "fmak"))
    ap.add_argument("audio")
    ap.add_argument("labels")
    ap.add_argument("ids", nargs="+", help="song-id, or track-id then song-id for fmak")
    ap.add_argument("--split", choices=("tune", "holdout"), default="tune")
    a = ap.parse_args()
    track = a.ids[0] if a.dataset == "fmak" else None
    song = a.ids[-1]
    d = library.song_dir(song)
    shutil.copyfile(a.audio, d / "audio.wav")
    text = Path(a.labels).read_bytes()
    if a.dataset == "rwc":
        taps.save_reviewed(song, taps.Review(datasets.rwc_beats(text.decode("utf-8"))))
    elif a.dataset == "egmd":
        taps.save_reviewed(song, taps.Review([]))
        library.write_json(d / "labels.json", {"drums": datasets.midi_drums(text)})
    else:
        key = datasets.fmak_keys(text.decode("utf-8")).get(track)
        if key is None:
            sys.exit(f"track {track} is not in {a.labels}")
        taps.save_reviewed(song, taps.Review([]))
        library.write_json(d / "labels.json", {"key": key})
    library.write_json(d / "source.json", {"kind": a.dataset, "file": Path(a.audio).name,
                                           "track": track, "licence": LICENCE[a.dataset]})
    library.set_split(song, a.split)
    print(f"imported {song}")


if __name__ == "__main__":
    main()
