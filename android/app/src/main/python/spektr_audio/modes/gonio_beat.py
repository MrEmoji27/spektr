"""Gonio Beat: the stereo phase scope, hit by every hit the hit detector hears.

Reworked 2026-11-07 (the user: "rework the gonio mode that the chat agent made, completely"). The
first cut kept time with a beat clock (since removed) and read the tempo out three ways. This one
reacts to the sound itself (audio/hits.py), each of the five bands in its own way:

- low (the kick): a solid shockwave from the trace to the rim, and the trace punches out;
- bass (a bassline's notes): a dashed ring, and a smaller punch;
- mid (a 303's bite, claps, stabs): a short arc, thrown the way the stereo image leans;
- high and air (snares, hats): sparks on the rim;
- a change of arrangement: the rim flashes and the old trail is wiped.

The rim glows with the tone (bright sound, bright rim). In the corner: hits a second and a five-band
meter. Without a hit reading (tests, previews) the modes' onsets stand in for kicks.
"""
from __future__ import annotations

import math

import numpy as np

from ..render import cell_max, pack_braille
from . import Ctx, mode

# The phosphor: Gonio's decay and ink, so the trace is the one people already know.
TAU_S = 0.14
INK = 0.6
SCOPE = 0.74          # the trace's resting size, as a share of the room
RIM = 0.97
PUNCH_LOW = 0.22      # how far a kick throws the trace out
PUNCH_BASS = 0.10
RING_S = 0.32         # a kick's ring takes this long from the trace to the rim
DASH_S = 0.26         # a bass note's ring, dimmer, goes half as far
MAX_RINGS = 2        # of each kind at once: dense music must not turn into a target
ARC_S = 0.30
SPARK_S = 0.18
GRID = 0.08
FLASH_S = 0.35        # a change: the rim flash
LEVELS = " ▁▂▃▄▅▆▇█"
LOW, BASS, MID, HIGH, AIR = range(5)


def _put(codes, cidx, row: int, col: int, text: str, colour: int) -> None:
    h, w = codes.shape
    if not 0 <= row < h:
        return
    for i, ch in enumerate(text):
        c = col + i
        if 0 <= c < w and ch != " ":
            codes[row, c] = ord(ch)
            cidx[row, c] = colour


def _arc(field, cy: float, cx: float, rad: float, a0: float, a1: float, ink: float,
         dash: int = 0, da: float = 1.0) -> None:
    """Ink the circle (or a part of it) of radius ``rad`` dots; ``dash`` > 0 leaves gaps."""
    dr, dc = field.shape
    n = max(8, int(abs(a1 - a0) * rad * 1.3))
    a = np.linspace(a0, a1, n, endpoint=False)
    if dash:
        a = a[(np.arange(n) // dash) % 2 == 0]
    px = np.rint(cx + rad * np.cos(a)).astype(np.int32)
    py = np.rint(cy + rad * np.sin(a) / da).astype(np.int32)     # da: a dot's height over width
    ok = (px >= 0) & (px < dc) & (py >= 0) & (py < dr)
    np.maximum.at(field, (py[ok], px[ok]), np.float32(ink))


def _new_hits(ctx: Ctx, st: dict) -> tuple[list[tuple[int, float]], np.ndarray, bool]:
    """The bands that hit since the last frame (band, strength), their lights, and a change."""
    hits = ctx.hits
    if hits is None:
        # No reading (react "beat", tests): forget what was seen, so a switch back starts clean.
        st["band_seq"] = st["change_seq"] = None
        env = np.zeros(5, dtype=np.float32)
        if ctx.onsets:
            st["fake"] = max(st.get("fake", 0.0), float(ctx.onset_strength) or 0.8)
        st["fake"] = st.get("fake", 0.0) * float(np.exp(-max(1e-4, ctx.dt) / 0.12))
        env[LOW] = st["fake"]
        return ([(LOW, float(ctx.onset_strength) or 0.8)] if ctx.onsets else []), env, False
    seq = np.asarray(hits.band_seq)
    env = np.asarray(hits.env, dtype=np.float32)
    seen = st.get("band_seq")
    new = []
    if seen is not None and seen.shape == seq.shape:
        for b in np.flatnonzero(seq != seen):
            new.append((int(b), float(env[b])))
    st["band_seq"] = seq.copy()
    changed = st.get("change_seq") is not None and hits.change_seq != st["change_seq"]
    st["change_seq"] = hits.change_seq
    return new, env, changed


@mode("Gonio Beat", group="stereo", after="Gonio",
      blurb="the phase scope on every hit: kicks boom, basslines ring, mids arc, hats spark")
def gonio_beat(ctx: Ctx):
    """Gonio's Lissajous of L against R, hit by every hit, band by band."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    st = ctx.scratch("gonio_beat", lambda: {
        "field": np.zeros((dr, dc), dtype=np.float32), "fx": [], "flash": -1e9,
        "rng": np.random.default_rng(7), "lean": 0.0,
    })
    field = st["field"]
    if field.shape != (dr, dc):
        field = st["field"] = np.zeros((dr, dc), dtype=np.float32)
    dt = max(1e-4, ctx.dt)
    t = ctx.t
    field *= float(np.exp(-dt / TAU_S))

    new, env, changed = _new_hits(ctx, st)
    if changed:
        st["flash"] = t
        field *= 0.25                     # a new section: the old trail goes

    cx, cy = (dc - 1) / 2.0, (dr - 1) / 2.0
    da = ctx.dot_aspect           # round on any cell shape; 1.0 on 2:1 cells
    room = min(cx, cy * da)

    # The trace: Gonio's, thrown out by the kick and the bass, inked brighter by every band.
    ch = ctx.stereo
    if ch is not None and np.size(ch) and not ctx.silent:
        if ch.ndim == 1:
            left = right = np.clip(ch, -1.0, 1.0)
        else:
            left, right = np.clip(ch[:, 0], -1.0, 1.0), np.clip(ch[:, 1], -1.0, 1.0)
        x = (right - left) * 0.7071
        y = (right + left) * 0.7071
        # The cloud's main axis (vertical for mono, tilted for a wide or one-sided mix), on screen,
        # so the mid band's arcs fly out where the sound is.
        sxx, syy, sxy = float(x @ x), float(y @ y), float(-(x @ y))
        st["lean"] = 0.5 * math.atan2(2.0 * sxy, sxx - syy)
        r = room * SCOPE * (1.0 + PUNCH_LOW * float(env[LOW]) + PUNCH_BASS * float(env[BASS]))
        px = np.clip(np.rint(cx + x * r).astype(np.int32), 0, dc - 1)
        py = np.clip(np.rint(cy - y * (r / da)).astype(np.int32), 0, dr - 1)
        burn = 1.0 + 0.3 * float(env.sum())      # up to 2.5x with every band lit
        np.add.at(field, (py, px), INK * min(3.0, dt * 60.0) * burn)
        field[py, px] = np.minimum(field[py, px], 1.0)

    # Each new hit starts its own effect: (kind, born, strength, angle).
    rng = st["rng"]
    for band, s in new:
        if band == LOW:
            st["fx"].append(("ring", t, s, 0.0))
        elif band == BASS:
            st["fx"].append(("dash", t, s, 0.0))
        elif band == MID:
            end = math.pi if rng.random() < 0.5 else 0.0      # either end of the axis
            st["fx"].append(("arc", t, s, st["lean"] + end + float(rng.normal(0.0, 0.35))))
        else:
            for _ in range(3 if band == HIGH else 2):
                st["fx"].append(("spark", t, s, float(rng.uniform(0.0, 2 * math.pi))))
    for kind in ("ring", "dash"):
        mine = [i for i, fx in enumerate(st["fx"]) if fx[0] == kind]
        drop = set(mine[:-MAX_RINGS])
        if drop:
            st["fx"] = [fx for i, fx in enumerate(st["fx"]) if i not in drop]
    st["fx"] = st["fx"][-48:]

    g = st.get("grid")
    if g is None or g.shape != field.shape:
        mask = np.zeros(field.shape, dtype=bool)
        mask[::3, int(round(cx))] = True
        mask[int(round(cy)), ::3] = True
        yy, xx = np.mgrid[0:dr, 0:dc]
        mask &= ((yy - cy) * da) ** 2 + (xx - cx) ** 2 <= (room * RIM) ** 2
        g = np.where(mask, GRID, 0.0).astype(np.float32)
        st["grid"] = g
    layer = g.copy()

    # The rim: dotted, as bright as the sound is (the tone), flashing on a change.
    tone = float(getattr(ctx.hits, "tone", 0.4) or 0.0) if ctx.hits is not None else 0.4
    flash = max(0.0, 1.0 - (t - st["flash"]) / FLASH_S)
    rim_ink = 0.10 + 0.25 * tone + 0.65 * flash
    _arc(layer, cy, cx, room * RIM, 0.0, 2 * math.pi, rim_ink, dash=0 if flash > 0 else 2, da=da)

    keep = []
    inner = room * SCOPE * 0.55
    for fx in st["fx"]:
        kind, born, s, ang = fx
        age = t - born
        if kind == "ring":
            u = age / RING_S
            if u >= 1.0:
                continue
            rad = inner + (room * RIM - inner) * (1.0 - (1.0 - u) ** 2)
            ink = (1.0 - u) ** 1.5 * (0.6 + 0.4 * s)
            _arc(layer, cy, cx, rad, 0.0, 2 * math.pi, ink, da=da)
            if rad > 1.5:
                _arc(layer, cy, cx, rad - 1.0, 0.0, 2 * math.pi, ink * 0.6, da=da)
        elif kind == "dash":
            u = age / DASH_S
            if u >= 1.0:
                continue
            rad = inner + (room * RIM - inner) * 0.5 * (1.0 - (1.0 - u) ** 2)
            _arc(layer, cy, cx, rad, 0.0, 2 * math.pi, (1.0 - u) ** 1.5 * (0.35 + 0.3 * s), dash=4, da=da)
        elif kind == "arc":
            u = age / ARC_S
            if u >= 1.0:
                continue
            rad = inner + (room * RIM - inner) * u
            half = 0.35 + 0.25 * s
            _arc(layer, cy, cx, rad, ang - half, ang + half, (1.0 - u) * (0.5 + 0.5 * s), da=da)
        else:
            u = age / SPARK_S
            if u >= 1.0:
                continue
            # A spark: a short streak falling inward from the rim, bright at its head.
            ink = (1.0 - u) * (0.7 + 0.3 * s)
            head = room * RIM * (1.0 - 0.10 * u)
            for k, back in enumerate((0.0, 1.5, 3.0, 4.5)):
                rad = head - back
                sx = int(round(cx + rad * math.cos(ang)))
                sy = int(round(cy + rad * math.sin(ang) / da))
                if 0 <= sy < dr and 0 <= sx < dc:
                    v = np.float32(ink * (1.0 - 0.22 * k))
                    layer[sy, sx] = max(layer[sy, sx], v)
                    if k == 0:
                        layer[max(0, sy - 1):sy + 2, max(0, sx - 1):sx + 2] = np.maximum(
                            layer[max(0, sy - 1):sy + 2, max(0, sx - 1):sx + 2], v * 0.6)
        keep.append(fx)
    st["fx"] = keep
    np.maximum(layer, field, out=layer)

    codes = pack_braille(layer > 0.06)
    cidx = ctx.ramp(np.sqrt(cell_max(layer)))

    h, w = codes.shape
    if not ctx.bare and w >= 22 and h >= 5:
        hot = int(ctx.ramp(np.array([1.0]))[0])
        dim = int(ctx.ramp(np.array([0.45]))[0])
        density = float(getattr(ctx.hits, "density", 0.0) or 0.0) if ctx.hits is not None else 0.0
        _put(codes, cidx, 0, 1, f"{density:4.1f} hits/s" if ctx.hits is not None else "listening",
             hot if float(env.max()) > 0.6 else dim)
        meter = "".join(LEVELS[int(round(min(1.0, float(v)) * 8))] or " " for v in env)
        for i, ch in enumerate(meter):
            if ch != " ":
                _put(codes, cidx, h - 1, 1 + i, ch, hot if env[i] > 0.6 else dim)
        if flash > 0:
            _put(codes, cidx, 0, w - 7, "change", hot)
    return codes, cidx
