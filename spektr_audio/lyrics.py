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

from . import __version__, lyrictext, romanise

LRCLIB_API = "https://lrclib.net/api/get"
LRCLIB_SEARCH = "https://lrclib.net/api/search"


def urlopen(*args, **kwargs):
    """``urllib.request.urlopen``, loaded on the first lookup: it pulls in http, ssl and email (28 ms, 1 MB), and a song with no words never needs it."""
    from urllib.request import urlopen as real

    return real(*args, **kwargs)


def Request(*args, **kwargs):  # noqa: N802  (the name the callers and the tests know)
    from urllib.request import Request as real

    return real(*args, **kwargs)


KUGOU_SEARCH = "https://krcs.kugou.com/search"
KUGOU_DOWNLOAD = "https://lyrics.kugou.com/download"
KUWO_SEARCH = "https://search.kuwo.cn/r.s"
KUWO_LYRIC = "https://www.kuwo.cn/openapi/v1/www/lyric/getlyric"
NETEASE_SEARCH = "https://music.163.com/api/search/get"
NETEASE_LYRIC = "https://music.163.com/api/song/lyric"
QQ_SEARCH = "https://c.y.qq.com/soso/fcgi-bin/client_search_cp"
QQ_LYRIC = "https://c.y.qq.com/lyric/fcgi-bin/fcg_query_lyric_new.fcg"
SAAVN_API = "https://www.jiosaavn.com/api.php"

FETCH_BUDGET_S = 12.0

KUGOU_TRIES = 2
KUWO_TRIES = 2
NETEASE_TRIES = 2
QQ_TRIES = 2
SAAVN_TRIES = 2
CHINESE_SONG = 0.7

USER_AGENT = f"spektr/{__version__} (https://github.com/MrEmoji27/spektr)"

MAX_BODY = 2_000_000

BUSY_CODES = (429, 502, 503, 504)
BUSY_TRIES = 2
BUSY_WAIT_S = 0.5
BUSY_MAX_WAIT_S = 2.0

UNSYNCED_STEP_S = 4.0

LAST_LINE_S = 6.0

SUNG_MIN_S = LAST_LINE_S

SUNG_PER_CELL_S = 0.15
#: How long the sweep takes over a line with a pause after it: a base, and a bit for each cell. Fitted
#: to the uploads that mark where a line stops (616 lines, 26 songs). ``SUNG_*`` is how long the line
#: is held on screen, and is meant to be longer.
SWEPT_MIN_S = 4.0
SWEPT_BASE_S = 3.0
SWEPT_PER_CELL_S = 0.07
#: The share of the time to the next line that is sung: the rest is the singer's breath.
SWEPT_SHARE = 0.85
#: A line that has been sung stays this long, then, if the next is still at least ``BREAK_MIN_S``
#: off, it leaves and the break's dots fill until the words come back.
BREAK_HOLD_S = 1.0
BREAK_MIN_S = 4.0

_TAG = re.compile(r"\[(\d{1,3}):([0-5]?\d)(?:[.:](\d{1,3}))?\]")

_STAMP = re.compile(r"<\d{1,3}:[0-5]?\d(?:[.:]\d{1,3})?>")

_OFFSET = re.compile(r"^\s*\[offset:\s*([+-]?\d{1,7})\s*\]", re.I | re.M)


@dataclass(frozen=True)
class Lyrics:
    """Lines of words, each with the second it is sung at, or untimed."""

    lines: list[tuple[float, str]] = field(default_factory=list)
    synced: bool = False
    duration: float = 0.0
    marks: dict = field(default_factory=dict)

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
    """Every timed line in an LRC lyric, in time order. See :func:`parse_lrc_marked` for the word times."""
    return [(when, line) for when, line, _marks in parse_lrc_marked(text)]


def parse_lrc_marked(text: str) -> list[tuple[float, str, tuple[float, ...] | None]]:
    """Every timed line in an LRC lyric, in time order, with each word's time when the file gives one."""
    text = text or ""
    found = _OFFSET.search(text)
    shift = int(found.group(1)) / 1000.0 if found else 0.0
    out: list[tuple[float, str, tuple[float, ...] | None]] = []
    for raw in text.splitlines():
        tags = list(_TAG.finditer(raw))
        if not tags:
            continue
        lead = [tags[0]]
        for tag in tags[1:]:
            if raw[lead[-1].end() : tag.start()].strip():
                break
            lead.append(tag)
        body = raw[lead[-1].end() :]
        # The stamps come out and nothing goes in their place: a stamp inside a word ("<1>hel<2>lo",
        # Japanese timed letter by letter) is not a space. Each word keeps the time of its first
        # letter (2026-12-08: "夜<..>の<..>電車" showed as "夜 の 電車").
        chars: list[str] = []
        at_time: list[float | None] = []
        now: float | None = None
        at = 0
        stamped = False
        for stamp in sorted(list(_STAMP.finditer(body)) + list(_TAG.finditer(body)), key=lambda m: m.start()):
            piece = body[at : stamp.start()]
            chars.extend(piece)
            at_time.extend([now] * len(piece))
            now = _stamp_seconds(stamp.group(0))
            stamped = True
            at = stamp.end()
        piece = body[at:]
        chars.extend(piece)
        at_time.extend([now] * len(piece))
        words: list[str] = []
        times: list[float | None] = []
        start = None
        for i, ch in enumerate(chars + [" "]):
            if ch.isspace():
                if start is not None:
                    words.append("".join(chars[start:i]))
                    times.append(at_time[start])
                    start = None
            elif start is None:
                start = i
        line = " ".join(words)
        for tag in lead:
            when = max(0.0, _seconds(tag) - shift)
            marks = None
            if stamped and words and len(lead) == 1:
                marks = tuple(when if t is None else max(0.0, t - shift) for t in times)
            out.append((when, line, marks))
    out.sort(key=lambda row: row[0])
    return out


def _stamp_seconds(stamp: str) -> float:
    """``<mm:ss.xx>`` or ``[mm:ss.xx]`` as seconds."""
    return _seconds(_TAG.match("[" + stamp[1:-1] + "]"))


def _plain(text: str) -> list[tuple[float, str]]:
    """Plain words as untimed lines."""
    return [(0.0, line.strip()) for line in (text or "").splitlines() if line.strip()]


#: Timed words whose last line comes this long after the recording ends were timed for another cut.
OVERRUN_S = 10.0


def _overruns(lines, length: float) -> bool:
    """Whether timed ``lines`` run past a recording ``length`` seconds long."""
    return length > 0 and bool(lines) and max(when for when, _t in lines) > length + OVERRUN_S


def _untimed(found: Lyrics) -> Lyrics:
    """``found``'s words with their times dropped."""
    return Lyrics([(0.0, text) for _w, text in found.lines if text.strip()], False, found.duration)


def _from_payload(data) -> Lyrics | None:
    """The best of what the service sent back: timed words, else plain ones."""
    if not isinstance(data, dict):
        return None
    synced = data.get("syncedLyrics")
    if isinstance(synced, str) and synced.strip():
        rows = parse_lrc_marked(synced)
        lines = [(when, line) for when, line, _m in rows]
        if any(text for _when, text in lines) and not _overruns(lines, _length(data)):
            return Lyrics(lines, True, _length(data), _marks_of(rows))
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


#: When lrclib.net last answered (even "no such song"), and when and why it last could not: no
#: connection, or too busy. The other sites are only asked after it.
_ANSWERED_AT = float("-inf")
_FAILED: tuple[float, str] = (float("-inf"), "")


def unreachable(since: float) -> str:
    """Why lrclib's last request since ``since`` (``time.monotonic``) got no answer, or "" when it did."""
    return _FAILED[1] if _FAILED[0] >= since > _ANSWERED_AT else ""


def _why(exc: Exception) -> str:
    """A failed connection in a few words."""
    text = str(getattr(exc, "reason", None) or exc)
    low = text.lower()
    if "certificate" in low:
        return "the certificate check failed"
    if "getaddrinfo" in low or "name or service" in low or "name resolution" in low or "nodename" in low:
        return "the site's name was not found"
    if "timed out" in low:
        return "no answer in time"
    return text[:80] or type(exc).__name__


def _get(url: str, timeout: float, referer: str | None = None) -> tuple[str | None, bool]:
    """GET ``url`` as text."""
    global _ANSWERED_AT, _FAILED
    main = url.startswith((LRCLIB_API, LRCLIB_SEARCH))
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if referer:
        headers["Referer"] = referer
    request = Request(url, headers=headers)
    for attempt in range(BUSY_TRIES + 1):
        try:
            with urlopen(request, timeout=timeout) as response:
                body = response.read(MAX_BODY + 1)
            if len(body) > MAX_BODY:
                return None, False
            text = body.decode("utf-8", "replace")
            if main and text.lstrip()[:1] not in ("{", "["):
                _FAILED = (time.monotonic(), "a web page came back, not lyrics (a login page, or a filter)")
                return None, False
            if main:
                _ANSWERED_AT = time.monotonic()
            return text, True
        except HTTPError as exc:
            wait = _busy_wait(exc)
            if wait is None or attempt == BUSY_TRIES:
                if main and exc.code in (400, 404):         # it read the question: no such song
                    _ANSWERED_AT = time.monotonic()
                elif main:
                    _FAILED = (time.monotonic(), "it is too busy" if exc.code in BUSY_CODES
                               else f"it refuses to answer (error {exc.code})")
                return None, exc.code == 404
            time.sleep(wait)
        except Exception as exc:  # noqa: BLE001 — the network, whatever it is doing
            if main:
                _FAILED = (time.monotonic(), _why(exc))
            return None, False
    return None, False


def _busy_wait(exc: HTTPError) -> float | None:
    """How long to wait before asking a busy server again, or None if it is not worth asking again."""
    if exc.code not in BUSY_CODES:
        return None
    try:
        wait = float((exc.headers or {}).get("Retry-After") or BUSY_WAIT_S)
    except (TypeError, ValueError):
        wait = BUSY_WAIT_S
    return wait if 0.0 <= wait <= BUSY_MAX_WAIT_S else None


def _call(url: str, timeout: float, referer: str | None = None):
    """GET ``url`` as JSON. Returns ``(answer, whether it is worth remembering)``."""
    body, ok = _get(url, timeout, referer) if referer else _get(url, timeout)
    if body is None:
        return None, ok
    try:
        return json.loads(body), True
    except Exception:  # noqa: BLE001 — a proxy's HTML, an empty reply
        return None, False


def _request(title: str, artist: str, timeout: float, duration: float = 0.0) -> tuple[Lyrics | None, bool]:
    """Ask lrclib.net for exactly this song."""
    query = {"track_name": title}
    if artist:
        query["artist_name"] = artist
    if duration > 0:
        query["duration"] = str(int(round(duration)))
    data, ok = _call(f"{LRCLIB_API}?{urlencode(query)}", timeout)
    return (_from_payload(data) if data is not None else None), ok


_BRACKETS = re.compile(r"\s*[\(\[<（［〈＜][^\)\]>）］〉＞]*[\)\]>）］〉＞]")
#: A cut of the song named in its title (an anime's TV size, a radio edit): shorter than every
#: full recording on lrclib, so the length check would turn them all away.
_EDIT = re.compile(r"tv[\s._-]*(?:size|ver)|short[\s._-]*(?:ver|size|edit)|radio[\s._-]*edit|\bedit\b", re.I)
#: A sped-up or slowed copy: the original's words, their times stretched by the speed.
_SPEED = re.compile(r"sped[\s._-]*up|speed[\s._-]*up|slowed|nightcore|daycore", re.I)
#: Two titles in one, "残酷な天使のテーゼ - The Cruel Angel's Thesis": tried apart when whole finds nothing.
_TWO_TITLES = re.compile(r"\s+[-–—/]\s+")
_TRAILER = re.compile(
    r"\s+[-\u2013\u2014]\s+(?:from|remaster|re-?master|version|mono|stereo|single|deluxe|radio|edit|live"
    r"|original|\d{4}).*$", re.I)
_DECOR = re.compile(r"\s*-?\s*[《【].*$")
_AMP = re.compile(r"\\+u0026")
_ARTISTS = re.compile(r"\s*(?:,|&|;|/|\bfeat\.?|\bft\.?|\bx\b|\band\b|\bwith\b)\s*", re.I)

#: What a browser tab puts round a video's name: "(3) " before, " - YouTube — Mozilla Firefox" after.
#: Brave, Vivaldi and Chromium only count after the site's name: "Sara Bareilles - Brave" is a song.
_TAB_COUNT = re.compile(r"^\(\d+\+?\)\s+")
_TAB_BROWSER = re.compile(r"\s+[-–—]\s+(?:Mozilla Firefox|Google Chrome|Microsoft\W*Edge)\s*$", re.I)
_TAB_SITE = re.compile(r"\s+(?:[-–—]|\|)\s+YouTube(?: Music)?(?:\s+[-–—]\s+(?:Chromium|Brave|Vivaldi))?\s*$", re.I)
#: What a channel puts after the artist's name: "QueenVEVO", "Queen - Topic", "Queen Official".
_CHANNEL = re.compile(r"\s*(?:VEVO|\s-\sTopic|\bOfficial(?:\s+Channel)?)\s*$", re.I)
_VIDEO = re.compile(r"[\(\[][^\)\]]*\bvideo\b[^\)\]]*[\)\]]", re.I)
_GUEST = re.compile(r"\s+(?:ft|feat)\b\.?.*$", re.I)

SAME_TITLE = 0.82

SAME_LENGTH_S = 3.0

#: A version of another length (a music video's intro, a live or radio cut): when no copy is within
#: SAME_LENGTH_S, the closest one up to this far off is taken rather than nothing.
NEAR_LENGTH_S = 30.0

#: Where a song that ended with no words is noted (title, artist, length, date), on this machine
#: only, so misses can be found and fixed later. None: not noted. Set by the app.
MISS_LOG = None

INSIDE_MIN = 4

MAX_CANDIDATES = 25


def clean_title(title: str) -> str:
    """The title without the decoration players add: ``(From "Film")``, ``- Remastered 2011``, and the Chinese catalogues' ``-《Unnatural》日剧主题曲``."""
    title = (title or "").strip()
    return _TRAILER.sub("", _BRACKETS.sub("", _DECOR.sub("", title))).strip() or title


def from_video(title: str, artist: str) -> tuple[str, str]:
    """A video's name and channel as a song's: ``Queen - Bohemian Rhapsody (Official Video)`` by
    ``QueenVEVO`` is ``Bohemian Rhapsody`` by ``Queen``. Anything else comes back as it was."""
    title, artist = (title or "").strip(), (artist or "").strip()
    bare = _TAB_SITE.sub("", _TAB_BROWSER.sub("", title))
    if bare != title:                       # a tab's name: only there is a "(3) " in front a count
        bare = _TAB_COUNT.sub("", bare)
    title = bare.strip() or title
    artist = _CHANNEL.sub("", artist).strip() or artist
    named = _named(title)
    if named and artist and difflib.SequenceMatcher(
            None, _key(named[0]).replace(" ", ""), _key(artist).replace(" ", "")).ratio() >= 0.8:
        return named[1], named[0]
    return title, artist


def _named(title: str) -> tuple[str, str] | None:
    """``(artist, song)`` from a name like "Queen - Bohemian Rhapsody (Lyrics)", or None."""
    parts = [p.strip() for p in _TWO_TITLES.split(clean_title(title), maxsplit=1)]
    if len(parts) != 2:
        return None
    song = _GUEST.sub("", parts[1]).strip()
    return (parts[0], song) if len(parts[0]) >= 2 and len(song) >= 2 else None


def first_artist(artist: str) -> str:
    """The first of several artists: ``Arijit Singh, Shilpa Rao`` is ``Arijit Singh``."""
    parts = [p.strip() for p in _ARTISTS.split(artist or "") if p.strip()]
    return parts[0] if parts else (artist or "").strip()


def _key(text: str) -> str:
    """A title or a name as plain Latin words, whatever script it came in, so Hindi can meet Hinglish."""
    latin = romanise.to_latin(unicodedata.normalize("NFKC", text or ""), native=False)
    key = " ".join(re.findall(r"[a-z0-9]+", latin.casefold()))
    return key or " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", text or "").casefold()))


def _inside(have: str, wanted: str) -> bool:
    """Whether one title is the other's whole words: "oo antava" in "oo antava oo oo antava"."""
    short, long = sorted((have, wanted), key=len)
    return len(short) >= INSIDE_MIN and f" {short} " in f" {long} "


def _latin(text: str) -> bool:
    return bool(re.search(r"[a-z]", text))


def _same_length(rec: dict, duration: float) -> bool:
    try:
        length = float(rec.get("duration") or 0.0)
    except (TypeError, ValueError):
        return False
    return duration > 0 and length > 0 and abs(length - duration) <= SAME_LENGTH_S


def _same_song(rec, title: str, artist: str, duration: float = 0.0) -> bool:
    """Whether a catalogue's answer is this song."""
    if not isinstance(rec, dict):
        return False
    name, who = rec.get("trackName"), rec.get("artistName")
    if not isinstance(name, str) or not isinstance(who, str):
        return False
    wanted, have = _key(clean_title(title)), _key(clean_title(name))
    if not wanted:
        return False
    close = difflib.SequenceMatcher(None, have, wanted).ratio() >= SAME_TITLE
    if not (close or (artist and _inside(have, wanted))):
        return False
    if not artist:
        return True
    asked, named = _key(artist), _key(who)
    want, got = set(asked.split()), set(named.split())
    if any(len(word) >= 3 for word in want & got):
        return True
    if difflib.SequenceMatcher(None, _key(first_artist(artist)), named).ratio() >= 0.6:
        return True
    return close and _latin(asked) != _latin(named) and _same_length(rec, duration)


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


def _script_ok(found: Lyrics, native: bool) -> bool:
    """Whether ``found`` is in the script wanted: in native, the song's own letters, whatever the script (``lyrictext.own_script_share``: kana and kanji count as much as Malayalam); else not mostly an Indian script, which the grid writes in Latin letters anyway."""
    if native:
        return lyrictext.own_script_share([line for _w, line in found.lines]) * 2 > 1
    return not _is_indic(found)


def _choose(cands: list, title: str, artist: str, replacing: Lyrics | None,
            duration: float = 0.0, native: bool = False) -> Lyrics | None:
    """The best result that really is this song, or None."""
    best = _pick(cands, title, artist, replacing, duration, native, SAME_LENGTH_S)
    if (best is None or not best.synced) and duration > 0 and replacing is None:
        near = _pick(cands, title, artist, None, duration, native, NEAR_LENGTH_S)
        if near is not None and (best is None or near.synced):
            best = near
    return best


def _pick(cands: list, title: str, artist: str, replacing: Lyrics | None, duration: float,
          native: bool, slack: float) -> Lyrics | None:
    """``_choose``'s pass with this much slack on the length."""
    best, best_rank = None, None
    for order, rec in enumerate(cands[:MAX_CANDIDATES]):
        if not _same_song(rec, title, artist, duration):
            continue
        off = abs(_length(rec) - duration) if _length(rec) > 0 and duration > 0 else 0.0
        if off > slack:
            continue
        found = _from_payload(rec)
        if found is None:
            continue
        fits = _script_ok(found, native)
        if replacing is not None:
            if not fits or not found.synced:
                continue
            if not (replacing.duration and found.duration
                    and abs(found.duration - replacing.duration) <= SAME_LENGTH_S):
                continue
        near = -round(off)
        rank = (found.synced, fits, near, -order)
        if best_rank is None or rank > best_rank:
            best, best_rank = found, rank
    return best


#: A line in another upload counts as the same line when its time is this close.
CONSENSUS_WINDOW_S = 0.5
#: Uploads needed, the chosen one included, before their median is trusted over the chosen one.
CONSENSUS_MIN = 3


#: Distinct timings needed, the chosen one included, before the others may vote it out.
VOTE_MIN = 4
#: Two copies have the same line when they put one this close.
VOTE_WINDOW_S = 1.0
#: How much better the others must agree with another copy (0..1) before it takes over.
VOTE_MARGIN = 0.15
#: A first or last line this far from where two thirds of the others put it costs ``VOTE_MARGIN``.
VOTE_END_S = 5.0
#: The longest the words are held back to ask for the other copies when one is already in hand.
VOTE_ASK_S = 2.5


def _shared(a: list[float], b: list[float], window: float) -> float:
    """The share of the lines at ``a`` with a line of ``b`` within ``window``, and the other way, averaged."""
    import bisect

    def one_way(x, y):
        hit = 0
        for t in x:
            i = bisect.bisect_left(y, t)
            hit += any(abs(y[j] - t) <= window for j in (i - 1, i) if 0 <= j < len(y))
        return hit / len(x)
    return (one_way(a, b) + one_way(b, a)) / 2.0


def _votes(copies: list[list[float]]) -> list[float]:
    """How well each copy's line times agree with all the others', 0..1, less for an end out of place."""
    import statistics

    out = []
    for i, mine in enumerate(copies):
        others = [c for j, c in enumerate(copies) if j != i]
        score = sum(_shared(mine, c, VOTE_WINDOW_S) for c in others) / len(others)
        for end in (0, -1):
            theirs = [c[end] for c in others]
            middle = statistics.median(theirs)
            agreed = sum(abs(t - middle) <= VOTE_END_S for t in theirs) * 3 >= len(theirs) * 2
            if agreed and abs(mine[end] - middle) > VOTE_END_S:
                score -= VOTE_MARGIN
        out.append(score)
    return out


def _sung_at(got: Lyrics) -> list[float]:
    return sorted(t for t, line in got.lines if line.strip())


def _copies(found: Lyrics, cands: list, title: str, artist: str, duration: float) -> list[Lyrics]:
    """``found`` and every other timing of this song at this length. One timing uploaded many times is
    here once: it is one person's opinion."""
    kept, seen = [found], [_sung_at(found)]
    for rec in cands[:MAX_CANDIDATES]:
        if not _same_song(rec, title, artist, duration):
            continue
        if _length(rec) > 0 and duration > 0 and not _same_length(rec, duration):
            continue
        got = _from_payload(rec)
        if got is None or not got.synced:
            continue
        t = _sung_at(got)
        if t and not any(c and _shared(t, c, 0.06) > 0.9 for c in seen):
            kept.append(got)
            seen.append(t)
    return kept


def _agreed(found: Lyrics, cands: list, title: str, artist: str, duration: float) -> Lyrics:
    """``found``, or the upload the other uploads clearly agree with more. The service's first answer
    can be a bad one: a first line 55 s early, the last minute missing. Only a copy in the same kind
    of letters takes over; any script may vote."""
    if not found.synced or duration <= 0 or not _sung_at(found):
        return found

    def letters(got):
        return lyrictext.own_script_share([line for _t, line in got.lines]) * 2 > 1, _is_indic(got)

    kept = _copies(found, [r for r in cands if isinstance(r, dict) and _same_length(r, duration)],
                   title, artist, duration)
    if len(kept) < VOTE_MIN:
        return found
    votes, own = _votes([_sung_at(got) for got in kept]), letters(found)
    best = max((i for i in range(len(kept)) if letters(kept[i]) == own), key=lambda i: votes[i])
    return kept[best] if votes[best] - votes[0] >= VOTE_MARGIN else found


#: Copies that must start a line at the same word, this close together, to time that word by it.
ANCHOR_MIN = 2
ANCHOR_WINDOW_S = 0.5
#: The words after the last known one take no longer than this a syllable once the line should be over.
TAIL_PER_SYLLABLE_S = 0.4


def _word_keys(text: str) -> list[str]:
    """``text``'s words for comparing, one for each word it is drawn as."""
    return ["".join(re.findall(r"\w+", w.casefold())) for w in str(text).split()]


def _anchored(found: Lyrics, cands: list, title: str, artist: str, duration: float) -> Lyrics:
    """Word times inside a line, from copies that break the song into shorter lines: where two or more
    start a line at this one's fifth word, that is when the fifth word is sung. The words between two
    known times are spread by syllables."""
    import statistics

    if not found.synced:
        return found
    others = [[(t, _word_keys(line)) for t, line in got.lines if line.strip()]
              for got in _copies(found, cands, title, artist, duration)[1:]]
    if len(others) < ANCHOR_MIN:
        return found
    marks = dict(found.marks)
    for i, (when, text) in enumerate(found.lines):
        words = _word_keys(text)
        if (when, text) in marks or len(words) < 4:
            continue
        stop = when + sweep_span(found.lines, i)
        nxt = float(found.lines[i + 1][0]) if i + 1 < len(found.lines) else when + LAST_LINE_S
        end = min(nxt, when + _sung_s(text))                 # where a word may still be sung
        known = [(0, when)]
        for k in range(2, len(words) - 1):
            ahead, hits = words[k:k + 3], []
            for lines in others:
                near = [t for t, w in lines if len(w) > 1 and w[:3] == ahead[:len(w)] and when < t < end]
                if near:
                    hits.append(near[0])
            if len(hits) < ANCHOR_MIN:
                continue
            at = statistics.median_low(hits)
            close = [t for t in hits if abs(t - at) <= ANCHOR_WINDOW_S]
            if len(close) >= ANCHOR_MIN and len(close) * 2 >= len(hits) and at > known[-1][1] + 0.2:
                known.append((k, statistics.median(close)))
        if len(known) < 2:
            continue
        sizes, times = [_syllables(w) for w in str(text).split()], []
        # After the last known word: to the line's usual stop, or a little past a late word.
        last = known[-1][1]
        end = max(stop, last + min(SWEPT_SHARE * (end - last), TAIL_PER_SYLLABLE_S * sum(sizes[known[-1][0]:])))
        for (k0, t0), (k1, t1) in zip(known, [*known[1:], (len(words), end)]):
            total, before = sum(sizes[k0:k1]), 0
            for size in sizes[k0:k1]:
                times.append(t0 + (t1 - t0) * before / total)
                before += size
        marks[(when, text)] = tuple(times)
    return Lyrics(found.lines, True, found.duration, marks) if len(marks) > len(found.marks) else found


def _retime(found: Lyrics, cands: list, title: str, artist: str, duration: float = 0.0) -> Lyrics:
    """``found``'s lines at the median of every upload's time for them."""
    if not found.synced:
        return found
    others = [_sung_at(got) for got in _copies(found, cands, title, artist, duration)[1:]]
    if len(others) + 1 < CONSENSUS_MIN:
        return found
    import bisect
    import statistics

    lines = []
    for when, text in found.lines:
        near = [when]
        for times in others:
            i = bisect.bisect_left(times, when)
            best = min((times[j] for j in (i - 1, i) if 0 <= j < len(times)),
                       key=lambda t: abs(t - when), default=None)
            if best is not None and abs(best - when) <= CONSENSUS_WINDOW_S:
                near.append(best)
        lines.append((statistics.median(near) if len(near) >= CONSENSUS_MIN and text.strip() else when, text))
    for i in range(1, len(lines)):
        if lines[i][0] < lines[i - 1][0]:
            lines[i] = (lines[i - 1][0], lines[i][1])
    return Lyrics(lines, True, found.duration, {})


def _by_all(found: Lyrics, cands: list, title: str, artist: str, duration: float) -> Lyrics:
    """The best copy, its lines at the median of every copy, its words by the copies with shorter
    lines. A copy with word times of its own keeps them all: it was made with care."""
    found = _agreed(found, cands, title, artist, duration)
    if found.marks:
        return found
    return _anchored(_retime(found, cands, title, artist, duration), cands, title, artist, duration)


#: Words kept for the session only (nothing is written to disk for played songs). Bounded: the
#: oldest entries are dropped past ``_SESSION_CACHE_MAX`` songs, so a long session does not
#: hold every song it ever looked up.
_SESSION_CACHE: dict[str, Lyrics | None] = {}
_SESSION_CACHE_MAX = 32


def new_length(asked: float, now: float | None) -> bool:
    """Whether a song's words must be looked up again: its length came after its name, or changed. A
    lookup without one cannot tell the album cut from the single, nor the good uploads from the bad."""
    return bool(now) and abs(float(now) - float(asked or 0.0)) > SAME_LENGTH_S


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
        try:
            length = float(cand.get("duration") or 0.0) / 1000.0
        except (TypeError, ValueError):
            length = 0.0
        if not _same_song({"trackName": cand.get("song"), "artistName": cand.get("singer"), "duration": length},
                          title, artist, duration):
            continue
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


def _kuwo_artist(cand: dict) -> str:
    """Kuwo's artist, with its ``&`` sent as the six letters ``\\u0026``, read back as ``&``."""
    return _AMP.sub("&", html.unescape(str(cand.get("ARTIST") or "")))


def _kuwo(title: str, artist: str, duration: float, timeout: float) -> tuple[Lyrics | None, bool]:
    """Timed words from Kuwo, for the same song and about the same length. ``(answer, worth remembering)``."""
    candidates, ok = _kuwo_search(title, artist, timeout)
    tries = 0
    for cand in candidates[:MAX_CANDIDATES]:
        if not isinstance(cand, dict):
            continue
        name = _AMP.sub("&", html.unescape(str(cand.get("NAME") or cand.get("SONGNAME") or "")))
        try:
            length = float(cand.get("DURATION") or 0.0)
        except (TypeError, ValueError):
            length = 0.0
        if not _same_song({"trackName": name, "artistName": _kuwo_artist(cand), "duration": length},
                          title, artist, duration):
            continue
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


def _timed(text: str, title: str, artist: str, length: float) -> Lyrics | None:
    """An LRC text from a catalogue as timed lyrics, credits out; None if no line has words."""
    rows = parse_lrc_marked(text)
    lines = _strip_credits([(when, line) for when, line, _m in rows], title, artist)
    if not any(words for _when, words in lines):
        return None
    return Lyrics(lines, True, length, _marks_of(rows))


def _marks_of(rows) -> dict:
    """The word times of the lines that have them, keyed by ``(time, line)``: that key survives credits being dropped and lines being sorted, where an index would not."""
    return {(when, line): marks for when, line, marks in rows if marks}


def _netease(title: str, artist: str, duration: float, timeout: float) -> tuple[Lyrics | None, bool]:
    """Timed words from NetEase Cloud Music, for the same song and about the same length."""
    query = " ".join(x for x in (clean_title(title), first_artist(artist)) if x)
    referer = "https://music.163.com/"
    data, ok = _call(f"{NETEASE_SEARCH}?" + urlencode({"s": query, "type": 1, "limit": 10, "offset": 0}),
                     timeout, referer)
    songs = (data.get("result") or {}).get("songs") if isinstance(data, dict) else None
    if not isinstance(songs, list):
        return None, ok
    tries = 0
    for cand in songs[:MAX_CANDIDATES]:
        if not isinstance(cand, dict):
            continue
        singers = ", ".join(str(a.get("name") or "") for a in cand.get("artists") or () if isinstance(a, dict))
        length = _number(cand.get("duration")) / 1000.0
        if not _same_song({"trackName": cand.get("name"), "artistName": singers, "duration": length},
                          title, artist, duration):
            continue
        if duration > 0 and length > 0 and abs(length - duration) > SAME_LENGTH_S:
            continue
        if tries >= NETEASE_TRIES:
            break
        tries += 1
        got, got_ok = _call(f"{NETEASE_LYRIC}?" + urlencode({"id": cand.get("id", ""), "lv": 1, "kv": 1, "tv": -1}),
                            timeout, referer)
        ok = ok and got_ok
        text = (got.get("lrc") or {}).get("lyric") if isinstance(got, dict) else None
        found = _timed(text, title, artist, length) if isinstance(text, str) else None
        if found is not None:
            return found, True
    return None, ok


def _qq(title: str, artist: str, duration: float, timeout: float) -> tuple[Lyrics | None, bool]:
    """Timed words from QQ Music, for the same song and about the same length."""
    query = " ".join(x for x in (clean_title(title), first_artist(artist)) if x)
    referer = "https://y.qq.com/"
    data, ok = _call(f"{QQ_SEARCH}?" + urlencode({"w": query, "format": "json", "n": 10, "p": 1, "cr": 1}),
                     timeout, referer)
    songs = ((data.get("data") or {}).get("song") or {}).get("list") if isinstance(data, dict) else None
    if not isinstance(songs, list):
        return None, ok
    tries = 0
    for cand in songs[:MAX_CANDIDATES]:
        if not isinstance(cand, dict):
            continue
        singers = ", ".join(str(a.get("name") or "") for a in cand.get("singer") or () if isinstance(a, dict))
        name = html.unescape(str(cand.get("songname") or ""))
        length = _number(cand.get("interval"))
        if not _same_song({"trackName": name, "artistName": html.unescape(singers), "duration": length},
                          title, artist, duration):
            continue
        if duration > 0 and length > 0 and abs(length - duration) > SAME_LENGTH_S:
            continue
        mid = str(cand.get("songmid") or "")
        if not mid:
            continue
        if tries >= QQ_TRIES:
            break
        tries += 1
        got, got_ok = _call(f"{QQ_LYRIC}?" + urlencode({"songmid": mid, "format": "json", "nobase64": 1,
                                                        "g_tk": 5381}), timeout, referer)
        ok = ok and got_ok
        text = got.get("lyric") if isinstance(got, dict) else None
        found = _timed(html.unescape(text), title, artist, length) if isinstance(text, str) else None
        if found is not None:
            return found, True
    return None, ok


def _saavn_call(params: dict, timeout: float):
    return _call(f"{SAAVN_API}?" + urlencode({**params, "_format": "json", "_marker": 0, "api_version": 4,
                                             "ctx": "web6dot0"}), timeout)


def _jiosaavn(title: str, artist: str, duration: float, timeout: float) -> tuple[Lyrics | None, bool]:
    """Plain words from JioSaavn, the last place to look: Indian songs, in Latin letters, never timed."""
    query = " ".join(x for x in (clean_title(title), first_artist(artist)) if x)
    data, ok = _saavn_call({"__call": "search.getResults", "q": query, "n": 10, "p": 1}, timeout)
    results = data.get("results") if isinstance(data, dict) else None
    if not isinstance(results, list):
        return None, ok
    tries = 0
    for cand in results[:MAX_CANDIDATES]:
        if not isinstance(cand, dict):
            continue
        info = cand.get("more_info") if isinstance(cand.get("more_info"), dict) else {}
        if str(info.get("has_lyrics")).lower() != "true":
            continue
        people = ((info.get("artistMap") or {}).get("primary_artists") or ()) if isinstance(
            info.get("artistMap"), dict) else ()
        singers = ", ".join(str(a.get("name") or "") for a in people if isinstance(a, dict))
        length = _number(info.get("duration"))
        rec = {"trackName": html.unescape(str(cand.get("title") or "")),
               "artistName": html.unescape(singers or str(cand.get("subtitle") or "")), "duration": length}
        if not _same_song(rec, title, artist, duration):
            continue
        if duration > 0 and length > 0 and abs(length - duration) > SAME_LENGTH_S:
            continue
        if tries >= SAAVN_TRIES:
            break
        tries += 1
        got, got_ok = _saavn_call({"__call": "lyrics.getLyrics", "lyrics_id": cand.get("id", "")}, timeout)
        ok = ok and got_ok
        text = got.get("lyrics") if isinstance(got, dict) else None
        if not isinstance(text, str):
            continue
        lines = _plain(html.unescape(re.sub(r"<br\s*/?>", "\n", text, flags=re.I)))
        if lines:
            return Lyrics(lines, False, length), True
    return None, ok


def _number(value) -> float:
    try:
        number = float(value or 0.0)
    except (TypeError, ValueError):
        return 0.0
    return number if number == number and number > 0.0 else 0.0


CATALOGUES = ("kugou", "kuwo", "netease", "qq")


def _ask_catalogues(title: str, artist: str, duration: float, timeout: float,
                    deadline: float) -> tuple[Lyrics | None, bool]:
    """Kugou, Kuwo, NetEase and QQ Music asked at once; the first in that order with timed words wins."""
    from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

    sources = {"kugou": _kugou, "kuwo": _kuwo, "netease": _netease, "qq": _qq}
    pool = ThreadPoolExecutor(max_workers=len(sources), thread_name_prefix="lyrics")
    try:
        futures = {name: pool.submit(sources[name], title, artist, duration, timeout) for name in CATALOGUES}
        done: dict[str, tuple] = {}
        pending = set(futures.values())
        while pending:
            left = deadline - time.monotonic()
            if left <= 0:
                break
            finished, pending = wait(pending, timeout=left, return_when=FIRST_COMPLETED)
            for name, fut in futures.items():
                if fut in finished:
                    try:
                        done[name] = fut.result()
                    except Exception:  # noqa: BLE001 — a catalogue never takes the lookup down
                        done[name] = (None, False)
            for name in CATALOGUES:
                if name not in done:
                    break
                if done[name][0] is not None:
                    return done[name][0], True
        answered = all(name in done and done[name][1] for name in CATALOGUES)
        return None, answered
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


def _search_as(title: str, who: str, timeout: float) -> tuple[list, bool]:
    """lrclib.net's search for the cleaned title with this one artist, or the title alone."""
    query = " ".join(x for x in (clean_title(title), who) if x)
    data, ok = _call(f"{LRCLIB_SEARCH}?{urlencode({'q': query})}", timeout)
    return (data if isinstance(data, list) else []), ok


def _drop_header(found: Lyrics | None, title: str, artist: str) -> Lyrics | None:
    """Without a heading line at the top ("紅蓮華 (TV Version) - LiSA", "Besame Mucho - Luis Miguel") or a credit: any source can carry one, not only the catalogues."""
    if found is None or not found.lines:
        return found
    names = [k for k in (_key(clean_title(title)), *(_key(h) for h in _halves(title, False))) if k]
    who = [w for w in _key(first_artist(artist)).split() if len(w) >= 3]
    out, looked = [], 0
    for when, text in found.lines:
        if text.strip() and looked < 2:
            looked += 1
            key = _key(text)
            named = any(n in key for n in names)
            if _CREDIT.search(text) or _ROLE.match(text) or (named and (" - " in text or any(w in key for w in who))):
                continue
        out.append((when, text))
    if len(out) == len(found.lines) or not out:
        return found
    return Lyrics(out, found.synced, found.duration, found.marks)


def _stretched(found: Lyrics, length: float) -> Lyrics:
    """A sped-up or slowed copy's words: the original's times scaled to the player's length."""
    if not found.synced or length <= 0 or found.duration <= 0:
        return found
    k = length / found.duration
    if not 0.5 < k < 1.6 or abs(k - 1.0) < 0.03:
        return found
    return Lyrics([(when * k, text) for when, text in found.lines], True, length, {})


def _note_miss(title: str, artist: str, duration: float) -> None:
    """A song that ended with no words, in MISS_LOG: on this machine only, never sent."""
    if MISS_LOG is None:
        return
    try:
        from pathlib import Path

        path = Path(MISS_LOG)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M')}\t{title}\t{artist}\t{duration:.0f}\n")
    except OSError:
        pass


def _halves(title: str, native: bool) -> list[str]:
    """The two titles in a name like "Japanese - English", the song's own script first in native."""
    parts = [p.strip() for p in _TWO_TITLES.split(clean_title(title), maxsplit=1)]
    if len(parts) != 2 or min(len(p) for p in parts) < 2:
        return []
    if native:
        parts.sort(key=lambda p: -lyrictext.own_script_share([p]))
    return parts


def _catalogue_title(title: str) -> str:
    """The name the catalogues hear: in "少年期 - Shounenki" only the half in the song's own script."""
    parts = _halves(title, True)
    if parts and lyrictext.own_script_share([parts[0]]) > 0.5 and lyrictext.own_script_share([parts[1]]) == 0.0:
        return parts[0]
    return title


def fetch(title: str, artist: str = "", timeout: float = 5.0, duration: float = 0.0,
          native: bool = False, _whole: bool = True) -> Lyrics | None:
    """The words for this song, or ``None``."""
    title = (title or "").strip()
    artist = (artist or "").strip()
    if not title:
        return None
    video = _whole and _VIDEO.search(title) is not None
    if _whole:
        title, artist = from_video(title, artist)
    key = _session_key(artist, title) + ("|native" if native else "")
    if duration:
        key += f"|{float(duration):.0f}"                   # asked without a length is another question
    if key in _SESSION_CACHE:
        return _SESSION_CACHE[key]
    played = float(duration or 0.0)
    speed = bool(_SPEED.search(title))
    if _EDIT.search(title) or speed:
        duration = 0.0
    started = time.monotonic()

    def left() -> float:
        return min(timeout, FETCH_BUDGET_S - (time.monotonic() - started))

    results: list = []
    found, worth_keeping = _request(title, artist, timeout, float(duration or 0.0))
    if found is not None and duration and found.duration and abs(found.duration - float(duration)) > SAME_LENGTH_S:
        found = None
    # Native: always look at every upload, to time the words by all of them (_retime).
    if found is None or not found.synced or not _script_ok(found, native) or (native and found.synced):
        results, answered = _search(title, artist, max(1.0, left()))
        better = _choose(results, title, artist, None if native else found, float(duration or 0.0), native)
        if better is not None and (found is None or not _script_ok(found, native)
                                   or (better.synced and not found.synced)):
            if not native or _script_ok(better, True) or found is None:
                found = better
        if not native and found is not None and not found.synced:
            # Timing ranks first: a timed copy in an Indian script (written in Latin letters on
            # screen anyway) beats untimed Latin words, which run lines ahead of the singer.
            timed = _choose(results, title, artist, None, float(duration or 0.0))
            if timed is not None and timed.synced:
                found = timed
        if found is not None:
            found = _by_all(found, results, title, artist, float(duration or 0.0))
        worth_keeping = worth_keeping and answered
    elif duration and _whole and left() >= 1.0:
        # The exact answer is in hand. Ask what the other uploads say, but not for long.
        results, _answered = _search(title, artist, min(VOTE_ASK_S, left()))
        found = _by_all(found, results, title, artist, float(duration))
    named = _named(title) if found is None and _whole else None
    if named and left() >= 1.0:
        # A lyric channel's or a fan's upload: the artist is in the title, not in the artist field.
        res, _answered = _search(named[1], named[0], max(1.0, left()))
        results = [*results, *res]
        found = _choose(res, named[1], named[0], None, float(duration or 0.0), native)
        if found is not None:
            title, artist = named[1], named[0]
            found = _by_all(found, res, title, artist, float(duration or 0.0))
    if found is None and video and duration and artist:
        # A film round the song: its length says nothing, and nor do the song's times.
        who, what = named or (artist, title)
        found = _choose(results, title, artist, None, 0.0, native) or _choose(results, what, who, None, 0.0, native)
        found = _untimed(found) if found is not None else None
    if found is None and _whole:
        others = [p.strip() for p in _ARTISTS.split(artist or "") if p.strip()][1:3]
        for who in others:
            if left() < 1.0:
                break
            res, _answered = _search_as(title, who, max(1.0, left()))
            found = _choose(res, title, artist, None, float(duration or 0.0), native)
            if found is not None:
                found = _by_all(found, res, title, artist, float(duration or 0.0))
                break
    if _whole and (found is None or (native and not _script_ok(found, True))):
        for part in _halves(title, native):
            if left() < 1.0:
                break
            got = fetch(part, artist, max(1.0, left()), duration, native, _whole=False)
            if got is not None and (found is None or _script_ok(got, native)):
                found = got
                if not native or _script_ok(got, True):
                    break
    wants_script = (native and not (found is not None and _script_ok(found, True))
                    and lyrictext.own_script_share([title, artist]) > 0)
    if (not (found is not None and found.synced) or wants_script) and left() >= 1.0:
        timed, answered = _ask_catalogues(_catalogue_title(title), artist, float(duration or 0.0), left(),
                                          started + FETCH_BUDGET_S)
        if timed is not None and (not native or found is None or _script_ok(timed, True)
                                  or not _script_ok(found, True) and not found.synced):
            found = timed
        elif timed is None:
            worth_keeping = worth_keeping and answered
    if (found is None or (native and not _script_ok(found, True))) and left() >= 1.0:
        plain, answered = _jiosaavn(title, artist, float(duration or 0.0), left())
        if plain is not None and (found is None or _script_ok(plain, True)):
            found = plain
        worth_keeping = worth_keeping and (answered or found is not None)
    found = _drop_header(found, title, artist)
    if speed and found is not None:
        found = _stretched(found, played)
    if found is not None and found.synced and _overruns(found.lines, played):
        found = _untimed(found)
    if found is None and worth_keeping and _whole:
        _note_miss(title, artist, played)
    if worth_keeping:
        _SESSION_CACHE[key] = found
        while len(_SESSION_CACHE) > _SESSION_CACHE_MAX:
            _SESSION_CACHE.pop(next(iter(_SESSION_CACHE)))
    return found


JITTER_S = 0.4


class LyricsClock:
    """Seconds into the song."""

    def __init__(self, position: float = 0.0, now=time.monotonic, jitter: float = JITTER_S):
        self._now = now
        self._jitter = float(jitter)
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
            if abs(self._anchor + (now - self._at) - position) < self._jitter:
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


def _cells(text: str) -> int:
    """How long ``text`` is for pacing: cells, or for an Indian script in its own letters, clusters (one is about a syllable, and the native overlay sweeps by them)."""
    if lyrictext.has_native(text):
        return len(lyrictext.clusters(text))
    return lyrictext.width(text)


def _sung_s(text: str) -> float:
    """About how long a line takes to sing, at its slowest: a short line still gets ``SUNG_MIN_S``."""
    return max(SUNG_MIN_S, SUNG_PER_CELL_S * _cells(text or ""))


def _swept_s(text: str) -> float:
    """About how long a line with a pause after it is really sung for."""
    return max(SWEPT_MIN_S, SWEPT_BASE_S + SWEPT_PER_CELL_S * _cells(text or ""))


_VOWELS = re.compile(r"[aeiouyàáâãäåæèéêëìíîïòóôõöøùúûüýÿ]+", re.I)


def _syllables(word: str) -> int:
    """About how many syllables ``word`` has: vowel groups in Latin letters; else one a letter (CJK)."""
    if lyrictext.has_native(word):
        return max(1, sum(c[0].isalpha() for c in lyrictext.clusters(word)))
    groups = len(_VOWELS.findall(word))
    if groups:
        return groups
    return max(1, sum(ch.isalpha() for ch in word))


def paced(text: str, progress: float, marks=None, start: float = 0.0, span: float = 0.0) -> float:
    """How far through the letters of ``text`` the singing is, from how far through its time it is."""
    words = text.split()
    p = min(1.0, max(0.0, float(progress)))
    if not words:
        return p
    cells = [_cells(w) for w in words]
    total = sum(cells) + len(words) - 1
    starts, at = [], 0
    for c in cells:
        starts.append(at)
        at += c + 1
    if marks and len(marks) == len(words) and span > 0.0:
        pos = start + p * span
        if pos < marks[0]:
            return 0.0
        k = max(i for i, m in enumerate(marks) if m <= pos)
        end = marks[k + 1] if k + 1 < len(marks) else start + span
        frac = min(1.0, max(0.0, (pos - marks[k]) / max(1e-6, end - marks[k])))
    else:
        weights = [_syllables(w) for w in words]
        t = p * sum(weights)
        k, before = 0, 0.0
        while k < len(weights) - 1 and before + weights[k] <= t:
            before += weights[k]
            k += 1
        frac = min(1.0, max(0.0, (t - before) / weights[k]))
    return min(1.0, max(0.0, (starts[k] + frac * cells[k]) / total))


#: How long a line's last word is lit across when only its start is known.
LAST_WORD_S = 0.5


def line_progress(found: Lyrics, pairs, index: int, progress: float, position: float | None = None) -> float:
    """The sweep's progress through line ``index``: by its word times if it has them, else by syllables.
    With ``position``, word times are followed to the last one, past where a guessed sweep would end."""
    if index < 0 or not found.synced or index >= len(pairs):
        return progress
    when, text = pairs[index][0], pairs[index][1]
    marks, start, span = found.marks.get((when, text)), float(when), sweep_span(pairs, index)
    if marks and position is not None and len(marks) == len(str(text).split()):
        end = float(pairs[index + 1][0]) if index + 1 < len(pairs) else marks[-1] + LAST_WORD_S
        span = max(span, min(end, marks[-1] + LAST_WORD_S) - start)
        progress = min(1.0, max(0.0, (position - start) / span)) if span > 0.0 else 0.0
    return paced(str(text), progress, marks, start, span)


#: How the sweep lights a line: letter by letter, a whole word at a time, or the whole line at once.
SWEEPS = ("smooth", "word", "line")

_WORD = re.compile(r"\S+")


def snap_sweep(text: str, progress: float, how: str) -> float:
    """``progress`` through ``text`` (a share of its cells) as ``how`` lights it."""
    if how not in ("word", "line") or progress <= 0.0 or progress >= 1.0:
        return progress
    if how == "line":
        return 1.0
    text = str(text or "")
    if not re.search(r"\s", text.strip()):
        return progress
    # The same measure the sweep was paced in (``paced``) and is drawn in: an Indian script by
    # clusters, the rest by cells. By cells, Tamil lit half words (2026-12-08).
    if lyrictext.has_native(text):
        def size(part: str) -> int:
            return len(lyrictext.clusters(part))
    else:
        size = lyrictext.width
    total = size(text)
    if total <= 0:
        return progress
    pos = progress * total
    done = 0
    for m in _WORD.finditer(text):
        start, end = size(text[:m.start()]), size(text[:m.end()])
        if pos < start:
            return done / total
        if pos <= end:
            return end / total
        done = end
    return done / total


def with_breaks(found: Lyrics, length: float = 0.0) -> list[tuple[float, str]]:
    """``found``'s lines with a blank one wherever the singing stops for a while: an instrumental
    part showed the last words until the next came. ``length``: the song's, for
    the part after the last line. Untimed words are left alone."""
    lines = list(found.lines)
    if not found.synced:
        return lines
    end = float(length or found.duration or 0.0)
    out, skip = [], False
    for i, (when, text) in enumerate(lines):
        if skip:
            skip = False                      # a blank of the file's own, inside the break just made
            continue
        out.append((when, text))
        if not text.strip():
            continue
        after = lines[i + 1][0] if i + 1 < len(lines) else end
        sung = _sung_s(text)
        marks = found.marks.get((when, text))
        if marks:
            sung = max(sung, marks[-1] - when + SUNG_MIN_S / 3)
        quiet = when + sung + BREAK_HOLD_S
        if after - quiet >= BREAK_MIN_S:
            out.append((quiet, ""))
            skip = i + 1 < len(lines) - 1 and not lines[i + 1][1].strip()
    return out


def sweep_span(lines, index: int) -> float:
    """How long the sweep across line ``index`` runs: to the next line, never longer than it takes to
    sing. A blank line's runs the whole wait: its dots fill until the words come back."""
    start = float(lines[index][0])
    end = float(lines[index + 1][0]) if index + 1 < len(lines) else start + LAST_LINE_S
    text = str(lines[index][1]) if len(lines[index]) > 1 else ""
    if len(lines[index]) > 1 and not text.strip() and index + 1 < len(lines):
        return end - start
    return min(SWEPT_SHARE * (end - start), _swept_s(text))


def convert_native(got: Lyrics | None) -> Lyrics | None:
    """Romanised Indian words written back in their own script (the "native letters" setting):
    only when no line is in its own script already, the words are Latin, and the language is
    known. English words in a line stay Latin (``romantonative.to_native``)."""
    if got is None:
        return got
    from . import indic, romantonative

    texts = [line for _when, line in got.lines]
    if any(indic.has_indic(text) for text in texts):
        return got
    if any(any(not ch.isspace() and not ch.isascii() and ch.isalpha() for ch in text) for text in texts):
        return got
    lang = romantonative.guess_language(texts)
    if lang is None:
        return got
    lines = [(when, romantonative.to_native(text, lang)) for when, text in got.lines]
    marks = {}
    for (when, text), (_then, new) in zip(got.lines, lines):
        old = got.marks.get((when, text))
        if old is not None:
            marks[(when, new)] = old
    return Lyrics(lines, got.synced, got.duration, marks)


#: The list starts moving to the next line this long before it is sung, so the line is in place when
#: its first word lights. Never more than ``SCROLL_LEAD_SHARE`` of the line being left.
SCROLL_LEAD_S = 0.3
SCROLL_LEAD_SHARE = 0.25


def scroll_index(times, index: int, position: float) -> int:
    """Which line the list should be moving to: ``index``, or the next one just before it starts."""
    if not -1 <= index < len(times) - 1:
        return index
    ahead = float(times[index + 1])
    since = ahead - (float(times[index]) if index >= 0 else 0.0)
    return index + 1 if 0.0 < ahead - position <= min(SCROLL_LEAD_S, SCROLL_LEAD_SHARE * since) else index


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
    span = sweep_span(lines, index)
    progress = 0.0 if span <= 0.0 else min(1.0, max(0.0, (position - start) / span))
    return index, progress
