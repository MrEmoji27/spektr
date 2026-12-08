"""The key line under a panel: each key a small cap in the accent, the words dim beside it.

"↑↓ choose · ←→ change · esc done" in, Textual markup out. A plain grey line read as one more
sentence of the explanation above it; the keys are what the eye looks for, so they stand out.
"""
from __future__ import annotations

NAMED = {"esc", "enter", "space", "tab", "shift", "ctrl", "del"}
SIGNS = set("↑↓←→⏎/")
CAP = "[b $text-accent on $accent-muted] {} [/]"
GAP = "  "


def _is_key(word: str, first: bool) -> bool:
    if word == "/":
        return first                     # "/ filter" is a key; "y / enter" is "or"
    # A one-letter word is a key only where a key stands, first in its part: "a downloaded one" is
    # words ("del remove a downloaded one" capped the "a", 2026-12-09).
    return word.lower() in NAMED or (len(word) == 1 and first) or all(ch in SIGNS for ch in word)


def hint(text: str) -> str:
    """``text`` as markup: parts split on " · ", keys capped, the rest left to the label's dim colour."""
    lines = []
    for line in text.split("\n"):
        parts = []
        for part in line.split("·"):
            words = part.split()
            out = []
            for i, word in enumerate(words):
                if _is_key(word, i == 0):
                    out.append(CAP.format(word))
                elif word == "/":
                    out.append("or")
                else:
                    out.append(word)
            if out:
                parts.append(" ".join(out))
        lines.append(GAP.join(parts))
    return "\n".join(lines)
