"""The words of the song, timed, from lrclib.net.

Pure Python on purpose: no Textual, no numpy, the standard library's urllib and
nothing else. The mode is handed one frozen :class:`LyricsView` through
``Ctx.lyric`` and reads it with ``getattr`` defaults, so a frame drawn with no
app behind it still works.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import re
import time
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from . import __version__, config, lyrictext, romanise

LRCLIB_API = "https://lrclib.net/api/get"
LRCLIB_SEARCH = "https://lrclib.net/api/search"

#: Fallback sources: try these if LRCLIB misses
GENIUS_API = "https://genius.com/api/search/song"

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
    duration: float = 0.0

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
            return Lyrics(lines, True, _length(data))
    plain = data.get("plainLyrics")
    if isinstance(plain, str) and plain.strip():
        lines = _plain(plain)
        if lines:
            return Lyrics(lines, False, _length(data))
    return None


def _length(data: dict) -> float:
    """How long the recording is, in seconds, or 0 when the answer does not say."""
    try:
        value = float(data.get("duration") or 0.0)
    except (TypeError, ValueError):
        return 0.0
    return value if value == value and value > 0.0 else 0.0


def _call(url: str, timeout: float):
    """GET ``url`` as JSON. Returns ``(answer, whether it is worth remembering)``.

    Only a 404 or a real answer is worth remembering: a timeout or a refused
    connection is this machine's day, not the song's.
    """
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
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
        return json.loads(body.decode("utf-8", "replace")), True
    except Exception:  # noqa: BLE001 — a proxy's HTML, an empty reply
        return None, False


def _request(title: str, artist: str, timeout: float) -> tuple[Lyrics | None, bool]:
    """Ask lrclib.net for exactly this song. Returns ``(answer, whether it is worth remembering)``."""
    query = {"track_name": title}
    if artist:
        query["artist_name"] = artist
    data, ok = _call(f"{LRCLIB_API}?{urlencode(query)}", timeout)
    return (_from_payload(data) if data is not None else None), ok


def _request_genius(title: str, artist: str, timeout: float) -> tuple[Lyrics | None, bool]:
    """Try Genius API as fallback. Returns plain lyrics (unsynced). WIP."""
    return None, False


# ── a second try on the same server, for songs the exact lookup misses ──────

_BRACKETS = re.compile(r"\s*[\(\[][^\)\]]*[\)\]]")
_TRAILER = re.compile(
    r"\s+[-\u2013\u2014]\s+(?:from|remaster|re-?master|version|mono|stereo|single|deluxe|radio|edit|live"
    r"|original|\d{4}).*$", re.I)
_ARTISTS = re.compile(r"\s*(?:,|&|;|/|\bfeat\.?|\bft\.?|\bx\b|\band\b|\bwith\b)\s*", re.I)

#: A search answer is the song only if its title is this close to the one asked for.
SAME_TITLE = 0.82

#: Timestamps from another recording only fit if it is about as long, in seconds.
SAME_LENGTH_S = 3.0

MAX_CANDIDATES = 25


def clean_title(title: str) -> str:
    """The title without the decoration players add: ``(From "Film")``, ``- Remastered 2011``."""
    title = (title or "").strip()
    return _TRAILER.sub("", _BRACKETS.sub("", title)).strip() or title


def first_artist(artist: str) -> str:
    """The first of several artists: ``Arijit Singh, Shilpa Rao`` is ``Arijit Singh``."""
    parts = [p.strip() for p in _ARTISTS.split(artist or "") if p.strip()]
    return parts[0] if parts else (artist or "").strip()


def _key(text: str) -> str:
    """A title or a name as plain Latin words, whatever script it came in, so Hindi can meet Hinglish."""
    latin = romanise.to_latin(unicodedata.normalize("NFKC", text or ""), native=False)
    return " ".join(re.findall(r"[a-z0-9]+", latin.casefold()))


def _same_song(rec, title: str, artist: str) -> bool:
    if not isinstance(rec, dict):
        return False
    name, who = rec.get("trackName"), rec.get("artistName")
    if not isinstance(name, str) or not isinstance(who, str):
        return False
    wanted = _key(clean_title(title))
    if not wanted or difflib.SequenceMatcher(None, _key(clean_title(name)), wanted).ratio() < SAME_TITLE:
        return False
    if not artist:
        return True
    want, have = set(_key(artist).split()), set(_key(who).split())
    if any(len(word) >= 3 for word in want & have):
        return True
    return difflib.SequenceMatcher(None, _key(first_artist(artist)), _key(who)).ratio() >= 0.6


def _is_indic(found: Lyrics) -> bool:
    """Whether most of the letters are in an Indian script, which spektr draws in Latin letters."""
    counts: dict = {}
    for _when, line in found.lines:
        for ch in line:
            kind = lyrictext.script_of(ch)
            if kind is not lyrictext.Script.NONE:
                counts[kind] = counts.get(kind, 0) + 1
    total = sum(counts.values())
    return bool(total) and counts.get(lyrictext.Script.INDIC, 0) * 2 > total


def _search(title: str, artist: str, timeout: float) -> tuple[list, bool]:
    """lrclib.net's fuzzy search, with the title cleaned and the first artist. ``(results, remember)``."""
    query = " ".join(x for x in (clean_title(title), first_artist(artist)) if x)
    data, ok = _call(f"{LRCLIB_SEARCH}?{urlencode({'q': query})}", timeout)
    return (data if isinstance(data, list) else []), ok


def _choose(cands: list, title: str, artist: str, replacing: Lyrics | None) -> Lyrics | None:
    """The best result that really is this song, or None.

    Timed beats untimed, and lyrics already in Latin letters beat the Indian scripts (a person
    spelled them, not a rule). When replacing lyrics that were found, only a Latin version of
    the same recording will do: about the same length, so its timestamps still fit.
    """
    best, best_rank = None, None
    for order, rec in enumerate(cands[:MAX_CANDIDATES]):
        if not _same_song(rec, title, artist):
            continue
        found = _from_payload(rec)
        if found is None:
            continue
        indic = _is_indic(found)
        if replacing is not None:
            if indic or not found.synced:
                continue
            if not (replacing.duration and found.duration
                    and abs(found.duration - replacing.duration) <= SAME_LENGTH_S):
                continue
        rank = (found.synced, not indic, -order)
        if best_rank is None or rank > best_rank:
            best, best_rank = found, rank
    return best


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


#: Session-only memory cache for lyrics. Cleared when the app ends, so no lyrics
#: persist to disk between sessions.
_SESSION_CACHE: dict[str, Lyrics | None] = {}


def _session_key(artist: str, title: str) -> str:
    """A cache key for this song: unique, simple, reproducible."""
    return f"{artist}\n{title}".lower()


def fetch(title: str, artist: str = "", timeout: float = 5.0) -> Lyrics | None:
    """The words for this song, or ``None``. Never raises, never blocks a frame.

    Tries LRCLIB first, then search within LRCLIB, then fallback sources (TBD: Genius, AZLyrics).
    Answers are cached in memory for the session only, so lyrics do not persist
    to disk between sessions or after the app ends. Network failures are not cached.
    """
    title = (title or "").strip()
    artist = (artist or "").strip()
    if not title:
        return None
    key = _session_key(artist, title)
    if key in _SESSION_CACHE:
        return _SESSION_CACHE[key]
    started = time.monotonic()
    found, worth_keeping = _request(title, artist, timeout)
    if found is None or _is_indic(found):
        left = min(timeout, max(1.0, 2.0 * timeout - (time.monotonic() - started)))
        results, answered = _search(title, artist, left)
        better = _choose(results, title, artist, found)
        if better is not None:
            found = better
        worth_keeping = worth_keeping and answered
    if worth_keeping:
        _SESSION_CACHE[key] = found
    return found


#: A new position within this of where the clock already is is the player's
#: rounding, not a seek: keep the running clock, so the words never jitter.
JITTER_S = 0.4

#: A jump larger than this is a skip, not rounding. Used to detect seeking.
SKIP_S = 2.0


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
        self._last_paused = False
        self._skipped = False

    def start(self, offset: float = 0.0) -> None:
        """Begin again from ``offset`` seconds, which may be negative."""
        self._position = float(offset)
        self._offset = 0.0
        self._synced = False
        self._skipped = False

    def sync(self, position: float, playing: bool | None = True, when: float | None = None) -> None:
        """Anchor to the player's own position, keeping the clock if it agrees.

        Detects skips (position jumps) and pause state changes, which modes can
        check with :meth:`skipped` and :meth:`paused` to reset display state.
        """
        now = self._now() if when is None else when
        running = playing is not False
        was_paused = self._last_paused
        self._last_paused = not running
        self._skipped = False

        if self._synced and self._running and running:
            delta = abs(self._anchor + (now - self._at) - position)
            if delta < JITTER_S:
                return
            if delta >= SKIP_S:
                self._skipped = True

        self._synced, self._running = True, running
        self._anchor, self._at = float(position), now

    def tick(self, dt: float, silent: bool) -> None:
        """Move on by the frame, unless silent. A synced clock keeps its own time."""
        if not self._synced and not silent:
            self._position += max(0.0, float(dt))

    def nudge(self, seconds: float) -> None:
        """Move the words against the music, by hand."""
        self._offset += float(seconds)

    def skipped(self) -> bool:
        """Whether a skip (seek) just happened. True only once per skip; resets on next sync()."""
        return self._skipped

    @property
    def synced(self) -> bool:
        """Whether the position comes from the player, not from counting frames."""
        return self._synced

    @property
    def paused(self) -> bool:
        """Whether playback is paused right now."""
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
