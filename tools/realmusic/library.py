"""The song library: a folder outside the repo, one subfolder per song."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

SPLIT = "split.json"
LEDGER = "holdout-ledger.jsonl"


def root() -> Path:
    path = Path(os.environ.get("SPEKTR_SONGS") or Path.home() / "spektr-songs")
    path.mkdir(parents=True, exist_ok=True)
    return path


def song_dir(song_id: str) -> Path:
    path = root() / song_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def songs() -> list[str]:
    return sorted(p.name for p in root().iterdir()
                  if p.is_dir() and (p / "audio.wav").exists())


def read_json(path: Path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write_json(path: Path, obj) -> None:
    """Write via a temp file and a replace, so a crash never leaves half a file."""
    path = Path(path)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def append_jsonl(path: Path, obj) -> None:
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(obj) + "\n")


def read_jsonl(path: Path) -> list[dict]:
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    return [json.loads(line) for line in lines if line.strip()]


def split() -> dict[str, str]:
    return read_json(root() / SPLIT, {}).get("songs", {})


def set_split(song_id: str, part: str) -> None:
    assert part in ("tune", "holdout")
    data = read_json(root() / SPLIT, {"songs": {}, "frozen": False})
    data.setdefault("songs", {})[song_id] = part
    write_json(root() / SPLIT, data)


def ledger(reason: str, commit: str) -> None:
    append_jsonl(root() / LEDGER, {
        "when": time.strftime("%Y-%m-%d %H:%M:%S"), "reason": reason, "commit": commit})


def file_hash(path: Path) -> str | None:
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]
    except OSError:
        return None


def commit() -> str:
    """spektr's current commit, short, for reports and capture notes."""
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True,
                              text=True, cwd=Path(__file__).parent).stdout.strip() or "unknown"
    except OSError:
        return "unknown"
