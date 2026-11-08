"""Boot: a PC starting up to the music — POST, boot loader, service log, then a live process monitor."""
from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import Ctx, mode

DIM, TEXT, BRIGHT, HOT = 0.32, 0.55, 0.8, 1.0
POST_MEMORY_K = 1048576
QUIET_BEAT_S = 0.5
LOG_LINES = 22
REBOOT_AFTER_S = 40.0
REBOOT_MAX_S = 150.0
HALT_S = 1.6

ADMIN = "zemo"

DEVICES = (
    ("Primary Master ", lambda c, s: f"SPEKTR LOOPBACK {_VER}"),
    ("Primary Slave  ", lambda c, s: "None"),
    ("Audio Bands    ", lambda c, s: f"{c.n_bands} bands, {c.n_display} on screen"),
    ("Tempo          ", lambda c, s: f"{c.tempo_bpm:5.1f} BPM" if c.tempo_bpm > 0 else "listening..."),
    ("Key Signature  ", lambda c, s: c.key or "listening..."),
    ("Drum Sense     ", lambda c, s: "KICK {kick:.2f}  SNARE {snare:.2f}  HAT {hat:.2f}".format(**_drums(c))),
    ("Display        ", lambda c, s: f"{c.w}x{c.h} cells, theme {c.palette.name}"),
    ("Administrator  ", lambda c, s: ADMIN),
)

SERVICES = (
    "Loopback Capture", "Band Splitter", "Spectrum Analyser", "Onset Detector", "Beat Tracker",
    "Key Finder", "Drum Sense", "Palette Service", "Frame Pacer", "Visualiser",
    f"Session 1 of user {ADMIN}",
)

ROOT_PIDS = frozenset({23, 640})

PROCS = (
    (1, "spektr --mode Boot", lambda c: c.energy),
    (412, "kick.d", lambda c: _drums(c)["kick"]),
    (413, "snare.d", lambda c: _drums(c)["snare"]),
    (414, "hihat.d", lambda c: _drums(c)["hat"]),
    (1201, "bassline", lambda c: c.range(0.0, 0.08)),
    (1202, "lowmid", lambda c: c.range(0.08, 0.25)),
    (1203, "vocal", lambda c: c.range(0.25, 0.5)),
    (1204, "presence", lambda c: c.range(0.5, 0.75)),
    (1205, "air", lambda c: c.range(0.75, 1.0)),
    (977, "onset-detector", lambda c: min(1.0, c.onset_strength)),
    (978, "beat-tracker", lambda c: c.pulse),
    (979, "key-finder", lambda c: 0.3 * c.key_confidence),
    (655, "pulseaudio", lambda c: 0.04 + 0.3 * c.energy),
    (23, "kworker/0:1", lambda c: 0.5 * c.drive),
    (640, "Xorg", lambda c: 0.02 + 0.05 * c.energy),
) + tuple(
    (2100 + i, f"chroma.{note}", (lambda i: lambda c: 0.8 * float(c.chroma[i]) if len(c.chroma) > i else 0.0)(i))
    for i, note in enumerate(("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"))
)

FKEYS = (("F1", "Help"), ("F2", "Setup"), ("F3", "Search"), ("F4", "Filter"), ("F5", "Tree"),
         ("F6", "SortBy"), ("F7", "Nice-"), ("F8", "Nice+"), ("F9", "Kill"), ("F10", "Quit"))


def _drums(ctx: Ctx) -> dict:
    d = ctx.drums or {}
    return {k: float(d.get(k, 0.0)) for k in ("kick", "snare", "hat")}


def _put(codes, lv, row: int, col: int, text: str, level: float) -> int:
    """Write ``text`` at (row, col), clipped to the screen; returns the column after it."""
    h, w = codes.shape
    if not 0 <= row < h or col >= w or not text:
        return col + len(text)
    start = max(0, col)
    piece = text[start - col: w - col]
    if piece:
        codes[row, start:start + len(piece)] = np.frombuffer(piece.encode("utf-32-le"), dtype="<u4")
        lv[row, start:start + len(piece)] = level
    return col + len(text)


def _column(codes, lv, col: int, top: int, bottom: int, ch: str, level: float) -> None:
    """One character down a column, rows ``top`` to ``bottom - 1``, clipped to the screen: a frame's side."""
    h, w = codes.shape
    if 0 <= col < w:
        a, b = max(0, top), min(h, bottom)
        if a < b:
            codes[a:b, col] = ord(ch)
            lv[a:b, col] = level


def _segments(codes, lv, row: int, col: int, parts) -> int:
    for text, level in parts:
        col = _put(codes, lv, row, col, text, level)
    return col


_BAR = ord("|")


def _meter(codes, lv, row: int, col: int, width: int, label: str, value: float, tail: str) -> None:
    """An htop meter: label[|||||      tail], the bars shaded from low to high."""
    inner = max(1, width - len(label) - 2)
    _put(codes, lv, row, col, label + "[", BRIGHT)
    n = int(round(min(1.0, max(0.0, float(value))) * inner))
    tail = tail[-inner:]
    h, w = codes.shape
    x0 = col + len(label) + 1
    if row < h:
        start = inner - len(tail)
        bars = min(n, start, w - x0)
        if bars > 0:
            codes[row, x0:x0 + bars] = _BAR
            lv[row, x0:x0 + bars] = 0.25 + 0.75 * np.arange(1, bars + 1) / inner
        tx = x0 + start
        cut = max(0, min(len(tail), w - tx))
        if cut:
            codes[row, tx:tx + cut] = np.frombuffer(tail[:cut].encode("utf-32-le"), dtype="<u4")
            lv[row, tx:tx + cut] = TEXT
    _put(codes, lv, row, col + len(label) + 1 + inner, "]", BRIGHT)


def meter_column(codes, lv, row: int, col: int, width: int, values, first: int = 1) -> None:
    """A stack of numbered percentage meters, one a row from ``row`` down: the same cells as calling
    :func:`_meter` with label ``f"{first + i:>2}"`` and tail ``f"{100 * v:5.1f}%"`` for each value, but
    in one pass. Bootleg's side panel draws forty of these a frame; one call each was a third of its
    time (2026-11-08)."""
    vals = np.asarray(values, dtype=np.float64)
    n = len(vals)
    h, w = codes.shape
    if n == 0 or first + n > 100 or col >= w:
        for i, v in enumerate(vals):
            _meter(codes, lv, row + i, col, width, f"{first + i:>2}", float(v), f"{100 * v:5.1f}%")
        return
    inner = max(1, width - 4)
    full = 4 + inner                                     # "NN[" + inner + "]"
    chars = np.zeros((n, full), dtype=np.int64)
    lev = np.zeros((n, full))
    # Untouched cells stay as they were on the screen: _meter writes only what it draws.
    drawn = np.zeros((n, full), dtype=bool)
    labels = "".join(f"{first + i:>2}[" for i in range(n))
    chars[:, :3] = np.frombuffer(labels.encode("utf-32-le"), dtype="<u4").reshape(n, 3)
    lev[:, :3] = BRIGHT
    drawn[:, :3] = True
    tails = "".join(f"{100 * v:5.1f}%" for v in vals)
    tl = 6 if len(tails) == 6 * n else -1
    if tl < 0 or inner < tl:
        # A tail of another length (a value of 10 or more) or one cut short: the plain way.
        for i, v in enumerate(vals):
            _meter(codes, lv, row + i, col, width, f"{first + i:>2}", float(v), f"{100 * v:5.1f}%")
        return
    start = inner - tl
    k = np.arange(start)
    bars = np.minimum(np.rint(np.clip(vals, 0.0, 1.0) * inner).astype(np.int64), start)
    on = k[None, :] < bars[:, None]
    seg = chars[:, 3:3 + start]
    seg[on] = _BAR
    lev[:, 3:3 + start] = np.where(on, 0.25 + 0.75 * (k[None, :] + 1) / inner, 0.0)
    drawn[:, 3:3 + start] = on
    chars[:, 3 + start:3 + inner] = np.frombuffer(tails.encode("utf-32-le"), dtype="<u4").reshape(n, tl)
    lev[:, 3 + start:3 + inner] = TEXT
    drawn[:, 3 + start:3 + inner] = True
    chars[:, full - 1] = ord("]")
    lev[:, full - 1] = BRIGHT
    drawn[:, full - 1] = True
    r0, r1 = max(0, row), min(h, row + n)
    c0, c1 = max(0, col), min(w, col + full)
    if r0 >= r1 or c0 >= c1:
        return
    sub = drawn[r0 - row:r1 - row, c0 - col:c1 - col]
    dst_c = codes[r0:r1, c0:c1]
    dst_l = lv[r0:r1, c0:c1]
    dst_c[sub] = chars[r0 - row:r1 - row, c0 - col:c1 - col][sub]
    dst_l[sub] = lev[r0 - row:r1 - row, c0 - col:c1 - col][sub]


def _spawn(ctx: Ctx) -> dict:
    return {
        "phase": "post", "since": ctx.t, "boot_t": ctx.t, "mem": 0.0, "shown": 0,
        "beat_prev": float(ctx.beat_phase), "clock": 0.0, "seq": ctx.onset_seq,
        "count": 3, "fill": 0.0, "log": [], "services": 0, "flash": -9.0,
        "cpu": np.zeros(len(PROCS)), "cpu_time": np.zeros(len(PROCS)),
        "load": np.zeros(3), "quiet": 0.0, "rng": np.random.default_rng(65),
    }


def _ticks(ctx: Ctx, st: dict) -> tuple[int, bool]:
    """(beats since the last frame, an onset since the last frame); a quiet clock stands in for beats."""
    onset = ctx.onset_seq != st["seq"]
    st["seq"] = ctx.onset_seq
    if ctx.tempo_bpm > 0.0:
        beat = float(ctx.beat_phase) < st["beat_prev"] - 0.5
        st["beat_prev"] = float(ctx.beat_phase)
        return int(beat), onset
    st["clock"] += max(0.0, ctx.dt)
    beats = int(st["clock"] // QUIET_BEAT_S)
    st["clock"] -= beats * QUIET_BEAT_S
    return min(beats, 2), onset


def _go(st: dict, phase: str, t: float) -> None:
    st["phase"], st["since"] = phase, t


def _post(ctx: Ctx, st: dict, codes, lv, beats: int) -> None:
    w, h = ctx.w, ctx.h
    rate = 180000.0 * (0.4 + 2.5 * ctx.energy + 1.5 * ctx.drive)
    st["mem"] = min(POST_MEMORY_K, st["mem"] + rate * max(0.0, ctx.dt))
    done = st["mem"] >= POST_MEMORY_K
    if done and beats:
        st["shown"] += beats
    _put(codes, lv, 0, 1, f"SPEKTR Modular BIOS {_BIOS}, An Energy Star Ally", BRIGHT)
    _put(codes, lv, 1, 1, "Copyright (C) 1985-2026, spektr systems, inc.", TEXT)
    bpm = f"{ctx.tempo_bpm:5.1f} BPM" if ctx.tempo_bpm > 0 else "  --- BPM"
    _segments(codes, lv, 3, 1, (("Main Processor : ", TEXT), (f"spektr DSP {bpm}", BRIGHT)))
    mem = f"{int(st['mem']):7d}K"
    _segments(codes, lv, 4, 1, (("Memory Testing : ", TEXT), (mem, BRIGHT), (" OK" if done else "", HOT)))
    for i, (label, value) in enumerate(DEVICES[:st["shown"]]):
        _segments(codes, lv, 6 + i, 1, (("Detecting " + label + ": ", TEXT), (value(ctx, st), BRIGHT)))
    if w >= 64 and h >= 10:
        _logo(ctx, codes, lv, w - 14, 0)
    _put(codes, lv, h - 2, 1, "Press DEL to enter SETUP, ESC to skip memory test", DIM)
    _put(codes, lv, h - 1, 1, f"10/03/2026-SPEKTR-{_TAG}-6A79", DIM)
    if st["shown"] > len(DEVICES) + 1:
        _go(st, "loader", ctx.t)
        st["count"], st["fill"] = 3, 0.0


def _logo(ctx: Ctx, codes, lv, col: int, row: int) -> None:
    """The Energy Star corner, made of the spectrum."""
    bars = ctx.display_bands(12)
    _put(codes, lv, row, col, "╭" + "─" * 12 + "╮", DIM)
    for r in range(3):
        line = "".join("█" if v * 3.0 > 2 - r else " " for v in bars)
        _put(codes, lv, row + 1 + r, col, "│", DIM)
        _put(codes, lv, row + 1 + r, col + 1, line, 0.45 + 0.25 * (2 - r))
        _put(codes, lv, row + 1 + r, col + 13, "│", DIM)
    _put(codes, lv, row + 4, col, "╰─ spektr ───╯", DIM)


def _loader(ctx: Ctx, st: dict, codes, lv, beats: int) -> None:
    w, h = ctx.w, ctx.h
    bw = min(w - 4, 60)
    x0 = (w - bw) // 2
    y0 = max(1, (h - 12) // 2)
    _put(codes, lv, y0, x0 + (bw - 23) // 2, f"SPEKTR boot loader {_VER}", BRIGHT)
    _put(codes, lv, y0 + 1, x0, "┌" + "─" * (bw - 2) + "┐", TEXT)
    entries = (f"spektr {_VER} (audio)", f"spektr {_VER} (recovery mode)", "memtest86+")
    for i, entry in enumerate(entries):
        _put(codes, lv, y0 + 2 + i, x0, "│", TEXT)
        if i == 0:
            _put(codes, lv, y0 + 2 + i, x0 + 1, ("▶ " + entry).ljust(bw - 2, " "), HOT)
        else:
            _put(codes, lv, y0 + 2 + i, x0 + 3, entry, DIM)
        _put(codes, lv, y0 + 2 + i, x0 + bw - 1, "│", TEXT)
    _put(codes, lv, y0 + 5, x0, "└" + "─" * (bw - 2) + "┘", TEXT)
    if st["count"] > 0:
        st["count"] -= beats
        msg = f"The highlighted entry will be executed automatically in {max(0, st['count'])}s."
        _put(codes, lv, y0 + 7, x0 + 1, msg[: bw - 2], TEXT)
        return
    st["fill"] = min(1.0, st["fill"] + beats / 8.0 + max(0.0, ctx.dt) * (0.05 + 0.6 * ctx.energy))
    _put(codes, lv, y0 + 7, x0 + 1, "Loading spektr ...", TEXT)
    inner = bw - 4
    n = int(st["fill"] * inner)
    _put(codes, lv, y0 + 8, x0 + 1, "[", TEXT)
    _put(codes, lv, y0 + 8, x0 + 2, "█" * n, BRIGHT)
    _put(codes, lv, y0 + 8, x0 + 2 + n, "░" * (inner - n), DIM)
    _put(codes, lv, y0 + 8, x0 + 2 + inner, "]", TEXT)
    if st["fill"] >= 1.0:
        _go(st, "log", ctx.t)
        st["log"], st["services"], st["boot_t"] = [], 0, ctx.t


def _log_line(ctx: Ctx, st: dict, onset: bool):
    stamp = f"[{ctx.t - st['boot_t']:12.6f}] "
    if ctx.silent:
        return (("[ ", TEXT), ("WARN", BRIGHT), (" ] ", TEXT), ("No signal on the loopback, waiting.", TEXT))
    if not onset and st["services"] < len(SERVICES):
        name = SERVICES[st["services"]]
        st["services"] += 1
        return (("[  ", TEXT), ("OK", HOT), ("  ] ", TEXT), ("Started ", TEXT), (name + ".", BRIGHT))
    bands = ctx.display_bands(16)
    top = int(np.argmax(bands))
    pick = int(st["rng"].integers(0, 4)) if onset else 4
    msg = (
        f"snd: onset, strength {ctx.onset_strength:.2f}",
        f"snd: band{top:02d} peak {float(bands[top]):.2f}",
        "drums: kick {kick:.2f} snare {snare:.2f} hat {hat:.2f}".format(**_drums(ctx)),
        f"snd: key {ctx.key or '?'} (confidence {ctx.key_confidence:.2f})",
        f"snd: tempo {ctx.tempo_bpm:.1f} bpm, beat {(ctx.beat_in_bar or 0) + 1}" if ctx.tempo_bpm > 0
        else f"snd: energy {ctx.energy:.2f}",
    )[pick]
    return ((stamp, DIM), (msg, TEXT))


def _log(ctx: Ctx, st: dict, codes, lv, beats: int, onset: bool) -> None:
    h = ctx.h
    for _ in range(beats + int(onset)):
        st["log"].append((_log_line(ctx, st, onset and not beats), ctx.t))
        onset = False
    keep = h - 1
    if len(st["log"]) > keep:
        del st["log"][: len(st["log"]) - keep]
    for row, (parts, born) in enumerate(st["log"]):
        glow = max(0.0, 1.0 - (ctx.t - born) / 0.6)
        _segments(codes, lv, row, 0, tuple((text, min(1.0, level + 0.25 * glow)) for text, level in parts))
    if int(ctx.t * 2.2) % 2 == 0:
        _put(codes, lv, len(st["log"]), 0, "█", HOT)
    lines = st.setdefault("logged", 0) + beats
    st["logged"] = lines
    if lines >= LOG_LINES:
        _go(st, "top", ctx.t)
        st["logged"] = 0


def _top(ctx: Ctx, st: dict, codes, lv, beats: int = 0) -> None:
    w, h = ctx.w, ctx.h
    dt = max(0.0, ctx.dt)
    raw = np.array([float(np.clip(f(ctx), 0.0, 1.0)) for _, _, f in PROCS])
    st["cpu"] += (raw - st["cpu"]) * min(1.0, dt / 0.15)
    st["cpu_time"] += st["cpu"] * dt
    for i, tau in enumerate((1.0, 5.0, 15.0)):
        st["load"][i] += (ctx.energy * 4.0 - st["load"][i]) * min(1.0, dt / tau)
    rows = min(12, max(2, h // 4))
    two = w >= 70
    colw = w // 2 - 1 if two else w - 2
    levels = ctx.display_bands(rows * (2 if two else 1))
    meter_column(codes, lv, 0, 1, colw, levels[:rows])
    if two:
        meter_column(codes, lv, 0, w // 2 + 1, colw, levels[rows:], first=rows + 1)
    up = int(ctx.t - st["boot_t"])
    info = (
        (("Tasks: ", TEXT), (f"{len(PROCS)}", BRIGHT), (f", {int((st['cpu'] > 0.2).sum())} running", TEXT)),
        (("Load average: ", TEXT), (" ".join(f"{v:.2f}" for v in st["load"]), BRIGHT)),
        (("Uptime: ", TEXT), (f"{up // 3600:02d}:{up // 60 % 60:02d}:{up % 60:02d}", BRIGHT)),
        (("Tempo: ", TEXT), (f"{ctx.tempo_bpm:.0f} BPM" if ctx.tempo_bpm > 0 else "--", BRIGHT),
         ("  Key: ", TEXT), (ctx.key or "--", BRIGHT)),
    )
    ix = w // 2 + 1 if two else 1
    for j, parts in enumerate(info):
        _segments(codes, lv, rows + j, ix, parts)
    mem = st["load"][2] / 4.0
    mem_row = rows if two else rows + len(info)
    _meter(codes, lv, mem_row, 1, colw, "Mem", 0.2 + 0.6 * mem, f"{0.8 + 2.4 * mem:.2f}G/4.00G")
    _meter(codes, lv, mem_row + 1, 1, colw, "Swp", 0.05 * mem, "0.00K/2.00G")
    mem_row += 1
    table = max(rows + len(info), mem_row + 1) + 1
    head = "  PID USER      PRI  NI  CPU%  TIME+    Command"
    _put(codes, lv, table, 0, head.ljust(w), HOT)
    order = np.argsort(-st["cpu"], kind="stable")
    for r, k in enumerate(order[: max(0, h - table - 2)]):
        pid, name, _ = PROCS[k]
        cpu = 100.0 * st["cpu"][k]
        secs = st["cpu_time"][k]
        time_s = f"{int(secs // 60)}:{secs % 60:05.2f}"
        row = table + 1 + r
        level = HOT if r == 0 else 0.35 + 0.6 * st["cpu"][k]
        user = "root" if pid in ROOT_PIDS else ADMIN
        _segments(codes, lv, row, 0, ((f"{pid:5d} {user:<10} 20   0 ", TEXT), (f"{cpu:5.1f}", level),
                                      (f"  {time_s:>8} ", DIM), (name, BRIGHT if r == 0 else TEXT)))
    if two:
        _panel(ctx, st, codes, lv, w // 2 + 1, rows + len(info) + 1, w - (w // 2 + 1) - 1,
               h - 1 - (rows + len(info) + 1), beats)
    col = 0
    for key, label in FKEYS:
        col = _put(codes, lv, h - 1, col, key, HOT)
        col = _put(codes, lv, h - 1, col, label.ljust(6), DIM)


def _boxed(codes, lv, y: int, x: int, w: int, title: str, level: float, top: bool) -> None:
    left, right = ("┌", "┐") if top else ("├", "┤")
    head = f"{left}─ {title} " if title else left
    _put(codes, lv, y, x, (head + "─" * max(0, w - len(head) - 1) + right)[:w], level)


_SOURCE: list | None = None


def _source() -> list:
    """spektr's own source files, starting with this one, as (name, path or lines); docstrings with no source."""
    global _SOURCE
    if _SOURCE is None:
        root = Path(__file__).resolve().parent.parent
        here = Path(__file__).resolve()
        files = sorted(root.rglob("*.py"), key=lambda f: (f != here, f.as_posix()))
        out = [(f.relative_to(root.parent).as_posix(), f) for f in files]
        if not out:
            out = [(name, mod.__doc__.splitlines()) for name, mod in sorted(sys.modules.items())
                   if name.startswith("spektr_audio") and getattr(mod, "__doc__", None)]
        _SOURCE = out or [("spektr", ["# spektr"])]
    return _SOURCE


@lru_cache(maxsize=8)
def _read(path: Path) -> tuple:
    try:
        lines = tuple(line.replace("\t", "    ").rstrip() for line in path.read_text(encoding="utf-8").splitlines())
    except (OSError, UnicodeDecodeError):
        return ("",)
    return lines or ("",)


def _lines(entry) -> tuple:
    body = entry[1]
    return _read(body) if isinstance(body, Path) else tuple(body) or ("",)


def _code_level(line: str) -> float:
    bare = line.strip()
    if bare.startswith(("def ", "class ", "async def ", "@")):
        return HOT
    if bare.startswith(("#", '"""', "'''")):
        return DIM
    if bare.startswith(("import ", "from ", "return ", "yield ")):
        return BRIGHT
    return TEXT


def _stream(ctx: Ctx, p: dict, codes, lv, x: int, y: int, w: int, rows: int, beats: int) -> None:
    """A window that types out spektr's own source, faster when loud, a burst on every beat."""
    files = _source()
    dt = max(0.0, ctx.dt)
    p["acc"] += dt * (0.0 if ctx.silent else 40.0 + 320.0 * min(1.0, ctx.energy * 1.5))
    if beats and not ctx.silent:
        p["acc"] += 14.0 * beats
    inner = w - 2
    for _ in range(400):
        lines = _lines(files[p["file"] % len(files)])
        line = lines[p["line"] % len(lines)][:inner]
        if p["typed"] < len(line):
            take = min(len(line) - p["typed"], int(p["acc"]))
            if take <= 0:
                break
            p["typed"] += take
            p["acc"] -= take
            continue
        p["shown"].append(line)
        del p["shown"][:-rows]
        p["typed"] = 0
        p["line"] += 1
        p["acc"] -= 1.0
        if p["line"] >= len(lines):
            p["file"], p["line"] = (p["file"] + 1) % len(files), 0
            p["shown"].append("")
        if p["acc"] < 1.0:
            break
    name = files[p["file"] % len(files)][0]
    lines = _lines(files[p["file"] % len(files)])
    current = lines[p["line"] % len(lines)][:inner]
    _boxed(codes, lv, y, x, w, name, BRIGHT, True)
    view = p["shown"][-(rows - 1):] if rows > 1 else []
    for r in range(rows):
        _put(codes, lv, y + 1 + r, x, "\u2502", DIM)
        _put(codes, lv, y + 1 + r, x + w - 1, "\u2502", DIM)
    for r, text in enumerate(view):
        _put(codes, lv, y + 1 + r, x + 1, text, _code_level(text))
    row = y + 1 + len(view)
    typed = current[:p["typed"]]
    end = _put(codes, lv, row, x + 1, typed, min(1.0, _code_level(current) + 0.15))
    if end < x + w - 1 and int(ctx.t * 3) % 2 == 0:
        _put(codes, lv, row, end, "\u2588", HOT)


def _panel(ctx: Ctx, st: dict, codes, lv, x: int, y: int, w: int, h: int, beats: int) -> None:
    """The space under htop's summary: spektr's source streaming past, a sync ratio, a psy level and a hazard stripe."""
    if w < 36 or h < 11:
        return
    p = st.setdefault("panel", {"steps": 0, "flash": 0.0, "sync": 0.0, "psy": 0.0,
                                "file": 0, "line": 0, "typed": 0, "acc": 0.0, "shown": []})
    dt = max(0.0, ctx.dt)
    parts = (ctx.range(0.0, 0.2), ctx.range(0.2, 0.6), ctx.range(0.6, 1.0))
    p["flash"] *= float(np.exp(-dt / 0.25))
    if beats and not ctx.silent:
        p["steps"] += beats
        if ctx.beat_in_bar in (0, None):
            p["flash"] = 1.0
    p["sync"] += (min(1.0, ctx.energy * 1.8) - p["sync"]) * min(1.0, dt / 0.3)
    p["psy"] += (min(1.0, ctx.energy * 1.6) - p["psy"]) * min(1.0, dt / 6.0)
    inner = w - 2
    flash = p["flash"]

    room = h - 6
    code = max(3, int(room * 0.6))
    graph = room - code
    if graph < 2:
        code, graph = room, 0
    _stream(ctx, p, codes, lv, x, y, w, code, beats)

    top = y + 1 + code
    _boxed(codes, lv, top, x, w, f"SYNC RATIO {100 * p['sync']:05.1f}%", BRIGHT, False)
    for g in range(graph):
        _put(codes, lv, top + 1 + g, x, "\u2502", DIM)
        _put(codes, lv, top + 1 + g, x + w - 1, "\u2502", DIM)
    if graph > 0:
        mid, half = (graph - 1) / 2.0, max(0.5, (graph - 1) / 2.0)
        cols = np.arange(inner)
        for k, (level, glyph) in enumerate(((TEXT, "\u00b7"), (BRIGHT, "\u2022"), (HOT, "\u2219"))):
            amp = min(1.0, parts[k] * 2.2)
            wave = np.sin(cols * (0.12 + 0.07 * k) + ctx.t * (1.5 + k) + k * 2.1)
            ys = np.rint(mid - wave * amp * half).astype(int)
            for cxx, yy in zip(cols, ys):
                if 0 <= yy < graph:
                    _put(codes, lv, top + 1 + int(yy), x + 1 + int(cxx), glyph, level)

    row = top + 1 + graph
    _boxed(codes, lv, row, x, w, "PSY LEVEL", BRIGHT, False)
    bar = max(4, inner - 16)
    full = int(round(p["psy"] * bar))
    critical = p["psy"] > 0.85
    tag = " CRITICAL" if critical and int(ctx.t * 4) % 2 == 0 else f" {100 * p['psy']:3.0f}%    "
    _put(codes, lv, row + 1, x, "│", DIM)
    _put(codes, lv, row + 1, x + 2, "█" * full, 0.4 + 0.6 * p["psy"])
    _put(codes, lv, row + 1, x + 2 + full, "░" * (bar - full), DIM)
    _put(codes, lv, row + 1, x + 2 + bar, tag[: inner - bar - 1], HOT if critical else TEXT)
    _put(codes, lv, row + 1, x + w - 1, "│", DIM)

    loud = ctx.energy > 0.35 and not ctx.silent
    word = " EMERGENCY " if loud else " NOMINAL "
    stripe = "".join("/" if (i + p["steps"]) % 4 < 2 else " " for i in range(inner))
    at = (inner - len(word)) // 2
    stripe = stripe[:at] + word + stripe[at + len(word):]
    _put(codes, lv, row + 2, x, "│", DIM)
    _put(codes, lv, row + 2, x + 1, stripe[:inner], HOT if flash > 0.3 else (BRIGHT if loud else DIM))
    _put(codes, lv, row + 2, x + w - 1, "│", DIM)
    _put(codes, lv, row + 3, x, ("└" + "─" * (w - 2) + "┘")[:w], BRIGHT)


def _halt(ctx: Ctx, st: dict, codes, lv) -> None:
    age = ctx.t - st["since"]
    lines = (
        "[  OK  ] Stopped Visualiser.", "[  OK  ] Stopped Beat Tracker.",
        "[  OK  ] Stopped Loopback Capture.", f"[  OK  ] Stopped Session 1 of user {ADMIN}.",
        "[  OK  ] Reached target Reboot.",
        "reboot: Restarting system",
    )
    for i, line in enumerate(lines[: int(age / HALT_S * len(lines)) + 1]):
        _put(codes, lv, i, 0, line, TEXT if i < len(lines) - 1 else BRIGHT)
    if age >= HALT_S:
        _go(st, "post", ctx.t)
        st["mem"], st["shown"] = 0.0, 0
        st["flash"] = ctx.t


def _compact(ctx: Ctx, codes, lv) -> None:
    """Too small for a screen of text: the process monitor's meters, one per row."""
    levels = ctx.display_bands(ctx.h)
    for i in range(ctx.h):
        tail = f"{100 * levels[i]:3.0f}%" if ctx.w >= 16 else ""
        _meter(codes, lv, i, 0, ctx.w, f"{i + 1}" if ctx.w >= 12 else "", float(levels[i]), tail)


@mode("Boot", group="scenes",
      blurb="a PC booting to the music: BIOS, boot loader, service log, then a live process monitor")
def boot(ctx: Ctx):
    """POST counts memory with the energy, the loader steps on the beat, the log prints the analysis, then htop."""
    w, h = ctx.w, ctx.h
    codes = np.full((h, w), ord(" "), dtype=np.int32)
    lv = np.zeros((h, w), dtype=np.float64)
    if w < 4 or h < 1:
        return codes, ctx.ramp(lv)
    if w < 40 or h < 10:
        _compact(ctx, codes, lv)
        return codes, ctx.ramp(lv)
    st = ctx.scratch("boot", lambda: _spawn(ctx))
    beats, onset = _ticks(ctx, st)
    phase = st["phase"]
    if phase == "post":
        _post(ctx, st, codes, lv, beats)
    elif phase == "loader":
        _loader(ctx, st, codes, lv, beats)
    elif phase == "log":
        _log(ctx, st, codes, lv, beats, onset)
    elif phase == "top":
        _top(ctx, st, codes, lv, beats)
        on_for = ctx.t - st["since"]
        st["quiet"] = st["quiet"] + ctx.dt if ctx.energy < 0.08 else 0.0
        drop = onset and ctx.onset_strength > 0.7 and st["quiet"] == 0.0 and ctx.drive > 0.5
        if (on_for > REBOOT_AFTER_S and drop) or on_for > REBOOT_MAX_S:
            _go(st, "halt", ctx.t)
    else:
        _halt(ctx, st, codes, lv)
    lv[1::2] *= 0.92
    flash = max(0.0, 1.0 - (ctx.t - st["flash"]) / 0.25)
    if flash:
        lv = np.maximum(lv, flash * (codes != ord(" ")))
    return codes, ctx.ramp(np.clip(lv, 0.0, 1.0))


from .. import __version__  # noqa: E402 — at the foot, so Boot's own listing keeps its shape

#: The release, as the BIOS and the boot loader print it: 0.7.0 -> "0.7.0", "v7.0", "070".
_VER = __version__.split("+")[0]
_BIOS = "v" + ".".join(_VER.split(".")[1:3])
_TAG = "".join(_VER.split(".")[:3])
