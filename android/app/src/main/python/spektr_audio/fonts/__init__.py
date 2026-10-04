"""Art fonts for Lyric Line: FIGlet (.flf, .tlf) and TheDraw (.tdf) files, built in or the user's own."""

from __future__ import annotations

import io
import re
import struct
import unicodedata
import zipfile
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent

FONTS: dict[str, tuple[str, str]] = {
    "colossal": ("Colossal", "colossal.flf"),
    "cyberlarge": ("Cyberlarge", "cyberlarge.flf"),
    "def-leppard": ("Def Leppard", "def-leppard.flf"),
    "delta-corps-priest-1": ("Delta Corps Priest 1", "delta-corps-priest-1.flf"),
    "dos-rebel": ("DOS Rebel", "dos-rebel.flf"),
    "electronic": ("Electronic", "electronic.flf"),
    "shaded-blocky": ("Shaded Blocky", "shaded-blocky.flf"),
    "ansi-shadow": ("ANSI Shadow", "ansi-shadow.flf"),
    "ansi-compact": ("ANSI Compact", "ansi-compact.flf"),
    "slant-relief": ("Slant Relief", "slant-relief.flf"),
    "terrace": ("Terrace", "terrace.flf"),
    "future-smooth": ("Future Smooth", "future-smooth.tlf"),
    "acidtronics": ("Acidtronics", "acidtronics.tdf"),
    "kban": ("Kban", "kban.flf"),
    "rubifont": ("RubiFont", "rubifont.flf"),
    "pagga": ("Pagga", "pagga.flf"),
    "sub-zero": ("Sub-Zero", "sub-zero.flf"),
}

BANNER_FONTS: dict[str, tuple[str, str]] = {
    "banner": ("Banner", "banner.flf"),
    "banner3": ("Banner 3", "banner3.flf"),
    "big": ("Big", "big.flf"),
    "block": ("Block", "block.flf"),
    "bubble": ("Bubble", "bubble.flf"),
    "bulbhead": ("Bulbhead", "bulbhead.flf"),
    "chunky": ("Chunky", "chunky.flf"),
    "computer": ("Computer", "computer.flf"),
    "contoured": ("Contoured", "contoured.flf"),
    "contrast": ("Contrast", "contrast.flf"),
    "cybermedium": ("Cyber Medium", "cybermedium.flf"),
    "cyberpunk": ("Cyberpunk", "cyberpunk.flf"),
    "decimal": ("Decimal", "decimal.flf"),
    "diamond": ("Diamond", "diamond.flf"),
    "digital": ("Digital", "digital.flf"),
    "doh": ("Doh", "doh.flf"),
    "doom": ("Doom", "doom.flf"),
    "dotmatrix": ("Dotmatrix", "dotmatrix.flf"),
    "double": ("Double", "double.flf"),
    "doublewidth": ("Doublewidth", "doublewidth.flf"),
    "drpepper": ("Dr Pepper", "drpepper.flf"),
    "dwhistled": ("DWhistled", "dwhistled.flf"),
    "eftifont": ("Eftifont", "eftifont.flf"),
    "eftitall": ("Eftitall", "eftitall.flf"),
    "elite": ("Elite", "elite.flf"),
    "epic": ("Epic", "epic.flf"),
    "fender": ("Fender", "fender.flf"),
    "figlet": ("Figlet", "figlet.flf"),
    "fire": ("Fire", "fire.flf"),
    "flipped": ("Flipped", "flipped.flf"),
    "flower": ("Flower", "flower.flf"),
    "foam": ("Foam", "foam.flf"),
    "fraktur": ("Fraktur", "fraktur.flf"),
    "french": ("French", "french.flf"),
    "frosty": ("Frosty", "frosty.flf"),
    "fullwidth": ("Fullwidth", "fullwidth.flf"),
    "galaxy": ("Galaxy", "galaxy.flf"),
    "galactic": ("Galactic", "galactic.flf"),
    "ghost": ("Ghost", "ghost.flf"),
    "ghoulish": ("Ghoulish", "ghoulish.flf"),
    "giant": ("Giant", "giant.flf"),
    "goofy": ("Goofy", "goofy.flf"),
    "gothic": ("Gothic", "gothic.flf"),
    "graceful": ("Graceful", "graceful.flf"),
    "greek": ("Greek", "greek.flf"),
    "groovy": ("Groovy", "groovy.flf"),
    "gscript": ("Gscript", "gscript.flf"),
    "gsoul": ("Gsoul", "gsoul.flf"),
    "gutenberg": ("Gutenberg", "gutenberg.flf"),
    "gypsy": ("Gypsy", "gypsy.flf"),
    "handstroke": ("Handstroke", "handstroke.flf"),
    "hard": ("Hard", "hard.flf"),
    "harlow": ("Harlow", "harlow.flf"),
    "harper": ("Harper", "harper.flf"),
    "harsh": ("Harsh", "harsh.flf"),
    "heftie": ("Heftie", "heftie.flf"),
    "helios": ("Helios", "helios.flf"),
    "herculesi": ("Herculesi", "herculesi.flf"),
    "hercules": ("Hercules", "hercules.flf"),
    "hermes": ("Hermes", "hermes.flf"),
    "hero": ("Hero", "hero.flf"),
    "high": ("High", "high.flf"),
    "hill": ("Hill", "hill.flf"),
    "hisownine": ("Hisownine", "hisownine.flf"),
    "hollow": ("Hollow", "hollow.flf"),
    "hollywood": ("Hollywood", "hollywood.flf"),
    "hong": ("Hong", "hong.flf"),
    "honk": ("Honk", "honk.flf"),
    "horizontal": ("Horizontal", "horizontal.flf"),
    "horror": ("Horror", "horror.flf"),
    "horses": ("Horses", "horses.flf"),
    "hot": ("Hot", "hot.flf"),
    "hudson": ("Hudson", "hudson.flf"),
    "huge": ("Huge", "huge.flf"),
    "humanist": ("Humanist", "humanist.flf"),
    "humble": ("Humble", "humble.flf"),
    "humongous": ("Humongous", "humongous.flf"),
    "hunger": ("Hunger", "hunger.flf"),
    "hurleys": ("Hurleys", "hurleys.flf"),
    "hurrah": ("Hurrah", "hurrah.flf"),
    "hurry": ("Hurry", "hurry.flf"),
    "hush": ("Hush", "hush.flf"),
    "husky": ("Husky", "husky.flf"),
    "hyper": ("Hyper", "hyper.flf"),
}

SPACE = ord(" ")

_TWINS = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "…": "..."})

_EQUAL, _LOWLINE, _HIERARCHY, _PAIR, _BIGX, _HARDBLANK = 1, 2, 4, 8, 16, 32
_KERN, _SMUSH = 64, 128
_BORDERS = "|/\\[]{}()<>"
_CLASSES = ("|", "/\\", "[]", "{}", "()", "<>")
_REQUIRED = tuple(range(32, 127)) + (196, 214, 220, 228, 246, 252, 223)

_CGA = (
    (0, 0, 0), (0, 0, 170), (0, 170, 0), (0, 170, 170), (170, 0, 0), (170, 0, 170),
    (170, 85, 0), (170, 170, 170), (85, 85, 85), (85, 85, 255), (85, 255, 85),
    (85, 255, 255), (255, 85, 85), (255, 85, 255), (255, 255, 85), (255, 255, 255),
)
_CP437 = bytes(range(256)).decode("cp437")


@dataclass(frozen=True)
class Art:
    """A row of words drawn in a font: characters, how bright each is, and which letter owns each column."""

    chars: np.ndarray
    ink: np.ndarray
    owner: np.ndarray

    @property
    def height(self) -> int:
        return int(self.chars.shape[0])

    @property
    def width(self) -> int:
        return int(self.chars.shape[1])


def _trim(chars: np.ndarray, ink: np.ndarray, owner: np.ndarray) -> Art | None:
    """The art with blank rows and columns cut from every edge, or None if nothing is left."""
    used = chars != SPACE
    rows, cols = np.flatnonzero(used.any(axis=1)), np.flatnonzero(used.any(axis=0))
    if not len(rows):
        return None
    ys, xs = slice(rows[0], rows[-1] + 1), slice(cols[0], cols[-1] + 1)
    return Art(chars[ys, xs], ink[ys, xs], owner[xs])


def _drawable(cells) -> bool:
    return any(c.strip() for c in cells)


class Figlet:
    """A FIGlet or TOIlet font: glyphs as rows of text, joined by the font's own layout rules."""

    def __init__(self, raw: bytes):
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.removeprefix(b"\xef\xbb\xbf").decode("latin-1")
        lines = text.splitlines()
        head = lines[0].split()
        if not head or not head[0].startswith(("flf2a", "tlf2a")):
            raise ValueError("not a FIGlet font")
        self.hardblank = head[0][5:6] or None
        self.height = int(head[1])
        old = int(head[4])
        full = int(head[7]) if len(head) > 7 else None
        if full is None:
            full = _KERN if old == 0 else 0 if old < 0 else (old & 31) | _SMUSH
        self.layout = full & (63 | _KERN | _SMUSH)
        self.glyphs: dict[str, list[str]] = {}
        at = 1 + int(head[5])
        for code in _REQUIRED:
            glyph, at = self._take(lines, at)
            if glyph is None:
                return
            self.glyphs[chr(code)] = glyph
        while at < len(lines):
            tag = lines[at].split()
            code = _code(tag[0]) if tag else None
            glyph, at = self._take(lines, at + 1)
            if code is None or glyph is None:
                return
            if 0 <= code < 0x110000:
                self.glyphs[chr(code)] = glyph

    def _take(self, lines: list[str], at: int) -> tuple[list[str] | None, int]:
        block = lines[at : at + self.height]
        if len(block) < self.height:
            return None, at
        first = block[0].rstrip()
        mark = first[-1:] if first else ""
        rows = []
        for i, line in enumerate(block):
            s = line.rstrip()
            for _ in range(2 if i == self.height - 1 else 1):
                if mark and s.endswith(mark):
                    s = s[:-1]
            rows.append(s)
        width = max(len(s) for s in rows)
        return [s.ljust(width) for s in rows], at + self.height

    def has(self, ch: str) -> bool:
        glyph = self.glyphs.get(ch)
        if glyph is None:
            return False
        return ch == " " or _drawable(s.replace(self.hardblank or "\0", " ") for s in glyph)

    def _smush(self, left: str, right: str, wl: int, wr: int) -> str | None:
        if left == " ":
            return right
        if right == " ":
            return left
        if wl < 2 or wr < 2 or not self.layout & _SMUSH:
            return None
        hb = self.hardblank
        rules = self.layout & 63
        if not rules:
            return right if left == hb else left if right == hb else right
        if rules & _HARDBLANK and left == hb and right == hb:
            return left
        if hb is not None and hb in (left, right):
            return None
        if rules & _EQUAL and left == right:
            return left
        if rules & _LOWLINE:
            if left == "_" and right in _BORDERS:
                return right
            if right == "_" and left in _BORDERS:
                return left
        if rules & _HIERARCHY:
            for i, cls in enumerate(_CLASSES):
                later = "".join(_CLASSES[i + 1 :])
                if left in cls and right in later:
                    return right
                if right in cls and left in later:
                    return left
        if rules & _PAIR and left + right in ("[]", "][", "{}", "}{", "()", ")("):
            return "|"
        if rules & _BIGX:
            if left == "/" and right == "\\":
                return "|"
            if left == "\\" and right == "/":
                return "Y"
            if left == ">" and right == "<":
                return "X"
        return None

    def _overlap(self, rows: list[str], glyph: list[str], wl: int) -> int:
        width, wr = len(rows[0]), len(glyph[0])
        if not width or not self.layout & (_KERN | _SMUSH):
            return 0
        best = wr
        for left, right in zip(rows, glyph):
            a, b = left.rstrip(" "), right.lstrip(" ")
            amount = (width - len(a)) + (wr - len(b))
            if a and b and self.layout & _SMUSH and self._smush(a[-1], b[0], wl, wr) is not None:
                amount += 1
            best = min(best, amount)
        return min(best, width)

    def render(self, text: str) -> Art | None:
        rows = [""] * self.height
        owner: list[int] = []
        wl = 0
        for k, ch in enumerate(text):
            glyph = self.glyphs[ch]
            wr = len(glyph[0])
            start = len(rows[0]) - self._overlap(rows, glyph, wl)
            joined = []
            for left, right in zip(rows, glyph):
                out = list(left.ljust(start + wr))
                for i, c in enumerate(right):
                    cur = out[start + i]
                    out[start + i] = c if cur == " " else cur if c == " " else self._smush(cur, c, wl, wr) or c
                joined.append("".join(out))
            rows = joined
            owner = owner[:start] + [k] * wr
            wl = wr
        if self.hardblank:
            rows = [r.replace(self.hardblank, " ") for r in rows]
        if not owner:
            return None
        chars = np.array([[ord(c) for c in r] for r in rows], dtype=np.int32)
        ink = (chars != SPACE).astype(np.float32)
        return _trim(chars, ink, np.array(owner, dtype=np.int32))


def _code(tag: str) -> int | None:
    t = tag.lower()
    sign = -1 if t.startswith("-") else 1
    t = t.lstrip("-")
    try:
        if t.startswith("0x"):
            return sign * int(t, 16)
        if len(t) > 1 and t.startswith("0"):
            return sign * int(t, 8)
        return sign * int(t)
    except ValueError:
        return None


class TheDraw:
    """The first font in a TheDraw file: block or colour glyphs, each cell flattened to one character and one shade."""

    def __init__(self, raw: bytes):
        at = 20
        if raw[1:19] != b"TheDraw FONTS file" or raw[at : at + 4] != b"\x55\xaa\x00\xff":
            raise ValueError("not a TheDraw font")
        kind, self.spacing = raw[at + 21], raw[at + 22]
        if kind not in (1, 2):
            raise ValueError("outline TheDraw fonts are not supported")
        size = struct.unpack_from("<H", raw, at + 23)[0]
        offsets = struct.unpack_from("<94H", raw, at + 25)
        data = raw[at + 25 + 188 : at + 25 + 188 + size]
        cells: dict[str, list[list[tuple[int, int]]]] = {}
        for i, o in enumerate(offsets):
            if o == 0xFFFF or o + 2 > len(data):
                continue
            rows: list[list[tuple[int, int]]] = [[]]
            p = o + 2
            while p < len(data) and data[p]:
                if data[p] == 13:
                    rows.append([])
                    p += 1
                    continue
                attr = data[p + 1] if kind == 2 and p + 1 < len(data) else 0x07
                rows[-1].append((data[p], attr))
                p += 2 if kind == 2 else 1
            while rows and not rows[-1]:
                rows.pop()
            if rows:
                cells[chr(33 + i)] = rows
        self.height = max((len(r) for r in cells.values()), default=0)
        shade = _shades(cells.values())
        self.glyphs: dict[str, tuple[np.ndarray, np.ndarray]] = {}
        for ch, rows in cells.items():
            width = max(len(r) for r in rows)
            chars = np.full((self.height, width), SPACE, dtype=np.int32)
            ink = np.zeros((self.height, width), dtype=np.float32)
            for y, row in enumerate(rows):
                for x, (c, attr) in enumerate(row):
                    glyph = _CP437[c] if c >= 32 and c not in (127, 255) else " "
                    fore = shade[attr & 15] if glyph != " " else 0.0
                    glyph, level = _flatten(glyph, fore, shade[(attr >> 4) & 7])
                    if glyph != " ":
                        chars[y, x], ink[y, x] = ord(glyph), level
            if (chars != SPACE).any():
                self.glyphs[ch] = (chars, ink)
        widths = [g[0].shape[1] for g in self.glyphs.values()]
        self.space = max(2, int(round(np.mean(widths) / 3))) if widths else 2

    def has(self, ch: str) -> bool:
        return ch == " " or ch in self.glyphs

    def render(self, text: str) -> Art | None:
        parts, owner = [], []
        for k, ch in enumerate(text):
            if ch == " ":
                blank = np.full((self.height, self.space), SPACE, dtype=np.int32)
                parts.append((blank, np.zeros(blank.shape, np.float32)))
            else:
                parts.append(self.glyphs[ch])
            owner += [k] * parts[-1][0].shape[1]
            if k < len(text) - 1 and self.spacing:
                gap = np.full((self.height, self.spacing), SPACE, dtype=np.int32)
                parts.append((gap, np.zeros(gap.shape, np.float32)))
                owner += [k] * self.spacing
        if not parts:
            return None
        chars, ink = (np.concatenate([p[i] for p in parts], axis=1) for i in range(2))
        return _trim(chars, ink, np.array(owner, dtype=np.int32))


_INVERSE = {"▀": "▄", "▄": "▀", "▌": "▐", "▐": "▌", "█": " ", "░": "▓", "▒": "▒", "▓": "░"}


def _flatten(glyph: str, ink: float, paper: float) -> tuple[str, float]:
    """One character and one shade for a cell that had a colour in front and one behind."""
    if glyph == " ":
        return ("█", paper) if paper > 0 else (" ", 0.0)
    if ink <= 0:
        flip = _INVERSE.get(glyph, " ")
        return (flip, paper) if paper > 0 and flip != " " else (" ", 0.0)
    if paper > 0 and glyph == "░":
        return "▓", paper
    return glyph, ink


def _shades(glyphs) -> dict[int, float]:
    """Each colour the font uses, ranked by brightness onto 0.45..1.0; black stays 0."""
    used = set()
    for rows in glyphs:
        for row in rows:
            for c, attr in row:
                if (attr >> 4) & 7:
                    used.add((attr >> 4) & 7)
                if c >= 32 and c not in (127, 255) and _CP437[c] != " " and attr & 15:
                    used.add(attr & 15)
    order = sorted(used, key=lambda i: 0.299 * _CGA[i][0] + 0.587 * _CGA[i][1] + 0.114 * _CGA[i][2])
    shade = dict.fromkeys(range(16), 0.0)
    for rank, colour in enumerate(order):
        shade[colour] = 1.0 if len(order) == 1 else 0.45 + 0.55 * rank / (len(order) - 1)
    return shade


USER_PREFIX = "user:"
USER_SUFFIXES = (".flf", ".tlf", ".tdf")
USER_MAX_BYTES = 4 * 1024 * 1024
USER: dict[str, tuple[str, Path]] = {}
_PARSED: dict[str, Figlet | TheDraw] = {}
REJECTED: list[tuple[str, str]] = []


def user_dir(config_dir: Path | None = None) -> Path:
    """The folder a user drops font files into: ``fonts`` beside config.json."""
    if config_dir is None:
        from .. import config

        config_dir = config.config_dir()
    return Path(config_dir) / "fonts"


def _unzip(raw: bytes) -> bytes:
    """FIGlet fonts may ship zip-compressed: the first file inside, if it is not too big."""
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        inside = [i for i in z.infolist() if not i.is_dir()]
        if not inside or inside[0].file_size > USER_MAX_BYTES:
            raise ValueError("empty or too big")
        return z.read(inside[0])


def _parse(path: Path) -> Figlet | TheDraw:
    if path.stat().st_size > USER_MAX_BYTES:
        raise ValueError("too big")
    raw = path.read_bytes()
    if raw[:4] == b"PK\x03\x04":
        raw = _unzip(raw)
    return TheDraw(raw) if path.suffix.lower() == ".tdf" else Figlet(raw)


def _label(stem: str) -> str:
    return " ".join(w[:1].upper() + w[1:] for w in re.split(r"[-_\s]+", stem) if w) or stem


def load_user_fonts(config_dir: Path | None = None) -> int:
    """Read every font file in the user's folder; the ones that cannot draw letters go to ``REJECTED``."""
    found: dict[str, tuple[str, Path]] = {}
    parsed: dict = {}
    skipped: list[tuple[str, str]] = []
    folder = user_dir(config_dir)
    try:
        files = sorted((p for p in folder.iterdir() if p.is_file()), key=lambda p: p.name.lower())
    except OSError:
        files = []
    for path in files:
        if path.suffix.lower() not in USER_SUFFIXES:
            continue
        key = USER_PREFIX + path.stem.lower()
        if key in found:
            skipped.append((path.name, f"{found[key][1].name} has the same name"))
            continue
        try:
            font = _parse(path)
            line = prepare("Lyrics", font)
            ok = line is not None and font.render(line) is not None
        except (OSError, ValueError, IndexError, struct.error, UnicodeError, zipfile.BadZipFile):
            skipped.append((path.name, "not a FIGlet or TheDraw font spektr can read"))
            continue
        if not ok:
            skipped.append((path.name, "it has no letters spektr can draw"))
            continue
        found[key] = (_label(path.stem), path)
        parsed[key] = font
    USER.clear()
    USER.update(found)
    _PARSED.clear()
    _PARSED.update(parsed)
    REJECTED[:] = skipped
    load.cache_clear()
    render.cache_clear()
    return len(USER)


def known(key: str) -> bool:
    return key in FONTS or key in USER


def label(key: str) -> str:
    """A font as the settings panel names it."""
    if key in USER:
        return USER[key][0] + " (yours)"
    return FONTS.get(key, (key,))[0]


@lru_cache(maxsize=None)
def load(key: str) -> Figlet | TheDraw | None:
    """The font for a setting key, read once; None if the key or the file is unknown."""
    entry = FONTS.get(key) or BANNER_FONTS.get(key)
    path = HERE / entry[1] if entry is not None else USER[key][1] if key in USER else None
    if path is None:
        return None
    if key in _PARSED:
        return _PARSED[key]
    try:
        return _parse(path) if key in USER else (
            TheDraw(path.read_bytes()) if path.suffix == ".tdf" else Figlet(path.read_bytes()))
    except (OSError, ValueError, IndexError, struct.error, UnicodeError, zipfile.BadZipFile):
        return None


def prepare(text: str, font: Figlet | TheDraw) -> str | None:
    """The line as the font can spell it, or None if a letter or digit is missing from it."""
    out = []
    for ch in unicodedata.normalize("NFC", text.translate(_TWINS)):
        if ch.isspace():
            out.append(" ")
            continue
        for alt in (ch, _bare(ch), ch.upper(), _bare(ch).upper(), ch.lower()):
            if alt and len(alt) == 1 and font.has(alt):
                out.append(alt)
                break
        else:
            if ch.isalnum():
                return None
    flat = " ".join("".join(out).split())
    return flat or None


def _bare(ch: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", ch) if not unicodedata.combining(c))


@lru_cache(maxsize=1024)
def render(key: str, text: str) -> Art | None:
    """``text`` drawn in the font named by ``key``; ``text`` must come from :func:`prepare`."""
    font = load(key)
    return None if font is None else font.render(text)
