"""How fast does this terminal take a frame? Bytes in, milliseconds until it has read them all.

Run it inside the terminal to measure (it needs the window; about 20 s):

    python tools/term_rate.py [OUT.json]

It builds real frames at the size of the window (pixel frames at double detail and text frames,
light and heavy modes), writes each the way the app does, in a synchronized-output bracket, and
puts a cursor-position request behind it. A terminal answers that only after it has read
everything before it. The time from the write to the answer is how long the frame kept the
terminal busy. Windows Terminal stops honouring the bracket after 100 ms and shows whatever it has
read so far, so a frame that takes longer than that can be seen half drawn.

The numbers feed `SIXEL_BYTES_S` and `TEXT_BYTES_S` in ui/widget.py (the byte budget).
"""
from __future__ import annotations

import json
import os
import re
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

PIXEL_MODES = ("Gonio", "Tunnel", "Rain", "Scatter", "Dither Storm", "Dither Storm Extreme")
TEXT_MODES = ("Bars", "Spectro", "Plasma", "Chladni")
REPEATS = 12
_CPR = re.compile(r"\x1b\[\d+;\d+R")


def _ask(payload: str, timeout: float = 3.0) -> float:
    """Write ``payload`` and a cursor-position request; seconds until the answer."""
    import msvcrt

    while msvcrt.kbhit():
        msvcrt.getwch()
    t0 = time.perf_counter()
    sys.stdout.write(payload + "\x1b[6n")
    sys.stdout.flush()
    reply, end = "", t0 + timeout
    while time.perf_counter() < end:
        if msvcrt.kbhit():
            reply += msvcrt.getwch()
            if _CPR.search(reply):
                return time.perf_counter() - t0
        else:
            time.sleep(0.0005)
    return float("nan")


def main(out: str | None) -> int:
    if os.name != "nt":
        print("Windows only for now (it reads the answer with msvcrt).")
        return 2
    import ctypes

    import mode_speed as S
    import numpy as np

    import spektr_audio.modes as M
    from spektr_audio.render import direct, sixel

    cols, lines = os.get_terminal_size()
    w, h = cols, lines - 2
    pal = S.PAL
    bg = getattr(getattr(pal, "theme", None), "bg", None) or "#000000"
    regs = sixel.registers(pal.hexes, bg)
    frames: list[tuple[str, str, str]] = []                       # (kind, mode, payload)
    for name in PIXEL_MODES:
        fn, st = M.get(name).fn, {}
        for k in range(40):
            res = fn(S.ctx_for(k, st, w * 2, h * 2))
        for k in range(40, 40 + REPEATS):
            res = fn(S.ctx_for(k, st, w * 2, h * 2))
            img = sixel.image(np.asarray(res[0]), np.asarray(res[1]), (10, 20), regs, 2)
            if img is not None:
                frames.append(("pixels", name, "\x1b[1;1H" + img))
    for name in TEXT_MODES:
        fn, st = M.get(name).fn, {}
        scr = direct.Screen(w, h, 0, 0)
        for k in range(40 + REPEATS):
            res = fn(S.ctx_for(k, st, w, h))
            scr.forget()                                           # every frame whole: the heavy case
            text = scr.frame(np.asarray(res[0]), np.asarray(res[1]), res[2] if len(res) > 2 else None,
                             pal, res[3] if len(res) > 3 else None, None)
            if k >= 40:
                frames.append(("text", name, text))

    k32 = ctypes.windll.kernel32
    h_in = k32.GetStdHandle(-10)
    old = ctypes.c_uint32()
    k32.GetConsoleMode(h_in, ctypes.byref(old))
    k32.SetConsoleMode(h_in, (old.value | 0x0200) & ~0x0002 & ~0x0004)
    rows = []
    try:
        sys.stdout.write("\x1b[?1049h\x1b[?25l\x1b[2J")
        _ask("")
        for kind, name, payload in frames:
            took = _ask("\x1b[?2026h" + payload + "\x1b[?2026l")
            rows.append((kind, name, len(payload.encode()), took))
            time.sleep(0.03)
    finally:
        sys.stdout.write("\x1b[?25h\x1b[?1049l")
        sys.stdout.flush()
        k32.SetConsoleMode(h_in, old.value)

    report = {"size": [cols, lines], "wt": bool(os.environ.get("WT_SESSION")), "modes": []}
    for kind in ("pixels", "text"):
        mine = [r for r in rows if r[0] == kind and r[3] == r[3]]
        for name in dict.fromkeys(r[1] for r in mine):
            sel = [r for r in mine if r[1] == name]
            kb = statistics.median(r[2] for r in sel) / 1024
            ms = statistics.median(r[3] for r in sel) * 1000
            worst = max(r[3] for r in sel) * 1000
            report["modes"].append({"kind": kind, "mode": name, "kb": round(kb, 1), "ms": round(ms, 1),
                                    "worst_ms": round(worst, 1), "kb_per_s": round(kb / (ms / 1000), 0)})
    lost = sum(1 for r in rows if r[3] != r[3])
    report["unanswered"] = lost
    text = json.dumps(report, indent=1)
    if out:
        Path(out).write_text(text, encoding="utf-8")
    print(f"size {cols}x{lines}  unanswered {lost}")
    for m in report["modes"]:
        print(f"  {m['kind']:6} {m['mode']:22} {m['kb']:7.1f} KB  {m['ms']:6.1f} ms  worst {m['worst_ms']:6.1f}"
              f"  {m['kb_per_s']:7.0f} KB/s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else None))
