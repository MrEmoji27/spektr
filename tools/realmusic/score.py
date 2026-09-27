"""Replay every labelled song at live speed and score it.

    python tools/realmusic/score.py [--songs a b] [--holdout "reason"]

Holdout songs are left out unless --holdout gives a reason, which is logged.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from realmusic import SCORING_VERSION, library, metrics, taps, wavio  # noqa: E402
from realmusic.run import run_song  # noqa: E402


def selected_songs(holdout: str | None, only=None) -> list[str]:
    split = library.split()
    names = [s for s in library.songs() if not only or s in only]
    if holdout:
        library.ledger(holdout, library.commit())
        return names
    return [s for s in names if split.get(s, "tune") != "holdout"]


def score_song(song_id: str, pub) -> dict:
    d = library.song_dir(song_id)
    review = taps.load_reviewed(song_id)
    labels = library.read_json(d / "labels.json", {})
    beats = taps.reference(review, "beat") if review else []
    bars = taps.reference(review, "bar") if review else []
    sections = taps.reference(review, "section") if review else []

    def timed(events, ref, window):
        if len(ref) == 0:
            return None
        ev = [e for e, *_ in events]
        pb = [p for _, p, *_ in events]
        return {
            "event": metrics.f_measure(ref, ev, window), "publish": metrics.f_measure(ref, pb, window),
            "event_offset": metrics.offsets(ref, ev, window),
            "publish_offset": metrics.offsets(ref, pb, window),
        }

    sec_pub = [p for _, p in pub.sections]
    return {
        "beats": timed(pub.beats, beats, metrics.BEAT_WINDOW),
        "hits_vs_beats": metrics.f_measure(beats, [p for _, p, _ in pub.hits], metrics.BEAT_WINDOW)
        if len(beats) else None,
        "bars": timed(pub.bars, bars, metrics.BEAT_WINDOW),
        "sections": None if len(sections) == 0 else {
            "strict": metrics.boundaries(sections, sec_pub, metrics.SECTION_STRICT, pub.duration),
            "loose": metrics.boundaries(sections, sec_pub, metrics.SECTION_LOOSE, pub.duration),
        },
        "drums": metrics.drum_scores(labels["drums"], [(p, lk) for _, p, lk in pub.hits])
        if "drums" in labels else None,
        "key": metrics.key_exact(labels["key"], pub.final_key) if "key" in labels else None,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--songs", nargs="*")
    ap.add_argument("--holdout", metavar="REASON")
    a = ap.parse_args(argv)
    names = selected_songs(a.holdout, a.songs)
    if not names:
        print("nothing to score: no labelled songs in", library.root())
        return 0
    import spektr_audio
    split = library.split()
    report = {
        "scoring_version": SCORING_VERSION, "spektr": spektr_audio.__version__, "commit": library.commit(),
        "date": time.strftime("%Y-%m-%d %H:%M:%S"),
        "split_hash": library.file_hash(library.root() / library.SPLIT), "songs": {},
    }
    for name in names:
        d = library.song_dir(name)
        cap = library.read_json(d / "capture.json", {})
        audio, rate = wavio.read(d / "audio.wav")
        print(f"{name}: replaying {audio.shape[0] / rate:.0f} s at live speed")
        pub = run_song(audio, rate, block=int(cap.get("block") or 512))
        report["songs"][name] = {
            "split": split.get(name, "tune"), "capture": cap,
            "labels_hash": library.file_hash(d / "taps.reviewed.json"),
            "dataset_labels_hash": library.file_hash(d / "labels.json"),
            "scores": score_song(name, pub),
        }
        beats = report["songs"][name]["scores"]["beats"]
        if beats:
            print(f"   beats F {beats['publish']['f']:.2f} (published), "
                  f"median offset {beats['publish_offset']['median_signed']}")
    out = library.root() / f"report-{time.strftime('%Y%m%d-%H%M%S')}-{report['commit']}.json"
    library.write_json(out, report)
    print("report:", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
