"""The font styles: a few plain names, a face for each script, and where each may be used.

Pick a style, not a font: spektr takes the face that has the song's letters. ``terminal`` is the
grid's own letters. A mode that a style does not suit refuses it and says why."""
from __future__ import annotations

from . import ownfonts

STYLES = ("clean", "bold", "rounded", "serif", "handwritten", "pixel", "terminal")
LYRIC_DEFAULT, TTY_DEFAULT = "clean", "pixel"

#: style -> script -> (family, weight). A script missing here is written in Clean (the system's face).
FACES: dict = {
    "clean": {},
    "bold": {"latin": ("Anton", 400), "devanagari": ("Mukta", 700), "arabic": ("Cairo", 800),
             "japanese": ("Dela Gothic One", 400)},
    "rounded": {"latin": ("Comfortaa", 700), "arabic": ("Cairo", 400), "japanese": ("Zen Maru Gothic", 700)},
    "serif": {"latin": ("Abril Fatface", 400), "devanagari": ("Tiro Devanagari Hindi", 400),
              "arabic": ("Noto Nastaliq Urdu", 400), "japanese": ("Kaisei Decol", 400)},
    "handwritten": {"latin": ("Patrick Hand", 400), "devanagari": ("Kalam", 700),
                    "arabic": ("Noto Nastaliq Urdu", 400), "japanese": ("Yusei Magic", 400)},
    "pixel": {"latin": ("Press Start 2P", 400)},
}

#: The files behind those faces, in spektr_audio/fonts (SIL OFL, OFL-faces.txt).
FILES = ("AbrilFatface-Regular.ttf", "Anton-Regular.ttf", "Cairo-Regular.ttf", "Comfortaa-Regular.ttf",
         "DelaGothicOne-Regular.ttf", "Kalam-Bold.ttf", "KaiseiDecol-Regular.ttf", "Mukta-Bold.ttf",
         "NotoNastaliqUrdu-Regular.ttf", "PatrickHand-Regular.ttf", "PressStart2P-Regular.ttf",
         "TiroDevanagariHindi-Regular.ttf", "YuseiMagic-Regular.ttf", "ZenMaruGothic-Bold.ttf")

#: The modes whose words can be real text, and the styles each refuses, with the reason shown.
REFUSED: dict = {
    "Lyrics": {"handwritten": "too thin at list size", "pixel": "too wide for a list"},
    "Lyric Line": {},
    "TTY": {s: "TTY is a terminal" for s in ("bold", "rounded", "serif", "handwritten")},
}


def refusal(style: str, mode: str) -> str:
    """Why ``mode`` will not take ``style``; "" when it will. A ``file:`` style is one of the
    user's own fonts (ownfonts.py): Lyrics and Lyric Line take any, TTY only one width a letter."""
    if style == "terminal":
        return ""
    if mode not in REFUSED:
        return "this mode draws its own letters"
    if style.startswith(ownfonts.PREFIX):
        own = ownfonts.find(style)
        if own is None:
            return "the file is not in the fonts folder"
        return "not monospaced" if mode == "TTY" and not own.mono else ""
    return REFUSED[mode].get(style, "")


def offered(mode: str) -> tuple:
    """The styles ``mode`` takes, in the usual order, then the user's own fonts it takes."""
    own = tuple(f.style for f in ownfonts.scan())
    return tuple(s for s in STYLES + own if not refusal(s, mode))


def effective(style: str, mode: str) -> str:
    """The style ``mode`` really draws when ``style`` is chosen: a refused one becomes Clean."""
    if not refusal(style, mode):
        return style
    return "clean" if mode in REFUSED else "terminal"


def script(text: str, japanese: bool = False) -> str:
    """The script that decides ``text``'s face. ``japanese``: the song is, so bare kanji are too."""
    kanji = False
    latin = True
    for ch in text:
        n = ord(ch)
        if 0x3040 <= n <= 0x30FF or 0xFF66 <= n <= 0xFF9F:
            return "japanese"
        if 0x3400 <= n <= 0x9FFF:
            kanji, latin = True, False
        elif 0x0900 <= n <= 0x097F:
            return "devanagari"
        elif 0x0600 <= n <= 0x06FF or 0x0750 <= n <= 0x077F:
            return "arabic"
        elif n >= 0x0250 and ch.isalpha():
            latin = False
    if kanji and japanese:
        return "japanese"
    return "latin" if latin else "other"


def face(style: str, text: str, mode: str, japanese: bool = False) -> tuple | None:
    """``(family, weight)`` for ``text``, or None: write it in Clean."""
    if style.startswith(ownfonts.PREFIX):
        own = ownfonts.find(style) if not refusal(style, mode) else None
        if own is not None:
            return own.family, own.weight     # every script; stage falls back where it has none
        style = effective(style, mode)
    kind = script(text, japanese)
    if mode == "Lyrics" and style == "bold" and kind == "japanese":
        return None                       # Dela Gothic runs into blobs at list size
    return FACES.get(effective(style, mode), {}).get(kind)


def label(style: str, mode: str = "") -> str:
    """A style as the settings name it, with why the mode on screen will not take it."""
    why = refusal(style, mode) if mode in REFUSED else ""
    name = style[len(ownfonts.PREFIX):] + " (your file)" if style.startswith(ownfonts.PREFIX) else style
    return f"{name} (not in {mode}: {why})" if why else name
