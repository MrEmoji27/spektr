"""Named sets of modes, saved next to config.json."""

from __future__ import annotations

import json
from pathlib import Path

from . import palette


def _path(config_dir: Path | None = None) -> Path:
    root = config_dir if config_dir is not None else palette.config_dir()
    return root / "loadouts.json"


def load(config_dir: Path | None = None) -> dict[str, list[str]]:
    """Read the loadouts file, dropping anything malformed rather than failing."""
    try:
        raw = json.loads(_path(config_dir).read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return {}
        out: dict[str, list[str]] = {}
        for name, names in raw.items():
            if not (isinstance(name, str) and name):
                continue
            if not isinstance(names, (list, tuple)):
                continue
            seen: set[str] = set()
            clean = [
                n for n in names
                if isinstance(n, str) and n and not (n in seen or seen.add(n))
            ]
            if clean:
                out[name] = clean
        return out
    except Exception:
        return {}


def save(loadouts: dict[str, list[str]], config_dir: Path | None = None) -> None:
    try:
        path = _path(config_dir)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(loadouts, indent=2), encoding="utf-8")
    except Exception:
        pass
