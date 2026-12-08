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
    # Vercel's Geist family as braille dots (tools/ttf_to_flf.py), SIL OFL 1.1: OFL-Geist.txt.
    "geist-pixel": ("Geist Pixel", "geist-pixel.flf"),
    "geist-pixel-large": ("Geist Pixel Large", "geist-pixel-large.flf"),
    "geist": ("Geist", "geist.flf"),
    "geist-mono": ("Geist Mono", "geist-mono.flf"),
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
    "1": ("1", "1.flf"),
    "1row": ("1row", "1row.flf"),
    "2": ("2", "2.flf"),
    "3-d": ("3-d", "3-d.flf"),
    "3d-ascii": ("3d-ascii", "3d-ascii.flf"),
    "3d": ("3d", "3d.flf"),
    "3d-diagonal": ("3d_diagonal", "3d_diagonal.flf"),
    "3x5": ("3x5", "3x5.flf"),
    "4max": ("4max", "4max.flf"),
    "5lineoblique": ("5lineoblique", "5lineoblique.flf"),
    "aaa01": ("aaa01", "aaa01.flf"),
    "acrobatic": ("acrobatic", "acrobatic.flf"),
    "all": ("all", "all.flf"),
    "alligator": ("alligator", "alligator.flf"),
    "alligator2": ("alligator2", "alligator2.flf"),
    "alligator3": ("alligator3", "alligator3.flf"),
    "alpha": ("alpha", "alpha.flf"),
    "alphabet": ("alphabet", "alphabet.flf"),
    "amc3line": ("amc3line", "amc3line.flf"),
    "amc3liv1": ("amc3liv1", "amc3liv1.flf"),
    "amcaaa01": ("amcaaa01", "amcaaa01.flf"),
    "amcneko": ("amcneko", "amcneko.flf"),
    "amcrazo2": ("amcrazo2", "amcrazo2.flf"),
    "amcrazor": ("amcrazor", "amcrazor.flf"),
    "amcslash": ("amcslash", "amcslash.flf"),
    "amcslder": ("amcslder", "amcslder.flf"),
    "amcthin": ("amcthin", "amcthin.flf"),
    "amctubes": ("amctubes", "amctubes.flf"),
    "amcun1": ("amcun1", "amcun1.flf"),
    "ansi-compact": ("ansi-compact", "ansi-compact.flf"),
    "ansi-shadow": ("ansi-shadow", "ansi-shadow.flf"),
    "arrows": ("arrows", "arrows.flf"),
    "ascii-new-roman": ("ascii_new_roman", "ascii_new_roman.flf"),
    "avatar": ("avatar", "avatar.flf"),
    "b1ff": ("b1ff", "b1ff.flf"),
    "banner": ("banner", "banner.flf"),
    "banner3-d": ("banner3-d", "banner3-d.flf"),
    "banner3": ("banner3", "banner3.flf"),
    "banner4": ("banner4", "banner4.flf"),
    "barbwire": ("barbwire", "barbwire.flf"),
    "basic": ("basic", "basic.flf"),
    "bear": ("bear", "bear.flf"),
    "bell": ("bell", "bell.flf"),
    "benjamin": ("benjamin", "benjamin.flf"),
    "big": ("big", "big.flf"),
    "bigchief": ("bigchief", "bigchief.flf"),
    "bigfig": ("bigfig", "bigfig.flf"),
    "binary": ("binary", "binary.flf"),
    "block": ("block", "block.flf"),
    "blocks": ("blocks", "blocks.flf"),
    "blood": ("blood", "blood.flf"),
    "bloody": ("bloody", "bloody.flf"),
    "bolger": ("bolger", "bolger.flf"),
    "braced": ("braced", "braced.flf"),
    "bright": ("bright", "bright.flf"),
    "broadway": ("broadway", "broadway.flf"),
    "broadway-kb": ("broadway_kb", "broadway_kb.flf"),
    "bubble": ("bubble", "bubble.flf"),
    "bulbhead": ("bulbhead", "bulbhead.flf"),
    "calgphy2": ("calgphy2", "calgphy2.flf"),
    "caligraphy": ("caligraphy", "caligraphy.flf"),
    "caligraphy2": ("caligraphy2", "caligraphy2.flf"),
    "cap": ("cap", "cap.flf"),
    "caps": ("caps", "caps.flf"),
    "cards": ("cards", "cards.flf"),
    "catwalk": ("catwalk", "catwalk.flf"),
    "cheese": ("cheese", "cheese.flf"),
    "chess": ("chess", "chess.flf"),
    "chief": ("chief", "chief.flf"),
    "chiseled": ("chiseled", "chiseled.flf"),
    "chunky": ("chunky", "chunky.flf"),
    "clara": ("clara", "clara.flf"),
    "coinstak": ("coinstak", "coinstak.flf"),
    "cola": ("cola", "cola.flf"),
    "colossal": ("colossal", "colossal.flf"),
    "computer": ("computer", "computer.flf"),
    "contessa": ("contessa", "contessa.flf"),
    "contrast": ("contrast", "contrast.flf"),
    "cosmic": ("cosmic", "cosmic.flf"),
    "cosmike": ("cosmike", "cosmike.flf"),
    "crawford": ("crawford", "crawford.flf"),
    "crawford2": ("crawford2", "crawford2.flf"),
    "crazy": ("crazy", "crazy.flf"),
    "cricket": ("cricket", "cricket.flf"),
    "cursive": ("cursive", "cursive.flf"),
    "curves": ("curves", "curves.flf"),
    "cyberlarge": ("cyberlarge", "cyberlarge.flf"),
    "cybermedium": ("cybermedium", "cybermedium.flf"),
    "cybersmall": ("cybersmall", "cybersmall.flf"),
    "cygnet": ("cygnet", "cygnet.flf"),
    "danc4": ("danc4", "danc4.flf"),
    "dancingfont": ("dancingfont", "dancingfont.flf"),
    "decimal": ("decimal", "decimal.flf"),
    "def-leppard": ("def-leppard", "def-leppard.flf"),
    "defleppard": ("defleppard", "defleppard.flf"),
    "delta-corps-priest-1": ("delta-corps-priest-1", "delta-corps-priest-1.flf"),
    "devil": ("devil", "devil.flf"),
    "diagonal": ("diagonal", "diagonal.flf"),
    "diamond": ("diamond", "diamond.flf"),
    "dietcola": ("dietcola", "dietcola.flf"),
    "digital": ("digital", "digital.flf"),
    "doh": ("doh", "doh.flf"),
    "doom": ("doom", "doom.flf"),
    "dos-rebel": ("dos-rebel", "dos-rebel.flf"),
    "dosrebel": ("dosrebel", "dosrebel.flf"),
    "dotmatrix": ("dotmatrix", "dotmatrix.flf"),
    "double": ("double", "double.flf"),
    "doubleshorts": ("doubleshorts", "doubleshorts.flf"),
    "drpepper": ("drpepper", "drpepper.flf"),
    "dwhistled": ("dwhistled", "dwhistled.flf"),
    "edge": ("edge", "edge.flf"),
    "eftichess": ("eftichess", "eftichess.flf"),
    "eftifont": ("eftifont", "eftifont.flf"),
    "eftipiti": ("eftipiti", "eftipiti.flf"),
    "eftirobot": ("eftirobot", "eftirobot.flf"),
    "eftitalic": ("eftitalic", "eftitalic.flf"),
    "eftiwall": ("eftiwall", "eftiwall.flf"),
    "eftiwater": ("eftiwater", "eftiwater.flf"),
    "electronic": ("electronic", "electronic.flf"),
    "elite": ("elite", "elite.flf"),
    "epic": ("epic", "epic.flf"),
    "face": ("face", "face.flf"),
    "faces": ("faces", "faces.flf"),
    "fender": ("fender", "fender.flf"),
    "filter": ("filter", "filter.flf"),
    "fire-font-k": ("fire_font-k", "fire_font-k.flf"),
    "fire-font-s": ("fire_font-s", "fire_font-s.flf"),
    "flag": ("flag", "flag.flf"),
    "flipped": ("flipped", "flipped.flf"),
    "flowerpower": ("flowerpower", "flowerpower.flf"),
    "font-k": ("font-k", "font-k.flf"),
    "font-s": ("font-s", "font-s.flf"),
    "font": ("font", "font.flf"),
    "fourtops": ("fourtops", "fourtops.flf"),
    "fraktur": ("fraktur", "fraktur.flf"),
    "funface": ("funface", "funface.flf"),
    "funfaces": ("funfaces", "funfaces.flf"),
    "fuzzy": ("fuzzy", "fuzzy.flf"),
    "georgi16": ("georgi16", "georgi16.flf"),
    "georgia11": ("georgia11", "georgia11.flf"),
    "ghost": ("ghost", "ghost.flf"),
    "ghoulish": ("ghoulish", "ghoulish.flf"),
    "glenyn": ("glenyn", "glenyn.flf"),
    "goofy": ("goofy", "goofy.flf"),
    "gothic": ("gothic", "gothic.flf"),
    "graceful": ("graceful", "graceful.flf"),
    "gradient": ("gradient", "gradient.flf"),
    "graffiti": ("graffiti", "graffiti.flf"),
    "greek": ("greek", "greek.flf"),
    "halfiwi": ("halfiwi", "halfiwi.flf"),
    "heart-left": ("heart_left", "heart_left.flf"),
    "heart-right": ("heart_right", "heart_right.flf"),
    "henry3d": ("henry3d", "henry3d.flf"),
    "hex": ("hex", "hex.flf"),
    "hieroglyphs": ("hieroglyphs", "hieroglyphs.flf"),
    "hollywood": ("hollywood", "hollywood.flf"),
    "horizontalleft": ("horizontalleft", "horizontalleft.flf"),
    "horizontalright": ("horizontalright", "horizontalright.flf"),
    "icl-1900": ("icl-1900", "icl-1900.flf"),
    "impossible": ("impossible", "impossible.flf"),
    "invita": ("invita", "invita.flf"),
    "isometric1": ("isometric1", "isometric1.flf"),
    "isometric2": ("isometric2", "isometric2.flf"),
    "isometric3": ("isometric3", "isometric3.flf"),
    "isometric4": ("isometric4", "isometric4.flf"),
    "italic": ("italic", "italic.flf"),
    "jacky": ("jacky", "jacky.flf"),
    "jazmine": ("jazmine", "jazmine.flf"),
    "katakana": ("katakana", "katakana.flf"),
    "kb": ("kb", "kb.flf"),
    "kban": ("kban", "kban.flf"),
    "keyboard": ("keyboard", "keyboard.flf"),
    "knob": ("knob", "knob.flf"),
    "koholint": ("koholint", "koholint.flf"),
    "kompaktblk": ("kompaktblk", "kompaktblk.flf"),
    "konto": ("konto", "konto.flf"),
    "kontoslant": ("kontoslant", "kontoslant.flf"),
    "land": ("land", "land.flf"),
    "larry3d": ("larry3d", "larry3d.flf"),
    "lcd": ("lcd", "lcd.flf"),
    "lean": ("lean", "lean.flf"),
    "left": ("left", "left.flf"),
    "leppard": ("leppard", "leppard.flf"),
    "letter": ("letter", "letter.flf"),
    "letters": ("letters", "letters.flf"),
    "lildevil": ("lildevil", "lildevil.flf"),
    "line": ("line", "line.flf"),
    "lineblocks": ("lineblocks", "lineblocks.flf"),
    "linux": ("linux", "linux.flf"),
    "liv1": ("liv1", "liv1.flf"),
    "lockergnome": ("lockergnome", "lockergnome.flf"),
    "madrid": ("madrid", "madrid.flf"),
    "marquee": ("marquee", "marquee.flf"),
    "matrix": ("matrix", "matrix.flf"),
    "maxfour": ("maxfour", "maxfour.flf"),
    "maxiwi": ("maxiwi", "maxiwi.flf"),
    "merlin1": ("merlin1", "merlin1.flf"),
    "merlin2": ("merlin2", "merlin2.flf"),
    "mike": ("mike", "mike.flf"),
    "mini": ("mini", "mini.flf"),
    "miniwi": ("miniwi", "miniwi.flf"),
    "mirror": ("mirror", "mirror.flf"),
    "mnemonic": ("mnemonic", "mnemonic.flf"),
    "modular": ("modular", "modular.flf"),
    "money-ne": ("money-ne", "money-ne.flf"),
    "money-nw": ("money-nw", "money-nw.flf"),
    "money-se": ("money-se", "money-se.flf"),
    "money-sw": ("money-sw", "money-sw.flf"),
    "mono9": ("mono9", "mono9.flf"),
    "morse": ("morse", "morse.flf"),
    "morse2": ("morse2", "morse2.flf"),
    "moscow": ("moscow", "moscow.flf"),
    "muzzle": ("muzzle", "muzzle.flf"),
    "nancyj-fancy": ("nancyj-fancy", "nancyj-fancy.flf"),
    "nancyj-improved": ("nancyj-improved", "nancyj-improved.flf"),
    "nancyj-underlined": ("nancyj-underlined", "nancyj-underlined.flf"),
    "nancyj": ("nancyj", "nancyj.flf"),
    "neko": ("neko", "neko.flf"),
    "nipples": ("nipples", "nipples.flf"),
    "nscript": ("nscript", "nscript.flf"),
    "ntgreek": ("ntgreek", "ntgreek.flf"),
    "o8": ("o8", "o8.flf"),
    "oblique": ("oblique", "oblique.flf"),
    "octal": ("octal", "octal.flf"),
    "ogre": ("ogre", "ogre.flf"),
    "oldbanner": ("oldbanner", "oldbanner.flf"),
    "os2": ("os2", "os2.flf"),
    "pagga": ("pagga", "pagga.flf"),
    "patorjk-hex": ("patorjk-hex", "patorjk-hex.flf"),
    "pawp": ("pawp", "pawp.flf"),
    "peaks": ("peaks", "peaks.flf"),
    "peaksslant": ("peaksslant", "peaksslant.flf"),
    "pebbles": ("pebbles", "pebbles.flf"),
    "pepper": ("pepper", "pepper.flf"),
    "phoenix": ("phoenix", "phoenix.flf"),
    "piti": ("piti", "piti.flf"),
    "point": ("point", "point.flf"),
    "poison": ("poison", "poison.flf"),
    "power": ("power", "power.flf"),
    "puffy": ("puffy", "puffy.flf"),
    "puzzle": ("puzzle", "puzzle.flf"),
    "pyramid": ("pyramid", "pyramid.flf"),
    "rammstein": ("rammstein", "rammstein.flf"),
    "razor": ("razor", "razor.flf"),
    "razor2": ("razor2", "razor2.flf"),
    "rebel": ("rebel", "rebel.flf"),
    "rectangles": ("rectangles", "rectangles.flf"),
    "red-phoenix": ("red_phoenix", "red_phoenix.flf"),
    "regular": ("regular", "regular.flf"),
    "relief": ("relief", "relief.flf"),
    "relief2": ("relief2", "relief2.flf"),
    "rev": ("rev", "rev.flf"),
    "reverse": ("reverse", "reverse.flf"),
    "right": ("right", "right.flf"),
    "robot": ("robot", "robot.flf"),
    "roman": ("roman", "roman.flf"),
    "rot13": ("rot13", "rot13.flf"),
    "rotated": ("rotated", "rotated.flf"),
    "rounded": ("rounded", "rounded.flf"),
    "rowancap": ("rowancap", "rowancap.flf"),
    "rozzo": ("rozzo", "rozzo.flf"),
    "rubifont": ("rubifont", "rubifont.flf"),
    "runic": ("runic", "runic.flf"),
    "runyc": ("runyc", "runyc.flf"),
    "s-relief": ("s-relief", "s-relief.flf"),
    "s": ("s", "s.flf"),
    "santaclara": ("santaclara", "santaclara.flf"),
    "sblood": ("sblood", "sblood.flf"),
    "script": ("script", "script.flf"),
    "serifcap": ("serifcap", "serifcap.flf"),
    "shaded-blocky": ("shaded-blocky", "shaded-blocky.flf"),
    "shadow": ("shadow", "shadow.flf"),
    "shimrod": ("shimrod", "shimrod.flf"),
    "short": ("short", "short.flf"),
    "shorts": ("shorts", "shorts.flf"),
    "six-fo": ("six-fo", "six-fo.flf"),
    "slant-relief": ("slant-relief", "slant-relief.flf"),
    "slant": ("slant", "slant.flf"),
    "slash": ("slash", "slash.flf"),
    "slide": ("slide", "slide.flf"),
    "slider": ("slider", "slider.flf"),
    "slscript": ("slscript", "slscript.flf"),
    "small": ("small", "small.flf"),
    "smallcaps": ("smallcaps", "smallcaps.flf"),
    "smisome1": ("smisome1", "smisome1.flf"),
    "smkeyboard": ("smkeyboard", "smkeyboard.flf"),
    "smpoison": ("smpoison", "smpoison.flf"),
    "smscript": ("smscript", "smscript.flf"),
    "smshadow": ("smshadow", "smshadow.flf"),
    "smslant": ("smslant", "smslant.flf"),
    "smtengwar": ("smtengwar", "smtengwar.flf"),
    "soft": ("soft", "soft.flf"),
    "speed": ("speed", "speed.flf"),
    "spliff": ("spliff", "spliff.flf"),
    "stacey": ("stacey", "stacey.flf"),
    "stampate": ("stampate", "stampate.flf"),
    "stampatello": ("stampatello", "stampatello.flf"),
    "standard": ("standard", "standard.flf"),
    "starstrips": ("starstrips", "starstrips.flf"),
    "starwars": ("starwars", "starwars.flf"),
    "stellar": ("stellar", "stellar.flf"),
    "stencil": ("stencil", "stencil.flf"),
    "stforek": ("stforek", "stforek.flf"),
    "stop": ("stop", "stop.flf"),
    "straight": ("straight", "straight.flf"),
    "strips": ("strips", "strips.flf"),
    "sub-zero": ("sub-zero", "sub-zero.flf"),
    "swampland": ("swampland", "swampland.flf"),
    "swan": ("swan", "swan.flf"),
    "sweet": ("sweet", "sweet.flf"),
    "tanja": ("tanja", "tanja.flf"),
    "tengwar": ("tengwar", "tengwar.flf"),
    "term": ("term", "term.flf"),
    "terminus": ("terminus", "terminus.flf"),
    "terminus-dots": ("terminus_dots", "terminus_dots.flf"),
    "terrace": ("terrace", "terrace.flf"),
    "test1": ("test1", "test1.flf"),
    "thick": ("thick", "thick.flf"),
    "thin": ("thin", "thin.flf"),
    "this": ("this", "this.flf"),
    "thorned": ("thorned", "thorned.flf"),
    "threepoint": ("threepoint", "threepoint.flf"),
    "ticks": ("ticks", "ticks.flf"),
    "ticksslant": ("ticksslant", "ticksslant.flf"),
    "tiles": ("tiles", "tiles.flf"),
    "tinker-toy": ("tinker-toy", "tinker-toy.flf"),
    "tombstone": ("tombstone", "tombstone.flf"),
    "tops": ("tops", "tops.flf"),
    "train": ("train", "train.flf"),
    "trek": ("trek", "trek.flf"),
    "tsalagi": ("tsalagi", "tsalagi.flf"),
    "tubes-regular": ("tubes-regular", "tubes-regular.flf"),
    "tubes-smushed": ("tubes-smushed", "tubes-smushed.flf"),
    "tubes": ("tubes", "tubes.flf"),
    "tubular": ("tubular", "tubular.flf"),
    "twisted": ("twisted", "twisted.flf"),
    "twopoint": ("twopoint", "twopoint.flf"),
    "ublk": ("ublk", "ublk.flf"),
    "univers": ("univers", "univers.flf"),
    "untitled": ("untitled", "untitled.flf"),
    "usaflag": ("usaflag", "usaflag.flf"),
    "varsity": ("varsity", "varsity.flf"),
    "wall": ("wall", "wall.flf"),
    "wars": ("wars", "wars.flf"),
    "water": ("water", "water.flf"),
    "wavy": ("wavy", "wavy.flf"),
    "weird": ("weird", "weird.flf"),
    "wetletter": ("wetletter", "wetletter.flf"),
    "whimsy": ("whimsy", "whimsy.flf"),
    "wow": ("wow", "wow.flf"),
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
        # Made here, at every start: the help sends people to this folder, and it did not exist
        # until they made it by hand (user, 2026-12-09: "we dont have a fonts folder").
        folder.mkdir(parents=True, exist_ok=True)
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


# A handful at a time: the picker previews dozens of fonts and a song uses one or two,
# and a parsed font is a few hundred kilobytes. Unbounded, every font ever asked for stays
# for the session; bounded, the ones not in use are re-read from disk on demand.
@lru_cache(maxsize=8)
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


@lru_cache(maxsize=128)
def render(key: str, text: str) -> Art | None:
    """``text`` drawn in the font named by ``key``; ``text`` must come from :func:`prepare`.

    Bounded to a song's lines and a panel's probes: the text is the lyric line,
    which is new every few seconds, so a bigger cache only keeps old songs' art.
    """
    font = load(key)
    return None if font is None else font.render(text)
