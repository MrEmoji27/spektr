"""Real pixels by kitty's graphics protocol: kitty and Ghostty draw it, and have no sixel."""
from __future__ import annotations

import base64
import os
import zlib
from functools import lru_cache
from pathlib import Path

import numpy as np

from .sixel import _DOT, BRAILLE, _rgb, _spans, is_dots

#: Under the text and under cells with a background of their own: a panel covers the picture.
UNDER = -1_073_741_825
#: Two names in turn: the new picture is up before the old one goes, so nothing blinks.
IDS = (7301, 7302)
CHUNK = 4096                       # the most base64 one command may carry
SHM = Path("/dev/shm")
MAX_UNREAD = 2                     # pictures the terminal has not picked up yet
STALE_S = 1.0


def _put(control: str, payload: str = "") -> str:
    return f"\x1b_G{control};{payload}\x1b\\" if payload else f"\x1b_G{control}\x1b\\"


def question(shm_name: str | None) -> str:
    """Ask whether pictures are drawn, by plain text and (with a name) by shared memory."""
    out = _put("i=31,s=1,v=1,a=q,t=d,f=24", "AAAA")
    if shm_name:
        out += _put("i=32,s=1,v=1,a=q,t=s,f=24", base64.b64encode(shm_name.encode()).decode())
    return out


def colours(hexes, background: str) -> np.ndarray:
    """The ramp as RGBA pixels in memory order, the background last."""
    return np.array([r | g << 8 | b << 16 | 255 << 24 for r, g, b in map(_rgb, [*hexes, background])], dtype="<u4")


@lru_cache(maxsize=8)
def _pixel_map(n: int, cell: int, per_cell: int, size: int) -> np.ndarray:
    """For each pixel along one axis the dot it belongs to; ``n`` in the gaps between dots."""
    start, end = _spans(n, cell, per_cell)
    out = np.full(size, n, dtype=np.intp)
    for k, (a, b) in enumerate(zip(start.tolist(), end.tolist())):
        out[a:b] = k
    return out


def raster(codes: np.ndarray, cidx: np.ndarray, cell_px: tuple[int, int], table: np.ndarray,
           scale: int = 1, skip: np.ndarray | None = None) -> np.ndarray | None:
    """A dot frame as RGBA pixels, the same dots ``sixel.image`` draws; None when it is not all dots.

    ``skip``: screen cells that belong to a panel, left see-through."""
    if not is_dots(codes):
        return None
    rows, cols = codes.shape
    cw, ch = cell_px
    h, w = rows * ch // scale, cols * cw // scale
    bits = np.where(codes > BRAILLE, codes - BRAILLE, 0)
    lit = table[cidx]
    dots = np.full((rows * 4 + 1, cols * 2 + 1), table[-1], dtype="<u4")
    for k, (r, c) in enumerate(_DOT):
        dots[r:rows * 4:4, c:cols * 2:2] = np.where(bits >> k & 1, lit, table[-1])
    wide = dots.take(_pixel_map(cols * 2, cw, 2 * scale, w), axis=1)
    img = wide.take(_pixel_map(rows * 4, ch, 4 * scale, h), axis=0)
    if skip is not None:
        for r in np.flatnonzero(skip.any(axis=1)).tolist():
            edges = np.flatnonzero(np.diff(np.concatenate(([0], skip[r].astype(np.int8), [0]))))
            for c0, c1 in zip(edges[0::2].tolist(), edges[1::2].tolist()):
                img[r * ch:(r + 1) * ch, c0 * cw:c1 * cw] = 0
    return img


class Pictures:
    """The picture on screen: sends the next one, takes the last one away, and cleans up."""

    def __init__(self, shared: bool = False, folder: Path = SHM) -> None:
        self.shared = shared
        self.up = False
        self.dirty = True                  # something was written on the cells over the picture
        self.where: tuple | None = None
        self._folder = folder
        self._turn = 0
        self._count = 0
        self._sent: list[tuple[Path, float]] = []
        if shared:
            self._sweep()

    def _sweep(self) -> None:
        """Pictures left by a spektr that was killed."""
        for path in self._folder.glob("spektr-*-*"):
            try:
                os.kill(int(path.name.split("-")[1]), 0)
            except ProcessLookupError:
                path.unlink(missing_ok=True)
            except (ValueError, OSError):
                pass

    def behind(self, now: float) -> bool:
        """Whether the terminal still has pictures to pick up: it deletes each one it has read."""
        self._sent = [(p, t) for p, t in self._sent if p.exists()]
        if len(self._sent) < MAX_UNREAD:
            return False
        if now - self._sent[0][1] < STALE_S:
            return True
        self.clean()                       # it is not reading at all: do not wait for ever
        return False

    def clean(self) -> None:
        for path, _t in self._sent:
            path.unlink(missing_ok=True)
        self._sent = []

    def show(self, img: np.ndarray, cols: int, rows: int, now: float) -> str:
        """The commands that put ``img`` over ``cols`` x ``rows`` cells from the cursor on."""
        new, old = IDS[self._turn], IDS[1 - self._turn]
        self._turn = 1 - self._turn
        h, w = img.shape
        head = f"a=T,q=2,f=32,s={w},v={h},i={new},p=1,c={cols},r={rows},C=1,z={UNDER}"
        out = self._by_memory(head, img, now) if self.shared else None
        if out is None:
            out = self._by_text(head, img)
        self.up = True
        return out + _put(f"a=d,d=I,i={old},q=2")

    def _by_memory(self, head: str, img: np.ndarray, now: float) -> str | None:
        self._count += 1
        path = self._folder / f"spektr-{os.getpid()}-{self._count}"
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with open(fd, "wb") as f:
                f.write(img)
        except OSError:                    # full, or not there: this one goes as text
            path.unlink(missing_ok=True)
            return None
        self._sent.append((path, now))
        return _put(f"{head},t=s,S={img.nbytes}", base64.b64encode(f"/{path.name}".encode()).decode())

    @staticmethod
    def _by_text(head: str, img: np.ndarray) -> str:
        data = base64.b64encode(zlib.compress(np.ascontiguousarray(img), 1)).decode("ascii")
        parts = [data[i:i + CHUNK] for i in range(0, len(data), CHUNK)]
        last = len(parts) - 1
        return "".join(_put((f"{head},t=d,o=z," if k == 0 else "q=2,") + f"m={int(k < last)}", part)
                       for k, part in enumerate(parts))

    def drop(self) -> str:
        """Take the picture away: text comes next, or the end."""
        if not self.up:
            return ""
        self.up, self.dirty, self.where = False, True, None
        return "".join(_put(f"a=d,d=I,i={k},q=2") for k in IDS)
