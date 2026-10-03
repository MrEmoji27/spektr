"""The words of the song, timed, from lrclib.net."""

from __future__ import annotations

import ast
import base64
import difflib
import html
import json
import re
import time
import unicodedata
from dataclasses import dataclass, field
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from . import __version__, lyrictext, romanise

LRCLIB_API = "https://lrclib.net/api/get"
LRCLIB_SEARCH = "https://lrclib.net/api/search"

KUGOU_SEARCH = "https://krcs.kugou.com/search"
KUGOU_DOWNLOAD = "https://lyrics.kugou.com/download"
KUWO_SEARCH = "https://search.kuwo.cn/r.s"
KUWO_LYRIC = "https://www.kuwo.cn/openapi/v1/www/lyric/getlyric"

FETCH_BUDGET_S = 12.0

KUGOU_TRIES = 2
KUWO_TRIES = 2
CHINESE_SONG = 0.7

USER_AGENT = f"spektr/{__version__} (https://github.com/MrEmoji27/spektr)"

MAX_BODY = 2_000_000

UNSYNCED_STEP_S = 4.0

LAST_LINE_S = 6.0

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
    """Every timed line in an LRC lyric, in time order."""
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


def _get(url: str, timeout: float) -> tuple[str | None, bool]:
    """GET ``url`` as text. Returns ``(body, whether it is worth remembering)``."""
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
    return body.decode("utf-8", "replace"), True


def _call(url: str, timeout: float):
    """GET ``url`` as JSON. Returns ``(answer, whether it is worth remembering)``."""
    body, ok = _get(url, timeout)
    if body is None:
        return None, ok
    try:
        return json.loads(body), True
    except Exception:  # noqa: BLE001 — a proxy's HTML, an empty reply
        return None, False


def _request(title: str, artist: str, timeout: float) -> tuple[Lyrics | None, bool]:
    """Ask lrclib.net for exactly this song. Returns ``(answer, whether it is worth remembering)``."""
    query = {"track_name": title}
    if artist:
        query["artist_name"] = artist
    data, ok = _call(f"{LRCLIB_API}?{urlencode(query)}", timeout)
    return (_from_payload(data) if data is not None else None), ok


_BRACKETS = re.compile(r"\s*[\(\[][^\)\]]*[\)\]]")
_TRAILER = re.compile(
    r"\s+[-\u2013\u2014]\s+(?:from|remaster|re-?master|version|mono|stereo|single|deluxe|radio|edit|live"
    r"|original|\d{4}).*$", re.I)
_ARTISTS = re.compile(r"\s*(?:,|&|;|/|\bfeat\.?|\bft\.?|\bx\b|\band\b|\bwith\b)\s*", re.I)

SAME_TITLE = 0.82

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
    key = " ".join(re.findall(r"[a-z0-9]+", latin.casefold()))
    return key or " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", text or "").casefold()))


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
    """The best result that really is this song, or None."""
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


_SESSION_CACHE: dict[str, Lyrics | None] = {}


def _session_key(artist: str, title: str) -> str:
    """A cache key for this song: unique, simple, reproducible."""
    return f"{artist}\n{title}".lower()


_CREDIT = re.compile(
    r"(作词|作曲|编曲|制作人?|监制|混音|和声|吉他|贝斯|鼓|录音|母带|出品|发行|OP|SP|"
    r"written by|composed by|composer|lyricist|lyrics by|arranged by|arranger|"
    r"produced by|producer|mixed by|mastered by)\s*[:：]", re.I)


_ROLE = re.compile(r"^[^：]{1,24}：")


def _strip_credits(lines: list[tuple[float, str]], title: str, artist: str) -> list[tuple[float, str]]:
    """Kugou's and Kuwo's words without the credit lines they put first, or the 'Title - Artist' line."""
    name = clean_title(title).casefold()
    out = []
    for when, text in lines:
        if _CREDIT.search(text) or _ROLE.match(text):
            continue
        if when < 1.0 and " - " in text and name and name in text.casefold():
            continue
        out.append((when, text))
    return out


def _kugou(title: str, artist: str, duration: float, timeout: float) -> tuple[Lyrics | None, bool]:
    """Timed words from Kugou, for the same song and about the same length. ``(answer, worth remembering)``."""
    wanted = clean_title(title)
    keyword = f"{first_artist(artist)} - {wanted}" if artist else wanted
    query = {"ver": 1, "man": "yes", "client": "mobi", "keyword": keyword,
             "duration": int(duration * 1000) if duration > 0 else "", "hash": ""}
    data, ok = _call(f"{KUGOU_SEARCH}?{urlencode(query)}", timeout)
    candidates = data.get("candidates") if isinstance(data, dict) else None
    if not isinstance(candidates, list):
        return None, ok
    tries = 0
    for cand in candidates[:MAX_CANDIDATES]:
        if not isinstance(cand, dict):
            continue
        if not _same_song({"trackName": cand.get("song"), "artistName": cand.get("singer")}, title, artist):
            continue
        try:
            length = float(cand.get("duration") or 0.0) / 1000.0
        except (TypeError, ValueError):
            length = 0.0
        if duration > 0 and length > 0 and abs(length - duration) > SAME_LENGTH_S:
            continue
        if tries >= KUGOU_TRIES:
            break
        tries += 1
        got, got_ok = _call(f"{KUGOU_DOWNLOAD}?" + urlencode({
            "ver": 1, "client": "pc", "id": cand.get("id", ""), "accesskey": cand.get("accesskey", ""),
            "fmt": "lrc", "charset": "utf8"}), timeout)
        ok = ok and got_ok
        try:
            text = base64.b64decode(got.get("content") or "").decode("utf-8", "replace")
        except Exception:  # noqa: BLE001 — not base64, not a dict: nothing to read
            continue
        lines = _strip_credits(parse_lrc(text), title, artist)
        if any(words for _when, words in lines):
            return Lyrics(lines, True, length), True
    return None, ok


def _han_only(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and all("CJK UNIFIED" in unicodedata.name(c, "") for c in letters)


def _drop_translations(lines: list[tuple[float, str]]) -> list[tuple[float, str]]:
    """Kuwo's words without the Chinese translation it puts after each line of a song that is not Chinese."""
    words = [t for _w, t in lines if t]
    if words and sum(_han_only(t) for t in words) < CHINESE_SONG * len(words):
        lines = [(w, t) for w, t in lines if not _han_only(t)]
    sung = {w for w, t in lines if t}
    return [(w, t) for w, t in lines if t or w not in sung]


def _kuwo_search(title: str, artist: str, timeout: float) -> tuple[list, bool]:
    """Kuwo's search, whose answer is a Python-style literal rather than JSON."""
    query = " ".join(x for x in (clean_title(title), first_artist(artist)) if x)
    body, ok = _get(f"{KUWO_SEARCH}?" + urlencode({"all": query, "ft": "music", "rformat": "json",
                                                  "encoding": "utf8", "rn": 10, "pn": 0, "vipver": 1}), timeout)
    if body is None:
        return [], ok
    try:
        data = ast.literal_eval(body.strip())
    except Exception:  # noqa: BLE001 — not the literal we expect, or too deep to read
        return [], False
    found = data.get("abslist") if isinstance(data, dict) else None
    return (found if isinstance(found, list) else []), True


def _kuwo(title: str, artist: str, duration: float, timeout: float) -> tuple[Lyrics | None, bool]:
    """Timed words from Kuwo, for the same song and about the same length. ``(answer, worth remembering)``."""
    candidates, ok = _kuwo_search(title, artist, timeout)
    tries = 0
    for cand in candidates[:MAX_CANDIDATES]:
        if not isinstance(cand, dict):
            continue
        name = html.unescape(str(cand.get("NAME") or cand.get("SONGNAME") or ""))
        singer = html.unescape(str(cand.get("ARTIST") or ""))
        if not _same_song({"trackName": name, "artistName": singer}, title, artist):
            continue
        try:
            length = float(cand.get("DURATION") or 0.0)
        except (TypeError, ValueError):
            length = 0.0
        if duration > 0 and length > 0 and abs(length - duration) > SAME_LENGTH_S:
            continue
        rid = str(cand.get("MUSICRID") or "").rpartition("_")[2]
        if not rid.isdigit():
            continue
        if tries >= KUWO_TRIES:
            break
        tries += 1
        got, got_ok = _call(f"{KUWO_LYRIC}?" + urlencode({"musicId": rid}), timeout)
        ok = ok and got_ok
        rows = (got.get("data") or {}).get("lrclist") if isinstance(got, dict) else None
        if not isinstance(rows, list):
            continue
        lines = []
        for row in rows:
            try:
                lines.append((float(row.get("time")), str(row.get("lineLyric") or "").strip()))
            except (AttributeError, TypeError, ValueError):
                continue
        lines = _strip_credits(_drop_translations(sorted(lines, key=lambda r: r[0])), title, artist)
        if any(words for _when, words in lines):
            return Lyrics(lines, True, length), True
    return None, ok


def fetch(title: str, artist: str = "", timeout: float = 5.0, duration: float = 0.0) -> Lyrics | None:
    """The words for this song, or ``None``. Never raises, never blocks a frame."""
    title = (title or "").strip()
    artist = (artist or "").strip()
    if not title:
        return None
    key = _session_key(artist, title)
    if key in _SESSION_CACHE:
        return _SESSION_CACHE[key]
    started = time.monotonic()

    def left() -> float:
        return min(timeout, FETCH_BUDGET_S - (time.monotonic() - started))

    found, worth_keeping = _request(title, artist, timeout)
    if found is None or _is_indic(found):
        results, answered = _search(title, artist, max(1.0, left()))
        better = _choose(results, title, artist, found)
        if better is not None:
            found = better
        worth_keeping = worth_keeping and answered
    for source in (_kugou, _kuwo):
        if (found is not None and found.synced) or left() < 1.0:
            break
        timed, answered = source(title, artist, float(duration or 0.0), left())
        if timed is not None:
            found = timed
        else:
            worth_keeping = worth_keeping and answered
    if worth_keeping:
        _SESSION_CACHE[key] = found
    return found


JITTER_S = 0.4


class LyricsClock:
    """Seconds into the song."""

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
        """Whether playback is paused right now."""
        return self._synced and not self._running

    @property
    def position(self) -> float:
        if self._synced:
            run = (self._now() - self._at) if self._running else 0.0
            return self._anchor + run + self._offset
        return self._position + self._offset


def line_at(lines, position: float) -> tuple[int, float]:
    """Which line is being sung at ``position``, and how far through it."""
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
