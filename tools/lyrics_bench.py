"""How often spektr finds the words of famous songs, named the way players really name them.

A player does not say "Bohemian Rhapsody" by "Queen". YouTube says "Queen - Bohemian Rhapsody
(Official Video Remastered)" by "Queen Official"; an anime player says "残酷な天使のテーゼ<TV.Size
Version> - The Cruel Angel's Thesis<TV.Size Version>". Each case here is a famous song and a messy
name for it. The song's length comes from lrclib itself (by its clean name), so the only thing under
test is the messy name: a miss is spektr's fault, not a missing record.

    python tools/lyrics_bench.py            # every case; prints misses and the hit rate
    python tools/lyrics_bench.py --native   # the same with the song's own script wanted

Needs the network (lrclib.net, and the catalogues when lrclib has nothing). About a minute.
"""
from __future__ import annotations

import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from spektr_audio import lyrics, lyrictext  # noqa: E402

#: (messy title, messy artist, clean title, clean artist, script the words are in)
CASES = [
    ("Bohemian Rhapsody (Official Video Remastered)", "Queen Official", "Bohemian Rhapsody", "Queen", "latin"),
    ("Queen - Bohemian Rhapsody", "Queen", "Bohemian Rhapsody", "Queen", "latin"),
    ("Blinding Lights (Official Audio)", "The Weeknd", "Blinding Lights", "The Weeknd", "latin"),
    ("Shape of You [Official Video]", "Ed Sheeran", "Shape of You", "Ed Sheeran", "latin"),
    ("Rolling in the Deep", "AdeleVEVO", "Rolling in the Deep", "Adele", "latin"),
    ("Smells Like Teen Spirit", "Nirvana - Topic", "Smells Like Teen Spirit", "Nirvana", "latin"),
    ("Billie Jean (Official Video)", "Michael Jackson", "Billie Jean", "Michael Jackson", "latin"),
    ("Hotel California - 2013 Remaster", "Eagles", "Hotel California", "Eagles", "latin"),
    ("Lose Yourself (From \"8 Mile\" Soundtrack)", "Eminem", "Lose Yourself", "Eminem", "latin"),
    ("Despacito (feat. Daddy Yankee)", "Luis Fonsi", "Despacito", "Luis Fonsi", "latin"),
    ("bad guy", "Billie Eilish", "bad guy", "Billie Eilish", "latin"),
    ("Levitating (feat. DaBaby)", "Dua Lipa", "Levitating", "Dua Lipa", "latin"),
    ("Someone Like You (Live at The Royal Albert Hall)", "Adele", "Someone Like You", "Adele", "latin"),
    ("Mr. Brightside", "The Killers", "Mr. Brightside", "The Killers", "latin"),
    ("Take On Me (Official Video) [Remastered in 4K]", "a-ha", "Take On Me", "a-ha", "latin"),
    ("Never Gonna Give You Up (Official Music Video)", "Rick Astley", "Never Gonna Give You Up", "Rick Astley", "latin"),
    ("Dynamite", "BTS (방탄소년단)", "Dynamite", "BTS", "latin"),
    ("Gangnam Style (강남스타일)", "PSY", "Gangnam Style", "PSY", "hangul"),
    ("How You Like That", "BLACKPINK", "How You Like That", "BLACKPINK", "latin"),
    ("残酷な天使のテーゼ<TV.Size Version> - The Cruel Angel's Thesis<TV.Size Version>", "Yoko Takahashi",
     "残酷な天使のテーゼ", "高橋洋子", "cjk"),
    ("Lemon", "Kenshi Yonezu", "Lemon", "米津玄師", "cjk"),
    ("少年期 - Shounenki", "Tetsuya Takeda", "少年期", "Tetsuya Takeda", "cjk"),
    ("夜に駆ける", "YOASOBI", "夜に駆ける", "YOASOBI", "cjk"),
    ("Idol", "YOASOBI", "アイドル", "YOASOBI", "cjk"),
    ("Gurenge", "LiSA", "紅蓮華", "LiSA", "cjk"),
    ("Kesariya (From \"Brahmastra\")", "Pritam, Arijit Singh, Amitabh Bhattacharya", "Kesariya", "Arijit Singh", "any"),
    ("Tum Hi Ho", "Arijit Singh", "Tum Hi Ho", "Arijit Singh", "any"),
    ("Naatu Naatu (From \"RRR\")", "Rahul Sipligunj, Kaala Bhairava", "Naatu Naatu", "Rahul Sipligunj", "any"),
    ("Malare", "Vijay Yesudas", "Malare", "Vijay Yesudas", "any"),
    ("La Vie en rose", "Édith Piaf", "La vie en rose", "Edith Piaf", "latin"),
    ("Bésame Mucho", "Luis Miguel", "Bésame Mucho", "Luis Miguel", "latin"),
    ("Кино - Группа крови", "Kino", "Группа крови", "Кино", "cyrillic"),
    ("Tití Me Preguntó", "Bad Bunny", "Tití Me Preguntó", "Bad Bunny", "latin"),
    ("Africa (Official HD Video)", "TOTO", "Africa", "Toto", "latin"),
    ("Stressed Out [OFFICIAL VIDEO]", "twenty one pilots", "Stressed Out", "Twenty One Pilots", "latin"),
    ("Sweater Weather (Sped Up)", "The Neighbourhood", "Sweater Weather", "The Neighbourhood", "latin"),
    ("Mockingbird (Lyrics)", "Eminem", "Mockingbird", "Eminem", "latin"),
]


def truth_length(title: str, artist: str) -> float:
    """The length of the first timed lrclib record for the clean name, else of any record, or 0.
    (A player always knows the length; a song lrclib only has plain words for still has one.)"""
    res, _ok = lyrics._search(title, artist, 8.0)
    recs = [r for r in res if isinstance(r, dict) and lyrics._length(r) > 0]
    for rec in sorted(recs, key=lambda r: not r.get("syncedLyrics")):
        return lyrics._length(rec)
    return 0.0


def one(case, native: bool):
    messy, who, clean, real, _script = case
    length = truth_length(clean, real)
    lyrics._SESSION_CACHE.pop(lyrics._session_key(who, messy) + ("|native" if native else ""), None)
    began = time.monotonic()
    got = lyrics.fetch(messy, who, timeout=8.0, duration=length, native=native)
    took = time.monotonic() - began
    first = next((line for _w, line in got.lines if line.strip()), "") if got else ""
    return case, length, got, took, first


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # piped on Windows is cp1252
    native = "--native" in sys.argv
    with ThreadPoolExecutor(max_workers=6) as pool:
        rows = list(pool.map(lambda c: one(c, native), CASES))
    hits = timed = 0
    for (messy, who, _clean, _real, script), length, got, took, first in rows:
        ok = got is not None
        hits += ok
        timed += bool(got and got.synced)
        own = lyrictext.own_script_share([first]) if first else 0.0
        mark = "ok  " if ok else "MISS"
        print(f"{mark} {took:4.1f}s {'timed' if got and got.synced else 'plain' if got else '     '} "
              f"len {length:5.0f}  own {own:.1f}  {messy[:44]:44} | {who[:24]:24} | {first[:24]}")
    print(f"\n{hits}/{len(CASES)} found, {timed} timed ({'native' if native else 'latin'})")
    return 0 if hits == len(CASES) else 1


if __name__ == "__main__":
    raise SystemExit(main())
