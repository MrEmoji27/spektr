"""Writing the picture straight to the terminal."""
from __future__ import annotations

import os

import numpy as np

from .palette import RAMP_STEPS
from .render import SPACE

try:
    from ._runs import assemble as _assemble
except ImportError:
    _assemble = None
if os.environ.get("SPEKTR_NO_ACCEL"):
    _assemble = None

GLYPH = 0x110000

UNSET = object()

FG = "\x1b[0;38;2;{};{};{}m"
PAIR = "\x1b[0;38;2;{};{};{};48;2;{};{};{}m"
CLEARED = "\x1b[0;49;38;2;{};{};{}m"
MOVE = "\x1b[{};{}H"


def _rgb(hexes: list[str], i: int) -> tuple[int, int, int]:
    h = hexes[i]
    return int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)


def _pack(codes, cidx, bidx, palette, clear):
    """The per-cell colour key, and the glyphs, exactly as ``make_strips``."""
    base = RAMP_STEPS
    if bidx is None:
        return cidx.astype(np.int32, copy=False), base, False, codes
    if palette.transparent:
        if clear is None:
            clear = bidx == 0
        if clear.any():
            codes = np.where(clear & (cidx == bidx), np.int32(SPACE), codes)
            bidx = np.where(clear, np.int32(RAMP_STEPS), bidx)
            base = RAMP_STEPS + 1
    return (cidx * base + bidx).astype(np.int32, copy=False), base, True, codes


def _runs_around(k, ins, w: int):
    """Runs of one colour inside ``ins`` only, so a run never crosses cells it must leave alone.

    Returns row index, start, end and whether the cursor has to move to the run.
    """
    bound = np.zeros(k.shape, dtype=bool)
    bound[:, 0] = True
    bound[:, 1:] = (k[:, 1:] != k[:, :-1]) | (ins[:, 1:] != ins[:, :-1])
    ri, ci = np.nonzero(bound)
    ends = np.full(ci.shape, w, dtype=ci.dtype)
    if ci.size > 1:
        same = ri[1:] == ri[:-1]
        ends[:-1] = np.where(same, ci[1:], w)
    keep = ins[ri, ci]
    ri, ci, ends = ri[keep], ci[keep], ends[keep]
    opens = np.ones(ri.size, dtype=bool)
    opens[1:] = (ri[1:] != ri[:-1]) | (ci[1:] != ends[:-1])
    return ri, ci, ends, opens


def _over_box(it) -> tuple[int, int, int, int]:
    """The cells one ``text_over`` line covers: rows y0..y1, columns x0..x1."""
    row, col, cells = int(it[0]), int(it[1]), int(it[2])
    tall = int(it[8]) if len(it) > 8 else 1
    return row, row + max(1, tall), col, col + cells


class Screen:
    """One widget's worth of cells, diffed frame to frame."""

    __slots__ = ("_base", "_bg", "_keys", "_over", "_pair", "_sgr", "cols", "rows", "x", "y")

    def __init__(self, cols: int = 0, rows: int = 0, x: int = 0, y: int = 0):
        self.cols, self.rows, self.x, self.y = cols, rows, x, y
        self._keys: np.ndarray | None = None
        self._sgr: dict[int, str] = {}
        self._base = RAMP_STEPS
        self._pair = False
        self._bg = UNSET
        self._over: tuple = ()

    def place(self, cols: int, rows: int, x: int = 0, y: int = 0) -> None:
        """Where the widget's cells are, in screen coordinates."""
        if (cols, rows, x, y) != (self.cols, self.rows, self.x, self.y):
            self.forget()
        self.cols, self.rows, self.x, self.y = cols, rows, x, y

    def forget_spans(self, spans) -> None:
        """Textual painted these ``(y, x1, x2)`` screen spans: draw just those cells again next frame."""
        keys = self._keys
        if keys is None:
            return
        rows, cols = keys.shape
        for y, x1, x2 in spans:
            ly = y - self.y
            if 0 <= ly < rows:
                lo, hi = max(0, x1 - self.x), min(cols, x2 + 1 - self.x)
                if hi > lo:
                    keys[ly, lo:hi] = -2

    def forget(self) -> None:
        """Draw everything next frame."""
        self._keys = None
        self._sgr.clear()
        self._bg = UNSET
        self._over = ()

    def over_begin(self, items) -> bool:
        """Before ``frame``: when the lines printed over the cells (``text_over``) change, the cells
        under the old ones are drawn again, blank, so no old letter stays. True when they changed."""
        items = tuple(items or ())
        if items == self._over:
            return False
        keys = self._keys
        if keys is not None:
            rows, cols = keys.shape
            for it in self._over:
                y0, y1, x0, x1 = _over_box(it)
                y0, y1, x0, x1 = max(0, y0), min(rows, y1), max(0, x0), min(cols, x1)
                if y1 > y0 and x1 > x0:
                    keys[y0:y1, x0:x1] = -2
        self._over = items
        return True

    def text_over(self, palette, skip=None) -> str:
        """After ``frame``: the lines a mode handed over as text (``Ctx.overlay``, lyrics script
        native), printed by the terminal itself over their empty cells, so it shapes the scripts a
        cell cannot hold: Indian letters joined, Arabic joined and turned right to left
        (``rtl.visual``). Each line sits in its cells by its align, by the terminal's own width
        (one cell a letter cluster, two for a wide one), cut to fit; the sung clusters in the
        bright colour, the rest dim. A line over a cell Textual owns (``skip``) is left out."""
        if not self._over or self._keys is None:
            return ""
        from .. import lyrictext as LT
        from .. import rtl

        bg = self._theme_bg(palette)
        rows, cols = self._keys.shape
        out: list[str] = []
        for it in self._over:
            row, col, cells, text = int(it[0]), int(it[1]), int(it[2]), str(it[3])
            lo, hi, sung, align = int(it[4]), int(it[5]), int(it[6]), str(it[7])[:1]
            if len(it) > 8 and int(it[8]) > 1:
                row += int(it[8]) // 2
            if not (0 <= row < rows) or cells <= 0 or not text.strip():
                continue
            col, cells = max(0, col), min(cells, cols - max(0, col))
            if cells <= 0 or (skip is not None and skip.shape == self._keys.shape
                              and skip[row, col:col + cells].any()):
                continue
            groups = LT.clusters(text)
            widths = [2 if LT.is_wide(g[0]) else 1 for g in groups]
            keep, used = 0, 0
            for w in widths:
                if used + w > cells:
                    break
                used, keep = used + w, keep + 1
            groups = groups[:keep]
            sung = max(0, min(sung, keep))
            start = col + (cells - used) // 2 if align == "c" else col + cells - used if align == "r" else col
            parts = [("".join(groups[:sung]), hi), ("".join(groups[sung:]), lo)]
            if rtl.has_rtl(text):
                # Read right to left, the sung part is on the right: print the line whole, turned,
                # and colour it from the right by the sung share.
                shown = LT.clusters(rtl.visual("".join(groups)))
                cut = len(shown) - round(len(shown) * sung / max(1, keep))
                parts = [("".join(shown[:cut]), lo), ("".join(shown[cut:]), hi)]
            out.append(MOVE.format(self.y + 1 + row, self.x + 1 + start))
            for piece, colour in parts:
                if not piece:
                    continue
                fg = _rgb(palette.hexes, colour)
                out.append((PAIR.format(*fg, *bg) if bg is not None else CLEARED.format(*fg)) + piece)
        return "".join(out)

    def frame(self, codes, cidx, bidx, palette, clear=None, skip=None) -> str:
        """The escapes for this frame: only what changed, positioned, never into ``skip`` cells."""
        codes = np.asarray(codes)
        h, w = codes.shape
        if h == 0 or w == 0:
            return ""
        if (w, h) != (self.cols, self.rows):
            self.place(w, h, self.x, self.y)
        key, base, pair, glyphs = _pack(codes, cidx, bidx, palette, clear)
        if (base, pair) != (self._base, self._pair):
            self._sgr.clear()
            self._base, self._pair = base, pair
        text = glyphs.astype("<u4", copy=False).tobytes().decode(
            "utf-32-le", errors="replace"
        )
        if len(text) != h * w:
            self.forget()
            return ""
        cells = key.astype(np.int64) * GLYPH + glyphs
        if skip is not None and (skip.shape != cells.shape or not skip.any()):
            skip = None
        prev, self._keys = self._keys, cells if skip is None else np.where(skip, -1, cells)
        if prev is None or prev.shape != cells.shape:
            if skip is None:
                ys = np.arange(h)
                first = np.zeros(h, dtype=np.intp)
                last = np.full(h, w, dtype=np.intp)
            else:
                changed = ~skip
        else:
            changed = cells != prev
            if skip is not None:
                changed &= ~skip
        if skip is not None or (prev is not None and prev.shape == cells.shape):
            ys = np.flatnonzero(changed.any(axis=1))
            if ys.size == 0:
                return ""
            sub = changed[ys]
            first = np.argmax(sub, axis=1)
            last = w - np.argmax(sub[:, ::-1], axis=1)

        k = key[ys]
        cols = np.arange(w)
        inside = (cols[None, :] >= first[:, None]) & (cols[None, :] < last[:, None])
        if skip is None:
            starts = np.zeros(k.shape, dtype=bool)
            starts[:, 1:] = k[:, 1:] != k[:, :-1]
            starts[np.arange(ys.size), first] = True
            ri, ci = np.nonzero(starts & inside)
            ends = np.empty_like(ci)
            ends[:-1] = ci[1:]
            row_end = np.ones(ri.size, dtype=bool)
            row_end[:-1] = ri[1:] != ri[:-1]
            ends[row_end] = last[ri[row_end]]
            opens = np.ones(ri.size, dtype=bool)
            opens[1:] = ri[1:] != ri[:-1]
        else:
            ri, ci, ends, opens = _runs_around(k, inside & ~skip[ys], w)
        vals = k[ri, ci]
        oy, ox = self.y + 1, self.x + 1
        if _assemble is not None:
            uniq, inv = np.unique(vals, return_inverse=True)
            escapes = [self._escape(v, base, pair, palette) for v in uniq.tolist()]
            return _assemble(
                text, escapes, inv.astype(np.int64),
                (ys[ri] * w + ci).astype(np.int64), (ends - ci).astype(np.int64),
                np.where(opens, oy + ys[ri], -1).astype(np.int64),
                (ox + ci).astype(np.int64),
            )
        sgr = {int(v): self._escape(int(v), base, pair, palette) for v in np.unique(vals)}
        offs = (ys[ri] * w).tolist()
        out: list[str] = []
        for new_row, y, s, e, v, off in zip(
            opens.tolist(), ys[ri].tolist(), ci.tolist(), ends.tolist(),
            vals.tolist(), offs,
        ):
            if new_row:
                out.append(MOVE.format(oy + y, ox + s))
            out.append(sgr[v])
            out.append(text[off + s:off + e])
        return "".join(out)

    def _escape(self, key: int, base: int, pair: bool, palette) -> str:
        """The escape that names one cell's colours, cached per key."""
        seq = self._sgr.get(key)
        if seq is None:
            f, b = divmod(key, base) if pair else (key, RAMP_STEPS)
            fg = _rgb(palette.hexes, f)
            if b == RAMP_STEPS:
                bg = self._theme_bg(palette)
                seq = PAIR.format(*fg, *bg) if bg is not None else CLEARED.format(*fg)
            else:
                seq = PAIR.format(*fg, *_rgb(palette.hexes, b))
            self._sgr[key] = seq
        return seq

    def _theme_bg(self, palette):
        """The background a style with no colour of its own carries."""
        if self._bg is UNSET:
            colour = palette.styles[0].bgcolor
            self._bg = (
                None if colour is None else tuple(colour.get_truecolor()[:3])
            )
        return self._bg
