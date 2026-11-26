"""Torture spektr in a real terminal and say PASS or FAIL.

Unit tests drive the widget with a fake terminal. This drives the real app in a real Windows
Terminal window, fed made-up music, and does what people do to a terminal: resize it in a storm,
zoom the font, flip pixels on and off, change theme, and throw banners over the picture. Then it
checks what a person would see break:

- no error, nothing quarantined;
- no key press that nobody pressed (a terminal answer that leaked into the input, termcaps.py);
- the write queue never runs away, and drains when the picture stops;
- after a zoom the cell size spektr knows is the new one (app.py ``on_resize``).

    python tools/term_stress.py            # Windows: opens a maximized WT window, ~45 s, closes it
    python tools/term_stress.py --inner OUT.json   # in any terminal, by hand (no resizes, no zoom)

It runs on a temporary settings folder (pixels sixel, unlimited fps, no glow), never the user's.
Zoom and resize go only to the test's own window, and keys are sent only while it has focus: click
away and those steps are skipped, not sent somewhere else.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUEUE_MAX = 6          # the writer queue may hold this many writes in a steady phase
#: In a storm (mode switches with their name cards, theme changes, banners, a resize storm, a zoom)
#: Textual repaints the whole screen itself, past spektr's backlog guard: measured 7-22 on
#: 2026-11-07, drained to 0 the moment it settles. Allowed this many there; a runaway (before the
#: guard the queue only grew) is still caught.
STORM_QUEUE_MAX = 30
STORMS = ("tour", "themes", "banners", "resize", "zoom")
DRAIN_S = 1.5          # and must be (nearly) empty this long after the picture stops


def music(rate: int = 48000, secs: float = 60.0):
    """Made-up music, the same every run: a kick every beat at 140 BPM, hats, a saw bass."""
    import numpy as np

    n = int(rate * secs)
    t = np.arange(n) / rate
    beat = 60 / 140
    phase = (t % beat) / beat
    kick = np.sin(2 * np.pi * 55 * t * (1 - 0.5 * phase)) * np.exp(-phase * 12)
    rng = np.random.default_rng(7)
    hat = rng.standard_normal(n) * np.exp(-(((t + beat / 2) % beat) / beat) * 40) * 0.3
    saw = ((t * 110) % 1.0 - 0.5) * 0.25 * (1 + np.sin(2 * np.pi * t / 8))
    mono = (kick + hat + saw).astype(np.float32) * 0.5
    return rate, np.stack([mono, np.roll(mono, 40)], axis=1)


# ---- inside the app ------------------------------------------------------------------------------

def inner(out: str) -> None:
    sys.path.insert(0, str(ROOT))
    from spektr_audio.audio import capture as C
    from spektr_audio.ui import banner
    from spektr_audio.ui import widget as W

    rate, audio = music()
    rep = {"errors": [], "keys": [], "phases": [], "frames": 0, "cells": []}
    queue_by_phase: dict = {}
    phase = {"name": "start"}
    C.Capture.start = lambda self: setattr(self, "_running", True)          # no real device

    orig_paint = W.AudioVisualizer._paint

    def paint(self):
        try:
            orig_paint(self)
        except Exception:
            rep["errors"].append(traceback.format_exc(limit=6))
            raise
        rep["frames"] += 1
        q = getattr(getattr(self.app._driver, "_writer_thread", None), "_queue", None)
        if q is not None:
            name = phase["name"]
            queue_by_phase[name] = max(queue_by_phase.get(name, 0), q.qsize())

    W.AudioVisualizer._paint = paint

    from spektr_audio.ui import app as A

    orig_event = A.Spektr.on_event

    async def on_event(self, event):
        from textual import events

        if isinstance(event, events.Key):
            rep["keys"].append(event.key)
        return await orig_event(self, event)

    A.Spektr.on_event = on_event

    def feed(viz):
        ring = viz.capture.ring
        at, block, t0 = 0, 512, time.monotonic()
        while at < audio.shape[0]:
            due = (time.monotonic() - t0) * rate
            while at < due and at < audio.shape[0]:
                ring.push(audio[at:at + block])
                at += block
            time.sleep(0.005)

    orig_mount = W.AudioVisualizer.on_mount

    def on_mount(self):
        orig_mount(self)
        self.capture.samplerate = rate
        threading.Thread(target=feed, args=(self,), daemon=True).start()
        threading.Thread(target=plan, args=(self,), daemon=True).start()

    W.AudioVisualizer.on_mount = on_mount
    win = Window()

    def step(name):
        phase["name"] = name
        rep["phases"].append(name)

    def plan(viz):
        app = viz.app
        do = app.call_from_thread
        try:
            time.sleep(3.0)
            rep["sixel"] = bool(viz._sixel_wanted())
            rep["cells"].append(("start", app.termcaps.cell_px))
            step("tour")
            for name in ("Scatter", "Star Trails", "Gonio Beat", "Tunnel", "Bars", "Chladni",
                         "Lanterns", "Vinyl"):
                do(viz.set_mode, name)
                time.sleep(2.0)
            do(viz.set_mode, "Scatter")
            step("pixels")
            for i in range(8):
                do(viz.set_pixels, "text" if i % 2 == 0 else "sixel")
                time.sleep(0.5)
            do(viz.set_mode, "Lanterns")          # the rest over a scene at fine detail
            time.sleep(1.0)
            step("themes")
            for name in ("nord", "gruvbox", "dracula", "hackerman", "ruby", "classic"):
                do(lambda n=name: viz.apply_theme(n, remember=False))
                time.sleep(0.4)
            step("banners")
            for i in range(5):
                do(lambda i=i: banner.show(app, f"stress {i}", [("banner", "over the picture")]))
                time.sleep(0.6)
            time.sleep(2.0)
            step("resize")
            rep["resize"] = win.storm()
            time.sleep(2.0)
            step("zoom")
            rep["zoom"] = win.zoom(+2)
            time.sleep(1.5)
            rep["cells"].append(("zoomed", app.termcaps.cell_px))
            win.zoom(0)
            time.sleep(1.5)
            rep["cells"].append(("back", app.termcaps.cell_px))
            step("drain")
            do(viz.set_mode, "Bars")
            time.sleep(DRAIN_S)
            q = getattr(getattr(app._driver, "_writer_thread", None), "_queue", None)
            rep["drained"] = q.qsize() if q is not None else None
            rep["quarantined"] = sorted(viz.quarantine.disabled)
            rep["sync"] = bool(getattr(app, "_sync_available", False))
            rep["wt"] = bool(os.environ.get("WT_SESSION"))
            rep["size"] = list(app.size)
        except Exception:
            rep["errors"].append(traceback.format_exc(limit=6))
        rep["queue"] = queue_by_phase
        Path(out).write_text(json.dumps(rep), encoding="utf-8")
        app.call_from_thread(app.exit)

    sys.argv = ["spektr"]
    from spektr_audio import cli

    cli.main()


class Window:
    """The terminal window this runs in (Windows only): resize it and zoom it, but only while it
    is the window in front, so nothing goes to a window the user switched to."""

    def __init__(self):
        self.hwnd = None
        if sys.platform == "win32":
            import ctypes

            self.u = ctypes.windll.user32
            self.hwnd = self.u.GetForegroundWindow()       # the window that just opened: ours

    def _mine(self) -> bool:
        return bool(self.hwnd) and self.u.GetForegroundWindow() == self.hwnd

    def storm(self) -> str:
        if not self._mine():
            return "skipped: not in front"
        self.u.ShowWindow(self.hwnd, 9)                     # SW_RESTORE
        for i in range(16):
            w, h = 700 + (i * 157) % 900, 400 + (i * 97) % 500
            self.u.SetWindowPos(self.hwnd, 0, 40, 40, w, h, 0x0004 | 0x0010)   # NOZORDER|NOACTIVATE
            time.sleep(0.2)
        self.u.ShowWindow(self.hwnd, 3)                     # SW_MAXIMIZE
        return "done"

    def zoom(self, steps: int) -> str:
        """``steps`` ctrl+= (in), or ctrl+0 (back to the profile's size) for 0."""
        if not self._mine():
            return "skipped: not in front"
        ctrl, key = 0x11, (0xBB if steps else 0x30)        # VK_OEM_PLUS ('='), '0'
        for _ in range(max(steps, 1)):
            self.u.keybd_event(ctrl, 0, 0, 0)
            self.u.keybd_event(key, 0, 0, 0)
            self.u.keybd_event(key, 0, 2, 0)
            self.u.keybd_event(ctrl, 0, 2, 0)
            time.sleep(0.3)
        return "done"


# ---- outside: launch, wait, judge ----------------------------------------------------------------

def judge(rep: dict) -> list[str]:
    bad = []
    if rep.get("errors"):
        bad.append(f"errors: {len(rep['errors'])}\n" + rep["errors"][0])
    if rep.get("quarantined"):
        bad.append(f"quarantined: {rep['quarantined']}")
    # Zoom keys are the terminal's own; spektr should see no key at all.
    if rep.get("keys"):
        bad.append(f"keys nobody pressed: {rep['keys'][:20]}")
    for name, n in rep.get("queue", {}).items():
        limit = STORM_QUEUE_MAX if name in STORMS else QUEUE_MAX
        if n > limit:
            bad.append(f"queue {n} in {name} (max {limit})")
    if (rep.get("drained") or 0) > 1:
        bad.append(f"queue {rep['drained']} {DRAIN_S} s after the picture stopped")
    cells = dict(rep.get("cells", []))
    # Windows Terminal answers a fixed virtual 10x20 cell however far it is zoomed and scales sixel
    # with the font (measured 2026-11-07: 120 -> 92 columns, still 10x20), so there the size must
    # not change. Elsewhere a zoom must be heard.
    wt = rep.get("wt", False)
    if rep.get("zoom") == "done" and cells.get("start") and wt and cells.get("zoomed") != cells.get("start"):
        bad.append(f"cell size changed in Windows Terminal: {cells}")
    if rep.get("zoom") == "done" and cells.get("start") and not wt and cells.get("zoomed") == cells.get("start"):
        bad.append(f"cell size not asked again after zoom: still {cells['start']}")
    if rep.get("frames", 0) < 300:
        bad.append(f"only {rep.get('frames')} frames")
    return bad


def outer() -> int:
    if sys.platform != "win32":
        print("Run inside the terminal to test: python tools/term_stress.py --inner out.json")
        return 2
    tmp = Path(tempfile.mkdtemp(prefix="spektr-stress-"))
    cfg = tmp / "spektr"
    cfg.mkdir()
    (cfg / "config.json").write_text(json.dumps({
        "mode": "Scatter", "pixels": "sixel", "fps": 0, "glow": False, "splash": False,
        "startup_check": False, "theme": "classic"}), encoding="utf-8")
    out = tmp / "stress.json"
    run = tmp / "run.cmd"
    run.write_text("@echo off\r\nset NO_COLOR=\r\n"
                   f"set APPDATA={tmp}\r\ncd /d {ROOT}\r\n"
                   f'"{sys.executable}" "{Path(__file__)}" --inner "{out}" 2> "{tmp / "err.txt"}"\r\n',
                   encoding="ascii")
    subprocess.Popen(["wt.exe", "-w", "new", "--maximized", "cmd", "/c", str(run)])
    end = time.monotonic() + 120
    while time.monotonic() < end and not out.exists():
        time.sleep(1.0)
    if not out.exists():
        err = (tmp / "err.txt").read_text(encoding="utf-8", errors="replace") if (tmp / "err.txt").exists() else ""
        print("FAIL: no report in 120 s\n" + err[-2000:])
        return 1
    time.sleep(1.0)
    rep = json.loads(out.read_text(encoding="utf-8"))
    print(f"size {rep.get('size')}  sixel {rep.get('sixel')}  sync {rep.get('sync')}  frames {rep.get('frames')}")
    print(f"resize {rep.get('resize')}  zoom {rep.get('zoom')}  cells {rep.get('cells')}")
    print(f"queue max by phase {rep.get('queue')}  drained {rep.get('drained')}  keys {len(rep.get('keys', []))}")
    bad = judge(rep)
    print("PASS" if not bad else "FAIL\n  " + "\n  ".join(bad))
    if not bad:
        shutil.rmtree(tmp, ignore_errors=True)
    else:
        print(f"report kept: {out}")
    return 0 if not bad else 1


if __name__ == "__main__":
    if "--inner" in sys.argv:
        inner(sys.argv[sys.argv.index("--inner") + 1])
    else:
        raise SystemExit(outer())
