"""Count the torn frames a person would see, in a real Windows Terminal.

The unit tests read bytes. This reads the screen. It opens a maximized Windows Terminal on a copy
of the user's settings, runs the real app on made-up music with one change: the mode on screen
lights every dot, so the picture is a solid slab of the theme's brightest colour. Anything that is
not that colour inside the picture is something else showing through: Textual's text copy of the
picture, a blanked row, the background.

Then it makes Textual paint over the picture, the two ways it does in real use:

- ``repaint``: a full Textual repaint four times a second (a theme change, a toast, a panel closing);
- ``banners``: a banner every 1.2 s, unfolding and folding over the picture.

All the while it grabs a strip of the screen about 35 times a second and counts the grabs where
the slab is broken:

- ``band``: ten or more pixel rows in a row gone dark, the whole strip wide (a wiped row);
- ``dim``: the slab as a whole under 93% of its usual brightness (text where pixels should be).

    python tools/tear_probe.py              # with the one-write repair (ride_along)
    python tools/tear_probe.py --no-ride    # as it was before: the repair one tick later
    python tools/tear_probe.py --both       # one after the other, the two lines to compare
    python tools/tear_probe.py --text       # the same slab as braille text, pixels off

Glow is switched off in the copy: the shader blurs what this measures, and a killed probe must not
leave it in the terminal's settings. The user's real settings folder is never written.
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
sys.path.insert(0, str(Path(__file__).resolve().parent))

STRIP_AT = 0.22        # the strip's left edge, as a share of the screen's width: clear of the banners
STRIP_W = 160
BAND_ROWS = 10
EDGE = 45              # pixel rows left out at the slab's top and bottom (two cell rows)
DIM = 0.93
PHASES = (("steady", 4.0), ("repaint", 8.0), ("banners", 9.0), ("settle", 2.0))


# ---- inside the app ------------------------------------------------------------------------------

def inner(out: str, ride: bool) -> None:
    sys.path.insert(0, str(ROOT))
    import numpy as np
    from term_stress import music

    import spektr_audio.modes as M
    from spektr_audio.audio import capture as C
    from spektr_audio.ui import banner
    from spektr_audio.ui import widget as W

    rate, audio = music(secs=40.0)
    rep = {"errors": [], "phases": [], "rides": 0, "ride": ride}
    C.Capture.start = lambda self: setattr(self, "_running", True)          # no real device

    glyph = 0x2588 if "--text" in sys.argv else 0x28FF       # a full block is text; full braille is dots

    def lit(ctx):
        codes = np.full((ctx.h, ctx.w), glyph, dtype=np.uint32)
        return codes, ctx.ramp(np.ones((ctx.h, ctx.w), dtype=np.float32))

    object.__setattr__(M.get("Scatter"), "fn", lit)        # Mode is frozen

    orig_ride = W.AudioVisualizer.ride_along

    def ride_along(self, update=None):
        rep["rides"] += 1
        if ride:
            orig_ride(self, update)
        else:
            self.note_textual_paint(update)

    W.AudioVisualizer.ride_along = ride_along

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

    def plan(viz):
        app = viz.app
        do = app.call_from_thread
        try:
            time.sleep(3.0)
            rep["sixel"] = bool(viz._sixel_wanted())
            rep["sync"] = bool(getattr(app, "_sync_available", False))
            rep["size"] = list(app.size)
            for name, secs in PHASES:
                rep["phases"].append((name, time.time()))
                end = time.monotonic() + secs
                i = 0
                while time.monotonic() < end:
                    if name == "repaint":
                        do(viz.refresh)
                        time.sleep(0.25)
                    elif name == "banners":
                        do(lambda i=i: banner.show(app, f"probe {i}", [("banner", "over the picture")], timeout=0.6))
                        time.sleep(1.2)
                    else:
                        time.sleep(0.1)
                    i += 1
            rep["phases"].append(("end", time.time()))
            rep["quarantined"] = sorted(viz.quarantine.disabled)
        except Exception:
            rep["errors"].append(traceback.format_exc(limit=6))
        Path(out).write_text(json.dumps(rep), encoding="utf-8")
        app.call_from_thread(app.exit)

    sys.argv = ["spektr"]
    from spektr_audio import cli

    cli.main()


# ---- outside: launch, grab, judge ----------------------------------------------------------------

def _settings(tmp: Path, text: bool = False) -> None:
    cfg = tmp / "spektr"
    cfg.mkdir()
    mine = Path(os.environ.get("APPDATA", "")) / "spektr" / "config.json"
    try:
        data = json.loads(mine.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {"pixels": "sixel", "fps": 0, "theme": "ruby"}
    data.update({"mode": "Scatter", "glow": False, "splash": False, "startup_check": False,
                 "shuffle": False, "tips": False, "loadout": None})
    if text:
        data["pixels"] = "text"
    (cfg / "config.json").write_text(json.dumps(data), encoding="utf-8")


def run(ride: bool, text: bool = False) -> dict | None:
    import numpy as np
    from PIL import ImageGrab

    tmp = Path(tempfile.mkdtemp(prefix="spektr-tear-"))
    _settings(tmp, text)
    out = tmp / "probe.json"
    cmd = tmp / "run.cmd"
    cmd.write_text("@echo off\r\nset NO_COLOR=\r\n"
                   f"set APPDATA={tmp}\r\ncd /d {ROOT}\r\n"
                   f'"{sys.executable}" "{Path(__file__)}" --inner "{out}" {"" if ride else "--no-ride"}'
                   f'{" --text" if text else ""}'
                   f' 2> "{tmp / "err.txt"}"\r\n', encoding="ascii")
    subprocess.Popen(["wt.exe", "-w", "new", "--maximized", "cmd", "/c", str(cmd)])
    width, height = ImageGrab.grab().size
    box = (int(width * STRIP_AT), 0, int(width * STRIP_AT) + STRIP_W, height)
    grabs = []
    end = time.monotonic() + 90
    while time.monotonic() < end and not out.exists():
        at = time.time()
        im = np.asarray(ImageGrab.grab(bbox=box).convert("RGB"), dtype=np.int16)
        grabs.append((at, im.max(axis=2).astype(np.uint8)))            # brightness, 0..255
        time.sleep(0.008)
    if not out.exists():
        err = (tmp / "err.txt").read_text(encoding="utf-8", errors="replace") if (tmp / "err.txt").exists() else ""
        print("FAIL: no report in 90 s\n" + err[-2000:])
        return None
    time.sleep(0.5)
    rep = json.loads(out.read_text(encoding="utf-8"))
    shutil.rmtree(tmp, ignore_errors=True)

    marks = rep["phases"]
    span = {name: (at, marks[i + 1][1]) for i, (name, at) in enumerate(marks[:-1])}
    steady = [g for at, g in grabs if span["steady"][0] + 1.0 <= at < span["steady"][1]]
    if len(steady) < 20:
        print("FAIL: too few steady grabs to know what the picture looks like")
        return None
    ref = np.median(np.stack(steady), axis=0)
    level = float(np.percentile(ref, 90))
    rows = np.flatnonzero((ref > level * 0.6).mean(axis=1) > 0.9)       # pixel rows that are slab
    if rows.size < 100 or level < 60:
        from PIL import Image

        shot = Path(tempfile.gettempdir()) / "spektr-tear-strip.png"
        Image.fromarray(ref.astype(np.uint8)).save(shot)
        print(f"what the strip looked like: {shot}")
        print(f"FAIL: no lit slab found in the strip (level {level:.0f}, rows {rows.size})")
        return None
    rows = rows[EDGE:-EDGE]        # not the top and bottom rows: the header and footer come and go with the mouse
    usual = float(ref[rows].mean())
    result = {"ride": ride, "sixel": rep.get("sixel"), "sync": rep.get("sync"), "size": rep.get("size"),
              "errors": rep.get("errors"), "rides": rep.get("rides"), "phases": {}}
    for name, (t0, t1) in span.items():
        n = band = dim = 0
        for at, g in grabs:
            if not t0 <= at < t1:
                continue
            n += 1
            part = g[rows]
            dark = (part > level * 0.6).mean(axis=1) < 0.3
            run_len = best = 0
            for d in dark.tolist():
                run_len = run_len + 1 if d else 0
                best = max(best, run_len)
            if best >= BAND_ROWS:
                band += 1
            elif float(part.mean()) < usual * DIM:
                dim += 1
        result["phases"][name] = {"grabs": n, "band": band, "dim": dim}
    return result


def show(res: dict) -> None:
    print(f"{'one write (ride_along)' if res['ride'] else 'as before (repair a tick later)'}: "
          f"size {res['size']}  sixel {res['sixel']}  sync {res['sync']}  Textual paints {res['rides']}"
          + (f"  ERRORS {len(res['errors'])}" if res["errors"] else ""))
    for name, p in res["phases"].items():
        print(f"  {name:8} grabs {p['grabs']:4}  band {p['band']:3}  dim {p['dim']:3}")
    if res["errors"]:
        print(res["errors"][0])


def outer(argv: list[str]) -> int:
    if sys.platform != "win32":
        print("Windows Terminal only.")
        return 2
    modes = (False, True) if "--both" in argv else ((False,) if "--no-ride" in argv else (True,))
    bad = 0
    for ride in modes:
        res = run(ride, "--text" in argv)
        if res is None:
            return 1
        show(res)
        if ride:
            bad += sum(p["band"] + p["dim"] for p in res["phases"].values()) + len(res["errors"] or [])
        time.sleep(1.5)
    return 0 if not bad else 1


if __name__ == "__main__":
    if "--inner" in sys.argv:
        inner(sys.argv[sys.argv.index("--inner") + 1], "--no-ride" not in sys.argv)
    else:
        raise SystemExit(outer(sys.argv[1:]))
