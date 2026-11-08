"""How well romanised Hindi comes back in Devanagari, on real songs.

For each song below (titles and artists only) this asks lrclib.net for
every upload of the song, keeps one in Devanagari and one in Latin
letters of about the same length, lines the Latin lines up with the
Devanagari lines by time, converts them with
:mod:`spektr_audio.devanagari`, and scores the words.

A word counts when it matches exactly after Unicode NFC, and again
leniently, which also ignores the nukta and the
chandrabindu/anusvara, the two marks Latin cannot tell apart
(``hain``, ``hoon``, ``kahan``).

    python tools/hindi_bench.py

Needs the network (lrclib.net only). Nothing is written to disk and
no lyrics are committed: they are fetched at run time and only the
scores are printed.
"""
from __future__ import annotations

import bisect
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from spektr_audio import devanagari, indic, lyrics  # noqa: E402

#: (title, artist): well-known Hindi film songs. Titles and artists
#: only; the words come from lrclib.net at run time.
SONGS = [
    ("Kesariya", "Arijit Singh"),
    ("Tum Hi Ho", "Arijit Singh"),
    ("Ae Dil Hai Mushkil", "Arijit Singh"),
    ("Channa Mereya", "Arijit Singh"),
    ("Kabira", "Arijit Singh"),
    ("Raataan Lambiyan", "Jubin Nautiyal"),
    ("Chaleya", "Arijit Singh"),
    ("Apna Bana Le", "Arijit Singh"),
    ("Kaun Tujhe", "Armaan Malik"),
    ("Agar Tum Saath Ho", "Arijit Singh"),
    ("Samjhawan", "Arijit Singh"),
    ("Janam Janam", "Arijit Singh"),
    ("Hamari Adhuri Kahani", "Arijit Singh"),
    ("Tera Ban Jaunga", "Kabir Singh"),
    ("Ve Maahi", "Arijit Singh"),
    ("Kal Ho Naa Ho", "Sonu Nigam"),
    ("Tumse Milke Dil Ka Hai Jo Haal", "Sonu Nigam"),
    ("Tujh Mein Rab Dikhta Hai", "Shreya Ghoshal"),
    ("Kuch Kuch Hota Hai", "Udit Narayan"),
    ("Lag Ja Gale", "Lata Mangeshkar"),
    ("Tera Hone Laga Hoon", "Atif Aslam"),
    ("Mile Ho Tumko", "Jubin Nautiyal"),
    ("Main Rang Sharbaton Ka", "Arijit Singh"),
    ("Gallan Goodiyaan", "Armaan Malik"),
    ("Zaalima", "Arijit Singh"),
    ("Sooraj Dooba Hai", "Arijit Singh"),
    ("Raabta", "Arijit Singh"),
    ("Milne Hai Mujhse Aayi", "Arijit Singh"),
    ("Ranjha", "B Praak"),
    ("Baarish", "Ashking"),
    ("Kya Hua Tera Wada", "Mohammed Rafi"),
    ("Mere Mehboob Qayamat Hogi", "Kishore Kumar"),
    ("O Mere Sona Re", "Kishore Kumar"),
    ("Aaj Kal Tere Mere Pyaar Ke Charche", "Mohammed Rafi"),
    ("Roop Tera Mastana", "Kishore Kumar"),
    ("Pyar Hua Iqrar Hua", "Mohammed Rafi"),
    ("Dil Kya Kare", "Kishore Kumar"),
    ("Yeh Dosti Humko", "Kishore Kumar"),
    ("Chaiyya Chaiyya", "Sukhwinder Singh"),
    ("Badtameez Dil", "Benny Dayal"),
]

#: Two lines are the same line when their times are this close.
ALIGN_S = 2.5
#: Two uploads are the same recording when their lengths are this close.
LENGTH_S = 5.0


def _kind(found) -> str:
    """``deva`` if most letters are Devanagari, ``latin`` if most are Latin.

    Other Indian scripts (Punjabi in Gurmukhi, for a Hindi song with a
    Punjabi intro) are neither: a Gurmukhi line is not a Devanagari
    line, however the words compare.
    """
    deva_letters = indic_letters = latin_letters = 0
    for _when, line in found.lines:
        for ch in line:
            if "ऀ" <= ch <= "ॿ":
                deva_letters += 1
            elif indic.has_indic(ch):
                indic_letters += 1
            elif "a" <= ch.lower() <= "z" and ch.isalpha():
                latin_letters += 1
    if deva_letters > latin_letters and deva_letters > indic_letters and deva_letters:
        return "deva"
    if latin_letters > deva_letters + indic_letters and latin_letters:
        return "latin"
    return "other"


def _is_deva(line: str) -> bool:
    return any("ऀ" <= ch <= "ॿ" for ch in line)


def _overlap(deva, lat) -> float:
    """How much the two uploads agree, in Latin letters: the share of the
    Devanagari lines' words (read back in Latin) that the Latin lines
    aligned by time also have. A wrong upload of the same title scores
    near zero; the real pair scores high."""
    deva_lines = sorted((w, t) for w, t in deva.lines if t.strip() and _is_deva(t))
    if not deva_lines:
        return 0.0
    times = [w for w, _t in deva_lines]
    words = hit = 0
    for when, text in lat.lines:
        if not text.strip():
            continue
        i = bisect.bisect_left(times, when)
        best = None
        for j in (i - 1, i):
            if 0 <= j < len(times) and (best is None or abs(times[j] - when) < abs(times[best] - when)):
                best = j
        if best is None or abs(times[best] - when) > ALIGN_S:
            continue
        want = _words(indic.transliterate(deva_lines[best][1]).lower())
        got = _words(text.lower())
        if not want:
            continue
        words += len(want)
        hit += sum(1 for g, w in zip(got, want) if g == w)
    return hit / words if words else 0.0


def _pair(title: str, artist: str):
    """One (Devanagari, Latin) pair of timed uploads of this song, or None.

    Several uploads can share a title and a singer, and lrclib is
    user-written: an upload can also have another song's words. So
    every Devanagari/Latin combination is tried and the pair whose
    words agree is kept; if none agree, there is no pair.
    """
    records, _ok = lyrics._search(title, artist, 8.0)
    deva, latin = [], []
    for rec in records:
        # The record's own length: an artist in Devanagari letters
        # cannot be compared by letters, and then a close title and
        # the same length is what says it is this song.
        if not lyrics._same_song(rec, title, artist, lyrics._length(rec)):
            continue
        got = lyrics._from_payload(rec)
        if got is None or not got.synced or not any(t.strip() for _w, t in got.lines):
            continue
        kind = _kind(got)
        if kind == "deva":
            deva.append(got)
        elif kind == "latin":
            latin.append(got)
    if not deva or not latin:
        return None
    best = None
    for d in deva:
        for lat in latin:
            if d.duration and lat.duration and abs(d.duration - lat.duration) > LENGTH_S:
                continue
            score = _overlap(d, lat)
            if best is None or score > best[0]:
                best = (score, d, lat)
    if best is None or best[0] < 0.15:
        return None
    return best[1], best[2]


def _words(text: str) -> list[str]:
    """The words of a line: split on spaces and hyphens, punctuation off
    the edges, NFC. A hyphenated word (``kuch-kuch``) is two words in
    both scripts, and the uploads hyphenate differently."""
    out = []
    for token in re.split(r"[\s\-/]+", text or ""):
        word = token.strip(".,;:!?()[]{}<>\"'“”‘’«»…॥।")
        if word:
            out.append(unicodedata.normalize("NFC", word))
    return out


def _lenient(word: str) -> str:
    """A word without its nukta and its nasal, for the lenient score."""
    return "".join(c for c in unicodedata.normalize("NFC", word) if c not in "़ंँ")


def _scores(pair):
    """(lines, words, strict, lenient) for one pair: convert Latin, align by time."""
    deva, lat = pair
    deva_lines = sorted((w, t) for w, t in deva.lines if t.strip() and _is_deva(t))
    if not deva_lines:
        return 0, 0, 0, 0
    times = [w for w, _t in deva_lines]
    lines = words = strict = lenient = 0
    for when, text in lat.lines:
        if not text.strip():
            continue
        i = bisect.bisect_left(times, when)
        best = None
        for j in (i - 1, i):
            if 0 <= j < len(times) and (best is None or abs(times[j] - when) < abs(times[best] - when)):
                best = j
        if best is None or abs(times[best] - when) > ALIGN_S:
            continue
        want = _words(deva_lines[best][1])
        got = _words(devanagari.to_devanagari(text))
        if not want:
            continue
        lines += 1
        words += len(want)
        for g, w in zip(got, want):
            strict += g == w
            lenient += _lenient(g) == _lenient(w)
    return lines, words, strict, lenient


def _one(song):
    title, artist = song
    try:
        pair = _pair(title, artist)
    except Exception as exc:  # noqa: BLE001 — one song must not stop the bench
        return song, None, f"error: {exc}"
    if pair is None:
        return song, None, None
    _deva, lat = pair
    hindi = devanagari.looks_hindi([t for _w, t in lat.lines])
    return song, _scores(pair), hindi


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    # One song at a time: lrclib answers in a different order under
    # load, and the pairs found must not depend on that.
    rows = [_one(song) for song in SONGS]
    total_lines = total_words = total_strict = total_lenient = 0
    pairs = 0
    for (title, artist), score, hindi in rows:
        if score is None:
            print(f"NO PAIR  {title} | {artist}")
            continue
        pairs += 1
        lines, words, strict, lenient = score
        total_lines += lines
        total_words += words
        total_strict += strict
        total_lenient += lenient
        s = f"{strict / words * 100:.1f}%" if words else "-"
        l = f"{lenient / words * 100:.1f}%" if words else "-"
        print(f"{title[:38]:38} {lines:3} lines {words:4} words strict {s:>6} lenient {l:>6} "
              f"hindi={hindi}")
    print(f"\n{pairs}/{len(SONGS)} songs had a real Devanagari/Latin pair")
    if total_words:
        print(f"total: {total_lines} aligned lines, {total_words} words, "
              f"strict {total_strict / total_words * 100:.1f}% "
              f"({total_strict}/{total_words}), "
              f"lenient {total_lenient / total_words * 100:.1f}% "
              f"({total_lenient}/{total_words})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
