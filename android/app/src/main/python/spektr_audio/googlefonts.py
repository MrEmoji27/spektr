"""Free fonts from Google Fonts, fetched when the user picks one (Shift+F, "get more fonts").

The list is ``data/google_fonts.tsv`` (tools/build_google_fonts.py): 2,041 families, each OFL,
Apache 2.0 or the Ubuntu Font Licence, so free to use. spektr ships none of them. The file comes
from Google's public font service, the one web pages use: ask its CSS for the family, it names a
.ttf on fonts.gstatic.com, fetch that. Google sees the font's name and this machine's address,
nothing else, and only when the user moves onto a font in that list.

A font under the cursor goes to ``fonts-preview`` first, beside the fonts folder: the lyrics
show it at once (ownfonts.set_preview) and nothing is kept. Enter moves it into the fonts folder,
where it is one of the user's own fonts from then on, offline. Esc, or moving on, drops it.
``downloaded.txt`` in the fonts folder lists what came from here, so remove is offered for those
and never for a file the user put there themselves.
"""
from __future__ import annotations

import gzip
import io
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from . import ownfonts

CSS = "https://fonts.googleapis.com/css2?family="
#: An old browser's name: the CSS then gives plain .ttf files, not .woff2 (GDI loads only the first).
AGENT = "Mozilla/4.0"
FILES_HOST = "fonts.gstatic.com"
TIMEOUT_S = 15
MAX_BYTES = 30_000_000
RECORD = "downloaded.txt"


class FetchError(Exception):
    """Why a font did not come: short, for a notice."""


@dataclass(frozen=True)
class Family:
    name: str
    category: str
    licence: str
    scripts: tuple

    @property
    def mono(self) -> bool:
        return self.category == "monospace"


_families: tuple | None = None


def families() -> tuple:
    """Every family offered, by name. Read once."""
    global _families
    if _families is None:
        path = Path(__file__).with_name("data") / "google_fonts.tsv"
        rows = []
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line or line.startswith("#"):
                continue
            f = line.split("\t")
            if len(f) >= 4:
                rows.append(Family(f[0], f[1], f[2], tuple(s for s in f[3].split(",") if s)))
        _families = tuple(rows)
    return _families


def preview_folder() -> Path:
    return ownfonts.folder().parent / "fonts-preview"


def file_name(name: str) -> str:
    """The file a family is kept in: its name, safe letters only."""
    return re.sub(r"[^A-Za-z0-9 _-]", "_", name) + ".ttf"


def _get(url: str, limit: int) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:   # noqa: S310 (https only, below)
        data = r.read(limit + 1)
        if r.headers.get("Content-Encoding") == "gzip":
            with gzip.GzipFile(fileobj=io.BytesIO(data)) as packed:
                data = packed.read(limit + 1)     # a small answer can unpack to anything
    if len(data) > limit:
        raise FetchError("the file is too big")
    return data


def font_url(css: str) -> str:
    """The first upright .ttf the CSS names, on Google's font host; else FetchError."""
    for block in re.findall(r"@font-face\s*{([^}]*)}", css):
        if re.search(r"font-style:\s*italic", block):
            continue
        m = re.search(r"url\((https://[^)\s]+\.ttf)\)", block)
        if m and urllib.parse.urlsplit(m.group(1)).hostname == FILES_HOST:
            return m.group(1)
    raise FetchError("Google has no file for it")


def fetch(name: str, where: Path) -> Path:
    """Download ``name`` at its regular weight into ``where``. The file is checked to be a font
    before it gets its name: a cut download never shows up as one."""
    try:
        css = _get(CSS + urllib.parse.quote_plus(name), 200_000).decode("utf-8", "replace")
        data = _get(font_url(css), MAX_BYTES)
    except FetchError:
        raise
    except urllib.error.HTTPError as exc:
        raise FetchError("Google Fonts has no font by that name" if exc.code in (400, 404)
                         else f"Google Fonts said {exc.code}") from exc
    except Exception as exc:   # noqa: BLE001 (any network failure is one answer to the user)
        raise FetchError("no connection to Google Fonts") from exc
    where.mkdir(parents=True, exist_ok=True)
    dest = where / file_name(name)
    part = dest.with_suffix(".part")
    part.write_bytes(data)
    try:
        ownfonts.read(part)
    except Exception as exc:   # noqa: BLE001
        part.unlink(missing_ok=True)
        raise FetchError("the file is not a font") from exc
    part.replace(dest)
    return dest


# ── what came from here ──────────────────────────────────────────────────────

def _record() -> Path:
    return ownfonts.folder() / RECORD


def downloaded() -> set:
    """File names in the fonts folder that came from Google Fonts through spektr."""
    try:
        return {n for n in _record().read_text(encoding="utf-8").splitlines() if n}
    except OSError:
        return set()


def _write_record(names: set) -> None:
    _record().write_text("".join(n + "\n" for n in sorted(names)), encoding="utf-8")


def is_downloaded(font: ownfonts.OwnFont) -> bool:
    return font.path.name in downloaded() and font.path.parent == ownfonts.folder()


def keep(name: str, previewed: Path | None) -> ownfonts.OwnFont:
    """Put ``name`` in the fonts folder for good: the previewed file when there is one, else a
    fresh download. Recorded, so it can be removed the same way."""
    folder = ownfonts.folder()
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / file_name(name)
    if previewed is not None and previewed.is_file():
        drop_preview()                          # Windows holds a loaded file: let go, then move
        previewed.replace(dest)
    else:
        fetch(name, folder)
    _write_record(downloaded() | {dest.name})
    ownfonts.scan(fresh=True)
    return ownfonts.read(dest)


def remove(font: ownfonts.OwnFont) -> None:
    """Delete a font that came from here: unloaded first (Windows holds a loaded font's file)."""
    from .render import textraster
    textraster.unload(font.path)
    font.path.unlink(missing_ok=True)
    _write_record(downloaded() - {font.path.name})
    ownfonts.scan(fresh=True)


# ── preview ──────────────────────────────────────────────────────────────────

def preview(name: str) -> ownfonts.OwnFont:
    """Fetch ``name`` into the preview folder (or take the copy already there) and show it."""
    where = preview_folder()
    path = where / file_name(name)
    if not path.is_file():
        path = fetch(name, where)
    font = ownfonts.read(path)
    ownfonts.set_preview(font)
    return font


def drop_preview() -> None:
    """Stop showing the previewed font; its file stays in the preview folder until clear_previews."""
    font = ownfonts.preview()
    ownfonts.set_preview(None)
    if font is not None:
        from .render import textraster
        textraster.unload(font.path)


def clear_previews() -> None:
    """Delete every previewed file: the list closed, nothing there is wanted."""
    drop_preview()
    from .render import textraster
    for p in preview_folder().glob("*"):
        textraster.unload(p)
        try:
            p.unlink()
        except OSError:
            pass
