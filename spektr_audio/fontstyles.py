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
    # Baloo for the Indian scripts the user picked by eye (2026-12-09): variable files at 600, the
    # weight of the previews; Tamil kept Mukta Malar, Urdu Cairo (Baloo Bhaijaan broke its letters).
    "rounded": {"latin": ("Comfortaa", 700), "arabic": ("Cairo", 400), "japanese": ("Zen Maru Gothic", 700),
                "devanagari": ("Baloo 2", 600), "bengali": ("Baloo Da 2", 600),
                "gujarati": ("Baloo Bhai 2", 600), "gurmukhi": ("Baloo Paaji 2", 600),
                "malayalam": ("Baloo Chettan 2", 600), "oriya": ("Baloo Bhaina 2", 600)},
    "serif": {"latin": ("Abril Fatface", 400), "devanagari": ("Tiro Devanagari Hindi", 400),
              "arabic": ("Noto Nastaliq Urdu", 400), "japanese": ("Kaisei Decol", 400)},
    "handwritten": {"latin": ("Patrick Hand", 400), "devanagari": ("Kalam", 700),
                    "arabic": ("Noto Nastaliq Urdu", 400), "japanese": ("Yusei Magic", 400)},
    "pixel": {"latin": ("Press Start 2P", 400), "japanese": ("DotGothic16", 400)},
}

#: One free face for each script the lyrics are turned into (romantonative.LANGS), the tablet's
#: first pick for it (EngineManager.kt SCRIPT_FONTS). Used where a style has no face of its own
#: for the script, and in the terminal style, which applies no font: Windows' own fallback
#: (Nirmala UI) squeezed Tamil in the terminal. Japanese, Chinese, Korean keep the system's
#: (5 MB and up a face).
NATIVE: dict = {
    "devanagari": ("Mukta", 700), "arabic": ("Cairo", 400), "bengali": ("Hind Siliguri", 700),
    "gurmukhi": ("Mukta Mahee", 700), "gujarati": ("Hind Vadodara", 700),
    "tamil": ("Mukta Malar", 700), "telugu": ("Baloo Tammudu 2", 400),
    "kannada": ("Baloo Tamma 2", 400), "malayalam": ("Manjari", 700),
    "sinhala": ("Noto Sans Sinhala", 400),
}

#: Scripts with no face shipped: Windows' own face for each (always there on Windows 10 and 11;
#: ``stage.styled`` checks it has the letters). Without one the line went to Segoe UI and the
#: system's fallback, sized by Segoe UI's line: Tibetan came out a third of the size (2026-12-08).
SYSTEM: dict = {
    "oriya": ("Nirmala UI", 700), "olchiki": ("Nirmala UI", 700), "thai": ("Leelawadee UI", 700),
    "lao": ("Leelawadee UI", 700), "khmer": ("Leelawadee UI", 700), "myanmar": ("Myanmar Text", 700),
    "tibetan": ("Microsoft Himalaya", 400), "ethiopic": ("Ebrima", 700), "thaana": ("MV Boli", 400),
    "georgian": ("Segoe UI", 700), "armenian": ("Segoe UI", 700),
}

#: Scripts told apart past the Indian blocks: (first, last, name).
_OTHER = ((0x0530, 0x058F, "armenian"), (0x0780, 0x07BF, "thaana"), (0x0E00, 0x0E7F, "thai"),
          (0x0E80, 0x0EFF, "lao"), (0x0F00, 0x0FFF, "tibetan"), (0x1000, 0x109F, "myanmar"),
          (0x10A0, 0x10FF, "georgian"), (0x1200, 0x139F, "ethiopic"), (0x1780, 0x17FF, "khmer"),
          (0x1C50, 0x1C7F, "olchiki"), (0x2D80, 0x2DDF, "ethiopic"), (0x1C90, 0x1CBF, "georgian"))

#: The files behind those faces, in spektr_audio/fonts (SIL OFL, OFL-faces.txt).
FILES = ("AbrilFatface-Regular.ttf", "Anton-Regular.ttf", "Cairo-Regular.ttf", "Comfortaa-Regular.ttf",
         "DelaGothicOne-Regular.ttf", "Kalam-Bold.ttf", "KaiseiDecol-Regular.ttf", "Mukta-Bold.ttf",
         "NotoNastaliqUrdu-Regular.ttf", "PatrickHand-Regular.ttf", "PressStart2P-Regular.ttf",
         "TiroDevanagariHindi-Regular.ttf", "YuseiMagic-Regular.ttf", "ZenMaruGothic-Bold.ttf",
         "BalooTamma2-Regular.ttf", "BalooTammudu2-Regular.ttf", "HindSiliguri-Bold.ttf",
         "HindVadodara-Bold.ttf", "Manjari-Bold.ttf", "MuktaMahee-Bold.ttf", "MuktaMalar-Bold.ttf",
         "NotoSansSinhala-Regular.ttf", "Baloo2-Regular.ttf", "BalooDa2-Regular.ttf", "BalooBhai2-Regular.ttf",
         "BalooPaaji2-Regular.ttf", "BalooChettan2-Regular.ttf", "BalooBhaina2-Regular.ttf",
         "DotGothic16-Regular.ttf")

#: Unicode blocks of the Indian scripts after Devanagari (and Sinhala), by first code point.
_BLOCKS = ((0x0980, "bengali"), (0x0A00, "gurmukhi"), (0x0A80, "gujarati"), (0x0B00, "oriya"),
           (0x0B80, "tamil"), (0x0C00, "telugu"), (0x0C80, "kannada"), (0x0D00, "malayalam"),
           (0x0D80, "sinhala"))

#: The modes whose words can be real text, and the styles each refuses, with the reason shown.
REFUSED: dict = {
    # Lyrics refused handwritten ("too thin at list size") and pixel ("too wide for a list") until
    # 2026-12-09: guesses, never asked for. The user: it should take most fonts. It takes all.
    "Lyrics": {},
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
        elif 0x0980 <= n <= 0x0DFF:
            return _BLOCKS[(n - 0x0980) // 0x80][1]
        elif 0x0600 <= n <= 0x06FF or 0x0750 <= n <= 0x077F or 0xFB50 <= n <= 0xFDFF or 0xFE70 <= n <= 0xFEFC:
            return "arabic"
        elif n >= 0x0530 and (name := next((k for a, b, k in _OTHER if a <= n <= b), None)):
            return name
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


def native(text: str, japanese: bool = False) -> tuple | None:
    """``(family, weight)`` of the script's own face: shipped (``NATIVE``), else Windows' own
    (``SYSTEM``); None: the system's fallback."""
    kind = script(text, japanese)
    return NATIVE.get(kind) or SYSTEM.get(kind)


def label(style: str, mode: str = "") -> str:
    """A style as the settings name it, with why the mode on screen will not take it."""
    why = refusal(style, mode) if mode in REFUSED else ""
    name = style[len(ownfonts.PREFIX):] + " (your file)" if style.startswith(ownfonts.PREFIX) else style
    return f"{name} (not in {mode}: {why})" if why else name
