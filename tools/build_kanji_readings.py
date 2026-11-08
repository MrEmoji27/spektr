"""Build spektr_audio/data/ja_kanji_readings.tsv.gz from JMdict and KANJIDIC2.

The sources are the EDRDG's JMdict and KANJIDIC2 (CC BY-SA 4.0), as JSON from the
jmdict-simplified project (github.com/scriptin/jmdict-simplified, releases:
jmdict-eng-<ver>.json and kanjidic2-en-<ver>.json). Download, unpack, then:

    python tools/build_kanji_readings.py JMDICT.json KANJIDIC2.json [--all]

Rows, tab separated, one kind a row:

    w  <written form>  <reading in hiragana>           a word as written (歩く, 君, 美しい)
    s  <stem>  <next kana>  <reading of the stem>      a verb or adjective before its ending:
                                                         the stem is what is written up to the
                                                         ending, "next kana" the letters that may
                                                         follow it ("" = any)
    k  <kanji>  <on reading>  <kun stem>               one kanji alone, the last resort

Common words only unless --all: lyrics rarely need the rare ones, and a phone keeps the table in
memory (common: about 2 MB of Python strings; all: ten times that).
"""
from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "spektr_audio" / "data" / "ja_kanji_readings.tsv.gz"

HAN = re.compile(r"[㐀-䶿一-鿿豈-﫿々]")
KANA = re.compile(r"^[ぁ-ゖァ-ヶー]+$")

# The kana a godan verb's last letter turns into, by that letter (and the っ/ん/い of the te form).
GODAN = {
    "う": "わいうえおっ", "く": "かきくけこい", "ぐ": "がぎぐげごい", "す": "さしすせそ",
    "つ": "たちつてとっ", "ぬ": "なにぬねのん", "ぶ": "ばびぶべぼん", "む": "まみむめもん",
    "る": "らりるれろっ",
}


# Song words JMdict ranks under another reading (空 is から there before そら), or leaves out of
# its common set. Picked by hand; a song is more often about the sky than about being empty.
PREFER = {
    "空": "そら", "街": "まち", "前": "まえ", "想い": "おもい", "詩": "うた", "本気": "ほんき",
    "貴方": "あなた", "貴女": "あなた", "強さ": "つよさ", "優しさ": "やさしさ", "温もり": "ぬくもり",
}
PREFER_STEMS = {("想", "わいうえおっ"): "おも", ("抱き締め", ""): "だきしめ", ("抱きしめ", ""): "だきしめ",
                ("行", "っ"): "い", ("煌め", "かきくけこい"): "きらめ"}


def hira(text: str) -> str:
    return "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in text)


def split_tail(form: str, reading: str) -> tuple[str, str, str] | None:
    """(stem, stem reading, kana tail) when ``form`` ends in kana its reading also ends in."""
    i = len(form)
    while i > 0 and not HAN.match(form[i - 1]):
        i -= 1
    if i == 0 or i == len(form):
        return None
    tail = hira(form[i:])
    if not reading.endswith(tail) or len(reading) <= len(tail):
        return None
    return form[:i], reading[: len(reading) - len(tail)], tail


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("jmdict")
    ap.add_argument("kanjidic")
    ap.add_argument("--all", action="store_true", help="rare words too")
    a = ap.parse_args()

    words: dict[str, tuple[int, str]] = {}          # form -> (rank, reading); lower rank wins
    stems: dict[tuple[str, str], tuple[int, str]] = {}
    jm = json.load(open(a.jmdict, encoding="utf-8"))
    for e in jm["words"]:
        pos = {p for s in e["sense"] for p in s.get("partOfSpeech", ())}
        for k in e["kanji"]:
            form = k["text"]
            if not HAN.search(form):
                continue
            # The first reading that applies to this form, a common one first.
            rd = [r for r in e["kana"] if "*" in r["appliesToKanji"] or form in r["appliesToKanji"]]
            if not rd:
                continue
            rd.sort(key=lambda r: not r["common"])
            r = rd[0]
            common = k["common"] and r["common"]
            if not common and not a.all:
                continue
            if "iK" in k.get("tags", ()) or "oK" in k.get("tags", ()) or "rK" in k.get("tags", ()):
                continue
            reading = hira(r["text"])
            if not KANA.match(reading):
                continue
            # A prefix or suffix (街 as がい, "street") loses to the word itself (街, まち).
            affix = bool(pos) and pos <= {"suf", "pref", "ctr", "n-suf", "n-pref"}
            rank = (0 if common else 2) + (1 if affix else 0)
            if form not in words or rank < words[form][0]:
                words[form] = (rank, reading)
            st = split_tail(form, reading)
            if st is None:
                continue
            stem, sread, tail = st
            last = tail[-1]
            if any(p.startswith("v5") for p in pos) and last in GODAN:
                key = (stem + tail[:-1], GODAN[last])
                val = sread + tail[:-1]
            elif any(p.startswith("v1") for p in pos) and last == "る":
                key, val = (stem + tail[:-1], ""), sread + tail[:-1]
            elif "adj-i" in pos and last == "い":
                key, val = (stem + tail[:-1], ""), sread + tail[:-1]
            else:
                continue
            if not key[0] or not HAN.search(key[0]):
                continue
            if key not in stems or rank < stems[key][0]:
                stems[key] = (rank, val)

    for form, reading in PREFER.items():
        words[form] = (-1, reading)
    for key, reading in PREFER_STEMS.items():
        stems[key] = (-1, reading)

    kanji: dict[str, tuple[str, str]] = {}
    kd = json.load(open(a.kanjidic, encoding="utf-8"))
    for c in kd["characters"]:
        rm = c.get("readingMeaning") or {}
        on = kun = ""
        for g in rm.get("groups", ()):
            for r in g["readings"]:
                if r["type"] == "ja_on" and not on:
                    on = hira(r["value"]).replace("-", "")
                elif r["type"] == "ja_kun" and not kun:
                    kun = r["value"].split(".")[0].replace("-", "")
        if on or kun:
            kanji[c["literal"]] = (on, kun)

    rows = [f"w\t{f}\t{r}" for f, (_k, r) in sorted(words.items())]
    rows += [f"s\t{s}\t{n}\t{r}" for (s, n), (_k, r) in sorted(stems.items())]
    rows += [f"k\t{c}\t{on}\t{kun}" for c, (on, kun) in sorted(kanji.items())]
    with gzip.open(OUT, "wt", encoding="utf-8", compresslevel=9) as f:
        f.write("\n".join(rows) + "\n")
    print(f"{len(words)} words, {len(stems)} stems, {len(kanji)} kanji -> {OUT} ({OUT.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
