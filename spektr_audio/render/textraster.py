"""Real text as a coverage mask, shaped by the system: Windows GDI, no dependency."""
from __future__ import annotations

import ctypes
import sys
from collections import OrderedDict
from pathlib import Path

import numpy as np

_BOLD_QUALITY = 4                     # ANTIALIASED_QUALITY: grey edges, no colour fringes
_SINGLE, _NOPREFIX, _CALC, _RTL = 0x20, 0x800, 0x400, 0x20000
#: From about 280 px GDI stops smoothing and hands back black and white. From this size a line is
#: drawn ``_OVER`` times as big and averaged down.
_BIG = 200
_OVER = 2
#: Masks kept; the oldest go first.
_KEEP = 256
#: Fonts spektr brings (spektr_audio/fonts, SIL OFL), loaded for this process only.
_OWN = Path(__file__).resolve().parents[1] / "fonts"


def available() -> bool:
    """Whether this system can draw real text for the lyric modes."""
    return sys.platform == "win32"


class _GDI:
    """One memory DC and the fonts made on it."""

    def __init__(self) -> None:
        from ctypes import wintypes as W

        self.W = W
        gdi, user = ctypes.WinDLL("gdi32"), ctypes.WinDLL("user32")

        class Info(ctypes.Structure):
            _fields_ = [("size", W.DWORD), ("w", W.LONG), ("h", W.LONG), ("planes", W.WORD),
                        ("bits", W.WORD), ("comp", W.DWORD), ("image", W.DWORD), ("xppm", W.LONG),
                        ("yppm", W.LONG), ("used", W.DWORD), ("important", W.DWORD)]

        self.Info = Info

        def sig(fn, res, *args):
            fn.restype, fn.argtypes = res, list(args)
            return fn

        self.make_dc = sig(gdi.CreateCompatibleDC, W.HDC, W.HDC)
        self.dib = sig(gdi.CreateDIBSection, W.HBITMAP, W.HDC, ctypes.c_void_p, W.UINT,
                       ctypes.POINTER(ctypes.c_void_p), W.HANDLE, W.DWORD)
        self.select = sig(gdi.SelectObject, W.HGDIOBJ, W.HDC, W.HGDIOBJ)
        self.delete = sig(gdi.DeleteObject, W.BOOL, W.HGDIOBJ)
        self.make_font = sig(gdi.CreateFontW, W.HFONT, *[ctypes.c_int] * 5, *[W.DWORD] * 8, W.LPCWSTR)
        self.colour = sig(gdi.SetTextColor, W.DWORD, W.HDC, W.DWORD)
        self.mode = sig(gdi.SetBkMode, ctypes.c_int, W.HDC, ctypes.c_int)
        self.flush = sig(gdi.GdiFlush, W.BOOL)
        self.draw = sig(user.DrawTextW, ctypes.c_int, W.HDC, W.LPCWSTR, ctypes.c_int,
                        ctypes.POINTER(W.RECT), W.UINT)
        add = self.add = sig(gdi.AddFontResourceExW, ctypes.c_int, W.LPCWSTR, W.DWORD, ctypes.c_void_p)
        self.remove = sig(gdi.RemoveFontResourceExW, W.BOOL, W.LPCWSTR, W.DWORD, ctypes.c_void_p)
        for path in sorted(_OWN.glob("*.ttf")):
            add(str(path), 0x10, None)                # FR_PRIVATE
        self.stock = sig(gdi.GetStockObject, W.HGDIOBJ, ctypes.c_int)
        self.glyphs = sig(gdi.GetGlyphIndicesW, W.DWORD, W.HDC, W.LPCWSTR, ctypes.c_int,
                          ctypes.POINTER(W.WORD), W.DWORD)
        self.dc = self.make_dc(None)
        self.colour(self.dc, 0xFFFFFF)
        self.mode(self.dc, 1)                         # transparent
        self.fonts: dict = {}

    def font(self, family: str, px: int, weight: int):
        key = (family, px, weight)
        got = self.fonts.get(key)
        if got is None:
            if len(self.fonts) >= 64:
                # Select a font that stays before deleting the rest.
                keep = self.make_font(-px, 0, 0, 0, weight, 0, 0, 0, 1, 0, 0, _BOLD_QUALITY, 0, family)
                self.select(self.dc, keep)
                for old in self.fonts.values():
                    self.delete(old)
                self.fonts = {key: keep}
                return keep
            got = self.make_font(-px, 0, 0, 0, weight, 0, 0, 0, 1, 0, 0, _BOLD_QUALITY, 0, family)
            self.fonts[key] = got
        return got

    def forget(self) -> None:
        """Drop every font made: a family asked for before its file was loaded was matched to
        another face, and GDI keeps that match for the font's life."""
        self.select(self.dc, self.stock(13))          # DEFAULT_GUI_FONT, so none is in use
        for old in self.fonts.values():
            self.delete(old)
        self.fonts = {}

    def covers(self, text: str, family: str) -> bool:
        self.select(self.dc, self.font(family, 24, 400))
        n = len(text.encode("utf-16-le")) // 2
        found = (self.W.WORD * max(1, n))()
        if self.glyphs(self.dc, text, n, found, 1) == 0xFFFFFFFF:      # 1: mark what is missing
            return False
        return all(found[i] != 0xFFFF for i in range(n))

    def size(self, text: str, family: str, px: int, weight: int, flags: int) -> tuple[int, int]:
        self.select(self.dc, self.font(family, px, weight))
        rect = self.W.RECT(0, 0, 0, 0)
        self.draw(self.dc, text, -1, ctypes.byref(rect), _SINGLE | _NOPREFIX | _CALC | flags)
        return rect.right, rect.bottom

    def mask(self, text: str, family: str, px: int, weight: int, flags: int) -> tuple[np.ndarray, int]:
        w, h = self.size(text, family, px, weight, flags)
        # Room round the box: a fallback font's marks hang past the first font's line.
        pad = max(2, px // 3)
        bw, bh = max(1, w + 2 * pad), max(1, h + 2 * pad)
        info = self.Info(ctypes.sizeof(self.Info), bw, -bh, 1, 32, 0, 0, 0, 0, 0, 0)
        bits = ctypes.c_void_p()
        bmp = self.dib(self.dc, ctypes.byref(info), 0, ctypes.byref(bits), None, 0)
        if not bmp:
            return np.zeros((1, 1), np.uint8), 0
        old = self.select(self.dc, bmp)
        rect = self.W.RECT(pad, pad, pad + w, pad + h)
        self.draw(self.dc, text, -1, ctypes.byref(rect), _SINGLE | _NOPREFIX | 0x100 | flags)   # 0x100: no clip
        self.flush()
        raw = (ctypes.c_ubyte * (bw * bh * 4)).from_address(bits.value)
        out = np.frombuffer(raw, np.uint8).reshape(bh, bw, 4)[..., 1].copy()
        self.select(self.dc, old)
        self.delete(bmp)
        return out, pad


_gdi: _GDI | None = None
_sizes: OrderedDict = OrderedDict()
_masks: OrderedDict = OrderedDict()
_covered: OrderedDict = OrderedDict()


def _engine() -> _GDI:
    global _gdi
    if _gdi is None:
        _gdi = _GDI()
    return _gdi


def _cached(store: OrderedDict, key, make, keep: int):
    got = store.get(key)
    if got is None:                       # (False is an answer: only None means not asked yet)
        got = store[key] = make()
        while len(store) > keep:
            store.popitem(last=False)
    else:
        store.move_to_end(key)
    return got


_loaded: set = set()


def load(path) -> None:
    """Load one of the user's font files (ownfonts.py) for this process, once. What was measured
    or drawn before is forgotten: a missing family had been drawn in another face."""
    key = str(path)
    if key in _loaded:
        return
    _loaded.add(key)
    engine = _engine()
    engine.add(key, 0x10, None)                       # FR_PRIVATE
    engine.forget()
    _covered.clear()
    _sizes.clear()
    _masks.clear()


def unload(path) -> None:
    """Let a loaded font file go, so it can be moved or deleted (Windows holds it while loaded)."""
    key = str(path)
    if key not in _loaded:
        return
    _loaded.discard(key)
    engine = _engine()
    engine.forget()                                   # no font of it stays selected
    engine.remove(key, 0x10, None)                    # FR_PRIVATE
    _covered.clear()
    _sizes.clear()
    _masks.clear()


def covers(text: str, family: str) -> bool:
    """Whether ``family`` has a letter of its own for every character of ``text``."""
    return _cached(_covered, (text, family), lambda: _engine().covers(text, family), 2048)


def size(text: str, px: int, weight: int = 400, family: str = "Segoe UI", rtl: bool = False) -> tuple[int, int]:
    """Width and line height of ``text`` on one line, in pixels."""
    flags = _RTL if rtl else 0
    key = (text, family, int(px), weight, flags)
    return _cached(_sizes, key, lambda: _engine().size(text, family, int(px), weight, flags), 4096)


def mask(text: str, px: int, weight: int = 400, family: str = "Segoe UI",
         rtl: bool = False) -> tuple[np.ndarray, int]:
    """``text`` as grey coverage and the margin round it: its box starts ``margin`` pixels in."""
    flags = _RTL if rtl else 0
    key = (text, family, int(px), weight, flags)
    return _cached(_masks, key, lambda: _draw(text, family, int(px), weight, flags), _KEEP)


def _draw(text: str, family: str, px: int, weight: int, flags: int) -> tuple[np.ndarray, int]:
    """One line's mask, smoothed by hand when it is too big for GDI to do it."""
    engine = _engine()
    if px < _BIG:
        return engine.mask(text, family, px, weight, flags)
    w, h = size(text, px, weight, family, bool(flags & _RTL))
    pad = max(2, px // 3)
    big, margin = engine.mask(text, family, px * _OVER, weight, flags)
    rows, cols = (h + 2 * pad) * _OVER, (w + 2 * pad) * _OVER
    # Cut the big picture to the small one's box, its margin ``_OVER`` times ``pad``.
    shift = margin - pad * _OVER
    frame = np.zeros((rows, cols), np.uint16)
    top, left = max(0, shift), max(0, shift)
    part = big[top:top + rows - max(0, -shift), left:left + cols - max(0, -shift)]
    y, x = max(0, -shift), max(0, -shift)
    frame[y:y + part.shape[0], x:x + part.shape[1]] = part
    # Slices added up: a reshape and a sum over two axes took 60 ms for what this does in a few.
    small = np.zeros((rows // _OVER, cols // _OVER), np.uint16)
    for dy in range(_OVER):
        for dx in range(_OVER):
            small += frame[dy::_OVER, dx::_OVER]
    return (small // (_OVER * _OVER)).astype(np.uint8), pad
