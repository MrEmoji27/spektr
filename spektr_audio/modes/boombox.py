"""Boombox: a piece of ASCII art that plays. Music moves it; silence leaves it a still picture."""
from __future__ import annotations

import math

import numpy as np

from ..render import SPACE, asciiart
from . import Ctx, empty, mode

#: The box is drawn on a sheet 100 wide and 40 tall. Round it: the handle and antenna above
#: (ROOM_UP), the floor below (ROOM_DOWN), and room each side for the sound to leave (ROOM_SIDE).
ROOM_UP, ROOM_DOWN, ROOM_SIDE = 14.0, 4.0, 13.0
#: A kick's punch on the cones, and the hop it gives the box (seconds to settle).
PUNCH_S, HOP_S = 0.13, 0.16
#: How high the box hops, in sheet units.
HOP = 1.5
#: A ring of sound leaves a speaker on a hit, lives this long, and no two start closer than the gap.
WAVE_S, WAVE_GAP_S, WAVES = 0.75, 0.16, 5
#: The dials follow the music this fast (seconds).
DIAL_S = 0.25
#: "Play" stays down this long after the sound stops; then "stop" goes down.
PLAY_HOLD_S = 0.8
#: The reels: turns a second at full level.
REEL_TURNS = 0.9
#: Below this an envelope is zero. Nothing creeps: in silence the picture is a still picture.
DEAD = 0.02
#: Where the two speakers sit on the sheet, and their size.
SPEAKERS = ((19.0, 24.0), (81.0, 24.0))
CONE = 13.5
#: The cassette's two reels, the level display's bars, the keys.
REELS = ((44.0, 26.6), (56.0, 26.6))
BARS = 10
KEYS = 6
#: The body's own brightness: a faint fill, so the box is a thing and not a wire frame.
BODY = 0.07


class _Sheet:
    """A picture being drawn: brightness 0..1, three samples down and two across a text cell.

    Everything is given in sheet units and placed by the origin and the scale. Shapes have soft
    edges (half a sample), which is what lets the ASCII pass see a slope and pick a slash for it."""

    def __init__(self, light: np.ndarray, ox: float, oy: float, scale: float):
        self.light = light
        self.x = (np.arange(light.shape[1], dtype=np.float32) + 0.5) / 2.0            # in cell widths
        self.y = (np.arange(light.shape[0], dtype=np.float32) + 0.5) * (2.0 / 3.0)    # in cell widths too
        self.ox, self.oy, self.s = ox, oy, scale
        self.pen = max(0.75, 0.42 * scale)                                            # the thinnest stroke that shows

    def cut(self, x0: float, y0: float, x1: float, y1: float):
        """The part of the sheet a box in real units covers, with its coordinates; None if off the picture."""
        c0, c1 = max(0, int(x0 * 2.0) - 1), min(self.x.size, int(x1 * 2.0) + 2)
        r0, r1 = max(0, int(y0 * 1.5) - 1), min(self.y.size, int(y1 * 1.5) + 2)
        if c0 >= c1 or r0 >= r1:
            return None
        return (slice(r0, r1), slice(c0, c1)), self.x[None, c0:c1], self.y[r0:r1, None]

    def xy(self, x: float, y: float) -> tuple[float, float]:
        return self.ox + x * self.s, self.oy + y * self.s

    def box(self, x0: float, y0: float, x1: float, y1: float, value: float, over: bool = False) -> None:
        """A filled box. Over: it replaces what is there (a thing in front); else the brighter wins."""
        (ax, ay), (bx, by) = self.xy(x0, y0), self.xy(x1, y1)
        got = self.cut(ax, ay, bx, by)
        if got is None:
            return
        where, x, y = got
        part = self.light[where]
        a = (np.clip((x - ax) * 2.0 + 0.5, 0.0, 1.0) * np.clip((bx - x) * 2.0 + 0.5, 0.0, 1.0)) * (
            np.clip((y - ay) * 1.5 + 0.5, 0.0, 1.0) * np.clip((by - y) * 1.5 + 0.5, 0.0, 1.0))
        if over:
            part += (np.float32(value) - part) * a
        else:
            np.maximum(part, a * np.float32(value), out=part)

    def frame(self, x0: float, y0: float, x1: float, y1: float, value: float) -> None:
        t = self.pen / self.s
        self.box(x0, y0, x1, y0 + t, value)
        self.box(x0, y1 - t, x1, y1, value)
        self.box(x0, y0, x0 + t, y1, value)
        self.box(x1 - t, y0, x1, y1, value)

    def line(self, x0: float, y0: float, x1: float, y1: float, value: float, thick: float = 1.0) -> None:
        (ax, ay), (bx, by) = self.xy(x0, y0), self.xy(x1, y1)
        half = self.pen * thick / 2.0
        got = self.cut(min(ax, bx) - half, min(ay, by) - half, max(ax, bx) + half, max(ay, by) + half)
        if got is None:
            return
        where, x, y = got
        part = self.light[where]
        dx, dy = bx - ax, by - ay
        along = np.clip(((x - ax) * dx + (y - ay) * dy) / max(1e-6, dx * dx + dy * dy), 0.0, 1.0)
        d = np.hypot(x - (ax + along * dx), y - (ay + along * dy))
        np.maximum(part, np.clip((half - d) * 2.0 + 0.5, 0.0, 1.0) * np.float32(value), out=part)

    def around(self, cx: float, cy: float, r: float):
        """The square round a circle: where it is, and each sample's distance and offsets from the middle."""
        ax, ay = self.xy(cx, cy)
        reach = r * self.s + 1.0
        got = self.cut(ax - reach, ay - reach, ax + reach, ay + reach)
        if got is None:
            return None
        where, x, y = got
        dx, dy = x - ax, y - ay
        return where, np.hypot(dx, dy), dx, dy

    def disc(self, cx: float, cy: float, r: float, value: float) -> None:
        got = self.around(cx, cy, r)
        if got is None:
            return
        where, d, _dx, _dy = got
        part = self.light[where]
        part += (np.float32(value) - part) * np.clip((r * self.s - d) * 2.0 + 0.5, 0.0, 1.0)

    def ring(self, cx: float, cy: float, r: float, value: float, thick: float = 1.0) -> None:
        got = self.around(cx, cy, r + self.pen * thick / self.s)
        if got is None:
            return
        where, d, _dx, _dy = got
        part = self.light[where]
        a = np.clip((self.pen * thick / 2.0 - np.abs(d - r * self.s)) * 2.0 + 0.5, 0.0, 1.0)
        np.maximum(part, a * np.float32(value), out=part)


def _knob_at(k: int) -> tuple[float, float]:
    return (7.0, 15.0, 85.0, 93.0)[k], 4.4


def _still(w: int, h: int) -> dict:
    """Everything that never changes at this size, drawn once: the box with nothing moving on it,
    the floor, and the distances the moving parts are worked out from."""
    scale = min(w / (100.0 + 2.0 * ROOM_SIDE), 2.0 * h / (40.0 + ROOM_UP + ROOM_DOWN))
    ox = (w - 100.0 * scale) / 2.0
    oy = (2.0 * h - (40.0 + ROOM_UP + ROOM_DOWN) * scale) / 2.0 + ROOM_UP * scale
    box = _Sheet(np.zeros((h * 3, w * 2), dtype=np.float32), ox, oy, scale)

    # Behind the body: handle, antenna, feet.
    box.line(28.0, 0.0, 30.5, -8.5, 0.8, 1.3)
    box.line(30.5, -8.5, 69.5, -8.5, 0.8, 1.3)
    box.line(69.5, -8.5, 72.0, 0.0, 0.8, 1.3)
    box.line(88.0, 0.0, 98.0, -12.0, 0.7)
    box.disc(98.0, -12.0, 0.9, 0.9)
    box.box(8.0, 40.0, 15.0, 41.8, 0.6, over=True)
    box.box(85.0, 40.0, 92.0, 41.8, 0.6, over=True)

    # The body, and what is printed on it.
    box.box(0.0, 0.0, 100.0, 40.0, BODY, over=True)
    box.frame(0.0, 0.0, 100.0, 40.0, 1.0)
    box.line(0.0, 8.6, 100.0, 8.6, 0.45)
    for k in range(4):
        box.ring(*_knob_at(k), 2.3, 0.75)
    box.frame(26.0, 2.2, 74.0, 6.6, 0.6)
    for k in range(13):
        tick = 28.0 + k * 44.0 / 12.0
        box.line(tick, 4.6 if k % 2 else 3.8, tick, 6.2, 0.35)
    box.frame(36.5, 10.4, 63.5, 19.0, 0.7)
    box.frame(36.5, 20.6, 63.5, 31.6, 0.8)
    box.box(40.0, 23.2, 60.0, 30.0, 0.16, over=True)
    box.frame(40.0, 23.2, 60.0, 30.0, 0.5)
    for k in range(KEYS):
        box.box(37.0 + k * 4.5, 33.4, 40.5 + k * 4.5, 36.4, 0.42, over=True)

    floor = np.zeros_like(box.light)
    _Sheet(floor, ox, oy, scale).line(-ROOM_SIDE, 42.6, 100.0 + ROOM_SIDE, 42.6, 0.3)

    # Each speaker: its square, the distance of every sample from its middle, and the slope of
    # the light across it (lit from the upper left). And the strip beside the box its sound runs into.
    cones, strips = [], []
    for (cx, cy), left in zip(SPEAKERS, (True, False)):
        where, d, dx, dy = box.around(cx, cy, CONE)
        cones.append((where, d.astype(np.float32), ((0.2 * d - 0.09 * (dx + dy)) / (CONE * scale)).astype(np.float32)))
        ax, ay = box.xy(cx, cy)
        reach = (CONE + 18.0) * scale
        edge = box.xy(0.0 if left else 100.0, 0.0)[0]
        got = box.cut(0.0 if left else edge + 0.5, ay - reach * 0.6, edge - 0.5 if left else float(w), ay + reach * 0.6)
        if got is None:
            strips.append(None)
            continue
        spot, x, y = got
        dx, dy = x - ax, y - ay
        off = np.abs(np.arctan2(dy, dx if not left else -dx))
        strips.append((spot, np.hypot(dx, dy).astype(np.float32), np.clip((0.55 - off) * 6.0, 0.0, 1.0).astype(np.float32)))
    return {"scale": scale, "ox": ox, "oy": oy, "box": box.light, "floor": floor, "cones": cones,
            "strips": strips, "pen": box.pen}


def _state(ctx: Ctx) -> dict:
    st = ctx.state.get("boombox")
    if st is None:
        st = ctx.state["boombox"] = {
            "punch": 0.0, "hop": 0.0, "reel": 0.0, "tape": 0.0, "since": 9.0, "waves": [],
            "seq": ctx.onset_seq, "quiet": 9.0, "dials": np.zeros(5, np.float32), "size": None, "still": None,
        }
    if st["size"] != (ctx.w, ctx.h):
        st["size"] = (ctx.w, ctx.h)
        st["still"] = _still(ctx.w, ctx.h)
    return st


def _listen(ctx: Ctx, st: dict) -> None:
    """Move the box's parts on by one frame. Every part is driven by the sound; none by the clock alone."""
    dt = max(0.0, float(ctx.dt))
    loud = 0.0 if ctx.silent else min(1.0, float(ctx.energy) / 0.35)
    bands = np.asarray(ctx.bands, dtype=np.float32)
    n = bands.size

    # A hit: the kick if the drums are told apart, else any onset.
    hit = 0.0
    if not ctx.silent:
        hit = float((ctx.drums or {}).get("kick", 0.0))
        if ctx.onset_seq != st["seq"] or ctx.onsets:
            hit = max(hit, min(1.0, float(ctx.onset_strength) or 0.7))
    st["seq"] = ctx.onset_seq
    for key, life in (("punch", PUNCH_S), ("hop", HOP_S)):
        v = st[key] * math.exp(-dt / life) if dt > 0 else st[key]
        v = max(v, hit)
        st[key] = v if v >= DEAD else 0.0
    st["since"] += dt
    if hit > 0.45 and st["since"] >= WAVE_GAP_S:
        st["since"] = 0.0
        st["waves"].append([0.0, hit])
        del st["waves"][:-WAVES]
    for wave in st["waves"]:
        wave[0] += dt / WAVE_S
    st["waves"] = [w for w in st["waves"] if w[0] < 1.0]

    # The tape runs only while there is sound, faster when it is loud.
    st["reel"] = (st["reel"] + 2.0 * math.pi * REEL_TURNS * loud * dt) % (2.0 * math.pi)
    st["tape"] = (st["tape"] + loud * dt / 180.0) % 1.0
    st["quiet"] = 0.0 if loud > 0.0 else st["quiet"] + dt

    # Dials: volume, bass, treble, balance, and the tuner's needle (the loudest note).
    if not ctx.silent and n:
        third = max(1, n // 3)
        left, right = float(np.mean(ctx.bands_l)), float(np.mean(ctx.bands_r))
        chroma = np.asarray(ctx.chroma, dtype=np.float32)
        heard = chroma.size >= 12 and float(chroma.max()) > 1e-4
        want = np.array([
            loud, min(1.0, float(bands[:third].mean()) * 1.4), min(1.0, float(bands[-third:].mean()) * 2.0),
            0.5 + 0.5 * (right - left) / max(1e-6, right + left),
            (int(np.argmax(chroma)) + 0.5) / 12.0 if heard else st["dials"][4],
        ], dtype=np.float32)
        st["dials"] += (want - st["dials"]) * np.float32(1.0 - math.exp(-dt / DIAL_S) if dt > 0 else 0.0)


def _cone(light: np.ndarray, cone: tuple, rows: int, punch: float, scale: float, pen: float) -> None:
    """A cone seen from the front. A kick pushes it out: brighter, its surround wider, a ring running to the rim."""
    (rs, cs), d, slope = cone
    r0, r1 = rs.start - rows, rs.stop - rows
    if r0 < 0:
        d, slope, r0 = d[-r0:], slope[-r0:], 0
    part = light[r0:r1, cs]
    r = CONE * scale
    half = np.float32(pen / 2.0)

    def edge(radius: float, thick: float = 1.0):
        return np.clip((half * thick - np.abs(d - np.float32(radius))) * 2.0 + 0.5, 0.0, 1.0)

    inside = np.clip((r - d) * 2.0 + 0.5, 0.0, 1.0)
    part += (slope + np.float32(0.16 + 0.5 * punch) - part) * inside
    np.maximum(part, edge(r, 1.4), out=part)
    np.maximum(part, edge(r * (0.84 + 0.04 * punch)) * np.float32(0.6), out=part)
    np.maximum(part, edge(r * 0.56) * np.float32(0.34 + 0.4 * punch), out=part)
    if punch > 0.05:
        np.maximum(part, edge(r * (0.34 + 0.46 * (1.0 - punch))) * np.float32(punch), out=part)
    cap = np.clip((r * 0.25 * (1.0 + 0.4 * punch) - d) * 2.0 + 0.5, 0.0, 1.0)
    part += (np.float32(0.72 + 0.28 * punch) - part) * cap


def _draw(ctx: Ctx, st: dict) -> tuple[np.ndarray, _Sheet, float]:
    still = st["still"]
    scale, punch = still["scale"], st["punch"]

    # The hop, in whole samples: the still box is moved up by rows, never drawn again.
    rows = int(round(HOP * st["hop"] * scale * 1.5))
    lift = rows / (scale * 1.5)
    light = still["floor"].copy()
    if rows:
        np.maximum(light[:-rows], still["box"][rows:], out=light[:-rows])
    else:
        np.maximum(light, still["box"], out=light)
    sheet = _Sheet(light, still["ox"], still["oy"] - lift * scale, scale)
    sheet.x, sheet.pen = sheet.x, still["pen"]

    # Sound leaving the speakers: arcs running out past the sides of the box.
    for age, power in st["waves"]:
        radius = np.float32((CONE + 7.0 + 10.0 * age) * scale)
        for strip in still["strips"]:
            if strip is not None:
                spot, d, fan = strip
                part = light[spot]
                a = np.clip((np.float32(still["pen"] / 2.0) - np.abs(d - radius)) * 2.0 + 0.5, 0.0, 1.0)
                np.maximum(part, a * fan * np.float32(power * (1.0 - age) ** 1.5), out=part)

    for cone in still["cones"]:
        _cone(light, cone, rows, punch, scale, still["pen"])

    # The dials and the tuner's needle.
    dials = st["dials"]
    for k in range(4):
        cx, cy = _knob_at(k)
        a = math.radians(-225.0 + 270.0 * min(1.0, max(0.0, float(dials[k]))))
        sheet.line(cx, cy, cx + 2.0 * math.cos(a), cy + 2.0 * math.sin(a), 1.0)
    needle = 28.0 + 44.0 * float(dials[4])
    sheet.line(needle, 2.4, needle, 6.4, 1.0, 1.4)

    # The level display.
    bands = np.asarray(ctx.bands, dtype=np.float32)
    if bands.size and not ctx.silent:
        levels = np.interp(np.linspace(0, bands.size - 1, BARS), np.arange(bands.size), bands)
        for k, level in enumerate(np.clip(levels, 0.0, 1.0)):
            if level > 0.03:
                x0 = 38.2 + k * 2.4
                sheet.box(x0, 18.0 - 6.6 * float(level), x0 + 1.5, 18.0, 0.55 + 0.45 * float(level))

    # The cassette: the tape wound on each reel, the hubs, their spokes.
    for (cx, cy), pack, turn in zip(REELS, (1.0 - st["tape"], st["tape"]), (st["reel"], -st["reel"])):
        sheet.disc(cx, cy, 2.2 + 0.9 * pack, 0.5)
        sheet.ring(cx, cy, 1.9, 1.0)
        for spoke in range(3):
            a = turn + spoke * 2.0 * math.pi / 3.0
            sheet.line(cx, cy, cx + 1.9 * math.cos(a), cy + 1.9 * math.sin(a), 0.9)

    # The key that is down: play while there is sound, stop a moment after it ends.
    x0 = 37.0 + (1 if st["quiet"] < PLAY_HOLD_S else 3) * 4.5
    sheet.box(x0 - 0.2, 33.0, x0 + 3.7, 34.0, BODY, over=True)
    sheet.box(x0, 34.0, x0 + 3.5, 36.4, 1.0, over=True)
    return light, sheet, lift


def _write(codes: np.ndarray, level: np.ndarray, sheet: _Sheet, x: float, y: float, text: str, light: float) -> None:
    """Real letters on the art, centred on a point of the sheet: a maker's name is letters, not shading."""
    px, py = sheet.xy(x, y)
    row, col = int(py / 2.0), int(round(px - len(text) / 2.0))
    if 0 <= row < codes.shape[0] and col >= 0 and col + len(text) <= codes.shape[1]:
        codes[row, col:col + len(text)] = [ord(ch) for ch in text]
        level[row, col:col + len(text)] = light


@mode("Boombox", group="scenes", after="Band",
      blurb="ASCII art that plays: a boombox drawn in characters picked by their shape; kicks punch the cones and hop the box, the tape turns, the dials follow the music. No music, and it is a still picture")
def boombox(ctx: Ctx):
    w, h = ctx.w, ctx.h
    if w < 44 or h < 12:
        return empty(w, h)
    st = _state(ctx)
    _listen(ctx, st)
    light, sheet, _lift = _draw(ctx, st)

    codes = asciiart.to_ascii(light)
    # The brightest of each cell's six points, by five maximums of strided views: the same values
    # as a max over the reshaped axes, which was 0.7 ms at 190x50.
    level = light[0::3, 0::2].copy()
    for r, c in ((0, 1), (1, 0), (1, 1), (2, 0), (2, 1)):
        np.maximum(level, light[r::3, c::2], out=level)
    if st["still"]["scale"] >= 1.1:
        _write(codes, level, sheet, 50.0, 22.0, "spektr", 0.8)
        _write(codes, level, sheet, 50.0, 38.3, "S T E R E O", 0.55)
    codes[codes == 32] = SPACE
    # Brightness is in the character already; the colour follows it from 35% of the ramp up (true black blackens the bottom third).
    cidx = ctx.ramp(0.35 + 0.65 * np.round(np.clip(level, 0.0, 1.0) * 16.0) * (1.0 / 16.0))
    return codes, cidx
