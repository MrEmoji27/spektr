"""Lyrics, Lyric Line and TTY as real text in pixels: the desktop twin of Android's LyricStage.kt.

The mode fills ``Ctx.stage`` (modes/lyrics.py ``stage_sheet``); this draws it into an indexed
image, which ``sixel.indexed`` sends. Keep the numbers the same as the Kotlin."""
from __future__ import annotations

import math
import time
import unicodedata

import numpy as np

from .. import fontstyles
from .. import lyrictext as LT
from . import textraster as TR

SCROLL_TAU_S = 0.16
ANCHOR = 0.40
RISE_S = 0.28
POP_S = 0.32
DOT_WAIT = 0.36
SAVER_AFTER_S = 4.0
SAVER_LINES_PER_S = 0.22
SAVER_LINE_S = 4.0
TTY_RANKS = (0.34, 0.25, 0.17)
TTY_SHIFT_S = 0.4
#: Grey steps from the background to a colour, and the colours one picture can hold.
STEPS = 8
#: Android's lyric sizes, and the rows its screen is cut into (EngineManager).
#: Time a picture may spend on the coming line of Lyric Line (``Stage._ahead``).
AHEAD_S = 0.004
SIZES = {"normal": 1.0, "large": 1.3, "larger": 1.6, "huge": 2.0}
ROWS = 40
COLOURS = 31
SANS, MONO = "Segoe UI", "Consolas"
#: The size the big line is measured at while its own is searched for.
_REF = 100
#: TTY's pixel face (2026-12-01).
TTY_FACE = "Press Start 2P"


def _has(family: str, text: str) -> bool:
    """Whether ``family`` can write all of ``text`` (joiners are not letters)."""
    return TR.covers(text.replace("\u200c", "").replace("\u200d", ""), family)


def styled(style: str, text: str, mode: str, weight: int, japanese: bool = False) -> tuple[str, int]:
    """The family and weight for ``text``: the style's face for its script when that face has
    every letter, else the script's own face (``fontstyles.NATIVE``), else the system's (``MONO``
    for TTY, ``SANS`` elsewhere) at ``weight``."""
    own = fontstyles.ownfonts.find(style)
    if own is not None:
        TR.load(own.path)
    got = fontstyles.face(style, text, mode, japanese)
    if got and _has(got[0], text):
        return got
    got = fontstyles.native(text, japanese)
    if got and _has(got[0], text):
        return got
    return (MONO if mode == "TTY" else SANS), weight


def tty_face(text: str, weight: int = 400, style: str = "pixel") -> tuple[str, int]:
    """The family and weight TTY types ``text`` in."""
    return styled(style, text, "TTY", weight)


def right_to_left(text: str) -> bool:
    """Whether the first strong letter reads right to left."""
    for ch in text:
        way = unicodedata.bidirectional(ch)
        if way in ("R", "AL"):
            return True
        if way == "L":
            return False
    return False


class Block:
    """A line of the song wrapped to a width: its rows and where their letters are."""

    def __init__(self, text: str, px: int, width: int, weight: int, family: str = SANS):
        self.text, self.px, self.weight, self.family = text, max(6, int(px)), weight, family
        self.rtl = right_to_left(text)
        self.clusters = LT.clusters(text)
        rows = self._wrap(width)
        if len(rows) > 1:
            # Balanced: the narrowest width that needs no more rows.
            lo, hi = width // 2, width
            while hi - lo > max(4, self.px // 3):
                mid = (lo + hi) // 2
                if len(self._wrap(mid)) > len(rows):
                    lo = mid
                else:
                    hi = mid
            rows = self._wrap(hi)
        self.rows = rows                       # (first cluster, last past, text)
        self.widths = [self._width(t) for _a, _b, t in rows]
        self.line_h = TR.size("Ag", self.px, weight, family)[1]
        self.height = self.line_h * max(1, len(rows))
        self.width = max(self.widths, default=0)

    def _width(self, text: str) -> int:
        return TR.size(text, self.px, self.weight, self.family, self.rtl)[0]

    def _wrap(self, width: int) -> list:
        """Greedy rows: at spaces, and inside a word only when the word alone is too wide."""
        out, cs = [], self.clusters
        a, n = 0, len(cs)
        while a < n:
            if cs[a] == " ":
                a += 1
                continue
            best, b = None, a
            while b < n:
                e = b + 1
                while e < n and cs[e] != " ":
                    e += 1
                if self._width("".join(cs[a:e])) > width:
                    break
                best, b = e, e
            if best is None:                    # one word wider than the row (or no spaces at all)
                best = a + 1
                while best < n and cs[best] != " " and self._width("".join(cs[a:best + 1])) <= width:
                    best += 1
            out.append((a, best, "".join(cs[a:best]).rstrip()))
            a = best
        return out

    def x_of(self, row: int, x: int, colw: int, align: str) -> int:
        w = self.widths[row]
        if align == "c":
            return x + (colw - w) // 2
        if (align == "r") != self.rtl:
            return x + colw - w
        return x

    def cut(self, row: int, sung: int) -> int:
        """How many pixels of ``row``, from its reading end, ``sung`` clusters of the line cover."""
        a, b, _t = self.rows[row]
        if sung <= a:
            return 0
        if sung >= b:
            return self.widths[row]
        part = "".join(self.clusters[a:sung])
        wide = self._width(part)
        if part.endswith(" "):
            wide = (wide + self._width(part.rstrip())) // 2
        return min(self.widths[row], wide)


def _ink(b: Block) -> tuple[int, int]:
    """Where ``b``'s ink really reaches, top and bottom, from the top of its first line box: the
    line boxes plus any marks above or below them (each row's mask is drawn ``pad`` pixels in)."""
    top, bottom = 0, b.height
    for r, (_a, _b, text) in enumerate(b.rows):
        m, pad = TR.mask(text, b.px, b.weight, b.family, b.rtl)
        lit = np.flatnonzero(m.any(axis=1))
        if lit.size:
            top = min(top, r * b.line_h - pad + int(lit[0]))
            bottom = max(bottom, r * b.line_h - pad + int(lit[-1]) + 1)
    return top, bottom


def sung_clusters(block: Block, progress: float) -> int:
    """How many of the line's clusters are lit at ``progress`` (the engine already snapped it).
    The engine measures an Indian script in clusters and the rest in cells (``lyrics.paced``):
    a kanji is two cells and one cluster, so "I love 東京" lit wrong words counted by clusters."""
    p = min(1.0, max(0.0, progress))
    cs = block.clusters
    widths = getattr(block, "_widths", None)
    if widths is None:
        widths = block._widths = () if LT.has_native(block.text) else tuple(LT.width(c) for c in cs)
    if not widths or sum(widths) == len(cs):
        return int(math.floor(p * len(cs) + 1e-6))
    room, n = p * sum(widths) + 1e-6, 0
    for w in widths:
        if w > room:
            break
        room -= w
        n += 1
    return n


def _mix(a: tuple, b: tuple, share: float) -> tuple:
    """``a`` moved ``share`` of the way to ``b``, in eighths (a picture holds only so many colours)."""
    t = round(min(1.0, max(0.0, share)) * 8) / 8
    return tuple(int(round(x + (y - x) * t)) for x, y in zip(a, b))


class Canvas:
    """An indexed picture: 0 the background, then ``STEPS`` shades of each colour used."""

    def __init__(self, w: int, h: int, bg: tuple):
        self.img = np.zeros((h, w), np.uint8)
        self.w, self.h, self.bg = w, h, bg
        self.colours: list = []

    def colour(self, rgb: tuple) -> int:
        """The first index of ``rgb``'s shades; the nearest colour when the picture is full."""
        if rgb not in self.colours:
            if len(self.colours) < COLOURS:
                self.colours.append(rgb)
            else:
                rgb = min(self.colours, key=lambda c: sum((p - q) ** 2 for p, q in zip(c, rgb)))
        return 1 + self.colours.index(rgb) * STEPS

    def table(self) -> list:
        """The colour of every index."""
        out = [self.bg]
        for c in self.colours:
            for s in range(1, STEPS + 1):
                out.append(tuple(b + (v - b) * s // STEPS for v, b in zip(c, self.bg)))
        return out

    def blit(self, mask: np.ndarray, x: int, y: int, rgb: tuple, clip: tuple | None = None) -> None:
        """Lay grey ``mask`` at (x, y) in ``rgb``; ``clip`` is (first column, past) of the mask."""
        c0, c1 = clip if clip else (0, mask.shape[1])
        c0, c1 = max(c0, -x, 0), min(c1, self.w - x, mask.shape[1])
        r0, r1 = max(0, -y), min(mask.shape[0], self.h - y)
        if c1 <= c0 or r1 <= r0:
            return
        step = (mask[r0:r1, c0:c1].astype(np.uint16) * STEPS + 127) // 255
        base = self.colour(rgb)
        view = self.img[y + r0:y + r1, x + c0:x + c1]
        np.copyto(view, (base - 1 + step).astype(np.uint8), where=step > 0)

    def fill(self, x0: int, y0: int, x1: int, y1: int, rgb: tuple) -> None:
        x0, y0 = max(0, x0), max(0, y0)
        x1, y1 = min(self.w, x1), min(self.h, y1)
        if x1 > x0 and y1 > y0:
            self.img[y0:y1, x0:x1] = self.colour(rgb) + STEPS - 1

    def dot(self, cx: float, cy: float, r: float, rgb: tuple) -> None:
        n = int(r) + 2
        yy, xx = np.mgrid[-n:n + 1, -n:n + 1]
        cover = np.clip(r + 0.5 - np.hypot(xx - (cx - int(cx)), yy - (cy - int(cy))), 0.0, 1.0)
        self.blit((cover * 255).astype(np.uint8), int(cx) - n, int(cy) - n, rgb)


class Stage:
    """The words on screen: the scroll, the rise, the pop and the paused drift between frames."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.disp = None
        self.key = None
        self.blocks: list = []
        self.reads: list = []
        self.offs = None
        self.line = None
        self.line_id = None
        self.born = 0.0
        self.leaving = None
        self.shown = None
        self.paused = None
        self.drift = 0.0
        self.pop_key = None
        self.pop_at = 0.0
        self.tty = None
        self.tty_changed = 0.0
        self._big: dict = {}
        self._coming = None                    # (key, the sizing half done)
        self.styled = None
        self.style, self.japanese = "clean", False

    # ── shared pieces ──────────────────────────────────────────────────────

    def _rgb(self, level: float) -> tuple:
        ramp, lv = self.ramp, self.sheet["levels"]
        level = min(1.0, max(0.0, level))
        i = lv[int(round(level * (len(lv) - 1)))] if lv else int(round(level * (len(ramp) - 1)))
        return ramp[min(max(0, i), len(ramp) - 1)]

    def _block(self, can: Canvas, b: Block, x: int, y: int, colw: int, align: str, lo: tuple, hi: tuple,
               sung: int, glow: float = 0.0, pop: float = 0.0, pop_span: tuple = (0, 0)) -> None:
        """One wrapped line: ``lo``, and ``hi`` over the first ``sung`` clusters, lifted for a
        chorus (``glow``), the word just reached (``pop_span``) brighter while ``pop`` is above 0.
        The word stays in place: the hop the tablet does ("jump") was dropped here (2026-12-08). No
        halo: on big letters it read as a smeared outline with a hard edge (2026-12-01)."""
        lh = b.line_h
        for r, (a, _end, text) in enumerate(b.rows):
            top = int(round(y + r * lh))
            if top > can.h or top + lh < -lh:
                continue
            m, pad = TR.mask(text, b.px, b.weight, b.family, b.rtl)
            rx = b.x_of(r, x, colw, align) - pad
            ry = top - pad
            cut = b.cut(r, sung)
            if cut <= 0:
                can.blit(m, rx, ry, lo)
                continue
            width = b.widths[r]
            if cut >= width:
                lit, rest = (0, m.shape[1]), None
            elif b.rtl:
                lit, rest = (pad + width - cut, m.shape[1]), (0, pad + width - cut)
            else:
                lit, rest = (0, pad + cut), (pad + cut, m.shape[1])
            if rest:
                can.blit(m, rx, ry, lo, rest)
            can.blit(m, rx, ry, self._lift(can, hi, 0.25 * glow), lit)
            if pop > 0.0:
                p0 = b.cut(r, pop_span[0])
                p1 = b.cut(r, min(sung, pop_span[1]))
                if p1 > p0:
                    word = (pad + width - p1, pad + width - p0) if b.rtl else (pad + p0, pad + p1)
                    can.blit(m, rx, ry, self._lift(can, hi, 0.75 * pop), word)

    def _lift(self, can: Canvas, rgb: tuple, amount: float) -> tuple:
        """``rgb`` moved ``amount`` of the way to white (to black on a light theme), in quarters so
        a picture does not fill up with near-twin colours."""
        step = round(min(1.0, max(0.0, amount)) * 4) / 4
        if step <= 0.0:
            return rgb
        end = 255 if sum(can.bg) < 384 else 0
        return tuple(int(round(v + (end - v) * step)) for v in rgb)

    def _pop(self, b: Block, sung: int, key, now: float, how: str, sweep: str) -> tuple[float, tuple]:
        """How strongly the word the sweep just reached glows, and its clusters."""
        if how == "off" or sung <= 0 or not b.clusters:
            return 0.0, (0, 0)
        cs = b.clusters
        if sweep == "line":
            a, e = 0, len(cs)
        else:
            at = min(sung, len(cs)) - 1
            if " " in b.text:
                a = at
                while a > 0 and cs[a - 1] != " ":
                    a -= 1
                e = at + 1
                while e < len(cs) and cs[e] != " ":
                    e += 1
            else:
                a, e = at, at + 1
        if (key, a) != self.pop_key:
            self.pop_key, self.pop_at = (key, a), now
        t = min(1.0, max(0.0, (now - self.pop_at) / POP_S))
        return (1.0 - t) ** 2, (a, e)

    def _dots(self, can: Canvas, cx: float, cy: float, size: float, fill: float) -> None:
        for j in range(3):
            # Not with the beat: ``modes.lyrics.DOT_WAIT``, the same number.
            can.dot(cx + (j - 1) * size * 0.7, cy, size * 0.18, self._rgb(1.0 if fill * 3.0 > j + 0.5 else DOT_WAIT))

    def _small(self, can: Canvas, text: str, x: int, y: int, px: int, level: float) -> int:
        m, pad = TR.mask(text, px, 400, SANS, right_to_left(text))
        can.blit(m, x - pad, y - pad, self._rgb(level))
        return m.shape[1] - 2 * pad

    def _items(self, can: Canvas, cell: tuple) -> None:
        """Lines a mode laid out in the grid's cells (``sheet["items"]``, TTY's native lines in the
        terminal style): each in its box, one row of text as big as the box holds, centred by its
        ink. ``lo``/``hi`` are levels (``lo`` None: what is not sung yet is not shown, typed out);
        ``cursor``: a block after what is shown."""
        cw, ch = cell
        mode = self.sheet.get("mode", "Lyric Line")
        for it in self.sheet.get("items") or ():
            text = str(it["text"])
            if not text.strip():
                continue
            x, y = int(it["col"]) * cw, int(it["row"]) * ch
            w, h = max(1, int(it["cols"]) * cw), max(1, int(it["rows"]) * ch)
            family, weight = styled(self.style, text, mode, 700, self.japanese)
            px = max(8, int(h * 0.62))
            b = Block(text, px, 1 << 20, weight, family)
            if b.width > w:
                b = Block(text, max(8, int(px * w / b.width * 0.97)), 1 << 20, weight, family)
            ink_top, ink_bottom = _ink(b)
            if ink_bottom - ink_top > h:
                b = Block(text, max(8, int(b.px * h / (ink_bottom - ink_top) * 0.97)), 1 << 20, weight, family)
                ink_top, ink_bottom = _ink(b)
            top = int(y + (h - (ink_bottom - ink_top)) / 2 - ink_top)
            hi = self._rgb(float(it["hi"]))
            lo = can.bg if it.get("lo") is None else self._rgb(float(it["lo"]))
            sung = min(len(b.clusters), max(0, int(it.get("sung", len(b.clusters)))))
            self._block(can, b, x, top, w, "c", lo, hi, sung)
            if it.get("cursor"):
                row_w = b.widths[0] if b.widths else 0
                left = x + (w - row_w) // 2
                done = TR.size("".join(b.clusters[:sung]), b.px, b.weight, b.family, b.rtl)[0] if sung else 0
                bw = max(2, b.px // 2)
                gap = max(1, b.px // 8)
                cx = left + row_w - done - gap - bw if b.rtl else left + done + gap
                cy = top + max(0, ink_top)
                block = np.full((max(1, min(b.line_h, ink_bottom - max(0, ink_top))), bw), 255, dtype=np.uint8)
                can.blit(block, cx, cy, hi)

    def _chorus(self, i: int) -> float:
        reps = self.sheet.get("repeats") or ()
        return min(1.0, (reps[i] if 0 <= i < len(reps) else 0) * 0.45)

    # ── the three pictures ─────────────────────────────────────────────────

    def _backdrop(self, can: Canvas, cell: tuple) -> None:
        """Lyric Line's "spectrum" backdrop: faint bars that move with the music, under the words,
        laid out as the grid lays them (modes/lyric_line.py _backdrop): one bar every 2 or 3 cells,
        floor up, a dim ramp colour. Before this the setting did nothing with real text on."""
        bands = self.sheet.get("bands") or ()
        if not len(bands) or not self.ramp:
            return
        from ..analysis import resample_bands

        cw = max(1, int(cell[0]))
        cols = can.w // cw
        step = 3 if cols >= 90 else 2
        n = max(4, cols // step)
        levels = np.clip(resample_bands(np.asarray(bands, dtype=np.float64), n) * 1.4, 0.0, 1.0)
        lift = 0.7 + 0.5 * float(self.sheet.get("pulse", 0.0))
        rgb = self._rgb(min(0.34, 0.10 + 0.22 * lift))      # through the levels: the rainbow is a paint table
        for i, v in enumerate(levels):
            tall = int(v * can.h)
            if tall <= 0:
                continue
            x0 = i * step * cw
            mask = np.full((tall, (step - 1) * cw), 64, np.uint8)       # faint, as the grid's ░
            can.blit(mask, x0, can.h - tall, rgb)

    def draw(self, sheet: dict, w: int, h: int, cell: tuple, ramp: list, bg: tuple, now: float, dt: float,
             sweep: str = "smooth", pop: str = "glow", size: str = "normal",
             style: str = "") -> Canvas:
        """``sheet`` (``Ctx.stage``) as a ``w`` x ``h`` picture; ``cell`` is a cell's pixel size."""
        self.sheet, self.ramp = sheet, ramp
        style = style or ("pixel" if sheet["kind"] == "tty" else "clean")
        if (sheet["id"], style) != self.styled:      # a new song or style: lay everything out again
            self.styled = (sheet["id"], style)
            self.japanese = LT.language(sheet["lines"]) == "ja"
            self.key, self._big, self._coming = None, {}, None
            self.line = None
        self.style = style
        can = Canvas(w, h, bg)
        ch = max(cell[1], h // ROWS)
        cw = ch // 2
        scale = SIZES.get(size, 1.0)
        if sheet.get("playing") == 0:
            if self.paused is None:
                self.paused = now
        else:
            self.paused, self.drift = None, 0.0
        resting = self.paused is not None and now - self.paused >= SAVER_AFTER_S and bool(sheet["lines"])
        if sheet["kind"] == "items":
            self._items(can, cell)
            return can
        if sheet["message"]:
            self._message(can, ch)
        elif sheet["kind"] == "tty":
            self._tty(can, ch, now)
            return can
        elif sheet["kind"] == "line":
            if sheet.get("backdrop") == "spectrum":
                self._backdrop(can, cell)
            self._line(can, ch, now, resting, sweep, pop, scale)
        else:
            if resting:
                self.drift += dt * SAVER_LINES_PER_S
            self._list(can, cw, ch, now, dt, self.drift if resting else -1.0, sweep, pop, scale)
        self._head(can, ch)
        return can

    def _message(self, can: Canvas, ch: int) -> None:
        b = Block(self.sheet["message"], int(ch * 1.1), int(can.w * 0.8), 400)
        rgb = self._rgb(min(1.0, 0.8 * self.sheet["gain"]))
        self._block(can, b, int(can.w * 0.1), (can.h - b.height) // 2, int(can.w * 0.8), "c", rgb, rgb, 0)

    def _head(self, can: Canvas, ch: int) -> None:
        s = self.sheet
        if can.h < ch * 8:
            return
        px = int(ch * 0.8)
        y = int(ch * 0.3)
        align = s["align"][:1]
        if s["track"]:
            tw = TR.size(s["track"], px, 400, SANS, right_to_left(s["track"]))[0]
            x = (can.w - tw) // 2 if align == "c" else int(can.w * 0.92) - tw if align == "r" else int(can.w * 0.08)
            self._small(can, s["track"], x, y, px, 0.36)
        if s["playing"] == 0:
            tag = "II paused"
            tw = TR.size(tag, px)[0]
            x = int(can.w * 0.08) if align == "r" else int(can.w * 0.92) - tw
            self._small(can, tag, x, y, px, 0.55)
        if s["kind"] == "list" and s["exact"] and s["duration"] > 0:
            left, right = int(can.w * 0.08), int(can.w * 0.92)
            mid = int(can.h - ch * 1.2)
            half = max(1, int(ch * 0.06))
            done = left + int((right - left) * min(1.0, max(0.0, s["position"] / s["duration"])))
            can.fill(left, mid - half, right, mid + half, self._rgb(0.18))
            can.fill(left, mid - half, done, mid + half, self._rgb(0.55))

    def _list(self, can: Canvas, cw: int, ch: int, now: float, dt: float, saver: float,
              sweep: str, pop: str, scale: float) -> None:
        s = self.sheet
        lines = s["lines"]
        if not lines:
            return
        colw = int(max(min(can.w - 6 * cw, 72 * cw), can.w * 0.5))
        left = (can.w - colw) // 2
        gridh, ch = ch, int(ch * scale)
        align = s["align"][:1]
        roman = s.get("roman") or ()
        key = ("list", s["id"], colw, ch, bool(any(roman)))
        if key != self.key:
            self.key, self.blocks, self.reads, self.disp = key, [None] * len(lines), [None] * len(lines), None
        n = len(lines)
        i0 = min(max(s["index"], 0), n - 1)
        going = min(s.get("scroll", s["index"]), n - 1)
        target = (i0 + saver) % n if saver >= 0 else -0.5 if going < 0 else float(going)
        if self.disp is None or abs(self.disp - target) > 6.0:
            self.disp = target
        else:
            self.disp += (target - self.disp) * (1.0 - math.exp(-dt / SCROLL_TAU_S))
        if abs(target - self.disp) <= 0.002:
            self.disp = target
        disp = self.disp
        anchor = can.h * ANCHOR
        first, last = gridh * 1.6, can.h - gridh * 2.2

        def get(i: int):
            # Only the lines near the screen are laid out: a long song's rest never is.
            if self.blocks[i] is None:
                family, weight = styled(self.style, lines[i], "Lyrics", 500, self.japanese)
                self.blocks[i] = Block(lines[i], int(ch * 0.95), colw, weight, family)
                said = roman[i] if i < len(roman) else ""
                self.reads[i] = Block(said, int(ch * 0.55), colw, 400) if said.strip() else False
            return self.blocks[i], self.reads[i]

        def tall(i: int) -> float:
            b, r = get(i)
            return max(ch, b.height if lines[i] else 0) + (r.height if r else 0) + ch

        k = min(int(math.floor(max(disp, 0.0))), n - 1)
        frac = (disp - k) * tall(k) if disp >= 0 else disp * tall(k)

        def one(i: int, y: float) -> None:
            b, r = get(i)
            height = max(ch, b.height if lines[i] else 0)
            current = i == s["index"]
            if not lines[i].strip():
                if current:
                    x = colw / 2 if align == "c" else colw - ch * 1.4 if align == "r" else ch * 1.4
                    self._dots(can, left + x, y + ch / 2, ch, s["progress"])
                return
            d = abs(i - disp)
            edge = 1.0 - 0.35 * max(0.0, (first + 2 * ch - y) / ch, (y + height - (last - 2 * ch)) / ch)
            base = max(0.20, 1.0 - 0.6 * d) * (0.85 if i < disp else 1.0) * max(0.2, edge)
            if s["synced"] and saver < 0 and i > s["index"]:
                base = min(base, 0.40 * s["gain"] / 0.55)
            hi = self._rgb(min(1.0, s["gain"]))
            lo = self._rgb(min(1.0, 0.40 * s["gain"]))
            live = current and saver < 0
            if live and s["synced"]:
                sung = sung_clusters(b, s["progress"])
                k_pop, span = self._pop(b, sung, (s["id"], i), now, pop, sweep)
                self._block(can, b, left, int(y), colw, align, lo, hi, sung, self._chorus(i), k_pop, span)
            elif live:
                self._block(can, b, left, int(y), colw, align, hi, hi, len(b.clusters), self._chorus(i))
            else:
                c = self._rgb(min(1.0, base * (0.75 if saver >= 0 else 0.55)))
                self._block(can, b, left, int(y), colw, align, c, c, 0)
            if r:
                c = self._rgb(min(1.0, (0.55 if live else base * 0.35) * s["gain"]))
                self._block(can, r, left, int(y + b.height), colw, align, c, c, 0)

        y, i = anchor - frac, k
        while i < n and y <= last:
            if y + tall(i) >= first:
                one(i, y)
            y += tall(i)
            i += 1
        y, i = anchor - frac, k - 1
        while i >= 0 and y >= first:
            y -= tall(i)
            if y + tall(i) - ch >= first:
                one(i, y)
            i -= 1
        # A line scrolling out the top is drawn whole, and its upper part ran into the song's name (2026-12-09):
        # nothing of the list above ``first``.
        can.img[:max(0, int(first))] = 0
        if s["index"] < 0 and s["lead"] > 0:
            x = colw / 2 if align == "c" else colw - ch * 1.4 if align == "r" else ch * 1.4
            self._dots(can, left + x, anchor - 2 * ch, ch, min(1.0, max(0.0, s["position"] / s["lead"])))

    def _fit(self, text: str, w: int, h: int, scale: float = 1.0) -> Block:
        """The big line: as large as fits in three rows and 70% of the height; a bigger lyric
        size raises that, up to one more row and 92% at huge."""
        key = (text, w, h, scale)
        if key not in self._big:
            steps = self._coming[1] if self._coming and self._coming[0] == key else self._fitting(*key)
            for _ in steps:                    # begun ahead of time, or all of it now
                pass
        return self._big[key]

    def _ahead(self, text: str, w: int, h: int, scale: float) -> None:
        """Size the coming line a little at a time: whole, it cost up to 80 ms in the very picture
        the line started in."""
        key = (text, w, h, scale)
        if key in self._big:
            return
        if self._coming is None or self._coming[0] != key:
            self._coming = (key, self._fitting(*key))
        until = time.perf_counter() + AHEAD_S
        for _ in self._coming[1]:
            if time.perf_counter() >= until:
                return
        self._coming = None

    def _fitting(self, text: str, w: int, h: int, scale: float):
        """``_fit``'s work, stopping after each piece; the answer lands in ``_big``."""
        rows, room = 3 + int(scale - 1.0 + 0.5), h * min(0.92, 0.7 + 0.22 * (scale - 1.0))
        lo, hi = 8, max(9, int(h * 0.32 * scale))
        family, weight = styled(self.style, text, "Lyric Line", 800, self.japanese)
        while hi - lo > 2:
            mid = (lo + hi) // 2
            # Measured at one size and scaled: every size asked for costs the system's time.
            k = _REF / mid
            b = Block(text, _REF, int(w * 0.92 * k), weight, family)
            if len(b.rows) <= rows and b.height / k <= room and b.width / k <= w * 0.92:
                lo = mid
            else:
                hi = mid
            yield

        def inked(block: Block):
            for _a, _b, row in block.rows:
                TR.mask(row, block.px, block.weight, block.family, block.rtl)      # kept, for ``_ink``
                yield
            block.ink = _ink(block)

        lo = int(lo * 0.98)               # letters do not scale to the pixel
        got = Block(text, lo, int(w * 0.92), weight, family)
        yield
        # The rows are measured by the font's line box ("Ag"); Indian vowel signs and kana reach
        # past it. At huge on a short canvas (Bootleg's box) that ink ran off the top and the
        # bottom (2026-12-08): shrink until the ink itself fits.
        for _ in range(4):
            yield from inked(got)
            need = got.ink[1] - got.ink[0]
            if need <= room or got.px <= 8:
                break
            got = Block(text, max(8, int(got.px * room / need * 0.98)), int(w * 0.92), weight, family)
        yield from inked(got)
        # And the other way: a face whose letters sit small in a tall line (Microsoft Himalaya,
        # Tibetan) grows until its ink fills the room, while it still fits as wide.
        need = got.ink[1] - got.ink[0]
        if 0 < need < room * 0.6:
            grow = min(room * 0.85 / need, w * 0.92 / max(1, got.width), 2.0)
            if grow > 1.1:
                big = Block(text, int(got.px * grow), int(w * 0.92), weight, family)
                if len(big.rows) <= len(got.rows):
                    yield from inked(big)
                    if big.ink[1] - big.ink[0] <= room:
                        got = big
        if len(self._big) > 64:
            self._big.clear()
        self._big[(text, w, h, scale)] = got

    def _line(self, can: Canvas, ch: int, now: float, resting: bool, sweep: str, pop: str,
              scale: float) -> None:
        s = self.sheet
        ch = int(ch * scale)
        lines, index, synced, progress = s["lines"], s["index"], s["synced"], s["progress"]
        if resting:
            words = [i for i, t in enumerate(lines) if t.strip()]
            if words:
                at = next((n for n, i in enumerate(words) if i >= max(0, index)), 0)
                index = words[(at + int((now - self.paused) / SAVER_LINE_S)) % len(words)]
                synced, progress = False, 0.0
        text = lines[index] if 0 <= index < len(lines) else ""
        colw = int(can.w * 0.92)
        left = (can.w - colw) // 2
        if (index, s["id"]) != (self.line, self.line_id):
            first = self.line is None
            self.leaving = None if first else self.shown
            self.born = now - RISE_S if first else now
            self.line, self.line_id = index, s["id"]
        self.shown = self._fit(text, can.w, can.h, scale) if text.strip() else None
        e = 1.0 - (1.0 - min(1.0, max(0.0, (now - self.born) / RISE_S))) ** 3
        rise = can.h * 0.06
        gain = s["gain"] * (0.55 if s["playing"] == 0 else 1.0)
        old = self.leaving
        if old is not None:
            if e >= 1.0:
                self.leaving = None
            else:
                c = _mix(self._rgb(min(1.0, 0.40 * gain)), can.bg, e)
                self._block(can, old, left, int((can.h - old.height) / 2 - rise * e), colw, "c", c, c, 0)
        b = self.shown
        if e >= 1.0 and not resting:
            coming = next((t for t in lines[max(0, index + 1):index + 3] if t.strip()), "")
            if coming:
                self._ahead(coming, can.w, can.h, scale)
        if b is None:
            fill = (s["position"] / s["lead"] if s["lead"] > 0 else 1.0) if index < 0 else progress
            self._dots(can, can.w / 2, can.h / 2, ch * 1.4, min(1.0, max(0.0, fill)))
            return
        seen = 0.25 + 0.75 * e
        hi = _mix(can.bg, self._rgb(min(1.0, gain)), seen)
        lo = _mix(can.bg, self._rgb(min(1.0, 0.40 * gain)), seen)
        roman = s.get("roman") or ()
        said = roman[index] if 0 <= index < len(roman) else ""
        fit_h = can.h
        for _ in range(3):
            # The reading: readable, but never louder than the line (it was 28 px under a 12 px
            # line at huge on a short box).
            u_px = max(8, int(min(b.px * 0.6, max(ch * 0.7, b.px * 0.26))))
            under = Block(said, u_px, colw, 400) if said.strip() else None
            # Centred by the ink, not the line box: vowel signs and kana reach past the box.
            ink_top, ink_bottom = getattr(b, "ink", (0, b.height))
            below = (b.height + b.px * 0.1 + under.height - ink_bottom) if under else 0
            body = ink_bottom - ink_top + max(0, below)
            if body <= can.h or b.px <= 8:
                break
            # The reading under the line pushed it off the canvas (big sizes, short boxes): the
            # line gives up the room (2026-12-08).
            fit_h = int(fit_h * can.h / body * 0.97)
            b = self.shown = self._fit(text, can.w, fit_h, scale)
        if under is not None and body > can.h:          # still no room: the line alone
            under, below = None, 0
            ink_top, ink_bottom = getattr(b, "ink", (0, b.height))
            body = ink_bottom - ink_top
        top = int((can.h - body) / 2 - ink_top + rise * (1.0 - e))
        if body <= can.h:
            top = max(-ink_top, min(top, can.h - ink_bottom - max(0, int(below))))
        if synced:
            sung = sung_clusters(b, progress)
            k_pop, span = self._pop(b, sung, (s["id"], index), now, pop, sweep)
            self._block(can, b, left, top, colw, "c", lo, hi, sung, self._chorus(index), k_pop, span)
        else:
            self._block(can, b, left, top, colw, "c", hi, hi, len(b.clusters), self._chorus(index))
        if under:
            c = self._rgb(min(1.0, 0.5 * gain * seen))
            self._block(can, under, left, int(top + b.height + b.px * 0.1), colw, "c", c, c, 0)

    def _tty(self, can: Canvas, ch: int, now: float) -> None:
        s = self.sheet
        lines, i = s["lines"], s["index"]
        if not 0 <= i < len(lines):
            return
        if (i, s["id"]) != self.tty:
            self.tty_changed = 0.0 if self.tty is None or self.tty[1] != s["id"] else now
            self.tty = (i, s["id"])
        band = s.get("band") or (0.1, 0.95)
        y0, y1 = band[0] * can.h, band[1] * can.h
        band_h = max(y1 - y0, ch * 4)
        colw = int(can.w * 0.92)
        left = (can.w - colw) // 2
        text = lines[i]
        key = ("tty", text, colw, int(band_h), ch)
        if key != self.key:
            size = ch * 3.2
            while True:
                family, weight = tty_face(text, 700, self.style)
                b = Block(text, int(size), colw, weight, family)
                if (len(b.rows) <= 3 and b.height <= band_h * 0.5) or size <= ch * 0.9:
                    break
                size *= 0.9
            self.key, self.blocks = key, [b]
        b = self.blocks[0]
        top = int(y0 + (band_h - b.height) / 2)
        hot = min(1.0, 0.95 * s["gain"])
        hi = self._rgb(hot)
        sung = sung_clusters(b, s["progress"]) if s["synced"] else len(b.clusters)
        for r, (a, end, row) in enumerate(b.rows):
            m, pad = TR.mask(row, b.px, b.weight, b.family, b.rtl)
            cut = b.cut(r, sung)
            width = b.widths[r]
            rx = b.x_of(r, left, colw, "c")
            if cut > 0:
                clip = None if cut >= width else (pad + width - cut, m.shape[1]) if b.rtl else (0, pad + cut)
                can.blit(m, rx - pad, top + r * b.line_h - pad, hi, clip)
        typing = s["synced"] and 0.0 < s["progress"] < 1.0
        blink = int(now * 2.2) % 2 == 0
        if s["playing"] != 0 and (typing or blink):
            r = next((r for r, (a, end, _t) in enumerate(b.rows) if sung <= end), len(b.rows) - 1)
            if b.rows:
                cut = b.cut(r, sung)
                rx = b.x_of(r, left, colw, "c")
                at = rx + (b.widths[r] - cut if b.rtl else cut)
            else:
                r, at = 0, can.w // 2
            cell_w = TR.size("M", b.px, b.weight, b.family)[0]
            x0 = int(at - cell_w * 0.85 if b.rtl else at + cell_w * 0.15)
            can.fill(x0, int(top + r * b.line_h + b.line_h * 0.12), x0 + int(cell_w * 0.62),
                     int(top + (r + 1) * b.line_h - b.line_h * 0.08), hi)
        moved = 1.0 if self.tty_changed == 0.0 else min(1.0, max(0.0, (now - self.tty_changed) / TTY_SHIFT_S))
        ease = 1.0 - (1.0 - moved) ** 2
        px = int(ch * 0.95)
        row_h = ch * 1.25
        line_h = TR.size("Ag", px, 400, tty_face("Ag", 400, self.style)[0])[1]
        k, j = 0, i - 1
        while j >= 0 and k < len(TTY_RANKS):
            t = lines[j]
            j -= 1
            if not t.strip():
                continue
            level = (TTY_RANKS[0] + (hot - TTY_RANKS[0]) * (1.0 - moved) if k == 0
                     else TTY_RANKS[k - 1] + (TTY_RANKS[k] - TTY_RANKS[k - 1]) * moved)
            y = top - row_h * (k + 0.6) + row_h * (1.0 - ease) - line_h
            if y < y0:
                break
            rtl = right_to_left(t)
            family = tty_face(t, 400, self.style)[0]
            if TR.size(t, px, 400, family, rtl)[0] > colw:
                cs = LT.clusters(t)
                while cs and TR.size("".join(cs) + "...", px, 400, family, rtl)[0] > colw:
                    cs.pop()
                t = "".join(cs) + "..."
            tw = TR.size(t, px, 400, family, rtl)[0]
            m, pad = TR.mask(t, px, 400, family, rtl)
            can.blit(m, (can.w - tw) // 2 - pad, int(y) - pad, self._rgb(min(1.0, level)))
            k += 1
