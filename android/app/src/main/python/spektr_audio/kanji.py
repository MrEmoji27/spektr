"""Japanese kanji written in kana, so a line can be read in Latin letters.

A real reader of Japanese needs a dictionary and a grammar; this is the small honest version. It
walks the line, and at each kanji takes the longest thing the table knows:

- a word as written (君, 夜空, 美しい): its reading;
- a verb or adjective stem (歩 before い/か/き/く/け/こ, 食べ before anything): the stem's reading,
  and the kana after it ride along as the ending (歩いて is あるいて);
- one kanji alone, the last resort: its kun reading before kana, else its on reading.

Words come out apart, and a particle right after a noun is its own word, so 君の声が is
"きみ の こえ が", which :func:`romanise.kana` turns into "kimi no koe ga". A kanji with no reading
at all makes the whole line None: half a line in Latin reads worse than none.

The table is ``data/ja_kanji_readings.tsv.gz``, built by ``tools/build_kanji_readings.py`` from
the EDRDG's JMdict and KANJIDIC2 (CC BY-SA 4.0): common words only, about 18,000, plus 2,000
stems and 10,000 single kanji. Read once, on the first Japanese line.
"""
from __future__ import annotations

import gzip
import re
from functools import lru_cache
from pathlib import Path

_DATA = Path(__file__).resolve().parent / "data" / "ja_kanji_readings.tsv.gz"

_HAN = re.compile("[㐀-䶿一-鿿豈-﫿々]")
_KANA_CH = re.compile("[ぁ-ゖァ-ヶー]")
_REPEAT = "々"

#: Particles split off the kana after a noun, longest first.
_PARTICLES = ("から", "まで", "より", "の", "を", "が", "は", "に", "へ", "と", "で", "も", "や", "ね", "よ")


def _hira(text: str) -> str:
    return "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in text)


@lru_cache(maxsize=1)
def _table() -> tuple[dict, dict, dict, int]:
    """(words, stems, kanji, longest key): stems maps a stem to [(next kana, reading)]."""
    words: dict[str, str] = {}
    stems: dict[str, list[tuple[str, str]]] = {}
    kanji: dict[str, tuple[str, str]] = {}
    longest = 1
    try:
        with gzip.open(_DATA, "rt", encoding="utf-8") as f:
            for line in f:
                p = line.rstrip("\n").split("\t")
                if p[0] == "w" and len(p) == 3:
                    words[p[1]] = p[2]
                    longest = max(longest, len(p[1]))
                elif p[0] == "s" and len(p) == 4:
                    stems.setdefault(p[1], []).append((p[2], p[3]))
                    longest = max(longest, len(p[1]))
                elif p[0] == "k" and len(p) == 4:
                    kanji[p[1]] = (p[2], p[3])
    except OSError:
        pass
    return words, stems, kanji, longest


def has_kanji(text: str) -> bool:
    return bool(_HAN.search(text or ""))


def _kana_run(text: str, i: int) -> int:
    j = i
    while j < len(text) and _KANA_CH.match(text[j]):
        j += 1
    return j


def _match(text: str, i: int):
    """The longest known thing at ``i``: (length, reading, "w" | "s"), or None."""
    words, stems, _kanji, longest = _table()
    n = len(text)
    for size in range(min(longest, n - i), 0, -1):
        piece = text[i:i + size]
        nxt = text[i + size] if i + size < n else ""
        # The stem whose allowed endings fit, the narrowest first (行 before っ is 行く's, not 行う's).
        fits = [(len(follow) if follow else 99, reading) for follow, reading in stems.get(piece, ())
                if (not follow and (not nxt or _KANA_CH.match(nxt))) or (nxt and nxt in follow)]
        if fits:
            return size, min(fits)[1], "s"
        if piece in words:
            return size, words[piece], "w"
    return None


def _split_particle(run: str) -> list[str]:
    for p in _PARTICLES:
        if run.startswith(p):
            rest = run[len(p):]
            return [p] + ([rest] if rest else [])
    return [run]


def to_kana(text: str) -> str | None:
    """``text`` with its kanji in hiragana and its words apart, or None when a kanji is unknown."""
    if not text or not has_kanji(text):
        return text
    _w, _s, kanji, _l = _table()
    out: list[str] = []
    prev = ""                          # the last kanji token's reading, for 々
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if _HAN.match(ch):
            got = _match(text, i)
            if got is not None:
                size, reading, kind = got
                i += size
                if kind == "s":
                    j = _kana_run(text, i)
                    out.append(reading + _hira(text[i:j]))
                    i = j
                else:
                    out.append(reading)
                    if text[i - 1:i] and _HAN.match(text[i - 1]):
                        j = _kana_run(text, i)
                        if j > i:
                            out.extend(_split_particle(_hira(text[i:j])))
                            i = j
                prev = reading
                continue
            if ch == _REPEAT and prev:
                out[-1] = out[-1] + prev if out else prev
                i += 1
                continue
            on, kun = kanji.get(ch, ("", ""))
            nxt = text[i + 1] if i + 1 < n else ""
            if nxt and _KANA_CH.match(nxt) and kun:
                j = _kana_run(text, i + 1)
                out.append(kun + _hira(text[i + 1:j]))
                prev, i = kun, j
                continue
            reading = on or kun
            if not reading:
                return None
            out.append(reading)
            prev = reading
            i += 1
            continue
        if _KANA_CH.match(ch):
            j = _kana_run(text, i)
            out.append(text[i:j])
            i = j
            continue
        # Anything else (a space, Latin, a mark) stands as it is, between words.
        j = i
        while j < n and not _HAN.match(text[j]) and not _KANA_CH.match(text[j]):
            j += 1
        piece = text[i:j].strip()
        if piece:
            out.append(piece)
        i = j
    return " ".join(t for t in out if t)
