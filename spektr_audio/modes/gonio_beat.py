"""Gonio Beat: Gonio, on the beat. Same scope, same phosphor, same colours; the hits shake it.

Third cut (2026-11-07). The user, of the second: "a variant of gonio like how it looks, but what we
have now is ugly". That one hung a graticule, a dotted rim, rings, dashes, arcs, sparks, a hits a
second readout and a five-band meter around the trace. All gone. What is left is Gonio's own
picture, and three things the beat does to it:

- a kick punches the trace out, and a bass note a little;
- a kick leaves an echo: a ghost of the trace's own shape that swells outward and fades, so the
  beat ripples in the figure itself, not in a circle drawn round it;
- after a kick the phosphor holds longer for a moment, so a hit blooms and then settles.

A change of section sends out one big echo. Without a hit reading (react "beat", tests, previews)
the modes' onsets stand in for kicks.
"""
from __future__ import annotations

import numpy as np

from ..render import cell_max, pack_braille
from . import Ctx, mode

# Gonio's phosphor: decay, ink, threshold. The trace is the one people already know.
TAU_S = 0.14
INK = 0.6
LIT = 0.06
SCOPE = 0.86          # the trace's resting size, as a share of the room (Gonio: 0.95)
PUNCH_LOW = 0.16      # how far a kick throws the trace out (0.86 * 1.16 is the room's edge)
PUNCH_BASS = 0.07
GLOW = 1.5            # after a kick the phosphor lasts up to (1 + GLOW) times as long ...
GLOW_S = 0.30         # ... and comes back to normal over this
ECHO_S = 0.55         # an echo's life
ECHO_GROW = 0.55      # and how much bigger it ends than the trace it copied
ECHO_INK = 0.55
CHANGE_GROW = 1.0     # a change of section: one echo that swells twice as far
MAX_ECHOES = 3        # dense music must not turn the scope into a target
ECHO_POINTS = 256     # an echo keeps this many of the trace's points
LOW, BASS = 0, 1


def _kicks(ctx: Ctx, st: dict) -> tuple[float, np.ndarray, bool]:
    """This frame's kick (its strength, 0 for none), the band lights, and a change of section."""
    hits = ctx.hits
    if hits is None:
        # No reading: forget what was seen, so a switch back starts clean; onsets are the kicks.
        st["band_seq"] = st["change_seq"] = None
        env = np.zeros(5, dtype=np.float32)
        kick = (float(ctx.onset_strength) or 0.8) if ctx.onsets else 0.0
        st["fake"] = max(st.get("fake", 0.0) * float(np.exp(-max(1e-4, ctx.dt) / 0.12)), kick)
        env[LOW] = st["fake"]
        return kick, env, False
    seq = np.asarray(hits.band_seq)
    env = np.asarray(hits.env, dtype=np.float32)
    seen = st.get("band_seq")
    kick = 0.0
    if seen is not None and seen.shape == seq.shape and seq[LOW] != seen[LOW]:
        kick = max(0.3, float(env[LOW]))
    st["band_seq"] = seq.copy()
    changed = st.get("change_seq") is not None and hits.change_seq != st["change_seq"]
    st["change_seq"] = hits.change_seq
    return kick, env, changed


def trace(ctx: Ctx, key: str = "gonio_beat") -> tuple[np.ndarray, float]:
    """The phosphor this frame, one value a dot, with its echoes; and this frame's kick (0 for none).

    Lyric Gonio draws the same trace behind its words, under its own scratch ``key``."""
    dr, dc = ctx.dot_rows, ctx.dot_cols
    st = ctx.scratch(key, lambda: {"field": np.zeros((dr, dc), dtype=np.float32),
                                   "echoes": [], "glow": 0.0})
    field = st["field"]
    if field.shape != (dr, dc):
        field = st["field"] = np.zeros((dr, dc), dtype=np.float32)
        st["echoes"] = []
    dt = max(1e-4, ctx.dt)
    t = ctx.t

    kick, env, changed = _kicks(ctx, st)
    if kick:
        st["glow"] = max(st["glow"], kick)
    st["glow"] *= float(np.exp(-dt / GLOW_S))
    field *= float(np.exp(-dt / (TAU_S * (1.0 + GLOW * st["glow"]))))

    cx, cy = (dc - 1) / 2.0, (dr - 1) / 2.0
    da = ctx.dot_aspect           # round on any cell shape; 1.0 on 2:1 cells
    room = min(cx, cy * da)
    r = room * SCOPE * (1.0 + PUNCH_LOW * float(env[LOW]) + PUNCH_BASS * float(env[BASS]))

    ch = ctx.stereo
    if ch is not None and np.size(ch) and not ctx.silent:
        if ch.ndim == 1:
            left = right = np.clip(ch, -1.0, 1.0)
        else:
            left, right = np.clip(ch[:, 0], -1.0, 1.0), np.clip(ch[:, 1], -1.0, 1.0)
        x = (right - left) * 0.7071
        y = (right + left) * 0.7071
        px = np.clip(np.rint(cx + x * r).astype(np.int32), 0, dc - 1)
        py = np.clip(np.rint(cy - y * (r / da)).astype(np.int32), 0, dr - 1)
        np.add.at(field, (py, px), INK * min(3.0, dt * 60.0) * (1.0 + 0.2 * float(env.sum())))
        field[py, px] = np.minimum(field[py, px], 1.0)
        if kick or changed:
            step = max(1, x.size // ECHO_POINTS)
            st["echoes"].append((t, x[::step] * r, y[::step] * r, 1.0 if changed else kick,
                                 CHANGE_GROW if changed else ECHO_GROW))
            st["echoes"] = st["echoes"][-MAX_ECHOES:]

    layer = field
    if st["echoes"]:
        layer = field.copy()
        keep = []
        for born, ex, ey, s, grow in st["echoes"]:
            u = (t - born) / ECHO_S
            if not 0.0 <= u < 1.0:
                continue
            keep.append((born, ex, ey, s, grow))
            scale = 1.0 + grow * (1.0 - (1.0 - u) ** 2)
            qx = np.rint(cx + ex * scale).astype(np.int32)
            qy = np.rint(cy - ey * scale / da).astype(np.int32)
            ok = (qx >= 0) & (qx < dc) & (qy >= 0) & (qy < dr)
            ink = np.float32(ECHO_INK * (1.0 - u) ** 2 * (0.6 + 0.4 * min(1.0, s)))
            np.maximum.at(layer, (qy[ok], qx[ok]), ink)
        st["echoes"] = keep
    return layer, kick


@mode("Gonio Beat", group="stereo", after="Gonio",
      blurb="Gonio on the beat: kicks punch the trace and ripple echoes of its shape outward")
def gonio_beat(ctx: Ctx):
    """Gonio's Lissajous of L against R, punched and echoed by the kick."""
    layer, _kick = trace(ctx)
    codes = pack_braille(layer > LIT)
    cidx = ctx.ramp(np.sqrt(cell_max(layer)))
    return codes, cidx
