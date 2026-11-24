"""Print one lyric mode's frame as text: python tools/lyric_peek.py MODE SONG SCRIPT [SECONDS] [WxH]"""
from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
import numpy as np
import spektr_audio.modes as M
from spektr_audio.render import SPACE
from lyric_speed import SONGS, view
from mode_speed import ctx_for

def frame(name, song, script, secs, w, h):
    m = next(m for m in M.MODES if m.name == name)
    state = {}
    out = c = None
    for k in range(int(secs * 60) + 1):
        c = ctx_for(k, state, w, h)
        c.lyric = view(SONGS[song], k / 60.0)
        c.lyric_script = script
        c.overlay = [] if script == "native" else None
        c.overlay_big = False
        out = m.fn(c)
    return np.asarray(out[0]), c.overlay

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    secs = float(a[3]) if len(a) > 3 else 3.5
    w, h = (int(v) for v in (a[4] if len(a) > 4 else "120x30").split("x"))
    codes, over = frame(a[0], a[1], a[2], secs, w, h)
    for row in codes:
        s = "".join(chr(int(c)) if int(c) not in (0, SPACE, 0x200B) else (" " if int(c) != 0x200B else "") for c in row).rstrip()
        print(s)
    if over:
        print("OVERLAY:", over)
