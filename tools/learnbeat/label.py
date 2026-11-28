"""Label every song with Beat This! (beats, downbeats): the teacher. Runs in a venv with beat_this.

usage: python tools/learnbeat/label.py [--jobs N]
Writes $SPEKTR_LEARN/labels/<id>.json. Skips songs already labelled.
"""
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from songs import LEARN, songs  # noqa: E402

_F2B = None


def one(item):
    global _F2B
    sid, wav, _ = item
    out = os.path.join(LEARN, "labels", sid + ".json")
    if os.path.exists(out):
        return sid, "cached"
    if _F2B is None:
        from beat_this.inference import File2Beats
        _F2B = File2Beats(checkpoint_path="final0", device="cpu", dbn=False)
    beats, downs = _F2B(wav)
    with open(out, "w") as f:
        json.dump({"teacher": "beat_this final0", "beats": [round(float(b), 4) for b in beats],
                   "downbeats": [round(float(b), 4) for b in downs]}, f)
    return sid, len(beats)


if __name__ == "__main__":
    os.makedirs(os.path.join(LEARN, "labels"), exist_ok=True)
    jobs = int(sys.argv[sys.argv.index("--jobs") + 1]) if "--jobs" in sys.argv else 3
    with ProcessPoolExecutor(jobs) as ex:
        for sid, n in ex.map(one, songs()):
            print(sid, n, flush=True)
