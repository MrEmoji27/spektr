"""The learned beat detector's song list: id, audio path, group (personal build, never shipped).

Groups: "rwc-p", "rwc-r" and "edm" from ~/spektr-songs (hand taps too), "pl" from the decoded
playlist (tools/learnbeat/decode.py). SPEKTR_LEARN is the data folder (default ~/spektr-learn).
"""
import os

LEARN = os.environ.get("SPEKTR_LEARN") or os.path.expanduser("~/spektr-learn")
SONGS = os.environ.get("SPEKTR_SONGS") or os.path.expanduser("~/spektr-songs")


def _lines(name):
    """The lines of a file in the data folder, split on tabs (personal data stays out of the repo)."""
    path = os.path.join(LEARN, name)
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [line.strip().split(chr(9)) for line in f if line.strip()]


#: The same recording under two ids (same.tsv: id, the id it equals): one split group, so a song
#: is never both trained and tested.
SAME = {row[0]: row[1] for row in _lines("same.tsv") if len(row) > 1}


def songs() -> list[tuple[str, str, str]]:
    out = []
    for name in sorted(os.listdir(SONGS)):
        wav = os.path.join(SONGS, name, "audio.wav")
        if os.path.isfile(wav):
            group = "rwc-p" if name.startswith("rwc-p") else "rwc-r" if name.startswith("rwc-r") else "edm"
            out.append((name, wav, group))
    audio = os.path.join(LEARN, "audio")
    if os.path.isdir(audio):
        for f in sorted(os.listdir(audio)):
            if f.endswith(".wav"):
                out.append((f[:-4], os.path.join(audio, f), "pl"))
    return out


def split_key(sid: str) -> str:
    return SAME.get(sid, sid)


#: Held out by name (hold.txt, one id a line): the songs that started this.
HOLD = {row[0] for row in _lines("hold.txt")}


def is_holdout(sid: str) -> bool:
    """One song in five (one in four of the playlist, the user's own mix), fixed by a hash of its
    id (crc32: the same on every machine), plus HOLD."""
    import zlib
    key = split_key(sid)
    if key in HOLD:
        return True
    return zlib.crc32(key.encode()) % (4 if key.startswith("pl") else 5) == 0
