"""The words of the song, timed, from lrclib.net.

Pure Python on purpose: no Textual, no numpy, the standard library's urllib and
nothing else. The mode is handed one frozen :class:`LyricsView` through
``Ctx.lyric`` and reads it with ``getattr`` defaults, so a frame drawn with no
app behind it still works.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from . import __version__, config

API = "https://lrclib.net/api/get"

USER_AGENT = f"spektr/{__version__} (https://github.com/MrEmoji27/spektr)"

#: The most bytes of an answer it will read. A real lyric is a few kilobytes.
MAX_BODY = 2_000_000

#: How long a "nothing there" answer is remembered before asking again.
MISS_TTL_S = 7 * 24 * 60 * 60

#: With no known length, plain lyrics step one line this often, in seconds.
UNSYNCED_STEP_S = 4.0

#: How long the last line of a synced lyric is assumed to run on for.
LAST_LINE_S = 6.0

#: ``[mm:ss]``, ``[mm:ss.xx]`` and ``[mm:ss.xxx]``, and ``[mm:ss:xx]``.
_TAG = re.compile(r"\[(\d{1,3}):([0-5]?\d)(?:[.:](\d{1,3}))?\]")


@dataclass(frozen=True)
class Lyrics:
    """Lines of words, each with the second it is sung at, or untimed."""

    lines: list[tuple[float, str]] = field(default_factory=list)
    synced: bool = False

    def __bool__(self) -> bool:
        return bool(self.lines)


@dataclass(frozen=True)
class LyricsView:
    """What the mode draws: one state, the three lines, and the sweep."""

    state: str = "off"
    track: str | None = None
    prev: str = ""
    current: str = ""
    next: str = ""
    progress: float = 0.0
    synced: bool = False
    lines: tuple[str, ...] = ()
    position: float = 0.0
    index: int = -1
    times: tuple[float, ...] = ()
    duration: float | None = None
    playing: bool | None = None
    exact: bool = False


def _seconds(tag: re.Match) -> float:
    """One ``[mm:ss.xx]`` tag as seconds."""
    total = int(tag.group(1)) * 60 + int(tag.group(2))
    frac = tag.group(3)
    if frac:
        total += int(frac) / (10 ** len(frac))
    return float(total)


def parse_lrc(text: str) -> list[tuple[float, str]]:
    """Every timed line in an LRC lyric, in time order.

    Metadata tags (``[ar:...]``, ``[ti:...]``, ``[length:...]``) are not times
    and are skipped, and several tags in front of one line mean that line is
    sung at each of them. A timed line with no words is kept as ``""``: it is an
    instrumental gap, and the last line must not hang on through it.
    """
    out: list[tuple[float, str]] = []
    for raw in (text or "").splitlines():
        tags = list(_TAG.finditer(raw))
        if not tags:
            continue
        line = raw[tags[-1].end():].strip()
        for tag in tags:
            out.append((_seconds(tag), line))
    out.sort(key=lambda row: row[0])
    return out


def _plain(text: str) -> list[tuple[float, str]]:
    """Plain words as untimed lines."""
    return [(0.0, line.strip()) for line in (text or "").splitlines() if line.strip()]


def _from_payload(data) -> Lyrics | None:
    """The best of what the service sent back: timed words, else plain ones."""
    if not isinstance(data, dict):
        return None
    synced = data.get("syncedLyrics")
    if isinstance(synced, str) and synced.strip():
        lines = parse_lrc(synced)
        if any(text for _when, text in lines):
            return Lyrics(lines, True)
    plain = data.get("plainLyrics")
    if isinstance(plain, str) and plain.strip():
        lines = _plain(plain)
        if lines:
            return Lyrics(lines, False)
    return None


def _request(title: str, artist: str, timeout: float) -> tuple[Lyrics | None, bool]:
    """Ask lrclib.net. Returns ``(answer, whether it is worth remembering)``.

    Only a 404 or a real "no lyrics for this song" is worth remembering: a
    timeout or a refused connection is this machine's day, not the song's.
    """
    query = {"track_name": title}
    if artist:
        query["artist_name"] = artist
    request = Request(
        f"{API}?{urlencode(query)}",
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            body = response.read(MAX_BODY + 1)
        if len(body) > MAX_BODY:
            return None, False
    except HTTPError as exc:
        return None, exc.code == 404
    except Exception:  # noqa: BLE001 — the network, whatever it is doing
        return None, False
    try:
        data = json.loads(body.decode("utf-8", "replace"))
    except Exception:  # noqa: BLE001 — a proxy's HTML, an empty reply
        return None, False
    return _from_payload(data), True


def _cache_path(artist: str, title: str) -> Path:
    """Where this song's answer is kept, named by a hash of the two strings."""
    key = hashlib.sha1(f"{artist}\n{title}".lower().encode("utf-8")).hexdigest()
    return config.config_dir() / "lyrics-cache" / f"{key}.json"


def _read_cache(path: Path) -> tuple[bool, Lyrics | None]:
    """``(there was an answer to use, what it was)``. Any trouble is a miss."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        age = time.time() - float(data.get("t") or 0.0)
        found = data.get("lyrics")
    except Exception:  # noqa: BLE001 — no file, unreadable, half written
        return False, None
    if not isinstance(data, dict):
        return False, None
    if isinstance(found, list) and found:
        try:
            lines = [(float(when), str(line)) for when, line in found]
        except (TypeError, ValueError):
            return False, None
        return True, Lyrics(lines, bool(data.get("synced")))
    if 0.0 <= age <= MISS_TTL_S:
        return True, None
    return False, None


def _write_cache(path: Path, found: Lyrics | None) -> None:
    """Remember the answer, hits and misses alike. Never raises."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "t": time.time(),
            "synced": bool(found.synced) if found is not None else False,
            "lyrics": None if found is None else [[when, line] for when, line in found.lines],
        }
        path.write_text(json.dumps(payload), encoding="utf-8")
    except Exception:  # noqa: BLE001 — a cache is never worth an error
        pass


def fetch(title: str, artist: str = "", timeout: float = 5.0) -> Lyrics | None:
    """The words for this song, or ``None``. Never raises, never blocks a frame.

    Answers are cached under the config folder by song: a song that has lyrics
    keeps them, and a song that has none is not asked about again for a week.
    """
    title = (title or "").strip()
    artist = (artist or "").strip()
    if not title:
        return None
    path = _cache_path(artist, title)
    hit, stored = _read_cache(path)
    if hit:
        return stored
    found, worth_keeping = _request(title, artist, timeout)
    if worth_keeping:
        _write_cache(path, found)
    return found


#: A new position within this of where the clock already is is the player's
#: rounding, not a seek: keep the running clock, so the words never jitter.
JITTER_S = 0.4


class LyricsClock:
    """Seconds into the song.

    With a media session that reports its position the clock is *anchored* to
    it (:meth:`sync`) and runs with the wall clock between reports, paused when
    the player says it is paused. Without one it counts frames, pausing in
    silence (:meth:`tick`), and starts when the song is first seen. Either
    way :meth:`nudge` adds a hand-set offset, kept until the song changes.
    """

    def __init__(self, position: float = 0.0, now=time.monotonic):
        self._now = now
        self._position = float(position)
        self._offset = 0.0
        self._synced = False
        self._anchor = 0.0
        self._at = 0.0
        self._running = True

    def start(self, offset: float = 0.0) -> None:
        """Begin again from ``offset`` seconds, which may be negative."""
        self._position = float(offset)
        self._offset = 0.0
        self._synced = False

    def sync(self, position: float, playing: bool | None = True, when: float | None = None) -> None:
        """Anchor to the player's own position, keeping the clock if it agrees."""
        now = self._now() if when is None else when
        running = playing is not False
        if self._synced and self._running and running:
            if abs(self._anchor + (now - self._at) - position) < JITTER_S:
                return
        self._synced, self._running = True, running
        self._anchor, self._at = float(position), now

    def tick(self, dt: float, silent: bool) -> None:
        """Move on by the frame, unless silent. A synced clock keeps its own time."""
        if not self._synced and not silent:
            self._position += max(0.0, float(dt))

    def nudge(self, seconds: float) -> None:
        """Move the words against the music, by hand."""
        self._offset += float(seconds)

    @property
    def synced(self) -> bool:
        """Whether the position comes from the player, not from counting frames."""
        return self._synced

    @property
    def paused(self) -> bool:
        return self._synced and not self._running

    @property
    def position(self) -> float:
        if self._synced:
            run = (self._now() - self._at) if self._running else 0.0
            return self._anchor + run + self._offset
        return self._position + self._offset


def line_at(lines, position: float) -> tuple[int, float]:
    """Which line is being sung at ``position``, and how far through it.

    ``(-1, 0.0)`` before the first line: there is nothing to draw yet.
    """
    index = -1
    for i, row in enumerate(lines):
        if float(row[0]) > position:
            break
        index = i
    if index < 0:
        return -1, 0.0
    start = float(lines[index][0])
    end = float(lines[index + 1][0]) if index + 1 < len(lines) else start + LAST_LINE_S
    span = end - start
    progress = 0.0 if span <= 0.0 else min(1.0, max(0.0, (position - start) / span))
    return index, progress
