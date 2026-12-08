"""The user's own font files: .ttf and .otf dropped in the config folder's ``fonts``.

A file is read for three things, straight from its tables: the family name Windows knows it by
(name 1), its weight (OS/2) and whether every letter is one width (post). No font library: a font
file is a table of tables, and these are a few bytes each. A file that does not read is skipped."""
from __future__ import annotations

import struct
import time
from dataclasses import dataclass
from pathlib import Path

PREFIX = "file:"
SUFFIXES = (".ttf", ".otf")
#: Name record platforms, best first: Windows (UTF-16), Unicode (UTF-16), Mac (Roman).
_PLATFORMS = (3, 0, 1)


@dataclass(frozen=True)
class OwnFont:
    path: Path
    family: str
    weight: int
    mono: bool

    @property
    def style(self) -> str:
        """The value a setting holds for this font."""
        return PREFIX + self.family


def folder() -> Path:
    """Where the user puts their fonts."""
    from . import config  # here: config imports fontstyles, which imports this
    return config.config_dir() / "fonts"


def _tables(data: bytes) -> dict:
    if data[:4] not in (b"\x00\x01\x00\x00", b"OTTO", b"true"):
        raise ValueError("not a TrueType or OpenType font")
    count = struct.unpack_from(">H", data, 4)[0]
    out = {}
    for i in range(count):
        tag, _, at, size = struct.unpack_from(">4sIII", data, 12 + 16 * i)
        out[tag] = data[at:at + size]
    return out


def _name(table: bytes, wanted: int) -> str:
    _, count, strings = struct.unpack_from(">HHH", table, 0)
    found = {}
    for i in range(count):
        plat, enc, lang, nid, size, at = struct.unpack_from(">HHHHHH", table, 6 + 12 * i)
        if nid != wanted or plat not in _PLATFORMS:
            continue
        raw = table[strings + at:strings + at + size]
        text = raw.decode("mac_roman" if plat == 1 else "utf-16-be", errors="replace").strip()
        if text:
            # English (US) first on Windows; any language otherwise.
            rank = (_PLATFORMS.index(plat), 0 if plat != 3 or lang == 0x409 else 1)
            found.setdefault(rank, text)
    if not found:
        raise ValueError("no family name")
    return found[min(found)]


def _one_width(t: dict) -> bool:
    """Whether every glyph that takes room takes the same room. Some monospaced fonts (Press Start
    2P) never set the post table's flag."""
    hhea, hmtx = t.get(b"hhea", b""), t.get(b"hmtx", b"")
    if len(hhea) < 36:
        return False
    n = struct.unpack_from(">H", hhea, 34)[0]
    if n == 0 or len(hmtx) < 4 * n:
        return False
    widths = {w for w in struct.unpack_from(f">{n * 2}H", hmtx, 0)[::2] if w}
    return len(widths) == 1


def read(path: Path) -> OwnFont:
    """One file's family, weight and pitch. Raises ValueError when it is not a font we can use."""
    data = Path(path).read_bytes()
    t = _tables(data)
    if b"name" not in t:
        raise ValueError("no name table")
    family = _name(t[b"name"], 1)
    weight = struct.unpack_from(">H", t[b"OS/2"], 4)[0] if len(t.get(b"OS/2", b"")) >= 6 else 400
    flagged = len(t.get(b"post", b"")) >= 16 and struct.unpack_from(">I", t[b"post"], 12)[0] != 0
    mono = flagged or _one_width(t)
    return OwnFont(Path(path), family, int(weight) if 1 <= weight <= 1000 else 400, mono)


_seen: tuple = ((), ())
_looked = [None, -1e9]                 # folder, when
#: How long a look at the folder stands: the style is asked every frame.
STALE_S = 2.0


def scan(fresh: bool = False) -> tuple:
    """The fonts in :func:`folder`, one a family (the weight nearest regular), by name. The folder
    is listed at most every ``STALE_S`` (or now, ``fresh``); files read again only when it changed."""
    global _seen
    where = folder()
    now = time.monotonic()
    if not fresh and _looked[0] == where and now - _looked[1] < STALE_S:
        return _seen[1]
    _looked[:] = [where, now]
    try:
        files = sorted(p for p in where.iterdir() if p.suffix.lower() in SUFFIXES and p.is_file())
        key = (str(where),) + tuple((p.name, p.stat().st_size, p.stat().st_mtime_ns) for p in files)
    except OSError:
        return ()
    if key == _seen[0]:
        return _seen[1]
    best: dict = {}
    for p in files:
        try:
            f = read(p)
        except (OSError, ValueError, struct.error, KeyError):
            continue
        have = best.get(f.family.lower())
        if have is None or abs(f.weight - 400) < abs(have.weight - 400):
            best[f.family.lower()] = f
    fonts = tuple(sorted(best.values(), key=lambda f: f.family.lower()))
    _seen = (key, fonts)
    return fonts


_preview: OwnFont | None = None


def set_preview(font: OwnFont | None) -> None:
    """A font shown for a look before it is kept (googlefonts.py): found by its style like the
    folder's, never listed with them."""
    global _preview
    _preview = font


def preview() -> OwnFont | None:
    return _preview


def find(style: str) -> OwnFont | None:
    """The font a ``file:`` style names: the one previewed, else the folder's, if still there."""
    if not style.startswith(PREFIX):
        return None
    name = style[len(PREFIX):].lower()
    if _preview is not None and _preview.family.lower() == name:
        return _preview
    return next((f for f in scan() if f.family.lower() == name), None)
