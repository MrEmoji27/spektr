"""Right-to-left lines for a terminal that has no bidi of its own.

A terminal draws code points left to right, one after another, and most do not join Arabic
letters. So a line in Arabic, Persian or Urdu comes out backwards and in loose letters. This
module does the two jobs by hand, the old way: each letter is swapped for its joined form
(the Unicode presentation forms, read out of ``unicodedata``, no table typed in) and the line
is turned around, letter group by letter group, with runs of Latin letters and digits kept in
their own order. The result is a string to print left to right that reads right to left.
"""

from __future__ import annotations

import unicodedata
from functools import lru_cache

_FORMS = ("isolated", "final", "initial", "medial")


@lru_cache(maxsize=1)
def _tables() -> tuple[dict[tuple[str, str], str], dict[tuple[str, str], str]]:
    """(letter, form) -> presentation form, and (lam + alef, form) -> the ligature."""
    one: dict[tuple[str, str], str] = {}
    two: dict[tuple[str, str], str] = {}
    for cp in list(range(0xFB50, 0xFE00)) + list(range(0xFE70, 0xFEFF)):
        d = unicodedata.decomposition(chr(cp))
        if not d.startswith("<"):
            continue
        tag, _, rest = d.partition(" ")
        form = tag.strip("<>")
        if form not in _FORMS:
            continue
        base = "".join(chr(int(h, 16)) for h in rest.split())
        if len(base) == 1:
            one.setdefault((base, form), chr(cp))
        elif len(base) == 2 and base[0] == "ل":
            two.setdefault((base, form), chr(cp))
    return one, two


def _dual(ch: str) -> bool:
    """Joins on both sides: it has an initial form."""
    return (ch, "initial") in _tables()[0]


def _joins(ch: str) -> bool:
    """Joins to the letter before it at least: it has a final form."""
    return (ch, "final") in _tables()[0]


def _mark(ch: str) -> bool:
    return unicodedata.category(ch) in ("Mn", "Me")


def is_rtl(ch: str) -> bool:
    return unicodedata.bidirectional(ch) in ("R", "AL")


def has_rtl(text: str) -> bool:
    return any(is_rtl(c) for c in text or "")


def shape(text: str) -> str:
    """Arabic letters in their joined forms, still in reading order."""
    one, two = _tables()
    chars = list(text)
    letters = [i for i, c in enumerate(chars) if not _mark(c)]
    out = list(chars)
    skip: set[int] = set()
    for n, i in enumerate(letters):
        if i in skip:
            continue
        c = chars[i]
        if not _joins(c):
            continue
        prev = chars[letters[n - 1]] if n > 0 else ""
        before = bool(prev) and _dual(prev) and letters[n - 1] not in skip
        nxt_i = letters[n + 1] if n + 1 < len(letters) else -1
        nxt = chars[nxt_i] if nxt_i >= 0 else ""
        if c == "ل" and nxt and ("ل" + nxt, "isolated") in two:
            lig = two.get(("ل" + nxt, "final" if before else "isolated"))
            if lig:
                out[i], out[nxt_i] = lig, ""
                skip.add(nxt_i)
                continue
        after = _dual(c) and bool(nxt) and _joins(nxt)
        form = ("medial" if after else "final") if before else ("initial" if after else "isolated")
        out[i] = one.get((c, form)) or one.get((c, "isolated")) or c
    return "".join(out)


def _groups(text: str) -> list[str]:
    """A letter with the marks riding on it."""
    out: list[str] = []
    for c in text:
        if out and _mark(c):
            out[-1] += c
        else:
            out.append(c)
    return out


def _strong(g: str) -> int:
    """1 left to right (Latin, digits), -1 right to left, 0 neutral (spaces, punctuation)."""
    bd = unicodedata.bidirectional(g[0])
    if bd in ("L", "EN", "AN"):
        return 1
    if bd in ("R", "AL"):
        return -1
    return 0


_MIRROR = str.maketrans("()[]{}<>«»", ")(][}{><»«")


@lru_cache(maxsize=512)
def visual(text: str) -> str:
    """The line as a left-to-right terminal must print it to read right to left. A line with no
    right-to-left letter comes back as it was."""
    if not has_rtl(text):
        return text
    groups = _groups(shape(text))
    dirs = [_strong(g) for g in groups]
    # The line's own direction is its first strong letter's (a Latin line with one Arabic word
    # stays left to right). A neutral between two letters of one direction goes with them; any
    # other takes the line's direction.
    base = next((d for d in dirs if d), -1)
    for i, d in enumerate(dirs):
        if d == 0:
            before = next((dirs[j] for j in range(i - 1, -1, -1) if dirs[j] in (1, -1)), base)
            after = next((dirs[j] for j in range(i + 1, len(dirs)) if dirs[j] in (1, -1)), base)
            dirs[i] = 2 if before == after == 1 else (-2 if before == after == -1 else 2 * base)
    runs: list[tuple[bool, list[str]]] = []
    for g, d in zip(groups, dirs):
        ltr = d > 0
        if runs and runs[-1][0] == ltr:
            runs[-1][1].append(g)
        else:
            runs.append((ltr, [g]))
    out: list[str] = []
    for ltr, run in (reversed(runs) if base < 0 else runs):
        out.append("".join(run) if ltr else "".join(reversed(run)).translate(_MIRROR))
    return "".join(out)
