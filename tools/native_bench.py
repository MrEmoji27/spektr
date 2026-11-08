"""How well romanised words come back in their own script, on real songs.

For each song below (titles and artists only) this asks lrclib.net
for every upload of the song, keeps one in the song's own script
and one in Latin letters of about the same length, lines the Latin
lines up with the native lines by time, converts them with
:mod:`spektr_audio.romantonative`, and scores the words. It also
tells whether :func:`guess_language` picked the right language for
each Latin upload.

A word counts when it matches exactly after Unicode NFC, and again
leniently, which also ignores the nukta and the
chandrabindu/anusvara, the two marks Latin cannot tell apart
(``hain``, ``hoon``, ``kahan``).

    python tools/native_bench.py
    python tools/native_bench.py --lang hi

Needs the network (lrclib.net only). Nothing is written to disk and
no lyrics are committed: they are fetched at run time and only the
scores are printed.
"""
from __future__ import annotations

import argparse
import bisect
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from spektr_audio import indic, lyrics, romantonative  # noqa: E402

#: (title, artist): well-known songs per language. Titles and
#: artists only; the words come from lrclib.net at run time.
SONGS = {
    "hi": [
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
    ],
    "bn": [
        ("Tumi Robe Nirowobe", "Arijit Singh"),
        ("Moner Manush", "Kumar Bishwajit"),
        ("Mon Jeta Chay", "Arijit Singh"),
        ("Bojhena She Bojhena", "Arijit Singh"),
        ("Haway Haway", "Arijit Singh"),
        ("Epar Opar", "Arijit Singh"),
        ("Ami Shei Manush Ta Ar Nei", "Arijit Singh"),
        ("Tumi Jake Bhalobasho", "Arijit Singh"),
        ("Brishti Bheja Raate", "Arijit Singh"),
        ("Tomar Khola Hawa", "Arijit Singh"),
        ("Chokh", "Arijit Singh"),
        ("Je Premer Gaan", "Arijit Singh"),
        ("Ami Shudhu Cheyechi Tomay", "Arijit Singh"),
        ("Tula Tula Bhasha", "Arijit Singh"),
        ("Kartik Calling Kartik", "Arijit Singh"),
    ],
    "ta": [
        ("Vaathi Coming", "Dhanush"),
        ("Rowdy Baby", "Dhanush"),
        ("Arabic Kuthu", "Anirudh Ravichander"),
        ("Halamithi Habibo", "Anirudh Ravichander"),
        ("Why This Kolaveri Di", "Dhanush"),
        ("Munbe Vaa", "Shreya Ghoshal"),
        ("Ennadi Mayavi", "Dhanush"),
        ("Oruthai Mattum", "Anirudh Ravichander"),
        ("Kan Chip Song", "Anirudh Ravichander"),
        ("Machi Song", "Anirudh Ravichander"),
        ("Oru Devathai", "K. S. Chithra"),
        ("Vaan Ennada Meedha", "Anirudh Ravichander"),
        ("Poongatru", "Anirudh Ravichander"),
        ("Aalaporan Tamilan", "Anirudh Ravichander"),
        ("Yean Indha Korona", "Anirudh Ravichander"),
    ],
    "te": [
        ("Butta Bomma", "Armaan Malik"),
        ("Naatu Naatu", "Kala Bhairava"),
        ("Ramuloo Ramulaa", "Anurag Kulkarni"),
        ("Sammajja Dasari", "Anurag Kulkarni"),
        ("Oorilo", "Siddhartha"),
        ("Aggiravvu", "Sid Sriram"),
        ("Maanasu Neeli Maapula", "S. P. Balasubrahmanyam"),
        ("Snehithuda", "S. P. Balasubrahmanyam"),
        ("Ye Kaimanchina", "S. P. Balasubrahmanyam"),
        ("Yelo Yelo", "Anurag Kulkarni"),
        ("Mangalya", "S. P. Balasubrahmanyam"),
        ("Kadhal", "S. P. Balasubrahmanyam"),
        ("Yemaina", "S. P. Balasubrahmanyam"),
        ("Jaya Jaya", "S. P. Balasubrahmanyam"),
        ("Hamsa Naava", "S. P. Balasubrahmanyam"),
    ],
    "ml": [
        ("Manikya Malaraya", "Vineeth Sreenivasan"),
        ("Premam", "Vineeth Sreenivasan"),
        ("Kana Kanum Po", "Shreya Ghoshal"),
        ("Kavitha", "Shreya Ghoshal"),
        ("Nila Nila", "Shreya Ghoshal"),
        ("Ee Ormakku", "Shreya Ghoshal"),
        ("Kutty", "Shreya Ghoshal"),
        ("Sundariye", "Shreya Ghoshal"),
        ("Karthavu Jeevitham", "Shreya Ghoshal"),
        ("Om", "Shreya Ghoshal"),
        ("Kaane Kaane", "Shreya Ghoshal"),
        ("Thirumoolam", "Shreya Ghoshal"),
        ("Halum", "Shreya Ghoshal"),
        ("Kaliyugam", "Shreya Ghoshal"),
        ("Vadam", "Shreya Ghoshal"),
    ],
    "pa": [
        ("High Rated Gabru", "Guru Randhawa"),
        ("Suit Suit", "Guru Randhawa"),
        ("Naach Meri Jaan", "Guru Randhawa"),
        ("Tere Bina", "Guru Randhawa"),
        ("Laung Laachi", "Neha Kakkar"),
        ("Kala Chashma", "Amar Sehmbi"),
        ("3 Peg", "Sharry Mann"),
        ("Yaar Ni Milya", "Yo Yo Honey Singh"),
        ("Manali", "Guru Randhawa"),
        ("Morni Banke", "Guru Randhawa"),
        ("Ishare Tere", "Guru Randhawa"),
        ("Nain Bengali", "Guru Randhawa"),
        ("Patola", "Guru Randhawa"),
        ("Same Girl", "Diljit Dosanjh"),
        ("Proper Patola", "Diljit Dosanjh"),
    ],
    "kn": [
        ("KGF Chapter 1", "Vijay Prakash"),
        ("Salaam Rocky Bhai", "Vijay Prakash"),
        ("Gali", "Vijay Prakash"),
        ("Irumbulle", "Vijay Prakash"),
        ("Shayad", "Vijay Prakash"),
        ("O Pendu", "Vijay Prakash"),
        ("Jaragidde", "Vijay Prakash"),
        ("Mezho", "Vijay Prakash"),
        ("Dada", "Vijay Prakash"),
        ("Bombshell", "Vijay Prakash"),
        ("Badri", "Vijay Prakash"),
        ("KGF", "Vijay Prakash"),
        ("Udhbhavane", "Vijay Prakash"),
        ("Kirik Party", "Vijay Prakash"),
        ("Kupwara", "Vijay Prakash"),
    ],
}

#: Two lines are the same line when their times are this close.
ALIGN_S = 2.5
#: Two uploads are the same recording when their lengths are this close.
LENGTH_S = 5.0

#: Each language's script block, for counting native letters.
_BLOCKS = {
    "hi": 0x0900, "mr": 0x0900,
    "bn": 0x0980, "pa": 0x0A00, "gu": 0x0A80, "or": 0x0B00,
    "ta": 0x0B80, "te": 0x0C00, "kn": 0x0C80, "ml": 0x0D00,
}


def _is_native_line(line: str, lang: str) -> bool:
    base = _BLOCKS.get(lang, 0x0900)
    return any(base <= ord(ch) <= base + 0x7F for ch in line)


def _kind(found, lang: str) -> str:
    """``native`` if most letters are in the song's script, ``latin`` if most are Latin."""
    native_letters = latin_letters = 0
    base = _BLOCKS.get(lang, 0x0900)
    for _when, line in found.lines:
        for ch in line:
            if base <= ord(ch) <= base + 0x7F:
                native_letters += 1
            elif indic.has_indic(ch):
                # Another Indian script: not this song's script, but
                # not Latin either (a Punjabi intro in Gurmukhi).
                pass
            elif "a" <= ch.lower() <= "z" and ch.isalpha():
                latin_letters += 1
    if native_letters > latin_letters and native_letters:
        return "native"
    if latin_letters > native_letters and latin_letters:
        return "latin"
    return "other"


def _overlap(native, lat) -> float:
    """How much the two uploads agree, in Latin letters: the share of the
    native lines' words (read back in Latin) that the Latin lines
    aligned by time also have. A wrong upload of the same title scores
    near zero; the real pair scores high."""
    native_lines = sorted((w, t) for w, t in native.lines if t.strip() and _is_native_line(t, "hi") or indic.has_indic(t))
    # For Hindi the overlap needs Devanagari lines only, as before; for
    # other scripts any Indic line is the native one. We keep the old
    # Devanagari filter for hi by rebuilding with the script check.
    # (Kept simple: all Indic lines are native here.)
    if not native_lines:
        return 0.0
    times = [w for w, _t in native_lines]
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
        want = _words(indic.transliterate(native_lines[best][1]).lower())
        got = _words(text.lower())
        if not want:
            continue
        words += len(want)
        hit += sum(1 for g, w in zip(got, want) if g == w)
    return hit / words if words else 0.0


def _pair(title: str, artist: str, lang: str):
    """One (native, Latin) pair of timed uploads of this song, or None.

    Several uploads can share a title and a singer, and lrclib is
    user-written: an upload can also have another song's words. So
    every native/Latin combination is tried and the pair whose
    words agree is kept; if none agree, there is no pair.
    """
    records, _ok = lyrics._search(title, artist, 8.0)
    native, latin = [], []
    for rec in records:
        # The record's own length: an artist in the native script
        # cannot be compared by letters, and then a close title and
        # the same length is what says it is this song.
        if not lyrics._same_song(rec, title, artist, lyrics._length(rec)):
            continue
        got = lyrics._from_payload(rec)
        if got is None or not got.synced or not any(t.strip() for _w, t in got.lines):
            continue
        kind = _kind(got, lang)
        if kind == "native":
            native.append(got)
        elif kind == "latin":
            latin.append(got)
    if not native or not latin:
        return None
    best = None
    for d in native:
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


#: The nukta and nasals in every Indian block, for the lenient score.
_DROP = set()
for _base in (0x0900, 0x0980, 0x0A00, 0x0A80, 0x0B00, 0x0B80, 0x0C00, 0x0C80, 0x0D00):
    _DROP.add(chr(_base + 0x01))
    _DROP.add(chr(_base + 0x02))
    _DROP.add(chr(_base + 0x3C))


def _lenient(word: str) -> str:
    """A word without its nukta and its nasal, for the lenient score."""
    return "".join(c for c in unicodedata.normalize("NFC", word) if c not in _DROP)


def _scores(pair, lang: str):
    """(lines, words, strict, lenient) for one pair: convert Latin, align by time."""
    native, lat = pair
    native_lines = sorted((w, t) for w, t in native.lines if t.strip() and _is_native_line(t, lang))
    if not native_lines:
        # For Hindi the old bench kept Devanagari lines only.
        if lang == "hi":
            native_lines = sorted((w, t) for w, t in native.lines if t.strip() and any("ऀ" <= ch <= "ॿ" for ch in t))
        if not native_lines:
            return 0, 0, 0, 0
    times = [w for w, _t in native_lines]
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
        want = _words(native_lines[best][1])
        got = _words(romantonative.to_native(text, lang))
        if not want:
            continue
        lines += 1
        words += len(want)
        for g, w in zip(got, want):
            strict += g == w
            lenient += _lenient(g) == _lenient(w)
    return lines, words, strict, lenient


def _one(song, lang: str):
    title, artist = song
    try:
        pair = _pair(title, artist, lang)
    except Exception as exc:  # noqa: BLE001 — one song must not stop the bench
        return song, None, None, None, f"error: {exc}"
    if pair is None:
        return song, None, None, None, None
    _native, lat = pair
    lang_lines = [t for _w, t in lat.lines]
    guess = romantonative.guess_language(lang_lines)
    score = _scores(pair, lang)
    return song, score, guess, guess == lang, None


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lang", help="one language only (e.g. hi)")
    args = parser.parse_args()

    langs = [args.lang] if args.lang else list(SONGS)
    total_lines = total_words = total_strict = total_lenient = 0
    total_pairs = total_songs = total_guessed = 0
    for lang in langs:
        songs = SONGS[lang]
        # One song at a time: lrclib answers in a different order under
        # load, and the pairs found must not depend on that.
        rows = [_one(song, lang) for song in songs]
        lang_lines = lang_words = lang_strict = lang_lenient = 0
        pairs = guessed = 0
        print(f"== {lang}: {len(songs)} songs ==")
        for (title, artist), score, guess, correct, err in rows:
            if score is None:
                if err:
                    print(f"ERROR    {title} | {artist} {err}")
                else:
                    print(f"NO PAIR  {title} | {artist}")
                continue
            pairs += 1
            guessed += bool(correct)
            lines, words, strict, lenient = score
            lang_lines += lines
            lang_words += words
            lang_strict += strict
            lang_lenient += lenient
            s = f"{strict / words * 100:.1f}%" if words else "-"
            l = f"{lenient / words * 100:.1f}%" if words else "-"
            if lang == "hi":
                print(f"{title[:38]:38} {lines:3} lines {words:4} words strict {s:>6} lenient {l:>6} "
                      f"hindi={guess == 'hi'} guess={guess}")
            else:
                print(f"{title[:38]:38} {lines:3} lines {words:4} words strict {s:>6} lenient {l:>6} "
                      f"guess={guess} correct={correct}")
        print(f"{pairs}/{len(songs)} songs had a real native/Latin pair")
        if lang_words:
            print(f"{lang} total: {lang_lines} aligned lines, {lang_words} words, "
                  f"strict {lang_strict / lang_words * 100:.1f}% "
                  f"({lang_strict}/{lang_words}), "
                  f"lenient {lang_lenient / lang_words * 100:.1f}% "
                  f"({lang_lenient}/{lang_words})")
            if pairs:
                print(f"{lang} language guess: {guessed}/{pairs} "
                      f"({guessed / pairs * 100:.1f}%)")
        total_lines += lang_lines
        total_words += lang_words
        total_strict += lang_strict
        total_lenient += lang_lenient
        total_pairs += pairs
        total_songs += len(songs)
        total_guessed += guessed
        print()
    print(f"{total_pairs}/{total_songs} songs had a real native/Latin pair")
    if total_words:
        print(f"total: {total_lines} aligned lines, {total_words} words, "
              f"strict {total_strict / total_words * 100:.1f}% "
              f"({total_strict}/{total_words}), "
              f"lenient {total_lenient / total_words * 100:.1f}% "
              f"({total_lenient}/{total_words})")
    if total_pairs:
        print(f"language guess: {total_guessed}/{total_pairs} "
              f"({total_guessed / total_pairs * 100:.1f}%)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
