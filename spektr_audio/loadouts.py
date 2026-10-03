"""Named sets of modes, saved next to config.json."""

from __future__ import annotations

from pathlib import Path

from . import config, palette


def _path(config_dir: Path | None = None) -> Path:
    root = config_dir if config_dir is not None else palette.config_dir()
    return root / "loadouts.json"


def load(config_dir: Path | None = None) -> dict[str, list[str]]:
    """Read the loadouts file, dropping anything malformed rather than failing."""
    try:
        raw = config.read_json(_path(config_dir))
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
        if config.read_json(path) == config.UNREADABLE:
            config.keep_unreadable(path)
        config.write_json(path, loadouts)
    except Exception:
        pass
