"""Shared geometry and layout helpers for render modes."""

from __future__ import annotations

import math
from functools import lru_cache

import numpy as np

from ..palette import Palette, _to_linear, hex_to_rgb
from ..render import SPACE
from . import Ctx


def band_columns(w: int, n: int) -> tuple:
    """Map each terminal column to a band index, with gutters that fit."""
    def layout(gutters_after: int) -> tuple | None:
        """Spread n bands over w columns, gutters after every k-th band."""
        gaps = (n - 1) // gutters_after
        usable = w - gaps
        if usable < 2 * n:
            return None
        base, extra = divmod(usable, n)

        col_band = np.zeros(w, dtype=np.int32)
        active = np.zeros(w, dtype=bool)
        x = 0
        for b in range(n):
            width = base + (1 if b < extra else 0)
            end = min(w, x + width)
            col_band[x:end] = b
            active[x:end] = True
            x = end
            if b < n - 1 and (b + 1) % gutters_after == 0:
                x += 1
            if x >= w:
                break
        return col_band, active

    for step in (1, 2, n):
        got = layout(step)
        if got is not None:
            return got

    if w > 1:
        col_band = np.rint(np.arange(w) * ((n - 1) / (w - 1))).astype(np.int32)
    else:
        col_band = np.zeros(w, dtype=np.int32)
    return col_band, np.ones(w, dtype=bool)


@lru_cache(maxsize=64)
def smooth_columns(w: int, n: int) -> tuple:
    """Continuous column -> band position, for gapless interpolated modes."""
    pos = np.linspace(0.0, n - 1, w)
    idx = np.floor(pos).astype(np.int32)
    idx = np.clip(idx, 0, n - 1)
    nxt = np.clip(idx + 1, 0, n - 1)
    frac = pos - idx
    frac = (1.0 - np.cos(frac * np.pi)) * 0.5
    return idx, nxt, frac


def spread(levels: np.ndarray, w: int) -> np.ndarray:
    """Band levels -> one interpolated level per terminal column."""
    n = len(levels)
    idx, nxt, frac = smooth_columns(w, n)
    return levels[idx] * (1.0 - frac) + levels[nxt] * frac


#: A scene is laid out for a screen at least this wide for its height (3:2).
SCENE_WIDE = 1.5


def scene_height(dr: int, dc: int, aspect: float) -> float:
    """The height, in dots, a landscape scene sizes its things by (a tower, a moon, a hill, a
    building). On a screen 3:2 or wider it is the screen's own height. On a taller one (a phone held
    upright, a narrow pane) it is what the height would be at 3:2 for this width, so a tower stays
    a tower and does not grow out of the side of the picture; where things stand still goes by the
    real height, so the scene gets more sky. ``aspect`` is a dot's height over its width."""
    return min(float(dr), dc / (max(aspect, 1e-6) * SCENE_WIDE))


#: A scene's specks (a star, a grain of sand) are one block of dots per this much scene height.
SPECK_SCENE = 400


def speck_block(sh: float) -> int:
    """How many dots a side a scene's speck is: 1 up to double detail on a maximized terminal, 2 at
    fine. Specks picked a dot each would multiply with the detail (four times the stars, each a
    quarter the size); picked a block each they stay the same sky."""
    return max(1, round(sh / SPECK_SCENE))


def speck_grid(dr: int, dc: int, s: int):
    """The block grid's rows and columns, and a function spreading a block array over the dots."""
    br, bc = -(-dr // s), -(-dc // s)

    def spread_blocks(a: np.ndarray) -> np.ndarray:
        return a if s == 1 else np.repeat(np.repeat(a, s, 0), s, 1)[:dr, :dc]

    return br, bc, spread_blocks


def empty(w: int, h: int) -> tuple[np.ndarray, np.ndarray]:
    return (
        np.full((h, w), SPACE, dtype=np.int32),
        np.zeros((h, w), dtype=np.int32),
    )


_LUMA = np.array([0.2126, 0.7152, 0.0722])


def bg_contrast(palette: Palette) -> np.ndarray:
    """WCAG contrast of every ramp entry against the theme's own background."""
    lum = _to_linear(np.asarray(palette.rgb, dtype=np.float64)) @ _LUMA
    bg = hex_to_rgb(palette.theme.bg or "#000000")
    lb = float(_to_linear(np.array(bg, dtype=np.float64)) @ _LUMA)
    return (np.maximum(lum, lb) + 0.05) / (np.minimum(lum, lb) + 0.05)


def contrast_ramp(palette: Palette, values, faint: float = 1.8) -> np.ndarray:
    """Ramp indices for 0..1 *brightness*, measured against the background."""
    cr = bg_contrast(palette)
    lo = int(np.argmin(np.abs(cr - faint)))
    hi = int(np.argmax(cr))
    v = np.clip(np.asarray(values, dtype=np.float32), 0.0, 1.0)
    return np.rint(lo + (hi - lo) * v).astype(np.int32)


def polar_grid(ctx: Ctx):
    """``(dist, turn, max_r)`` over the dot grid, cached per size."""
    dr, dc = ctx.dot_rows, ctx.dot_cols

    def build():
        cx, cy = dc / 2.0, dr / 2.0
        x_scale = cy / max(cx, 1.0)
        xs = (np.arange(dc, dtype=np.float32) - cx) * x_scale
        ys = np.arange(dr, dtype=np.float32) - cy
        dx = xs[None, :]
        dy = ys[:, None]
        dist = np.sqrt(dx * dx + dy * dy).astype(np.float32)
        ang = np.arctan2(dy + np.zeros_like(dx), dx + np.zeros_like(dy))
        ang = np.where(ang < 0, ang + 2 * math.pi, ang).astype(np.float32)
        turn = (ang / np.float32(2 * math.pi)).astype(np.float32)
        return dist, turn, max(1.0, cy - 1.0)

    return ctx.scratch("polar", build)


def angular_lut(ctx: Ctx, turn: np.ndarray, n: int, spin: float):
    """The pieces behind :func:`angular_bands`: ``(lut, idx)``."""
    steps = 512
    bands = ctx.display_bands(n).astype(np.float32)
    pos = np.linspace(0.0, n, steps, endpoint=False, dtype=np.float32)
    bi = pos.astype(np.int32) % n
    f = pos - np.floor(pos)
    tm = (1.0 - np.cos(f * np.float32(math.pi))) * np.float32(0.5)
    lut = bands[bi] * (1.0 - tm) + bands[(bi + 1) % n] * tm

    offset = np.float32(float(spin) % 1.0)
    idx = ((turn + offset) * np.float32(steps)).astype(np.int32) & (steps - 1)
    return lut, idx


def angular_bands(ctx: Ctx, turn: np.ndarray, n: int, spin: float) -> np.ndarray:
    """Map every dot's angle onto the band set, blended between neighbours."""
    lut, idx = angular_lut(ctx, turn, n, spin)
    return lut[idx]


# The hit bands' edges (audio/hits.py GROUPS), and where the display bands sit: log-spaced from
# about 40 Hz to 14 kHz, as BandPlan lays them out at the default range.
_HIT_EDGES_HZ = (150.0, 500.0, 2500.0, 7000.0)


@lru_cache(maxsize=64)
def hit_band_of(n: int) -> np.ndarray:
    """For each of ``n`` display bands, the hit band it sits in: 0 low .. 4 air."""
    hz = 40.0 * (14000.0 / 40.0) ** (np.arange(n) / max(1, n - 1))
    return np.searchsorted(_HIT_EDGES_HZ, hz).astype(np.int64)


def hit_lift(cidx: np.ndarray, lit: np.ndarray, lift) -> None:
    """Shift lit cells' colours toward the hot end by ``lift`` (0..1, broadcast to ``cidx``).

    The shift scales with how hot a cell already is, plus a quarter of its room to the top: the hot
    parts flare and the cool parts keep the theme's colour. (A flat lift turned whole bars one
    colour.) In place."""
    from ..palette import RAMP_STEPS

    top = RAMP_STEPS - 1
    if np.ndim(lift) == 0:
        # One lift for the whole picture: the shift is a table by colour, a gather, not float
        # maths over every cell (3 ms a frame at fine detail under the wild slam). Same steps.
        lift = float(lift)
        if lift <= 0.004:
            return
        c = np.arange(top + 1, dtype=np.float64)
        table = np.minimum(np.arange(top + 1) + np.rint(lift * c + lift * 0.25 * (top - c)).astype(np.int64), top)
        safe = np.clip(cidx, 0, top)
        np.copyto(cidx, table[safe].astype(cidx.dtype), where=lit & (cidx >= 0) & (cidx <= top))
        return
    lift = np.broadcast_to(np.asarray(lift, dtype=np.float64), cidx.shape)
    if float(lift.max()) <= 0.004:
        return
    c = cidx.astype(np.float64)
    steps = np.rint(lift * c + lift * 0.25 * (top - c)).astype(np.int32)
    np.copyto(cidx, np.minimum(cidx + steps, top).astype(cidx.dtype), where=lit)


def hit_cols(ctx, n_cols: int) -> np.ndarray:
    """Each of ``n_cols`` columns of a left-to-right spectrum: its hit band's light, 0..1, softened
    across a sixteenth of the width so neighbouring bands blend. Zeros without hits."""
    if ctx.hits is None or n_cols <= 0:
        return np.zeros(max(0, n_cols), dtype=np.float32)
    env = ctx.hit_env()
    n = 32
    per = env[hit_band_of(n)][np.minimum((np.arange(n_cols) * n) // n_cols, n - 1)]
    k = max(1, n_cols // 16)
    if n_cols > k:
        per = np.convolve(np.pad(per, k, mode="edge"), np.ones(2 * k + 1) / (2 * k + 1), "valid")
    return per.astype(np.float32)


#: Families whose reaction to the hits is laid over the finished picture (``hit_post``), so the
#: modes' own code, and their 0.6 motion, stay as they were (the Chladni lesson, 2026-11-04).
#: (kick pump, hat glitter, how bright a cell must be to glitter) per family: stars twinkle (any
#: star, they are sparse and dim), storms hit hard, scenes stay calm; on dense fields only the bright
#: half glitters, or it reads as noise. Lyric modes are left out on purpose: words must stay readable.
POST_MIX = {
    "fields": (0.25, 0.05, 0.5),
    "scenes": (0.20, 0.03, 0.5),
    "cosmos": (0.15, 0.30, 0.0),
    "lofi": (0.20, 0.05, 0.4),
    "wild": (0.30, 0.05, 0.5),
    "jp": (0.25, 0.0, 1.0),      # beat-first: the kick only, nothing between the beats
}
POST_GROUPS = frozenset(POST_MIX)

#: Mode tuning by family (2026-12-01, the user's brief): the scenic modes (group "lofi") are for
#: laid-back instrumentals that do not punch through. On them the hit detector still fires 11-17
#: times a second, and the kick pump flickered with every hit and was gone in 0.08 s: the light
#: moved in a sliver (0.04-0.09 of the ramp) and Lanterns, Skyline, Higanbana stood still 92-99 %
#: of frames. They take a swell instead (``scenic_swell``): the loudness against the song's own
#: recent peak, so a quiet piece reaches as far as a loud one, rising in SCENIC_ATTACK_S, held
#: SCENIC_HOLD_S, falling away over SCENIC_RELEASE_S. It feeds ``ctx.energy`` (``family_in``) and the
#: colour lift (``hit_post``); the glitter is off, it read as noise on a calm scene.
SCENIC = frozenset({"lofi"})
SCENIC_ATTACK_S = 0.25
SCENIC_HOLD_S = 0.4
SCENIC_RELEASE_S = 1.6
SCENIC_REF_RISE_S = 1.5         # the song's peak: follows a louder passage in this...
SCENIC_REF_FALL_S = 20.0        # ...and lets go of it this slowly
SCENIC_FLOOR = 0.01             # below this loudness the reference stops falling: silence is not levelled up
SCENIC_ENERGY = 0.35            # the energy the swell maps to at full: Lanterns' own scale (loud / 0.35)
SCENIC_LIFT = 0.45              # the colour lift for a swell over the song's own average (a
#                                 steady song gets none: the floor stays where the mode put it)
#: A kick lifts a scenic picture gently and lets it go: it rises in SCENIC_GLOW_RISE_S and fades
#: over SCENIC_GLOW_FADE_S, a breath on the beat. Without it a loud, squashed track ("i was born
#: to be alone": its loud and quiet parts 1.2x apart) gave a flat swell and the scene stood still.
SCENIC_GLOW_LIFT = 0.22
#: The swell and the glow lift a cell by how bright the mode drew it: nothing at SCENIC_LIT_FROM of
#: the ramp or below, all of it from SCENIC_LIT_FULL. A cut at 0.35 still lifted Lanterns' moon halo
#: (its faintest dots sit at 0.53: the mode starts every colour at 0.4) and the moon kept looking
#: bigger (user, 2026-12-01, twice).
SCENIC_LIT_FROM = 0.7
SCENIC_LIT_FULL = 0.9
SCENIC_GLOW_RISE_S = 0.08
SCENIC_GLOW_FADE_S = 0.5           # at most; with a tempo, SCENIC_GLOW_FADE_BEATS of a beat:
SCENIC_GLOW_FADE_BEATS = 0.35      # a breath ends before the next beat (0.5 s held a 104 BPM
#                                    song's floor up 0.05 of the ramp, beat after beat)
_SWELL = {"frame": None, "ref": SCENIC_FLOOR, "env": 0.0, "held": -1.0, "avg": 0.0, "t": 0.0,
          "glow": 0.0, "aim": 0.0, "kick": None}


def scenic_swell(ctx) -> tuple[float, float, float]:
    """The scenic family's swell this frame, 0..1, and its lift over the song's average (stepped
    once a frame, shared by every scenic mode, so a switch keeps the song's level)."""
    st = _SWELL
    if st["frame"] == ctx.frame:
        return st["env"], max(0.0, st["env"] - st["avg"]), st["glow"]
    st["frame"] = ctx.frame
    dt = min(max(float(ctx.dt), 0.0), 0.25)
    st["t"] += dt
    loud = 0.0 if ctx.silent else float(ctx.energy)
    ref = st["ref"]
    tau = SCENIC_REF_RISE_S if loud > ref else SCENIC_REF_FALL_S
    st["ref"] = max(SCENIC_FLOOR, ref + (loud - ref) * (1.0 - math.exp(-dt / tau)))
    level = min(1.0, loud / st["ref"])
    env = st["env"]
    if level >= env:
        env += (level - env) * (1.0 - math.exp(-dt / SCENIC_ATTACK_S))
        st["held"] = st["t"] + SCENIC_HOLD_S
    elif st["t"] >= st["held"]:
        env += (level - env) * (1.0 - math.exp(-dt / SCENIC_RELEASE_S))
    st["env"] = env
    st["avg"] += (env - st["avg"]) * (1.0 - math.exp(-dt / 8.0))
    fade = SCENIC_GLOW_FADE_S
    if ctx.tempo_bpm > 0.0:
        fade = min(fade, SCENIC_GLOW_FADE_BEATS * 60.0 / float(ctx.tempo_bpm))
    st["aim"] *= math.exp(-dt / fade)
    hits = getattr(ctx, "hits", None)
    if hits is not None and not ctx.silent:
        seq = int(np.asarray(hits.band_seq)[0])
        if st["kick"] is not None and seq != st["kick"]:
            st["aim"] = max(st["aim"], min(1.0, float(ctx.hit_env()[0])))
        st["kick"] = seq
    if st["aim"] > st["glow"]:
        st["glow"] += (st["aim"] - st["glow"]) * (1.0 - math.exp(-dt / SCENIC_GLOW_RISE_S))
    else:
        st["glow"] = st["aim"]
    return env, max(0.0, env - st["avg"]), st["glow"]


def family_in(m, ctx) -> None:
    """What a family hears, set on ``ctx`` before the mode draws: the scenic modes take the swell
    as their loudness, so a quiet piece moves them as a loud one does and they fade gracefully."""
    if getattr(m, "group", None) in SCENIC and not getattr(m, "is_plugin", False):
        env, _, glow = scenic_swell(ctx)
        ctx.energy = SCENIC_ENERGY * min(1.0, 0.85 * env + 0.3 * glow)
_BLANK = (32, 0x2800)


#: The wild group's slam (``wild_slam``), for fast music (rave, EDM, acid, metal, 130-200 BPM):
#: every beat lands hard, the downbeat harder, a drop hardest; a beat's slam is spent inside a
#: third of the beat, so the next always lands on a settled picture. Storms are struck (a punch
#: and a jolt to the side), games snap (no zoom, the grid must stay readable: a hard flare and a
#: bump). Crosscurrent, filed with the scenes, is slammed too and hardest: the flagship. Motion
#: and a few steps of colour up the theme's ramp, never a whole-screen flash.
SLAM_STYLES = {
    "storms": {"zoom": 0.06, "lift": 0.35, "shake": 0.015, "bump": 0},
    "games": {"zoom": 0.0, "lift": 0.55, "shake": 0.0, "bump": 1},
}
SLAM_MODES = {"Crosscurrent": {"zoom": 0.14, "lift": 0.45, "shake": 0.006, "bump": 0}}
SLAM_GAMES = frozenset({"Tetris", "Tetris Wide"})
SLAM_DROP = {"zoom": 0.16, "lift": 0.45}     # added on a drop
SLAM_DECAY = 0.12          # of a beat; at most 45 ms (was 0.22 / 70 ms: zoomed 240 ms of a 385 ms beat)
SLAM_DECAY_MAX_S = 0.045
SLAM_DROP_S = 0.6
#: The slam grows with the tempo (2026-12-01, the user's brief: "the wild modes need to react wildly
#: at high bpm"): SLAM_SLOW times at SLAM_SLOW_BPM or less, SLAM_FAST times at SLAM_FAST_BPM or more.
#: The kicks between the beats were tried as small slams too and dropped: on acid's rolling
#: bassline the low band fires every 16th, Twin Storms' darkest frames rose from 0.41 to 0.53 of
#: the ramp and its range halved (a wall, not a storm).
SLAM_SLOW, SLAM_SLOW_BPM = 0.6, 100.0
SLAM_FAST, SLAM_FAST_BPM = 1.4, 160.0


def slam_scale(bpm: float) -> float:
    """How hard the wild family slams at ``bpm`` (1.0 with no tempo)."""
    if bpm <= 0.0:
        return 1.0
    k = min(1.0, max(0.0, (bpm - SLAM_SLOW_BPM) / (SLAM_FAST_BPM - SLAM_SLOW_BPM)))
    return SLAM_SLOW + (SLAM_FAST - SLAM_SLOW) * k


def _zoom_map(n: int, s: float, shift: float = 0.0) -> np.ndarray:
    """Where each of ``n`` places reads from when the picture grows ``s`` times from the middle
    and moves ``shift`` places."""
    c = (n - 1) / 2.0
    return np.clip(np.rint(c + (np.arange(n) - c - shift) / s), 0, n - 1).astype(np.intp)


def wild_beat(ctx) -> tuple[float, float, float, float]:
    """The wild family's beat this frame: (the hit, 0 or 0.8-1; its envelope; the drop's; the
    beat in seconds). Worked out once a frame in the mode's own state, so a mode may ask (as
    Crosscurrent does, to throw itself forward) and the slam laid over it after asks the same.

    Every beat lands full. Sizing each by the kick heard at it was tried (2026-11-28) and reverted:
    on a rolling bassline the low band fires every 16th at one strength, so the size was noise
    and the slams shrank; the misses the user saw on Into the Void were the beat clock's off-beat
    lock, not the slam.

    The beat clock decides: on 115 hand-tapped songs its beats were 0.84 recall, 0.69 precision
    within 50 ms (0.84 / 0.83 on the 36 at 125-170 BPM); a lock chasing the kick hits was far worse
    on real songs (0.30 / 0.41 on the 200 BPM ones), though it won on synthetic loops. Where the
    clock runs at half a very fast song's tempo (2 of the 115), the slam lands every other beat:
    doubling on strong half-beat drums was tried and could not tell those songs from ordinary
    100-125 BPM songs with busy eighths. With no tempo, the onsets."""
    st = ctx.scratch("_slam", lambda: {"phase": None, "env": 0.0, "drop": 0.0, "drops": ctx.drops,
                                       "frame": None, "hit": 0.0, "beat_s": 0.4})
    if st["frame"] == ctx.frame:
        return st["hit"], st["env"], st["drop"], st["beat_s"]
    st["frame"] = ctx.frame
    dt = max(ctx.dt, 0.0)
    beat_s = 60.0 / ctx.tempo_bpm if ctx.tempo_bpm > 0.0 else 0.4
    hit = 0.0
    # The kick this frame: the hits' low band fired (its light at the fire is 0.35 + 0.65 x size).
    if not ctx.silent:
        if ctx.tempo_bpm > 0.0:
            phase = float(ctx.beat_phase)
            prev = st["phase"]
            if prev is not None and phase < prev - 0.5:
                hit = 1.0 if (ctx.bar_confidence >= 0.5 and ctx.beat_in_bar == 0) else 0.8
            st["phase"] = phase
        elif ctx.onsets:
            hit = min(1.0, max(0.5, float(ctx.onset_strength)))
            st["phase"] = None
        if ctx.drops != st["drops"]:
            st["drop"] = 1.0
    st["drops"] = ctx.drops
    tau = min(SLAM_DECAY_MAX_S, SLAM_DECAY * beat_s)
    st["env"] = max(st["env"] * float(np.exp(-dt / tau)), hit)
    st["drop"] *= float(np.exp(-dt / (SLAM_DROP_S / 3.0)))
    if hit:
        st["side"] = -st.get("side", 1.0)
    st["hit"], st["beat_s"] = hit, beat_s
    return hit, st["env"], st["drop"], beat_s


def wild_slam(m, ctx, out):
    """The wild group's slam laid over a finished picture (see SLAM_STYLES): each mode keeps its
    own way of moving and gets its slam on top, on the shared beat (``wild_beat``). The wild
    group, and the ``SLAM_MODES`` outside it."""
    if getattr(m, "is_plugin", False):
        return out
    base = m.name.removesuffix(" (o)").removesuffix(" (q)")
    if getattr(m, "group", "") != "wild" and base not in SLAM_MODES:
        return out
    _, env, drop, _ = wild_beat(ctx)
    if env < 0.01 and drop < 0.01:
        return out
    style = SLAM_MODES.get(base) or SLAM_STYLES["games" if base in SLAM_GAMES else "storms"]
    side = ctx.scratch("_slam", dict).get("side", 1.0)
    grow = slam_scale(float(ctx.tempo_bpm))
    env = min(1.5, env * grow)

    codes, cidx = np.asarray(out[0]), np.asarray(out[1])
    rest = tuple(out[2:])
    h, w = codes.shape
    scale = 1.0 + style["zoom"] * env + (SLAM_DROP["zoom"] * drop if style["zoom"] else 0.0)
    shake = style["shake"] * (env + 2.0 * drop) * side * w        # cells to the side
    bump = int(round(style["bump"] * (1.0 if env > 0.5 else 0.0) + style["bump"] * (drop > 0.5)))
    if scale > 1.002 or abs(shake) >= 0.5 or bump:
        rows = _zoom_map(h, scale, float(bump))
        cols = _zoom_map(w, scale, shake)
        # Dot for dot when the picture is braille (render.zoom_braille, one pass in C): moving
        # whole cells broke one-dot lines into stair-steps, Crosscurrent's spokes worst.
        braille = (((codes >= 0x2800) & (codes <= 0x28FF)) | (codes == 32)).all()
        if braille and (scale > 1.002 or abs(shake) >= 0.5):
            from ..render import zoom_braille

            codes = zoom_braille(codes, _zoom_map(h * 4, scale, bump * 4.0), _zoom_map(w * 2, scale, shake * 2.0))
        else:
            codes = codes[rows][:, cols]
        cidx = cidx[rows][:, cols]
        rest = tuple(None if a is None else np.asarray(a)[rows][:, cols] for a in rest)
    else:
        cidx = cidx.copy()
    lit = (codes != _BLANK[0]) & (codes != _BLANK[1])
    hit_lift(cidx, lit, style["lift"] * env + SLAM_DROP["lift"] * drop)
    return (codes, cidx) + rest


def hit_post(m, ctx, out):
    """The kick pumps the picture's colours, snares and hats glitter a sprinkle of its lit cells,
    a change lifts it a moment. Only for ``POST_GROUPS`` and with a hit reading; works on copies,
    as some modes hand back arrays they keep."""
    if ctx.hits is None or getattr(m, "group", None) not in POST_GROUPS or getattr(m, "is_plugin", False):
        return out
    if getattr(ctx, "paint", ""):
        return out                                      # its own colours: not a ramp to lift along
    from ..palette import RAMP_STEPS
    from ..render import noise

    codes, cidx = out[0], out[1]
    env = ctx.hit_env().astype(np.float64)
    st = ctx.scratch("_post", lambda: {"change": -1e9, "avg": np.zeros(5)})
    if ctx.changed():
        st["change"] = ctx.t
    # By the pop over each band's last half second, not its light: on dense music the light
    # barely goes dark and the pump became a steady tint (Plasma lost its theme to orange).
    st["avg"] += (env - st["avg"]) * (1.0 - np.exp(-max(ctx.dt, 0.0) / 0.5))
    pop = np.clip(env - 0.6 * st["avg"], 0.0, 1.0)
    flash = max(0.0, 1.0 - (ctx.t - st["change"]) / 0.3) * 0.4
    pump, sprinkle, bright = POST_MIX[m.group]
    lift = pump * float(pop[0]) + flash
    shine = float(max(pop[3], pop[4]))
    if m.group in SCENIC:
        _, over, glow = scenic_swell(ctx)
        lift = SCENIC_LIFT * over + SCENIC_GLOW_LIFT * glow + flash
        shine = 0.0
    if lift <= 0.004 and shine <= 0.05:
        return out
    lit = (codes != _BLANK[0]) & (codes != _BLANK[1])
    cidx = cidx.copy()
    if m.group in SCENIC and lift > 0.004:
        # Only what the mode drew bright: the lift gives the cool end a share of its room too, and
        # held on a scene it raised the faint halos. Faint glows stay as the mode drew them.
        # A cell's lift goes by its colour alone, so it is a table by colour and one gather, not
        # float maths over every cell: 4.5 ms a frame at fine detail on Lanterns (2026-12-10).
        # Same steps as lifting each cell by ``lift * weight``.
        top = RAMP_STEPS - 1
        c = np.arange(top + 1, dtype=np.float64)
        weight = np.clip((c / top - SCENIC_LIT_FROM) / (SCENIC_LIT_FULL - SCENIC_LIT_FROM), 0.0, 1.0)
        lw = lift * weight
        table = np.minimum(np.arange(top + 1) + np.rint(lw * c + lw * 0.25 * (top - c)).astype(np.int64), top)
        table = np.where(weight > 0.0, table, np.arange(top + 1))
        if float(lw.max()) > 0.004:
            np.copyto(cidx, table[np.clip(cidx, 0, top)].astype(cidx.dtype), where=lit & (cidx >= 0) & (cidx <= top))
            np.copyto(cidx, np.asarray(top, cidx.dtype), where=lit & (cidx > top))
    else:
        hit_lift(cidx, lit, lift)
    if shine > 0.05:
        # A sprinkle of the already bright cells, not any lit cell: on a field where everything
        # is lit, glitter anywhere reads as noise.
        top = RAMP_STEPS - 1
        glitter = lit & (cidx >= int(top * bright)) & (noise(codes.shape, ctx.frame + 977) < sprinkle * shine)
        cidx[glitter] = top
    return (codes, cidx) + tuple(out[2:])
